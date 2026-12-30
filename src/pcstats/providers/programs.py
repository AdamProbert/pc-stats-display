"""Which programs use the most CPU and memory.

One Windows call returns every process at once. Asking them one by one, like
psutil does, takes far too long when the PC is busy, which is when it matters.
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
_size = 1 << 21          # grows when needed. A call takes 0.4 s here, so no second tries
NAMES = {"msedgewebview2": "Edge WebView", "msedge": "Edge", "chrome-headless-shell": "Headless Chrome",
         "vmmem": "WSL", "vmmemwsl": "WSL", "com.docker.backend": "Docker", "docker desktop": "Docker",
         "code": "VS Code", "svchost": "Windows services", "msmpeng": "Defender",
         "dwm": "Windows desktop", "hwinfo64": "HWiNFO", "fusion360": "Fusion"}


def nice_name(exe):
    base = exe[:-4] if exe.lower().endswith(".exe") else exe
    return NAMES.get(base.lower()) or base[:1].upper() + base[1:]


def processes():
    """[(pid, created, name, CPU seconds, private bytes)], 64-bit Windows."""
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


class Programs(Provider):
    """Programs with several processes count as one."""
    name, interval = "top", 10.0

    def __init__(self, read=processes, clock=time.monotonic, cpus=None):
        self._read, self._clock, self._cpus = read, clock, cpus or os.cpu_count()
        self._leader = None

    def open(self):
        self._last = self._clock(), {p[:2]: p[3] for p in self._read()}
        time.sleep(1)

    def read(self):
        now, found = self._clock(), self._read()
        t0, before = self._last
        self._last = now, {p[:2]: p[3] for p in found}
        cpu, ram = defaultdict(float), defaultdict(int)
        for pid, created, name, used, private in found:
            name = nice_name(name)
            cpu[name] += max(0.0, used - before.get((pid, created), 0.0))
            ram[name] += private
        scale = 100 / max(now - t0, 0.1) / self._cpus
        order = sorted(cpu, key=lambda n: (cpu[n], ram[n]), reverse=True)
        # two programs that are about as busy shouldn't keep swapping places
        if self._leader in cpu and cpu[self._leader] >= 0.7 * cpu[order[0]]:
            order.remove(self._leader)
            order.insert(0, self._leader)
        self._leader = order[0]
        return {"programs": [{"name": n, "cpu": min(100.0, cpu[n] * scale), "ram": ram[n]}
                             for n in order[:KEEP]]}
