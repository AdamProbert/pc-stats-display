"""The latest reading of each provider, plus short histories."""
import datetime as dt
import threading
import time
from collections import defaultdict, deque

HISTORY = 120


class Snapshot:
    """What the pages draw from. Fixed once made."""

    def __init__(self, data, histories, now=None, p_threads=16):
        self._data, self._hist = data, histories
        self.now = now or dt.datetime.now()
        self.p_threads = p_threads

    def get(self, name):
        """The reading, or None if it's missing or too old."""
        return self._data.get(name)

    def history(self, name):
        return self._hist.get(name, ())


class Store:
    def __init__(self, p_threads=16, clock=time.monotonic):
        self._lock = threading.Lock()
        self._latest = {}           # name -> (time, max age, data)
        self._hist = defaultdict(lambda: deque(maxlen=HISTORY))
        self._clock = clock
        self.p_threads = p_threads

    def put(self, name, data, max_age):
        with self._lock:
            self._latest[name] = (self._clock(), max_age, data)
            for key, v in data.items():
                if isinstance(v, (int, float)):
                    self._hist["%s.%s" % (name, key)].append(v)

    def snapshot(self):
        t = self._clock()
        with self._lock:
            return Snapshot({n: d for n, (at, age, d) in self._latest.items() if t - at <= age},
                            {k: tuple(v) for k, v in self._hist.items()},
                            p_threads=self.p_threads)
