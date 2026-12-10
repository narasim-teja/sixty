"""The one ENF estimator.

An estimator consumes a continuous sample stream in chunks of any size, each tagged with the
wall time of its first sample and the stream's effective sample rate, and emits one reading per hop.
Readings are centred on whole multiples of the hop in wall time, so keeper readings and clip readings
(clip time starts at 0) line up second by second. Feeding the same samples in one chunk or many gives
the same readings.

The hum appears at 60 Hz and its harmonics. BandsEstimator reads several of them from one pass over
the audio: a window is resampled and transformed once, then read at each harmonic.
"""
from dataclasses import dataclass, field
from functools import lru_cache
from math import ceil, gcd

import numpy as np
from scipy import signal

from .config import DEFAULT_ESTIMATOR, DEFAULT_QUALITY, NOMINAL_HZ, EstimatorConfig, QualityPolicy


@dataclass
class Readings:
    """t: window centre times. f_raw: estimated fundamental (Hz) for every window. valid: a peak inside
    the search band (peak) that passed the quality policy. f: f_raw where valid, NaN elsewhere."""
    harmonic: int
    t: np.ndarray = field(default_factory=lambda: np.zeros(0))
    f_raw: np.ndarray = field(default_factory=lambda: np.zeros(0))
    snr_db: np.ndarray = field(default_factory=lambda: np.zeros(0))
    valid: np.ndarray = field(default_factory=lambda: np.zeros(0, bool))

    @property
    def f(self):
        return np.where(self.valid, self.f_raw, np.nan)

    def extend(self, other):
        self.t = np.r_[self.t, other.t]
        self.f_raw = np.r_[self.f_raw, other.f_raw]
        self.snr_db = np.r_[self.snr_db, other.snr_db]
        self.valid = np.r_[self.valid, other.valid]


@lru_cache(maxsize=4)
def hann(n):
    return np.hanning(n)


def spectrum(seg, cfg):
    """Magnitude spectrum of one window, zero-padded to cfg.nfft."""
    return np.abs(np.fft.rfft((seg - seg.mean()) * hann(len(seg)), cfg.nfft))


def peak(mag, window_s, fs, harmonic, cfg):
    """(f, snr_db, inside) from one window's spectrum at sample rate fs: the fundamental frequency implied by the largest magnitude
    within the search band around `harmonic`, its SNR (dB) against the median magnitude 0.5-3 Hz away,
    and whether that maximum is the strongest component near the harmonic. `inside` is false when
    anything within one main-lobe width (2 / window seconds) outside the band is stronger: the band's
    maximum is then that component's skirt, whose frequency says nothing about the hum."""
    df = fs / cfg.nfft
    span = cfg.search_hz * harmonic / NOMINAL_HZ
    lo, hi = int((harmonic - span) / df), int((harmonic + span) / df) + 1
    band = mag[lo:hi]
    k = int(np.argmax(band))
    lobe = int(np.ceil(2 / window_s / df))            # Hann main-lobe half-width, in bins
    interior = 0 < k < len(band) - 1
    inside = interior and band[k] >= mag[lo - lobe:hi + lobe].max()
    d = 0.0
    if interior:
        a, b, c = np.log(band[k - 1:k + 2] + 1e-30)
        den = a - 2 * b + c
        if den != 0:
            d = 0.5 * (a - c) / den
    near, far = cfg.noise_near_hz, cfg.noise_far_hz
    side = np.r_[mag[int((harmonic - far) / df):int((harmonic - near) / df)],
                 mag[int((harmonic + near) / df):int((harmonic + far) / df)]]
    snr = 20 * np.log10(band[k] / (np.median(side) + 1e-30))
    return (lo + k + d) * df * NOMINAL_HZ / harmonic, snr, inside


class BandsEstimator:
    """Readings at each of `harmonics` from one stream."""

    def __init__(self, fs, harmonics, cfg: EstimatorConfig = DEFAULT_ESTIMATOR,
                 quality: QualityPolicy = DEFAULT_QUALITY, emit_after=-np.inf):
        g = gcd(int(fs), cfg.analysis_fs)
        self.up, self.down = cfg.analysis_fs // g, int(fs) // g
        self.fs, self.harmonics, self.cfg, self.q = int(fs), tuple(harmonics), cfg, quality
        self.buf = np.zeros(0)
        self.anchors = []        # (buffer index, wall time, effective fs) for each pushed chunk
        self.next_c = None       # next window centre to emit
        self.emit_after = emit_after
        self.out = [Readings(h) for h in self.harmonics]

    # --- buffer timeline: piecewise-linear map between buffer index and wall time ---
    def _t(self, idx):
        i, t, fs = max((a for a in self.anchors if a[0] <= idx), key=lambda a: a[0],
                       default=self.anchors[0])
        return t + (idx - i) / fs

    def _idx(self, t):
        i, t0, fs = max((a for a in self.anchors if a[1] <= t), key=lambda a: a[1],
                        default=self.anchors[0])
        return i + (t - t0) * fs

    def push(self, x, t0, fs_eff):
        """Append samples that continue the stream. t0: wall time of x[0]. fs_eff: the source's true
        sample rate for these samples (corrects both time and frequency for the source clock's error).
        For a clip it is the file's rate: a clip's own clock error is the matcher's to allow for."""
        self.anchors.append((len(self.buf), float(t0), float(fs_eff)))
        self.buf = np.r_[self.buf, np.asarray(x, float)]
        self._emit()

    def take(self):
        """The readings since the last take, one Readings per harmonic."""
        out, self.out = self.out, [Readings(h) for h in self.harmonics]
        return out

    def _emit(self):
        cfg = self.cfg
        edge = int(ceil(cfg.edge_s * self.fs))
        half = cfg.win_s / 2
        n_win = int(round(cfg.win_s * cfg.analysis_fs))
        if self.next_c is None:
            first = max(self._t(edge) + half, self.emit_after + cfg.hop_s)
            self.next_c = ceil(round(first / cfg.hop_s, 9)) * cfg.hop_s
        ts, found = [], [[] for _ in self.harmonics]
        while True:
            c = self.next_c
            a = int(round(self._idx(c - half)))
            b = int(round(self._idx(c + half)))
            if b + edge > len(self.buf):
                break
            if a - edge >= 0:
                seg = signal.resample_poly(self.buf[a - edge:b + edge], self.up, self.down)
                pad = edge * self.up // self.down
                seg = seg[pad:pad + n_win]
                _, _, fs_eff = max((x for x in self.anchors if x[0] <= a), key=lambda x: x[0])
                # The window holds analysis_fs samples per *source* second; at the source's true rate
                # that is analysis_fs * fs_eff / fs per real second. Searching at that rate puts the
                # band and the noise regions in real Hz, so a source clock off by more than the search
                # band still finds the hum.
                fs = cfg.analysis_fs * fs_eff / self.fs
                mag = spectrum(seg, cfg)
                ts.append(c)
                for h, peaks in zip(self.harmonics, found):
                    peaks.append(peak(mag, len(seg) / fs, fs, h, cfg))
            self.next_c = c + cfg.hop_s
        if ts:
            for out, peaks in zip(self.out, found):
                f_raw, snr, inside = (np.array(x) for x in zip(*peaks))
                valid = inside & (f_raw >= self.q.f_min_hz) & (f_raw <= self.q.f_max_hz) & (snr >= self.q.snr_min_db)
                out.extend(Readings(out.harmonic, np.array(ts), f_raw, snr, valid))
        self._trim(edge, half)

    def _trim(self, edge, half):
        keep_from = int(self._idx(self.next_c - half)) - edge - 1
        if keep_from <= 0:
            return
        base = max((a for a in self.anchors if a[0] <= keep_from), key=lambda a: a[0])
        t_cut = base[1] + (keep_from - base[0]) / base[2]
        rest = [(i - keep_from, t, fs) for i, t, fs in self.anchors if i > keep_from]
        self.anchors = [(0, t_cut, base[2])] + rest
        self.buf = self.buf[keep_from:]


class StreamingEstimator(BandsEstimator):
    """Readings at one harmonic: what the keeper runs."""

    def __init__(self, fs, harmonic=60, cfg: EstimatorConfig = DEFAULT_ESTIMATOR,
                 quality: QualityPolicy = DEFAULT_QUALITY, emit_after=-np.inf):
        super().__init__(fs, (harmonic,), cfg, quality, emit_after)

    def take(self):
        return super().take()[0]


def estimate_bands(x, fs, harmonics, t0=0.0, cfg=DEFAULT_ESTIMATOR, quality=DEFAULT_QUALITY):
    """Readings for a whole recording at each of `harmonics`."""
    est = BandsEstimator(fs, harmonics, cfg, quality)
    est.push(x, t0, fs)
    return est.take()


def estimate(x, fs, harmonic=60, t0=0.0, cfg=DEFAULT_ESTIMATOR, quality=DEFAULT_QUALITY):
    """Readings for a whole recording at one harmonic (clip time starts at t0, 0 by default)."""
    return estimate_bands(x, fs, (harmonic,), t0, cfg, quality)[0]
