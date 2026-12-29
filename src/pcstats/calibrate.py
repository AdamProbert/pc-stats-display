"""Touch calibration: tap 5 crosses, the result goes into a small JSON file."""
import logging
import time
from statistics import median

from .mel007 import host, screen

log = logging.getLogger(__name__)
MAX_ERROR_PX = 15           # upstream got 9, a missed cross gives far more
POINTS = screen.CAL_POINTS
STEADY = 12                 # readings in a row that have to agree
SPREAD = 80                 # by this much, in raw units (about 10 px)


def wait_press(dev, timeout, poll=0.02):
    """The raw position of a steady press, or None if none came in time. Short
    or light touches give wild readings, so those are ignored."""
    end, recent = time.monotonic() + timeout, []
    while time.monotonic() < end:
        pressed, a, b = dev.touch()
        recent = (recent + [(a, b)])[-STEADY:] if pressed else []
        if len(recent) == STEADY and all(max(v) - min(v) <= SPREAD for v in zip(*recent)):
            dev.beep(60)
            up = 0
            while up < 5 and time.monotonic() < end + 5:
                up = 0 if dev.touch()[0] else up + 1
                time.sleep(poll)
            return tuple(float(median(v)) for v in zip(*recent))
        time.sleep(poll)
    return None


def draw_cross(dev, x, y):
    dev.fill(x - 14, y - 1, 29, 3, 0xFFE0)
    dev.fill(x - 1, y - 14, 3, 29, 0xFFE0)


def one_round(dev, note, wait_tap, timeout):
    raw = []
    for i, (x, y) in enumerate(POINTS):
        dev.fill(0, 0, host.WIDTH, host.HEIGHT, 0)
        dev.text(126, 90, "HOLD THE CROSS %d/%d" % (i + 1, len(POINTS)), 2, 0xFFFF)
        if note:
            dev.text(132, 120, note, 2, 0xFD20)
        draw_cross(dev, x, y)
        tap = wait_tap(dev, timeout)
        if tap is None:
            raise host.Mel007Error("no steady press on cross %d" % (i + 1))
        log.info("cross %d at %d, %d: raw %.0f, %.0f", i + 1, x, y, *tap)
        raw.append(tap)
    return raw


def calibrate(display, path, wait_tap=wait_press, rounds=5, timeout=300.0):
    """Saves and returns the calibration. Asks again if the taps don't fit."""
    note = ""
    for _ in range(rounds):
        raw = one_round(display.dev, note, wait_tap, timeout)
        cal = screen.Calibration.solve(raw, POINTS)
        error = max(cal.errors(raw, POINTS))
        log.info("largest error %.1f px", error)
        if error <= MAX_ERROR_PX:
            cal.save(str(path), raw=raw, screen=POINTS, max_error_px=error)
            display.shown = None            # the crosses are still on the panel
            return cal
        note = "THAT WAS OFF, AGAIN"
    raise host.Mel007Error("the taps never fitted together, nothing was saved")
