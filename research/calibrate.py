"""Real-data calibration of the search statistic, and a power check.

Two questions, both answerable only against the live log:

1. **Is ``p_false`` honest?** Search clips in references they were *not* recorded against, at 60,
   120, 180 and 300 s, against whole other days and the other keeper's log. If the statistic is
   calibrated, P(p_false <= x) <= x for x = 0.1, 0.01, 0.001, as in the synthetic test
   (``tests/test_enf.py::test_p_false_is_calibrated_for_clips_not_in_the_log``) and in docs/method.md.
   A "found" under the shipped verdict policy on a null trial is a false accusation.

2. **Does a clip that is in the reference get placed?** Search the same clips where they belong,
   with and without the claimed-time window, and read the start off to the second.

Null references are selected so the clip's true time is outside them by construction, and true
times come from the manifest's metadata (capture sidecars, field log, container tags) or the raw
store's index, never from the search itself. See ``docs/roadmap.md`` and ``docs/video-enf-research.md``.

The calibration claim is made only over trials the product can reach: clips with at least
``sell.min_usable_seconds`` of usable hum, because a shorter clip is refused before payment and
never searches. Every trial records the score, whether the search gates pass (`would_verify`), and
whether the whole journey would have sold and found it (`found`). The shipped policy has no
calibration curve, so `p_false_cal` equals the raw score; a candidate policy carrying a
`found.p_false_curve` (from `research fit`) can be scored with `--policy` before anyone ships one.

Each rate also carries an exact one-sided 95% upper bound (Clopper-Pearson): "no failure observed"
over n trials only means the true rate is below that bound, which for the 0.001 gate is usually
several times the nominal. The pooled rows count recordings beside trials, because trials of one
recording are the same audio.
"""
import datetime as dt
import hashlib
import json
import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from scipy.stats import beta

from enf import audio
from enf.__main__ import hum_json
from enf.config import DEFAULT_ESTIMATOR, DEFAULT_QUALITY
from enf.errors import ClipRejected
from enf.hum import precheck
from enf.search import search
from enf.series import Series, read_jsonl

from . import paths, rawclips

VERSION = 1
LENGTHS = (60, 120, 180, 300)
XS = (0.1, 0.01, 0.001)
CLAIM_MARGIN_S = 300          # the narrow domain: a user's claimed window, +/- 5 min
MIN_NARROW_S = 600
FS = audio.DECODE_FS

ESTIMATOR_SIG = hashlib.sha256(json.dumps(
    {"estimator": asdict(DEFAULT_ESTIMATOR), "quality": asdict(DEFAULT_QUALITY)},
    sort_keys=True).encode()).hexdigest()[:16]


def log(*a):
    import sys
    print(*a, file=sys.stderr, flush=True)


@dataclass
class Ref:
    name: str
    series: Series

    @property
    def span(self):
        return (self.series.t0, self.series.end)


@dataclass
class Measured:
    """One clip, one length, measured once and reused for every reference it is tried against."""
    id: str
    stratum: str
    length_s: int
    true_start: float | None
    provenance: str
    confidence: str
    precision_s: float         # how far the true start may be from true_start (0 for the raw index)
    source: str                # file hash or run signature: what the measurement was made from
    hum: dict
    readings: object

    @property
    def usable_seconds(self):
        """Seconds of usable hum, exactly HumReport.usable_seconds (one reading per hop second)."""
        return int(np.sum(self.readings.valid))


# ---------------------------------------------------------------- references

def _records(directory):
    return list(read_jsonl(sorted(Path(directory).glob("*.jsonl"))))


def _pack(name, records, out_dir):
    keeper_id = hashlib.sha256(name.encode()).digest()[:8]
    series = Series.from_records(records, keeper_id=keeper_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    series.write(out_dir / f"{name}.series")
    return Ref(name, series)


def build_references(mac_minutes, pi_minutes, out_dir):
    """One reference per keeper, plus one per Pi UTC day: the day series are the holdouts, so a
    clip recorded on one day is searched against whole other days. Rebuilt every run from the
    minute records, which is cheap and cannot go stale."""
    refs = []
    mac = _records(mac_minutes)
    if mac:
        refs.append(_pack("mac", mac, out_dir))
        log(f"[calibrate] reference mac: {len(mac)} minutes")
    pi = _records(pi_minutes)
    if pi:
        refs.append(_pack("pi_all", pi, out_dir))
        by_day = {}
        for r in pi:
            day = dt.datetime.fromtimestamp(r["minute_start_unix"], dt.timezone.utc).strftime("%Y%m%d")
            by_day.setdefault(day, []).append(r)
        for day in sorted(by_day):
            refs.append(_pack(f"pi_day_{day}", by_day[day], out_dir))
        log(f"[calibrate] reference pi_all: {len(pi)} minutes, {len(by_day)} day holdouts")
    return refs


def _load_eras(index_path):
    p = Path(index_path)
    return rawclips.eras(rawclips.load_index(p)) if p.exists() else []


# ---------------------------------------------------------------- measurements

class MeasureCache:
    """The expensive part, once: 0.6 s of compute per 60 s of clip. Measurements are keyed by clip
    and length and pinned to the estimator config and the exact source bytes, so a changed
    estimator or a re-recorded file recomputes instead of replaying."""

    def __init__(self, path):
        self.path = Path(path)
        self.rows = {}
        if self.path.exists():
            with open(self.path) as fh:
                for line in fh:
                    if line.strip():
                        row = json.loads(line)
                        self.rows[row["key"]] = row

    def get(self, key, source):
        row = self.rows.get(key)
        if row is None or row["estimator"] != ESTIMATOR_SIG or row["source"] != source:
            return None
        from enf.estimator import Readings
        return Readings(int(row["harmonic"]),
                        np.array(row["t"], float),
                        np.array(row["f_raw"], float),
                        np.array(row["snr_db"], float),
                        np.array(row["valid"], bool))

    def put(self, key, source, readings):
        if (key in self.rows and self.rows[key]["source"] == source
                and self.rows[key]["estimator"] == ESTIMATOR_SIG):
            return
        row = {"key": key, "estimator": ESTIMATOR_SIG, "source": source,
               "harmonic": readings.harmonic,
               "t": [float(x) for x in readings.t],
               "f_raw": [float(x) for x in readings.f_raw],
               "snr_db": [float(x) for x in readings.snr_db],
               "valid": [bool(x) for x in readings.valid]}
        self.rows[key] = row
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a") as fh:
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")


def _measure(samples, measured_id, stratum, length_s, truth, source, cache):
    """The product's own path for one clip: decode already done, precheck, best band. Returns None
    when the clip carries no usable hum, which is a result, not an error."""
    key = f"{measured_id}|{length_s}"
    readings = cache.get(key, source)
    report = None
    if readings is None:
        try:
            report = precheck(samples, FS)
        except ClipRejected:
            return None
        if not report.ok:
            return None
        readings = report.best.readings
        cache.put(key, source, readings)
    if report is None:                      # from cache: no full report to show
        hum = {"usable": True, "harmonic": readings.harmonic, "cached": True}
    else:
        hum = hum_json(report)
    if stratum == "keeper_raw":
        provenance, confidence, precision = "raw_index", "high", 0.0
    else:
        provenance = "unknown" if truth is None else truth[1]
        confidence = "none" if truth is None else truth[2]
        precision = 0.0 if truth is None or len(truth) < 4 or truth[3] is None else float(truth[3])
    return Measured(id=measured_id, stratum=stratum, length_s=length_s,
                    true_start=None if truth is None else float(truth[0]),
                    provenance=provenance, confidence=confidence, precision_s=precision,
                    source=source, hum=hum, readings=readings)


def user_clip_measurements(manifest, lengths, cache):
    """Manifest entries with usable hum and a known time, cut to each length from the start."""
    for entry in manifest["files"]:
        hum, t = entry["hum"], entry["truth"]
        if not hum or not hum["usable"] or not entry["truth"]["start_unix"]:
            continue
        path = paths.resolve(entry["path"])
        if entry.get("decode_error"):
            continue
        try:
            samples = audio.decode(path)
        except ClipRejected:
            continue
        for length in lengths:
            if len(samples) < length * FS:
                continue
            measured = _measure(samples[:length * FS], f"clip:{entry['path']}", "user_clip",
                                length, (t["start_unix"], t["provenance"], t["confidence"],
                                         t.get("precision_s")),
                                entry["file_sha256"], cache)
            if measured:
                yield measured


def keeper_raw_measurements(runs, lengths, stride, cache):
    """Keeper-raw windows: real antenna audio, true times from the capture index, one run in memory
    at a time. Every Nth non-overlapping window is used when ``stride`` > 1. Each window is
    resampled to the UTC sample rate (rawclips.utc_rate_clip) so the card's clock error cannot show
    up as a level, and the cache source includes that build version so older measurements do not
    replay."""
    build = "utc-rate-v1"
    for run in runs:
        samples = run.pcm()
        segments = json.dumps(
            [[s["file"], s["n"], round(s["t_start"], 3)] for s in run.segments]).encode()
        source = hashlib.sha256(build.encode() + segments).hexdigest()[:16]
        for length in lengths:
            for window in rawclips.windows(run, length, stride_s=stride * length):
                raw = samples[window.offset_sample:window.offset_sample + length * FS]
                clip = rawclips.utc_rate_clip(raw, run.s_per_sample)
                measured = _measure(clip, f"raw:{run.name}:{int(round(window.true_start))}", "keeper_raw",
                                    length, (window.true_start, "raw_index", "high"), source, cache)
                if measured:
                    yield measured
        run.unload()


# ---------------------------------------------------------------- trials

def classify_reference(span, true_start, precision_s=0.0):
    """power: the clip's true time is in this reference. null: it can never have been recorded at
    any of the searched locations. unknown: no truth to test, or a truth too imprecise to say which
    side of the reference's edge it falls (a minute-precision stamp within a minute of a day
    boundary)."""
    if true_start is None:
        return "unknown"
    lo, hi = true_start - precision_s, true_start + precision_s
    if span[0] <= lo and hi < span[1]:
        return "power"
    if hi < span[0] or lo >= span[1]:
        return "null"
    return "unknown"


def narrow_null_domain(span, true_start, margin=CLAIM_MARGIN_S, need_s=MIN_NARROW_S):
    """The product's narrow-window scenario, on a wrong day: the claimed window is the clip's own
    time of day inside the null reference. None when that window does not fit the reference."""
    if true_start is None or span[1] - span[0] < need_s + 2 * margin:
        return None
    day_start = span[0] - span[0] % 86400
    mapped = day_start + true_start % 86400
    if not span[0] + margin <= mapped <= span[1] - margin:
        return None
    return (int(round(mapped - margin)), int(round(mapped + margin)))


def curve_multiplier(domain_locations, curve):
    """The policy's scope multiplier: the first point covering the scope, else the last; 1 with no
    curve."""
    if not curve:
        return 1
    for point in curve:
        if domain_locations <= point["max_domain_locations"]:
            return point["multiplier"]
    return curve[-1]["multiplier"]


def calibrated_p_false(raw, domain_locations, curve):
    """Raw -> the value the verdict decides on.
    An unscored or out-of-tolerance trial scores 1.0, as the synthetic calibration test does."""
    if raw is None or domain_locations is None:
        return 1.0
    return min(1.0, raw * curve_multiplier(domain_locations, curve))


def would_verify(scores, policy, p_cal):
    """decide()'s gates on one search result, on the calibrated p_false. Nothing is tuned per
    trial; this is the shipped policy read as data."""
    if scores is None or not scores.get("level_in_tolerance") or scores.get("p_false") is None:
        return False
    found, evidence = policy["found"], policy["evidence"]
    return (p_cal <= found["max_p_false"]
            and scores["best"]["rms_mhz"] <= found["max_rms_mhz"]
            and scores["places"] == 1
            and scores["n_eff"] >= evidence["min_n_eff"]
            and scores["valid_fraction"] >= evidence["min_valid_fraction"]
            and scores["null"]["locations"] >= evidence["min_null_locations"])


def is_found(scores, policy, p_cal, usable_seconds):
    """The product's reachability: the search gates pass and the pre-check would have sold it.
    A clip below sell.min_usable_seconds is refused before payment and never searches, so its
    trials are not false-accusation risks and leave the calibration population."""
    return would_verify(scores, policy, p_cal) and usable_seconds >= policy["sell"]["min_usable_seconds"]


def _one_trial(measured, ref, kind, domain, domain_from, domain_to, policy):
    scores = search(measured.readings, ref.series, int(domain_from), int(domain_to))
    raw = None if scores is None else scores.get("p_false")
    in_tolerance = bool(scores and scores.get("level_in_tolerance") and raw is not None)
    best = None if scores is None else scores["best"]["start_unix"]
    truth = None if measured.true_start is None else int(round(measured.true_start))
    p_eff = float(raw) if in_tolerance else 1.0
    domain_locations = None if scores is None else scores["domain_locations"]
    p_cal = calibrated_p_false(p_eff, domain_locations, policy["found"].get("p_false_curve"))
    row = {
        "clip": measured.id, "stratum": measured.stratum, "length_s": measured.length_s,
        "truth": truth, "provenance": measured.provenance, "confidence": measured.confidence,
        "precision_s": measured.precision_s,
        "usable_seconds": measured.usable_seconds,
        "ref": ref.name, "kind": kind, "domain": domain,
        "domain_from": int(domain_from), "domain_to": int(domain_to),
        "scored": scores is not None, "best_start": best,
        "delta_s": None if (scores is None or truth is None) else best - truth,
        "p_false": p_eff, "p_false_raw": raw, "p_false_cal": p_cal,
        "level_in_tolerance": in_tolerance,
        "places": None if scores is None else scores["places"],
        "rms_mhz": None if scores is None else scores["best"]["rms_mhz"],
        "level_mhz": None if scores is None else scores["best"]["level_mhz"],
        "best_score": None if scores is None else scores["best"]["score"],
        "n_eff": None if scores is None else scores["n_eff"],
        "valid_fraction": None if scores is None else scores["valid_fraction"],
        "null_locations": None if scores is None else scores["null"]["locations"],
        "null_in_tolerance": None if scores is None else scores["null"]["in_tolerance"],
        "null_u": None if scores is None else scores["null"]["threshold"],
        "null_alpha": None if scores is None else scores["null"]["alpha"],
        "domain_locations": domain_locations,
        "would_verify": would_verify(scores, policy, p_cal),
        "found": is_found(scores, policy, p_cal, measured.usable_seconds),
    }
    return row


def trials_for(measured, refs, policy):
    """Every (clip, reference, domain) trial. Domains: the full reference (the no-hint search), and
    the claimed window (the product's flow); null trials get the same two, the narrow one mapped to
    the same time of day on the wrong day."""
    if measured.true_start is None:
        return
    for ref in refs:
        kind = classify_reference(ref.span, measured.true_start, measured.precision_s)
        if kind == "unknown":
            continue
        domains = [("full", ref.span[0], ref.span[1])]
        if kind == "power":
            domains.append(("narrow",
                            round(measured.true_start) - CLAIM_MARGIN_S,
                            round(measured.true_start) + CLAIM_MARGIN_S))
        else:
            narrow = narrow_null_domain(ref.span, measured.true_start)
            if narrow:
                domains.append(("narrow", narrow[0], narrow[1]))
        for name, lo, hi in domains:
            yield _one_trial(measured, ref, kind, name, lo, hi, policy)


# ---------------------------------------------------------------- summaries

def _grouped(trials, keys):
    buckets = {}
    for row in trials:
        buckets.setdefault(tuple(row[k] for k in keys), []).append(row)
    return [{**dict(zip(keys, k)), "trials": v} for k, v in sorted(buckets.items())]


def upper95(count, n):
    """Exact one-sided 95% upper bound on a binomial rate (Clopper-Pearson)."""
    if n == 0:
        return 1.0
    return 1.0 if count >= n else float(beta.ppf(0.95, count + 1, n - count))


def _rate_cells(t, xs, key):
    n = len(t)
    out = []
    for x in xs:
        count = sum(1 for row in t if row[key] <= x)
        rate = count / n
        threshold = x + 3 * math.sqrt(x * (1 - x) / n)
        bound = upper95(count, n)
        out.append({"x": x, "count": count, "rate": rate, "threshold": threshold,
                    "pass": rate <= threshold, "weak": n * x < 1,
                    "upper95": bound, "upper95_ratio": bound / x})
    return out


def summarize_null(trials, xs=XS, sell_floor=0):
    """Per (stratum, length, domain), over the trials the product can reach (usable hum at least
    ``sell_floor``): the empirical distribution of the *reported* (calibrated) p_false against its
    nominal, with the same 3-sigma rule the synthetic calibration test uses, plus how many ended
    in a false 'found'. `raw_rates` scores the uncalibrated value beside it, so a report with a
    curve shows before and after. `weak` marks a cell with fewer than one expected event at that
    x, where the check cannot say anything either way. Unsold trials are excluded from the claim
    and counted in ``n_unsold``: below the sell floor the product refuses the clip before it ever
    searches, so those trials are not false-accusation risks."""
    rows = []
    for group in _grouped([t for t in trials if t["kind"] == "null"],
                          ("stratum", "length_s", "domain")):
        all_trials = group["trials"]
        t = [row for row in all_trials if row.get("usable_seconds", 0) >= sell_floor]
        if not t:
            continue
        n = len(t)
        rates = _rate_cells(t, xs, "p_false_cal")
        raw_rates = _rate_cells(t, xs, "p_false")
        failed = [r for r in rates if not r["pass"]]
        weak = [r for r in rates if r["weak"]]
        rows.append({k: group[k] for k in ("stratum", "length_s", "domain")}
                    | {"n_trials": n, "n_unsold": len(all_trials) - n,
                       "n_clips": len({row["clip"] for row in t}),
                       # files vs recordings: a re-exported clip is several files, one truth
                       "n_recordings": len({(row["stratum"], row["truth"]) for row in t
                                            if row["truth"] is not None}),
                       "false_found": sum(1 for row in t if row["found"]),
                       "rates": rates, "raw_rates": raw_rates,
                       "verdict": "FAIL" if failed else ("weak" if weak else "calibrated")})
    return rows


def summarize_null_pooled(trials, xs=XS, sell_floor=0):
    """Per stratum, every sellable null trial at once: the headline numbers. False accusations are
    counted by trial and by recording (a recording counts once if any of its trials was falsely
    found), because the trials of one recording are the same audio and the recording count is the
    honest sample size for the bound. Rates at x are per trial only: a recording's lowest p over
    its ~14 trials is not comparable to x."""
    rows = []
    for group in _grouped([t for t in trials if t["kind"] == "null"
                           and t.get("usable_seconds", 0) >= sell_floor], ("stratum",)):
        t = group["trials"]
        by_rec = {}
        for row in t:
            by_rec.setdefault((row["stratum"], row["truth"]), []).append(row)
        recs = list(by_rec.values())
        false_found = sum(1 for row in t if row["found"])
        rec_found = sum(1 for r in recs if any(row["found"] for row in r))
        rows.append({"stratum": group["stratum"], "n_trials": len(t), "n_recordings": len(recs),
                     "false_found": false_found, "false_found_upper95": upper95(false_found, len(t)),
                     "recordings_false_found": rec_found,
                     "recordings_false_found_upper95": upper95(rec_found, len(recs)),
                     "rates": _rate_cells(t, xs, "p_false_cal")})
    return rows


def summarize_power(trials, xs=XS, sell_floor=0):
    """Per (stratum, length, domain): did the search read the right second, and how sure was it.
    `would_verify` is the search gates alone (what the statistic says even for a clip the product
    would refuse to sell); `found` is the product's full journey. Medians report the calibrated
    value beside the raw one. Placement (at truth, within 1 s, median |delta|) is measured only
    against high-confidence truths: a minute-precise or contested stamp cannot grade a second."""
    rows = []
    for group in _grouped([t for t in trials if t["kind"] == "power"],
                          ("stratum", "length_s", "domain")):
        t = group["trials"]
        scored = [row for row in t if row["scored"]]
        graded = [row for row in scored if row.get("confidence", "high") == "high"]
        deltas = sorted(abs(row["delta_s"]) for row in graded if row["delta_s"] is not None)

        def median(values):
            return None if not values else sorted(values)[len(values) // 2]

        prov = {}
        for row in t:
            prov[row["provenance"]] = prov.get(row["provenance"], 0) + 1
        rows.append({k: group[k] for k in ("stratum", "length_s", "domain")}
                    | {"n_trials": len(t),
                       "n_unsold": sum(1 for row in t if row.get("usable_seconds", 0) < sell_floor),
                       "n_scored": len(scored), "n_placement_graded": len(graded),
                       "provenance": prov,
                       "at_truth": sum(1 for d in deltas if d == 0),
                       "within_1s": sum(1 for d in deltas if d <= 1),
                       "would_verify": sum(1 for row in t if row["would_verify"]),
                       "found": sum(1 for row in t if row["found"]),
                       "median_abs_delta_s": median(deltas),
                       "median_p_false": median([row["p_false_cal"] for row in scored]),
                       "median_p_false_raw": median([row["p_false"] for row in scored])})
    return rows


# ---------------------------------------------------------------- report

CAVEATS = [
    "Null trials are clips searched against references that do not contain their true time: other "
    "UTC days of the Pi log, or the other keeper's log. The clip therefore cannot have been "
    "recorded at any searched location.",
    "True times come from capture sidecars, the field log, container creation tags, or the raw "
    "store's index, never from the search. A re-export's tag is its export time: when a file's "
    "decoded hum is near-identical to another's, the group's earliest tag is used as the capture "
    "time and the override is noted in the manifest.",
    "Trials that share a clip (the same clip against several null references) are correlated, so "
    "the binomial 3-sigma bound is approximate. n_clips is reported beside n_trials; cells with "
    "fewer than one expected event at an x are marked weak and prove nothing.",
    "Keeper-raw trials use the Mac keeper's own antenna audio: real grid, same estimator, but a "
    "cleaner signal than a phone clip. They are reported as their own stratum, never pooled "
    "silently with user clips.",
    "Only trials with at least sell.min_usable_seconds of usable hum enter the calibration claim: "
    "the product refuses a shorter clip before payment, so it never searches and cannot falsely "
    "accuse. Unsold trials stay in the report (n_unsold) and their would_verify is still shown for "
    "the power table, where it says what the search alone would have decided.",
    "p_false is the signal-layer score the shipped verdict decides on. p_false_cal is the same "
    "score after a candidate policy's found.p_false_curve, when --policy names one; the shipped "
    "policy has none, so the two are equal.",
    "'≤95%' is the exact one-sided 95% upper bound on the true rate given the count. A cell with "
    "no failure still allows a true rate up to that bound: it is the most this data can rule out.",
    "The pooled table counts recordings beside trials. Trials of one recording share its audio, so "
    "the recording count is the honest sample size; its bound is the one to quote.",
    "Placement (at truth, within 1 s) is graded only against high-confidence truths: second-precise "
    "and uncontradicted. A truth whose precision straddles a reference's edge is neither null nor "
    "power for that reference and is skipped.",
]


def write_report(out_dir, tag, doc):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"calibration-{tag}.json"
    json_path.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")

    def rate_cell(cell):
        flag = "" if cell["pass"] else (" FAIL" if not cell["weak"] else " weak")
        return f"{cell['rate']:.4f} (≤{cell['threshold']:.4f}){flag}"

    lines = [
        f"# Real-data calibration: {tag}", "",
        f"Generated {dt.datetime.fromtimestamp(doc['generated_unix'], dt.timezone.utc).isoformat()} · "
        f"{doc['elapsed_s']:.0f} s · measurements: {doc['measurements']}", "",
        "## Null trials, pooled — every sellable trial per stratum", "",
        "| stratum | trials | recordings | false found (≤95%) | recordings falsely found (≤95%) | "
        + " | ".join(f"P(p≤{x}) (≤95%)" for x in XS) + " |",
        "| --- | --- | --- | --- | --- | " + " --- |" * len(XS),
    ]
    for row in doc.get("null_pooled", []):
        lines.append(
            f"| {row['stratum']} | {row['n_trials']} | {row['n_recordings']} "
            f"| {row['false_found']} (≤{row['false_found_upper95']:.4f}) "
            f"| {row['recordings_false_found']} (≤{row['recordings_false_found_upper95']:.3f}) | "
            + " | ".join(f"{c['rate']:.4f} (≤{c['upper95']:.4f}, {c['upper95_ratio']:.1f}× x)"
                         for c in row["rates"]) + " |")
    lines += ["", "## Null trials — the clip was not recorded at any searched location", ""]
    if doc["null_summary"]:
        lines += [
            "| stratum | clip s | domain | trials | unsold | recordings | false found | "
            + " | ".join(f"P(cal p≤{x})" for x in XS) + " | ≤95% at 0.001 | verdict |",
            "| --- | --- | --- | --- | --- | --- | --- | " + " --- |" * (len(XS) + 2),
        ]
        for row in doc["null_summary"]:
            bound = row["rates"][-1]["upper95"]
            lines.append(f"| {row['stratum']} | {row['length_s']} | {row['domain']} | {row['n_trials']} "
                         f"| {row['n_unsold']} | {row['n_recordings']} | {row['false_found']} | "
                         + " | ".join(rate_cell(c) for c in row["rates"])
                         + f" | {bound:.4f} | {row['verdict']} |")
    else:
        lines.append("_No sellable null trials ran._")
    lines += ["", "## Power trials — the clip was in the reference", "",
              "| stratum | clip s | domain | trials | unsold | at truth | within 1 s | "
              "would verify | found | med p_false | med raw | med |Δ| | provenance |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for row in doc["power_summary"]:
        prov = ", ".join(f"{k}:{v}" for k, v in sorted(row["provenance"].items()))
        lines.append(f"| {row['stratum']} | {row['length_s']} | {row['domain']} | {row['n_trials']} "
                     f"| {row['n_unsold']} | {row['at_truth']} | {row['within_1s']} "
                     f"| {row['would_verify']} | {row['found']} | {row['median_p_false']} "
                     f"| {row['median_p_false_raw']} | {row['median_abs_delta_s']} | {prov} |")
    sell_floor = doc["policy"]["gates"]["sell"]["min_usable_seconds"]
    calls = sorted((t for t in doc["trials"] if t["kind"] == "null" and t["scored"]
                    and t["usable_seconds"] >= sell_floor), key=lambda t: t["p_false_cal"])[:5]
    if calls:
        lines += ["", "### Closest calls — sellable null trials nearest a false accusation", "",
                  "| p_false raw | p_false cal | clip | ref | domain | rms mHz | places | found by policy |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for c in calls:
            clip = c["clip"] if len(c["clip"]) <= 40 else "…" + c["clip"][-39:]
            lines.append(f"| {c['p_false']:.3g} | {c['p_false_cal']:.3g} | {clip} | {c['ref']} | {c['domain']} "
                         f"| {c['rms_mhz']:.2f} | {c['places']} | {'yes' if c['found'] else 'no'} |")
    lines += ["", "## Caveats", ""] + [f"- {c}" for c in doc["caveats"]] + [""]
    md_path = out_dir / f"calibration-{tag}.md"
    md_path.write_text("\n".join(lines) + "\n")
    return json_path, md_path


# ---------------------------------------------------------------- cli

def add_args(sub):
    p = sub.add_parser("calibrate", help="is p_false honest on real data; are clips placed")
    p.add_argument("--manifest", default=paths.MANIFEST)
    p.add_argument("--mac-minutes", default=paths.MAC_MINUTES)
    p.add_argument("--pi-minutes", default=paths.PI_MINUTES)
    p.add_argument("--series-dir", default=paths.SERIES)
    p.add_argument("--policy", default=paths.POLICY, help="the shipped verdict policy")
    p.add_argument("--raw-dir", default=paths.MAC_RAW, help="keeper raw store for raw-clip trials")
    p.add_argument("--pi-index", default=paths.PI_RAW_INDEX,
                   help="Pi raw index, for the timing era recorded on each trial")
    p.add_argument("--lengths", default=",".join(str(x) for x in LENGTHS),
                   help="comma-separated clip lengths in seconds")
    p.add_argument("--raw-stride", type=int, default=1, metavar="N",
                   help="use every Nth non-overlapping keeper-raw window (1 = all; more = faster)")
    p.add_argument("--no-raw", action="store_true", help="skip the keeper-raw clip stratum")
    p.add_argument("--no-user-clips", action="store_true", help="skip manifest user clips")
    p.add_argument("--tag", default=None, help="report name (default: run timestamp)")
    p.add_argument("--quick", action="store_true",
                   help="smoke test: 60/120 s clips, every 6th keeper-raw window")
    p.add_argument("--out-dir", default=paths.RESEARCH)
    return p


def run(a):
    started = time.monotonic()
    manifest_path = paths.resolve(a.manifest)
    if not manifest_path.exists():
        raise SystemExit(f"[calibrate] no manifest at {manifest_path}; run `python3 -m research manifest` first")
    manifest = json.loads(manifest_path.read_text())

    lengths = tuple(int(x) for x in a.lengths.split(",") if x.strip())
    stride = a.raw_stride
    if a.quick:
        lengths, stride = (60, 120), 6
    policy = json.loads(paths.resolve(a.policy).read_text())
    policy_sha = hashlib.sha256(paths.resolve(a.policy).read_bytes()).hexdigest()[:16]

    refs = build_references(a.mac_minutes, a.pi_minutes, paths.resolve(a.series_dir))
    if not refs:
        raise SystemExit("[calibrate] no keeper minutes found: nothing to search against")

    cache = MeasureCache(paths.resolve(a.out_dir) / "measurements.jsonl")
    measured = []
    if not a.no_user_clips:
        for m in user_clip_measurements(manifest, lengths, cache):
            measured.append(m)
        log(f"[calibrate] user clips: {len(measured)} measurements")
    if not a.no_raw:
        runs = rawclips.load_runs(Path(a.raw_dir) / "index.jsonl", a.raw_dir)
        log(f"[calibrate] keeper-raw: {len(runs)} runs, "
            f"{sum(r.n_samples for r in runs) / FS / 3600:.2f} h, stride {stride}")
        for m in keeper_raw_measurements(runs, lengths, stride, cache):
            measured.append(m)
    log(f"[calibrate] {len(measured)} measurements; running trials")

    trials = []
    for i, m in enumerate(measured, 1):
        trials.extend(trials_for(m, refs, policy))
        if i % 25 == 0 or i == len(measured):
            log(f"[calibrate] trials: {i}/{len(measured)} clips, {len(trials)} trials")
    if not trials:
        raise SystemExit("[calibrate] no trials ran: every clip lacked a known time or usable hum")

    # The keeper's timing era at each truth (sample clock vs USB frame) is the difference between
    # the Pi's Dec-5 morning and everything after it; recorded per trial so a bad-era placement is
    # explained in the report rather than looking like search noise.
    mac_eras, pi_eras = _load_eras(Path(a.raw_dir) / "index.jsonl"), _load_eras(a.pi_index)
    for row in trials:
        era_list = mac_eras if row["ref"] == "mac" else pi_eras
        row["era"] = rawclips.era_at(era_list, row["truth"]) if row["truth"] is not None else None

    tag = a.tag or dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    sell_floor = policy["sell"]["min_usable_seconds"]
    doc = {
        "v": VERSION,
        "generated_unix": int(time.time()),
        "elapsed_s": round(time.monotonic() - started, 1),
        "quick": bool(a.quick),
        "inputs": {"manifest": paths.show(manifest_path),
                   "mac_minutes": paths.show(a.mac_minutes), "pi_minutes": paths.show(a.pi_minutes),
                   "raw_dir": paths.show(a.raw_dir), "policy": paths.show(a.policy)},
        "policy": {"id": policy.get("id"), "sha256": policy_sha, "gates": policy},
        "sell_floor_s": sell_floor,
        "p_false_curve": policy["found"].get("p_false_curve"),
        "estimator_sig": ESTIMATOR_SIG,
        "references": [{"name": r.name, "t0": r.series.t0, "end": r.series.end,
                        "seconds": len(r.series.q)} for r in refs],
        "measurements": (f"{len(measured)} (cached + fresh; user clips + keeper raw, "
                          f"lengths {list(lengths)}, raw stride {stride})"),
        "trials": trials,
        "null_pooled": summarize_null_pooled(trials, sell_floor=sell_floor),
        "null_summary": summarize_null(trials, sell_floor=sell_floor),
        "power_summary": summarize_power(trials, sell_floor=sell_floor),
        "caveats": CAVEATS,
    }
    json_path, md_path = write_report(paths.resolve(a.out_dir), tag, doc)
    print(f"[calibrate] wrote {json_path}")
    print(f"[calibrate] wrote {md_path}")
    for row in doc["null_pooled"]:
        print(f"[calibrate] pooled {row['stratum']:10s} trials={row['n_trials']} rec={row['n_recordings']} "
              f"false_found={row['false_found']} (<= {row['false_found_upper95']:.4f}) "
              f"rec falsely found={row['recordings_false_found']} "
              f"(<= {row['recordings_false_found_upper95']:.3f})")
    for row in doc["null_summary"]:
        worst = next((c for c in row["rates"] if not c["pass"]), None)
        mark = "FAIL" if worst else ("weak" if any(c["weak"] for c in row["rates"]) else "ok")
        print(f"[calibrate] null {row['stratum']:10s} {row['length_s']:3d}s {row['domain']:5s} "
              f"n={row['n_trials']:4d} unsold={row['n_unsold']:4d} rec={row['n_recordings']:3d} "
              f"false_found={row['false_found']} {mark}")
    for row in doc["power_summary"]:
        print(f"[calibrate] power {row['stratum']:10s} {row['length_s']:3d}s {row['domain']:5s} "
              f"n={row['n_trials']:3d} unsold={row['n_unsold']:3d} at_truth={row['at_truth']:3d} "
              f"would_verify={row['would_verify']:3d} found={row['found']:3d} "
              f"med p={row['median_p_false']} med |d|={row['median_abs_delta_s']}")
    return doc
