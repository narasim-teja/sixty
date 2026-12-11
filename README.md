# Sixty

**Shazam, but for time.** Upload a recording and find out when it was made, from the power grid's hum
hidden in the sound. Try it at [sixty.narasim.me](https://sixty.narasim.me).

[![A cut tree trunk whose rings are the power grid's readings, with a recording as a gold wedge that fits](web/public/card.png)](https://sixty.narasim.me)

We recorded a desk fan for three minutes on an iPhone, then sent the same recording through WhatsApp:

| | What the file says | What Sixty says |
| --- | --- | --- |
| Straight from the phone | 8:25:37 PM | 8:25:38 PM |
| After WhatsApp | 8:34:59 PM | 8:25:38 PM |

## How it works

Mains power in North America is meant to run at 60 Hz. It is always slightly fast or slow, by up to a
few hundredths of a hertz, and it drifts together across the whole grid. Fans, fridges and chargers hum
along with it, and microphones often pick that up.

A Raspberry Pi in Boston measures the US Eastern grid every second and keeps a log, which starts on
December 5, 2026. Sixty pulls the hum out of a recording, tries it against every second of the log, and
gives a time only if it fits in one place and a coincidence is unlikely. Otherwise it says it can't tell.
It never uses the file's name, its date or any other metadata.

Forensic labs have dated recordings this way for two decades. They call it Electric Network Frequency
analysis ([Grigoras, 2005](https://doi.org/10.1558/sll.2005.12.1.63)). [METHOD.md](METHOD.md) has the
signal processing, the statistics, what has been tested so far, and the papers behind it.

## What it can't do

- Find a time without hum. Outdoors there is often none, and none of the iPhone Camera videos we tried
  had enough. Voice Memos next to a running fan works.
- Date anything from another grid, or from before the log began. It covers the eastern US and Canada,
  except Québec and most of Texas.
- Place short recordings reliably. Three minutes or more works best.
- Detect edits or AI. It dates the hum and says nothing about what was said.

## Run it

You need [uv](https://docs.astral.sh/uv/), `ffmpeg` and, for the web app, [Bun](https://bun.sh).

The log is not in this repository: with it, anyone could fake the hum of a past time. Without it you can
still run the web app against the live API, check a recording for hum, and run the tests.

The web app, at `localhost:5173`:

```sh
cd web
bun install
bun run dev
```

The rest, from the top of the repository:

```sh
uv sync
uv run python -m enf precheck recording.m4a      # is there enough hum in it?
uv run pytest                                    # two to four minutes
```

### With a log of your own

Recording one takes a sound card with a wire near a power cord, and two commands left running: one
records the audio, the other turns it into frequency readings.

```sh
uv sync --group capture
uv run python -m enf capture --device NAME       # audio into data/keeper/raw
uv run python -m enf measure --follow            # readings into data/keeper/minutes
```

Then start the API on it, and check a recording:

```sh
SIXTY_LOG_DIR=data/keeper/minutes uv run uvicorn --factory api.app:create

curl --data-binary @recording.m4a localhost:8000/clips      # {"id": ..., "status": "queued"}
curl localhost:8000/clips/ID                                # the answer, once "status" is "done"
```

To use the web app with your own API, start it with `API=http://localhost:8000 bun run dev`.

The API searches the two weeks before the upload. To look elsewhere, add `?from_unix=&to_unix=` with the
earliest and latest the recording could have started. If a recording isn't found and the log hasn't
caught up with the upload yet, its status is `waiting` and it is checked again later. Recordings are
deleted after the check.

[`api/app.py`](api/app.py) lists the settings, [`api/limits.py`](api/limits.py) the limits, and
[`api/verdict-policy.json`](api/verdict-policy.json) the thresholds for giving a time.

## What's where

| Path | What |
| --- | --- |
| `enf/` | The signal code: recording the grid, reading its frequency, finding hum, searching the log |
| `api/` | The web API (FastAPI and SQLite) |
| `web/` | The web app (Preact and three.js). [DESIGN.md](web/DESIGN.md) explains the look |
| `keeper/` | What the Pi runs to upload its log |
| `research/` | Calibration and experiments. Most of it needs private recordings |
| `deploy/` | Scripts that put the API on its server and the web app on Cloudflare |

Before sending a change, run `uv run ruff check` and `uv run pytest`, and in `web/`,
`bun test && bun run build`.

## Licence

[MIT](LICENSE).
