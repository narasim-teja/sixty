"""Splice analysis from the command line: one clip, or a batch over the manifest.

  python3 -m research splice CLIP --from T --to T2 [--reference SERIES ...]
  python3 -m research splice --manifest FILE            # batch: every real clip placed in a log

The batch is the false-alarm check: every manifest clip the product would actually sell, searched
the way the product searches it (claimed window and full reference), analysed for level jumps and
offset jumps. Synthetic joins are covered by tests/test_splice.py; this shows what the same
statistics do on pristine real recordings.
"""
import json
import time

import numpy as np

from enf import audio
from enf.errors import ClipRejected
from enf.hum import precheck
from enf.search import search
from enf.splice import analyse

from . import paths
from .calibrate import build_references, would_verify

CLAIM_MARGIN_S = 300
# What suggests an edit. Provisional, like SplicePolicy: if this reaches the product, these move into
# api/verdict-policy.json.
LEVEL_JUMP_MHZ = 3.0      # |mean after - mean before| above this
OFFSET_SPAN_S = 30        # two sustained stretches preferring times this far apart


def suspicions(report):
    """Why an `analyse` report suggests an edit, one phrase each; empty if nothing does."""
    out = []
    if report["level_jump_mhz"] > LEVEL_JUMP_MHZ:
        out.append(f"level jump {report['level_jump_mhz']:.2f} mHz at clip second {report['level_jump_at_rel_s']}")
    if report["offset_span_s"] >= OFFSET_SPAN_S:
        out.append(f"sustained preferred offsets span {report['offset_span_s']} s")
    return out


def log(*a):
    import sys
    print(*a, file=sys.stderr, flush=True)


def _measure(path):
    """Decode + precheck a file; None when it carries no usable hum or cannot be decoded."""
    try:
        samples = audio.decode(path)
    except ClipRejected:
        return None
    try:
        rep = precheck(samples, audio.DECODE_FS)
    except ClipRejected:
        return None
    return rep if rep.ok else None


def one(clip_path, readings, ref, from_unix, to_unix, policy):
    """Search one measured clip in one reference over a domain, then analyse the placement."""
    scores = search(readings, ref.series, int(from_unix), int(to_unix))
    row = {"clip": paths.show(clip_path), "ref": ref.name,
           "domain": [int(from_unix), int(to_unix)], "scored": scores is not None}
    if scores is None:
        return row
    start = scores["best"]["start_unix"]
    splice = analyse(readings, ref.series, start)
    reasons = suspicions(splice)
    row.update({
        "best_start": start, "places": scores["places"], "p_false": scores["p_false"],
        "rms_mhz": scores["best"]["rms_mhz"], "usable_seconds": int(np.sum(readings.valid)),
        "found": would_verify(scores, policy,
                              1.0 if not scores["level_in_tolerance"] or scores["p_false"] is None
                              else min(1.0, scores["p_false"])),
        "splice": {**splice, "suspected": bool(reasons), "reasons": reasons},
    })
    return row


def single(clip_path, refs, from_unix, to_unix, policy):
    rep = _measure(clip_path)
    if rep is None:
        return [{"clip": paths.show(clip_path), "hum_usable": False}]
    rows = []
    for ref in refs:
        lo = ref.span[0] if from_unix is None else max(from_unix, ref.span[0])
        hi = ref.span[1] if to_unix is None else min(to_unix, ref.span[1])
        if hi <= lo:
            continue
        rows.append(one(clip_path, rep.best.readings, ref, lo, hi, policy))
    return rows


def batch(manifest, refs, policy):
    """Every manifest clip with usable hum and a known time, searched in every reference that
    contains that time — the product's flow (claimed window) and the open search (full reference)."""
    rows = []
    for entry in manifest["files"]:
        hum, truth = entry["hum"], entry["truth"]
        if not hum or not hum["usable"] or not truth["start_unix"]:
            continue
        rep = _measure(paths.resolve(entry["path"]))
        if rep is None:
            continue
        t = float(truth["start_unix"])
        for ref in refs:
            lo, hi = ref.span
            if not lo <= t < hi:
                continue
            for domain, a, b in (("claimed", t - CLAIM_MARGIN_S, t + CLAIM_MARGIN_S),
                                 ("full", lo, hi)):
                row = one(paths.resolve(entry["path"]), rep.best.readings, ref, a, b, policy)
                row["truth"] = int(round(t))
                row["delta_s"] = None if not row["scored"] else row["best_start"] - int(round(t))
                row["provenance"] = truth["provenance"]
                row["domain_kind"] = domain
                rows.append(row)
    return rows


def add_args(sub):
    p = sub.add_parser("splice", help="splice / discontinuity analysis of a clip against the log")
    p.add_argument("clip", nargs="?", help="one media file (omit with --manifest for a batch)")
    p.add_argument("--manifest", default=None, help="batch over all manifest clips")
    p.add_argument("--reference", action="append", default=[],
                   help="reference series file (repeatable); default: pack mac + pi_all")
    p.add_argument("--from", dest="from_unix", type=int, default=None, help="single mode: domain start")
    p.add_argument("--to", dest="to_unix", type=int, default=None, help="single mode: domain end")
    p.add_argument("--mac-minutes", default=paths.MAC_MINUTES)
    p.add_argument("--pi-minutes", default=paths.PI_MINUTES)
    p.add_argument("--series-dir", default=paths.SERIES)
    p.add_argument("--policy", default=paths.POLICY)
    p.add_argument("--tag", default=None)
    p.add_argument("--out-dir", default=paths.RESEARCH)
    return p


def run(a):
    if not a.clip and not a.manifest:
        raise SystemExit("[splice] give a CLIP, or --manifest for a batch")
    policy = json.loads(paths.resolve(a.policy).read_text())
    sell_floor = policy["sell"]["min_usable_seconds"]

    if a.reference:
        from enf.series import Series, ReferenceInputError
        refs = []
        for file in a.reference:
            p = paths.resolve(file)
            try:
                s = Series.read(p)
            except ReferenceInputError as e:
                raise SystemExit(f"[splice] {e}") from None
            from .calibrate import Ref
            refs.append(Ref(p.stem, s))
        log(f"[splice] {len(refs)} reference series: {', '.join(r.name for r in refs)}")
    else:
        refs = build_references(a.mac_minutes, a.pi_minutes, paths.resolve(a.series_dir))
        # Day holdouts are for calibration, not for placing a clip; keep mac + the full Pi log.
        refs = [r for r in refs if r.name == "mac" or r.name == "pi_all"]
        log(f"[splice] packed references: {', '.join(r.name for r in refs)}")

    if a.manifest:
        manifest_path = paths.resolve(a.manifest)
        if not manifest_path.exists():
            raise SystemExit(f"[splice] no manifest at {manifest_path}; run `research manifest` first")
        rows = batch(json.loads(manifest_path.read_text()), refs, policy)
        what = f"batch over {paths.show(manifest_path)}"
    else:
        rows = single(paths.resolve(a.clip), refs, a.from_unix, a.to_unix, policy)
        what = paths.show(a.clip)

    sellable = [r for r in rows if r.get("scored") and r.get("usable_seconds", 0) >= sell_floor]
    placed = [r for r in sellable if r.get("places") == 1]
    doc = {
        "v": 1, "generated_unix": int(time.time()), "what": what,
        "policy": {"id": policy.get("id"), "sell_floor_s": sell_floor},
        "rows": rows,
        "summary": {
            "runs": len(rows), "scored": sum(1 for r in rows if r.get("scored")),
            "sellable": len(sellable), "unique_place": len(placed),
            "found": sum(1 for r in sellable if r.get("found")),
            "suspected": sum(1 for r in placed if r["splice"]["suspected"]),
            "max_level_jump_mhz": max((r["splice"]["level_jump_mhz"] for r in placed), default=None),
            "max_offset_span_s": max((r["splice"]["offset_span_s"] for r in placed), default=None),
        },
    }
    out_dir = paths.resolve(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = a.tag or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = out_dir / f"splice-{tag}.json"
    out.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
    print(f"[splice] wrote {out}")
    for r in rows:
        if not r.get("scored"):
            mark = "no hum" if r.get("hum_usable") is False else "unscored"
            print(f"[splice] {r['clip'][-52:]:52s} {r['ref']:8s} {mark}")
            continue
        s = r["splice"]
        print(f"[splice] {r['clip'][-52:]:52s} {r['ref']:8s} start={r['best_start']} "
              f"places={r['places']} p={r['p_false']} found={r['found']} "
              f"level_jump={s['level_jump_mhz']}mHz offset_span={s['offset_span_s']}s "
              f"suspected={s['suspected']}")
    sm = doc["summary"]
    print(f"[splice] {what}: {sm['runs']} runs, {sm['scored']} scored, {sm['unique_place']} unique, "
          f"{sm['found']} found, {sm['suspected']} suspected; max level jump "
          f"{sm['max_level_jump_mhz']} mHz, max offset span {sm['max_offset_span_s']} s")
    return doc
