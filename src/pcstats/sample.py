"""Made-up readings for mock-ups, tests and `--sample`. Always the same."""
import datetime as dt
import math
import random

from .store import Snapshot

GB = 1024 ** 3


def sample(kind="normal"):
    rnd = random.Random(7)
    hot = kind == "hot"
    base = 91 if hot else 34
    cores = [min(100, max(1, base + rnd.gauss(0, 7 if hot else 20) - (0 if i < 16 or hot else 14)))
             for i in range(28)]
    total = sum(cores) / 28

    def wave(mid, amp, end, step=0.31):
        v = [max(0, mid + amp * math.sin(i * step) + rnd.gauss(0, amp / 4)) for i in range(119)]
        return tuple(v) + (end,)

    data = {
        "cpu": {"total": total, "cores": cores},
        "cpu_temp": {"temp": 88.0 if hot else 58.0},
        "claude": {"session": 62.0, "session_resets": dt.datetime(2026, 12, 29, 16, 0),
                   "week": 31.0, "week_resets": dt.datetime(2027, 1, 4, 12, 0)},
        "ram": {"percent": 41.0, "used": 26.3 * GB, "total": 63.8 * GB,
                "swap_used": 1.2 * GB, "swap_total": 4 * GB},
        "net": {"down": 12.4e6, "up": 0.84e6, "today_down": 8.2e9, "today_up": 1.1e9},
        "ping": {"ms": 14.0, "lost": 0},
        "top": {"programs": [{"name": n, "cpu": c, "ram": r * GB} for n, c, r in (
            ("Docker", 61.0 if hot else 12.0, 9.4), ("Chrome", 4.1, 3.2), ("VS Code", 2.6, 2.1),
            ("Claude", 1.9, 1.4), ("Windows services", 0.8, 1.1), ("Defender", 0.3, 0.2))]},
        "disk": {"read": 118e6, "write": 3.2e6,
                 "drives": [{"name": "C:", "percent": 62.0, "free": 354 * GB},
                            {"name": "E:", "percent": 87.0, "free": 242 * GB}]},
        "gpu": {"load": 98.0 if hot else 57.0, "temp": 83.0 if hot else 61.0,
                "mem_used": (9.4 if hot else 6.1) * GB, "mem_total": 10 * GB},
    }
    hist = {"cpu.total": wave(base, 12, total), "ram.percent": wave(40, 2, 41),
            "cpu_temp.temp": wave(86 if hot else 56, 5, 88 if hot else 58, 0.2),
            "net.down": wave(9e6, 7e6, 12.4e6), "net.up": wave(6e5, 4e5, 8.4e5, 0.5),
            "disk.read": wave(6e7, 6e7, 1.18e8, 0.8), "disk.write": wave(5e6, 5e6, 3.2e6, 0.9),
            "gpu.load": wave(94 if hot else 50, 5 if hot else 22, data["gpu"]["load"])}
    return Snapshot(data, hist, dt.datetime(2026, 12, 29, 14, 5))
