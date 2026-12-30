import datetime as dt

import pytest

from pcstats.pace import GB, Pace, blend, mean
from pcstats.store import Snapshot
from pcstats.ui.pages import Ui
from pcstats.ui.skins import SKINS


class Pc:
    """A PC whose readings we set, stepped second by second."""

    def __init__(self, **kw):
        self.now = 1000.0
        self.data = {"cpu": {"total": 20.0, "cores": [20.0] * 28}, "cpu_temp": {"temp": 50.0},
                     "gpu": {"load": 5.0, "temp": 45.0, "mem_used": 2 * GB, "mem_total": 10 * GB},
                     "ram": {"percent": 40.0, "used": 26 * GB, "total": 64 * GB,
                             "swap_used": 0, "swap_total": 4 * GB},
                     "net": {"down": 1e5, "up": 1e4},
                     "disk": {"read": 0.0, "write": 0.0,
                              "drives": [{"name": "C:", "percent": 50.0, "free": 200 * GB}]},
                     "claude": {"session": 7.0, "session_resets": None, "week": 8.0,
                                "week_resets": None}}
        self.page = "home"
        self.pace = Pace(lambda: Snapshot({k: dict(v) for k, v in self.data.items() if v}, {},
                                          dt.datetime(2026, 12, 30, 9)), **kw)

    def run(self, seconds, step=1.0):
        """What the screen says for the CPU after each step."""
        out = []
        for _ in range(round(seconds / step)):
            self.pace.step(self.now, self.page)
            d = self.pace.snapshot().get("cpu")
            out.append(d and round(d["total"], 3))
            self.now += step
        return out


def changes(values):
    return sum(a != b for a, b in zip(values, values[1:]))


def test_numbers_only_change_every_ten_seconds_and_are_averages():
    pc = Pc()
    pc.run(20)
    seen = []
    for i in range(60):     # jumps between 10 and 30 every second
        pc.data["cpu"]["total"] = 10.0 if i % 2 else 30.0
        seen += pc.run(1)
    assert max(seen) <= 21 and min(seen) >= 19
    pc.data["cpu"]["total"] = 60.0
    seen = pc.run(40)
    assert changes(seen) <= 4       # one update, spread over a couple of samples


def test_only_the_spiking_tile_speeds_up_and_it_settles_again():
    pc = Pc()
    pc.run(20)
    due = {n: t for n, t in pc.pace._tiles.items()}
    shows = {"cpu": 0, "gpu": 0}

    def count(seconds, load):
        for k in shows:
            shows[k] = 0
        pc.data["cpu"]["total"] = load
        for _ in range(seconds):
            before = {k: due[k].t0 for k in shows}
            pc.run(1)
            for k in shows:
                shows[k] += due[k].t0 != before[k]
        return shows["cpu"], shows["gpu"]

    assert count(3, 90.0)[0] <= 1           # a short blip isn't a spike
    count(20, 20.0)
    count(6, 90.0)
    cpu, gpu = count(20, 90.0)
    assert cpu >= 9 and gpu == 2
    count(12, 20.0)
    assert count(20, 20.0) == (2, 2)


def test_it_glides_without_overshooting():
    pc = Pc()
    pc.run(20)
    pc.data["cpu"]["total"] = 60.0
    seen = pc.run(25, 0.1)
    assert seen == sorted(seen) and seen[-1] == 60.0
    assert len({v for v in seen if 20 < v < 60}) >= 8


def test_nothing_is_drawn_between_updates():
    pc = Pc()
    pc.run(21)
    drawn = []
    for i in range(1000):       # 10 seconds of the display loop, 1 update in there
        drawn.append(pc.pace.step(pc.now + i / 100, "home"))
    assert 10 <= sum(drawn) <= 26
    pc.now += 10
    pc.data["cpu"]["total"] = 90.0
    pc.run(12)
    drawn = [pc.pace.step(pc.now + i / 100, "home") for i in range(1000)]
    assert sum(drawn) <= 80


def test_opening_a_page_is_immediate_and_live():
    pc = Pc()
    pc.run(20)
    pc.data["cpu"]["total"] = 44.0
    pc.page = "cpu"
    pc.run(3)
    assert pc.run(4)[-1] == 44.0


def test_missing_readings_show_at_once_and_come_back_at_once():
    pc = Pc()
    pc.run(12)
    cpu, pc.data["cpu"] = pc.data["cpu"], None
    assert pc.run(2)[-1] is None
    pc.data["cpu"] = cpu
    assert pc.run(2)[-1] == 20.0


@pytest.mark.parametrize("seconds, bad", [(200, None), (320, 1), (920, 2)])
def test_a_cpu_stuck_at_full_load_raises_the_alarm(seconds, bad):
    pc = Pc()
    pc.data["cpu"]["total"] = 99.0
    pc.run(seconds)
    found = pc.pace.snapshot().alerts.get("cpu")
    assert (found and found[0]) == bad
    if bad:
        assert "busy %d min" % (seconds // 60) in found[1][0]


def test_heat_disk_ram_and_claude_alarms():
    pc = Pc()
    pc.data["cpu_temp"]["temp"], pc.data["gpu"]["temp"] = 96.0, 86.0
    pc.data["disk"]["drives"] = [{"name": "C:", "percent": 96.0, "free": 18 * GB},
                                 {"name": "E:", "percent": 94.0, "free": 110 * GB}]
    pc.data["claude"]["week"] = 96.0
    pc.run(5)
    assert set(pc.pace.snapshot().alerts) == {"disk", "claude"}
    pc.run(40)
    a = pc.pace.snapshot().alerts
    assert a["cpu"][0] == 2 and a["gpu"][0] == 1
    assert a["disk"] == (1, ["C: 18 GB left", "18 GB left"])
    assert a["claude"][0] == 2 and "ram" not in a
    pc.data["cpu_temp"]["temp"] = 60.0
    pc.run(12)
    assert "cpu" not in pc.pace.snapshot().alerts


def test_three_lost_pings_mean_no_internet_and_the_worst_disk_counts():
    pc = Pc()
    pc.data["ping"] = {"ms": None, "lost": 2}
    pc.data["disk"]["drives"][0]["percent"] = 98.0
    pc.run(2)
    assert pc.pace.snapshot().alerts["disk"][0] == 2 and "net" not in pc.pace.snapshot().alerts
    pc.data["ping"] = {"ms": None, "lost": 3}
    pc.run(2)
    assert pc.pace.snapshot().alerts["net"] == (2, ["no internet"])


def test_busiest_programs_are_never_mixed_and_temperature_gaps_stay_lined_up():
    pc = Pc()
    for i in range(60):
        pc.data["top"] = {"programs": [{"name": "AB"[i % 2], "cpu": 50.0 * (i % 2), "ram": 1}]}
        if i == 30:
            pc.data["cpu_temp"] = None
        pc.run(1)
        p = pc.pace.snapshot().get("top")["programs"][0]
        assert (p["name"], p["cpu"]) in (("A", 0.0), ("B", 50.0))
    s = pc.pace.snapshot()
    load, temp = s.history("cpu.total"), s.history("cpu_temp.temp")
    assert len(load) == len(temp) and temp[-1] is None and temp[1] == 50.0


@pytest.mark.parametrize("skin", SKINS)
def test_alarms_draw_on_every_look(skin):
    a = Snapshot({}, {}, dt.datetime(2026, 1, 1), alerts={"cpu": (2, ["hot 3 min"])})
    b = Snapshot({}, {}, dt.datetime(2026, 1, 1))
    for page in ("home", "cpu"):
        x, y = (Ui(SKINS[skin], page).render(s).img.tobytes() for s in (a, b))
        assert x != y


def test_blend_and_mean():
    assert blend((1, 2), (2, 3, 4), 0.5) == (2, 2.0, 3.0)
    assert blend((9, 1, 2), (2, 4), 0.5) == (1.5, 3.0)
    assert blend({"a": 1, "b": None}, {"a": 3, "b": 5}, 0.5) == {"a": 2.0, "b": 5}
    assert blend("x", "y", 0.1) == "y"
    assert mean([{"a": 1, "l": [1, 3]}, {"a": 3, "l": [3, 5]}]) == {"a": 2.0, "l": [2.0, 4.0]}
    when = dt.datetime(2026, 1, 1)
    assert mean([{"t": None}, {"t": when}]) == {"t": when}
