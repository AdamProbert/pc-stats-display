"""How readings get into the store without ever holding up the display."""
import logging
import threading

log = logging.getLogger(__name__)


class Provider:
    """One source of numbers. read() returns a flat dict; plain numbers in it
    also get a history. It may block or raise, only its own thread notices."""
    name = ""
    interval = 1.0

    def open(self):
        """Called before the first read and again after an error."""

    def read(self):
        raise NotImplementedError

    def close(self):
        """Release what open() took. Must be safe to call at any time."""


class ProviderThread(threading.Thread):
    MAX_BACKOFF = 60.0

    def __init__(self, provider, store):
        super().__init__(name="provider-" + provider.name, daemon=True)
        self.provider, self.store = provider, store
        self._halt = threading.Event()
        store.expect(provider.name)

    def stop(self):
        self._halt.set()

    def run(self):
        p, opened, failures = self.provider, False, 0
        while not self._halt.is_set():
            wait = p.interval
            try:
                if not opened:
                    p.open()
                    opened = True
                data = p.read()
                # A reading that stops arriving goes blank after a few misses.
                self.store.put(p.name, data, max_age=3 * p.interval + 1)
                if failures:
                    log.info("provider %s works again", p.name)
                failures = 0
            except Exception as e:
                failures += 1
                if failures == 1:
                    log.warning("provider %s failed: %r", p.name, e)
                # a plain LookupError is our own wording, fit for the screen
                self.store.fail(p.name, str(e) if type(e) is LookupError else "see the log")
                opened = False
                self._close()
                wait = min(max(self.MAX_BACKOFF, p.interval),
                           min(p.interval, self.MAX_BACKOFF / 2) * 2 ** min(failures, 10))
            self._halt.wait(wait)
        self._close()

    def _close(self):
        try:
            self.provider.close()
        except Exception as e:
            log.warning("closing %s failed: %r", self.provider.name, e)
