"""Plots for people. Nothing in the library depends on this module."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def hum_plot(report, out):
    fig, ax = plt.subplots(1, len(report.bands), figsize=(4 * len(report.bands), 3.2))
    for a, b in zip(ax, report.bands):
        r = b.readings
        a.plot(r.t, (r.f_raw - 60) * 1000, color="0.7", lw=0.8, label="raw")
        a.plot(r.t, (r.f - 60) * 1000, lw=1.2, label="valid")
        a.set_title(f"{b.harmonic} Hz  snr {b.snr_db:.1f} dB  {'USABLE' if b.usable else '-'}")
        a.set_xlabel("s")
        a.set_ylabel("mHz from 60")
    fig.tight_layout()
    fig.savefig(out, dpi=80)
    plt.close(fig)


def search_plot(clip_readings, series, scores, out):
    """The clip's trace over the keeper's at the best start, and at the runner-up."""
    c = np.round(clip_readings.t).astype(int)
    clip = (clip_readings.f - 60) * 1000
    fig, ax = plt.subplots(figsize=(9, 3.5))
    for fit, style in ((scores["best"], "-"), (scores["runner_up"], ":")):
        if fit is not None:
            ref = series.mhz(fit["start_unix"] + int(c[0]), fit["start_unix"] + int(c[-1]) + 1)[c - c[0]]
            ax.plot(c, ref, style, label=f"keeper at {fit['start_unix']} (rms {fit['rms_mhz']:.2f})")
    ax.plot(c, clip, label="clip", alpha=0.8)
    ax.set_xlabel("s into clip")
    ax.set_ylabel("mHz from 60")
    ax.set_title(f"start {scores['best']['start_unix']}  level {scores['best']['level_mhz']:+.2f} mHz  "
                 f"p_false {scores['p_false']}  +-{scores['offset_uncertainty_s']} s  places {scores['places']}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out, dpi=80)
    plt.close(fig)
