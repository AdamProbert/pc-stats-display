"""Gets a finished frame onto the display, sending only what changed."""
import time

from .mel007 import host, screen, sim

LINK_BPS = 173_000              # payload rate measured by upstream on Windows
ROUND_TRIP_S = 0.0002           # PING, same source
FULL_FILL_S = 0.043             # filling all 480 x 320 pixels
# Panel command 0x36 sets which way the picture is drawn. This is landscape with
# the colours in the right order. FLIP_V draws it from the bottom up.
MADCTL, LANDSCAPE, FLIP_V = 0x36, 0x28, 0x40
PIXEL_S = FULL_FILL_S / (host.WIDTH * host.HEIGHT)


def estimate_s(cmd, payload_len, pixels):
    """Rough time for one drawing command. In a raw BLIT the link is the slow
    part and the measured rate already includes the panel writes. In the packed
    forms a few bytes can paint many pixels, so the painting is added."""
    t = ROUND_TRIP_S + payload_len / LINK_BPS
    if cmd in (host.CMD_FILL, host.CMD_BLIT_RLE, host.CMD_BLIT_PAL):
        t += pixels * PIXEL_S
    return t


class TimedSim(sim.Mel007Sim):
    """The upstream simulator, made about as slow as the real link."""

    def __init__(self, realtime=True, **kw):
        kw.setdefault("pal", True)
        kw.setdefault("usb", True)
        super().__init__(fw_name="MEL007-FW 0.4.0", **kw)
        self.realtime = realtime
        self.busy_s = 0.0

    def write(self, data):
        cmd, n, pixels = data[1], len(data) - 5, 0
        if cmd in (host.CMD_FILL, host.CMD_BLIT, host.CMD_BLIT_RLE, host.CMD_BLIT_PAL):
            pixels = (data[8] | data[9] << 8) * (data[10] | data[11] << 8)
        t = estimate_s(cmd, n, pixels)
        self.busy_s += t
        if self.realtime:
            time.sleep(t)
        return super().write(data)


class Display:
    """Keeps a copy of what the panel shows and updates it."""

    def __init__(self, dev, rotation=0, flip=False):
        if rotation not in (0, 180):
            raise ValueError("rotation must be 0 or 180")
        self.dev, self.rotation = dev, rotation
        self.shown = None
        self.version, flags = dev.ping_raw()    # also finds out about BLIT_PAL
        if flags & host.FLAG_BOOTLOADER:
            raise host.Mel007Error("the bootloader answered, not the firmware")
        # The panel forgets this when it loses power, so it's sent on every connect
        dev.raw(MADCTL, [LANDSCAPE | (FLIP_V if flip else 0)])
        self.last_bytes, self.last_rects = 0, 0

    def show(self, frame):
        """frame: uint16 RGB565 array, 320 rows of 480. Returns bytes sent."""
        frame = screen.rotate_frame(frame, self.rotation)
        rects = screen.dirty_rects(self.shown, frame)
        # Until every part has arrived we don't know what the panel shows. If
        # sending fails, the next call then repaints everything.
        self.shown = None
        sent = sum(screen.send_rect(self.dev, frame, *r) for r in rects)
        self.shown = frame.copy()
        self.last_bytes, self.last_rects = sent, len(rects)
        return sent

    def touch(self):
        return self.dev.touch()

    def to_screen(self, x, y):
        return screen.rotate_point(self.rotation, x, y)
