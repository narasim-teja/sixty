"""Append-only JSON-lines files that survive power loss (the raw index, the minute store).

Commit protocol: a line is committed once it and its newline are on disk. append() fsyncs before it
returns, so a committed line survives a power cut. Anything after the last newline is an append that
did not finish (a torn line, or the zero bytes a filesystem leaves when it extended the file but lost
the data): it was never committed. Readers stop at the last newline; the file's one writer cuts the
unfinished tail off before it appends. A line before the last newline that does not parse is real
damage, and raises.
"""
import json
import os
from pathlib import Path

_CHUNK = 1 << 16


def append(path, obj):
    """Commit one line: cut any unfinished tail, write, fsync (and fsync the directory for a new
    file, so the file itself survives)."""
    path = Path(path)
    new = not path.exists()
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        end = _committed_end(fd)
        os.ftruncate(fd, end)
        os.lseek(fd, end, os.SEEK_SET)
        os.write(fd, (json.dumps(obj, separators=(",", ":")) + "\n").encode())
        os.fsync(fd)
    finally:
        os.close(fd)
    if new:
        fsync(path.parent)


def read(path):
    """The committed lines of `path`, parsed. Raises ValueError (file:line) on a damaged line."""
    path = Path(path)
    data = path.read_bytes()
    text = data[:data.rfind(b"\n") + 1].decode()
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError as e:
            raise ValueError(f"{path}:{i}: damaged committed line ({e})") from None
    return out


def fsync(path):
    """Flush a file's data, or a directory's entries (a create or rename), to disk."""
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _committed_end(fd):
    """Offset just past the last newline (0 if none), scanning back from the end."""
    pos = os.lseek(fd, 0, os.SEEK_END)
    while pos > 0:
        n = min(_CHUNK, pos)
        pos -= n
        os.lseek(fd, pos, os.SEEK_SET)
        i = os.read(fd, n).rfind(b"\n")
        if i >= 0:
            return pos + i + 1
    return 0
