"""Fitting the verdict policy's p_false scope-calibration curve.

The acceptance metric is the one that failed: on null trials (the clip was not recorded at any
searched location) the *reported* p_false must satisfy P(p_false <= x) <= x, tested with the same
3-sigma rule as tests/test_enf.py and docs/method.md. The reported value under a policy with a curve
is raw x m(scope), so for each bucket of domain_locations we solve for the smallest multiplier
m >= 1 that makes that hold on the fit recordings, then check it on disjoint holdout recordings.

Each stratum is fitted on its own as well as pooled: the keeper's antenna audio is most of the
trials and is cleaner than a phone clip, so a pooled curve describes the keeper's audio and can
hide what phone clips need. The per-stratum fit is the one to trust; a stratum too thin to fit is
reported as such, never borrowed from another.

The output is a candidate, scored by `research calibrate --policy <a policy carrying it>`. The
shipped verdict policy has no curve, and the API would have to learn to apply one first. Multipliers round up, so a fitted number never weakens the gate; validation is
reported, never assumed.
"""
import hashlib
import json
import math
import time
from pathlib import Path

from . import paths
from .calibrate import upper95

VERSION = 1
BINS = (400, 1000, 2000, 10000)   # max_domain_locations buckets; must cover the product's max scope
XS = (0.1, 0.01, 0.001)           # the thresholds the calibration claim is made at
RAW_FLOOR = 1e-12                 # a reported 0 cannot be un-extrapolated; treated as this rarity
HOLDOUT_EVERY = 3                 # every 3rd recording (sorted) is held out
MIN_HOLDOUT = 50                  # fewer trials than this: too thin to call the cell either way


def log(*a):
    import sys
    print(*a, file=sys.stderr, flush=True)


def threshold(x, n):
    """The 3-sigma allowance on an observed rate, matching the synthetic calibration test."""
    return x + 3 * math.sqrt(x * (1 - x) / n)


def split_recordings(clips, holdout_every=HOLDOUT_EVERY):
    """Disjoint fit/holdout recording sets, deterministic in sorted clip order."""
    ordered = sorted(set(clips))
    holdout = {c for i, c in enumerate(ordered) if i % holdout_every == 0}
    return ordered, {c for c in ordered if c not in holdout}, holdout


def _bucket(domain_locations, bins):
    for i, upper in enumerate(bins):
        if domain_locations <= upper:
            return i
    return len(bins) - 1            # beyond the last point the last multiplier applies


def _satisfy(raw, x):
    """The smallest m >= 1 whose fit-set violation rate at x is within the 3-sigma allowance.

    Walks the order statistics down from the largest count the allowance permits; below the
    minimum (or when no finite order statistic works) it pushes x/m just under the rarest
    observed score, so zero fit recordings count as violations."""
    n, ordered = len(raw), sorted(raw)
    allow = threshold(x, n) * n
    for j in range(int(math.floor(allow)), 0, -1):
        m = max(x / ordered[j - 1], 1.0)
        if sum(v * m <= x for v in raw) <= allow:
            return m
    return max((x / ordered[0]) * (1 + 1e-6), 1.0)


def _rates(raw, m, xs):
    n = len(raw)
    out = []
    for x in xs:
        count = sum(1 for v in raw if v * m <= x)
        out.append({"x": x, "count": count, "rate": count / n, "threshold": threshold(x, n),
                    "upper95": upper95(count, n)})
    return out


def fit_curve(report, bins=BINS, xs=XS, holdout_every=HOLDOUT_EVERY, stratum=None):
    """Fit + validate the curve from a calibration report's trials.

    The report's `p_false` is the effective value (1.0 when the tail could not be fitted or the
    level was out of tolerance), exactly what the acceptance test scores; `p_false_raw` is kept
    for diagnosis. Fit and holdout are split by recording, never by trial: trials sharing a clip
    are the same audio."""
    trials = [t for t in report["trials"]
              if t["kind"] == "null" and t["scored"] and t["domain_locations"] is not None
              and (stratum is None or t["stratum"] == stratum)]
    if trials and "usable_seconds" not in trials[0]:
        raise ValueError("this report predates per-trial usable_seconds; re-run `research calibrate`")
    sell_floor = (report.get("policy", {}).get("gates", {}).get("sell", {})
                  .get("min_usable_seconds", 0))
    trials = [t for t in trials if t["usable_seconds"] >= sell_floor]
    if not trials:
        raise ValueError(f"no null trials at or above the sell floor ({sell_floor} s)")
    _, fit_ids, holdout_ids = split_recordings([t["clip"] for t in trials], holdout_every)
    floored = sum(1 for t in trials if t["p_false"] == 0)

    rows, curve = [], []
    for i, upper in enumerate(bins):
        lower = bins[i - 1] if i else 0
        cells = [t for t in trials if lower < t["domain_locations"] <= upper]
        fit = [t["p_false"] if t["p_false"] > 0 else RAW_FLOOR for t in cells if t["clip"] in fit_ids]
        hold = [t["p_false"] if t["p_false"] > 0 else RAW_FLOOR for t in cells if t["clip"] in holdout_ids]
        if not fit:
            log(f"[fit] bucket <= {upper}: no fit trials; skipped")
            continue
        multipliers = {x: _satisfy(fit, x) for x in xs}
        m = math.ceil(max(1.0, max(multipliers.values())) * 1000) / 1000   # round up: never weaken
        curve.append({"max_domain_locations": upper, "multiplier": m})
        fit_rates = _rates(fit, m, xs)
        fit_ok = all(r["rate"] <= r["threshold"] for r in fit_rates)

        if not hold:
            hold_rates, note = [], "no holdout trials"
        else:
            hold_rates = _rates(hold, m, xs)
            note = "" if len(hold) >= MIN_HOLDOUT else f"thin holdout ({len(hold)} < {MIN_HOLDOUT})"
        hold_ok = None if len(hold) < MIN_HOLDOUT else all(
            r["rate"] <= r["threshold"] for r in hold_rates)
        by_ref = {}
        for t in cells:
            if t["clip"] not in holdout_ids:
                continue
            by_ref.setdefault(t["ref"], []).append(t["p_false"] if t["p_false"] > 0 else RAW_FLOOR)
        rows.append({
            "max_domain_locations": upper, "n_fit": len(fit), "n_holdout": len(hold),
            "multipliers": [{"x": x, "multiplier": multipliers[x]} for x in xs], "multiplier": m,
            "fit_raw_rates": _rates(fit, 1.0, xs), "fit_rates": fit_rates, "fit_ok": fit_ok,
            "holdout_raw_rates": _rates(hold, 1.0, xs) if hold else [],
            "holdout_rates": hold_rates, "holdout_ok": hold_ok, "note": note,
            "holdout_by_ref": {r: _rates(v, m, xs) for r, v in sorted(by_ref.items())},
        })
        log(f"[fit] bucket <= {upper}: n_fit={len(fit)} n_hold={len(hold)} m={m} "
            f"fit_ok={fit_ok} holdout_ok={hold_ok}" + (f" ({note})" if note else ""))

    evaluable = [r for r in rows if r["holdout_ok"] is not None]
    return {
        "v": VERSION,
        "stratum": stratum or "pooled",
        "n_recordings": len(set(t["clip"] for t in trials)),
        "generated_unix": int(time.time()),
        "source": {"report": report.get("_path", "?"), "sha256": report.get("_sha256", "?")},
        "bins": list(bins), "xs": list(xs), "holdout_every": holdout_every,
        "fitted_for_min_usable_seconds": sell_floor,
        "raw_floor": RAW_FLOOR, "raw_values_floored": floored,
        "curve": curve,
        "buckets": rows,
        "validation_ok": bool(rows) and all(r["holdout_ok"] for r in evaluable) and len(evaluable) == len(rows),
        "fit_ok": all(r["fit_ok"] for r in rows),
    }


def add_args(sub):
    p = sub.add_parser("fit", help="fit the verdict policy's p_false curve from a calibration report")
    p.add_argument("--report", required=True, help="a calibration-*.json from `research calibrate`")
    p.add_argument("--bins", default=",".join(str(b) for b in BINS),
                   help="comma-separated max_domain_locations bucket bounds")
    p.add_argument("--holdout-every", type=int, default=HOLDOUT_EVERY,
                   help="every Nth sorted recording is held out (3)")
    p.add_argument("--out-dir", default=paths.RESEARCH)
    return p


def run(a):
    report_path = paths.resolve(a.report)
    if not report_path.exists():
        raise SystemExit(f"[fit] no report at {report_path}")
    raw = report_path.read_bytes()
    report = json.loads(raw)
    report["_path"] = paths.show(report_path)
    report["_sha256"] = hashlib.sha256(raw).hexdigest()
    bins = tuple(int(x) for x in a.bins.split(",") if x.strip())
    if any(b <= 0 for b in bins) or list(bins) != sorted(set(bins)):
        raise SystemExit("[fit] --bins must be unique positive integers in ascending order")
    if a.holdout_every < 2:
        raise SystemExit("[fit] --holdout-every must be at least 2")

    strata = sorted({t["stratum"] for t in report["trials"] if t["kind"] == "null"})
    fits = {}
    for stratum in [None] + strata:
        name = stratum or "pooled"
        try:
            fits[name] = fit_curve(report, bins=bins, holdout_every=a.holdout_every, stratum=stratum)
        except ValueError as e:
            log(f"[fit] {name}: {e}")
    if "pooled" not in fits:
        raise SystemExit("[fit] nothing to fit")
    doc = {**fits["pooled"], "by_stratum": {k: v for k, v in fits.items() if k != "pooled"}}
    tag = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out_dir = paths.resolve(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"curve-{tag}.json"
    out.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
    print(f"[fit] wrote {out}")
    print(f"[fit] validation_ok={doc['validation_ok']} fit_ok={doc['fit_ok']} "
          f"(source {doc['source']['report']})")
    print("[fit] candidate only: the shipped policy carries no curve (shipping one needs RECEIPT_VERSION 5)")
    for name, f in fits.items():
        print(f"[fit] {name}: {f['n_recordings']} recordings, curve {[c['multiplier'] for c in f['curve']]}, "
              f"validation_ok={f['validation_ok']}")
        for r in f["buckets"]:
            bound = r["fit_raw_rates"][-1]["upper95"]
            print(f"[fit]   <= {r['max_domain_locations']:5d} locs: m={r['multiplier']:>8} "
                  f"fit n={r['n_fit']:4d} {'ok' if r['fit_ok'] else 'FAIL'} | "
                  f"hold n={r['n_holdout']:4d} "
                  f"{'ok' if r['holdout_ok'] else ('FAIL' if r['holdout_ok'] is False else 'thin')} | "
                  f"raw P(p<=0.001) <= {bound:.4f} (95%)")
    return doc
