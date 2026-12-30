"""Decides when the picture changes.

Readings come in every second, but the screen shows their average and only
changes every 10 seconds, gliding to the new values. A tile whose numbers leave
the normal range changes more often until they're back.
"""
import math
import time
from collections import defaultdict, deque

from .store import Snapshot
from .ui.pages import DISK_FULL

TILES = {"cpu": ("cpu", "cpu_temp"), "gpu": ("gpu",), "ram": ("ram",), "net": ("net", "ping"),
         "top": ("top",), "disk": ("disk",), "claude": ("claude",)}
SAMPLE_S = 1.0
GLIDE_S, FAST_GLIDE_S = 1.0, 0.5
FRAME_S, FAST_FRAME_S = 0.05, 0.1       # a spiking tile glides all the time, so with fewer steps
SPIKE_S = 5             # over the limit for this long counts as a spike
SETTLE_S = 10           # and it's over after this long back below it
GB = 1024 ** 3


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def mean(values):
    """The average of readings with the same shape. Anything that can't be
    averaged is taken from the last one."""
    last = values[-1]
    if _number(last):
        numbers = [v for v in values if _number(v)]
        return sum(numbers) / len(numbers)
    if isinstance(last, dict):
        same = [v for v in values if isinstance(v, dict)]
        return {k: mean([v[k] for v in same if k in v]) for k in last}
    if isinstance(last, list):
        same = [v for v in values if isinstance(v, list) and len(v) == len(last)]
        return [mean(list(column)) for column in zip(*same)] if last else last
    return last


def blend(a, b, t):
    """From a to b, t = 0..1. Histories (tuples) line up at their newest end."""
    if t >= 1 or a is None:
        return b
    if _number(a) and _number(b):
        return a + (b - a) * t
    if isinstance(a, dict) and isinstance(b, dict):
        return {k: blend(a.get(k), v, t) for k, v in b.items()}
    if isinstance(a, tuple) and isinstance(b, tuple):
        extra = max(0, len(b) - len(a))
        return b[:extra] + tuple(blend(x, y, t) for x, y in
                                 zip(a[max(0, len(a) - len(b)):], b[extra:]))
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [blend(x, y, t) for x, y in zip(a, b)]
    return b


class Watch:
    """How long a value has been at or over a limit. Short dips don't count."""

    def __init__(self, limit, margin):
        self.limit, self.margin = limit, margin
        self.since = self._below = None

    def feed(self, value, now):
        if value is not None and value >= self.limit:
            self.since, self._below = now if self.since is None else self.since, None
        elif value is None or value < self.limit - self.margin:
            self._below = now if self._below is None else self._below
            if now - self._below >= SETTLE_S:
                self.since = None

    def lasted(self, now):
        return -1 if self.since is None else now - self.since


class _Tile:
    def __init__(self):
        self.old = self.new = None
        self.t0 = self.due = 0.0
        self.glide = GLIDE_S
        self.samples = defaultdict(list)

    def at(self, now):
        p = min(1.0, (now - self.t0) / self.glide)
        return blend(self.old, self.new, 1 - (1 - p) ** 3)      # fast start, soft landing


class Pace:
    def __init__(self, live, slow_s=10.0, fast_s=2.0, usage=70, temp=85, clock=time.monotonic):
        """live() returns the Snapshot of this moment."""
        self.live, self.slow_s, self.fast_s, self.clock = live, slow_s, min(fast_s, slow_s), clock
        self._tiles = {name: _Tile() for name in TILES}
        self._hist = defaultdict(lambda: deque(maxlen=120))     # one point per slow_s
        self._fine = defaultdict(lambda: deque(maxlen=120))     # one point per second
        self._hist_samples = defaultdict(list)
        self._hist_due = 0.0
        self._next, self._page, self._now, self._seen = 0.0, None, 0.0, None
        self._spikes = {"cpu": (Watch(usage, 5), Watch(temp, 3)), "ram": (Watch(usage, 2),),
                        "gpu": (Watch(usage, 5), Watch(temp, 3))}
        self._busy = Watch(95, 5)
        self._hot = {"cpu": (Watch(temp, 3), Watch(95, 3)), "gpu": (Watch(temp, 3), Watch(90, 3))}
        self._full = (Watch(90, 2), Watch(95, 2))
        self._alerts = {}
        self._frame, self._notes = 0.0, None

    def _after(self, now, step):
        """The next multiple of step, so that tiles change together."""
        return (math.floor(now / step) + 1) * step

    # ---- called by the display loop ----

    def step(self, now, page):
        """Returns True if the picture may have changed."""
        turned = page != self._page
        self._page, self._now = page, now
        if now >= self._next or turned:
            self._next = now + SAMPLE_S
            changed = self._sample(now, turned)
            # these two show the time
            return changed or turned or page in ("clock", "idle")
        moving = [t.glide for t in self._tiles.values() if now - t.t0 < t.glide + 0.2]
        if not moving or now - self._frame < (FRAME_S if GLIDE_S in moving else FAST_FRAME_S):
            return False
        self._frame = now
        return True

    def snapshot(self):
        data, hist = {}, {}
        for tile in self._tiles.values():
            shown = tile.at(self._now)
            if shown:
                data.update({k: v for k, v in shown["data"].items() if v is not None})
                hist.update(shown["hist"])
        s = self._seen
        return Snapshot(data, hist, s.now, s.p_threads, s._stale, self._alerts)

    # ---- once a second ----

    def _sample(self, now, turned):
        """Returns True if there's something new to draw."""
        s = self._seen = self.live()
        shown_before = [t.t0 for t in self._tiles.values()]
        self._watch(s, now)
        for names in TILES.values():
            for name in names:
                for key, v in (s.get(name) or {}).items():
                    if _number(v):
                        self._hist_samples["%s.%s" % (name, key)].append(v)
                        self._fine["%s.%s" % (name, key)].append(v)
        if not s.get("cpu_temp"):       # shares a graph with the load, so leave a gap
            self._fine["cpu_temp.temp"].append(None)
        if now >= self._hist_due:
            self._hist_due = self._after(now, self.slow_s)
            self._hist_samples["cpu_temp.temp"]
            for key, values in self._hist_samples.items():
                self._hist[key].append(sum(values) / len(values) if values else None)
            self._hist_samples.clear()
        for name, tile in self._tiles.items():
            live = {n: s.get(n) for n in TILES[name]}
            for n, v in live.items():
                if v is None:
                    tile.samples[n].clear()
                else:
                    tile.samples[n].append(v)
            step = self.fast_s if name == self._page or self.spiking("cpu" if name == "top" else name, now) else self.slow_s
            tile.due = min(tile.due, self._after(now, step))
            shown = tile.new and tile.new["data"]
            came_or_went = not shown or any((shown[n] is None) != (v is None)
                                            for n, v in live.items())
            if turned or came_or_went or now >= tile.due:
                tile.glide = FAST_GLIDE_S if step < self.slow_s else GLIDE_S
                self._show(name, tile, live, now, jump=turned)
                tile.due = self._after(now, step)
        notes = self._alerts, {n: (age and age // 60, why) for n, (age, why) in s._stale.items()}
        new = notes != self._notes or shown_before != [t.t0 for t in self._tiles.values()]
        self._notes = notes
        return new

    def _show(self, name, tile, live, now, jump):
        # an open page has the last two minutes second by second, tiles have 10 s steps
        def history(key):
            return tuple((self._fine if name == self._page else self._hist)[key])
        keys = {k for n in TILES[name] for k in
                ("%s.%s" % (n, x) for x, v in (live[n] or {}).items() if _number(v))}
        keys |= set(tile.new["hist"]) if tile.new else set()
        # an average or a glide between two different programs means nothing
        before = None if jump or tile.new is None or name == "top" else tile.at(now)
        tile.new = {"data": {n: v if v is None or name == "top" else mean(tile.samples[n])
                             for n, v in live.items()},
                    "hist": {k: history(k) for k in keys}}
        tile.old, tile.t0 = before, now
        for v in live:
            tile.samples[v].clear()

    def spiking(self, name, now):
        return any(w.lasted(now) >= SPIKE_S for w in self._spikes.get(name, ()))

    def _watch(self, s, now):
        cpu, temp = s.get("cpu") or {}, s.get("cpu_temp") or {}
        gpu, ram = s.get("gpu") or {}, s.get("ram") or {}
        values = {"cpu": (cpu.get("total"), temp.get("temp")), "ram": (ram.get("percent"),),
                  "gpu": (gpu.get("load"), gpu.get("temp"))}
        for name, watches in self._spikes.items():
            for w, v in zip(watches, values[name]):
                w.feed(v, now)
        self._busy.feed(cpu.get("total"), now)
        for w in self._full:
            w.feed(ram.get("percent"), now)
        for name, watches in self._hot.items():
            for w in watches:
                w.feed(values[name][1], now)
        self._alerts = dict(self._find(s, now))

    def _find(self, s, now):
        """tile -> (1 or 2 for how bad, what to say, longest text first)"""
        for name, (warm, hot) in self._hot.items():
            found = []
            if warm.lasted(now) >= 30:
                found.append((2 if hot.lasted(now) >= 30 else 1, ["hot " + lasting(warm.lasted(now))]))
            if name == "cpu" and self._busy.lasted(now) >= 300:
                t = self._busy.lasted(now)
                found.append((2 if t >= 900 else 1, ["busy " + lasting(t)]))
            if found:
                both = ", ".join(texts[0] for _, texts in found)
                worst = max(found, key=lambda f: f[0])
                yield name, (worst[0], [both] + worst[1])
        full, very = (w.lasted(now) >= 60 for w in self._full)
        if full:
            yield "ram", (2 if very else 1, ["nearly full"])
        drives = [d for d in (s.get("disk") or {}).get("drives", ()) if d["percent"] >= DISK_FULL[0]]
        if drives:
            d = max(drives, key=lambda d: d["percent"])
            left = "%.0f GB left" % (d["free"] / GB)
            yield "disk", (2 if d["percent"] >= DISK_FULL[1] else 1, ["%s %s" % (d["name"], left), left])
        if ((s.get("ping") or {}).get("lost") or 0) >= 3:
            yield "net", (2, ["no internet"])
        c = s.get("claude") or {}
        used = [(c[k] or 0, k) for k in ("session", "week") if k in c]
        if used and max(used)[0] >= 80:
            yield "claude", (2 if max(used)[0] >= 95 else 1, [max(used)[1] + " nearly used up"])


def lasting(seconds):
    return ("%d min" % (seconds // 60) if seconds < 3600 else "%d h" % (seconds // 3600)
            ) if seconds >= 60 else "now"
