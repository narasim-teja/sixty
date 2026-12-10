"""Trace-level splice / discontinuity analysis. Numbers only: verdicts are decided in TS.

Given where a clip was placed in the keeper's log, report how the clip's residuals change along its
length, so an edit inside an otherwise matched clip can be seen and located:

  * **level jump** — the residual mean before vs after each split. A join between recordings made
    with different device clocks (or an insertion from elsewhere) shifts the level.
  * **local time-offset profile** — each short window of the clip is also allowed to fit the keeper
    at a different time (up to +/- max_offset_s from the found start). Windows that fit much better
    away from the found start are recorded with their preferred offset. A clean clip's windows all
    prefer the found start; a clip assembled from two times produces two clusters.

This is the roadmap's "trace-level splice" item: it needs only the clip's estimator readings and the
keeper series, not the Pi's raw audio. Thresholds are SplicePolicy (config.py) and provisional.
The analysis is deliberately not part of the `enf` command line yet: that waits until the thresholds
are calibrated on real joins.
"""
import numpy as np

from .config import DEFAULT_SPLICE, SplicePolicy
from .search import clip_vector


def _full_rms(cw, rows):
    """rms of the clip window minus each candidate reference row, NaN where a row is not fully
    readable. Only fully-covered rows compare fairly."""
    d = rows - cw
    count = np.isfinite(d).sum(axis=1)
    total = np.nansum(d * d, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(count == len(cw), np.sqrt(total / count), np.nan)


def level_jump(residual, min_side):
    """Largest |mean after - mean before| over splits, and where it happens. residual: per-second
    clip minus keeper at the found start (NaN invalid)."""
    d = np.asarray(residual, float)
    n = len(d)
    finite = np.isfinite(d)
    values = np.where(finite, d, 0.0)
    cum_v = np.concatenate([[0.0], np.cumsum(values)])
    cum_n = np.concatenate([[0], np.cumsum(finite)])
    splits = np.arange(0, n + 1)
    left_n, right_n = cum_n[splits], cum_n[n] - cum_n[splits]
    ok = (left_n >= min_side) & (right_n >= min_side)
    if not ok.any():
        return 0.0, None
    with np.errstate(invalid="ignore", divide="ignore"):
        left = cum_v[splits] / np.maximum(left_n, 1)
        right = (cum_v[n] - cum_v[splits]) / np.maximum(right_n, 1)
        jumps = np.where(ok, np.abs(right - left), -1.0)
    i = int(np.argmax(jumps))
    return float(jumps[i]), int(splits[i])


def offset_profile(clip, ref_ext, origin_offset_s, policy=DEFAULT_SPLICE):
    """For each clip window: the reference offset it prefers and how well it fits there and at the
    found start. ref_ext covers [found + origin - max_offset, found + origin + n + max_offset);
    origin_offset_s is the ref_ext start's offset from the found start (normally -max_offset_s).
    A window is `confident` when moving to its preferred offset improves rms by offset_gain_mhz —
    i.e. it genuinely wants to be elsewhere, rather than wandering on a flat grid."""
    win, hop, max_off = policy.window_s, policy.hop_s, policy.max_offset_s
    n = len(clip)
    offsets = np.arange(-max_off, max_off + 1)
    out = []
    for w in range(0, n - win + 1, hop):
        cw = clip[w:w + win]
        if not np.all(np.isfinite(cw)):
            continue                     # a gap in the window: nothing fair to compare
        # ref_ext[i] is the keeper at found + origin_offset_s + i
        # window w at offset o wants keeper seconds [found + w + o, +win)
        starts = w + offsets - origin_offset_s
        if starts[0] < 0 or starts[-1] + win > len(ref_ext):
            continue
        rows = np.stack([ref_ext[j:j + win] for j in starts])
        rms = _full_rms(cw, rows)
        if not np.isfinite(rms[max_off]):
            continue                     # no keeper data at the found start for this window
        good = np.flatnonzero(np.isfinite(rms))
        if len(good) == 0:
            continue
        best = int(good[np.argmin(rms[good])])
        at_zero = float(rms[max_off])
        out.append({
            "rel_s": int(w),
            "offset_s": int(offsets[best]),
            "rms_mhz": float(rms[best]),
            "rms_at_0_mhz": at_zero,
            "confident": bool(at_zero - float(rms[best]) >= policy.offset_gain_mhz),
        })
    return out


def sustained_runs(profile, policy=DEFAULT_SPLICE):
    """Stretches of the clip that prefer one reference time: windows taken in clip order, each
    joining a run whose last window is at most policy.max_run_gap_hops hops earlier and preferred a
    time within cluster_tol_s of it (so one wandering window does not cut a run, but windows spread
    across the clip never form one). A run counts when it has at least policy.min_cluster windows
    and, away from the found start, when every window in it is `confident` (it fits clearly better
    there than at the found start, not merely wandering on a flat grid).
    Returns [(first_rel_s, last_rel_s, median_offset_s), ...]."""
    reach, tol = policy.max_run_gap_hops * policy.hop_s, policy.cluster_tol_s
    runs = []
    for p in sorted(profile, key=lambda p: p["rel_s"]):
        open_runs = [r for r in runs if p["rel_s"] - r[-1]["rel_s"] <= reach
                     and abs(p["offset_s"] - r[-1]["offset_s"]) <= tol]
        if open_runs:
            min(open_runs, key=lambda r: abs(p["offset_s"] - r[-1]["offset_s"])).append(p)
        else:
            runs.append([p])
    out = []
    for run in runs:
        if len(run) < policy.min_cluster:
            continue
        median = int(np.median([p["offset_s"] for p in run]))
        if abs(median) > tol and not all(p["confident"] for p in run):
            continue
        out.append((int(run[0]["rel_s"]), int(run[-1]["rel_s"]), median))
    return sorted(out)


def offset_span(profile, policy=DEFAULT_SPLICE):
    """Separation between the preferred times of the clip's sustained runs (sustained_runs).

    The best of ~7,200 candidate offsets has a heavy tail on a persistent grid: a pristine clip
    produced isolated windows preferring +963, +1214 and +1690 s in the real batch, while the same
    clip's fit at the found start was pristine. Only a stretch of the clip whose windows all want
    one other time is evidence of an edit; scattered windows that happen to land near one another
    are ambiguity. The found start's own run counts too, so a clip whose back half comes from
    another time is caught whether the search's best start sits in the front half or the back."""
    runs = sustained_runs(profile, policy)
    if len(runs) < 2:
        return 0
    medians = [m for _, _, m in runs]
    return int(max(medians) - min(medians))


def analyse(clip_readings, series, start_unix, policy=DEFAULT_SPLICE):
    """The discontinuity report for one placed clip. start_unix: the search's best start."""
    c0, clip = clip_vector(clip_readings)
    n = len(clip)
    aligned = series.mhz(start_unix + c0, start_unix + c0 + n)
    jump, jump_at = level_jump(clip - aligned, policy.min_side_s)
    ref_ext = series.mhz(start_unix + c0 - policy.max_offset_s,
                         start_unix + c0 + n + policy.max_offset_s)
    profile = offset_profile(clip, ref_ext, -policy.max_offset_s, policy)
    confident = [p for p in profile if p["confident"]]
    span = offset_span(profile, policy)
    reasons = []
    if jump > policy.level_jump_mhz:
        reasons.append(f"level jump {jump:.2f} mHz at clip second {jump_at}")
    if span >= policy.offset_span_s:
        reasons.append(f"sustained preferred offsets span {span} s")
    return {
        "start_unix": int(start_unix),
        "clip_seconds": int(n),
        "level_jump_mhz": round(jump, 3),
        "level_jump_at_rel_s": jump_at,
        "offset_span_s": int(span),
        "n_windows": len(profile),
        "n_confident": len(confident),
        "offsets": profile,
        "suspected": bool(reasons),
        "reasons": reasons,
    }


__all__ = ["analyse", "level_jump", "offset_profile", "offset_span", "sustained_runs"]
