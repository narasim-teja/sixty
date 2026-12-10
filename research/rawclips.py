"""The keeper's own raw audio, as a source of real clips with independently known times.

The signal layer's calibration test cuts synthetic clips from a synthetic grid; METHOD's real
calibration used private recordings that cannot be replayed from this repo. This module makes a
replayable real version out of the Mac keeper's store (``data/keeper/raw``): 6.2 h of antenna audio
through the same estimator the product uses, with each segment's start pinned by the capture index
to the millisecond and chained into runs by the index's ``continues`` flag.

The Pi's raw FLACs are not backed up on the Mac, so this runs on the Mac store only. The Pi's raw
index is still read, for the timing era of a minute (sample clock vs USB frame).
"""
import json
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import soundfile as sf

from enf.audio import DECODE_FS

INDEX = "index.jsonl"


# ---------------------------------------------------------------- the raw index

def load_index(path):
    """Index lines, in time order, as parsed JSON objects."""
    rows = []
    with open(path) as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    rows.sort(key=lambda r: r["t_start"])
    return rows


def timing_kind(row):
    """How a segment's samples are placed in time: usb_frame (the Pi's per-frame clock) or
    sample_clocked (a v1 line, or a v2 line whose timebase is the sample clock)."""
    if row.get("v", 1) == 1:
        return "sample_clocked"
    kind = (row.get("timebase") or {}).get("kind", "sample")
    return "usb_frame" if kind == "usb_frame" else "sample_clocked"


def eras(rows):
    """[(t_start, t_end, kind), ...] in time order, for era lookups by UTC second."""
    out = [(float(r["t_start"]), float(r["t_start"]) + r["n"] / r["fs"], timing_kind(r)) for r in rows]
    out.sort()
    return out


def era_at(era_list, t):
    """The timing era covering UTC second ``t`` (float), or None outside every segment."""
    import bisect
    starts = [e[0] for e in era_list]
    i = bisect.bisect_right(starts, t) - 1
    if i < 0:
        return None
    lo, hi, kind = era_list[i]
    return kind if lo <= t < hi else None


def era_counts(era_list):
    counts = {"sample_clocked": 0, "usb_frame": 0}
    for _, _, kind in era_list:
        counts[kind] = counts.get(kind, 0) + 1
    return counts


# ---------------------------------------------------------------- runs and windows

@dataclass
class RawRun:
    """One unbroken stretch of keeper audio: its segments' PCM concatenated in capture order, with
    the segment starts fitted by a line against cumulative samples, so a window's UTC start is
    known even though the sound card runs ~100 ppm off nominal."""
    name: str
    directory: Path
    segments: tuple            # {"file": str, "t_start": float, "n": int, "fs": int}, in order
    n_samples: int
    t_at_0: float              # UTC seconds at PCM sample 0
    s_per_sample: float        # UTC seconds per PCM sample (≈ 1/8000, off by the card's ppm)
    _pcm: np.ndarray = field(default=None, repr=False, compare=False)

    @property
    def t_end(self):
        return self.t_at_0 + self.s_per_sample * self.n_samples

    def pcm(self):
        """The run's mono float32 samples, decoded once and cached."""
        if self._pcm is None:
            parts = []
            for seg in self.segments:
                x, fs = sf.read(self.directory / seg["file"], dtype="float32", always_2d=False)
                if fs != DECODE_FS:
                    raise ValueError(f"{seg['file']}: stored at {fs} Hz, expected {DECODE_FS}")
                parts.append(np.asarray(x, np.float32).reshape(-1))
            joined = np.concatenate(parts) if parts else np.zeros(0, np.float32)
            if len(joined) != self.n_samples:
                raise ValueError(f"{self.name}: index says {self.n_samples} samples, store has {len(joined)}")
            self._pcm = joined
        return self._pcm

    def unload(self):
        self._pcm = None


def _run_rows(rows, raw_dir, break_on_missing):
    """Index rows grouped into runs: a row continues the current run only when the index says so and
    the previous run's files are all present (a missing FLAC is a hole, not a splice)."""
    runs, cur = [], []
    for row in rows:
        file = raw_dir / row["file"]
        missing = break_on_missing and not file.exists()
        if not cur or not row.get("continues", False) or missing:
            if cur:
                runs.append(cur)
            cur = [] if missing else [row]
        else:
            cur.append(row)
    if cur:
        runs.append(cur)
    return runs


def load_runs(index_path, raw_dir, break_on_missing=True):
    """The keeper store's runs, longest first. Each run's start line is a least-squares fit of the
    segments' pinned start times against cumulative samples; a single-segment run is placed at its
    segment's own start."""
    rows = load_index(index_path)
    out = []
    for i, group in enumerate(_run_rows(rows, Path(raw_dir), break_on_missing)):
        cum, xs, ys = 0, [], []
        for row in group:
            xs.append(cum)
            ys.append(float(row["t_start"]))
            cum += int(row["n"])
        if len(xs) >= 2:
            slope, intercept = np.polyfit(xs, ys, 1)
        else:
            slope, intercept = 1.0 / DECODE_FS, ys[0]
        segments = tuple({"file": r["file"], "t_start": float(r["t_start"]),
                          "n": int(r["n"]), "fs": int(r["fs"])} for r in group)
        out.append(RawRun(name=f"run{i}", directory=Path(raw_dir), segments=segments,
                          n_samples=cum, t_at_0=float(intercept), s_per_sample=float(slope)))
    out.sort(key=lambda r: -r.n_samples)
    for i, run in enumerate(out):
        run.name = f"run{i}"
    return out


def windows(run, length_s, stride_s=None):
    """Non-overlapping ``length_s`` windows across a run, each with its true UTC start.

    ``stride_s`` defaults to the window length (every window, no overlap); a larger stride samples
    the run. Overlap is deliberately not offered: overlapping clips are the same audio, and a
    calibration count built from them would overstate how many independent trials ran."""
    stride_s = length_s if stride_s is None else stride_s
    fs = DECODE_FS
    n, step = int(round(length_s * fs)), int(round(stride_s * fs))
    return [SimpleNamespace(run=run.name, offset_sample=off, length_s=length_s,
                            true_start=run.t_at_0 + run.s_per_sample * off)
            for off in range(0, run.n_samples - n + 1, step)]


def utc_rate_clip(x, s_per_sample):
    """A window at the card's true rate -> 8000 samples per UTC second, keeping the window's first
    sample as sample 0, so clip second c is UTC (first sample) + c.

    ffmpeg rate-corrects a container's audio to 8 kHz against its timestamps; slicing a raw store
    bypasses that, and a card 100 ppm fast would then read every clip 6 mHz low, past the search's
    5 mHz level tolerance. The keeper corrects the same rate when it measures its own minutes; a
    clip built from its audio has to be corrected the same way or it is not the same signal."""
    scale = s_per_sample * DECODE_FS              # output samples per input sample (~1 + ppm)
    if abs(scale - 1.0) < 1e-12:
        return np.asarray(x, np.float32)
    m = max(int(round(len(x) * scale)), 1)
    idx = np.arange(m) / scale                    # input position of each 1/8000 s output step
    return np.interp(idx, np.arange(len(x)), x).astype(np.float32)
