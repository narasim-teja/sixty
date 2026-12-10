# Working in this repository

Sixty dates a recording from the mains hum in its audio. Overview and commands: [README.md](README.md);
the signal and statistics: [METHOD.md](METHOD.md).

`docs/` holds the owner's private notes, on their machine only: what to do next (`docs/next.md`), deploying
(`docs/deploy.md`) and the Pi (`docs/keeper.md`). `CLAUDE.local.md` adds private rules. A fresh clone has neither.

- **Keep it simple.** No blockchain, payments, accounts or receipts. Add something only when it is needed.
- **`enf` returns numbers only.** Whether a clip counts as found is decided in `api/`, with the
  thresholds in `api/verdict-policy.json`. Change a threshold only with a calibration run behind it
  (`python -m research calibrate`).
- **Same estimator for keeper and clips.** Every signal parameter lives in `enf/config.py`.
- **The fine-grained keeper log stays private.** Publishing it would let someone forge hum for a past time.
- **`data/`, `docs/` and secrets never enter git.** Never print keys. Tracked files must not link to or cite
  `docs/`, except here: write the reason where it is needed.
- **Root causes, not patches.** No swallowed errors, and no tests edited just to pass.
- **Commits:** conventional commits in logical batches, with no AI co-author trailer.
- **Commit, but don't push** unless asked.
- **Production:** deploying (`deploy/`) needs the owner's go. The Pi's recorder must keep running: after any
  change on the Pi, check recording quality at +10 and +30 minutes.
