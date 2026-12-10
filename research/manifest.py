"""The clip manifest: what we have, and when each thing was really recorded.

For every recording under ``data/clips/`` (plus anything passed with ``--extra``):

  - container metadata and a byte/PCM hash, so identical files and identical audio are visible;
  - the free hum check exactly as the product runs it (``enf precheck``): best harmonic, SNR,
    usable seconds;
  - a truth resolved from metadata that predates any search, with every candidate and any
    disagreement between sources kept in the record;
  - whether that time falls inside each keeper's log, and the keeper's timing era there;
  - a duplicate group: byte-identical files, byte-identical decoded audio, or near-identical hum
    traces (same recording, exported again).

This is the dataset description every calibration trial and every new extractor is checked against.
It deliberately does not run the search: a manifest that derived its truths from the search would
make the calibration circular.
"""
import csv
import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from enf import audio
from enf.__main__ import hum_json
from enf.errors import ClipRejected
from enf.hum import precheck
from enf.search import clip_vector
from enf.series import read_jsonl

from . import paths, rawclips
from .truth import Candidate, Truth, apply_group, resolve

VERSION = 1
MEDIA_SUFFIXES = {".wav", ".m4a", ".mov", ".mp4", ".flac", ".aac", ".ogg", ".oga",
                  ".webm", ".mkv", ".3gp", ".mp3", ".caf"}
# Two hum traces this close describe one recording re-exported; two clips of the grid a minute
# apart do not (the grid's correlation time is ~16 s, and the level-removed residual over a minute
# is several mHz). A trace flatter than this has no shape to compare.
NEAR_DUP_R = 0.995
NEAR_DUP_RMS_MHZ = 2.0
NEAR_DUP_MIN_S = 60
NEAR_DUP_MIN_STD_MHZ = 1.0


@dataclass
class Media:
    path: Path
    rel: str
    size_bytes: int
    file_sha256: str
    probe: dict
    decode_error: dict | None
    hum: dict | None
    hum_error: dict | None
    trace: np.ndarray = field(default=None, repr=False, compare=False)
    truth: Truth = None
    group: str = ""
    field_log: dict | None = None
    keepers: dict | None = None

    @property
    def pcm_sha256(self):
        return self.probe.get("pcm_sha256")

    def json(self):
        return {
            "path": self.rel,
            "bytes": self.size_bytes,
            "file_sha256": self.file_sha256,
            "pcm_sha256": self.pcm_sha256,
            "format_name": self.probe.get("format_name"),
            "duration_s": self.probe.get("duration_s"),
            "creation_time": self.probe.get("creation_time"),
            "decode_error": self.decode_error,
            "hum": self.hum,
            "hum_error": self.hum_error,
            "truth": self.truth.json(),
            "group": self.group,
            "field_log": self.field_log,
        }


# ---------------------------------------------------------------- small helpers

def log(*a):
    import sys
    print(*a, file=sys.stderr, flush=True)


def sha256_file(path, block=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while data := fh.read(block):
            h.update(data)
    return h.hexdigest()


def probe(path):
    """Container metadata: format, duration, and the creation_time tag if the muxer wrote one."""
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=format_name,duration:format_tags=creation_time", "-of", "json", str(path)],
        capture_output=True, text=True)
    if p.returncode != 0:
        return {}
    try:
        fmt = json.loads(p.stdout).get("format", {})
    except json.JSONDecodeError:
        return {}
    duration = fmt.get("duration")
    return {"format_name": fmt.get("format_name"),
            "duration_s": float(duration) if duration else None,
            "creation_time": (fmt.get("tags") or {}).get("creation_time")}


def media_files(directory):
    d = Path(directory)
    return sorted(p for p in d.rglob("*")
                  if p.is_file() and p.suffix.lower() in MEDIA_SUFFIXES)


def load_field_log(path):
    """clips.csv keyed by filename. It covers the original field tests only; that gap is the reason
    this manifest exists."""
    p = Path(path)
    if not p.exists():
        return {}
    with open(p, newline="") as fh:
        return {row["file"]: row for row in csv.DictReader(fh) if row.get("file")}


def minute_starts(directory):
    """UTC minute starts in a keeper's minute-record directory (day-partitioned JSONL)."""
    files = sorted(Path(directory).glob("*.jsonl"))
    return sorted({r["minute_start_unix"] for r in read_jsonl(files)})


def keeper_doc(starts, era_list):
    doc = {"n_minutes": len(starts), "eras": rawclips.era_counts(era_list) if era_list else None,
           "index_present": bool(era_list)}
    if starts:
        span_minutes = (starts[-1] - starts[0]) // 60 + 1
        doc.update(first_minute_unix=starts[0], last_minute_unix=starts[-1],
                   span_s=starts[-1] + 60 - starts[0],
                   missing_minutes=span_minutes - len(starts))
    return doc


def keeper_overlap(starts, era_list, t):
    """Whether ``t`` is in this keeper's log, and the timing era covering it."""
    out = {"n_minutes": len(starts), "contains": False, "era": None}
    if starts and t is not None:
        out["contains"] = bool(starts[0] <= t < starts[-1] + 60)
    if era_list and t is not None:
        out["era"] = rawclips.era_at(era_list, t)
    return out


# ---------------------------------------------------------------- duplicate groups

def is_near_duplicate(a, b, r_min=NEAR_DUP_R, rms_max_mhz=NEAR_DUP_RMS_MHZ,
                      min_s=NEAR_DUP_MIN_S, min_std_mhz=NEAR_DUP_MIN_STD_MHZ):
    """Do two best-band traces (clip time 0, 1, ... seconds in mHz, NaN invalid) describe the same
    recording? Aligned at clip time, after removing any level: a re-export matches to the noise; a
    different time in the grid does not."""
    if a is None or b is None:
        return False
    n = min(len(a), len(b))
    if n < min_s:
        return False
    both = np.isfinite(a[:n]) & np.isfinite(b[:n])
    if int(both.sum()) < min_s:
        return False
    x, y = a[:n][both].astype(float), b[:n][both].astype(float)
    if float(x.std()) < min_std_mhz or float(y.std()) < min_std_mhz:
        return False                                # a flat trace has no shape to compare
    resid = (x - y) - float((x - y).mean())
    rms = float(np.sqrt(np.mean(resid ** 2)))
    if rms > rms_max_mhz:
        return False
    sx, sy = float(x.std()), float(y.std())
    return sx > 0 and sy > 0 and float(np.mean((x - x.mean()) * (y - y.mean())) / (sx * sy)) >= r_min


def assign_groups(entries, related):
    """Connected components under ``related`` -> a group id per entry (``g0``, ``g1``, ...), in
    first-appearance order, so the output is deterministic."""
    parent = list(range(len(entries)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in range(len(entries)):
        for j in range(i + 1, len(entries)):
            if related(entries[i], entries[j]):
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[rj] = ri
    names, labels = {}, []
    for i in range(len(entries)):
        root = find(i)
        if root not in names:
            names[root] = f"g{len(names)}"
        labels.append(names[root])
    return labels


# ---------------------------------------------------------------- the manifest

def _decode(path):
    try:
        return audio.decode(path), None
    except ClipRejected as e:
        return None, {"reason": e.reason, "detail": e.detail}


def _measure(samples):
    try:
        return precheck(samples, audio.DECODE_FS), None
    except ClipRejected as e:
        return None, {"reason": e.reason, "detail": e.detail}


def _candidates(path, csv_row, creation_time):
    out = []
    sidecar = path.with_suffix(".start")
    if sidecar.exists():
        first = next((ln.strip() for ln in sidecar.read_text().splitlines() if ln.strip()), None)
        out.append(Candidate.parse("start_sidecar", first))
    if csv_row:
        out.append(Candidate.parse("csv", csv_row.get("start_utc")))
    out.append(Candidate.parse("container_tag", creation_time))
    return [c for c in out if c is not None]


def build_manifest(clips_dir, csv_path, mac_minutes, mac_index, pi_minutes, pi_index, extras=()):
    """The manifest document. See the module docstring for what is in each entry."""
    clips_dir = Path(clips_dir)
    files = media_files(clips_dir)
    for extra in extras:
        p = paths.resolve(extra)
        if p.is_file() and p.suffix.lower() in MEDIA_SUFFIXES and p not in files:
            files.append(p)
    files.sort()

    field_log = load_field_log(csv_path)
    mac_starts = minute_starts(mac_minutes)
    pi_starts = minute_starts(pi_minutes)
    mac_eras = rawclips.eras(rawclips.load_index(mac_index)) if Path(mac_index).exists() else []
    pi_eras = rawclips.eras(rawclips.load_index(pi_index)) if Path(pi_index).exists() else []

    entries = []
    for path in files:
        rel = paths.show(path)
        meta = probe(path)
        digest = sha256_file(path)
        samples, decode_error = _decode(path)
        hum, hum_error, trace = None, None, None
        if samples is not None:
            report, hum_error = _measure(samples)
            if report is not None:
                hum = hum_json(report)
                if report.ok:
                    _, trace = clip_vector(report.best.readings)
            meta["pcm_sha256"] = hashlib.sha256(
                samples.astype(np.float32).tobytes()).hexdigest()
        csv_row = field_log.get(path.name) if path.parent == clips_dir else None
        resolved = resolve(_candidates(path, csv_row, meta.get("creation_time")))
        entry = Media(path=path, rel=rel, size_bytes=path.stat().st_size, file_sha256=digest,
                      probe=meta, decode_error=decode_error, hum=hum, hum_error=hum_error,
                      trace=trace, truth=resolved,
                      field_log=None if csv_row is None else {k: v for k, v in csv_row.items() if v})
        entries.append(entry)
        where = "no decode" if decode_error else (
            "no hum" if hum_error or not hum or not hum["usable"] else
            f"{hum['harmonic']} Hz {hum['snr_db']} dB")
        log(f"[manifest] {rel}: {where}")

    labels = assign_groups(entries, lambda a, b: (
        a.file_sha256 == b.file_sha256
        or (a.pcm_sha256 and a.pcm_sha256 == b.pcm_sha256)
        or is_near_duplicate(a.trace, b.trace)))
    for entry, label in zip(entries, labels):
        entry.group = label
    by_group = {}
    for entry in entries:
        by_group.setdefault(entry.group, []).append(entry)
    for members in by_group.values():
        member_truths = [(m.truth.start_unix, m.rel) for m in members]
        for member in members:
            member.truth = apply_group(member.truth, member_truths)

    for entry in entries:
        t = entry.truth.start_unix
        entry.keepers = {"mac": keeper_overlap(mac_starts, mac_eras, t),
                         "pi": keeper_overlap(pi_starts, pi_eras, t)}

    usable = sum(1 for e in entries if e.hum and e.hum["usable"])
    with_truth = sum(1 for e in entries if e.truth.start_unix is not None)
    shared = sum(1 for members in by_group.values() if len(members) > 1 for _ in members)
    return {
        "v": VERSION,
        "generated_unix": int(__import__("time").time()),
        "inputs": {"clips": paths.show(clips_dir), "csv": paths.show(csv_path),
                   "mac_minutes": paths.show(mac_minutes), "mac_index": paths.show(mac_index),
                   "pi_minutes": paths.show(pi_minutes), "pi_index": paths.show(pi_index),
                   "extras": [paths.show(paths.resolve(x)) for x in extras]},
        "keepers": {"mac": keeper_doc(mac_starts, mac_eras), "pi": keeper_doc(pi_starts, pi_eras)},
        "near_duplicate": {"r_min": NEAR_DUP_R, "rms_max_mhz": NEAR_DUP_RMS_MHZ,
                           "min_overlap_s": NEAR_DUP_MIN_S, "min_trace_std_mhz": NEAR_DUP_MIN_STD_MHZ},
        "summary": {"files": len(entries), "usable_hum": usable,
                    "with_truth": with_truth, "in_shared_groups": shared},
        "files": [{**e.json(), "keepers": e.keepers} for e in entries],
    }


def add_args(sub):
    p = sub.add_parser("manifest", help="what clips we have and when each was recorded")
    p.add_argument("--clips", default=paths.CLIPS, help="directory scanned for media (recursive)")
    p.add_argument("--csv", default=paths.FIELD_LOG, help="field log of known capture times")
    p.add_argument("--mac-minutes", default=paths.MAC_MINUTES)
    p.add_argument("--mac-index", default=paths.MAC_RAW / "index.jsonl")
    p.add_argument("--pi-minutes", default=paths.PI_MINUTES)
    p.add_argument("--pi-index", default=paths.PI_RAW_INDEX)
    p.add_argument("--extra", action="append", default=[], metavar="FILE",
                   help="media outside --clips to include (repeatable; e.g. the demo clip)")
    p.add_argument("--out", default=paths.MANIFEST)
    return p


def run(a):
    doc = build_manifest(a.clips, a.csv, a.mac_minutes, a.mac_index,
                         a.pi_minutes, a.pi_index, a.extra)
    out = paths.resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
    s = doc["summary"]
    print(f"[manifest] wrote {s['files']} files to {out}")
    print(f"[manifest] {s['usable_hum']} with usable hum, {s['with_truth']} with a known time, "
          f"{s['in_shared_groups']} members of shared duplicate groups")
    return doc
