"""The display loop: poll touch, draw, send what changed."""
import logging
import threading
import time

from .mel007 import screen

log = logging.getLogger(__name__)


class App:
    TOUCH_S = 0.02
    RETRY_S = 2.0

    def __init__(self, open_display, ui, get_snapshot, refresh_s=1.0, calibration=None):
        """open_display() returns a Display and may raise while it's unplugged."""
        self.open_display, self.ui, self.get_snapshot = open_display, ui, get_snapshot
        self.refresh_s = refresh_s
        self.calibration = calibration or screen.Calibration()
        self.redraw = threading.Event()     # ask for a repaint from another thread
        self.last = {"bytes": 0, "ms": 0.0, "render_ms": 0.0}
        self._halt = threading.Event()

    def stop(self):
        self._halt.set()

    def draw(self, display):
        t0 = time.perf_counter()
        frame = self.ui.render(self.get_snapshot()).rgb565()
        t1 = time.perf_counter()
        sent = display.show(frame)
        if sent:
            self.last = {"bytes": sent, "ms": (time.perf_counter() - t1) * 1000,
                         "render_ms": (t1 - t0) * 1000}

    def session(self, display):
        """Runs until stopped or the display fails."""
        touches = screen.TouchFilter(self.calibration)
        next_draw = 0.0
        while not self._halt.is_set():
            now = time.monotonic()
            changed = False
            for kind, x, y in touches.feed(*display.touch()):
                changed |= self.ui.touch(kind, *display.to_screen(x, y), now)
            changed |= self.ui.touch("tick", 0, 0, now)
            if self.redraw.is_set():
                self.redraw.clear()
                changed = True
            if changed or now >= next_draw:
                if now >= next_draw:
                    next_draw = now + self.refresh_s
                self.draw(display)
            self._halt.wait(self.TOUCH_S)

    def run(self):
        waiting = False
        while not self._halt.is_set():
            display = None
            try:
                display = self.open_display()
                waiting = False
                log.info("connected: %s", display.version)
                self.session(display)
            except screen.PORT_ERRORS as e:
                if not waiting:
                    log.warning("display not available, will keep trying: %s", e)
                waiting = True
                self._halt.wait(self.RETRY_S)
            finally:
                if display:
                    try:
                        display.dev.close()
                    except screen.PORT_ERRORS:
                        pass
