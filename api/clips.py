"""Uploaded clips: one SQLite table, the files waiting to be checked, and the threads that check them.

  queued -> checking -> done
                     -> waiting (not found yet, and the log has not reached the upload) -> checking ...
                     -> failed  (our fault, never the clip's)

The table is the queue, so a restart picks up where it stopped. A clip's file is deleted as soon as
its check is done or failed; only the numbers stay.
"""
import json
import sqlite3
import sys
import threading
import time
import traceback
from pathlib import Path

from . import limits
from .check import check

SCHEMA = """
CREATE TABLE IF NOT EXISTS clips (
  id              TEXT PRIMARY KEY,
  created_unix    INTEGER NOT NULL,
  sha256          TEXT NOT NULL,
  bytes           INTEGER NOT NULL,
  window_from     INTEGER,
  window_to       INTEGER,
  status          TEXT NOT NULL CHECK (status IN ('queued', 'checking', 'waiting', 'done', 'failed')),
  attempts        INTEGER NOT NULL DEFAULT 0,
  result          TEXT,
  finished_unix   INTEGER
);
CREATE INDEX IF NOT EXISTS clips_open ON clips (created_unix) WHERE status IN ('queued', 'checking', 'waiting');
"""
POLL_S = 5


class Clips:
    def __init__(self, directory, log, policy, now=time.time):
        self.files = Path(directory) / "clips"
        self.files.mkdir(parents=True, exist_ok=True)
        self.log, self.policy, self.now = log, policy, now
        self._db = sqlite3.connect(Path(directory) / "sixty.db", check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.executescript(SCHEMA)
        self._changed = threading.Condition()     # guards _db; notified when there may be work
        self._stopping = False
        self._threads = []

    # ---- the table

    def _all(self, sql, *args):
        with self._changed:
            return self._db.execute(sql, args).fetchall()

    def path(self, clip_id):
        return self.files / clip_id

    def get(self, clip_id):
        rows = self._all("SELECT * FROM clips WHERE id = ?", clip_id)
        return rows[0] if rows else None

    def backlog(self):
        return self._all("SELECT count(*) AS n FROM clips WHERE status IN ('queued', 'checking')")[0]["n"]

    def stored_bytes(self):
        """The size of every file kept: those of clips not finished yet, including the waiting ones."""
        return self._all("SELECT coalesce(sum(bytes), 0) AS n FROM clips WHERE status IN ('queued', 'checking', 'waiting')")[0]["n"]

    def add(self, clip_id, sha256, size, window):
        """Queue the clip whose file is already at path(clip_id)."""
        with self._changed:
            self._db.execute(
                "INSERT INTO clips (id, created_unix, sha256, bytes, window_from, window_to, status) VALUES (?, ?, ?, ?, ?, ?, 'queued')",
                (clip_id, int(self.now()), sha256, size, *(window or (None, None))))
            self._changed.notify()
        return self.get(clip_id)

    # ---- the work

    def start(self):
        self._recover()
        for i in range(limits.WORKERS):
            t = threading.Thread(target=self._work, name=f"check-{i}", daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self):
        """Let the checks in progress finish, then close."""
        with self._changed:
            self._stopping = True
            self._changed.notify_all()
        for t in self._threads:
            t.join()
        self._db.close()

    def _recover(self):
        """Put interrupted checks back in the queue, and delete files no open clip owns."""
        with self._changed:
            self._db.execute("UPDATE clips SET status = 'queued' WHERE status = 'checking'")
            open_ids = {r["id"] for r in self._db.execute("SELECT id FROM clips WHERE status IN ('queued', 'waiting')")}
        for f in self.files.iterdir():
            if f.name not in open_ids:
                f.unlink()

    def _claim(self):
        """Take the oldest clip that can be checked now, or None."""
        series, now = self.log.series(), int(self.now())
        if series is None:
            return None
        with self._changed:
            row = self._db.execute(
                """UPDATE clips SET status = 'checking', attempts = attempts + 1 WHERE id = (
                     SELECT id FROM clips WHERE status = 'queued' OR (status = 'waiting' AND
                       (json_extract(result, '$.log_needed_unix') <= ? OR created_unix + ? <= ?))
                     ORDER BY created_unix LIMIT 1) RETURNING *""",
                (series.end, limits.LOG_WAIT_MAX_S, now)).fetchone()
        return row and (row, series)

    def _work(self):
        while True:
            with self._changed:
                if self._stopping:
                    return
            job = self._claim()
            if job:
                self._run(*job)
                continue
            with self._changed:
                if not self._stopping:
                    self._changed.wait(POLL_S)

    def _run(self, row, series):
        if row["attempts"] > limits.MAX_ATTEMPTS:
            return self._finish(row, "failed", None)
        window = None if row["window_from"] is None else (row["window_from"], row["window_to"])
        try:
            result = check(self.path(row["id"]), row["created_unix"], window, series, self.policy)
        except Exception:
            print(f"clip {row['id']}: check failed\n{traceback.format_exc()}", file=sys.stderr, flush=True)
            return self._finish(row, "failed", None)
        if result["verdict"] == "not_found" and series.end < result["log_needed_unix"]:
            if self.now() < row["created_unix"] + limits.LOG_WAIT_MAX_S:
                with self._changed:
                    self._db.execute("UPDATE clips SET status = 'waiting', attempts = 0, result = ? WHERE id = ?", (json.dumps(result), row["id"]))
                return
            result["reason"] = "log_behind"
        self._finish(row, "done", result)

    def _finish(self, row, status, result):
        with self._changed:
            self._db.execute("UPDATE clips SET status = ?, result = ?, finished_unix = ? WHERE id = ?",
                             (status, None if result is None else json.dumps(result), int(self.now()), row["id"]))
        self.path(row["id"]).unlink(missing_ok=True)
