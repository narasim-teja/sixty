"""Keeper measurement: raw store -> finalized minute records.

finalize() is stateless. It reads the raw store, works out which minutes after the last stored one
can no longer change, computes them from the raw audio and appends them. A minute is final once the
store holds audio past the last moment any of its readings could use and the tick clock's rate for
that audio is known (rawstore.RawReader.rate_fits), so a reading is never written before all of its
inputs exist. Gaps (outages, lost samples, audio whose rate is not trusted) become GAP readings.

Audio reaches the estimator on a grid evenly spaced in ticks (uniform_chunks): each stored sample's
tick comes from its segment's timeline (stage A, exact), and the tick clock's rate ties the grid to
UTC (stage B). For a sample-clocked store the grid is the stored samples themselves.
"""
import numpy as np

from .config import DEFAULT_ESTIMATOR, DEFAULT_QUALITY
from .estimator import StreamingEstimator
from .rawstore import RawReader
from .readings import minute_record


def finalize(raw_dir, store, cfg=DEFAULT_ESTIMATOR, quality=DEFAULT_QUALITY):
    """Append every newly final minute to `store`; return the records appended."""
    reader = RawReader(raw_dir)
    segs = reader.segments()
    if not segs:
        return []
    runs = reader.runs(segs)
    fits = [reader.rate_fits(run, quality, run_is_open=k == len(runs) - 1) for k, run in enumerate(runs)]
    unknown = [s.t_start for run, fs in zip(runs, fits) for s, f in zip(run, fs) if f is None]
    available = min([max(s.t_end for s in segs)] + unknown)   # audio up to here can be measured
    last = store.last_minute()
    first = last + 60 if last is not None else int(np.floor(segs[0].t_start / 60) * 60)
    horizon = available - cfg.win_s / 2 - cfg.edge_s - cfg.hop_s
    final_until = int(np.floor((horizon + 1) / 60) * 60)  # minutes [first, final_until) are final
    if final_until <= first:
        return []

    t = np.arange(first, final_until)
    f = np.full(len(t), np.nan)
    for run, run_fits in zip(runs, fits):
        for stretch in trusted_stretches(run, run_fits, quality):
            near = [(seg, fit) for seg, fit in stretch
                    if seg.t_end >= first - cfg.win_s and seg.t_start <= final_until + cfg.win_s]
            if not near:
                continue
            est = StreamingEstimator(near[0][0].fs, 60, cfg, quality, emit_after=first - cfg.hop_s)
            for x, t0, fs_eff in uniform_chunks(reader, near):
                est.push(x, t0, fs_eff)
            r = est.take()
            idx = np.round(r.t).astype(int) - first
            keep = (idx >= 0) & (idx < len(t))
            f[idx[keep]] = r.f[keep]

    records = [minute_record(m, f[m - first:m - first + 60], clock_offset_at(segs, m))
               for m in range(first, final_until, 60)]
    for rec in records:
        store.append(rec)
    return records


def uniform_chunks(reader, stretch):
    """The audio of consecutive segments (seg, fit) of one run, on a grid evenly spaced in ticks
    (fs / tick_hz samples per tick, grid points on whole multiples of that step in the run's tick
    time, so a stretch started at any segment yields the same samples). Yields one chunk per
    segment: (samples, wall time of the first, effective sample rate)."""
    x = np.concatenate([reader.audio(seg) for seg, _ in stretch])
    tau = np.concatenate([reader.ticks(seg) for seg, _ in stretch])
    seg0 = stretch[0][0]
    per_tick = seg0.fs / seg0.tick_hz
    bounds = [seg.tick_start for seg, _ in stretch[1:]] + [tau[-1] + 1 / per_tick / 2]
    j = int(np.ceil(tau[0] * per_tick - 1e-9))
    for (seg, fit), end in zip(stretch, bounds):
        j1 = int(np.ceil(end * per_tick - 1e-9))
        grid = np.arange(j, j1) / per_tick
        if len(grid):
            yield (np.interp(grid, tau, x), seg.t_start + (grid[0] - seg.tick_start) / fit.rate,
                   fit.rate * per_tick)
        j = j1


def trusted_stretches(run, fits, quality):
    """Maximal stretches of consecutive segments of `run` whose rate is trusted, as (segment, fit)
    pairs. Audio between them is not measured, so no reading's window spans an untrusted rate."""
    out, cur = [], []
    for seg, fit in zip(run, fits):
        if fit is not None and fit.trusted(quality):
            cur.append((seg, fit))
        elif cur:
            out.append(cur)
            cur = []
    return out + [cur] if cur else out


def clock_offset_at(segs, minute_start):
    """Clock offset recorded with the audio covering most of the minute (None if none was)."""
    def overlap(s):
        return min(s.t_end, minute_start + 60) - max(s.t_start, minute_start)
    covering = [s for s in segs if overlap(s) > 0]
    return max(covering, key=overlap).clock_offset_ms if covering else None
