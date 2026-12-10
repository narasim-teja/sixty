"""The web API.

  POST /clips        the recording as the request body; ?from_unix=&to_unix= if its start is roughly known
  GET  /clips/{id}   its status and, once done, the answer
  GET  /log          what the log covers, and the limits on a clip
  GET  /healthz

Run: SIXTY_LOG_DIR=... uv run uvicorn --factory api.app:create
"""
import asyncio
import hashlib
import ipaddress
import json
import math
import os
import time
import uuid
from collections import Counter
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from . import limits
from .clips import Clips
from .log import Log, stale
from .verdict import load_policy

ROOT = Path(__file__).resolve().parents[1]
Unix = Annotated[int | None, Query(ge=0, le=10 ** 11)]


def create():
    """The app, configured from the environment:

      SIXTY_LOG_DIR           required: the directory of the keeper's minute files
      SIXTY_DATA_DIR          the database and clips being checked (default data/api)
      SIXTY_WEB_ORIGIN        the web app's origin, for CORS
      SIXTY_CLIENT_IP_HEADER  the header the proxy in front puts the client's address in; unset = no proxy
    """
    env = os.environ
    return build(Log(env["SIXTY_LOG_DIR"]), env.get("SIXTY_DATA_DIR") or ROOT / "data/api",
                 env.get("SIXTY_WEB_ORIGIN"), env.get("SIXTY_CLIENT_IP_HEADER"))


def build(log, data_dir, web_origin=None, ip_header=None, now=time.time):
    clips = Clips(data_dir, log, load_policy(), now)
    gate = Gate(now)

    @asynccontextmanager
    async def lifespan(_):
        clips.start()
        yield
        await asyncio.to_thread(clips.stop)

    app = FastAPI(title="Sixty", lifespan=lifespan, openapi_url=None)      # no public reference pages
    if web_origin:
        app.add_middleware(CORSMiddleware, allow_origins=[web_origin], allow_methods=["GET", "POST"],
                           allow_headers=["content-type"], expose_headers=["retry-after"])

    @app.post("/clips", status_code=202)
    async def upload(request: Request, from_unix: Unix = None, to_unix: Unix = None):
        window = check_window(from_unix, to_unix, now())
        size = declared_size(request)
        if await asyncio.to_thread(log.series) is None:       # it may have to read the log first
            raise HTTPException(503, "the log is not available yet")
        if clips.backlog() >= limits.BACKLOG or clips.stored_bytes() + size > limits.MAX_STORED_BYTES:
            raise HTTPException(503, "too many clips are waiting; try again in a minute", {"retry-after": "60"})
        clip_id = uuid.uuid4().hex
        with gate.enter(client(request, ip_header)):
            path = clips.path(clip_id)
            try:
                sha256 = await receive(request, path, size)
                row = clips.add(clip_id, sha256, size, window)
            except BaseException:
                path.unlink(missing_ok=True)
                raise
        return public(row)

    @app.get("/clips/{clip_id}")
    def read_clip(clip_id: str):
        row = clips.get(clip_id)
        if row is None:
            raise HTTPException(404, "no such clip")
        return public(row)

    @app.get("/log")
    def read_log():
        s = log.series()
        return {"start_unix": s and s.t0, "end_unix": s and s.end, "stale": stale(s, now()),
                "clip": {"min_seconds": limits.MIN_CLIP_S, "max_seconds": limits.MAX_CLIP_S, "max_bytes": limits.MAX_UPLOAD_BYTES},
                "max_search_seconds": limits.MAX_SEARCH_S}

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    return app


def public(row):
    """What anyone with the clip's link sees."""
    r = json.loads(row["result"]) if row["result"] and row["status"] == "done" else None
    out = {"id": row["id"], "status": row["status"], "created_unix": row["created_unix"], "sha256": row["sha256"], "answer": None}
    if r:
        s, found = r["scores"], r["verdict"] == "found"
        out["answer"] = {
            "verdict": r["verdict"], "reason": r["reason"], "detail": r["detail"],
            "start_unix": s["best"]["start_unix"] if found else None,
            "uncertainty_s": s["offset_uncertainty_s"] if found else None,
            "chance_of_coincidence": s["p_false"] if found else None,
            "searched": r["searched"],
            # By name: answers stored before 2026-12-11 also hold the log's readings, which are private.
            "trace": r["trace"] and {k: r["trace"][k] for k in ("start_unix", "clip_mhz")},
            "hum": r["hum"] and {k: r["hum"][k] for k in ("usable", "harmonic", "snr_db", "usable_seconds", "clip_seconds")},
        }
    return out


def check_window(start, end, now):
    if start is None and end is None:
        return None
    if start is None or end is None:
        raise HTTPException(422, "send both from_unix and to_unix, or neither")
    if start > end or start > now:
        raise HTTPException(422, "from_unix must not be after to_unix or in the future")
    return start, end


def declared_size(request):
    """The body's length, checked before any of it is read."""
    try:
        size = int(request.headers["content-length"])
    except (KeyError, ValueError):
        raise HTTPException(411, "send the recording as the request body, with its Content-Length") from None
    if size <= 0:
        raise HTTPException(422, "the recording is empty")
    if size > limits.MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"recordings can be at most {limits.MAX_UPLOAD_BYTES // 2 ** 20} MB")
    return size


async def receive(request, path, size):
    """Write the body to `path`; its SHA-256."""
    digest, got = hashlib.sha256(), 0
    try:
        async with asyncio.timeout(limits.UPLOAD_DEADLINE_S):
            with open(path, "wb") as fh:
                async for chunk in request.stream():
                    got += len(chunk)
                    if got > size:
                        break
                    digest.update(chunk)
                    fh.write(chunk)
    except TimeoutError:
        raise HTTPException(408, "the upload took too long") from None
    if got != size:
        raise HTTPException(400, "the upload does not match its Content-Length")
    return digest.hexdigest()


def client(request, header):
    """The address limits count against: an IPv6 address counts as its /64 network."""
    address = ipaddress.ip_address(request.headers[header].strip() if header else request.client.host)
    if address.version == 6:
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        return str(ipaddress.ip_network((address, 64), strict=False))
    return str(address)


class Gate:
    """Upload limits per address and overall. In memory only, so no address is ever stored."""

    def __init__(self, now):
        self.now = now
        self.started = {}            # address -> times of its uploads in the last hour
        self.uploading = Counter()   # address -> uploads in progress

    @contextmanager
    def enter(self, address):
        now = self.now()
        self.started = {a: kept for a, times in self.started.items() if (kept := [t for t in times if now - t < 3600])}
        recent = self.started.setdefault(address, [])
        if self.uploading[address] >= limits.CLIPS_AT_ONCE:
            raise HTTPException(429, f"at most {limits.CLIPS_AT_ONCE} uploads at a time", {"retry-after": "30"})
        if len(recent) >= limits.UPLOADS_PER_HOUR:
            raise HTTPException(429, f"at most {limits.UPLOADS_PER_HOUR} recordings an hour", {"retry-after": str(math.ceil(recent[0] + 3600 - now))})
        if self.uploading.total() >= limits.UPLOADS_IN_FLIGHT:
            raise HTTPException(503, "too many uploads in progress; try again in a minute", {"retry-after": "60"})
        recent.append(now)
        self.uploading[address] += 1
        try:
            yield
        finally:
            self.uploading[address] -= 1
            if not self.uploading[address]:
                del self.uploading[address]
