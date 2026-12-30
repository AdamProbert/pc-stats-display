"""The latest reading of each provider, plus short histories."""
import datetime as dt
import threading
import time
from collections import defaultdict, deque

HISTORY = 120


class Snapshot:
    """What the pages draw from. Fixed once made."""

    def __init__(self, data, histories, now=None, p_threads=16, stale=None, alerts=None):
        self.alerts = alerts or {}      # tile -> (1 or 2, texts), see pace.py
        self._stale = stale or {}
        self._data, self._hist = data, histories
        self.now = now or dt.datetime.now()
        self.p_threads = p_threads

    def get(self, name):
        """The reading, or None if it's missing or too old."""
        return self._data.get(name)

    def stale(self, name):
        """None while all is well, else (seconds since the last reading or None
        if there never was one, why)."""
        return self._stale.get(name)

    def history(self, name):
        return self._hist.get(name, ())


class Store:
    QUIET_S = 10        # nobody needs to hear about shorter gaps

    def __init__(self, p_threads=16, clock=time.monotonic):
        self._lock = threading.Lock()
        self._latest = {}           # name -> (time, max age, data)
        self._since = {}            # name -> when we started waiting for it
        self._why = {}              # name -> why the last try failed
        self._hist = defaultdict(lambda: deque(maxlen=HISTORY))
        self._clock = clock
        self.p_threads = p_threads

    def expect(self, name):
        with self._lock:
            self._since[name] = self._clock()

    def fail(self, name, why):
        with self._lock:
            self._why[name] = why

    def _stale(self, t):
        out = {}
        for name in {*self._since, *self._latest}:
            at, max_age, _ = self._latest.get(name, (None, 0, None))
            age = t - (self._since[name] if at is None else at)
            if age > max(self.QUIET_S, max_age / 2):
                out[name] = (None if at is None else age, self._why.get(name, "no answer"))
        return out

    def put(self, name, data, max_age):
        with self._lock:
            self._why.pop(name, None)
            self._latest[name] = (self._clock(), max_age, data)
            for key, v in data.items():
                if isinstance(v, (int, float)):
                    self._hist["%s.%s" % (name, key)].append(v)

    def snapshot(self):
        t = self._clock()
        with self._lock:
            return Snapshot({n: d for n, (at, age, d) in self._latest.items() if t - at <= age},
                            {k: tuple(v) for k, v in self._hist.items()},
                            p_threads=self.p_threads, stale=self._stale(t))
