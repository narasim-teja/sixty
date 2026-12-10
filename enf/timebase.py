"""Timebases: what a stored sample's time is measured in, before it is tied to UTC.

Time is resolved in two stages (docs/keeper-timing.md, "Keeper timing: every sample timed by its USB
frame"):

  Stage A  stored sample -> tick, exact, no fitted parameter (this module)
  Stage B  tick -> UTC, fitted from arrival times (rawstore.arrival_line, RateFit)

A tick is the steadiest clock a source offers:

  SampleTimebase    the source's own sample clock (a card with its own crystal: the Mac). One tick
                    per stored sample.
  UsbFrameTimebase  the USB host's 1 kHz frame clock. Some cards (adaptive-mode PCM2902s on a Pi 5)
                    produce samples on a clock that hunts around the host's USB timing: 47, 48 or 49
                    source samples per frame. Each packet reports how many samples the card made in
                    that frame, so every source sample is placed in frame time exactly, to within one
                    source sample, without fitting anything.

Both are per run: a run break resets them. Positions are run-relative throughout.
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class SampleTimebase:
    """One tick per stored sample."""
    fs: int

    kind = "sample"

    @property
    def tick_hz(self):
        return self.fs

    def reset(self):
        pass

    def feed(self, counts):
        if counts is not None:
            raise ValueError("a sample-clocked source has no per-frame counts")

    def ticks(self, m):
        """Ticks of run-relative stored-sample indices m."""
        return np.asarray(m, float)

    def stored_before(self, tick):
        """Number of run-relative stored samples whose tick is below `tick`."""
        return int(np.ceil(tick))

    def segment_meta(self, m0, m1, name):
        """Index fields for stored samples [m0, m1); no sidecar."""
        return {"kind": "sample", "tick_hz": self.fs}, None

    def trim(self, m0):
        pass


class UsbFrameTimebase:
    """Frame-clocked timing for a stream decimated from `src_fs` (source) to `fs` (stored).

    Stored sample m sits at source position pos(m) = ratio * m - delay (run-relative source samples,
    `delay` the decimator's group delay). Frame k covers source positions [C[k], C[k+1]), C the
    cumulative per-frame counts; within a frame, positions are spread evenly in time.
    """
    kind = "usb_frame"
    tick_hz = 1000

    def __init__(self, src_fs, fs, delay):
        if src_fs % fs:
            raise ValueError("the source rate must be a whole multiple of the stored rate")
        self.src_fs, self.fs, self.ratio, self.delay = src_fs, fs, src_fs // fs, delay
        self.reset()

    def reset(self):
        self.frame0 = 0                      # run-relative frame index of counts[0]
        self.src0 = 0                        # source position at the start of frame0
        self.counts = np.zeros(0, np.uint8)  # source samples per frame, from frame0

    @property
    def frames(self):
        """Frames seen in this run (the tick at the end of the newest frame)."""
        return self.frame0 + len(self.counts)

    def feed(self, counts):
        if counts is None:
            raise ValueError("a frame-clocked source must report per-frame counts")
        self.counts = np.concatenate([self.counts, np.asarray(counts, np.uint8)])

    def _knots(self):
        c = self.src0 + np.concatenate([[0], np.cumsum(self.counts, dtype=np.int64)])
        return c, self.frame0 + np.arange(len(c), dtype=float)

    def ticks(self, m):
        pos = self.ratio * np.asarray(m, float) - self.delay
        return frame_ticks(pos, *self._knots(), self.src_fs / self.tick_hz, self.delay)

    def stored_before(self, tick):
        c, f = self._knots()
        pos = np.interp(tick, f, c, left=c[0] + (tick - f[0]) * self.src_fs / self.tick_hz,
                        right=c[-1] + (tick - f[-1]) * self.src_fs / self.tick_hz)
        return int(np.ceil((pos + self.delay) / self.ratio))

    def segment_meta(self, m0, m1, name):
        """Index fields and sidecar bytes covering stored samples [m0, m1): the counts of every frame
        their positions touch, so the segment's timeline needs no other file."""
        lo = self.ratio * m0 - self.delay
        hi = self.ratio * (m1 - 1) - self.delay
        c, _ = self._knots()
        k0 = max(int(np.searchsorted(c, lo, side="right")) - 1, 0)
        k1 = min(int(np.searchsorted(c, hi, side="right")), len(self.counts))
        meta = {"kind": "usb_frame", "tick_hz": self.tick_hz, "file": name,
                "frame0": int(self.frame0 + k0), "src0": int(c[k0]), "pos0": int(lo),
                "src_per_sample": self.ratio, "src_fs": self.src_fs, "delay": self.delay}
        return meta, self.counts[k0:k1].tobytes()

    def trim(self, m0):
        """Forget frames wholly before stored sample m0 (the open segment's first)."""
        c, _ = self._knots()
        k = max(int(np.searchsorted(c, self.ratio * m0 - self.delay, side="right")) - 2, 0)
        self.frame0 += k
        self.src0 = int(c[k])
        self.counts = self.counts[k:]


def frame_ticks(pos, c, f, src_per_tick, delay):
    """Frame time of source positions `pos`, given knots (c[k] source position at frame f[k]).
    Positions up to the decimator's group delay (plus a frame) outside the knots, which a run's first
    stored samples are, extend at the nominal rate; anything further out is a store that does not
    describe its own audio."""
    pos = np.asarray(pos, float)
    if len(c) < 2:
        raise ValueError("no frames to place samples in")
    reach = delay + src_per_tick
    if pos.size and (pos.min() < c[0] - reach - 1e-9 or pos.max() > c[-1] + reach + 1e-9):
        raise ValueError("sample positions fall outside the recorded frames")
    t = np.interp(pos, c, f)
    t = np.where(pos < c[0], f[0] + (pos - c[0]) / src_per_tick, t)
    return np.where(pos > c[-1], f[-1] + (pos - c[-1]) / src_per_tick, t)


def segment_ticks(meta, tick_start, n, counts):
    """Ticks of a stored segment's n samples from its index `timebase` entry (and sidecar counts)."""
    if meta["kind"] == "sample":
        return tick_start + np.arange(n, dtype=float)
    c = meta["src0"] + np.concatenate([[0], np.cumsum(np.frombuffer(counts, np.uint8), dtype=np.int64)])
    f = meta["frame0"] + np.arange(len(c), dtype=float)
    pos = meta["pos0"] + meta["src_per_sample"] * np.arange(n, dtype=float)
    return frame_ticks(pos, c, f, meta["src_fs"] / meta["tick_hz"], meta["delay"])
