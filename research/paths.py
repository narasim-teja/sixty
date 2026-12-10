"""Where the research inputs and outputs live. Every path is a flag away from being overridden."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

CLIPS = DATA / "clips"
FIELD_LOG = CLIPS / "clips.csv"
MAC_MINUTES = DATA / "keeper" / "minutes"
MAC_RAW = DATA / "keeper" / "raw"
POLICY = ROOT / "api" / "verdict-policy.json"

RESEARCH = DATA / "research"
MANIFEST = RESEARCH / "manifest.json"
SERIES = RESEARCH / "series"

# The live log: the Pi's backup, pulled every 5 minutes by a launchd job installed from the old repo
# (sixty-hz, tools/keeper/backup-pull.sh). It lives outside ~/Desktop, which launchd may not read.
PI_BACKUP = Path.home() / "Library" / "Application Support" / "sixty" / "pi-backup"
PI_MINUTES = PI_BACKUP / "minutes"
PI_RAW_INDEX = PI_BACKUP / "raw" / "index.jsonl"


def show(path):
    """A path for humans: repo-relative when it is inside the repo, absolute otherwise."""
    p = Path(path)
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def resolve(path, base=ROOT):
    """A path from a flag: absolute as given, otherwise relative to the repo root."""
    p = Path(path).expanduser()
    return p if p.is_absolute() else base / p
