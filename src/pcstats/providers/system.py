"""CPU, RAM, network and disk."""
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


class Net(Provider):
    name = "net"

    def __init__(self, adapter="auto", clock=time.monotonic):
        self.adapter, self._clock = adapter, clock

    def _counters(self):
        return self._clock(), psutil.net_io_counters(pernic=True)[self._nic]

    def open(self):
        self._nic = default_adapter() if self.adapter == "auto" else self.adapter
        self._last = self._counters()
        time.sleep(0.2)

    def read(self):
        (t0, a), (t1, b) = self._last, self._counters()
        self._last = (t1, b)
        dt = max(t1 - t0, 1e-3)
        # counters start again at 0 when an adapter is reset
        return {"down": max(0, b.bytes_recv - a.bytes_recv) / dt,
                "up": max(0, b.bytes_sent - a.bytes_sent) / dt}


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
