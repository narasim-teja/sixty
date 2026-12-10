"""Gap-free sound card capture into the raw store.

Two sources, one loop (consume):
  portaudio  PortAudio (CoreAudio on macOS, ALSA elsewhere), for cards whose own sample clock is
             steady. Stored samples are timed by that clock (timebase.SampleTimebase).
  usb        a userspace USB isochronous reader (capture_usb.py), for cards whose sample clock hunts
             around the host's USB timing (PCM2902s on a Pi 5). Every packet reports the samples the
             card made in one USB frame, so samples are timed by the host's frame clock
             (timebase.UsbFrameTimebase).

ffmpeg's macOS AVFoundation input was measured dropping ~18% of samples in 10-20 ms gaps, which
smears the 60 Hz line; PortAudio delivered every sample. Lost samples (an input overflow, a bad or
missing USB packet) end the current run in the raw store, so nothing downstream ever treats a gap as
continuous audio. A stream that stops delivering (the card was unplugged: PortAudio raises nothing)
is a failure: capture commits what it has and exits nonzero, and its supervisor starts it again on
whatever card is there.
"""
import queue
import signal as sig
import time
from dataclasses import dataclass

import numpy as np
from scipy import signal

from . import clock
from .rawstore import RawWriter
from .timebase import SampleTimebase, UsbFrameTimebase

IN_FS, OUT_FS = 48000, 8000
STALL_S = 5.0   # no audio block for this long means the stream is dead (blocks arrive every few ms)


class StreamStalled(RuntimeError):
    pass


@dataclass
class Block:
    """One delivery from a source: x source samples (float, IN_FS), counts source samples per USB
    frame (frame-clocked sources; None otherwise), t_arrive wall time of the delivery, lost whether
    samples were lost before it."""
    x: np.ndarray
    counts: np.ndarray | None
    t_arrive: float
    lost: bool


def pick_input(name=None):
    import sounddevice as sd   # the capture host's dependency only (PortAudio)
    inputs = [d["name"] for d in sd.query_devices() if d["max_input_channels"] > 0]
    want = (name or "usb").lower()
    match = [n for n in inputs if want in n.lower()]
    if not match:
        raise SystemExit(f"no input matching {want!r}; inputs: {', '.join(inputs)}")
    return match[0]


class Decimator:
    """Streaming FIR low-pass + downsample, continuous across blocks."""

    def __init__(self, fs_in, fs_out):
        self.k = fs_in // fs_out
        self.h = signal.firwin(241, 0.41 * fs_out, fs=fs_in)
        self.reset()

    def reset(self):
        self.zi = np.zeros(len(self.h) - 1)
        self.phase = 0       # offset of the next kept sample within the next block
        self.delay = (len(self.h) - 1) / 2   # FIR group delay, input samples

    def __call__(self, x):
        y, self.zi = signal.lfilter(self.h, 1.0, x, zi=self.zi)
        out, first = y[self.phase::self.k], self.phase
        self.phase = (self.phase - len(x)) % self.k
        return out, first


def run(device=None, out_dir="data/keeper/raw", log=print, source="portaudio"):
    stop = []
    for s in (sig.SIGINT, sig.SIGTERM):
        sig.signal(s, lambda *_: stop.append(True))
    dec = Decimator(IN_FS, OUT_FS)
    if source == "usb":
        from .capture_usb import UsbFrameSource
        src = UsbFrameSource(device, IN_FS)
        timebase = UsbFrameTimebase(IN_FS, OUT_FS, dec.delay)
        stamp = frame_stamp
    else:
        src = PortAudioSource(device)
        timebase = SampleTimebase(OUT_FS)
        stamp = src.stamp
    writer = RawWriter(out_dir, OUT_FS, src.name, clock.offset_ms, timebase)
    log(f"capturing {src.name!r} ({source}) at {IN_FS} Hz into {out_dir} ({OUT_FS} Hz FLAC, 1-minute segments)")
    try:
        with src as blocks:
            consume(blocks, writer, dec, stamp, stop, log)
    finally:
        writer.close()   # commit the audio received so far, whether stopped or failed
    log("stopped")


class PortAudioSource:
    """Cards with a steady sample clock, through PortAudio."""

    def __init__(self, device=None):
        self.name = pick_input(device)

    def __enter__(self):
        import sounddevice as sd
        self.blocks = queue.Queue()

        def callback(indata, frames, tinfo, status):
            self.blocks.put(Block(indata[:, 0].astype(np.float64) / 32768.0, None, time.time(),
                                  bool(status.input_overflow)))

        self.stream = sd.InputStream(device=self.name, samplerate=IN_FS, channels=1, dtype="int16",
                                     callback=callback)
        self.stream.start()
        return self.blocks

    def __exit__(self, *exc):
        self.stream.close()

    def stamp(self, block, writer, dec, first):
        """(tick, wall time) of the block's first kept sample: arrival minus latency and block length,
        plus the kept sample's position, minus the filter's group delay."""
        return writer.next_tick, (block.t_arrive - self.stream.latency - len(block.x) / IN_FS
                                  + (first - dec.delay) / IN_FS)


def frame_stamp(block, writer, dec, first):
    """(tick, wall time) at the end of the block's last USB frame: the delivery's completion."""
    return writer.timebase.frames, block.t_arrive


def consume(blocks, writer, dec, stamp, stop, log, stall_s=STALL_S, now=time.monotonic):
    """Feed Blocks from `blocks` to `writer` until `stop` is set. Raises StreamStalled when no block
    arrives for `stall_s`."""
    last = now()
    while not stop:
        try:
            b = blocks.get(timeout=1)
        except queue.Empty:
            if now() - last > stall_s:
                raise StreamStalled(f"no audio for {stall_s:.0f} s: the input stream stopped (card unplugged?)") from None
            continue
        last = now()
        deliver(b, writer, dec, stamp, log)


def deliver(b, writer, dec, stamp, log=print):
    """One Block into the raw store: a loss starts a new run; frame counts reach the timebase before
    the samples they place; kept samples go in with the source's (tick, wall time) stamp."""
    if b.lost:
        log("samples lost: starting a new run")
        writer.break_stream()
        dec.reset()
    writer.feed(b.counts)
    y, first = dec(b.x)
    if len(y):
        writer.append(y, stamp(b, writer, dec, first))
