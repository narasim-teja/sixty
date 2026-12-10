"""The API against a synthetic log and clips with known truth. Nothing is mocked but the clock."""
import json
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api import limits
from api.app import build
from api.check import check
from api.clips import Clips
from api.log import Log
from api.verdict import decide, load_policy
from enf import jsonl
from enf.readings import minute_record
from enf.series import Series
from enf.synth import FS, grid, phone_clip, write_wav

START = 1_796_500_800                 # a minute start after limits.LOG_START_UNIX
LOG_S = 6 * 3600
CLIP_S = 300
AT = 16200                            # the clip starts this long after START: past the 200 minutes
                                      # of log a verdict needs, and where the hum is distinctive
POLICY = load_policy()


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    """The grid, its ideal minute records, and one clip recorded at START + AT."""
    d = tmp_path_factory.mktemp("world")
    e = grid(LOG_S + 60, seed=21)
    hz = 60 + np.convolve(e, np.ones(8) / 8, mode="same")     # a reading is the mean over its 8 s window
    hz = np.r_[hz[0], (hz[:-1] + hz[1:]) / 2]                 # grid second i is centred on i + 0.5, a reading on i
    records = [minute_record(START + m, hz[m:m + 60], 0) for m in range(0, LOG_S, 60)]
    write_wav(d / "clip.wav", phone_clip(e, AT, CLIP_S))
    write_wav(d / "short.wav", phone_clip(e, AT, 60))
    write_wav(d / "long.wav", phone_clip(e, 0, limits.MAX_CLIP_S + 5))
    write_wav(d / "noise.wav", np.random.default_rng(0).normal(0, 0.1, 130 * FS))
    return d, records


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def write_log(directory, records):
    directory.mkdir(exist_ok=True)
    (directory / "20261206.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))


@pytest.fixture
def api(world, tmp_path, monkeypatch):
    """start(minutes, now) -> (client, clock): the running API with that many minutes of log."""
    monkeypatch.setattr("api.log.RECHECK_S", 0)
    monkeypatch.setattr("api.clips.POLL_S", 0.05)
    opened = []

    def start(minutes=LOG_S // 60, now=START + LOG_S, **kw):
        write_log(tmp_path / "log", world[1][:minutes])
        clock = Clock(now)
        client = TestClient(build(Log(tmp_path / "log"), tmp_path / "data", now=clock, **kw), client=("203.0.113.7", 1))
        client.__enter__()
        opened.append(client)
        return client, clock
    yield start
    for client in opened:
        client.__exit__(None, None, None)


def settle(client, clip_id, until=("done", "failed")):
    for _ in range(600):
        doc = client.get(f"/clips/{clip_id}").json()
        if doc["status"] in until:
            return doc
        time.sleep(0.05)
    raise AssertionError(f"still {doc['status']}")


def send(client, path, **params):
    return client.post("/clips", content=path.read_bytes(), params=params)


# ---------------------------------------------------------------- answers

def test_a_clip_is_dated_and_its_file_deleted(api, world, tmp_path):
    client, _ = api()
    res = send(client, world[0] / "clip.wav")
    assert res.status_code == 202 and res.json()["answer"] is None
    doc = settle(client, res.json()["id"])
    a = doc["answer"]
    assert (doc["status"], a["verdict"]) == ("done", "found")
    assert abs(a["start_unix"] - (START + AT)) <= 1
    assert a["chance_of_coincidence"] <= POLICY["found"]["max_p_false"]
    assert a["hum"]["harmonic"] == 120
    trace = a["trace"]                      # the clip's own hum, and nothing of the private log
    assert set(trace) == {"start_unix", "clip_mhz"}
    assert trace["start_unix"] - a["start_unix"] in range(0, 10)
    assert len(trace["clip_mhz"]) <= CLIP_S
    log = Series.from_records(world[1]).mhz(trace["start_unix"], trace["start_unix"] + len(trace["clip_mhz"]))
    pairs = [(c, g) for c, g in zip(trace["clip_mhz"], log) if c is not None]
    assert len(pairs) > CLIP_S * 0.8 and np.std([c - g for c, g in pairs]) < 3
    assert list((tmp_path / "data/clips").iterdir()) == []


@pytest.mark.parametrize("name, reason", [("short.wav", "too_short"), ("long.wav", "too_long"), ("noise.wav", "no_hum")])
def test_a_clip_that_cannot_be_checked_says_why(api, world, name, reason):
    client, _ = api()
    a = settle(client, send(client, world[0] / name).json()["id"])["answer"]
    assert (a["verdict"], a["reason"], a["start_unix"]) == ("rejected", reason, None)


def test_files_that_are_not_recordings_are_rejected(api, world, tmp_path):
    client, _ = api()
    playlist = tmp_path / "list.m3u8"      # would make ffmpeg open another file
    playlist.write_text(f"#EXTM3U\n#EXT-X-TARGETDURATION:240\n#EXTINF:240,\nfile://{world[0] / 'clip.wav'}\n#EXT-X-ENDLIST\n")
    concat = tmp_path / "list.txt"
    concat.write_text(f"ffconcat version 1.0\nfile '{world[0] / 'clip.wav'}'\n")
    for path in (playlist, concat):
        a = settle(client, send(client, path).json()["id"])["answer"]
        assert (a["verdict"], a["reason"]) == ("rejected", "undecodable"), path.name
        assert str(tmp_path) not in a["detail"]           # nor where the server keeps it


def test_an_answer_stored_with_the_logs_readings_does_not_show_them(api, world, tmp_path):
    client, _ = api()
    clip_id = send(client, world[0] / "clip.wav").json()["id"]
    trace = settle(client, clip_id)["answer"]["trace"]
    with closing(sqlite3.connect(tmp_path / "data/sixty.db")) as db, db:
        db.execute("UPDATE clips SET result = json_set(result, '$.trace.grid_mhz', json('[1.5, 2.5]')) WHERE id = ?", (clip_id,))
    assert client.get(f"/clips/{clip_id}").json()["answer"]["trace"] == trace


def test_a_file_that_takes_too_long_to_read_is_given_up_on(api, world, monkeypatch):
    monkeypatch.setattr(limits, "DECODE_TIMEOUT_S", 0.001)
    client, _ = api()
    a = settle(client, send(client, world[0] / "clip.wav").json()["id"])["answer"]
    assert (a["verdict"], a["reason"]) == ("rejected", "undecodable") and "within" in a["detail"]


def test_a_window_without_the_true_time_does_not_find_it(api, world):
    client, _ = api()
    sent = send(client, world[0] / "clip.wav", from_unix=START + AT + 1800, to_unix=START + AT + 4800).json()
    a = settle(client, sent["id"])["answer"]
    assert a["verdict"] == "not_found" and a["start_unix"] is None and a["trace"] is None
    assert a["searched"] == {"from_unix": START + AT + 1800, "to_unix": START + AT + 4800}


def test_an_unfinished_log_is_waited_for(api, world, tmp_path):
    """Uploaded the moment it was recorded, before the log has those minutes: waits, then is found."""
    end = START + AT + CLIP_S
    client, clock = api(minutes=AT // 60, now=end)
    clip_id = send(client, world[0] / "clip.wav").json()["id"]
    assert settle(client, clip_id, until=("waiting",))["answer"] is None
    write_log(tmp_path / "log", world[1][:AT // 60 + 9])
    clock.t = end + 300
    a = settle(client, clip_id)["answer"]
    assert a["verdict"] == "found" and abs(a["start_unix"] - (START + AT)) <= 1


def test_a_log_that_never_catches_up_is_named(api, world):
    end = START + AT + CLIP_S
    client, clock = api(minutes=AT // 60, now=end)
    clip_id = send(client, world[0] / "clip.wav").json()["id"]
    settle(client, clip_id, until=("waiting",))
    clock.t = end + limits.LOG_WAIT_MAX_S
    a = settle(client, clip_id)["answer"]
    assert (a["verdict"], a["reason"]) == ("not_found", "log_behind")
    assert a["searched"]["to_unix"] == START + AT - CLIP_S


def test_the_search_is_held_to_the_calibrated_width(world):
    series = Series.from_records(world[1])
    later = START + LOG_S + limits.MAX_SEARCH_S
    r = check(world[0] / "clip.wav", later, None, series, POLICY)
    assert r["searched"]["from_unix"] == later - CLIP_S - limits.MAX_SEARCH_S
    old = check(world[0] / "clip.wav", START - 86400, None, series, POLICY)
    assert (old["verdict"], old["reason"]) == ("rejected", "outside_log")


# ---------------------------------------------------------------- uploads

def test_bad_uploads_are_refused_before_they_are_queued(api, world, monkeypatch):
    client, _ = api()
    assert client.post("/clips", content=b"").status_code == 422
    assert client.post("/clips", content=iter([b"x"])).status_code == 411          # chunked: no length
    for params in ({"from_unix": 1}, {"from_unix": 5, "to_unix": 4}, {"from_unix": START + LOG_S + 60, "to_unix": START + LOG_S + 120}):
        assert client.post("/clips", content=b"x", params=params).status_code == 422, params
    monkeypatch.setattr(limits, "MAX_UPLOAD_BYTES", 10)
    assert client.post("/clips", content=b"x" * 11).status_code == 413
    assert client.get("/clips/nope").status_code == 404


def test_uploads_are_limited_per_address(api):
    client, clock = api(ip_header="x-client")
    post = lambda ip: client.post("/clips", content=b"x", headers={"x-client": ip}).status_code
    assert [post("2001:db8::1") for _ in range(limits.UPLOADS_PER_HOUR)] == [202] * limits.UPLOADS_PER_HOUR
    assert post("2001:db8::2") == 429                       # the same /64
    assert post("198.51.100.1") == 202
    clock.t += 3600
    assert post("2001:db8::1") == 202


def test_waiting_clips_count_toward_the_space_for_files(api, world, monkeypatch):
    clip = world[0] / "clip.wav"
    monkeypatch.setattr(limits, "MAX_STORED_BYTES", int(clip.stat().st_size * 1.5))
    end = START + AT + CLIP_S
    client, clock = api(minutes=AT // 60, now=end)
    clip_id = send(client, clip).json()["id"]
    settle(client, clip_id, until=("waiting",))
    assert send(client, clip).status_code == 503
    clock.t = end + limits.LOG_WAIT_MAX_S
    settle(client, clip_id)
    assert send(client, clip).status_code == 202            # its file is gone


def test_the_api_publishes_no_reference(api):
    client, _ = api()
    assert [client.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")] == [404] * 3


def test_no_log_means_no_uploads(api):
    client, _ = api(minutes=0)
    assert client.post("/clips", content=b"x").status_code == 503
    assert client.get("/log").json()["stale"] is True


# ---------------------------------------------------------------- restarts and the log

def test_a_restart_resumes_open_clips_and_gives_up_on_one_that_kills_it(world, tmp_path):
    write_log(tmp_path / "log", world[1])
    make = lambda: Clips(tmp_path / "data", Log(tmp_path / "log"), POLICY, Clock(START + LOG_S))
    clips = make()
    for name in ("resumed", "killer"):
        clips.path(name).write_bytes((world[0] / "clip.wav").read_bytes())
        clips.add(name, "00", 1, None)
    clips.path("orphan").write_bytes(b"x")
    clips._db.execute("UPDATE clips SET status = 'checking', attempts = 1 WHERE id = 'resumed'")
    clips._db.execute("UPDATE clips SET status = 'checking', attempts = ? WHERE id = 'killer'", (limits.MAX_ATTEMPTS,))
    clips._db.close()

    clips = make()
    clips.start()
    for _ in range(600):
        if clips.backlog() == 0:
            break
        time.sleep(0.05)
    assert json.loads(clips.get("resumed")["result"])["verdict"] == "found"
    assert clips.get("killer")["status"] == "failed"
    assert list(clips.files.iterdir()) == []
    clips.stop()


def test_the_log_ignores_mistimed_minutes_and_survives_a_damaged_file(world, tmp_path, monkeypatch):
    monkeypatch.setattr("api.log.RECHECK_S", 0)
    early = minute_record(limits.LOG_START_UNIX - 60, np.full(60, 60.0), 0)
    write_log(tmp_path / "log", [early, *world[1][:10]])
    log = Log(tmp_path / "log")
    assert (log.series().t0, log.series().end) == (START, START + 600)
    with open(tmp_path / "log/20261206.jsonl", "a") as fh:
        fh.write(json.dumps(world[1][10])[:40])                # a line still being written
    assert log.series().end == START + 600
    with open(tmp_path / "log/20261206.jsonl", "a") as fh:
        fh.write("\n")                                          # ... or really damaged
    assert log.series().end == START + 600


def test_a_new_minute_re_reads_only_its_own_day(world, tmp_path, monkeypatch):
    monkeypatch.setattr("api.log.RECHECK_S", 0)
    read, parsed = jsonl.read, []
    monkeypatch.setattr(jsonl, "read", lambda p: (parsed.append(p.name), read(p))[1])
    records = world[1]
    first, second = tmp_path / "20261206.jsonl", tmp_path / "20261207.jsonl"
    first.write_text("".join(json.dumps(r) + "\n" for r in records[:20]))
    second.write_text("".join(json.dumps(r) + "\n" for r in records[25:30]))      # minutes 20-24 are missing
    log = Log(tmp_path)
    log.series()
    with open(second, "a") as fh:
        fh.write(json.dumps(records[30]) + "\n")
    s, want = log.series(), Series.from_records(records[:20] + records[25:31])
    assert parsed == [first.name, second.name, second.name]
    assert (s.t0, s.end, s.settled_unix) == (want.t0, want.end, want.settled_unix) and np.array_equal(s.q, want.q)
    assert log.series() is s                                    # nothing changed: nothing rebuilt


# ---------------------------------------------------------------- the verdict

GOOD = {"level_in_tolerance": True, "p_false": 1e-4, "places": 1, "n_eff": 13.0, "valid_fraction": 1.0,
        "null": {"locations": 300}, "best": {"rms_mhz": 1.0}}


@pytest.mark.parametrize("change, reason", [
    ({}, "found"),
    ({"level_in_tolerance": False}, "level_out_of_tolerance"),
    ({"n_eff": 4.9}, "too_few_readings"),
    ({"valid_fraction": 0.79}, "too_little_valid"),
    ({"p_false": None}, "too_few_locations"),
    ({"null": {"locations": 199}}, "too_few_locations"),
    ({"places": 2}, "ambiguous"),
    ({"best": {"rms_mhz": 3.1}}, "poor_fit"),
    ({"p_false": 0.0011}, "not_distinct"),
])
def test_verdict_rules(change, reason):
    assert decide({**GOOD, **change}, POLICY) == reason


def test_the_shortest_accepted_clip_can_reach_the_verdict():
    assert limits.MIN_CLIP_S - 9 >= POLICY["sell"]["min_usable_seconds"]


def test_the_web_app_has_words_for_every_reason():
    """The reasons are strings in api/verdict.py, api/check.py, api/clips.py and enf's ClipRejected."""
    root = Path(__file__).resolve().parents[1]
    source = "".join((root / f).read_text() for f in ("api/verdict.py", "api/check.py", "api/clips.py"))
    reasons = set(re.findall(r'return "(\w+)"|"?reason"?\]?(?:=|: | = )"(\w+)"|reason = "(\w+)" if', source))
    reasons = {r for group in reasons for r in group if r} | {"undecodable", "no_audio", "too_short", "too_long"}
    assert {"ambiguous", "no_hum", "outside_log", "log_behind", "no_reference"} <= reasons
    words = (root / "web/src/screens/check/answers.ts").read_text()
    assert [r for r in sorted(reasons - {"found"}) if f"  {r}: " not in words] == []
