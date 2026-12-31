"""The display loop: poll touch, draw, send what changed."""
import logging
import threading
import time

from .buttons import Buttons
from .mel007 import screen
from .ui.pages import notice

log = logging.getLogger(__name__)


class App:
    TOUCH_S = 0.02
    RETRY_S = 2.0

    def __init__(self, open_display, ui, get_snapshot, refresh_s=1.0, calibration=None, pace=None):
        """open_display() returns a Display and may raise while it's unplugged. With a
        pace that decides when to draw, else it's every refresh_s."""
        self.open_display, self.ui, self.get_snapshot = open_display, ui, get_snapshot
        self.refresh_s, self.pace = refresh_s, pace
        if pace:
            self.get_snapshot = pace.snapshot
        self.calibration = calibration or screen.Calibration()
        self.redraw = threading.Event()     # ask for a repaint from another thread
        self.last = {"bytes": 0, "ms": 0.0, "render_ms": 0.0}
        self.on_button = lambda button, kind: None      # kind: down, short or long
        self.beat = lambda: None            # called while the loop is alive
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
        buttons = Buttons()
        next_draw = 0.0
        self.redraw.set()
        while not self._halt.is_set():
            self.beat()
            now = time.monotonic()
            changed = False
            for kind, x, y in touches.feed(*display.touch()):
                changed |= self.ui.touch(kind, *display.to_screen(x, y), now)
            changed |= self.ui.touch("tick", 0, 0, now)
            if display.has_buttons:
                event = buttons.poll(display.button)
                if event:
                    self.on_button(*event)
            if self.pace:
                changed |= self.pace.step(now, self.ui.page)
            if self.redraw.is_set():
                self.redraw.clear()
                changed = True
            if changed or (not self.pace and now >= next_draw):
                if now >= next_draw:
                    next_draw = now + self.refresh_s
                self.draw(display)
            self._halt.wait(self.TOUCH_S)
        display.show(notice("Stats app closed", "These would be old numbers").rgb565())

    def _say_crashed(self, display):
        """The panel keeps its last picture, so old numbers would look live."""
        try:
            if display:
                display.show(notice("Stats app crashed", "The reason is in the log").rgb565())
        except Exception as e:
            log.warning("couldn't show the crash on the display: %s", e)

    def run(self):
        waiting = False
        while not self._halt.is_set():
            self.beat()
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
            except Exception:
                self._say_crashed(display)
                raise
            finally:
                if display:
                    try:
                        display.dev.close()
                    except screen.PORT_ERRORS:
                        pass
