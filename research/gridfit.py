"""Refit the synthetic grid model (``enf/synth.py``) to the live keeper log.

  python3 -m research gridfit [--minutes DIR] [--max-lag 3600]

The synthetic grid decides how distinctive a minute of hum is in every search-power test and in the
contract fixtures, so when it drifts from the real interconnection those tests quietly stop meaning
anything. This measures the keeper log's autocorrelation and fits the three-timescale critically
damped model the same way it was fitted on 2026-12-09 (least squares on the ACF at lags 1..3600 s),
then prints the constants to paste into ``synth.py`` and a comparison against what is there now.
"""
import hashlib
import json
import math
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from enf.config import DEFAULT_ESTIMATOR, DEFAULT_QUALITY, GAP
from enf.series import read_jsonl

from . import paths, rawclips

VERSION = 1
COMPONENTS = 3
# Lags the fit balances: log-spaced from the estimator's second-to-second scale to an hour.
DEFAULT_LAGS = (1, 2, 5, 10, 16, 30, 60, 90, 120, 180, 300, 600, 900, 1800, 3600)


def log(*a):
    import sys
    print(*a, file=sys.stderr, flush=True)


def _cd2(lag, tau):
    return (1 + lag / tau) * np.exp(-lag / tau)


def model_acf(lags, weights, taus):
    """Analytic ACF of a sum of critically damped second-order processes."""
    return np.array([sum(w * _cd2(l, t) for w, t in zip(weights, taus)) for l in lags])


def acf_fft(series, max_lag):
    """Sample autocorrelation by FFT, lags 0..max_lag, normalised by lag 0 (the biased estimator: at
    an hour's lag over days of log the n/(n-lag) factor is under 2%)."""
    v = np.asarray(series, float)
    v = v - v.mean()
    n = len(v)
    size = 1 << int(math.ceil(math.log2(2 * n)))
    f = np.fft.rfft(v, size)
    ac = np.fft.irfft(f * np.conj(f))[:max_lag + 1]
    return ac / ac[0]


MAX_JOIN_GAP_S = 600     # records further apart than this split the log into separate stretches


def usable_records(records, era_list=(), exclude=("sample_clocked",), max_gap_s=MAX_JOIN_GAP_S):
    """The records the fit may use: none from an excluded timing era (the Pi's Dec-5 morning ran on
    the sound card's sample clock, ~1,000 ppm off, so its minutes are mistimed), then the longest
    stretch without a gap over ``max_gap_s`` (interpolating across hours would invent a straight
    line the ACF would then fit). Returns (records, dropped_by_era, dropped_by_gap)."""
    kept, by_era = [], 0
    for r in records:
        mid = r["minute_start_unix"] + 30
        if era_list and rawclips.era_at(era_list, mid) in exclude:
            by_era += 1
            continue
        kept.append(r)
    if not kept:
        return [], by_era, 0
    runs, current = [], [kept[0]]
    for r in kept[1:]:
        if r["minute_start_unix"] - current[-1]["minute_start_unix"] > max_gap_s:
            runs.append(current)
            current = []
        current.append(r)
    runs.append(current)
    best = max(runs, key=len)
    return best, by_era, len(kept) - len(best)


def series_from_records(records, interpolate=True):
    """Minute records -> per-second deviation from 60 Hz (NaN at gaps). Gaps are interpolated for
    the ACF fit: at the keeper's ~99.5% validity the effect on the tail is small, and a model fit
    needs a contiguous series. Returns (series, valid_fraction)."""
    if not records:
        raise ValueError("no minute records")
    starts = np.array([r["minute_start_unix"] for r in records], np.int64)
    if np.any(np.diff(starts) <= 0):
        raise ValueError("minute records are not strictly ascending")
    t0, n = int(starts[0]), int(starts[-1]) + 60 - int(starts[0])
    q = np.full(n, GAP, np.int64)
    for r in records:
        a = int(r["minute_start_unix"]) - t0
        rr = np.asarray(r["readings"], np.int64)
        q[a:a + len(rr)] = rr
    s = np.where(q == GAP, np.nan, q * 1e-4)   # readings are already deltas from 60 Hz
    valid = float(np.isfinite(s).mean())
    if interpolate:
        idx = np.arange(n)
        good = np.isfinite(s)
        if good.sum() < 2:
            raise ValueError("keeper log has almost no valid readings")
        s = np.interp(idx, idx[good], s[good])
    return s, valid


def fit_grid_model(series, lags=DEFAULT_LAGS, components=COMPONENTS, max_tau=None):
    """Fit weights and time constants of a ``components``-term critically damped sum to the series'
    measured ACF. Weights are non-negative and sum to 1 by construction (stick-breaking: each takes
    a fraction in [0, 1] of what the earlier ones left), time constants ascending. Returns a dict
    with the constants, the fit residuals, and the achieved rmse."""
    lags = np.asarray(lags, np.int64)
    measured = acf_fft(series, int(lags.max()))[lags]
    std = float(np.std(series))

    # initial guess: geometrically spaced taus from ~15 s to ~2 h, flat weights
    lo_tau, hi_tau = 5.0, (max_tau or max(10 * lags.max(), 4 * 3600))
    guess_tau = np.geomspace(lo_tau, hi_tau, components)
    guess_w = np.full(components, 1 / components)

    def unpack(th):
        w, left = [], 1.0
        for share in th[:components - 1]:
            w.append(left * share)
            left -= left * share
        w = np.r_[w, left]
        tau = np.exp(th[components - 1:])
        return w, tau

    def residual(th):
        w, tau = unpack(th)
        return model_acf(lags, w, tau) - measured

    # flat weights as stick-breaking shares: 1/k of everything, then 1/(k-1) of the rest, ...
    shares = guess_w[:-1] / (1 - np.r_[0, np.cumsum(guess_w)[:-2]])
    x0 = np.r_[shares, np.log(guess_tau)]
    lower = np.r_[np.zeros(components - 1), np.log(np.full(components, 2.0))]
    upper = np.r_[np.ones(components - 1), np.log(np.full(components, hi_tau))]
    fit = least_squares(residual, x0, bounds=(lower, upper), max_nfev=4000)
    w, tau = unpack(fit.x)
    order = np.argsort(tau)
    w, tau = w[order], tau[order]
    predicted = model_acf(lags, w, tau)
    return {
        "std_hz": std,
        "weights": [round(float(x), 6) for x in w],
        "taus_s": [round(float(x), 3) for x in tau],
        "lags": [int(x) for x in lags],
        "measured_acf": [round(float(x), 6) for x in measured],
        "fitted_acf": [round(float(x), 6) for x in predicted],
        "rmse": float(np.sqrt(np.mean((predicted - measured) ** 2))),
        "max_abs_error": float(np.max(np.abs(predicted - measured))),
        "n_seconds": int(len(series)),
    }


def compare_constants(result):
    """The fitted constants against the ones shipping in synth.py, for the report."""
    import enf.synth as synth
    cur_w = list(getattr(synth, "GRID_WEIGHTS", ()))
    cur_t = list(getattr(synth, "GRID_TAU_S", ()))
    lags = np.asarray(result["lags"])
    return {
        "current": {"std_hz": getattr(synth, "GRID_STD_HZ", None),
                    "weights": cur_w, "taus_s": cur_t},
        "current_acf": None if not cur_w else
            [round(float(x), 6) for x in model_acf(lags, cur_w, cur_t)],
        "current_rmse": None if not cur_w else
            float(np.sqrt(np.mean((model_acf(lags, cur_w, cur_t)
                                   - np.asarray(result["measured_acf"])) ** 2))),
        "shipped_constants_sha256": hashlib.sha256(
            json.dumps(asdict(DEFAULT_ESTIMATOR), sort_keys=True).encode()).hexdigest()[:16],
    }


def run(a):
    minutes_dir = paths.resolve(a.minutes)
    files = sorted(Path(minutes_dir).glob("*.jsonl"))
    if not files:
        raise SystemExit(f"[gridfit] no minute records in {minutes_dir}")
    all_records = list(read_jsonl(files))
    index = paths.resolve(a.index) if a.index else None
    era_list = rawclips.eras(rawclips.load_index(index)) if index and index.exists() else []
    if not era_list:
        log(f"[gridfit] no raw index at {a.index}: timing eras unknown, nothing excluded")
    exclude = tuple(x for x in a.exclude_era.split(",") if x.strip())
    records, by_era, by_gap = usable_records(all_records, era_list, exclude)
    if not records:
        raise SystemExit("[gridfit] every minute record was excluded")
    log(f"[gridfit] {len(all_records)} records; {by_era} dropped for era {exclude}, "
        f"{by_gap} outside the longest unbroken stretch")
    series, valid = series_from_records(records)
    lags = tuple(int(x) for x in a.lags.split(",") if x.strip()) if a.lags else DEFAULT_LAGS
    max_lag = max(lags)
    if len(series) < 3 * max_lag:
        raise SystemExit(f"[gridfit] only {len(series)} s of log; need at least {3 * max_lag} s to "
                         f"fit lags to {max_lag} s")
    result = fit_grid_model(series, lags=lags, components=a.components, max_tau=a.max_lag_hours * 3600)
    result["valid_fraction"] = round(valid, 6)
    result["source"] = {"minutes": paths.show(minutes_dir), "records": len(records),
                        "first": int(records[0]["minute_start_unix"]),
                        "last": int(records[-1]["minute_start_unix"]) + 60,
                        "excluded_eras": list(exclude), "dropped_by_era": by_era,
                        "dropped_by_gap": by_gap}

    import enf.synth as synth
    comparison = {"std_hz": {"measured": round(result["std_hz"], 6),
                             "current": getattr(synth, "GRID_STD_HZ", None)},
                  "weights": {"measured": result["weights"],
                              "current": list(getattr(synth, "GRID_WEIGHTS", ()))},
                  "taus_s": {"measured": result["taus_s"],
                             "current": list(getattr(synth, "GRID_TAU_S", ()))},
                  "rmse": {"measured": result["rmse"],
                           "current": None if not getattr(synth, "GRID_WEIGHTS", ()) else
                           compare_constants(result)["current_rmse"]}}
    doc = {"v": VERSION, "generated_unix": int(time.time()),
           "estimator_sig": hashlib.sha256(json.dumps(
               {"estimator": asdict(DEFAULT_ESTIMATOR), "quality": asdict(DEFAULT_QUALITY)},
               sort_keys=True).encode()).hexdigest()[:16],
           "model": "sum of critically damped second-order processes (ACF = w*(1+lag/tau)*exp(-lag/tau))",
           "result": result, "comparison": comparison,
           "paste_into_tools_enf_synth_py": {
               "GRID_STD_HZ": round(result["std_hz"], 6),
               "GRID_WEIGHTS": tuple(result["weights"]),
               "GRID_TAU_S": tuple(result["taus_s"]),
           }}

    out_dir = paths.resolve(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = out_dir / f"gridfit-{tag}.json"
    out.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
    print(f"[gridfit] wrote {out}")
    print(f"[gridfit] log: {paths.show(minutes_dir)} ({len(records)} minutes, "
          f"{len(series)} s, {valid * 100:.1f}% valid)")
    print(f"[gridfit] fitted rmse={result['rmse']:.4f} max_err={result['max_abs_error']:.4f} "
          f"std={result['std_hz'] * 1000:.2f} mHz")
    print(f"[gridfit] measured weights={result['weights']} taus={result['taus_s']}")
    print(f"[gridfit] shipping   weights={comparison['weights']['current']} "
          f"taus={comparison['taus_s']['current']} rmse={comparison['rmse']['current']}")
    print("[gridfit] paste into enf/synth.py:")
    print("GRID_STD_HZ = " + repr(doc["paste_into_tools_enf_synth_py"]["GRID_STD_HZ"]))
    print("GRID_WEIGHTS = " + repr(doc["paste_into_tools_enf_synth_py"]["GRID_WEIGHTS"]))
    print("GRID_TAU_S = " + repr(doc["paste_into_tools_enf_synth_py"]["GRID_TAU_S"]))
    return doc


def add_args(sub):
    p = sub.add_parser("gridfit", help="refit the synthetic grid model to the live keeper log")
    p.add_argument("--minutes", default=paths.PI_MINUTES, help="keeper minute-record directory")
    p.add_argument("--index", default=paths.PI_RAW_INDEX,
                   help="the keeper's raw index, for each minute's timing era")
    p.add_argument("--exclude-era", default="sample_clocked",
                   help="comma-separated timing eras whose minutes are left out of the fit")
    p.add_argument("--lags", default=None, help="comma-separated ACF lags in seconds")
    p.add_argument("--components", type=int, default=COMPONENTS, help="number of timescales (3)")
    p.add_argument("--max-lag-hours", type=float, default=4.0,
                   help="upper bound for the slowest time constant, in hours")
    p.add_argument("--out-dir", default=paths.RESEARCH)
    return p
