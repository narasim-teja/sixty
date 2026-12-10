"""Synthetic grids with known truth, for tests. Nothing in the signal layer depends on this module."""
import numpy as np
from scipy.io import wavfile

from .config import DEFAULT_ESTIMATOR as CFG
from .rawstore import RawWriter

FS = 8000
T0 = 1_796_420_437.25      # arbitrary, deliberately not on a second


# The Eastern Interconnection as the Pi keeper measured it, refit 2026-12-09 with
# `python3 -m research gridfit` over 2026-12-05 14:39 -> 2026-12-09 19:09 UTC (6,028 minutes, 99.9%
# valid readings; the Pi's sample-clocked first 7.3 h are left out, their minutes are mistimed):
# 16.4 mHz spread, and an autocorrelation that needs three timescales — fast second-order smoothness
# (~18 s), an intermediate ~2 min, and a slow ~2 h tail (the real ACF is still 0.45 at 60 s and 0.11
# at 1 h). A single critically damped pair at 16 s (the old model) fell to 0.11 by 60 s, so synthetic
# clips were far less distinctive than real ones. Each weight is a critically damped second-order
# process; the sum is fitted by least squares to the measured ACF at lags 1..3600 s (rmse 0.012).
# Weights are the refit's output, so they sum to 1.
GRID_STD_HZ = 0.016386
GRID_WEIGHTS = (0.65653, 0.225757, 0.117713)
GRID_TAU_S = (18.258, 107.006, 7297.247)


def grid(seconds, seed=1):
    """Per-second ENF deviation (Hz) like the real interconnection: a sum of three critically
    damped second-order processes with the measured weights and time constants. Its 8 s window
    means match the keeper's real readings in spread and autocorrelation from 1 s to an hour, so
    a few minutes of synthetic hum are as distinctive as real hum: the search's power on synthetic
    clips means something. (Refit with `python3 -m research gridfit` as the log grows.)"""
    from scipy.signal import lfilter
    rng = np.random.default_rng(seed)
    burn = int(25 * max(GRID_TAU_S))
    total = 0
    for weight, tau in zip(GRID_WEIGHTS, GRID_TAU_S):
        r = np.exp(-1 / tau)
        z = rng.normal(0, 1, seconds + burn)
        e = lfilter([1.0], [1.0, -2 * r, r * r], z)[burn:]
        # stationary variance of the double-pole filter with unit white input
        e *= np.sqrt((1 - r * r) ** 3 / (1 + r * r))
        total = total + np.sqrt(weight) * e
    return total * GRID_STD_HZ


def inst_freq(e, t_rel):
    """Instantaneous grid frequency at times t_rel (s from the grid series start)."""
    return 60 + np.interp(t_rel, np.arange(len(e)) + 0.5, e)


def tone(e, t_start_rel, n, fs_true, harmonics=((1, 0.05),), noise=0.02, seed=2):
    t = t_start_rel + np.arange(n) / fs_true
    ph = 2 * np.pi * np.cumsum(inst_freq(e, t)) / fs_true
    rng = np.random.default_rng(seed)
    return sum(a * np.sin(k * ph) for k, a in harmonics) + rng.normal(0, noise, n)


def truth_at(e, centres_rel):
    """Mean instantaneous frequency over each estimator window (what an ideal estimator reports)."""
    out = []
    for c in centres_rel:
        tt = np.linspace(c - CFG.win_s / 2, c + CFG.win_s / 2, 801)
        out.append(inst_freq(e, tt).mean())
    return np.array(out)


def write_raw(directory, e, start_rel, seconds, fs_true=FS, breaks=(), seed=3, t0=T0):
    """Feed a RawWriter the way capture does: 10 ms blocks with jittery, occasionally late timestamps.
    breaks: stream positions (s) where samples are lost (1 s dropped, then a new run)."""
    rng = np.random.default_rng(seed)
    w = RawWriter(directory, FS, "synthetic", lambda: 0)   # a keeper whose clock is synchronised
    n = int(seconds * fs_true)
    x = tone(e, start_rel, n, fs_true)
    blk = 80
    lost = {int(b * fs_true) // blk for b in breaks}
    i = 0
    while i < n:
        if i // blk in lost:
            w.break_stream()
            i += int(fs_true)
            continue
        jitter = rng.normal(0, 0.002) + (0.05 if rng.random() < 0.01 else 0.0)
        w.append(x[i:i + blk], (w.next_tick, t0 + start_rel + i / fs_true + jitter))
        i += blk
    w.close()


SRC_FS = 48000


def write_raw_usb(directory, e, start_rel, seconds, card_ppm=-1000.0, fm_adev=2e-4, frame_ppm=-50.0,
                  per_transfer=10, seed=4, t0=T0, frame_clocked=True, breaks=()):
    """Feed capture the way the USB source does, from a card like the Pi's PCM2902: its sample clock
    is `card_ppm` off with white FM of Allan deviation `fm_adev` at 1 s, and it reports how many of
    its 48 kHz samples fall in each USB frame of the host's clock (itself `frame_ppm` off). With
    frame_clocked=False the same audio is stored as a sample-clocked source stamped by arrival time,
    which is what capture did before it read the counts. breaks: stream positions (s) where one
    transfer is lost (a new run starts with the next)."""
    from .capture import IN_FS, Block, Decimator, PortAudioSource, deliver, frame_stamp
    from .timebase import SampleTimebase, UsbFrameTimebase
    rng = np.random.default_rng(seed)
    dec = Decimator(SRC_FS, FS)
    tb = UsbFrameTimebase(SRC_FS, FS, dec.delay) if frame_clocked else SampleTimebase(FS)
    w = RawWriter(directory, FS, "synthetic-usb", lambda: 0, tb)
    tf = 1e-3 / (1 + frame_ppm * 1e-6)                       # true frame period
    frames = int(seconds / tf)
    # grid phase: integral of the instantaneous frequency on a fine true-time grid
    tg = np.arange(0, seconds + 1, 1e-3)
    phase = 2 * np.pi * np.concatenate([[0], np.cumsum(inst_freq(e, start_rel + tg[:-1]) * 1e-3)])
    card = SRC_FS * (1 + card_ppm * 1e-6)
    walk = np.cumsum(rng.normal(0, fm_adev * np.sqrt(tf), frames))   # card time error (s), per frame
    s_end = card * (np.arange(1, frames + 1) * tf + walk)            # card samples made by frame end
    whole = np.floor(s_end).astype(np.int64)
    counts = np.diff(np.concatenate([[0], whole]))
    stamp = frame_stamp if frame_clocked else _arrival_stamp
    lost_at = {int(b / tf) // per_transfer * per_transfer for b in breaks}
    lost = False
    for k in range(0, frames, per_transfer):
        if k in lost_at:
            lost = True
            continue
        sl = slice(k, min(k + per_transfer, frames))
        c = counts[sl]
        first_idx = whole[k - 1] if k else 0
        idx = first_idx + np.arange(int(c.sum()))                 # card sample numbers in this block
        # true time of each sample: linear within its frame, between the frame's end counts
        f_of = k + np.searchsorted(whole[sl], idx, side="right")
        s_lo = np.where(f_of > 0, s_end[np.maximum(f_of - 1, 0)], 0.0)
        s_hi = s_end[f_of]
        t_true = (f_of + (idx + 1 - s_lo) / (s_hi - s_lo)) * tf
        x = 0.05 * np.sin(np.interp(t_true, tg, phase)) + rng.normal(0, 0.02, len(idx))
        t_done = (sl.stop * tf) + 0.0005 + abs(rng.normal(0, 0.0002))
        deliver(Block(x, c if frame_clocked else None, t0 + start_rel + t_done, lost), w, dec, stamp)
        lost = False
    w.close()


def _arrival_stamp(block, writer, dec, first):
    """A sample-clocked source's stamp (PortAudioSource.stamp with no stream latency)."""
    from .capture import IN_FS
    return writer.next_tick, block.t_arrive - len(block.x) / IN_FS + (first - dec.delay) / IN_FS


def phone_clip(e, start_rel, seconds, ppm=20, amp=0.02, seed=11):
    """A phone recording near a motor: hum at 120 Hz only, clock off by `ppm`."""
    fs_true = FS * (1 + ppm * 1e-6)
    return tone(e, start_rel, int(seconds * FS), fs_true, harmonics=((2, amp),), noise=0.05, seed=seed)


def write_wav(path, x, fs=FS):
    wavfile.write(path, fs, np.clip(x * 2 ** 15, -2 ** 15, 2 ** 15 - 1).astype(np.int16))
