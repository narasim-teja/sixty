"""Trace-level splice analysis tests: synthetic joins must be found, pristine clips must not be
flagged. Run: python3 -m pytest tests/test_splice.py

The real-recording false-alarm check is `python3 -m research splice --manifest ...` (needs the
private clip corpus); it is deliberately not a pytest dependency.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enf.config import DEFAULT_SPLICE  # noqa: E402
from enf.estimator import estimate  # noqa: E402
from enf.readings import quantize  # noqa: E402
from enf.search import search  # noqa: E402
from enf.series import Series  # noqa: E402
from enf.splice import analyse, level_jump, offset_span  # noqa: E402
from enf.synth import FS, T0, grid, phone_clip, truth_at  # noqa: E402

LOG_S = 4 * 3600
LOG_T0 = int(np.ceil(T0 / 60) * 60)


def ideal(e, seconds=LOG_S, t0=LOG_T0):
    rel = t0 + np.arange(seconds) - T0
    return Series(bytes(8), t0, t0 + seconds, quantize(truth_at(e, rel)).astype("<i2"))


@pytest.fixture(scope="module")
def world():
    e = grid(LOG_S + 1200, seed=7)
    return e, ideal(e)


def _clip(e, rel, seconds=180, ppm=20, seed=11):
    return estimate(phone_clip(e, rel, seconds, ppm=ppm, seed=seed), FS, 120)


def _place(clip, ref, domain=None):
    domain = (ref.t0, ref.end) if domain is None else domain
    scores = search(clip, ref, *domain)
    return scores


# ---------------------------------------------------------------- helpers

def test_level_jump_finds_a_step_and_stays_quiet_on_noise():
    rng = np.random.default_rng(0)
    stepped = np.r_[rng.normal(0, 0.2, 90), rng.normal(3.0, 0.2, 90)]
    jump, at = level_jump(stepped, DEFAULT_SPLICE.min_side_s)
    assert jump == pytest.approx(3.0, abs=0.3)
    assert 85 <= at <= 95
    assert level_jump(rng.normal(0, 0.2, 180), DEFAULT_SPLICE.min_side_s)[0] < 1.0
    # shorter than two sides: no split has min_side readings on both sides
    assert level_jump(np.full(100, 5.0), 60) == (0.0, None)


def _profile(offsets, confident=True, hop=DEFAULT_SPLICE.hop_s):
    """Windows one hop apart preferring these offsets (0 is never `confident`: nothing to gain)."""
    return [{"rel_s": i * hop, "offset_s": o, "confident": confident and o != 0}
            for i, o in enumerate(offsets)]


def test_offset_span_ignores_isolated_far_preferences():
    """The real batch found a pristine clip whose windows singly preferred +963, +1214 and +1690 s
    while its fit at the found start was perfect: the min over ~7200 offsets has a heavy tail on a
    persistent grid. Only sustained runs may count."""
    isolated = _profile((0, 0, 0, 1, 3, 3, 3, 963, 963, -470, -782, 1690, 1214, 1215))
    assert offset_span(isolated, DEFAULT_SPLICE) == 0
    assert offset_span(_profile([0] * 8), DEFAULT_SPLICE) == 0
    assert offset_span([], DEFAULT_SPLICE) == 0


def test_offset_span_ignores_scattered_windows_that_happen_to_agree():
    """Four windows far apart in the clip that each wander near +900 s are not a stretch of clip
    from another time: a run must be consecutive windows."""
    windows = _profile([0] * 30)
    for k, o in zip((0, 8, 16, 24), (900, 905, 911, 918)):
        windows[k] = {**windows[k], "offset_s": o, "confident": True}
    assert offset_span(windows, DEFAULT_SPLICE) == 0


def test_offset_span_requires_a_confident_run_away_from_the_found_start():
    """Consecutive windows that prefer another time without fitting clearly better there are a flat
    stretch of grid, not an edit."""
    assert offset_span(_profile([0] * 6 + [1800] * 6, confident=False), DEFAULT_SPLICE) == 0


def test_offset_span_requires_two_sustained_runs():
    split = _profile([0] * 6 + [1800] * 6)
    assert offset_span(split, DEFAULT_SPLICE) >= 1700
    # one window short of the sustained minimum
    almost = _profile([0] * 6 + [1800] * (DEFAULT_SPLICE.min_cluster - 1))
    assert offset_span(almost, DEFAULT_SPLICE) == 0


# ---------------------------------------------------------------- the analysis

def test_a_pristine_clip_is_not_suspected(world):
    e, ref = world
    rel = 9000
    clip = _clip(e, rel)
    scores = _place(clip, ref)
    # p_false for this particular draw sits in the tail (see the distributional power test in
    # test_enf.py); the detector only needs a unique placement to analyse.
    assert scores["places"] == 1
    out = analyse(clip, ref, scores["best"]["start_unix"])
    assert not out["suspected"] and out["reasons"] == []
    assert out["level_jump_mhz"] < DEFAULT_SPLICE.level_jump_mhz
    assert out["offset_span_s"] < DEFAULT_SPLICE.offset_span_s
    assert out["n_windows"] >= 10
    assert sum(1 for p in out["offsets"] if p["confident"]) <= 2


def test_a_time_splice_produces_two_offset_clusters(world):
    """Two recordings from different times, one clip: every window still reads the keeper, but the
    two halves disagree by the time between them."""
    e, ref = world
    first = phone_clip(e, 3000, 90, ppm=20, seed=11)
    second = phone_clip(e, 4800, 90, ppm=20, seed=12)
    clip = estimate(np.r_[first, second], FS, 120)
    scores = _place(clip, ref)
    assert scores is not None
    out = analyse(clip, ref, scores["best"]["start_unix"])
    assert out["suspected"], out
    assert out["offset_span_s"] >= 1000          # the halves come from 1800 s apart
    offsets = {p["offset_s"] for p in out["offsets"] if p["confident"]}
    assert len(offsets) >= 2


def test_a_level_splice_is_detected(world):
    """Same place, two devices' clocks: the trace is continuous but the level steps."""
    e, ref = world
    rel = 9000
    early = phone_clip(e, rel, 90, ppm=60, seed=11)     # +3.6 mHz
    late = phone_clip(e, rel + 90, 90, ppm=-60, seed=11)  # -3.6 mHz
    clip = estimate(np.r_[early, late], FS, 120)
    scores = _place(clip, ref)
    assert scores is not None
    out = analyse(clip, ref, scores["best"]["start_unix"])
    assert out["level_jump_mhz"] > DEFAULT_SPLICE.level_jump_mhz, out
    assert out["suspected"] and "level jump" in out["reasons"][0]
    assert 80 <= out["level_jump_at_rel_s"] <= 100


def test_splice_analysis_survives_a_poor_placement(world):
    """Even when the search lands on the wrong start (ambiguous clip), the analysis must return a
    well-formed report rather than raising — the caller decides what a bad start means."""
    e, ref = world
    clip = _clip(e, 9000)
    scores = search(clip, ref, ref.t0, ref.t0 + 600)     # domain nowhere near the truth
    assert scores is not None
    out = analyse(clip, ref, scores["best"]["start_unix"])
    assert out["start_unix"] == scores["best"]["start_unix"]
    assert isinstance(out["suspected"], bool)
    assert all(p["offset_s"] >= -DEFAULT_SPLICE.max_offset_s for p in out["offsets"])
