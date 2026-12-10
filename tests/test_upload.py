"""The Pi's uploader, against a copy in place of rclone."""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("upload", Path(__file__).resolve().parents[1] / "keeper/upload.py")
upload = importlib.util.module_from_spec(spec)
spec.loader.exec_module(upload)


@pytest.fixture
def pi(tmp_path):
    for d in ("minutes", "raw", "state", "s3"):
        (tmp_path / d).mkdir()
    (tmp_path / "raw/index.jsonl").touch()
    return tmp_path


def record(pi, day, first, n):
    """n committed segments: the files, then their index lines."""
    with open(pi / "raw/index.jsonl", "a") as fh:
        for i in range(first, first + n):
            stem = f"{day}T{i:06d}Z"
            (pi / f"raw/{stem}.flac").write_text(stem)
            (pi / f"raw/{stem}.ticks").write_text(stem)
            fh.write(json.dumps({"file": f"{stem}.flac", "timebase": {"kind": "usb_frame", "file": f"{stem}.ticks"}}) + "\n")


def uploader(pi, fail=None):
    def send(source, names, dest):
        if fail and fail in dest:
            raise RuntimeError("network")
        (pi / "s3" / dest).mkdir(parents=True, exist_ok=True)
        for n in names:
            shutil.copy(Path(source) / n, pi / "s3" / dest / n)
    return upload.Uploader(pi / "minutes", pi / "raw", pi / "state", send)


def check_day(pi, day, n):
    """The day in S3 holds n segments, and every file its index names."""
    d = pi / f"s3/pi/raw/{day}"
    lines = [json.loads(x) for x in (d / "index.jsonl").read_text().splitlines()]
    assert len(lines) == n and all(x["file"].startswith(day) for x in lines)
    assert all((d / x["file"]).exists() and (d / x["timebase"]["file"]).exists() for x in lines)


def test_a_backlog_over_two_days_goes_up_in_batches(pi, monkeypatch):
    monkeypatch.setattr(upload, "RAW_BATCH", 20)
    record(pi, "20261205", 0, 45)
    record(pi, "20261206", 0, 12)
    for _ in range(3):
        uploader(pi).run()
    check_day(pi, "20261205", 45)
    uploader(pi).run()
    check_day(pi, "20261206", 12)
    record(pi, "20261206", 12, 9)
    uploader(pi).run()
    check_day(pi, "20261206", 12)              # fewer than RAW_EVERY waiting
    record(pi, "20261207", 0, 1)
    uploader(pi).run()
    check_day(pi, "20261206", 21)              # ... unless the day is over
    record(pi, "20261207", 1, 9)
    uploader(pi).run()
    check_day(pi, "20261207", 10)


def test_minutes_go_up_when_they_grow(pi):
    f = pi / "minutes/20261205.jsonl"
    f.write_text("a\n")
    uploader(pi).run()
    assert (pi / "s3/pi/minutes/20261205.jsonl").read_text() == "a\n"
    (pi / "s3/pi/minutes/20261205.jsonl").unlink()
    uploader(pi).run()
    assert not (pi / "s3/pi/minutes/20261205.jsonl").exists()      # unchanged: not sent again
    f.write_text("a\nb\n")
    uploader(pi).run()
    assert (pi / "s3/pi/minutes/20261205.jsonl").read_text() == "a\nb\n"


def test_a_failed_upload_is_tried_again(pi):
    record(pi, "20261205", 0, 10)
    (pi / "minutes/20261205.jsonl").write_text("a\n")
    with pytest.raises(RuntimeError):
        uploader(pi, fail="raw").run()
    assert (pi / "s3/pi/minutes/20261205.jsonl").exists()
    uploader(pi).run()
    check_day(pi, "20261205", 10)


def test_an_unfinished_line_waits_and_a_missing_file_is_an_error(pi):
    record(pi, "20261205", 0, 10)
    with open(pi / "raw/index.jsonl", "a") as fh:
        fh.write('{"file":"20261205T0')
    uploader(pi).run()
    check_day(pi, "20261205", 10)
    (pi / "raw/index.jsonl").write_text("")
    record(pi, "20261205", 0, 20)
    (pi / "raw/20261205T000015Z.flac").unlink()
    with pytest.raises(FileNotFoundError):
        uploader(pi).run()
