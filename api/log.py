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
    """The reference series over every minute in `directory`. Each day's file is parsed only when it
    changes, and kept as its int16 readings: a new minute costs one day's parsing however long the log."""

    def __init__(self, directory, start_unix=limits.LOG_START_UNIX):
        self.dir, self.start = Path(directory), start_unix
        self._lock = threading.Lock()
        self._days = {}              # path -> (stat key, the day's Series or None)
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
            days[path] = old if old and old[0] == key else (key, self._day(path))
        if days.keys() == self._days.keys() and all(days[p] is self._days[p] for p in days):
            return
        parts = [day for _, day in days.values() if day]
        self._series = Series.join(parts) if parts else None
        self._days = days

    def _day(self, path):
        records = [r for r in jsonl.read(path) if r["minute_start_unix"] >= self.start]
        return Series.from_records(records) if records else None


def stale(series, now):
    return series is None or now - series.end > limits.LOG_STALE_S
