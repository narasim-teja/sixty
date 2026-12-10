"""System clock offset from NTP, recorded with each minute (spec section 3).

chrony (the Pi) reports it directly; macOS has sntp. Returns None when the offset is not known: no
tool answers, or chrony is not synchronised (it then reports a meaningless 0 s). The minute record
states that as null, and its readings are GAP (readings.minute_record).
"""
import re
import shutil
import subprocess


def offset_ms():
    """Local clock minus NTP time, in ms (positive = local clock is ahead), or None."""
    if shutil.which("chronyc"):
        return chrony_offset_ms(_run(["chronyc", "tracking"]))
    if shutil.which("sntp"):
        out = _run(["sntp", "-t", "2", "time.apple.com"])
        m = out and re.search(r"^([+-][\d.]+)", out.strip(), re.M)
        if m:
            return round(-float(m.group(1)) * 1000)  # sntp prints the correction to apply
    return None


def chrony_offset_ms(tracking):
    """Offset from `chronyc tracking` output, or None unless chrony is synchronised."""
    leap = tracking and re.search(r"^Leap status\s*:\s*(.+)$", tracking, re.M)
    if not leap or leap.group(1).strip() == "Not synchronised":
        return None
    m = re.search(r"^System time\s*:\s*([\d.]+) seconds (fast|slow)", tracking, re.M)
    if not m:
        return None
    v = float(m.group(1)) * 1000
    return round(v if m.group(2) == "fast" else -v)


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except subprocess.TimeoutExpired:
        return None
