"""CPU, RAM, network and disk."""
import datetime as dt
import json
import os
import socket
import time

import psutil

from .base import Provider


class Cpu(Provider):
    name = "cpu"

    def open(self):
        psutil.cpu_percent(percpu=True)     # the first call has nothing to compare with

    def read(self):
        cores = psutil.cpu_percent(percpu=True)
        return {"total": sum(cores) / len(cores), "cores": cores}


class Ram(Provider):
    name = "ram"

    def read(self):
        m, s = psutil.virtual_memory(), psutil.swap_memory()
        return {"percent": m.percent, "used": m.total - m.available, "total": m.total,
                "swap_used": s.used, "swap_total": s.total}


def default_adapter():
    """The adapter with the default route. Connecting a UDP socket only picks a
    route, nothing is sent. 192.0.2.1 is reserved for documentation."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))
        address = s.getsockname()[0]
    for nic, addresses in psutil.net_if_addrs().items():
        if any(a.address == address for a in addresses):
            return nic
    raise LookupError("no adapter has the address of the default route")


class Today:
    """Adds up the data of one day. Windows only counts since the last restart,
    so the total is kept in a file."""
    SAVE_S = 60

    def __init__(self, path, today=dt.date.today, booted=None):
        self.path, self._today, self._saved = path, today, float("-inf")
        self._booted = booted or (lambda: dt.date.fromtimestamp(psutil.boot_time()))
        try:
            self._s = json.loads(path.read_text())
            assert {"day", "nic", "last", "total"} <= set(self._s)
        except (OSError, ValueError, AssertionError, TypeError):
            self._s = None

    def add(self, nic, counts):
        """counts: bytes in and out since Windows started. Returns today's."""
        day, s = self._today().isoformat(), self._s
        if s is None:       # first run: only a PC started today knows its whole day
            total = counts if self._booted().isoformat() == day else [0, 0]
        elif s["day"] != day:
            total = [0, 0]
        elif s["nic"] != nic:
            total = s["total"]
        else:               # counters start again after a restart
            total = [t + (c - l if c >= l else c) for t, c, l in zip(s["total"], counts, s["last"])]
        self._s = {"day": day, "nic": nic, "last": list(counts), "total": list(total)}
        if time.monotonic() - self._saved > self.SAVE_S:
            self.save()
        return total

    def save(self):
        if self._s:
            self._saved = time.monotonic()
            self.path.parent.mkdir(exist_ok=True)
            new = self.path.with_suffix(".new")
            new.write_text(json.dumps(self._s))
            os.replace(new, self.path)      # never half a file


class Net(Provider):
    name = "net"

    def __init__(self, adapter="auto", clock=time.monotonic, today=None):
        self.adapter, self._clock, self._day = adapter, clock, today

    def _counters(self):
        return self._clock(), psutil.net_io_counters(pernic=True)[self._nic]

    def open(self):
        self._nic = default_adapter() if self.adapter == "auto" else self.adapter
        self._last = self._counters()
        time.sleep(0.2)

    def read(self):
        (t0, a), (t1, b) = self._last, self._counters()
        self._last = (t1, b)
        gap = max(t1 - t0, 1e-3)
        # counters start again at 0 when an adapter is reset
        out = {"down": max(0, b.bytes_recv - a.bytes_recv) / gap,
               "up": max(0, b.bytes_sent - a.bytes_sent) / gap}
        if self._day:
            out["today_down"], out["today_up"] = self._day.add(
                self._nic, [b.bytes_recv, b.bytes_sent])
        return out

    def close(self):
        if self._day:
            self._day.save()


class Disk(Provider):
    """Only ever looks at the drives in the config."""
    name = "disk"

    def __init__(self, drives=("C:",)):
        self.drives = [d.rstrip("\\/").upper() for d in drives]
        self._counters = None

    def open(self):
        from .pdh import Counters
        self._counters = Counters({
            (way, d): r"\LogicalDisk(%s)\Disk %s Bytes/sec" % (d, way)
            for d in self.drives for way in ("Read", "Write")})
        time.sleep(0.2)

    def read(self):
        v = self._counters.read()
        drives = []
        for d in self.drives:
            u = psutil.disk_usage(d + "\\")
            drives.append({"name": d, "percent": u.percent, "free": u.free})
        return {"read": sum(x for (way, _), x in v.items() if way == "Read"),
                "write": sum(x for (way, _), x in v.items() if way == "Write"),
                "drives": drives}

    def close(self):
        if self._counters:
            self._counters.close()
            self._counters = None
