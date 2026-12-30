"""Which programs use the most CPU and memory.

Each process is opened once and kept open, after that its CPU time costs a few
microseconds. Windows doesn't let us open its own processes, what they use is
the rest of the total. Only when that's the most is every process listed, to find
out who it is. That call also returns all threads and can take 0.5 s, so it's
made once in a while.
"""
import ctypes
import os
import struct
import time
from collections import defaultdict

from .base import Provider

SYSTEM_PROCESS_INFORMATION = 5
STATUS_INFO_LENGTH_MISMATCH = 0xC0000004
KEEP = 6
HIDDEN = "Windows"      # what we can't open
HIDDEN_PCT = 5          # below this it isn't worth the long list
LIST_WAIT_S, LIST_COST = 60, 1 / 200     # at least this apart, and at most this much of one CPU
SLOW_S, SLOW_WAIT_S = 0.005, 60     # a process that answers slower is asked less often
_size = 1 << 21         # grows when needed, so the long list is rarely asked for twice
NAMES = {"msedgewebview2": "Edge WebView", "msedge": "Edge", "chrome-headless-shell": "Headless Chrome",
         "vmmem": "WSL", "vmmemwsl": "WSL", "com.docker.backend": "Docker", "docker desktop": "Docker",
         "code": "VS Code", "svchost": "Windows services", "msmpeng": "Defender",
         "dwm": "Windows desktop", "hwinfo64": "HWiNFO", "fusion360": "Fusion"}


def nice_name(exe):
    base = exe[:-4] if exe.lower().endswith(".exe") else exe
    return NAMES.get(base.lower()) or base[:1].upper() + base[1:]


def processes():
    """The long list: [(pid, created, name, CPU seconds, private bytes)], 64-bit Windows."""
    ntdll = ctypes.WinDLL("ntdll")
    query = ntdll.NtQuerySystemInformation
    query.argtypes = [ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
    query.restype = ctypes.c_ulong
    global _size
    need = ctypes.c_ulong()
    while True:
        buf = ctypes.create_string_buffer(_size)
        status = query(SYSTEM_PROCESS_INFORMATION, buf, _size, ctypes.byref(need))
        if status != STATUS_INFO_LENGTH_MISMATCH:
            break
        _size = need.value + (1 << 19)      # more may have started meanwhile
    if status:
        raise OSError("NtQuerySystemInformation 0x%08x" % status)
    out, at, start = [], 0, ctypes.addressof(buf)
    while True:
        step, _, private = struct.unpack_from("<IIq", buf, at)
        created, user, kernel = struct.unpack_from("<qqq", buf, at + 32)
        length, _, name = struct.unpack_from("<HH4xQ", buf, at + 56)
        pid, = struct.unpack_from("<Q", buf, at + 80)
        if pid:                             # 0 is idle time
            text = ctypes.wstring_at(name, length // 2) if name and start <= name < start + _size else "?"
            out.append((pid, created, text, (user + kernel) / 1e7, private))
        if not step:
            return out
        at += step


class Visible:
    """The processes we may open."""

    def __init__(self):
        k = self._k = ctypes.WinDLL("kernel32")
        k.OpenProcess.restype = ctypes.c_void_p
        k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        k.GetProcessTimes.argtypes = [ctypes.c_void_p] * 5
        k.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
        k.K32EnumProcesses.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
        k.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                                                 ctypes.c_wchar_p, ctypes.c_void_p]
        k.GetSystemTimes.argtypes = [ctypes.c_void_p] * 3
        self._open, self._denied, self._last = {}, set(), None

    def _pids(self):
        pids, got = (ctypes.c_uint32 * 16384)(), ctypes.c_uint32()
        self._k.K32EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(got))
        return set(pids[:got.value // 4]) - {0}

    def _used(self, handle):
        times = (ctypes.c_int64 * 4)()
        at = ctypes.addressof(times)
        self._k.GetProcessTimes(handle, at, at + 8, at + 16, at + 24)
        return (times[2] + times[3]) / 1e7

    def _private(self, handle):
        m = (ctypes.c_uint64 * 12)()
        for size, field in ((96, 10), (80, 9)):     # before Windows 11 only the second works
            ctypes.cast(m, ctypes.POINTER(ctypes.c_uint32))[0] = size
            if self._k.K32GetProcessMemoryInfo(handle, m, size):
                return m[field]
        return 0

    def total(self):
        """(busy, all) CPU seconds of the PC so far."""
        idle, kernel, user = (ctypes.c_int64() for _ in range(3))
        self._k.GetSystemTimes(*map(ctypes.byref, (idle, kernel, user)))
        everything = kernel.value + user.value      # kernel includes idle
        return (everything - idle.value) / 1e7, everything / 1e7

    def read(self, now):
        """[(name, CPU seconds per second, private bytes)] since the last call."""
        pids, first, out = self._pids(), self._last is None, []
        since = now if first else self._last
        self._last = now
        self._denied &= pids
        for pid in pids - self._open.keys() - self._denied:
            handle = self._k.OpenProcess(0x1000, False, pid)    # limited information only
            if not handle:
                self._denied.add(pid)
                continue
            path, n = ctypes.create_unicode_buffer(1024), ctypes.c_uint32(1024)
            self._k.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(n))
            name = nice_name(path.value.rsplit("\\", 1)[-1] or "?")
            # handle, name, CPU time then, when that was, not before, last rate
            self._open[pid] = [handle, name, self._used(handle) if first else 0.0, since, 0.0, 0.0]
        for pid, p in list(self._open.items()):
            handle, name, used, then, wait, rate = p
            if now >= wait and now > then:
                t0 = time.perf_counter()
                new = self._used(handle)
                if time.perf_counter() - t0 > SLOW_S:
                    p[4] = now + SLOW_WAIT_S
                rate = max(0.0, new - used) / (now - then)
                p[2], p[3], p[5] = new, now, rate
            out.append((name, rate, self._private(handle)))
            if pid not in pids:         # ended, that was its last bit
                self._k.CloseHandle(handle)
                del self._open[pid]
        return out

    def close(self):
        for p in self._open.values():
            self._k.CloseHandle(p[0])
        self._open.clear()
        self._last = None


class Programs(Provider):
    """Programs with several processes count as one."""
    name, interval = "top", 10.0

    def __init__(self, visible=None, listing=processes, clock=time.monotonic, cpus=None):
        self._visible, self._listing, self._clock = visible, listing, clock
        self._cpus = cpus or os.cpu_count()
        self._leader = self._list = None
        self._hidden, self._list_due = (HIDDEN, 1.0, 0), float("-inf")    # name, its part, memory

    def open(self):
        self._visible = self._visible or Visible()
        self._visible.read(self._clock())
        self._total = self._visible.total()
        self._list = None
        time.sleep(1)

    def close(self):
        if self._visible:
            self._visible.close()

    def _find_hidden(self, now, seen):
        """Works out which program is behind what we can't see. It takes two
        lists to compare, the second one read() after the first."""
        if now < self._list_due:
            return
        t0 = time.perf_counter()
        found, before = self._listing(), self._list
        cost = time.perf_counter() - t0
        self._list = {p[:2]: p[3] for p in found}
        if before is None:
            return
        cpu, ram = self._sum([(nice_name(name), max(0.0, u - before.get((pid, created), 0.0)), private)
                              for pid, created, name, u, private in found])
        cpu = {n: v for n, v in cpu.items() if n not in seen}
        name = max(cpu, key=cpu.get, default=None)
        if name and cpu[name]:
            self._hidden = name, cpu[name] / sum(cpu.values()), ram[name]
        self._list, self._list_due = None, now + max(LIST_WAIT_S, 2 * cost / LIST_COST)

    def read(self):
        now = self._clock()
        found = self._visible.read(now)
        cpu, ram = self._sum(found)
        busy, every = self._visible.total()
        share = (busy - self._total[0]) / max(every - self._total[1], 1e-6)
        self._total = busy, every
        hidden = share * self._cpus - sum(cpu.values())
        if hidden * 100 / self._cpus >= HIDDEN_PCT and hidden > max(cpu.values(), default=0):
            self._find_hidden(now, set(cpu))
            name, part, private = self._hidden
            cpu[name] += hidden * part
            ram[name] += private
        else:
            self._list = None
        if not cpu:
            return {"programs": []}
        order = sorted(cpu, key=lambda n: (cpu[n], ram[n]), reverse=True)
        # two programs that are about as busy shouldn't keep swapping places
        if self._leader in cpu and cpu[self._leader] >= 0.7 * cpu[order[0]]:
            order.remove(self._leader)
            order.insert(0, self._leader)
        self._leader = order[0]
        return {"programs": [{"name": n, "cpu": min(100.0, cpu[n] * 100 / self._cpus), "ram": ram[n]}
                             for n in order[:KEEP]]}

    @staticmethod
    def _sum(found):
        cpu, ram = defaultdict(float), defaultdict(int)
        for name, rate, private in found:
            cpu[name] += rate
            ram[name] += private
        return cpu, ram
