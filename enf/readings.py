"""Minute records: the keeper's published unit and the rules they must meet (check_record).

  {"v":1, "minute_start_unix": int, "clock_offset_ms": int|null, "readings": [60 x int16]}

readings[i] is the reading centred on second minute_start_unix + i, as an int16 delta from 60.000 Hz
in 0.1 mHz units; GAP (0x7FFF) where there is no trusted reading. Matching reads these quantized
values, so a result can be recomputed from the stored records.
The keeper stores them as data/keeper/minutes/<YYYYMMDD>.jsonl, one line per finalized minute, in
time order. `enf pack` turns these files into the reference series `enf search` reads.
"""
import datetime as dt
from pathlib import Path

import numpy as np

from . import jsonl
from .config import DEFAULT_QUALITY, GAP, INT16_MIN, MINUTE_RECORD_VERSION, NOMINAL_HZ, READING_UNIT_HZ


RECORD_FIELDS = {"v", "minute_start_unix", "clock_offset_ms", "readings"}


def quantize(f_hz):
    """Hz (NaN = no reading) -> int16 deltas with GAP."""
    f = np.asarray(f_hz, float)
    q = np.round((f - NOMINAL_HZ) / READING_UNIT_HZ)
    out = np.full(f.shape, GAP, dtype=np.int64)
    ok = ~np.isnan(q) & (q > INT16_MIN - 1) & (q < GAP)
    out[ok] = q[ok]
    return out.astype(int)


def dequantize(q):
    q = np.asarray(q)
    return np.where(q == GAP, np.nan, NOMINAL_HZ + q * READING_UNIT_HZ)


def minute_record(minute_start, f_hz_60, clock_offset_ms, quality=DEFAULT_QUALITY):
    """A minute record. A minute captured while the clock was off by more than the quality policy
    allows, or by an unknown amount, has no trusted reading: its timing may be wrong at the scale the
    readings resolve. The offset is recorded when it fits an int16 (GAP is reserved for unknown)."""
    off = None if clock_offset_ms is None else int(clock_offset_ms)
    readings = quantize(f_hz_60)
    if off is None or abs(off) > quality.max_clock_offset_ms:
        readings = np.full(len(readings), GAP)
    if off is not None and not INT16_MIN <= off < GAP:
        off = None
    return {"v": MINUTE_RECORD_VERSION, "minute_start_unix": int(minute_start),
            "clock_offset_ms": off, "readings": [int(r) for r in readings]}


def check_record(r):
    """r, or ValueError saying how it is not a minute record."""
    def whole(x, lo, hi):
        return isinstance(x, int) and not isinstance(x, bool) and lo <= x <= hi

    if not isinstance(r, dict):
        raise ValueError("not a minute record: not an object")
    if set(r) != RECORD_FIELDS:
        raise ValueError(f"not a minute record: fields {sorted(r)}, expected {sorted(RECORD_FIELDS)}")
    if not whole(r["v"], MINUTE_RECORD_VERSION, MINUTE_RECORD_VERSION):
        raise ValueError(f"not a minute record: version {r['v']!r}, expected {MINUTE_RECORD_VERSION}")
    start, offset, readings = r["minute_start_unix"], r["clock_offset_ms"], r["readings"]
    if not whole(start, 0, 2 ** 63 - 1) or start % 60:
        raise ValueError(f"not a minute record: minute_start_unix {start!r} is not a minute start")
    if offset is not None and not whole(offset, INT16_MIN, GAP - 1):
        raise ValueError(f"not a minute record: clock_offset_ms {offset!r} is not null or an int16 below GAP")
    if not isinstance(readings, list) or len(readings) != 60 or not all(whole(x, INT16_MIN, GAP) for x in readings):
        raise ValueError("not a minute record: readings must be 60 int16 values")
    return r


class MinuteStore:
    """The keeper's append-only directory of minute records, one JSONL file per UTC day, committed
    line by line so a power cut loses at most the minute being written (jsonl.py)."""

    def __init__(self, directory):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)

    def _file(self, minute_start):
        return self.dir / (dt.datetime.fromtimestamp(minute_start, dt.timezone.utc).strftime("%Y%m%d") + ".jsonl")

    def last_minute(self):
        files = sorted(self.dir.glob("*.jsonl"))
        for p in reversed(files):
            lines = jsonl.read(p)
            if lines:
                return lines[-1]["minute_start_unix"]
        return None

    def append(self, record):
        last = self.last_minute()
        if last is not None and record["minute_start_unix"] <= last:
            raise ValueError(f"minute {record['minute_start_unix']} is not after {last}")
        jsonl.append(self._file(record["minute_start_unix"]), record)

    def records(self):
        for p in sorted(self.dir.glob("*.jsonl")):
            yield from jsonl.read(p)
