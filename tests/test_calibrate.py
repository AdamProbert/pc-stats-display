import json

import numpy as np
import pytest

from pcstats.calibrate import POINTS, STEADY, calibrate, wait_press
from pcstats.mel007 import host, screen
from pcstats.transport import Display, TimedSim

GOOD = [(600 + 6.4 * x, 3200 - 8.5 * y) for x, y in POINTS]


def run(tmp_path, taps):
    taps = iter(taps)
    display = Display(host.Mel007(None, ser=TimedSim(realtime=False)))
    path = tmp_path / "calibration.json"
    return path, lambda: calibrate(display, path, wait_tap=lambda dev, t: next(taps), rounds=2)


def test_taps_become_a_calibration(tmp_path):
    path, go = run(tmp_path, GOOD)
    go()
    cal, found = screen.Calibration.load(path)
    assert found and json.loads(path.read_text())["max_error_px"] < 1
    for raw, point in zip(GOOD, POINTS):
        assert np.hypot(*np.subtract(cal.apply(*raw), point)) <= 1.5


def test_a_missed_cross_starts_over(tmp_path):
    bad = [GOOD[0], GOOD[1], GOOD[2], (2000, 500), GOOD[4]]
    path, go = run(tmp_path, bad + GOOD)
    go()
    assert path.exists()


def test_bad_taps_save_nothing(tmp_path):
    bad = [GOOD[0], GOOD[1], GOOD[2], (2000, 500), GOOD[4]]
    path, go = run(tmp_path, bad + bad)
    with pytest.raises(host.Mel007Error):
        go()
    assert not path.exists()


def test_nobody_there(tmp_path):
    path, go = run(tmp_path, [None])
    with pytest.raises(host.Mel007Error):
        go()
    assert not path.exists()


class Finger:
    def __init__(self, readings):
        self.readings, self.beeps = iter(readings), 0

    def touch(self):
        return next(self.readings, (False, 0, 0))

    def beep(self, ms):
        self.beeps += 1


def test_short_and_shaky_touches_are_ignored():
    short = [(True, 100, 100)] * (STEADY - 1) + [(False, 0, 0)]
    shaky = [(True, 500 + 300 * (i % 2), 900) for i in range(STEADY + 5)] + [(False, 0, 0)]
    good = [(True, 2000 + i % 3, 1500) for i in range(STEADY)]
    finger = Finger(short + shaky + good)
    a, b = wait_press(finger, 5, poll=0)
    assert abs(a - 2001) <= 1 and b == 1500 and finger.beeps == 1


def test_no_press_in_time():
    assert wait_press(Finger([]), 0.05, poll=0.001) is None
