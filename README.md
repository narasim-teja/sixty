# Sixty

Upload a recording and Sixty tells you when it was made, from the power grid's hum in the audio.

The grid's frequency wanders around 60 Hz by thousandths of a hertz, the same everywhere on the
interconnection and never repeating. A Raspberry Pi (the keeper) logs it every second; a clip's hum is
matched against that log. It covers the US Eastern grid, from December 5, 2026.

| Path | What |
| --- | --- |
| `enf/` | Signal code: capture, frequency readings, the hum check, the search and its statistics |
| `research/` | Clip manifest, calibration, grid-model fitting, splice analysis |
| `api/` | The web API (FastAPI, SQLite); `verdict-policy.json` holds the thresholds for "found" |
| `keeper/` | [The Pi](keeper/README.md): uploading its log to S3 |
| `web/` | The web app (Preact); `PRODUCT.md` and `DESIGN.md` say who it is for and how it looks |
| `deploy/` | [The AWS setup](deploy/README.md) |
| `docs/` | [How it works](docs/method.md), [what's next](docs/next.md), the [roadmap](docs/roadmap.md) and the research notes |
| `data/` | Private recordings and logs, never in git |

## Run it

Needs [uv](https://docs.astral.sh/uv/) and `ffmpeg`.

```sh
uv sync
uv run pytest                                    # about 4 minutes
uv run python -m enf precheck clip.m4a           # does this clip carry usable hum?
uv run python -m enf pack ref.series minutes/*.jsonl
uv run python -m enf search clip.m4a --reference ref.series --from UNIX --to UNIX
uv run python -m research --help
```

## The API

```sh
SIXTY_LOG_DIR=path/to/minutes uv run uvicorn --factory api.app:create
curl --data-binary @clip.m4a localhost:8000/clips          # {"id": ..., "status": "queued"}
curl localhost:8000/clips/ID                               # the answer, once "status" is "done"
```

Add `?from_unix=&to_unix=` to the upload if you know roughly when the recording started. Without it, the
four days before the upload are searched. A clip that isn't found while the log is still behind the
upload is `waiting`, and is checked again when the log catches up. The file is deleted after the check.
Settings are listed in `api/app.py`, limits in `api/limits.py`.

## The web app

```sh
cd web && bun install
bun run dev                                # localhost:5173, using the deployed API
API=http://localhost:8000 bun run dev      # or a local one
bun test && bun run build
```

On a recording host, `uv sync --group capture` adds the sound-card libraries.

The hackathon version, with Hedera receipts and payments, is
[sixty-hz](https://github.com/narasim-teja/sixty-hz).
