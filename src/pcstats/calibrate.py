"""Touch calibration: tap 5 crosses, the result goes into a small JSON file."""
import logging

from .mel007 import host, screen

log = logging.getLogger(__name__)
MAX_ERROR_PX = 15           # upstream got 9, a missed cross gives far more
POINTS = screen.CAL_POINTS


def draw_cross(dev, x, y):
    dev.fill(x - 14, y - 1, 29, 3, 0xFFE0)
    dev.fill(x - 1, y - 14, 3, 29, 0xFFE0)


def one_round(dev, note, wait_tap, timeout):
    raw = []
    for i, (x, y) in enumerate(POINTS):
        dev.fill(0, 0, host.WIDTH, host.HEIGHT, 0)
        dev.text(132, 90, "TAP THE CROSS %d/%d" % (i + 1, len(POINTS)), 2, 0xFFFF)
        if note:
            dev.text(132, 120, note, 2, 0xFD20)
        draw_cross(dev, x, y)
        tap = wait_tap(dev, timeout)
        if tap is None:
            raise host.Mel007Error("nobody tapped cross %d" % (i + 1))
        log.info("cross %d at %d, %d: raw %.0f, %.0f", i + 1, x, y, *tap)
        raw.append(tap)
    return raw


def calibrate(display, path, wait_tap=screen.wait_tap, rounds=5, timeout=300.0):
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
