"""The reference: one keeper's readings as one int16 per UTC second.

  offset 0   magic b"SXTYREF1"
  offset 8   keeper id (8 bytes)
  offset 16  t0: int64 LE, minute start, the UTC second of reading 0
  offset 24  settled_unix: int64 LE, minute start: every minute before it is final
  offset 32  readings: int16 LE per second (0.1 mHz from 60 Hz), GAP where there is none

`enf pack` builds the file from minute-record JSONL files (the keeper's line format), and `enf search
--reference FILE` memory-maps it, so a search over weeks of log reads no JSON. The API builds its
series in memory, a day at a time (api/log.py).
"""
import json
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import GAP, READING_UNIT_HZ
from .readings import check_record, dequantize

MAGIC = b"SXTYREF1"
HEADER = struct.Struct("<8s8sqq")
READINGS_PER_MINUTE = 60


class ReferenceInputError(ValueError):
    """The reference input is malformed: the caller's mistake, not the clip's."""


@dataclass
class Series:
    """t0: UTC second of q[0] (a minute start). q: int16 readings per second, GAP where there is none
    (a memory map when read from a file). settled_unix: every minute before it is final."""
    keeper_id: bytes
    t0: int
    settled_unix: int
    q: np.ndarray

    @property
    def end(self):
        """The UTC second after the last reading in the series."""
        return self.t0 + len(self.q)

    def hz(self, first=None, last=None):
        """Readings in Hz (NaN where GAP) for seconds [first, last), clipped to the series."""
        a = self.t0 if first is None else max(first, self.t0)
        b = self.end if last is None else min(last, self.end)
        return dequantize(np.asarray(self.q[a - self.t0:max(a, b) - self.t0]))

    def mhz(self, first, last):
        """Readings in mHz from 60 Hz for seconds [first, last), NaN where GAP or outside the series."""
        out = np.full(max(last - first, 0), np.nan)
        a, b = max(first, self.t0), min(last, self.end)
        if b > a:
            q = np.asarray(self.q[a - self.t0:b - self.t0])
            out[a - first:b - first] = np.where(q == GAP, np.nan, q * (READING_UNIT_HZ * 1000))
        return out

    def minutes_with_readings(self):
        """Starts of the minutes holding at least one reading, ascending."""
        n = len(self.q) // READINGS_PER_MINUTE
        have = np.zeros(n, bool)
        step = 1 << 16
        for i in range(0, n, step):
            j = min(i + step, n)
            block = np.asarray(self.q[i * READINGS_PER_MINUTE:j * READINGS_PER_MINUTE]).reshape(j - i, READINGS_PER_MINUTE)
            have[i:j] = (block != GAP).any(axis=1)
        return self.t0 + READINGS_PER_MINUTE * np.flatnonzero(have)

    @classmethod
    def read(cls, path):
        """The series in `path`, memory-mapped. Raises ReferenceInputError if it is not one."""
        try:
            with open(path, "rb") as fh:
                head = fh.read(HEADER.size)
            size = Path(path).stat().st_size
        except OSError as e:
            raise ReferenceInputError(f"cannot read reference {path}: {e}") from None
        if len(head) < HEADER.size:
            raise ReferenceInputError(f"{path}: too short for a reference series header")
        magic, keeper_id, t0, settled = HEADER.unpack(head)
        if magic != MAGIC:
            raise ReferenceInputError(f"{path}: not a reference series (magic {magic!r})")
        if t0 % 60 or settled % 60:
            raise ReferenceInputError(f"{path}: t0 {t0} and settled_unix {settled} must be minute starts")
        if (size - HEADER.size) % 2:
            raise ReferenceInputError(f"{path}: an odd number of reading bytes")
        n = (size - HEADER.size) // 2
        q = np.memmap(path, dtype="<i2", mode="r", offset=HEADER.size, shape=(n,)) if n else np.zeros(0, "<i2")
        return cls(keeper_id, t0, settled, q)

    def write(self, path):
        with open(path, "wb") as fh:
            fh.write(HEADER.pack(MAGIC, self.keeper_id, self.t0, self.settled_unix))
            fh.write(np.asarray(self.q, "<i2").tobytes())

    @classmethod
    def from_records(cls, records, keeper_id=bytes(8), settled_unix=None):
        """A series from minute records (checked, strictly ascending, absent minutes GAP).
        settled_unix defaults to the end of the last minute: every given minute is final."""
        recs = [_checked(r, i) for i, r in enumerate(records)]
        if not recs:
            raise ReferenceInputError("reference has no minutes")
        starts = np.array([r["minute_start_unix"] for r in recs])
        if np.any(np.diff(starts) <= 0):
            i = int(np.argmax(np.diff(starts) <= 0)) + 1
            raise ReferenceInputError(f"record {i}: minute {starts[i]} is not after {starts[i - 1]}")
        t0 = int(starts[0])
        q = np.full(int(starts[-1]) + READINGS_PER_MINUTE - t0, GAP, dtype="<i2")
        for r in recs:
            i = r["minute_start_unix"] - t0
            q[i:i + READINGS_PER_MINUTE] = r["readings"]
        return cls(bytes(keeper_id), t0, int(starts[-1]) + 60 if settled_unix is None else settled_unix, q)

    @classmethod
    def join(cls, parts):
        """One series from several of the same keeper's, strictly ascending, GAP between them."""
        for a, b in zip(parts, parts[1:]):
            if b.t0 < a.end:
                raise ReferenceInputError(f"the series starting at {b.t0} overlaps the one ending at {a.end}")
        t0 = parts[0].t0
        q = np.full(parts[-1].end - t0, GAP, dtype="<i2")
        for p in parts:
            q[p.t0 - t0:p.end - t0] = p.q
        return cls(parts[0].keeper_id, t0, parts[-1].settled_unix, q)


def read_jsonl(paths):
    """Minute records from JSONL files, in file order. Raises ReferenceInputError on a malformed line."""
    for path in paths:
        try:
            with open(path) as fh:
                for n, line in enumerate(fh, 1):
                    if line.strip():
                        try:
                            yield json.loads(line)
                        except json.JSONDecodeError as e:
                            raise ReferenceInputError(f"{path}:{n}: not JSON: {e}") from None
        except OSError as e:
            raise ReferenceInputError(f"cannot read {path}: {e}") from None


def _checked(r, i):
    try:
        return check_record(r)
    except ValueError as e:
        raise ReferenceInputError(f"record {i}: {e}") from None
