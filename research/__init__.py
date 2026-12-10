"""Private research tooling for Sixty: dataset manifests and real-data calibration.

Not part of the shipping signal layer (``enf``). It reads private data under ``data/`` (gitignored) and
nothing in the product imports it.

Run from the repository root::

    python3 -m research manifest             # what clips we have, when each was recorded
    python3 -m research calibrate            # is p_false honest on real data; are clips placed
    python3 -m research fit                  # fit the policy's p_false curve from a report
    python3 -m research gridfit              # refit the synthetic grid model to the live log
    python3 -m research splice               # splice / discontinuity analysis of a clip

See ``docs/roadmap.md`` for what these answer.
"""

__version__ = 1
