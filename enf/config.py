"""Single source of truth for the signal layer's parameters.

Every reading, whether from the keeper or from a clip, comes from the same estimator with the same
configuration, so readings are directly comparable second by second.
"""
from dataclasses import dataclass

NOMINAL_HZ = 60.0
HARMONICS = (60, 120, 180, 240)

# Minute records: int16 delta from 60.000 Hz in units of 0.1 mHz; 0x7FFF marks a gap.
READING_UNIT_HZ = 1e-4
GAP = 0x7FFF
INT16_MIN = -32768
MINUTE_RECORD_VERSION = 1
ENF_OUTPUT_VERSION = 3
# Fewest estimator readings a clip must yield: the pre-check's smoothness needs two differences.
MIN_CLIP_READINGS = 3


@dataclass(frozen=True)
class EstimatorConfig:
    win_s: float = 8.0          # analysis window; one reading per hop, centred on whole hops
    hop_s: float = 1.0
    analysis_fs: int = 1000     # decimated rate; covers up to the 240 Hz harmonic
    nfft: int = 1 << 17         # zero padding: ~7.6 mHz bins before parabolic interpolation
    search_hz: float = 0.1      # search +- this around nominal, in fundamental Hz
    noise_near_hz: float = 0.5  # noise floor: median magnitude between these distances
    noise_far_hz: float = 3.0   #   from the harmonic peak
    edge_s: float = 0.05        # resampler settling margin at buffer edges


@dataclass(frozen=True)
class QualityPolicy:
    """When a single reading is trusted. Applied identically to keeper and clip readings, and only to
    readings whose maximum is a peak inside the search band (estimator.peak)."""
    f_min_hz: float = 59.9
    f_max_hz: float = 60.1
    snr_min_db: float = 20.0
    max_clock_offset_ms: int = 1000   # keeper: a minute captured with the clock off by more, or by an
                                      # unknown amount, is not trusted; all its readings are GAP
    max_rate_uncertainty_ppm: float = 5.0   # keeper: the sound card's true rate must be known to this
                                            # (1 sigma; 0.3 mHz at 60 Hz) before its audio is measured
    rate_timing_floor_s: float = 0.001      # keeper: segment start times are not trusted to better
                                            # than this, whatever the fit residuals say


@dataclass(frozen=True)
class HumPolicy:
    """Pre-check: whether a band carries hum worth matching (thresholds from synthetic tests)."""
    snr_min_db: float = 18.0        # Welch band SNR
    smooth_max_mhz: float = 4.0     # std of second-to-second change of the raw trace
    offset_max_mhz: float = 60.0    # |mean - 60 Hz|


@dataclass(frozen=True)
class SearchConfig:
    """`enf search` (search.py). Reported in the output's params."""
    min_valid_fraction: float = 0.8   # clip readings that must line up with reference readings at a start
    level_tol_mhz: float = 5.0        # |mean(clip - keeper)| above this rules a start out: both clocks'
                                      # error + estimator bias
    level_sigma_mhz: float = 2.0      # spread of an honest clip's level (a phone clock off by ~30 ppm):
                                      # weighs the level in the score
    location_s: int = 60              # starts are grouped into locations this long (UTC-aligned); also the
                                      # exclusion zone around a found place
    interval_chi2: float = 3.84       # 95% likelihood-ratio threshold (chi-square, 1 dof) for starts
                                      # consistent with the best
    tail_k: int = 20                  # null locations behind the tail fit
    block_s: int = 86400              # reference seconds scored per FFT block: bounds memory


@dataclass(frozen=True)
class SplicePolicy:
    """Trace-level discontinuity analysis (splice.py). Research-provisional: the thresholds were
    set to separate synthetic joins from pristine clips in tests/test_splice.py and a batch
    over the real clip corpus (`python3 -m research splice --manifest ...`), and are not yet
    product policy. If the analysis reaches the product, these move into the verdict policy
    file (api/verdict-policy.json) like every other number that decides anything."""
    window_s: int = 30              # local window that probes for a different reference time
    hop_s: int = 5
    max_offset_s: int = 3600        # how far from the found start a window may prefer (-1 h .. +1 h)
    min_side_s: int = 20            # a level jump needs at least this many readings on each side
    level_jump_mhz: float = 3.0     # |mean after - mean before| above this suggests a join
    offset_span_s: int = 30         # two sustained clusters this far apart suggests a join
    offset_gain_mhz: float = 1.0    # a window that improves by this much at its preferred time is
                                    #   `confident`; a run away from the found start must be all confident
    min_cluster: int = 4            # windows in one stretch of clip that must prefer a time before it
                                    #   counts (4 windows of 30 s, 5 s apart: at least 45 s of clip)
    cluster_tol_s: int = 15         # ... each within this many seconds of the window before it
    max_run_gap_hops: int = 2       # ... and at most this many hops after it (one window may wander)


DEFAULT_ESTIMATOR = EstimatorConfig()
DEFAULT_QUALITY = QualityPolicy()
DEFAULT_HUM = HumPolicy()
DEFAULT_SEARCH = SearchConfig()
DEFAULT_SPLICE = SplicePolicy()
