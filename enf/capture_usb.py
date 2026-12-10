"""Userspace USB isochronous capture: every packet is one USB frame of audio (docs/keeper-timing.md,
"Keeper timing: every sample timed by its USB frame").

Cards like the PCM2902 make their samples on a clock that hunts around the host's USB timing; each
isochronous packet says how many samples the card made in that 1 ms frame. Reading the endpoint
directly (libusb) keeps those per-frame counts together with the audio they describe, so alignment
is exact by construction. ALSA's PCM interface discards packet boundaries; that is why capture does
not go through it for these cards.

The reader claims only the capture streaming interface. The control interface (mixer: capture
switch, volume, AGC) stays with the kernel's snd-usb-audio, so its settings are set and stored with
amixer/alsactl (keeper/pi-setup.sh).

Losses become run breaks (Block.lost), never silent gaps: a transfer or packet that did not complete,
a packet that is not a whole number of samples, or a completion that finds no other transfer queued.
In that last case this transfer's frames are complete, but the host may skip frames before the next
one is queued, so the next block starts a new run.
"""
import queue
import threading
import time

import numpy as np

from .capture import Block

AUDIO, STREAMING = 1, 2
CS_INTERFACE, FORMAT_TYPE, FORMAT_TYPE_I = 0x24, 0x02, 1
SET_CUR, SAMPLING_FREQ_CONTROL = 0x01, 0x01
CLASS_ENDPOINT_OUT = 0x22            # bmRequestType: class request to an endpoint, host to device
ISO, ENDPOINT_IN = 1, 0x80
TRANSFERS, PACKETS = 16, 10          # 160 ms queued: a stalled consumer never starves the host
SAMPLE_BYTES = 2                     # mono S16


def format_type_i(descriptors):
    """(channels, subframe bytes, bits, rates) from an alternate setting's class-specific
    descriptors (each one a bytes-like), or None if none is a Format Type I descriptor."""
    for d in map(bytes, descriptors):
        if len(d) >= 8 and d[1] == CS_INTERFACE and d[2] == FORMAT_TYPE and d[3] == FORMAT_TYPE_I:
            channels, subframe, bits, nrates = d[4], d[5], d[6], d[7]
            rates = [int.from_bytes(d[8 + 3 * k:11 + 3 * k], "little") for k in range(nrates)]
            return channels, subframe, bits, rates
    return None


def find_capture(devices, rate, want=None):
    """(device, interface, alt, endpoint, max packet) of the first USB audio capture stream that is
    mono 16-bit at `rate`. want: optional "vvvv:pppp" to pick one device."""
    for dev in devices:
        ident = f"{dev.getVendorID():04x}:{dev.getProductID():04x}"
        if want and want.lower() != ident:
            continue
        for setting in dev.iterSettings():
            if (setting.getClass(), setting.getSubClass()) != (AUDIO, STREAMING):
                continue
            fmt = format_type_i(setting.getExtra())
            if not fmt or fmt[:3] != (1, SAMPLE_BYTES, 16) or rate not in fmt[3]:
                continue
            for ep in setting.iterEndpoints():
                addr = ep.getAddress()
                if addr & ENDPOINT_IN and ep.getAttributes() & 0x3 == ISO:
                    return dev, setting.getNumber(), setting.getAlternateSetting(), addr, ep.getMaxPacketSize()
    raise SystemExit(f"no USB audio capture stream (mono, 16-bit, {rate} Hz)"
                     + (f" on {want}" if want else ""))


def to_block(packets, t_arrive, lost, completed):
    """A Block from one transfer's packets [(status, bytes)]: samples as float, counts per frame.
    lost is set if this transfer's own packets show a loss, or the caller saw one before it."""
    counts, chunks = [], []
    for status, buf in packets:
        if status != completed or len(buf) % SAMPLE_BYTES:
            lost = True
            counts, chunks = [], []      # nothing before a bad packet in this transfer is placed
            continue
        counts.append(len(buf) // SAMPLE_BYTES)
        chunks.append(bytes(buf))
    x = np.frombuffer(b"".join(chunks), "<i2").astype(np.float64) / 32768.0
    return Block(x, np.array(counts, np.uint8), t_arrive, lost)


class UsbFrameSource:
    """Context manager yielding a queue of Blocks, one per completed transfer of PACKETS frames."""

    def __init__(self, device=None, rate=48000):
        import usb1
        self.usb1, self.want, self.rate = usb1, device, rate
        self.ctx = usb1.USBContext()
        self.dev, self.iface, self.alt, self.ep, self.maxp = find_capture(
            self.ctx.getDeviceIterator(skip_on_error=True), rate, device)
        product = (self.dev.getProduct() or "USB audio").rstrip("\x00 ")   # descriptors pad with NULs
        self.name = f"{product} (usb {self.dev.getVendorID():04x}:{self.dev.getProductID():04x})"

    def __enter__(self):
        usb1 = self.usb1
        self.blocks = queue.Queue()
        self.h = self.dev.open()
        if self.h.kernelDriverActive(self.iface):
            self.h.detachKernelDriver(self.iface)
        self.h.claimInterface(self.iface)
        self.h.setInterfaceAltSetting(self.iface, self.alt)
        self.h.controlWrite(CLASS_ENDPOINT_OUT, SET_CUR, SAMPLING_FREQ_CONTROL << 8, self.ep,
                            self.rate.to_bytes(3, "little"), timeout=1000)
        self.pending, self.lost_next, self.running = 0, False, True
        self.lock = threading.Lock()
        self.transfers = []
        for _ in range(TRANSFERS):
            t = self.h.getTransfer(iso_packets=PACKETS)
            t.setIsochronous(self.ep, PACKETS * self.maxp, callback=self._done)
            self.transfers.append(t)
        for t in self.transfers:
            self._submit(t)
        self.thread = threading.Thread(target=self._events, name="usb-events", daemon=True)
        self.thread.start()
        return self.blocks

    def _submit(self, t):
        with self.lock:
            self.pending += 1
        t.submit()

    def _events(self):
        while self.running or self.pending:
            self.ctx.handleEventsTimeout(tv=0.1)

    def _done(self, t):
        """Libusb callback (event thread): enqueue and resubmit, nothing else."""
        t_arrive = time.time()
        with self.lock:
            self.pending -= 1
            starved = self.pending == 0
        usb1 = self.usb1
        if t.getStatus() != usb1.TRANSFER_COMPLETED:
            if self.running:
                self.lost_next = True
                if t.getStatus() != usb1.TRANSFER_NO_DEVICE:
                    self._submit(t)
            return                       # unplugged: stop; capture's stall check ends the run
        b = to_block(t.iterISO(), t_arrive, self.lost_next, usb1.TRANSFER_COMPLETED)
        self.lost_next = starved
        self.blocks.put(b)
        if self.running:
            self._submit(t)

    def __exit__(self, *exc):
        self.running = False
        usb1 = self.usb1
        for t in self.transfers:
            if t.isSubmitted():
                try:
                    t.cancel()
                except usb1.USBErrorNotFound:
                    continue             # it completed meanwhile; its callback sees running=False
        self.thread.join(timeout=2)
        try:
            self.h.setInterfaceAltSetting(self.iface, 0)
            self.h.releaseInterface(self.iface)
            self.h.attachKernelDriver(self.iface)
        except usb1.USBErrorNoDevice:
            pass                         # the card was unplugged: there is nothing to hand back
        self.h.close()
        self.ctx.close()
