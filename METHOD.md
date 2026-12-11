# How Sixty works, in depth

The signal, the search, the statistics and the limits, with references.

## The keeper

A Raspberry Pi 5 records a wall socket's hum through a USB sound card, with an aux cable taped to a
power cord as an antenna (about 65 dB of signal over noise). Every sample is timed by its USB frame,
and the card's true rate is measured continuously, so a reading's time is known to the millisecond and
its frequency to well under a millihertz.

- **Readings:** the grid frequency once a second, from an 8 s window, stored as int16 in 0.1 mHz from
  60 Hz ([`enf/estimator.py`](enf/estimator.py)). The same estimator, with the same
  settings, reads every clip, so keeper and clip readings compare second by second.

## The search

Sixty extracts the clip's hum at whichever harmonic (60, 120, 180, 240 Hz) is clearest, one reading a
second, and scores it against every second of the keeper's log. For a candidate start, with the clip's
trace `c` and the keeper's `r` over the same seconds:

- **level** = mean(c − r). A phone's clock error shifts it by a couple of mHz at most, so a large level
  means the wrong time even when the shapes agree.
- **rms** = the residual after removing the level.
- **score** = `ln(rms²) + level² / (n_eff · σ_L²)`, with σ_L = 2 mHz and n_eff the number of
  independent readings (one per 8 s window): the negative log-likelihood of the residuals and of the
  level, up to a constant. Lower is better.

All of it is computed exactly for every start with FFT cross-correlation (six correlations per block of
log, masked for missing readings, after Padfield 2012), in one-day blocks: about 20 ms per day of log,
so a year costs seconds. No index or fingerprint is involved.

Starts that a likelihood-ratio test cannot tell from the best (χ², 95%) form the consistent set. If they
fall in more than one place, the hum fits separate times equally well and the answer is "not found".

## How sure

Searching a whole log means looking in hundreds of places, and any clip fits some place a little: the
look-elsewhere effect (Gross and Vitells 2010). A test that compares the best fit with a handful of
decoys stops working when the decoys are the search space itself.

So Sixty measures the chance of coincidence from the clip's own fit against the whole log:

1. **Null pool:** every 60 s location of the log outside the found place: where the clip was not
   recorded. Each contributes its best in-tolerance score.
2. **Tail fit:** below the 21st-lowest null score, the scores are fitted with an exponential tail
   (Hill 1975, 20 points). The lower tail of a log chi-square-like residual is exponential, so the fit
   extrapolates past the lowest null score.
3. **`p_false` = places searched × fitted probability of a score this good at one place.** A union
   bound over every place looked at: it grows linearly with the log and falls exponentially with
   clip length. The union bound errs high; the tail fit, extrapolated past the lowest null scores,
   can err low, and on real data it did for one-minute clips searched over days (Measured, below).
   So a clip needs 110 s (100 clean seconds of hum) and a search without a time window covers the
   two weeks before the upload, the widest it has been checked over. Nothing about the file itself,
   such as its date, says where to look.

Sixty says **found** only when `p_false` ≤ 0.001, the fit is in one place, its residual is at most
3 mHz, the clip has enough clean readings, and the log has at least 200 minutes to fit the tail on. The
thresholds live in one file ([`api/verdict-policy.json`](api/verdict-policy.json)).

### Measured

| Test | Result |
| --- | --- |
| Calibration: clips cut from one half of the real keeper log (9.7 h), searched in the other half, 800 per length, 60–300 s | P(`p_false` ≤ x) ≤ x at x = 0.1, 0.01, 0.001: the number errs on the safe side |
| Calibration on the live log: 2–5 min clips of a keeper's own audio searched where they were not recorded, in single days and in all 5.7 days at once (4,258 searches, 257 recordings) | P(`p_false` ≤ x) ≤ x at all three; none called found (≤ 0.07% at 95%). One-minute clips over a day were optimistic (6.5% at x = 0.001) and are no longer accepted |
| The same for phone recordings (155 searches, 9 recordings so far) | none called found, but `p_false` read 2–3× optimistic at x = 0.1 and 0.01: too few recordings to settle, and more are being collected. Here the one-place and residual gates, not `p_false` alone, keep the verdict safe |
| Real hum taken from the live log, with a phone's noise added, searched in the rest of the log (17,910 searches of 110 to 300 s) | `p_false` ≤ 0.001 in 0.09%; 4 called found (0.02%) |
| Two weeks of log, simulated with the real grid's statistics: noisy clips of 110, 180 and 300 s that were not recorded in it (9,000 searches) | `p_false` ≤ 0.001 in 0.1%, as it should be; 2 called found (0.02%). Slightly optimistic at 0.01 (1.3%) |
| Clips that were recorded in those two weeks (300 per length) | found: 25% at 110 s, 87% at 180 s, 100% at 300 s |
| Placement: clips of the real log searched where they belong | every one at its true second |
| Power, median `p_false` in 10 h of log | 2 min: ~1e-3 · 3 min: ~1e-5 · 5 min: ~1e-7 |
| A real iPhone Voice Memo, 3 min, near a desk fan | found at its true second ± 1 s, `p_false` 2e-6; identical through WhatsApp |
| Real clips from before the log began | none placed |

The real-log runs need the private recordings and keeper log under `data/`. The synthetic version of the calibration runs in the test suite:
`tests/test_enf.py::test_p_false_is_calibrated_for_clips_not_in_the_log`.

Each tenfold longer log asks for roughly another minute of clip: the cost of looking in ten times as
many places. A short clip can be given a narrower search window instead.

## Limits

- **It needs hum.** Outdoors, or on battery far from anything plugged in, there is none; the hum
  check says so. None of the iPhone Camera-app videos tried so far had usable hum (2 to 4 dB, against
  about 20 to 30 in a recording that can be dated). Voice Memos keeps it.
- **One grid, one keeper.** The Eastern Interconnection only (the US east of the Rockies apart from
  most of Texas, and central and eastern Canada apart from Québec), from the moment the keeper started:
  Sat, Dec 5, 2026, 07:09 UTC, with USB-frame timing since 14:39 UTC that day. The
  West, ERCOT and Québec run separate grids with their own hum.
- **Anyone can record the grid.** Someone who logged it in advance could fake hum for a past time.
- **Not a deepfake detector.** It dates the hum; it does not judge the content.

## References

- C. Grigoras, "Digital audio recording analysis: the Electric Network Frequency (ENF) Criterion",
  *International Journal of Speech, Language and the Law* 12(1), 63–76, 2005.
  [doi:10.1558/sll.2005.12.1.63](https://doi.org/10.1558/sll.2005.12.1.63)
- C. Grigoras, "Applications of ENF criterion in forensic audio, video, computer and telecommunication
  analysis", *Forensic Science International* 167(2–3), 136–145, 2007.
- M. Huijbregtse, Z. Geradts, "Using the ENF criterion for determining the time of recording of short
  digital audio recordings", *Computational Forensics (IWCF 2009)*, Springer LNCS 5718, 2009.
  [doi:10.1007/978-3-642-03521-0_11](https://doi.org/10.1007/978-3-642-03521-0_11)
- R. Garg, A. L. Varna, A. Hajj-Ahmad, M. Wu, "'Seeing' ENF: power-signature-based timestamp for
  digital multimedia via optical sensing and signal processing", *IEEE Transactions on Information
  Forensics and Security* 8(9), 1417–1432, 2013.
  [doi:10.1109/TIFS.2013.2272217](https://doi.org/10.1109/TIFS.2013.2272217)
- E. Gross, O. Vitells, "Trial factors for the look elsewhere effect in high energy physics",
  *European Physical Journal C* 70, 525–530, 2010.
  [doi:10.1140/epjc/s10052-010-1470-8](https://doi.org/10.1140/epjc/s10052-010-1470-8)
- B. M. Hill, "A simple general approach to inference about the tail of a distribution", *Annals of
  Statistics* 3(5), 1163–1174, 1975. [doi:10.1214/aos/1176343247](https://doi.org/10.1214/aos/1176343247)
- D. Padfield, "Masked object registration in the Fourier domain", *IEEE Transactions on Image
  Processing* 21(5), 2012. [doi:10.1109/TIP.2011.2181402](https://doi.org/10.1109/TIP.2011.2181402)
- Overview: [Electrical network frequency analysis](https://en.wikipedia.org/wiki/Electrical_network_frequency_analysis) (Wikipedia).
