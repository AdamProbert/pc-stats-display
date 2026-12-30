import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

from pcstats import background
from pcstats.app import App
from pcstats.mel007 import host
from pcstats.sample import sample
from pcstats.transport import Display, TimedSim
from pcstats.ui.pages import Ui
from pcstats.ui.skins import SKINS

SRC = str(Path(__file__).resolve().parents[1] / "src")

# the real watcher around a stand-in for the app
CHILD = """
import sys, time
sys.path.insert(0, %r)
from pcstats.__main__ import supervise_me
class App:
    halted = False
    def stop(self): self.halted = True
app = App()
supervise_me(app, stalled_s=1)
""" % SRC


def child(tmp_path, body):
    f = tmp_path / "child.py"
    f.write_text(CHILD + textwrap.dedent(body))
    return [sys.executable, str(f)]


def test_a_crash_is_logged_and_the_app_starts_again(tmp_path):
    marker = tmp_path / "crashes"
    marker.write_text("")
    command = child(tmp_path, """
        from pathlib import Path
        f = Path(%r)
        if len(f.read_text()) < 2:
            f.write_text(f.read_text() + "x")
            raise RuntimeError("something broke")
        print("fine now")
    """ % str(marker))
    lines, waits = [], []
    background.supervise(command, lines.append, sleep=waits.append)
    text = "\n".join(lines)
    assert text.count("RuntimeError: something broke") == 2
    assert text.count("stopped unexpectedly (exit code 0x1)") == 2
    assert "fine now" in text and waits == [2, 4]


def test_waits_get_longer_up_to_a_minute_and_reset_after_a_good_run(tmp_path):
    now, waits, runs = [0.0], [], []

    class Enough(Exception):
        pass

    def sleep(s):
        waits.append(s)
        if len(waits) == 8:
            raise Enough

    def clock():        # asked at the start and the end of each run, the 7th run lasts
        runs.append(1)
        now[0] += 1000 if len(runs) == 14 else 0
        return now[0]

    with pytest.raises(Enough):
        background.supervise([sys.executable, "-S", "-c", "raise SystemExit(3)"],
                             lambda _: None, sleep, clock)
    assert waits == [2, 4, 8, 16, 32, 60, 2, 4]


def test_a_hang_is_logged_with_what_it_was_doing(tmp_path):
    command = child(tmp_path, """
        def stuck_here():
            time.sleep(30)
        app.beat()
        stuck_here()
    """)
    t0 = time.monotonic()
    p = subprocess.run(command, stdin=subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(8)"], stdout=subprocess.PIPE).stdout,
        capture_output=True, text=True, timeout=20)
    assert p.returncode and time.monotonic() - t0 < 7
    assert "Timeout" in p.stderr and "stuck_here" in p.stderr


def test_the_app_stops_when_the_background_process_is_gone(tmp_path):
    p = subprocess.Popen(child(tmp_path, """
        while not app.halted:
            time.sleep(0.02)
    """), stdin=subprocess.PIPE)
    time.sleep(0.5)
    assert p.poll() is None
    p.stdin.close()
    assert p.wait(5) == 0


def panel_after(get_snapshot, stop):
    sim = TimedSim(realtime=False)
    app = App(lambda: Display(host.Mel007(None, ser=sim)), Ui(SKINS["blueprint-green"]),
              get_snapshot, 0.05)
    beats = []
    app.beat = lambda: beats.append(1)
    errors = []

    def run():
        try:
            app.run()
        except ZeroDivisionError as e:
            errors.append(e)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    end = time.monotonic() + 3
    while not (stop(sim) or errors):
        assert time.monotonic() < end
        time.sleep(0.01)
    app.stop()
    t.join(3)
    assert not t.is_alive() and beats
    return sim.fb, errors


def test_old_numbers_leave_the_screen_when_the_app_closes_or_crashes():
    fb, errors = panel_after(sample, lambda sim: sim.fb.any())
    assert not errors and fb[0, 0] == 0 and fb.any()
    calls = []

    def breaks():
        calls.append(1)
        return sample() if len(calls) < 3 else 1 / 0

    fb, errors = panel_after(breaks, lambda sim: False)
    assert errors and fb[0, 0] == 0 and fb.any()
