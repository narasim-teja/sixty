"""Decoding recordings from files (any format ffmpeg reads; audio track of video included)."""
import subprocess

import numpy as np

from .errors import ClipRejected

DECODE_FS = 8000

# Only real media containers, read from this one file: a playlist format would let an upload make
# ffmpeg open other files or URLs.
FORMATS = "aac,aiff,amr,asf,avi,caf,flac,matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,mp3,mpeg,mpegts,ogg,w64,wav"
INPUT = ["-protocol_whitelist", "file", "-format_whitelist", FORMATS, "-i"]


def _last_line(stderr):
    lines = [x for x in stderr.decode(errors="replace").splitlines() if x.strip()]
    return lines[-1] if lines else "no detail"


def decode(path, fs=DECODE_FS, max_seconds=None):
    """Mono float samples at `fs`. Raises ClipRejected if the file is not readable media, has no audio
    stream, its audio is empty or digital silence, or it runs past max_seconds (no more than that is
    decoded, so a huge file costs no more than a long one)."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", *INPUT, f"file:{path}"],
        capture_output=True)
    if probe.returncode != 0:
        raise ClipRejected("undecodable", _last_line(probe.stderr))
    if not probe.stdout.strip():
        raise ClipRejected("no_audio", "the file has no audio stream")
    limit = [] if max_seconds is None else ["-t", str(max_seconds + 1)]
    dec = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *INPUT, f"file:{path}", *limit,
         "-vn", "-ac", "1", "-ar", str(fs), "-f", "f32le", "-"],
        capture_output=True)
    if dec.returncode != 0:
        raise ClipRejected("undecodable", _last_line(dec.stderr))
    x = np.frombuffer(dec.stdout, dtype=np.float32).astype(np.float64)
    if max_seconds is not None and len(x) > max_seconds * fs:
        raise ClipRejected("too_long", f"the recording is longer than {max_seconds} s")
    if not np.any(x):
        raise ClipRejected("no_audio", "the audio track is empty or silent")
    return x
