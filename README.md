# Sixty

Upload a recording and Sixty tells you when it was made, from the power grid's hum in the audio.

The grid's frequency wanders around 60 Hz by thousandths of a hertz, the same everywhere on the
interconnection and never repeating. A Raspberry Pi (the keeper) logs it every second; a clip's hum is
matched against that log. It covers the US Eastern grid, from December 5, 2026.

| Path | What |
| --- | --- |
| `enf/` | Signal code: capture, frequency readings, the hum check, the search and its statistics |
| `research/` | Clip manifest, calibration, grid-model fitting, splice analysis |
| `api/` | The web service (not built yet); `verdict-policy.json` holds the thresholds for "found" |
| `docs/` | [How it works](docs/method.md), the [roadmap](docs/roadmap.md) and the research notes |
| `data/` | Private recordings and logs, never in git |

## Run it

Needs [uv](https://docs.astral.sh/uv/) and `ffmpeg`.

```sh
uv sync
uv run pytest                                    # about 3 minutes
uv run python -m enf precheck clip.m4a           # does this clip carry usable hum?
uv run python -m enf pack ref.series minutes/*.jsonl
uv run python -m enf search clip.m4a --reference ref.series --from UNIX --to UNIX
uv run python -m research --help
```

On a recording host, `uv sync --group capture` adds the sound-card libraries.

The hackathon version, with Hedera receipts and payments, is
[sixty-hz](https://github.com/narasim-teja/sixty-hz).
