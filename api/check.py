"""Checking one clip: decode, hum, search, verdict. Pure: the same clip, log and times give the same answer."""
import math

import numpy as np

from enf import audio
from enf.errors import ClipRejected
from enf.hum import precheck
from enf.search import clip_vector, search

from . import limits
from .verdict import decide


def check(path, uploaded_unix, window, series, policy):
    """The result of checking the clip at `path` against `series`. window: (from, to) bounds on when the
    recording started, or None.

      verdict   "found", "not_found", or "rejected" (the clip can't be checked at all)
      reason    "found", a verdict.decide rule, or why it was rejected
      hum       what the hum check measured
      searched  the span of recording starts looked at
      scores    the search's numbers
      trace     when found: the clip's hum and the grid's, second by second (trace_of)
      log_needed_unix  the log must reach this second for the search to be complete
    """
    out = {"verdict": "rejected", "reason": None, "detail": None, "hum": None, "searched": None, "scores": None, "trace": None, "log_needed_unix": None}
    try:
        report = precheck(audio.decode(path, max_seconds=limits.MAX_CLIP_S, timeout_s=limits.DECODE_TIMEOUT_S), audio.DECODE_FS)
    except ClipRejected as e:
        return {**out, "reason": e.reason, "detail": e.detail}
    out["hum"] = report.to_json()
    if not report.ok:
        return {**out, "reason": "no_hum", "detail": f"no usable hum (best {report.best.harmonic} Hz at {report.best.snr_db:.1f} dB)"}
    if report.seconds < limits.MIN_CLIP_S:
        return {**out, "reason": "too_short", "detail": f"{report.seconds:.0f} s is under {limits.MIN_CLIP_S} s"}
    need = policy["sell"]["min_usable_seconds"]
    if report.usable_seconds < need:
        return {**out, "reason": "too_little_hum", "detail": f"{report.usable_seconds:.0f} s of clear hum, under {need} s"}

    length = math.ceil(report.seconds)
    latest = uploaded_unix - length
    if window:
        latest = min(latest, window[1])
    earliest = max(latest - limits.MAX_SEARCH_S, series.t0, window[0] if window else 0)
    if earliest > latest:
        return {**out, "reason": "outside_log", "detail": "the recording can't have started inside the log"}
    out["log_needed_unix"] = latest + length
    # What was really searched ends where the log does.
    out["searched"] = {"from_unix": earliest, "to_unix": max(earliest, min(latest, series.end - length))}

    scores = search(report.best.readings, series, earliest, latest)
    reason = "no_reference" if scores is None else decide(scores, policy)
    out.update(verdict="found" if reason == "found" else "not_found", reason=reason, scores=scores)
    if reason == "found":
        out["trace"] = trace_of(report.best.readings, series, scores["best"]["start_unix"])
    return out


def trace_of(readings, series, start_unix):
    """The match, to draw: mHz from 60 Hz each second, null where there is no reading. It covers only
    the clip's own seconds, whose hum whoever has the clip already has, so it gives away no more of the
    private log."""
    first, clip = clip_vector(readings)
    begin = start_unix + first

    def plain(mhz):
        return [None if np.isnan(x) else round(float(x), 1) for x in mhz]
    return {"start_unix": begin, "clip_mhz": plain(clip), "grid_mhz": plain(series.mhz(begin, begin + len(clip)))}
