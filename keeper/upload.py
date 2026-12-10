#!/usr/bin/env python3
"""Uploads the keeper's log from the Pi to S3. Run every minute by sixty-upload.timer; standard library only.

  pi/minutes/<YYYYMMDD>.jsonl   the minute records, whole day files, sent again whenever they grow
  pi/raw/<YYYYMMDD>/            one day of the raw store (enf/rawstore.py): audio, .ticks and that day's
                                index.jsonl, so each day is a raw store of its own

It only reads the keeper's directories. The Pi's key can only upload, not list, so what has been sent
is recorded here, in STATE_DIRECTORY/state.json, after each upload succeeds. Raw files are sent only
once the raw index names them (they are complete by then), and a day's index only after the files it
names, so nothing in S3 points at audio that is not there.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAW_EVERY = 10        # raw audio goes up once this many segments (minutes) are waiting ...
RAW_BATCH = 300       # ... at most this many per run, so a backlog never holds up the minute records


def rclone(source, names, dest):
    """Copy `names` from directory `source` to `dest` under the bucket. Raises if any file fails."""
    listing = "".join(f"{n}\n" for n in names)
    subprocess.run(
        ["rclone", "copy", "--files-from-raw", "-", "--no-traverse", "--no-check-dest",
         "--s3-no-check-bucket", "--s3-no-head", "--bwlimit", "3M", "--transfers", "4", "--retries", "3",
         "--config", "/dev/null", str(source), f"s3:{os.environ['SIXTY_BUCKET']}/{dest}"],
        input=listing, text=True, check=True)


class Uploader:
    def __init__(self, minutes, raw, state_dir, send=rclone):
        self.minutes, self.raw, self.send = Path(minutes), Path(raw), send
        self.state_path = Path(state_dir) / "state.json"
        self.state = {"minutes": {}, "day_offset": 0, "day_sent": 0}
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text())

    def save(self):
        tmp = self.state_path.with_suffix(".tmp")
        with open(tmp, "w") as fh:
            fh.write(json.dumps(self.state))
            fh.flush()
            os.fsync(fh.fileno())
        tmp.replace(self.state_path)

    def run(self):
        self.send_minutes()
        self.send_raw()

    def send_minutes(self):
        stats = {p.name: [p.stat().st_mtime_ns, p.stat().st_size] for p in sorted(self.minutes.glob("*.jsonl"))}
        changed = [n for n in stats if self.state["minutes"].get(n) != stats[n]]
        if not changed:
            return
        with tempfile.TemporaryDirectory() as tmp:      # a copy: the keeper may append while it uploads
            for name in changed:
                shutil.copy2(self.minutes / name, tmp)
            self.send(tmp, changed, "pi/minutes")
        self.state["minutes"].update({n: stats[n] for n in changed})
        self.save()

    def send_raw(self):
        """The next batch of one day: the oldest day with segments not sent yet."""
        with open(self.raw / "index.jsonl", "rb") as fh:
            fh.seek(self.state["day_offset"])
            data = fh.read()
        lines = data[:data.rfind(b"\n") + 1].splitlines(keepends=True)      # committed lines only
        segments = [json.loads(x) for x in lines]
        days = [s["file"][:8] for s in segments]
        while days:
            in_day = next((i for i, d in enumerate(days) if d != days[0]), len(days))
            over = in_day < len(days)                                       # a later day has begun
            waiting = in_day - self.state["day_sent"]
            if waiting:
                break
            if not over:
                return
            self.state["day_offset"] += sum(map(len, lines[:in_day]))
            self.state["day_sent"] = 0
            lines, segments, days = lines[in_day:], segments[in_day:], days[in_day:]
        else:
            return
        if waiting < RAW_EVERY and not over:
            return
        first = self.state["day_sent"]
        last = min(in_day, first + RAW_BATCH)
        names = []
        for s in segments[first:last]:
            names.append(s["file"])
            ticks = s.get("timebase", {}).get("file")
            if ticks:
                names.append(ticks)
        missing = [n for n in names if not (self.raw / n).exists()]
        if missing:
            raise FileNotFoundError(f"the raw index names files that are not on disk: {missing[:3]}")
        self.send(self.raw, names, f"pi/raw/{days[0]}")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "index.jsonl").write_bytes(b"".join(lines[:last]))
            self.send(tmp, ["index.jsonl"], f"pi/raw/{days[0]}")
        self.state["day_sent"] = last
        self.save()
        print(f"raw {days[0]}: sent {last - first}, {last} of {in_day} so far", flush=True)


if __name__ == "__main__":
    try:
        Uploader(os.environ["KEEPER_MINUTES_DIR"], os.environ["KEEPER_RAW_DIR"], os.environ["STATE_DIRECTORY"]).run()
    except subprocess.CalledProcessError as e:
        sys.exit(f"rclone exited {e.returncode}; trying again next minute")
