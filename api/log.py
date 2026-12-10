"""The keeper's log as the API reads it: the directory of minute-record files the Pi's sync fills."""
import sys
import threading
import time
from pathlib import Path

from enf import jsonl
from enf.series import Series

from . import limits

RECHECK_S = 5


class Log:
    """The reference series over every minute in `directory`, re-read when its files change."""

    def __init__(self, directory, start_unix=limits.LOG_START_UNIX):
        self.dir, self.start = Path(directory), start_unix
        self._lock = threading.Lock()
        self._days = {}              # path -> (stat key, records)
        self._series = None
        self._checked = -RECHECK_S

    def series(self):
        """The current Series, or None while there is no trusted minute. A damaged file is reported and
        the last good series kept: the log then stops advancing, which `stale` shows."""
        with self._lock:
            if time.monotonic() - self._checked >= RECHECK_S:
                self._checked = time.monotonic()
                try:
                    self._refresh()
                except (OSError, ValueError) as e:
                    print(f"log: keeping the last good series: {e}", file=sys.stderr, flush=True)
            return self._series

    def _refresh(self):
        days = {}
        for path in sorted(self.dir.glob("*.jsonl")):
            stat = path.stat()
            key = (stat.st_mtime_ns, stat.st_size)
            old = self._days.get(path)
            days[path] = old if old and old[0] == key else (key, jsonl.read(path))
        if days == self._days:
            return
        records = [r for _, day in days.values() for r in day if r["minute_start_unix"] >= self.start]
        self._series = Series.from_records(records) if records else None
        self._days = days


def stale(series, now):
    return series is None or now - series.end > limits.LOG_STALE_S
