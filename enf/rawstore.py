"""Raw audio store: the keeper's ground truth, kept so readings can always be recomputed.

Layout of a store directory:
  <YYYYMMDDTHHMMSSZ>.flac   one segment of mono 16-bit audio (normally one UTC minute)
  <YYYYMMDDTHHMMSSZ>.ticks  frame-clocked segments only: source samples per USB frame (uint8)
  index.jsonl               one line per committed segment; a segment exists for readers only once
                            its line is committed (jsonl.py). Its files are on disk, under their
                            final names, before the line is written, so a committed line never
                            points at data a power cut lost

Index line (v2): {"v":2, "file", "t_start", "fs", "n", "continues", "device", "clock_offset_ms",
                  "tick_start", "tick_n", "timebase"}
  timebase   how a stored sample's time is measured before it is tied to UTC (timebase.py):
             {"kind":"sample","tick_hz":fs} or {"kind":"usb_frame","tick_hz":1000,"file",...}
  tick_start run-relative tick of the first sample; tick_n the segment's span in ticks
  t_start    wall time at tick_start: the intercept of a robust line through (tick, arrival time)
             pairs within the segment, so neither late callbacks nor the clock's rate error shift it
  continues  true if the first sample directly follows the previous segment's last sample with no
             samples lost; a run is a maximal chain of continuing segments
  clock_offset_ms  system clock minus NTP when the segment was captured (null if not measured)
A v1 line (no timebase) is sample-clocked, with tick_start its cumulative samples in the run.
"""
import datetime as dt
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from . import jsonl
from .timebase import SampleTimebase, segment_ticks

INDEX = "index.jsonl"
VERSION = 2
SEGMENT_S = 60
CLOCK_FIT_S = 3600      # trailing window for estimating the source's true sample rate


@dataclass(frozen=True)
class Segment:
    file: str
    t_start: float
    fs: int
    n: int
    continues: bool
    device: str
    clock_offset_ms: int | None
    tick_start: float
    tick_n: float
    timebase: dict
    v: int = VERSION

    @property
    def tick_hz(self):
        return self.timebase["tick_hz"]

    @property
    def t_end(self):
        """Wall time at the end of the segment, at the nominal tick rate (good to the tick clock's
        ppm: microseconds per minute)."""
        return self.t_start + self.tick_n / self.tick_hz

    @staticmethod
    def from_line(d, run_samples):
        """A segment from its index line. `run_samples`: stored samples earlier in its run, which is
        a v1 line's tick_start (v1 stores are sample-clocked)."""
        if d.get("v", 1) == 1:
            d = {"clock_offset_ms": None, **d, "v": VERSION, "tick_start": float(run_samples), "tick_n": float(d["n"]),
                 "timebase": {"kind": "sample", "tick_hz": d["fs"]}}
        return Segment(**d)


def stamp(t):
    return dt.datetime.fromtimestamp(round(t), dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def arrival_line(arrivals, tick_hz):
    """(t0, seconds per tick) of the line through (tick, arrival-time estimate) pairs, ticks relative
    to the segment's first: least squares after dropping points more than 5 robust sigmas off a
    first fit (late callbacks). Under a second of arrivals the slope is not measurable; the line then
    runs at the nominal rate, which only places the minute cut and never a later segment."""
    x = np.array([a[0] for a in arrivals], float)
    t = np.array([a[1] for a in arrivals], float)
    if x[-1] - x[0] < tick_hz:
        return float(np.median(t - x / tick_hz)), 1.0 / tick_hz
    dt, t0 = np.polyfit(x, t, 1)
    r = t - (t0 + dt * x)
    dev = np.abs(r - np.median(r))
    keep = dev <= 5 * 1.4826 * np.median(dev) + 1e-9
    dt, t0 = np.polyfit(x[keep], t[keep], 1)
    return float(t0), float(dt)


@dataclass(frozen=True)
class RateFit:
    """The source's tick rate (ticks per second of UTC) around a segment, from a line through segment
    start times against their ticks. uncertainty_ppm is the slope's standard error, from the
    residuals with a timing floor; infinite when there are too few segments to fit."""
    rate: float
    uncertainty_ppm: float

    def trusted(self, quality):
        return self.uncertainty_ppm <= quality.max_rate_uncertainty_ppm


class RawWriter:
    """Receives the decimated stream block by block and cuts it into UTC-minute segments.

    `timebase` places stored samples in ticks (timebase.py); the source reports (tick, wall time)
    arrival pairs with each block, which tie ticks to UTC (stage B)."""

    def __init__(self, directory, fs, device, clock_offset_ms=lambda: None, timebase=None):
        self.clock_offset_ms = clock_offset_ms  # called once per segment, as it is committed
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.fs, self.device = fs, device
        self.timebase = timebase or SampleTimebase(fs)
        self.f = None
        self.continuing = False   # whether the next segment continues the previous one
        self.minute_end = None    # UTC boundary that ends the open segment
        self.m = 0                # run-relative index of the next stored sample
        self._discard_partials()

    def _discard_partials(self):
        committed = set()
        for s in RawReader(self.dir).segments():
            committed.add(s.file)
            if "file" in s.timebase:
                committed.add(s.timebase["file"])
        for p in list(self.dir.glob("*.flac*")) + list(self.dir.glob("*.ticks*")):
            if p.name.replace(".part", "") not in committed:
                p.unlink()  # data without an index line was never committed

    @property
    def next_tick(self):
        """Tick of the next stored sample."""
        return float(self.timebase.ticks([self.m])[0])

    def feed(self, counts):
        """Per-frame source-sample counts for the block about to be appended (frame-clocked
        sources), so the timebase can place its samples."""
        self.timebase.feed(counts)

    def append(self, y, arrival):
        """y: stored samples continuing the stream; arrival: (tick, wall time) observed with them."""
        if self.f is None:
            self._open()
        self.arrivals.append((arrival[0] - self.seg_tick, arrival[1]))
        while len(y):
            k = min(len(y), self._room())
            if k == 0:  # this segment's minute is full: the next one covers the following minute
                self._close()
                self.continuing = True
                self.minute_end += SEGMENT_S
                self._open()
                self.arrivals.append((arrival[0] - self.seg_tick, arrival[1]))
                continue
            self.f.write(y[:k])
            self.m += k
            y = y[k:]

    def break_stream(self):
        """Samples were lost: the next segment starts a new run."""
        self._close()
        self.continuing = False
        self.minute_end = None
        self.m = 0
        self.timebase.reset()

    def close(self):
        self._close()

    def _open(self):
        self.m0 = self.m
        self.seg_tick = float(self.timebase.ticks([self.m0])[0])
        self.arrivals = []
        self.fitted_at = -1
        self.f = _Pending(self)

    def _line(self):
        """The open segment's arrival line, refitted every 100 arrivals."""
        if len(self.arrivals) >= self.fitted_at + 100 or self.fitted_at < 0:
            self.line, self.fitted_at = arrival_line(self.arrivals, self.timebase.tick_hz), len(self.arrivals)
        return self.line

    def _room(self):
        """Stored samples left before the stream reaches this segment's minute boundary."""
        t0, dt = self._line()
        if self.minute_end is None:  # first segment of a run ends at the next minute boundary
            self.minute_end = (np.floor(t0 / SEGMENT_S) + 1) * SEGMENT_S
        end_tick = self.seg_tick + (self.minute_end - t0) / dt
        return max(0, self.timebase.stored_before(end_tick) - self.m)

    def _close(self):
        if self.f is None:
            return
        f, self.f = self.f, None
        if self.m == self.m0:
            f.discard()
            return
        t0, _ = arrival_line(self.arrivals, self.timebase.tick_hz)
        name = stamp(t0)
        tb, sidecar = self.timebase.segment_meta(self.m0, self.m, f"{name}.ticks")
        end_tick = float(self.timebase.ticks([self.m])[0])
        f.commit(name, sidecar)
        seg = Segment(f"{name}.flac", round(t0, 6), self.fs, self.m - self.m0, self.continuing,
                      self.device, self.clock_offset_ms(), round(self.seg_tick, 6),
                      round(end_tick - self.seg_tick, 6), tb)
        jsonl.append(self.dir / INDEX, asdict(seg))
        self.timebase.trim(self.m)


class _Pending:
    """The open segment's audio file, named once its start time is known (at close)."""

    def __init__(self, writer):
        self.dir = writer.dir
        self.path = writer.dir / f"open-{id(self)}.flac.part"
        self.sf = sf.SoundFile(self.path, "w", writer.fs, 1, "PCM_16", format="FLAC")

    def write(self, y):
        self.sf.write(y)

    def discard(self):
        self.sf.close()
        self.path.unlink()

    def commit(self, name, sidecar):
        """Files on disk under their final names (data fsynced, then the renames) before the index
        line that makes them exist."""
        self.sf.close()
        jsonl.fsync(self.path)
        if sidecar is not None:
            part = self.dir / f"{name}.ticks.part"
            part.write_bytes(sidecar)
            jsonl.fsync(part)
            part.rename(self.dir / f"{name}.ticks")
        self.path.rename(self.dir / f"{name}.flac")
        jsonl.fsync(self.dir)


class RawReader:
    def __init__(self, directory):
        self.dir = Path(directory)

    def segments(self):
        p = self.dir / INDEX
        if not p.exists():
            return []
        out, run_samples = [], 0
        for line in jsonl.read(p):
            run_samples = run_samples if line["continues"] else 0
            out.append(Segment.from_line(line, run_samples))
            run_samples += line["n"]
        return out

    def audio(self, seg):
        x, fs = sf.read(self.dir / seg.file, dtype="float64")
        if fs != seg.fs or len(x) != seg.n:
            raise ValueError(f"{seg.file}: file does not match its index entry")
        return x

    def ticks(self, seg):
        """Run-relative tick of each of the segment's stored samples (stage A)."""
        counts = None
        if "file" in seg.timebase:
            counts = (self.dir / seg.timebase["file"]).read_bytes()
        t = segment_ticks(seg.timebase, seg.tick_start, seg.n, counts)
        if abs(t[0] - seg.tick_start) > 1e-3:
            raise ValueError(f"{seg.file}: its timeline does not start at its index tick_start")
        return t

    @staticmethod
    def runs(segments):
        runs = []
        for s in segments:
            if s.continues and runs:
                runs[-1].append(s)
            else:
                runs.append([s])
        return runs

    @staticmethod
    def rate_fits(run, quality, run_is_open):
        """One entry per segment of `run`: the RateFit to measure it with, or None while that is not
        known yet. Causal: a segment's fit uses only segments that start no later than it, over the
        trailing CLOCK_FIT_S, so a minute recomputed from raw later gets the same rate. The run's
        head (segments before its first trusted fit) uses that first trusted fit: None until it
        exists while the run is open; once the run is closed without one, the head keeps its own
        untrusted fits (its minutes are GAP)."""
        x = np.array([s.tick_start for s in run], float)
        t = np.array([s.t_start for s in run])
        fits = [trailing_fit(x[:i + 1], t[:i + 1], run[i].tick_hz, quality) for i in range(len(run))]
        first = next((i for i, f in enumerate(fits) if f.trusted(quality)), None)
        if first is None:
            return [None] * len(run) if run_is_open else fits
        return [fits[first]] * first + fits[first:]


def trailing_fit(ticks, t, tick_hz, quality):
    """RateFit at the last point of (segment tick_start, segment start time), over CLOCK_FIT_S."""
    near = t >= t[-1] - CLOCK_FIT_S
    x, y = ticks[near], t[near]
    if len(x) < 3:
        return RateFit(float(tick_hz), float("inf"))
    dt, t0 = np.polyfit(x - x[0], y, 1)
    resid = y - (t0 + dt * (x - x[0]))
    sigma = max(float(np.sqrt(np.sum(resid ** 2) / (len(x) - 2))), quality.rate_timing_floor_s)
    se = sigma / np.sqrt(np.sum((x - x.mean()) ** 2))
    return RateFit(1.0 / dt, float(se / dt * 1e6))
