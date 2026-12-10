"""``python3 -m research``: the research tooling's command line.

  python3 -m research manifest     what clips we have, and when each was recorded
  python3 -m research calibrate    is p_false honest on real data; are clips placed
  python3 -m research fit          fit the verdict policy's p_false scope-calibration curve
  python3 -m research gridfit      refit the synthetic grid model to the live keeper log
  python3 -m research splice       splice / discontinuity analysis of a clip against the log

Run from the repository root.
"""
import argparse

from . import calibrate, fit, gridfit, manifest, splice


def main():
    ap = argparse.ArgumentParser(
        prog="research", description="Sixty's private research tooling: manifests and calibration.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    manifest.add_args(sub)
    calibrate.add_args(sub)
    fit.add_args(sub)
    gridfit.add_args(sub)
    splice.add_args(sub)
    a = ap.parse_args()
    {"manifest": manifest.run, "calibrate": calibrate.run, "fit": fit.run,
     "gridfit": gridfit.run, "splice": splice.run}[a.cmd](a)


if __name__ == "__main__":
    main()
