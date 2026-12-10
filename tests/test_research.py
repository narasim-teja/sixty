"""Research tooling tests: truth resolution, duplicate grouping, trial planning and the calibration
statistics. All inputs are synthetic so this runs anywhere; the real-data run lives in
``data/research/`` and is not part of the test suite.

Run: python3 -m pytest tests/test_research.py
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from research import truth  # noqa: E402
from research.calibrate import (  # noqa: E402
    calibrated_p_false, classify_reference, curve_multiplier, is_found, narrow_null_domain,
    summarize_null, summarize_null_pooled, summarize_power, upper95, would_verify,
)
from research.fit import fit_curve  # noqa: E402
from research.gridfit import fit_grid_model, series_from_records  # noqa: E402
from research.manifest import assign_groups, is_near_duplicate  # noqa: E402
from research.rawclips import era_at, eras, utc_rate_clip, windows  # noqa: E402

POLICY = {
    "sell": {"min_usable_seconds": 120},
    "found": {"max_p_false": 0.001, "max_rms_mhz": 3.0},
    "evidence": {"min_n_eff": 5, "min_valid_fraction": 0.8, "min_null_locations": 200},
}


# ---------------------------------------------------------------- truth

def test_parse_utc_reports_its_own_precision():
    assert truth.parse_utc("2026-12-04T21:47Z") == (1796420820.0, 60.0)
    assert truth.parse_utc("2026-12-05T02:29:07Z") == (1796437747.0, 1.0)
    assert truth.parse_utc("2026-12-05T02:29:07") == (1796437747.0, 1.0)
    assert truth.parse_utc("2026-12-05T07:51:20.000000Z") == (1796457080.0, 1.0)
    assert truth.parse_utc("2026-12-05T02:29:07+05:30") == (1796417947.0, 1.0)
    for bad in (None, "", "?", "not a date", "2026-13-40T25:99:99Z"):
        assert truth.parse_utc(bad) is None


def test_resolve_prefers_the_capture_sidecar_and_keeps_the_disagreement():
    cands = [truth.Candidate.parse("container_tag", "2026-12-04T21:50:10Z"),
             truth.Candidate.parse("csv", "2026-12-04T21:47Z")]
    got = truth.resolve(cands)
    # the field log wins, but it is minute-precise and the tag disagrees by 190 s: low confidence
    assert got.provenance == "csv" and got.precision_s == 60.0 and got.confidence == "low"
    assert got.disagreement_s == pytest.approx(190.0)
    # a second-precise stamp that nothing contradicts is high; one that something does is low
    tag = truth.Candidate.parse("container_tag", "2026-12-04T21:50:10Z")
    assert truth.resolve([tag]).confidence == "high"
    agree = truth.Candidate.parse("csv", "2026-12-04T21:50Z")
    assert truth.resolve([tag, agree]).confidence == "low"           # csv wins, at minute precision
    precise = truth.Candidate.parse("csv", "2026-12-04T21:50:10Z")
    assert truth.resolve([tag, precise]).confidence == "high"
    assert truth.resolve([truth.Candidate.parse("csv", "2026-12-04T21:55:10Z"), tag]).confidence == "low"

    sidecar = truth.Candidate.parse("start_sidecar", "2026-12-05T02:29:07Z")
    assert truth.resolve(cands + [sidecar]).provenance == "start_sidecar"
    assert truth.resolve([]).start_unix is None and truth.resolve([]).confidence == "none"


def test_apply_group_uses_the_earliest_tag_as_the_capture_time():
    consensus = truth.resolve([truth.Candidate.parse("container_tag", "2026-12-06T01:25:37Z")])
    inherited = truth.apply_group(truth.resolve([]), [
        (1796520337.0, "new/fan.m4a"), (1796520337.0, "demo/clip.m4a")])
    assert inherited.start_unix == consensus.start_unix
    assert inherited.provenance == "duplicate_group" and inherited.confidence == "high"

    own = truth.resolve([truth.Candidate.parse("container_tag", "2026-12-06T01:25:37Z")])
    fixed = truth.apply_group(own, [(1796520337.0, "a"), (1796520337.0, "b"), (1796520337.0, "c")])
    assert fixed.start_unix == consensus.start_unix and fixed.confidence == "high"

    export = truth.resolve([truth.Candidate.parse("container_tag", "2026-12-06T01:34:59Z")])
    marked = truth.apply_group(export, [(1796520337.0, "a"), (1796520337.0, "b"),
                                        (export.start_unix, "export")])
    assert marked.start_unix == consensus.start_unix and marked.confidence == "high"
    assert "export time" in marked.note

    # a file with no tag at all still inherits, even beside a late re-export: it is the same audio
    orphan = truth.apply_group(truth.resolve([]),
                               [(1796520337.0, "fan.m4a"), (1796520899.0, "AUDIO-*.m4a")])
    assert orphan.start_unix == consensus.start_unix

    no_times = truth.resolve([truth.Candidate.parse("csv", "?")])
    no_group = truth.apply_group(no_times, [(None, "x"), (None, "y")])
    assert no_group.start_unix is None and no_group.confidence == "none"


# ---------------------------------------------------------------- duplicate groups

def test_assign_groups_follows_connected_components_in_file_order():
    entries = [("a", 1), ("a", 2), ("b", 1), ("a", 3)]
    assert assign_groups(entries, lambda x, y: x[0] == y[0]) == ["g0", "g0", "g1", "g0"]
    assert assign_groups([], lambda x, y: True) == []


def _trace(seed, shift=0, flat=False, noise=0.3):
    rng = np.random.default_rng(seed)
    t = np.arange(240) + shift
    if flat:
        return np.full(240, 2.0) + rng.normal(0, 0.05, 240)
    return 5.0 * np.sin(t / 30.0) + rng.normal(0, noise, 240)


def test_is_near_duplicate_separates_a_re_export_from_a_different_time():
    original = _trace(1)
    assert is_near_duplicate(original, original + np.random.default_rng(2).normal(0, 0.2, 240))
    assert not is_near_duplicate(original, _trace(3, shift=90))       # another time in the grid
    assert not is_near_duplicate(original, _trace(4, flat=True))      # a flat trace has no shape
    assert not is_near_duplicate(original, original[:50])             # too short to say
    assert not is_near_duplicate(original, None)
    no_hum = np.full(240, np.nan)
    assert not is_near_duplicate(no_hum, no_hum)


# ---------------------------------------------------------------- keeper index

def test_era_at_distinguishes_the_timing_methods_and_says_none_in_a_gap():
    rows = [
        {"t_start": 100.0, "n": 8000, "fs": 8000, "v": 1},
        {"t_start": 180.0, "n": 80000, "fs": 8000, "v": 2,
         "timebase": {"kind": "usb_frame"}},
        {"t_start": 300.0, "n": 8000, "fs": 8000, "v": 2,
         "timebase": {"kind": "sample"}},
    ]
    era_list = eras(rows)
    assert era_at(era_list, 100.5) == "sample_clocked"
    assert era_at(era_list, 185.0) == "usb_frame"
    assert era_at(era_list, 300.5) == "sample_clocked"
    assert era_at(era_list, 150.0) is None      # between segments
    assert era_at(era_list, 50.0) is None       # before the store
    assert era_at([], 100.0) is None


def test_utc_rate_clip_removes_the_sound_cards_rate_error_from_the_hum():
    """A card 100 ppm fast makes a true 60 Hz hum read 6 mHz low at nominal rate, past the
    search's 5 mHz level tolerance; on the UTC grid it must read 60.000 again."""
    from enf.estimator import estimate

    fs_true = 8000 * 1.0001
    t = np.arange(int(fs_true * 30)) / fs_true
    tone = np.sin(2 * np.pi * 60.0 * t)

    naive = estimate(tone, 8000, 60)
    fixed = estimate(utc_rate_clip(tone, 1.0 / fs_true), 8000, 60)
    assert np.mean(naive.f[naive.valid]) == pytest.approx(59.9940, abs=2e-4)
    assert np.mean(fixed.f[fixed.valid]) == pytest.approx(60.0000, abs=2e-4)


def test_windows_are_non_overlapping_and_time_the_first_sample_from_the_run_line():
    run = SimpleNamespace(name="run0", n_samples=8000 * 600,
                          t_at_0=1000.0, s_per_sample=1.0001 / 8000)
    ws = windows(run, 60)
    assert len(ws) == 10
    assert [w.offset_sample for w in ws] == [8000 * 60 * i for i in range(10)]
    assert ws[0].true_start == 1000.0
    assert ws[1].true_start == pytest.approx(1060.006)
    assert len(windows(run, 60, stride_s=120)) == 5
    assert windows(run, 700) == []              # longer than the run


# ---------------------------------------------------------------- trial planning

def test_classify_reference_uses_the_half_open_span():
    span = (1000, 2000)
    assert classify_reference(span, 1500) == "power"
    assert classify_reference(span, 500) == "null"
    assert classify_reference(span, 2000) == "null"
    assert classify_reference(span, None) == "unknown"
    # a minute-precision stamp too close to the edge to say which side it is on
    assert classify_reference(span, 1980, precision_s=60) == "unknown"
    assert classify_reference(span, 1020, precision_s=60) == "unknown"
    assert classify_reference(span, 1500, precision_s=60) == "power"
    assert classify_reference(span, 2100, precision_s=60) == "null"


def test_upper95_is_the_exact_binomial_bound():
    # zero events in n: 1 - 0.05**(1/n), the "rule of three" ~3/n for large n
    assert upper95(0, 1000) == pytest.approx(1 - 0.05 ** (1 / 1000))
    assert upper95(0, 1000) == pytest.approx(3 / 1000, rel=0.01)
    assert upper95(5, 5) == 1.0 and upper95(0, 0) == 1.0
    assert upper95(1, 100) > upper95(0, 100)


def test_summarize_null_pooled_counts_recordings_once():
    base = {"stratum": "user_clip", "kind": "null", "usable_seconds": 300, "found": False}
    trials = []
    for rec in range(10):            # ten recordings, each tried against five references
        for ref in range(5):
            p = 1e-4 if (rec == 0 and ref == 0) else 0.5
            trials.append({**base, "truth": 1000 + rec, "clip": f"c{rec}", "p_false_cal": p})
    trials.append({**base, "truth": 999, "clip": "short", "p_false_cal": 1e-6, "usable_seconds": 10})
    [row] = summarize_null_pooled(trials, sell_floor=100)
    assert (row["n_trials"], row["n_recordings"], row["false_found"]) == (50, 10, 0)
    by_x = {c["x"]: c for c in row["rates"]}           # per trial: 1 of 50
    assert by_x[0.001]["count"] == 1 and by_x[0.001]["rate"] == pytest.approx(0.02)
    assert by_x[0.001]["upper95"] == pytest.approx(upper95(1, 50))
    assert row["false_found_upper95"] == pytest.approx(upper95(0, 50))
    assert row["recordings_false_found_upper95"] == pytest.approx(upper95(0, 10))


def test_narrow_null_domain_maps_the_claim_to_the_same_time_of_day():
    day = (0, 86400)
    assert narrow_null_domain(day, 3600) == (3300, 3900)
    assert narrow_null_domain(day, 85000) == (84700, 85300)
    assert narrow_null_domain(day, None) is None
    assert narrow_null_domain((0, 400), 3600) is None        # reference too short
    assert narrow_null_domain((3600, 86400), 1800) is None    # mapped window off the front
    assert narrow_null_domain((0, 80000), 85000) is None      # mapped window off the back


def test_curve_multiplier_and_calibrated_p_false():
    curve = [{"max_domain_locations": 400, "multiplier": 1.2},
             {"max_domain_locations": 2000, "multiplier": 10}]
    assert curve_multiplier(400, curve) == 1.2
    assert curve_multiplier(401, curve) == 10
    assert curve_multiplier(99999, curve) == 10
    assert curve_multiplier(50, None) == 1
    assert curve_multiplier(50, []) == 1
    assert calibrated_p_false(1e-4, 100, curve) == pytest.approx(1.2e-4)
    assert calibrated_p_false(0.5, 500, curve) == 1.0
    assert calibrated_p_false(0.5, None, curve) == 1.0     # unscored: nothing was searched


def test_would_verify_and_is_found_split_the_search_from_the_sell_floor():
    good = {"level_in_tolerance": True, "p_false": 1e-4, "places": 1, "n_eff": 7.0,
            "valid_fraction": 0.9, "null": {"locations": 300}, "best": {"rms_mhz": 1.0}}
    assert would_verify(good, POLICY, 1e-6)
    assert is_found(good, POLICY, 1e-6, usable_seconds=200)
    # the search passes but the pre-check would refuse to sell it: not a reachable finding
    assert would_verify(good, POLICY, 1e-6) and not is_found(good, POLICY, 1e-6, usable_seconds=60)
    assert not would_verify(None, POLICY, 1e-6)
    for broken, p_cal in (
        ({**good, "best": {"rms_mhz": 4.0}}, 1e-6),
        ({**good, "places": 2}, 1e-6),
        ({**good, "n_eff": 4.0}, 1e-6),
        ({**good, "valid_fraction": 0.7}, 1e-6),
        ({**good, "null": {"locations": 100}}, 1e-6),
        ({**good, "level_in_tolerance": False}, 1e-6),
        ({**good, "p_false": None}, 1e-6),
        (good, 0.002),   # calibrated value over the limit even though the raw score passes
    ):
        assert not would_verify(broken, POLICY, p_cal), (broken, p_cal)


# ---------------------------------------------------------------- summaries

def test_summarize_null_scores_the_calibrated_value_and_marks_thin_cells():
    base = {"stratum": "user_clip", "domain": "full", "kind": "null", "found": False,
            "usable_seconds": 300}
    trials = []
    for i in range(100):
        raw = 0.05 if i < 2 else 0.5
        trials.append({**base, "length_s": 60, "clip": f"c{i % 10}", "truth": 1000 + i % 10,
                       "p_false": raw, "p_false_cal": raw})      # no curve fitted here: equal
    rows = summarize_null(trials, sell_floor=120)
    assert len(rows) == 1
    row = rows[0]
    assert (row["n_trials"], row["n_unsold"], row["n_clips"], row["n_recordings"], row["false_found"]) \
        == (100, 0, 10, 10, 0)
    by_x = {c["x"]: c for c in row["rates"]}
    assert by_x[0.1]["count"] == 2 and by_x[0.1]["rate"] == pytest.approx(0.02)
    assert by_x[0.1]["threshold"] == pytest.approx(0.1 + 3 * np.sqrt(0.09 / 100))
    assert by_x[0.1]["pass"] and not by_x[0.1]["weak"]
    assert by_x[0.01]["count"] == 0 and by_x[0.01]["pass"] and not by_x[0.01]["weak"]
    assert by_x[0.001]["pass"] and by_x[0.001]["weak"]     # 100 trials cannot test 1e-3
    assert row["raw_rates"] == row["rates"]                # the trial carried no correction
    assert row["verdict"] == "weak"

    bad = summarize_null([{**base, "length_s": 60, "clip": f"c{i}", "truth": 1000 + i,
                           "p_false": 0.0, "p_false_cal": 0.0} for i in range(100)])
    assert bad[0]["verdict"] == "FAIL" and not bad[0]["rates"][0]["pass"]

    grouped = summarize_null(trials + [{**base, "length_s": 120, "clip": "d", "truth": 2000,
                                        "p_false": 0.5, "p_false_cal": 0.5}])
    assert {(r["length_s"], r["n_trials"]) for r in grouped} == {(60, 100), (120, 1)}
    assert summarize_null([]) == []


def test_summarize_null_excludes_trials_the_sell_floor_would_refuse():
    base = {"stratum": "user_clip", "domain": "full", "kind": "null", "length_s": 60,
            "truth": 1000, "found": False}
    trials = [
        {**base, "clip": "sold", "usable_seconds": 200, "p_false": 0.5, "p_false_cal": 0.5},
        # unsold: a deceptively tiny score, but the product refuses the clip before it searches
        {**base, "clip": "unsold", "usable_seconds": 60, "p_false": 1e-6, "p_false_cal": 1e-6},
    ]
    rows = summarize_null(trials, sell_floor=120)
    assert len(rows) == 1
    assert rows[0]["n_trials"] == 1 and rows[0]["n_unsold"] == 1
    assert all(c["count"] == 0 for c in rows[0]["rates"])
    assert summarize_null(trials, sell_floor=0)[0]["rates"][2]["count"] == 1   # without the floor


def test_summarize_power_reports_placement_and_uncertainty():
    def trial(clip, delta, scored=True, found=True, would=True, usable=300):
        p = 1e-5 if delta is not None else 1.0
        return {"stratum": "keeper_raw", "length_s": 60, "domain": "narrow", "kind": "power",
                "clip": clip, "provenance": "raw_index", "scored": scored,
                "delta_s": delta, "p_false": p, "p_false_cal": p,
                "would_verify": would, "found": found, "usable_seconds": usable}

    rows = summarize_power([trial("a", 0), trial("b", 0), trial("c", 1),
                            trial("d", None, scored=False, found=False, would=False),
                            trial("e", 0, found=False, usable=60)], sell_floor=120)
    assert len(rows) == 1
    row = rows[0]
    assert row["n_trials"] == 5 and row["n_unsold"] == 1 and row["n_scored"] == 4
    assert row["at_truth"] == 3 and row["within_1s"] == 4
    assert row["would_verify"] == 4 and row["found"] == 3   # only the unsold one is uncounted
    assert row["median_abs_delta_s"] == 0
    assert row["median_p_false"] == 1e-5 and row["median_p_false_raw"] == 1e-5
    assert row["provenance"] == {"raw_index": 5}
    assert summarize_power([]) == []

    # a low-confidence truth is counted as a trial but cannot grade placement
    low = {**trial("f", 600), "confidence": "low"}
    [row] = summarize_power([trial("a", 0), low], sell_floor=120)
    assert row["n_scored"] == 2 and row["n_placement_graded"] == 1
    assert row["at_truth"] == 1 and row["median_abs_delta_s"] == 0


# ---------------------------------------------------------------- curve fitting

def _fit_trial(clip, domain_locations, p, usable=300):
    return {"clip": clip, "stratum": "keeper_raw", "length_s": 120, "domain": "full",
            "kind": "null", "scored": True, "ref": "pi_day_x", "truth": 1000,
            "domain_locations": domain_locations, "p_false": p, "p_false_cal": p,
            "usable_seconds": usable, "found": False}


def _fit_report(trials, sell=120):
    return {"trials": trials, "policy": {"gates": {"sell": {"min_usable_seconds": sell}}}}


def test_fit_curve_fits_a_scope_multiplier_and_validates_it():
    # 5% of recordings carry an optimistic score that must be crushed below the limit
    trials = [_fit_trial(f"c{i}", 1440, 0.0005 if i % 20 == 0 else 0.5) for i in range(300)]
    doc = fit_curve(_fit_report(trials), bins=(2000,))
    assert doc["fitted_for_min_usable_seconds"] == 120
    assert len(doc["curve"]) == 1
    assert doc["curve"][0]["multiplier"] >= 2            # pushes 5e-4 just under 1e-3
    assert doc["fit_ok"] and doc["validation_ok"]
    bucket = doc["buckets"][0]
    assert bucket["n_fit"] + bucket["n_holdout"] == 300
    assert all(r["rate"] <= r["threshold"] for r in bucket["holdout_rates"])
    # and the raw scores were genuinely miscalibrated on the holdout: over at 0.01 and 0.001
    assert [r["rate"] > r["threshold"] for r in bucket["holdout_raw_rates"]] == [False, True, True]
    # deterministic: the same report splits the same way
    assert fit_curve(_fit_report(trials), bins=(2000,))["curve"] == doc["curve"]


def test_fit_curve_filters_by_the_sell_floor_and_rejects_old_reports():
    trials = [_fit_trial(f"c{i}", 1440, 1e-9, usable=60) for i in range(120)] \
        + [_fit_trial(f"d{i}", 1440, 0.5) for i in range(120)]
    doc = fit_curve(_fit_report(trials), bins=(2000,))
    assert doc["curve"][0]["multiplier"] == 1.0          # the deceptively tiny trials were unsold
    assert doc["buckets"][0]["n_fit"] + doc["buckets"][0]["n_holdout"] == 120

    old = _fit_report([{k: v for k, v in t.items() if k != "usable_seconds"} for t in trials])
    with pytest.raises(ValueError, match="usable_seconds"):
        fit_curve(old, bins=(2000,))

    empty = _fit_report([t for t in trials if t["usable_seconds"] < 120])
    with pytest.raises(ValueError, match="sell floor"):
        fit_curve(empty, bins=(2000,))


# ---------------------------------------------------------------- grid model refit

def test_gridfit_recovers_a_model_of_its_own_family():
    """The refit is checked against data the shipping model itself generated: it must come back
    close, so a discrepancy on the real log means the log moved, not that the fitter is broken.

    What is identifiable from ~3 days is the autocorrelation curve and the fast timescale, not
    every parameter: across seeds the slow tail's time constant comes back anywhere from 9,000 to
    36,000 s with its weight trading against it, while the ACF at every lag stays within ~0.06.
    So the test holds the curve, the spread and the fast timescale; the slow constants are a
    description of the curve, not a measurement."""
    from enf.synth import GRID_TAU_S, GRID_WEIGHTS, GRID_STD_HZ, grid
    from research.gridfit import DEFAULT_LAGS, model_acf
    e = grid(250000, seed=5)
    got = fit_grid_model(e)
    assert got["rmse"] < 0.06 and got["max_abs_error"] < 0.12
    assert abs(got["std_hz"] - GRID_STD_HZ) < 0.002
    gap = model_acf(DEFAULT_LAGS, got["weights"], got["taus_s"]) - model_acf(DEFAULT_LAGS, GRID_WEIGHTS, GRID_TAU_S)
    assert np.max(np.abs(gap)) < 0.08
    assert GRID_TAU_S[0] * 0.75 < got["taus_s"][0] < GRID_TAU_S[0] * 1.25
    assert all(w >= 0 for w in got["weights"]) and sum(got["weights"]) == pytest.approx(1.0)


def test_series_from_records_interpolates_gap_minutes():
    from enf.readings import minute_record
    recs = [minute_record(1000 + i * 60, np.full(60, 60.0), 0) for i in range(5)]
    recs[2] = minute_record(1120, np.full(60, np.nan), None)   # unknown clock: all GAP
    s, valid = series_from_records(recs)
    assert len(s) == 300 and valid == pytest.approx(0.8)
    assert np.isfinite(s).all()                # gaps filled for the ACF fit
    with pytest.raises(ValueError, match="no minute records"):
        series_from_records([])
