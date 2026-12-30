import sys
import threading
import time

import pytest

from pcstats.providers.base import Provider, ProviderThread
from pcstats.sample import sample
from pcstats.store import Snapshot, Store
from pcstats.ui.pages import PAGES, Ui, rate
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
