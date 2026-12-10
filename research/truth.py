"""Resolving when a clip was really recorded, from metadata that exists before any search.

A truth is only worth as much as its source, so every candidate is kept with its provenance and
nothing is silently preferred:

  start_sidecar   a ``.start`` file written by the recorder at capture time (best)
  csv             the field log in clips.csv; often minute precision, sometimes a guess
  container_tag   the file's creation_time tag: exact for native Voice Memos, an export time for
                  received/re-encoded files, absent for WAV

The search must never be one of these sources: a calibration that checks search against search
proves nothing. Near-duplicate exports share one capture time: the group's earliest tag (a file
cannot be exported before it exists), applied by ``apply_group``.
"""
import datetime as dt
import re
from dataclasses import dataclass, replace

SOURCES = ("start_sidecar", "csv", "container_tag")
PRIORITY = {source: rank for rank, source in enumerate(SOURCES)}
OUTLIER_S = 5.0          # a member later than its group's earliest by this much is a re-export

# Minute-only stamps ("2026-12-04T21:47Z") parse, but only to the minute.
_ISO = re.compile(
    r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$"
)


def parse_utc(text):
    """An ISO-ish UTC timestamp -> (unix seconds, precision seconds), or None if it is not one.
    A stamp without seconds is precise to 60 s; one with seconds, to 1 s."""
    s = "" if text is None else str(text).strip()
    if not s or s == "?":
        return None
    m = _ISO.match(s)
    if not m:
        return None
    date, hh, mm, ss, zone = m.groups()
    body = f"{date}T{hh}:{mm}"
    if ss is not None:
        body += f":{ss}"
    else:
        body += ":00"
    if zone is None or zone in ("Z", "z"):
        body += "+00:00"
    elif len(zone) == 5:                       # +0530 -> +05:30
        body += zone[:3] + ":" + zone[3:]
    else:
        body += zone
    try:
        when = dt.datetime.fromisoformat(body)
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    return float(when.timestamp()), (1.0 if ss is not None else 60.0)


@dataclass(frozen=True)
class Candidate:
    source: str
    text: str | None
    start_unix: float | None
    precision_s: float | None

    @classmethod
    def parse(cls, source, text):
        if text is None or not str(text).strip():
            return None
        parsed = parse_utc(text)
        return cls(source, str(text).strip(),
                   None if parsed is None else parsed[0],
                   None if parsed is None else parsed[1])

    def json(self):
        return {"source": self.source, "text": self.text,
                "start_unix": self.start_unix, "precision_s": self.precision_s,
                "parsed": self.start_unix is not None}


@dataclass(frozen=True)
class Truth:
    start_unix: float | None
    precision_s: float | None
    provenance: str              # winning source, duplicate_group, or unknown
    confidence: str              # high | low | none
    candidates: tuple
    disagreement_s: float | None
    note: str = ""

    def json(self):
        return {"start_unix": self.start_unix, "precision_s": self.precision_s,
                "provenance": self.provenance, "confidence": self.confidence,
                "disagreement_s": self.disagreement_s, "note": self.note,
                "candidates": [c.json() for c in self.candidates]}


def _spread(candidates):
    starts = [c.start_unix for c in candidates if c.start_unix is not None]
    return (max(starts) - min(starts)) if len(starts) >= 2 else None


def _confidence(best, parsed):
    """high: the winning source is precise to the second and no other source contradicts it beyond
    the coarser of the two precisions. low: a minute-precision stamp, or sources that disagree (the
    winner is still used, but a placement measured against it proves little)."""
    if best is None:
        return "none"
    if (best.precision_s or 60.0) > 1.0:
        return "low"
    for other in parsed:
        if other is best:
            continue
        allowed = max(best.precision_s or 60.0, other.precision_s or 60.0)
        if abs(other.start_unix - best.start_unix) > allowed:
            return "low"
    return "high"


def resolve(candidates):
    """The best candidate: sidecar, then field log, then container tag. Candidates that do not parse
    stay in the record; a disagreement between sources is reported, never averaged away, and lowers
    the confidence (_confidence)."""
    cands = tuple(candidates)
    parsed = [c for c in cands if c.start_unix is not None]
    best = min(parsed, key=lambda c: PRIORITY[c.source]) if parsed else None
    return Truth(
        start_unix=None if best is None else best.start_unix,
        precision_s=None if best is None else best.precision_s,
        provenance="unknown" if best is None else best.source,
        confidence=_confidence(best, parsed),
        candidates=cands,
        disagreement_s=_spread(cands),
    )


def apply_group(truth, member_truths):
    """A truth as corrected by its near-duplicate group.

    ``member_truths`` is every member's (start_unix, name). Near-identical audio is one
    recording exported more than once, so it has one capture time: the group's *earliest* tag.
    (A file cannot be exported before it exists; if every member were a re-export, the earliest
    is still the closest upper bound.) A member whose own tag is minutes later is a re-export
    and is corrected to the group's time with a note; a member with no tag of its own inherits it.
    """
    times = [(t, n) for t, n in member_truths if t is not None]
    if not times:
        return truth
    consensus, earliest_name = min(times)
    spread = max(t for t, _ in times) - consensus

    if truth.start_unix is None:
        return replace(truth, start_unix=consensus, precision_s=60.0,
                       provenance="duplicate_group", confidence="high",
                       note=f"inherited the group's earliest tag ({earliest_name}, "
                            f"{spread:.0f} s before the latest member)")

    if truth.start_unix - consensus > max(OUTLIER_S, truth.precision_s or 0):
        return replace(truth, start_unix=consensus, precision_s=60.0,
                       provenance="duplicate_group", confidence="high",
                       note=f"this file's tag {truth.start_unix:.0f} is its export time; "
                            f"the group's earliest is {consensus:.0f} ({earliest_name})")
    return truth
