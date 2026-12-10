"""Signal-layer tests against synthetic grids with known truth.  Run: python3 -m pytest tests"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enf import keeper  # noqa: E402
from enf.config import ENF_OUTPUT_VERSION, GAP, DEFAULT_ESTIMATOR as CFG, DEFAULT_QUALITY, DEFAULT_SEARCH, HARMONICS  # noqa: E402
from enf.estimator import Readings, StreamingEstimator, estimate, estimate_bands  # noqa: E402
from enf.hum import precheck  # noqa: E402
from enf.rawstore import RawReader  # noqa: E402
from enf.readings import MinuteStore, check_record, dequantize, minute_record, quantize  # noqa: E402
from enf.search import Scorer, clip_vector, search  # noqa: E402
from enf.series import ReferenceInputError, Series, read_jsonl  # noqa: E402
from enf.synth import FS, T0, grid, phone_clip, tone, truth_at, write_raw, write_raw_usb, write_wav  # noqa: E402


# ---------------------------------------------------------------- estimator

def test_estimator_accuracy_and_alignment():
    e = grid(400)
    x = tone(e, 0, 300 * FS, FS)
    r = estimate(x, FS, 60, t0=T0)
    assert np.allclose(r.t, np.round(r.t)), "readings must be centred on whole seconds"
    err_mhz = (r.f - truth_at(e, r.t - T0)) * 1000
    assert r.valid.all()
    assert np.sqrt(np.mean(err_mhz ** 2)) < 1.0
    assert abs(err_mhz.mean()) < 0.2


@pytest.mark.parametrize("offset_hz, expect_valid", [(0.3, False), (-0.3, False), (0.09, True)])
def test_reading_needs_a_peak_inside_the_search_band(offset_hz, expect_valid):
    # A strong steady tone 0.3 Hz off nominal leaks into the +-0.1 Hz band with its maximum on the
    # band edge: that is not hum in the band, however high its SNR. Just inside the band it is.
    n = 60
    x = tone(np.full(n + 1, offset_hz), 0, n * FS, FS, harmonics=((1, 1.0),), noise=0.001)
    r = estimate(x, FS, 60, t0=T0)
    if expect_valid:
        assert r.valid.all()
        assert np.max(np.abs(r.f - (60 + offset_hz))) < 1e-3
    else:
        assert not r.valid.any()


def test_bands_read_together_match_each_read_alone():
    e = grid(200)
    x = tone(e, 0, 60 * FS, FS, harmonics=((1, 0.05), (2, 0.02), (4, 0.01)))
    together = estimate_bands(x, FS, HARMONICS, t0=T0)
    for h, b in zip(HARMONICS, together):
        alone = estimate(x, FS, h, t0=T0)
        assert b.harmonic == h
        for name in ("t", "f_raw", "snr_db", "valid"):
            assert np.array_equal(getattr(alone, name), getattr(b, name)), (h, name)


def test_streaming_matches_batch():
    e = grid(200)
    x = tone(e, 0, 120 * FS, FS)
    batch = estimate(x, FS, 60, t0=T0)
    est = StreamingEstimator(FS, 60)
    rng = np.random.default_rng(5)
    i = 0
    while i < len(x):
        k = int(rng.integers(1, 3 * FS))
        est.push(x[i:i + k], T0 + i / FS, FS)
        i += k
    s = est.take()
    assert np.array_equal(s.t, batch.t)
    assert np.max(np.abs(s.f_raw - batch.f_raw)) < 1e-6


def test_source_clock_error_is_corrected():
    e = grid(200)
    fs_true = FS * (1 + 50e-6)        # a card running 50 ppm fast
    x = tone(e, 0, int(150 * fs_true), fs_true)
    naive = estimate(x, FS, 60, t0=T0)
    est = StreamingEstimator(FS, 60)
    est.push(x, T0, fs_eff=fs_true)
    fixed = est.take()
    bias_naive = np.mean(naive.f - truth_at(e, naive.t - T0)) * 1000
    bias_fixed = np.mean(fixed.f - truth_at(e, fixed.t - T0)) * 1000
    assert bias_naive < -2.5          # 50 ppm of 60 Hz = 3 mHz low
    assert abs(bias_fixed) < 0.3


# ---------------------------------------------------------------- raw store + keeper

def test_source_clock_error_beyond_the_search_band_is_found():
    # A USB card measured 2260 ppm slow: nominally the 60 Hz line sits at 60.136 Hz, outside the
    # +-0.1 Hz band. Uncorrected that must give no readings (not the band edge); corrected, the hum.
    e = grid(200)
    fs_true = FS * (1 - 2260e-6)
    x = tone(e, 0, int(150 * fs_true), fs_true)
    assert not estimate(x, FS, 60, t0=T0).valid.any()
    est = StreamingEstimator(FS, 60)
    est.push(x, T0, fs_eff=fs_true)
    r = est.take()
    assert r.valid.all()
    assert np.sqrt(np.mean(((r.f - truth_at(e, r.t - T0)) * 1000) ** 2)) < 1.0


def test_rawstore_timing_and_runs(tmp_path):
    e = grid(400)
    write_raw(tmp_path, e, 0, 200, breaks=(130,))
    segs = RawReader(tmp_path).segments()
    runs = RawReader.runs(segs)
    assert len(runs) == 2
    for s in segs[1:]:
        if s.continues:
            assert abs(s.t_start - round(s.t_start / 60) * 60) < 0.005, "segments start on the minute"
    for a, b in zip(segs, segs[1:]):
        if b.continues:
            assert abs(b.t_start - a.t_end) < 0.005


def test_jsonl_power_cut_loses_only_the_unfinished_line(tmp_path):
    from enf import jsonl
    p = tmp_path / "log.jsonl"
    jsonl.append(p, {"a": 1})
    jsonl.append(p, {"a": 2})
    with open(p, "ab") as fh:                      # what a power cut leaves: a torn line, then zeros
        fh.write(b'{"a": 3, "b"' + b"\0" * 300)
    assert jsonl.read(p) == [{"a": 1}, {"a": 2}]
    jsonl.append(p, {"a": 4})                      # the writer cuts the unfinished tail first
    assert jsonl.read(p) == [{"a": 1}, {"a": 2}, {"a": 4}]
    assert p.read_bytes().count(b"\n") == 3 and b"\0" not in p.read_bytes()
    with open(p, "ab") as fh:                      # damage that is committed is an error
        fh.write(b"\0\0\0\n")
    with pytest.raises(ValueError, match="damaged committed line"):
        jsonl.read(p)


def test_raw_store_and_minutes_recover_from_a_power_cut(tmp_path):
    # The Pi lost power: the index's last line came back as zeros, and a .part file was left. The
    # writer and readers carry on; the segment whose line was lost is not part of the store.
    e = grid(1500)
    raw, mins = tmp_path / "raw", tmp_path / "min"
    write_raw(raw, e, 0, 600)
    index = raw / "index.jsonl"
    lines = index.read_bytes().splitlines(keepends=True)
    index.write_bytes(b"".join(lines[:-1]) + b"\0" * len(lines[-1]))
    (raw / "20991231T000000Z.flac.part").write_bytes(b"partial")
    assert len(RawReader(raw).segments()) == len(lines) - 1
    write_raw(raw, e, 700, 600, t0=T0)              # capture restarts: a new run after the outage
    segs = RawReader(raw).segments()
    assert not (raw / "20991231T000000Z.flac.part").exists()
    assert sum(not s.continues for s in segs) == 2
    store = MinuteStore(mins)
    keeper.finalize(raw, store)
    day = next(mins.glob("*.jsonl"))
    with open(day, "ab") as fh:
        fh.write(b"\0" * 200)
    last = store.last_minute()
    assert last is not None and keeper.finalize(raw, store) == []
    assert all(r["minute_start_unix"] <= last for r in store.records())


def test_capture_fails_on_a_stalled_stream_and_keeps_what_it_got(tmp_path):
    # Unplugging the card stops PortAudio's callbacks without an error. Capture must not wait forever:
    # it raises, and what it received before is committed.
    import queue
    from enf.capture import IN_FS, OUT_FS, Block, Decimator, StreamStalled, consume
    from enf.rawstore import RawWriter
    blocks = queue.Queue()
    x = tone(grid(40), 0, 30 * IN_FS, IN_FS)
    for i in range(0, len(x), 480):
        blocks.put(Block(x[i:i + 480], None, T0 + (i + 480) / IN_FS, False))
    writer = RawWriter(tmp_path, OUT_FS, "synthetic", lambda: 0)
    stamp = lambda b, w, d, first: (w.next_tick, b.t_arrive)   # noqa: E731
    with pytest.raises(StreamStalled):
        consume(blocks, writer, Decimator(IN_FS, OUT_FS), stamp, [], print, stall_s=0.5)
    writer.close()
    segs = RawReader(tmp_path).segments()
    assert abs(sum(s.n for s in segs) / OUT_FS - 30) < 0.1


def test_keeper_minutes_accuracy_gaps_and_idempotence(tmp_path):
    # Two runs (a loss at 600 s), each long enough for a trusted rate fit.
    e = grid(1500)
    raw, mins = tmp_path / "raw", tmp_path / "min"
    write_raw(raw, e, 0, 1200, breaks=(600,))
    store = MinuteStore(mins)
    recs = keeper.finalize(raw, store)
    assert recs and keeper.finalize(raw, store) == []
    for r in recs:
        check_record(r)
    ref = Series.from_records(store.records())
    t0, f = ref.t0, ref.hz()
    ok = ~np.isnan(f)
    centres_rel = t0 + np.arange(len(f)) - T0
    err = (f[ok] - truth_at(e, centres_rel[ok])) * 1000
    assert np.sqrt(np.mean(err ** 2)) < 1.0
    # A reading is missing exactly when its window (plus resampler margin) touches the lost second
    # [600, 601); readings whose windows lie wholly on either side are kept.
    reach = CFG.win_s / 2 + CFG.edge_s
    touches = (centres_rel + reach > 600) & (centres_rel - reach < 601)
    near = np.abs(centres_rel - 600.5) < 15
    assert np.isnan(f[touches]).all(), "readings must not span lost samples"
    assert ok[near & ~touches].all(), "readings clear of the loss must be kept"
    assert ok.mean() > 0.9


def test_keeper_incremental_equals_all_at_once(tmp_path):
    e = grid(900)
    write_raw(tmp_path / "all", e, 0, 400)
    one = MinuteStore(tmp_path / "m1")
    keeper.finalize(tmp_path / "all", one)
    # Same audio arriving segment by segment, finalizing after each.
    segs = (tmp_path / "all" / "index.jsonl").read_text().splitlines()
    inc_raw = tmp_path / "inc"
    inc_raw.mkdir()
    two = MinuteStore(tmp_path / "m2")
    for line in segs:
        name = __import__("json").loads(line)["file"]
        (inc_raw / name).write_bytes((tmp_path / "all" / name).read_bytes())
        with open(inc_raw / "index.jsonl", "a") as fh:
            fh.write(line + "\n")
        keeper.finalize(inc_raw, two)
    assert list(one.records()) == list(two.records())


def test_keeper_end_to_end_with_a_card_far_off_rate(tmp_path):
    # The Pi's card: 2260 ppm slow, capture starting mid-minute. Through RawWriter, the rate fit and
    # finalize, readings must be accurate with no level bias, and nothing is written for audio whose
    # rate is not yet trusted.
    e = grid(1500)
    fs_true = FS * (1 - 2260e-6)
    raw = tmp_path / "raw"
    write_raw(raw, e, 0, 1200, fs_true=fs_true)
    segs = RawReader(raw).segments()
    assert segs[0].t_start % 60 > 1, "the run starts mid-minute"
    fits = RawReader.rate_fits(segs, DEFAULT_QUALITY, run_is_open=True)
    assert all(abs(f.rate / fs_true - 1) < 5e-6 for f in fits)

    # Before the first trusted fit exists nothing is final; afterwards the head minutes are measured.
    early = tmp_path / "early"
    early.mkdir()
    lines = (raw / "index.jsonl").read_text().splitlines()
    for line in lines[:3]:
        name = __import__("json").loads(line)["file"]
        (early / name).write_bytes((raw / name).read_bytes())
        with open(early / "index.jsonl", "a") as fh:
            fh.write(line + "\n")
    assert keeper.finalize(early, MinuteStore(tmp_path / "m0")) == []

    store = MinuteStore(tmp_path / "min")
    keeper.finalize(raw, store)
    ref = Series.from_records(store.records())
    f = ref.hz()
    ok = ~np.isnan(f)
    centres_rel = ref.t0 + np.arange(len(f)) - T0
    err = (f[ok] - truth_at(e, centres_rel[ok])) * 1000
    assert ok.mean() > 0.9
    assert np.sqrt(np.mean(err ** 2)) < 1.0
    assert abs(err.mean()) < 0.3


def test_keeper_does_not_measure_a_run_without_a_trusted_rate(tmp_path):
    # A 3-minute run that ends (samples lost) can never get a trusted rate: its minutes are GAP.
    e = grid(1200)
    raw = tmp_path / "raw"
    write_raw(raw, e, 0, 900, breaks=(180,))
    store = MinuteStore(tmp_path / "min")
    keeper.finalize(raw, store)
    by_minute = {r["minute_start_unix"]: r["readings"] for r in store.records()}
    first_run = [m for m in by_minute if m + 60 <= T0 + 180]
    assert first_run and all(set(by_minute[m]) == {GAP} for m in first_run)
    assert any(GAP not in by_minute[m] for m in by_minute if m > T0 + 400)


# ---------------------------------------------------------------- frame-clocked (USB) sources

def reading_errors(e, store):
    ref = Series.from_records(store.records())
    f = ref.hz()
    ok = ~np.isnan(f)
    centres_rel = ref.t0 + np.arange(len(f)) - T0
    return ok, centres_rel, (f - truth_at(e, centres_rel)) * 1000


@pytest.fixture(scope="module")
def usb_card(tmp_path_factory):
    """The Pi's card, simulated: -1000 ppm with white FM ADEV(1 s) 2e-4, frames at -50 ppm, integer
    47/48/49-sample packets. Stored frame-clocked, sample-clocked (counts ignored), and a clean
    sample-clocked control."""
    d = tmp_path_factory.mktemp("usb")
    e = grid(900, seed=9)
    write_raw_usb(d / "frames", e, 0, 480)
    write_raw_usb(d / "ignored", e, 0, 480, frame_clocked=False)
    write_raw(d / "clean", e, 0, 480)
    out = {}
    for k in ("frames", "ignored", "clean"):
        store = MinuteStore(d / f"min-{k}")
        keeper.finalize(d / k, store)
        out[k] = reading_errors(e, store)
    return d, e, out


def test_frame_clocked_card_reads_the_true_trace(usb_card):
    _, _, out = usb_card
    rms = {k: np.sqrt(np.nanmean(err[ok] ** 2)) for k, (ok, _, err) in out.items()}
    ok, _, err = out["frames"]
    assert ok.mean() > 0.85
    assert rms["frames"] <= rms["clean"] + 0.1, rms
    assert abs(np.mean(err[ok])) < 0.1
    assert rms["ignored"] > 2.0, rms        # the test can see the fault it guards against


def test_frame_clocked_store_finalizes_the_same_incrementally(usb_card, tmp_path):
    d, _, _ = usb_card
    whole = MinuteStore(tmp_path / "whole")
    keeper.finalize(d / "frames", whole)
    inc_raw, inc = tmp_path / "inc", MinuteStore(tmp_path / "m-inc")
    inc_raw.mkdir()
    for line in (d / "frames" / "index.jsonl").read_text().splitlines():
        meta = __import__("json").loads(line)
        for name in (meta["file"], meta["timebase"].get("file")):
            if name:
                (inc_raw / name).write_bytes((d / "frames" / name).read_bytes())
        with open(inc_raw / "index.jsonl", "a") as fh:
            fh.write(line + "\n")
        keeper.finalize(inc_raw, inc)
    assert list(whole.records()) == list(inc.records())


def test_frame_clocked_loss_is_gap_only_where_windows_touch_it(tmp_path):
    e = grid(1500, seed=10)
    raw = tmp_path / "raw"
    write_raw_usb(raw, e, 0, 900, breaks=(420,))
    segs = RawReader(raw).segments()
    assert sum(not s.continues for s in segs) == 2
    store = MinuteStore(tmp_path / "min")
    keeper.finalize(raw, store)
    ok, centres_rel, err = reading_errors(e, store)
    reach = CFG.win_s / 2 + CFG.edge_s
    lost = (centres_rel + reach > 420) & (centres_rel - reach < 420.02)
    assert not ok[lost].any()
    assert np.sqrt(np.mean(err[ok] ** 2)) < 0.5


def test_v1_store_reads_identically(tmp_path):
    # Index v1 lines (no timebase) are sample-clocked with tick_start = samples earlier in the run.
    e = grid(1200, seed=12)
    raw = tmp_path / "raw"
    write_raw(raw, e, 0, 600, breaks=(300,))
    v2 = MinuteStore(tmp_path / "m2")
    keeper.finalize(raw, v2)
    lines = [__import__("json").loads(x) for x in (raw / "index.jsonl").read_text().splitlines()]
    v1 = [{k: v for k, v in d.items() if k not in ("tick_start", "tick_n", "timebase")} | {"v": 1}
          for d in lines]
    (raw / "index.jsonl").write_text("".join(__import__("json").dumps(d) + "\n" for d in v1))
    old = MinuteStore(tmp_path / "m1")
    keeper.finalize(raw, old)
    assert list(old.records()) == list(v2.records())


def test_usb_frame_timebase_places_stored_samples_exactly():
    from enf.timebase import UsbFrameTimebase
    tb = UsbFrameTimebase(48000, 8000, 120)
    counts = np.array([48, 47, 49, 48, 48, 49, 47] * 40, np.uint8)
    for i in range(0, len(counts), 7):       # fed in blocks, as capture does
        tb.feed(counts[i:i + 7])
    c = np.concatenate([[0], np.cumsum(counts)])
    for m in (25, 26, 100, 400, 1000):
        pos = 6 * m - 120
        k = np.searchsorted(c, pos, side="right") - 1
        expect = k + (pos - c[k]) / counts[k]
        assert abs(tb.ticks([m])[0] - expect) < 1e-12
    assert tb.ticks([0])[0] == pytest.approx(-120 / 48)          # the decimator delay, before frame 0
    meta, side = tb.segment_meta(100, 900, "x.ticks")
    from enf.timebase import segment_ticks
    t = segment_ticks(meta, float(tb.ticks([100])[0]), 800, side)
    assert np.allclose(t, tb.ticks(np.arange(100, 900)), atol=1e-12)


def test_usb_packets_become_blocks_and_losses_break_runs():
    from enf.capture_usb import format_type_i, to_block
    ok = 0
    pk = lambda n, v=1: (ok, np.full(n, v, "<i2").tobytes())   # noqa: E731
    b = to_block([pk(48), pk(47), pk(49)], 5.0, False, ok)
    assert list(b.counts) == [48, 47, 49] and len(b.x) == 144 and not b.lost
    assert b.x[0] == pytest.approx(1 / 32768)
    b = to_block([pk(48), (-1, b""), pk(49)], 5.0, False, ok)   # a failed packet: a new run after it
    assert b.lost and list(b.counts) == [49] and len(b.x) == 49
    b = to_block([pk(48), (ok, b"\x00" * 95)], 5.0, False, ok)  # half a sample: not trusted
    assert b.lost and list(b.counts) == []
    # The PCM2902's capture alternate setting (Format Type I, mono, 16-bit, 48 and 44.1 kHz)
    d = bytes([0x0b, 0x24, 0x02, 0x01, 0x01, 0x02, 0x10, 0x02]) + (48000).to_bytes(3, "little") + (44100).to_bytes(3, "little")
    general = bytes([0x07, 0x24, 0x01, 0x05, 0x01, 0x01, 0x00])
    assert format_type_i([general, d]) == (1, 2, 16, [48000, 44100])
    assert format_type_i([general]) is None


def test_quantization_roundtrip():
    f = np.array([60.0, 59.98765, 60.01234, np.nan])
    q = quantize(f)
    assert q[-1] == GAP
    assert np.allclose(dequantize(q)[:3], f[:3], atol=0.5e-4)


# ---------------------------------------------------------------- readings per clip

def test_an_n_second_clip_yields_n_minus_9_readings():
    """One reading per whole second whose full 8 s window (and the resampler's edge margin) fits in
    the clip. The shortest clip the API accepts (110 s) rests on this 9: it must be able to reach
    the verdict policy's sell.min_usable_seconds (100)."""
    e = grid(1200, seed=3)
    for seconds in (100, 109, 110, 120):
        report = precheck(phone_clip(e, 600, seconds), FS)
        assert len(report.best.readings.t) == seconds - 9


# ---------------------------------------------------------------- the grid model

def _cd2_acf(lag, weights, taus):
    """Autocorrelation of a sum of critically damped second-order processes (analytic)."""
    return sum(w * (1 + lag / t) * np.exp(-lag / t) for w, t in zip(weights, taus))


def test_grid_model_matches_the_measured_autocorrelation():
    """The synthetic grid is fitted to the Pi keeper log measured 2026-12-09 (2026-12-05 14:39 ->
    2026-12-09 19:09 UTC, 6,028 minutes, the sample-clocked era left out): its ACF needs three
    timescales, a fast ~18 s, an intermediate ~2 min, and a slow ~2 h tail. This is the
    specification the constants must encode; refit with `python3 -m research gridfit` as the log
    grows."""
    from enf.synth import GRID_TAU_S, GRID_WEIGHTS
    measured = {1: 0.9989, 5: 0.9766, 16: 0.8449, 30: 0.6629, 60: 0.4478,
                120: 0.2551, 300: 0.1748, 600: 0.1278, 1800: 0.0954, 3600: 0.1126}
    for lag, real in measured.items():
        assert _cd2_acf(lag, GRID_WEIGHTS, GRID_TAU_S) == pytest.approx(real, abs=0.035), lag
    assert sum(GRID_WEIGHTS) == pytest.approx(1.0)
    assert list(GRID_TAU_S) == sorted(GRID_TAU_S)


def test_grid_realisation_has_the_right_spread_and_persistence():
    from enf.synth import GRID_STD_HZ, GRID_TAU_S, GRID_WEIGHTS
    e = grid(60000, seed=1)
    assert np.std(e) == pytest.approx(GRID_STD_HZ, rel=0.08)
    # the single-tau model that this replaced scored ~0.11 here; the real interconnection 0.44
    f = np.fft.rfft(e - e.mean(), 1 << 17)
    ac = np.fft.irfft(f * np.conj(f))[:601]
    ac /= ac[0]
    assert ac[60] > 0.25
    assert ac[16] == pytest.approx(_cd2_acf(16, GRID_WEIGHTS, GRID_TAU_S), abs=0.06)
    # eight-second window means are what the estimator and the keeper publish: same spread
    means = np.convolve(e, np.ones(8) / 8, mode="valid")
    assert np.std(means) == pytest.approx(GRID_STD_HZ, rel=0.08)


# ---------------------------------------------------------------- search

LOG_T0 = int(np.ceil(T0 / 60) * 60)    # the reference starts on the first whole minute of the grid
LOG_S = 4 * 3600


def ideal_series(e, seconds=LOG_S, t0=LOG_T0, hole=None):
    """The reference an ideal keeper would publish for grid `e`: each second's reading is the mean
    frequency over its estimator window, quantized as in minute records. `hole`: a minute left GAP."""
    rel = t0 + np.arange(seconds) - T0
    q = quantize(truth_at(e, rel)).astype("<i2")
    if hole is not None:
        q[hole - t0:hole - t0 + 60] = GAP
    return Series(bytes(8), t0, t0 + seconds, q)


@pytest.fixture(scope="module")
def long_log():
    e = grid(LOG_S + 1200, seed=7)
    return e, ideal_series(e)


def readings_of(trace_mhz, rng, noise=0.8, level=0.0, drop=0.05):
    """Clip readings (clip time 0, 1, ...) from a per-second trace: noise, a clock level, dropouts."""
    n = len(trace_mhz)
    f = trace_mhz + rng.normal(0, noise, n) + level
    valid = ~np.isnan(f) & (rng.random(n) > drop)
    return Readings(120, np.arange(n, dtype=float), 60 + np.nan_to_num(f) / 1000, np.full(n, 30.0), valid)


def test_search_finds_a_clip_at_its_true_second(long_log):
    """Placement: a three-minute phone-like clip is found at its true second, in one place, with
    the phone clock's level. Whether clips are generally found is a distribution, held by
    test_three_minute_clips_are_found_in_most_places; one draw can sit on a stretch of grid that
    resembles another minute."""
    e, ref = long_log
    true_rel = 9000
    clip = estimate(phone_clip(e, true_rel, 180), FS, 120)
    s = search(clip, ref, ref.t0, ref.end)
    truth = round(T0 + true_rel)
    assert s["best"]["start_unix"] == truth and s["level_in_tolerance"] and s["places"] == 1
    assert s["start_interval_unix"][0] <= truth <= s["start_interval_unix"][1] and s["offset_uncertainty_s"] <= 3
    assert s["r"] > 0.9 and abs(s["best"]["level_mhz"] + 1.2) < 1.0   # +20 ppm phone clock reads 1.2 mHz low
    assert s["null"]["locations"] > 200 and s["domain_locations"] > 200
    assert s["runner_up"]["rms_mhz"] > 3 * s["best"]["rms_mhz"]
    assert s["minutes_used_unix"][0] <= truth < truth + 180 <= s["minutes_used_unix"][-1] + 60


def test_three_minute_clips_are_found_in_most_places():
    """The product claim, held as a distribution over several grids rather than on one clip or one
    grid: three-minute phone-like clips cut every 10 min across four 4-hour logs clear the shipped
    policy's found.max_p_false in most places. One grid is not enough: under the same model the
    share found varies from 0.50 to 0.86 between seeds (2026-12-09), so a threshold on a single
    seed only measures that seed's luck. Pooled over these four it is ~0.67, matching the real
    keeper-raw 180 s clips (68% found against a 4-day log)."""
    ps = []
    for seed in (7, 8, 9, 10):
        e = grid(LOG_S + 1200, seed=seed)
        ref = ideal_series(e)
        for rel in range(600, LOG_S - 600, 600):
            out = search(estimate(phone_clip(e, rel, 180), FS, 120), ref, ref.t0, ref.end)
            ps.append(1.0 if out is None or out["p_false"] is None else out["p_false"])
    ps = np.array(ps)
    assert len(ps) >= 80
    assert np.median(ps) < 1e-3
    assert np.mean(ps < 1e-3) >= 0.55       # ~0.67 observed; 0.55 is over two binomial sigmas below


def test_fft_scores_equal_the_direct_fit(long_log):
    """The FFT scores every start exactly: equal to the direct computation at any start, gaps included."""
    e, ref = long_log
    rng = np.random.default_rng(1)
    c0, vec = clip_vector(readings_of(ref.mhz(ref.t0 + 5000, ref.t0 + 5120), rng, drop=0.2))
    scorer = Scorer(vec, 15.0, DEFAULT_SEARCH)
    seg = ref.mhz(ref.t0 + 4000, ref.t0 + 6000)
    seg[rng.random(len(seg)) < 0.1] = np.nan
    cnt, level, ms = scorer.score(seg)
    for i in rng.integers(0, len(cnt), 25):
        direct = scorer.fit(i, seg[i:i + len(vec)])
        assert direct.rms_mhz == pytest.approx(np.sqrt(ms[i]), abs=1e-6)
        assert direct.level_mhz == pytest.approx(level[i], abs=1e-6)
        assert direct.score == pytest.approx(scorer.score_of(level[i], ms[i]), abs=1e-6)


def test_block_size_does_not_change_the_result(long_log):
    e, ref = long_log
    clip = estimate(phone_clip(e, 3000, 90), FS, 120)
    a = search(clip, ref, ref.t0, ref.end)
    b = search(clip, ref, ref.t0, ref.end, DEFAULT_SEARCH.__class__(block_s=600))
    assert a["best"]["start_unix"] == b["best"]["start_unix"] and a["consistent_starts_unix"] == b["consistent_starts_unix"]
    assert a["null"]["locations"] == b["null"]["locations"] and a["p_false"] == pytest.approx(b["p_false"], rel=1e-6)


def test_p_false_is_calibrated_for_clips_not_in_the_log(long_log):
    """Clips from another grid were recorded at none of the log's places: p_false must be honest,
    P(p_false <= x) <= x (up to sampling error)."""
    _, ref = long_log
    other = ideal_series(grid(LOG_S + 1200, seed=99))
    rng = np.random.default_rng(5)
    ps = []
    for n in (60, 120, 240):
        for s in rng.integers(other.t0, other.end - n, 100):
            out = search(readings_of(other.mhz(int(s), int(s) + n), rng, level=rng.uniform(-2, 2)), ref, ref.t0, ref.end)
            ps.append(1.0 if out is None or out["p_false"] is None or not out["level_in_tolerance"] else out["p_false"])
    ps = np.array(ps)
    assert np.mean(ps <= 0.05) <= 0.05 + 3 * np.sqrt(0.05 * 0.95 / len(ps))
    assert np.mean(ps <= 0.01) <= 0.01 + 3 * np.sqrt(0.01 * 0.99 / len(ps))


def test_minutes_used_are_only_those_with_readings(long_log):
    e, _ = long_log
    truth = round(T0 + 700)
    hole = truth // 60 * 60 + 60       # a minute the clip spans, with no readings
    # a 400 s clip keeps 340 s of reference with the hole: above min_valid_fraction at the true start
    s = search(estimate(phone_clip(e, 700, 400), FS, 120), ideal_series(e, hole=hole), LOG_T0, LOG_T0 + LOG_S)
    assert s["best"]["start_unix"] == truth
    assert hole not in s["minutes_used_unix"] and s["minutes_used_unix"]


def test_featureless_grid_gives_wide_interval_containing_truth():
    """Over a stretch where the grid barely moves, timing is genuinely uncertain: the interval must
    widen to contain the true start instead of committing to a precise wrong second."""
    e = grid(LOG_S + 1200, seed=9)
    e[600:900] = np.linspace(e[600], e[600] + 0.004, 300)   # 5 minutes of near-straight drift
    truth = round(T0 + 680)
    clip = estimate(phone_clip(e, 680, 120, amp=0.006), FS, 120)
    s = search(clip, ideal_series(e), truth - 300, truth + 300)
    assert s["start_interval_unix"][0] <= truth <= s["start_interval_unix"][1]
    assert s["offset_uncertainty_s"] >= 5


def test_a_domain_without_the_true_time_does_not_find_it(long_log):
    e, ref = long_log
    clip = estimate(phone_clip(e, 700, 150), FS, 120)
    s = search(clip, ref, round(T0 + 700 + 900), round(T0 + 700 + 1500))
    assert s["best"]["start_unix"] != round(T0 + 700)
    assert not s["level_in_tolerance"] or s["p_false"] > 0.01
    assert search(clip, ref, ref.end + 10 ** 6, ref.end + 10 ** 6 + 600) is None


# ---------------------------------------------------------------- the reference series

def test_series_round_trips_and_rejects_what_is_not_one(tmp_path):
    rec = lambda m, x=0: {"v": 1, "minute_start_unix": m, "clock_offset_ms": None, "readings": [x] * 60}  # noqa: E731
    s = Series.from_records([rec(60, 5), rec(180, -7)], bytes.fromhex("0102030405060708"))
    assert s.t0 == 60 and s.end == 240 and s.settled_unix == 240
    assert (s.q[60:120] == GAP).all() and s.mhz(60, 62).tolist() == [0.5, 0.5]
    assert s.minutes_with_readings().tolist() == [60, 180]
    s.write(tmp_path / "r.series")
    back = Series.read(tmp_path / "r.series")
    assert (back.keeper_id, back.t0, back.settled_unix) == (s.keeper_id, 60, 240)
    assert np.array_equal(np.asarray(back.q), s.q)
    assert np.isnan(back.mhz(0, 300)[:60]).all() and np.isnan(back.mhz(0, 300)[240:]).all()
    (tmp_path / "bad").write_bytes(b"NOTASERIES" + bytes(30))
    (tmp_path / "odd").write_bytes((tmp_path / "r.series").read_bytes() + b"\x00")
    for name, what in (("bad", "magic"), ("odd", "odd number")):
        with pytest.raises(ReferenceInputError, match=what):
            Series.read(tmp_path / name)
    with pytest.raises(ReferenceInputError, match="cannot read"):
        Series.read(tmp_path / "missing")


def test_series_join_refuses_overlap():
    def part(start):
        return Series.from_records([minute_record(start, np.full(60, 60.0), 0)])
    assert Series.join([part(60), part(240)]).minutes_with_readings().tolist() == [60, 240]
    for starts in ((60, 60), (120, 60)):
        with pytest.raises(ReferenceInputError):
            Series.join([part(t) for t in starts])


def test_series_from_records_rejects_malformed_input(tmp_path):
    rec = lambda m: {"v": 1, "minute_start_unix": m, "clock_offset_ms": None, "readings": [0] * 60}  # noqa: E731
    with pytest.raises(ReferenceInputError, match="not after"):
        Series.from_records([rec(120), rec(60)])
    with pytest.raises(ReferenceInputError, match="not after"):
        Series.from_records([rec(60), rec(60)])
    with pytest.raises(ReferenceInputError, match="60 int16"):
        Series.from_records([{**rec(60), "readings": [0] * 59}])
    with pytest.raises(ReferenceInputError, match="no minutes"):
        Series.from_records([])
    bad = tmp_path / "r.jsonl"
    bad.write_text("{nope\n")
    with pytest.raises(ReferenceInputError, match="not JSON"):
        list(read_jsonl([bad]))


# ---------------------------------------------------------------- minute records

def test_minute_record_clock_rule():
    f = np.full(60, 60.001)
    ok = minute_record(1_796_420_400, f, 12)
    assert ok["clock_offset_ms"] == 12 and GAP not in ok["readings"]
    off = minute_record(1_796_420_400, f, 1500)            # clock too far off: no trusted reading
    assert off["clock_offset_ms"] == 1500 and set(off["readings"]) == {GAP}
    huge = minute_record(1_796_420_400, f, 40_000)          # does not fit an int16
    assert huge["clock_offset_ms"] is None and set(huge["readings"]) == {GAP}
    unknown = minute_record(1_796_420_400, f, None)         # offset not measured: not trusted
    assert unknown["clock_offset_ms"] is None and set(unknown["readings"]) == {GAP}
    for r in (ok, off, huge, unknown):
        check_record(r)


def test_check_record_rejects_what_is_not_one():
    good = minute_record(1_796_420_400, np.full(60, 60.001), 12)
    assert check_record(good) is good
    for bad in ([], {}, {**good, "extra": 1}, {**good, "v": 2}, {**good, "v": True},
                {**good, "minute_start_unix": 61}, {**good, "minute_start_unix": -60}, {**good, "minute_start_unix": 60.5},
                {**good, "clock_offset_ms": GAP}, {**good, "clock_offset_ms": "0"},
                {**good, "readings": [0] * 59}, {**good, "readings": [0] * 59 + [GAP + 1]}, {**good, "readings": [0] * 59 + [None]}):
        with pytest.raises(ValueError, match="not a minute record"):
            check_record(bad)


CHRONY = """Reference ID    : 089E79C1 (2001:550:5a00:939f::6)
Stratum         : 3
System time     : 0.000363960 seconds {dir} of NTP time
Leap status     : {leap}
"""


@pytest.mark.parametrize("direction, leap, expect", [
    ("fast", "Normal", 0), ("slow", "Normal", -0), ("fast", "Not synchronised", None)])
def test_chrony_offset_only_when_synchronised(direction, leap, expect):
    from enf.clock import chrony_offset_ms
    assert chrony_offset_ms(CHRONY.format(dir=direction, leap=leap)) == expect
    assert chrony_offset_ms(CHRONY.format(dir="fast", leap="Normal").replace("0.000363960", "1.5")) == 1500
    assert chrony_offset_ms(None) is None


# ---------------------------------------------------------------- the command line

ROOT = Path(__file__).resolve().parents[1]


def enf(*args):
    import subprocess
    return subprocess.run([sys.executable, "-m", "enf", *map(str, args)], cwd=ROOT, capture_output=True, text=True,
                          env={**__import__("os").environ, "PYTHONPATH": str(ROOT)})


def doc(res, command):
    assert res.returncode == 0, res.stderr
    lines = res.stdout.strip().splitlines()
    assert len(lines) == 1
    out = __import__("json").loads(lines[0])
    assert (out["v"], out["command"]) == (ENF_OUTPUT_VERSION, command)
    return out


@pytest.fixture(scope="module")
def cli_case(tmp_path_factory, long_log):
    e, ref = long_log
    d = tmp_path_factory.mktemp("cli")
    write_wav(d / "clip.wav", phone_clip(e, 7000, 120))
    ref.write(d / "ref.series")
    return d, round(T0 + 7000)


def test_cli_precheck_and_search_scored(cli_case):
    d, truth = cli_case
    pre = doc(enf("precheck", d / "clip.wav"), "precheck")
    assert pre["outcome"] == "measured" and pre["hum"]["usable"] and pre["hum"]["harmonic"] == 120
    out = doc(enf("search", d / "clip.wav", "--reference", d / "ref.series", "--from", LOG_T0, "--to", LOG_T0 + LOG_S), "search")
    assert out["outcome"] == "scored" and out["scores"]["best"]["start_unix"] == truth
    assert out["domain"] == {"from_unix": LOG_T0, "to_unix": LOG_T0 + LOG_S}
    assert out["reference"] == {"from_unix": LOG_T0, "to_unix": LOG_T0 + LOG_S, "minutes": LOG_S // 60}
    assert out["params"]["search"] == {**__import__("dataclasses").asdict(DEFAULT_SEARCH)}
    assert 0 <= out["scores"]["p_false"] <= 1


def test_cli_no_reference_and_no_hum(cli_case, tmp_path):
    d, truth = cli_case
    far = doc(enf("search", d / "clip.wav", "--reference", d / "ref.series", "--from", truth + 10 ** 6, "--to", truth + 10 ** 6), "search")
    assert far["outcome"] == "no_reference"
    rng = np.random.default_rng(0)
    write_wav(tmp_path / "noise.wav", rng.normal(0, 0.1, 40 * FS))
    nohum = doc(enf("search", tmp_path / "noise.wav", "--reference", d / "ref.series", "--from", truth, "--to", truth), "search")
    assert nohum["outcome"] == "no_hum" and not nohum["hum"]["usable"]


def test_cli_clip_rejected(tmp_path):
    (tmp_path / "text.wav").write_text("not audio")
    write_wav(tmp_path / "short.wav", np.random.default_rng(0).normal(0, 0.1, 3 * FS))
    write_wav(tmp_path / "silent.wav", np.zeros(40 * FS))
    for name, reason in (("text.wav", "undecodable"), ("short.wav", "too_short"), ("silent.wav", "no_audio")):
        out = doc(enf("precheck", tmp_path / name), "precheck")
        assert (out["outcome"], out["reason"]) == ("clip_rejected", reason), name


def test_cli_misuse_exits_2_with_empty_stdout(cli_case, tmp_path):
    d, truth = cli_case
    (tmp_path / "bad.series").write_bytes(b"nope")
    for args in (("--reference", tmp_path / "bad.series", "--from", truth, "--to", truth),
                 ("--reference", d / "ref.series", "--from", truth, "--to", truth - 1),
                 ("--reference", d / "ref.series", "--from", "-5", "--to", truth)):
        res = enf("search", d / "clip.wav", *args)
        assert res.returncode == 2 and res.stdout == "", args
    (tmp_path / "bad.jsonl").write_text('{"v":1}\n')
    for args in ((tmp_path / "out.series", tmp_path / "bad.jsonl"), (tmp_path / "out.series", d / "ref.series", "--keeper-id", "xyz")):
        res = enf("pack", *args)
        assert res.returncode == 2 and res.stdout == "", args


def test_cli_pack_builds_the_series_search_reads(tmp_path):
    recs = [{"v": 1, "minute_start_unix": m, "clock_offset_ms": 0, "readings": list(range(i, i + 60))} for i, m in enumerate((600, 720))]
    (tmp_path / "a.jsonl").write_text(__import__("json").dumps(recs[0]) + "\n")
    (tmp_path / "b.jsonl").write_text(__import__("json").dumps(recs[1]) + "\n")
    res = enf("pack", tmp_path / "r.series", tmp_path / "a.jsonl", tmp_path / "b.jsonl", "--keeper-id", "00112233445566ff")
    assert res.returncode == 0, res.stderr
    s = Series.read(tmp_path / "r.series")
    assert (s.keeper_id.hex(), s.t0, s.end, s.settled_unix) == ("00112233445566ff", 600, 780, 780)
    assert s.q[:60].tolist() == recs[0]["readings"] and (s.q[60:120] == GAP).all() and s.q[120:].tolist() == recs[1]["readings"]
