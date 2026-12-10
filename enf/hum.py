"""Pre-check: does a recording carry usable mains hum, and in which band?"""
from dataclasses import dataclass

import numpy as np
from scipy import signal

from .config import DEFAULT_ESTIMATOR, DEFAULT_HUM, DEFAULT_QUALITY, HARMONICS, MIN_CLIP_READINGS, NOMINAL_HZ
from .errors import ClipRejected
from .estimator import Readings, estimate


@dataclass
class Band:
    harmonic: int
    snr_db: float          # Welch: peak power near the harmonic vs the 0.5-3 Hz neighbourhood
    smooth_mhz: float      # std of second-to-second change of the raw trace
    offset_mhz: float      # mean of the raw trace minus 60 Hz
    usable: bool
    readings: Readings


@dataclass
class HumReport:
    seconds: float
    bands: list
    best: Band             # usable band with the highest SNR, else the highest-SNR band

    @property
    def ok(self):
        return self.best.usable

    @property
    def usable_seconds(self):
        return float(np.sum(self.best.readings.valid) * DEFAULT_ESTIMATOR.hop_s) if self.ok else 0.0

    def to_json(self):
        return {"usable": self.ok, "harmonic": self.best.harmonic, "snr_db": round(self.best.snr_db, 2),
                "usable_seconds": self.usable_seconds, "clip_seconds": round(self.seconds, 2),
                "bands": [{"harmonic": b.harmonic, "snr_db": round(b.snr_db, 2), "smooth_mhz": round(b.smooth_mhz, 3),
                           "offset_mhz": round(b.offset_mhz, 2), "usable": b.usable} for b in self.bands]}


def band_snr(f, pxx, harmonic, cfg=DEFAULT_ESTIMATOR):
    span = cfg.search_hz * harmonic / NOMINAL_HZ
    peak = pxx[np.abs(f - harmonic) <= span].max()
    side = (np.abs(f - harmonic) >= cfg.noise_near_hz) & (np.abs(f - harmonic) <= cfg.noise_far_hz)
    return float(10 * np.log10((peak + 1e-30) / (np.median(pxx[side]) + 1e-30)))


def precheck(x, fs, est_cfg=DEFAULT_ESTIMATOR, quality=DEFAULT_QUALITY, policy=DEFAULT_HUM):
    """HumReport for samples x at rate fs. Raises ClipRejected (too_short) if the clip yields fewer than
    MIN_CLIP_READINGS readings (every band uses the same windows, so they all yield the same count)."""
    readings = [estimate(x, fs, h, cfg=est_cfg, quality=quality) for h in HARMONICS]
    if len(readings[0].t) < MIN_CLIP_READINGS:
        raise ClipRejected("too_short", f"{len(x) / fs:.1f} s gives {len(readings[0].t)} readings; at least {MIN_CLIP_READINGS} are needed")
    f, pxx = signal.welch(x, fs, nperseg=int(min(len(x), 16 * fs)), nfft=1 << int(np.ceil(np.log2(32 * fs))))
    bands = []
    for h, r in zip(HARMONICS, readings):
        snr = band_snr(f, pxx, h, est_cfg)
        smooth = float(np.std(np.diff(r.f_raw)) * 1000)
        offset = float((np.mean(r.f_raw) - NOMINAL_HZ) * 1000)
        usable = snr >= policy.snr_min_db and smooth <= policy.smooth_max_mhz and abs(offset) <= policy.offset_max_mhz
        bands.append(Band(h, snr, smooth, offset, usable, r))
    usable = [b for b in bands if b.usable]
    best = max(usable or bands, key=lambda b: b.snr_db)
    return HumReport(len(x) / fs, bands, best)
