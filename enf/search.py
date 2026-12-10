"""Finding when a clip was recorded in the keeper's log. Numbers only: the verdict is the API's.

Clip readings are centred on whole seconds of clip time; reference readings on whole seconds of UTC.
For a candidate start S (whole UTC second), the clip reading at clip time c is compared with the
reference reading at S + c. For every S in the reference:
  level   mean(clip - reference) in mHz. Absolute agreement: a phone's clock error shifts it by only
          ~1-2 mHz, so a large level means the wrong time even when the shapes agree.
  ms      mean square of the residual after removing the level (mHz^2).
  score   ln(ms) + level^2 / (n_eff * level_sigma^2): the negative log-likelihood per independent
          reading, up to a constant, of the residuals and of the level (an honest clip's level is
          ~N(0, level_sigma)). Lower is better.
A start is usable when at least min_valid_fraction of the clip's readings line up with readings, and
in tolerance when |level| <= level_tol_mhz. All of it is computed exactly for every start with FFT
cross-correlations (six per block of reference), not by sampling or indexing: a day of reference
costs ~20 ms.

The best start is the lowest score in the domain [domain_from, domain_to] among starts in tolerance
(or, if none is, among all usable starts, flagged level_in_tolerance false). Starts the likelihood-
ratio test cannot tell from it (n_eff * (score - best) <= interval_chi2) are consistent; runs of them
closer than location_s are one place. More than one place means the hum fits separate times equally
well.

How likely is a fit this good by chance? Starts are grouped into UTC-aligned locations of location_s
seconds (about one independent trial each). The null pool is every location of the whole reference
outside the consistent places (+- location_s): where the clip was not recorded. Each null location
contributes its best in-tolerance score. Below u, the (tail_k + 1)-th lowest of those, the scores are
fitted by an exponential tail (the lower tail of ln of a chi-square-like residual is exponential), so
  F(s) = (tail_k / M) * exp(-alpha * (u - s))        M: null locations with a usable start
is the chance that one location scores s or better, and
  p_false = domain_locations * F(best score)
bounds the chance that a clip recorded at none of the domain's locations fits one of them this well
(a union bound over every place searched: the look-elsewhere effect, exactly). It grows linearly with
the length searched and falls exponentially with the clip's length.
"""
from dataclasses import dataclass

import numpy as np

from .config import DEFAULT_ESTIMATOR, DEFAULT_SEARCH, NOMINAL_HZ, SearchConfig

MS_FLOOR_MHZ2 = 1e-4     # below the 0.1 mHz quantization: keeps ln(ms) finite


def clip_vector(readings):
    """Clip readings -> (clip time of the first reading, per-second mHz vector, NaN where invalid)."""
    c = np.round(readings.t).astype(int)
    vec = np.full(c[-1] - c[0] + 1, np.nan)
    vec[c - c[0]] = (readings.f - NOMINAL_HZ) * 1000
    return int(c[0]), vec


def contiguous_runs(idx):
    """Sorted integers -> [(first, last), ...] of consecutive runs."""
    if len(idx) == 0:
        return []
    breaks = np.where(np.diff(idx) > 1)[0]
    return list(zip(np.r_[idx[0], idx[breaks + 1]], np.r_[idx[breaks], idx[-1]]))


@dataclass
class Fit:
    start_unix: int
    rms_mhz: float
    level_mhz: float
    score: float
    r: float | None
    valid_fraction: float

    def to_json(self):
        return {"start_unix": self.start_unix, "rms_mhz": self.rms_mhz, "level_mhz": self.level_mhz, "score": self.score}


class Scorer:
    """Scores one clip against reference segments. `score` is exact for every alignment of a segment
    (FFT cross-correlation); `fit` is the same quantities at one alignment, computed directly."""

    def __init__(self, clip_mhz, n_eff, cfg):
        self.have = ~np.isnan(clip_mhz)
        self.clip = clip_mhz
        self.c = np.where(self.have, clip_mhz, 0.0)
        self.n = len(clip_mhz)
        self.n_valid = int(self.have.sum())
        self.n_eff = n_eff
        self.cfg = cfg
        self._spectra = {}

    def _clip_spectra(self, size):
        if size not in self._spectra:
            f = lambda a: np.conj(np.fft.rfft(a, size))
            self._spectra[size] = (f(self.have.astype(float)), f(self.c), f(self.c * self.c))
        return self._spectra[size]

    def score_of(self, level, ms):
        return np.log(np.maximum(ms, MS_FLOOR_MHZ2)) + level ** 2 / (self.n_eff * self.cfg.level_sigma_mhz ** 2)

    def score(self, seg):
        """seg: reference mHz (NaN = no reading), at least as long as the clip. Returns (count, level,
        ms) for its len(seg) - n + 1 alignments; level and ms are NaN where count is 0."""
        k = len(seg) - self.n + 1
        size = 1 << (len(seg) - 1).bit_length()
        mr = ~np.isnan(seg)
        r = np.where(mr, seg, 0.0)
        c1, cc, ccc = self._clip_spectra(size)
        r1, rr, rrr = (np.fft.rfft(a, size) for a in (mr.astype(float), r, r * r))
        co = lambda a, b: np.fft.irfft(a * b, size)[:k]
        cnt = np.rint(co(r1, c1))
        with np.errstate(invalid="ignore", divide="ignore"):
            level = (co(r1, cc) - co(rr, c1)) / cnt
            ms = (co(r1, ccc) - 2 * co(rr, cc) + co(rrr, c1)) / cnt - level ** 2
        return cnt, level, ms

    def fit(self, start_unix, ref):
        """The fit at one start; ref: the reference mHz over the clip's span at that start."""
        m = self.have & ~np.isnan(ref)
        d = self.clip[m] - ref[m]
        level = float(d.mean())
        ms = float(np.mean((d - level) ** 2))
        a, b = self.clip[m] - self.clip[m].mean(), ref[m] - ref[m].mean()
        den = np.sqrt((a ** 2).sum() * (b ** 2).sum())
        return Fit(start_unix=int(start_unix), rms_mhz=float(np.sqrt(ms)), level_mhz=level,
                   score=float(self.score_of(level, ms)), r=float((a * b).sum() / den) if den > 0 else None,
                   valid_fraction=float(m.sum() / self.n_valid))


@dataclass
class Scan:
    """What one pass over the whole reference keeps: per location (UTC-aligned, location_s long) its
    best in-tolerance and best usable score and where, whether it has a usable start, and whether it
    has a usable start in the domain; plus, per pool, the domain's best and the near-best starts."""
    loc_base: int
    ok: np.ndarray
    ok_at: np.ndarray
    any: np.ndarray
    any_at: np.ndarray
    usable: np.ndarray
    in_domain: np.ndarray
    best: dict
    near: dict


def scan(scorer, series, c0, domain_from, domain_to, cfg):
    """One pass over every start of the reference, a block of cfg.block_s starts at a time."""
    ls, bs = cfg.location_s, cfg.block_s
    if bs % ls:
        raise ValueError("block_s must be a multiple of location_s")
    n = scorer.n
    s_first, s_last = series.t0 - c0, series.end - n - c0      # the clip lies wholly inside the series
    if s_last < s_first:
        return None
    loc_base = s_first // ls
    nloc = s_last // ls - loc_base + 1
    out = Scan(loc_base, np.full(nloc, np.inf), np.zeros(nloc, np.int64), np.full(nloc, np.inf),
               np.zeros(nloc, np.int64), np.zeros(nloc, bool), np.zeros(nloc, bool),
               {"ok": (np.inf, None), "any": (np.inf, None)}, {"ok": [], "any": []})
    need = cfg.min_valid_fraction * scorer.n_valid
    slack = cfg.interval_chi2 / scorer.n_eff
    per = bs // ls
    for b0 in range(s_first // bs * bs, s_last + 1, bs):          # blocks aligned to UTC multiples of block_s
        a, b = max(b0, s_first), min(b0 + bs, s_last + 1)
        cnt, level, ms = scorer.score(series.mhz(a + c0, b + c0 + n - 1))
        usable = (cnt > 0) & (cnt >= need)
        y_any = np.where(usable, scorer.score_of(np.nan_to_num(level), np.nan_to_num(ms)), np.inf)
        y_ok = np.where(usable & (np.abs(np.nan_to_num(level, nan=np.inf)) <= cfg.level_tol_mhz), y_any, np.inf)
        starts = np.arange(a, b)
        dom = (starts >= domain_from) & (starts <= domain_to)

        def per_location(v, fill):
            full = np.full(bs, fill, dtype=v.dtype)
            full[a - b0:b - b0] = v          # noqa: B023 (only called within this block)
            return full.reshape(per, ls)
        locs = b0 // ls - loc_base + np.arange(per)
        keep = (locs >= 0) & (locs < nloc)
        for pool, y in (("ok", y_ok), ("any", y_any)):
            grid = per_location(y, np.inf)
            arg = grid.argmin(axis=1)
            getattr(out, pool)[locs[keep]] = grid[np.arange(per), arg][keep]
            getattr(out, f"{pool}_at")[locs[keep]] = (b0 + np.arange(per) * ls + arg)[keep]
            yd = np.where(dom, y, np.inf)
            i = int(np.argmin(yd))
            if yd[i] < out.best[pool][0]:
                out.best[pool] = (float(yd[i]), int(starts[i]))
            close = np.flatnonzero(yd <= out.best[pool][0] + slack)
            if len(close):
                out.near[pool].append((starts[close], yd[close]))
        out.usable[locs[keep]] = per_location(usable, False).any(axis=1)[keep]
        out.in_domain[locs[keep]] = per_location(usable & dom, False).any(axis=1)[keep]
    return out


def null_tail(scores, locations, k):
    """Exponential fit to the lower tail of null location scores. Returns (u, alpha, F) with F(s) the
    fitted chance that one of `locations` null locations scores s or lower; (None, None, None) if
    there are too few scores to fit."""
    s = np.sort(scores)
    if len(s) < k + 1 or locations == 0:
        return None, None, None
    u = float(s[k])
    spread = float(np.sum(u - s[:k]))
    if spread <= 0:
        return u, None, None
    alpha = k / spread

    def f(x):
        if x < u:
            return (k / locations) * float(np.exp(-alpha * (u - x)))
        return float(np.sum(s <= x)) / locations
    return u, alpha, f


def search(clip_readings, series, domain_from, domain_to, cfg: SearchConfig = DEFAULT_SEARCH, est_cfg=DEFAULT_ESTIMATOR):
    """clip_readings: estimator Readings in clip time. series: the reference (series.Series).
    [domain_from, domain_to]: UTC bounds on the clip's first-sample time. Returns the
    scores as a dict, or None if no start in the domain is usable."""
    c0, clip = clip_vector(clip_readings)
    n_valid = int(np.sum(~np.isnan(clip)))
    if n_valid == 0:
        return None
    n_eff = n_valid * est_cfg.hop_s / est_cfg.win_s
    scorer = Scorer(clip, n_eff, cfg)
    sc = scan(scorer, series, c0, domain_from, domain_to, cfg)
    if sc is None or sc.best["any"][1] is None:
        return None
    in_tol = sc.best["ok"][1] is not None
    pool = "ok" if in_tol else "any"
    ref_at = lambda s: series.mhz(s + c0, s + c0 + scorer.n)
    best = scorer.fit(sc.best[pool][1], ref_at(sc.best[pool][1]))

    starts = np.concatenate([x for x, _ in sc.near[pool]])
    ys = np.concatenate([y for _, y in sc.near[pool]])
    consistent = np.unique(np.r_[starts[n_eff * (ys - best.score) <= cfg.interval_chi2], best.start_unix])
    runs = [(int(a), int(b)) for a, b in contiguous_runs(consistent)]
    places = 1 + sum(1 for (_, hi), (lo, _) in zip(runs, runs[1:]) if lo - hi > cfg.location_s)
    s_lo, s_hi = runs[0][0], runs[-1][1]

    ls = cfg.location_s
    loc_start = (sc.loc_base + np.arange(len(sc.usable))) * ls
    excluded = np.zeros(len(sc.usable), bool)
    for lo, hi in runs:
        excluded |= (loc_start <= hi + ls) & (loc_start + ls > lo - ls)
    null = sc.usable & ~excluded
    locations = int(null.sum())
    null_scores = sc.ok[null & np.isfinite(sc.ok)]
    u, alpha, f = null_tail(null_scores, locations, cfg.tail_k)
    domain_locations = int(sc.in_domain.sum())
    p_false = None if f is None else min(1.0, domain_locations * f(best.score))

    rival = np.where(null, sc.ok if in_tol else sc.any, np.inf)
    runner = None
    if np.isfinite(rival).any():
        j = int(np.argmin(rival))
        at = int((sc.ok_at if in_tol else sc.any_at)[j])
        runner = scorer.fit(at, ref_at(at)).to_json()

    first_t, last_t = s_lo + c0, s_hi + c0 + scorer.n - 1
    touched = np.arange(first_t // 60 * 60, last_t // 60 * 60 + 60, 60)
    minutes = [int(m) for m in touched if np.any(~np.isnan(series.mhz(int(m), int(m) + 60)))]
    return {
        "best": best.to_json(),
        "consistent_starts_unix": [[a, b] for a, b in runs],
        "places": places,
        "start_interval_unix": [s_lo, s_hi],
        "offset_uncertainty_s": max(best.start_unix - s_lo, s_hi - best.start_unix),
        "level_in_tolerance": in_tol,
        "r": best.r,
        "n_eff": round(n_eff, 1),
        "valid_fraction": best.valid_fraction,
        "runner_up": runner,
        "null": {"locations": locations, "in_tolerance": int(len(null_scores)), "threshold": u, "alpha": alpha},
        "domain_locations": domain_locations,
        "p_false": p_false,
        "readings_span_s": int(scorer.n),
        "minutes_used_unix": minutes,
    }
