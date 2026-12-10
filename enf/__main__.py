"""enf: the signal layer's command line.

  python3 -m enf capture  [--source portaudio|usb] [--device NAME] [--raw DIR]
  python3 -m enf measure  [--raw DIR] [--minutes DIR] [--follow]   # one minute record per line
  python3 -m enf precheck CLIP [--plot]
  python3 -m enf search   CLIP --reference SERIES --from UNIX --to UNIX [--plot]
  python3 -m enf pack     OUT MINUTES.jsonl... [--keeper-id HEX]   # a reference series for research

Run from the repository root. capture and measure default to KEEPER_RAW_DIR and KEEPER_MINUTES_DIR
(else data/keeper/raw and data/keeper/minutes in the repo). precheck and search print exactly one
JSON document on stdout and exit 0; `outcome` says what happened, including a clip that cannot be measured (clip_rejected). Exit 2: the caller's
mistake (bad flags, malformed reference). Exit 1: enf failed. On a nonzero exit stdout is empty;
stderr says why.
"""
import argparse
import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path

from . import audio, keeper
from .config import DEFAULT_ESTIMATOR, DEFAULT_SEARCH, ENF_OUTPUT_VERSION
from .errors import ClipRejected
from .hum import precheck
from .readings import MinuteStore
from .search import search
from .series import ReferenceInputError, Series, read_jsonl

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("KEEPER_RAW_DIR") or ROOT / "data/keeper/raw")
MINUTES = Path(os.environ.get("KEEPER_MINUTES_DIR") or ROOT / "data/keeper/minutes")
EXIT_MISUSE = 2


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def emit(command, outcome, **fields):
    """Print the one output document."""
    doc = {"v": ENF_OUTPUT_VERSION, "command": command, "outcome": outcome, **fields}
    print(json.dumps(doc, allow_nan=False, separators=(",", ":")), flush=True)


def hum_json(rep):
    b = rep.best
    return {"usable": rep.ok, "harmonic": b.harmonic, "snr_db": round(b.snr_db, 2),
            "usable_seconds": rep.usable_seconds, "clip_seconds": round(rep.seconds, 2),
            "bands": [{"harmonic": x.harmonic, "snr_db": round(x.snr_db, 2),
                       "smooth_mhz": round(x.smooth_mhz, 3), "offset_mhz": round(x.offset_mhz, 2),
                       "usable": x.usable} for x in rep.bands]}


def search_params():
    return {"search": asdict(DEFAULT_SEARCH), "estimator": asdict(DEFAULT_ESTIMATOR)}


def plot_path(clip, suffix):
    return str(clip).rsplit(".", 1)[0] + suffix


def cmd_capture(a):
    from . import capture  # needs sounddevice or usb1; only the capture host has them
    capture.run(a.device, a.raw, log, source=a.source)


def cmd_measure(a):
    store = MinuteStore(a.minutes)
    while True:
        for rec in keeper.finalize(a.raw, store):
            print(json.dumps(rec, separators=(",", ":")), flush=True)
        if not a.follow:
            return
        time.sleep(10)


def cmd_precheck(a):
    try:
        rep = precheck(audio.decode(a.clip), audio.DECODE_FS)
    except ClipRejected as e:
        return emit("precheck", "clip_rejected", reason=e.reason, detail=e.detail)
    emit("precheck", "measured", hum=hum_json(rep))
    if a.plot:
        from .viz import hum_plot
        hum_plot(rep, plot_path(a.clip, "_hum.png"))


def cmd_search(a, ap):
    if a.from_unix > a.to_unix:
        ap.error("--from is after --to")
    try:
        ref = Series.read(a.reference)
    except ReferenceInputError as e:
        ap.error(str(e))
    try:
        rep = precheck(audio.decode(a.clip), audio.DECODE_FS)
    except ClipRejected as e:
        return emit("search", "clip_rejected", reason=e.reason, detail=e.detail)
    hum = hum_json(rep)
    if not rep.ok:
        return emit("search", "no_hum", hum=hum)
    clip = rep.best.readings
    scores = search(clip, ref, a.from_unix, a.to_unix)
    if scores is None:
        return emit("search", "no_reference", hum=hum)
    minutes = ref.minutes_with_readings()
    reference = {"from_unix": int(minutes[0]), "to_unix": int(minutes[-1]) + 60, "minutes": int(len(minutes))}
    emit("search", "scored", hum=hum, domain={"from_unix": a.from_unix, "to_unix": a.to_unix},
         reference=reference, params=search_params(), scores=scores)
    if a.plot:
        from .viz import search_plot
        search_plot(clip, ref, scores, plot_path(a.clip, "_search.png"))


def cmd_pack(a, ap):
    try:
        keeper_id = bytes.fromhex(a.keeper_id)
        if len(keeper_id) != 8:
            raise ValueError("8 bytes")
    except ValueError:
        ap.error("--keeper-id must be 16 hex digits")
    try:
        Series.from_records(read_jsonl(a.minutes), keeper_id).write(a.out)
    except ReferenceInputError as e:
        ap.error(str(e))


def unix(s):
    v = int(s)
    if v < 0:
        raise argparse.ArgumentTypeError("must be a non-negative integer of UTC seconds")
    return v


def main():
    ap = argparse.ArgumentParser(prog="enf")   # argparse exits 2 on bad flags: misuse
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("capture")
    p.add_argument("--source", choices=("portaudio", "usb"),
                   default=os.environ.get("KEEPER_CAPTURE_SOURCE") or "portaudio",
                   help="portaudio: a card with a steady clock; usb: per-frame USB timing (Pi 5)")
    p.add_argument("--device", help="portaudio: part of the input's name; usb: vvvv:pppp")
    p.add_argument("--raw", default=RAW)
    p.set_defaults(fn=cmd_capture)
    p = sub.add_parser("measure")
    p.add_argument("--raw", default=RAW)
    p.add_argument("--minutes", default=MINUTES)
    p.add_argument("--follow", action="store_true")
    p.set_defaults(fn=cmd_measure)
    p = sub.add_parser("precheck")
    p.add_argument("clip")
    p.add_argument("--plot", action="store_true")
    p.set_defaults(fn=cmd_precheck)
    p = sub.add_parser("search")
    p.add_argument("clip")
    p.add_argument("--reference", required=True, help="reference series (series.py)")
    p.add_argument("--from", dest="from_unix", type=unix, required=True, help="earliest clip start, UTC seconds")
    p.add_argument("--to", dest="to_unix", type=unix, required=True, help="latest clip start, UTC seconds")
    p.add_argument("--plot", action="store_true")
    p.set_defaults(fn=lambda a, p=p: cmd_search(a, p))
    p = sub.add_parser("pack")
    p.add_argument("out")
    p.add_argument("minutes", nargs="+", help="minute-record JSONL files, in time order")
    p.add_argument("--keeper-id", default="00" * 8, help="16 hex digits")
    p.set_defaults(fn=lambda a, p=p: cmd_pack(a, p))
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
