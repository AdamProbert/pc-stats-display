import datetime as dt
import http.server
import json
import sys
import threading
import time

import pytest

from pcstats.providers.base import Provider, ProviderThread
from pcstats.sample import sample
from pcstats.store import Snapshot, Store
from pcstats.ui.pages import PAGES, Ui, claude_limits, rate, stale_note
from pcstats.ui.skins import SKINS


class Fake(Provider):
    name, interval = "fake", 0.01

    def __init__(self, read):
        self._read, self.opens, self.closes = read, 0, 0

    def open(self):
        self.opens += 1

    def close(self):
        self.closes += 1

    def read(self):
        return self._read()


def wait_for(condition, timeout=2.0):
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.005)


def test_failing_provider_recovers():
    calls = []

    def read():
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("driver restarted")
        return {"v": 5}

    store, p = Store(), Fake(read)
    t = ProviderThread(p, store)
    t.start()
    wait_for(lambda: store.snapshot().get("fake") == {"v": 5})
    assert p.opens == 3 and p.closes >= 2       # opened again after each error
    t.stop()
    t.join(1)
    assert not t.is_alive()


def test_hanging_provider_does_not_hold_up_others():
    release = threading.Event()
    store = Store()
    stuck, fine = Fake(lambda: release.wait(10) or {}), Fake(lambda: {"v": 1})
    stuck.name = "stuck"
    threads = [ProviderThread(stuck, store), ProviderThread(fine, store)]
    for t in threads:
        t.start()
    wait_for(lambda: store.snapshot().get("fake"))
    t0 = time.perf_counter()
    snap = store.snapshot()
    assert time.perf_counter() - t0 < 0.1
    assert snap.get("stuck") is None
    release.set()
    for t in threads:
        t.stop()


def test_old_readings_go_blank_but_history_stays():
    now = [0.0]
    store = Store(clock=lambda: now[0])
    store.put("cpu", {"total": 50.0, "cores": [1]}, max_age=4)
    now[0] = 3.9
    assert store.snapshot().get("cpu")
    now[0] = 4.1
    assert store.snapshot().get("cpu") is None
    assert store.snapshot().history("cpu.total") == (50.0,)


@pytest.mark.parametrize("skin", SKINS)
@pytest.mark.parametrize("page", PAGES)
def test_every_page_draws_with_no_data_at_all(skin, page):
    Ui(SKINS[skin], page).render(Snapshot({}, {}))


@pytest.mark.parametrize("skin", SKINS)
def test_pages_draw_extreme_values(skin):
    s = sample()
    s._data["cpu"] = {"total": 100.0, "cores": [100.0] * 28}
    s._data["cpu_temp"] = {"temp": 100.0}
    s._data["net"] = {"down": 0.0, "up": 2.5e12}
    s._data["disk"]["drives"] = []
    s._data["ram"]["percent"] = 100.0
    for page in PAGES:
        Ui(SKINS[skin], page).render(s)


@pytest.mark.parametrize("value, text", [
    (0, ("0.0", "KB/s")), (840e3, ("840", "KB/s")), (999.4e3, ("999", "KB/s")),
    (999.9e3, ("1.0", "MB/s")), (12.4e6, ("12", "MB/s")), (3.2e6, ("3.2", "MB/s")),
    (None, ("--", ""))])
def test_rate(value, text):
    assert rate(value) == text


@pytest.mark.skipif(sys.platform != "win32", reason="Windows counters")
def test_real_system_providers():
    from pcstats.providers.system import Cpu, Disk, Net, Ram
    for p in (Cpu(), Ram(), Net(), Disk(["C:"])):
        p.open()
        time.sleep(0.05)
        data = p.read()
        p.close()
        assert data
        if p.name == "cpu":
            assert all(0 <= v <= 100 for v in data["cores"])
        if p.name == "disk":
            assert [d["name"] for d in data["drives"]] == ["C:"]


def test_old_readings_say_how_old_and_why():
    now = [0.0]
    store = Store(clock=lambda: now[0])
    for name in ("cpu", "cpu_temp"):
        store.expect(name)
    now[0] = 9
    assert store.snapshot().stale("cpu_temp") is None       # still starting up
    store.put("cpu", {"total": 50.0, "cores": [1]}, max_age=4)
    store.fail("cpu_temp", "HWiNFO isn't running")
    now[0] = 18
    s = store.snapshot()
    assert s.stale("cpu") is None and s.stale("cpu_temp") == (None, "HWiNFO isn't running")
    assert stale_note(s, "cpu")[-1] == "temp no data"
    now[0] = 200
    assert store.snapshot().stale("cpu") == (191, "no answer")
    assert stale_note(store.snapshot(), "cpu") == ["3m old: no answer", "no answer", "3m old"]
    store.put("cpu_temp", {"temp": 50.0}, max_age=7)
    assert store.snapshot().stale("cpu_temp") is None


def test_only_our_own_words_go_on_the_screen():
    for error, why in ((LookupError("HWiNFO was closed"), "HWiNFO was closed"),
                       (KeyError("x"), "see the log"), (OSError("a long one"), "see the log")):
        def read(e=error):
            raise e
        store = Store()
        t = ProviderThread(Fake(read), store)
        t.start()
        wait_for(lambda: store._why)
        t.stop()
        assert store._why == {"fake": why}


def test_a_new_period_does_not_show_the_last_ones_usage():
    s = sample()
    assert [u for _, u, _ in claude_limits(s)] == [62.0, 31.0]
    s.now += dt.timedelta(hours=2)
    assert [u for _, u, _ in claude_limits(s)] == [None, 31.0]


@pytest.mark.parametrize("skin", SKINS)
def test_stale_notes_draw_on_every_page(skin):
    s = Snapshot({}, {}, stale={n: (7200, "see the log") for n in
                                ("cpu", "cpu_temp", "ram", "net", "disk", "gpu", "claude", "top")})
    for page in PAGES:
        a = Ui(SKINS[skin], page).render(s).img
        b = Ui(SKINS[skin], page).render(Snapshot({}, {}, s.now)).img
        assert (a.tobytes() != b.tobytes()) is (page not in ("clock", "idle"))


def test_claude_usage_from_an_answer():
    from pcstats.providers.claude import parse
    d = parse({"five_hour": {"utilization": 7.0, "resets_at": "2026-12-30T11:59:59.9+00:00"},
               "seven_day": None})
    at = dt.datetime(2026, 12, 30, 12, tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None)
    assert d == {"session": 7.0, "session_resets": at, "week": None, "week_resets": None}


def test_claude_login_is_checked_and_never_in_errors(tmp_path, monkeypatch):
    from pcstats.providers import claude
    monkeypatch.setattr(claude, "LOGIN", tmp_path / "login.json")
    later, before = (time.time() + 999) * 1000, (time.time() - 999) * 1000
    for value, expires, fine in (("abc", later, True), ("abc", before, False),
                                 ("a\nbc", later, False), (None, later, False)):
        claude.LOGIN.write_text(json.dumps(
            {"claudeAiOauth": {"accessToken": value, "expiresAt": expires}}))
        if fine:
            assert claude.token() == value
        else:
            with pytest.raises(LookupError) as e:
                claude.token()
            assert "bc" not in str(e.value)


def test_claude_login_does_not_follow_a_redirect(tmp_path, monkeypatch):
    from pcstats.providers import claude
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(302)
            self.send_header("Location", "/elsewhere")
            self.end_headers()

        def log_message(self, *a):
            pass

    with http.server.HTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        monkeypatch.setattr(claude, "URL", "http://127.0.0.1:%d/usage" % server.server_port)
        monkeypatch.setattr(claude, "token", lambda: "test")
        with pytest.raises(LookupError, match="302"):
            claude.fetch()
        server.shutdown()
    assert seen == ["/usage"]


def test_claude_usage_is_off_by_default():
    from pcstats.config import Config
    from pcstats.providers import from_config
    assert "claude" not in [p.name for p in from_config(Config())]
    assert "claude" in [p.name for p in from_config(Config(claude_usage=True))]


def test_data_today_survives_restarts_and_starts_over_at_midnight(tmp_path):
    from pcstats.providers.system import Today
    day, boot = [dt.date(2026, 12, 30)], [dt.date(2026, 12, 28)]
    f = tmp_path / "logs" / "net.json"

    def new():
        return Today(f, lambda: day[0], lambda: boot[0])

    t = new()
    assert t.add("eth", [5000, 500]) == [0, 0]          # earlier days are in there
    assert t.add("eth", [5100, 510]) == [100, 10]
    t.save()
    t = new()
    assert t.add("eth", [5300, 520]) == [300, 20]       # the app was closed for a while
    assert t.add("eth", [50, 5]) == [350, 25]           # Windows restarted
    assert t.add("wifi", [9000, 900]) == [350, 25]      # another adapter
    day[0] = dt.date(2026, 12, 31)
    assert t.add("wifi", [9100, 910]) == [0, 0]
    f.write_text("{broken")
    boot[0] = day[0]
    assert new().add("eth", [70, 7]) == [70, 7]         # started today, so it's all from today


def test_programs_add_up_by_name_and_do_not_flip_flop():
    from pcstats.providers.programs import Programs
    now, procs = [0.0], []
    p = Programs(lambda: list(procs), lambda: now[0], cpus=10)
    p._last = 0.0, {}

    def after(**cpu):
        now[0] += 5
        for i, (n, used) in enumerate(cpu.items()):
            old = next((x for x in procs if x[2] == n + ".exe" and x[0] == i), None)
            if old:
                procs.remove(old)
            procs.append((i, 1, n + ".exe", (old[3] if old else 0) + used, 100))
        return [(x["name"], round(x["cpu"])) for x in p.read()["programs"]]

    assert after(node=10, chrome=5) == [("Node", 20), ("Chrome", 10)]
    assert after(node=8, chrome=10) == [("Node", 16), ("Chrome", 20)]
    assert after(node=2, chrome=10) == [("Chrome", 20), ("Node", 4)]
    procs.append((99, 1, "chrome.exe", 5.0, 100))       # a second process, started just now
    top = p.read
    now[0] += 5
    assert [(x["name"], x["ram"]) for x in top()["programs"]][0] == ("Chrome", 200)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows calls")
def test_the_real_process_list_has_this_process():
    import os

    from pcstats.providers.programs import processes
    me = next(p for p in processes() if p[0] == os.getpid())
    assert me[2].lower().startswith("python") and me[3] > 0 and me[4] > 5e6


@pytest.mark.skipif(sys.platform != "win32", reason="Windows calls")
def test_ping_this_pc_and_count_lost_ones(monkeypatch):
    from pcstats.providers.ping import Ping
    p = Ping("127.0.0.1")
    p.open()
    assert p.read()["ms"] is not None and p.read()["lost"] == 0
    monkeypatch.setattr(p, "ask", lambda: None)
    p.read()
    assert p.read() == {"ms": None, "lost": 2}
    p.close()
    p.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows registry")
def test_cpu_temperature_from_hwinfo(monkeypatch):
    from pcstats.providers import hwinfo
    power, temp = ("61.2 W", "61.2"), ("58 °C", "58,0")     # raw may use a comma
    assert hwinfo.cpu_temp({"Core Max": ("70 °C", "70"), "CPU Package": temp}) == 58.0
    for wrong in ({}, {"CPU Package": power}):
        with pytest.raises(LookupError):
            hwinfo.cpu_temp(wrong)
    # values left in the registry by a closed HWiNFO don't count
    monkeypatch.setattr(hwinfo, "reported", lambda: {"CPU Package": temp})
    monkeypatch.setattr(hwinfo, "hwinfo_pid", lambda: 4242)
    alive = [True]
    monkeypatch.setattr(hwinfo.psutil, "pid_exists", lambda pid: alive[0])
    p = hwinfo.CpuTemp()
    p.open()
    assert p.read() == {"temp": 58.0}
    alive[0] = False
    with pytest.raises(LookupError):
        p.read()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows registry")
def test_hwinfo_registry_layout(monkeypatch):
    import uuid
    import winreg

    from pcstats.providers import hwinfo
    path = r"SOFTWARE\pcstats-test-" + uuid.uuid4().hex
    monkeypatch.setattr(hwinfo, "KEY", path)
    assert hwinfo.reported() == {}
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        try:
            for name, value in (("Sensor0", "CPU [#0]: Intel Core i7-14700KF"), ("Label0", "CPU Package"),
                                ("Value0", "58 °C"), ("ValueRaw0", "58")):
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
            assert hwinfo.reported() == {"CPU Package": ("58 °C", "58")}
        finally:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows counters")
def test_unknown_drive_is_an_error_not_a_crash():
    store = Store()
    from pcstats.providers.system import Disk
    p = Disk(["Q:"])
    t = ProviderThread(p, store)
    t.start()
    time.sleep(0.5)
    assert t.is_alive() and store.snapshot().get("disk") is None
    t.stop()
