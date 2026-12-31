import itertools
import queue
import subprocess
import threading
import time

import numpy as np
import pytest

from pcstats import buttons, voice
from pcstats.actions import NAMES, Actions, from_config
from pcstats.app import App
from pcstats.buttons import Buttons
from pcstats.config import Config, load
from pcstats.mel007 import host
from pcstats.monitors import WINDOWS, Power, Switch, edid_name
from pcstats.sample import sample
from pcstats.transport import Display, TimedSim
from pcstats.ui.pages import Ui
from pcstats.ui.skins import SKINS


class ButtonSim(TimedSim):
    """Answers the way flash/buttons.patch does."""
    bits = 0

    def _firmware(self, cmd, payload):
        if cmd == buttons.CMD_BUTTONS:
            self._reply(cmd, 0, bytes([self.bits]))
        elif cmd == host.CMD_PING:
            self._reply(cmd, 0, b"MEL007-FW test\0" + bytes([0x29 | buttons.FLAG_BUTTONS]))
        else:
            super()._firmware(cmd, payload)


def test_reads_one_button_at_a_time():
    sim = ButtonSim(realtime=False)
    dev = host.Mel007(None, ser=sim)
    assert buttons.supported(dev)
    for bits, button in ((0, 0), (1, 1), (2, 2), (4, 3), (3, 0)):
        sim.bits = bits
        assert buttons.read(dev) == button


def test_the_old_firmware_has_no_buttons():
    dev = host.Mel007(None, ser=TimedSim(realtime=False))
    assert not buttons.supported(dev)
    with pytest.raises(host.Mel007Error):
        buttons.read(dev)


def play(*steps):
    """steps: (button, seconds). Returns the events."""
    b, now, out = Buttons(), 0.0, []
    for raw, seconds in steps:
        for _ in range(round(seconds / 0.01)):
            event = b.feed(raw, now)
            out += [event] if event else []
            now += 0.01
    return out


@pytest.mark.parametrize("steps, events", [
    (((1, .2), (0, .2)), [(1, "down"), (1, "short")]),
    (((2, 2), (0, .2)), [(2, "down"), (2, "3"), (2, "2"), (2, "1"), (2, "long")]),
    (((1, .5), (0, .2)), [(1, "down"), (1, "3"), (1, "short")]),
    (((1, 1), (0, .2)), [(1, "down"), (1, "3"), (1, "2"), (1, "late")]),
    (((1, .02), (0, .2)), []),                                  # a glitch
    (((3, .1), (0, .01), (3, .1), (0, .2)), [(3, "down"), (3, "short")]),   # a bounce
    (((1, .2), (2, .2), (0, .2)), [(1, "down"), (1, "short"), (2, "down"), (2, "short")]),
])
def test_presses(steps, events):
    assert play(*steps) == events


def test_poll_waits_for_a_press_to_settle():
    b, slept = Buttons(), []

    def sleep(s):
        slept.append(s)
        time.sleep(s)

    assert b.poll(lambda: 0, sleep) is None and not slept
    assert b.poll(lambda: 2, sleep) == (2, "down")


def test_a_chattering_contact_does_not_block():
    readings = itertools.cycle((1, 0))
    t = time.monotonic()
    Buttons().poll(lambda: next(readings))
    assert time.monotonic() - t < 0.5


class FakeMonitor:
    def __init__(self, name, now=WINDOWS, answers=True, obeys=True):
        self.name, self.now, self.answers, self.obeys = name, now, answers, obeys
        self.sent, self.closed = [], False

    def input(self):
        return self.now if self.answers else None

    def send(self, value):
        self.sent.append(value)
        if self.obeys:
            self.now = value
        return True

    def close(self):
        self.closed = True


MAC = {"VG32V": 0x11, "VP28U": 0x12}


def switch(*monitors):
    return Switch(MAC, "VP28U", find=lambda: list(monitors), sleep=lambda s: None)


def test_monitors_go_to_the_mac_and_back():
    a, b = FakeMonitor("ASUS VG32V"), FakeMonitor("ASUS VP28U")
    s = switch(a, b)
    assert s.toggle() == "Monitors to Mac" and (a.now, b.now) == (0x11, 0x12)
    b.now = 0x11                # it went looking for a signal by itself
    assert s.toggle() == "Monitors to Windows" and a.now == b.now == WINDOWS
    assert a.closed and b.closed


@pytest.mark.parametrize("kw", [{"now": 0x11}, {"answers": False}])
def test_any_doubt_brings_both_monitors_back(kw):
    a, b = FakeMonitor("ASUS VG32V"), FakeMonitor("ASUS VP28U", **kw)
    switch(a, b).toggle()
    assert a.sent[-1] == b.sent[-1] == WINDOWS


def test_split_gives_the_mac_one():
    a, b = FakeMonitor("ASUS VG32V", 0x11), FakeMonitor("ASUS VP28U")
    assert switch(a, b).split() == "One monitor each"
    assert (a.now, b.now) == (WINDOWS, 0x12)


def test_a_monitor_that_does_not_switch_is_named():
    a, b = FakeMonitor("ASUS VG32V", obeys=False), FakeMonitor("ASUS VP28U")
    assert switch(a, b).toggle() == "VG32V didn't switch"
    assert len(a.sent) == Switch.TRIES and len(b.sent) == 1
    assert switch().toggle() == "No monitors found"


def test_edid_name():
    edid = bytearray(128)
    edid[72:90] = b"\0\0\0\xfc\0ASUS VG32V\n  "
    assert edid_name(bytes(edid)) == "ASUS VG32V" and edid_name(bytes(128)) == ""


def test_actions_run_one_at_a_time_and_survive_errors():
    go, said, runs = threading.Event(), queue.Queue(), []

    def slow():
        runs.append(1)
        go.wait(2)
        return "done"

    a = Actions({"1": ["monitors", "split"]}, {"monitors": slow, "split": lambda: 1 / 0}, said.put)
    for press in ((1, "down"), (2, "short"), (3, "long")):
        a.press(*press)
    assert said.empty()
    a.press(1, "short")
    a.press(1, "short")
    go.set()
    assert [said.get(timeout=2), said.get(timeout=2)] == ["One moment...", "done"]
    while a._busy.is_set():
        time.sleep(0.001)
    a.press(1, "long")
    assert [said.get(timeout=2), said.get(timeout=2)] == ["One moment...", "That didn't work"]
    assert len(runs) == 1


def test_every_action_exists():
    assert set(from_config(Config(monitors={"VG32V": "hdmi1"}))) == set(NAMES)
    assert set(from_config(Config())) == {"voice", "monitors_off"}


def answer(out, code=0):
    return lambda cmd, **kw: subprocess.CompletedProcess(cmd, code, out, "")


def test_voice_says_how_it_went():
    assert voice.SCRIPT.exists()
    for word, text in voice.SAYS.items():
        assert voice.start(answer(word + "\n")) == text
    for run in (answer(""), answer("started", 1), answer("what")):
        with pytest.raises(RuntimeError):
            voice.start(run)


def test_the_countdown_shows_only_when_holding_does_something_else():
    said = []
    a = Actions({"1": ["monitors", "split"], "2": ["voice", "voice"], "3": ["voice"]},
                dict.fromkeys(NAMES, lambda: "done"), lambda *args: said.append(args))
    for step in "321":
        a.press(1, step)
        a.press(2, step)
        a.press(3, step)
    a.press(1, "late")
    assert said == [("One monitor each", 3), ("One monitor each", 2), ("One monitor each", 1),
                    ("Cancelled",)]
    a.press(2, "late")          # no countdown, so it's just a slow press
    end = time.monotonic() + 2
    while said[-1] != ("done",) and time.monotonic() < end:
        time.sleep(0.001)
    assert said[-2:] == [("One moment...",), ("done",)]


def test_monitors_off_and_on():
    did, last = [], [5]
    p = Power(lambda: did.append("off"), lambda: did.append("on"), lambda: last[0])
    assert p.toggle() == "Monitors off" and p.toggle() == "Monitors on"
    assert p.toggle() == "Monitors off"
    last[0] = 6                 # the mouse woke them
    assert p.toggle() == "Monitors off" and did == ["off", "on", "off", "off"]


def test_a_press_goes_through_the_app():
    sim, got = ButtonSim(realtime=False), queue.Queue()
    app = App(lambda: Display(host.Mel007(None, ser=sim)), Ui(SKINS["blueprint-green"]), sample, 60)
    app.on_button = lambda *event: got.put(event)
    t = threading.Thread(target=app.run, daemon=True)
    t.start()
    sim.bits = 1
    assert got.get(timeout=3) == (1, "down")
    sim.bits = 0
    assert got.get(timeout=3) == (1, "short")
    app.stop()
    t.join(2)


@pytest.mark.parametrize("skin", SKINS)
def test_a_message_shows_and_goes_away(skin):
    ui = Ui(SKINS[skin])
    before = np.asarray(ui.render(sample()).img).copy()
    ui.say("Monitors to Windows", 3.0)
    assert not np.array_equal(before, np.asarray(ui.render(sample()).img))
    assert not ui.touch("tick", 0, 0, 2.9) and ui.touch("tick", 0, 0, 3.0)
    assert np.array_equal(before, np.asarray(ui.render(sample()).img))


@pytest.mark.parametrize("text", ['[monitors]\nx = "dp"', 'split = "x"', '[buttons]\n4 = ["split"]',
                                  '[buttons]\n1 = ["lights"]', '[buttons]\n1 = "split"'])
def test_bad_button_settings_are_refused(tmp_path, text):
    f = tmp_path / "c.toml"
    f.write_text(text)
    with pytest.raises(ValueError):
        load(f)
