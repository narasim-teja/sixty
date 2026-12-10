"""Decoding recordings from files (any format ffmpeg reads; audio track of video included)."""
import subprocess

import numpy as np

from .errors import ClipRejected

DECODE_FS = 8000


def _last_line(stderr):
    lines = [x for x in stderr.decode(errors="replace").splitlines() if x.strip()]
    return lines[-1] if lines else "no detail"


def decode(path, fs=DECODE_FS):
    """Mono float samples at `fs`. Raises ClipRejected if the file is not readable media, has no audio
    stream, or its audio is empty or digital silence."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
        capture_output=True)
    if probe.returncode != 0:
        raise ClipRejected("undecodable", _last_line(probe.stderr))
    if not probe.stdout.strip():
        raise ClipRejected("no_audio", "the file has no audio stream")
    dec = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path),
         "-vn", "-ac", "1", "-ar", str(fs), "-f", "f32le", "-"],
        capture_output=True)
    if dec.returncode != 0:
        raise ClipRejected("undecodable", _last_line(dec.stderr))
    x = np.frombuffer(dec.stdout, dtype=np.float32).astype(np.float64)
    if not np.any(x):
        raise ClipRejected("no_audio", "the audio track is empty or silent")
    return x
