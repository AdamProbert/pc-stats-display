"""The simulated screen in a desktop window. Mouse clicks are touches."""
import threading
import tkinter as tk

import numpy as np
from PIL import Image, ImageTk

from .mel007 import host
from .transport import Display, TimedSim
from .ui.canvas import HEIGHT, WIDTH, rgb565_to_image
from .ui.skins import SKINS

HELP = "Click = tap   drag = swipe   hold = freeze   |   S look   I idle   H hot (sample)   Z zoom"


def raw_touch(calibration, x, y):
    """The raw reading that the calibration turns into x, y."""
    m = calibration.m
    a, b = np.linalg.solve(m[:, :2], np.array([x, y], float) - m[:, 2])
    return int(round(a)), int(round(b))


class Preview:
    def __init__(self, app, rotation=0, realtime=True, toggle_hot=None, scale=2,
                 is_sample=lambda: False):
        self.is_sample = is_sample
        self.app, self.toggle_hot, self.scale = app, toggle_hot, scale
        self.mouse = (False, 0, 0)
        self.sim = TimedSim(realtime=realtime, touch_script=self._touch)
        self.rotation = rotation
        app.open_display = lambda: Display(host.Mel007(None, ser=self.sim), rotation)

        self.root = tk.Tk()
        self.root.resizable(False, False)
        self.view = tk.Label(self.root, bd=0, cursor="hand2")
        self.view.pack()
        self.status = tk.Label(self.root, anchor="w", font=("Consolas", 10), padx=6, pady=3)
        self.status.pack(fill="x")
        tk.Label(self.root, text=HELP, anchor="w", font=("Segoe UI", 9), padx=6).pack(fill="x")
        self.view.bind("<ButtonPress-1>", lambda e: self._mouse(True, e))
        self.view.bind("<B1-Motion>", lambda e: self._mouse(True, e))
        self.view.bind("<ButtonRelease-1>", lambda e: self._mouse(False, e))
        for key, action in (("s", self.next_skin), ("i", self.idle), ("h", self.hot),
                            ("z", self.zoom)):
            self.root.bind(key, lambda _, a=action: a())
        self._shown = None

    def _touch(self):
        pressed, x, y = self.mouse
        return (True, *raw_touch(self.app.calibration, x, y)) if pressed else (False, 0, 0)

    def _mouse(self, pressed, e):
        x = min(max(e.x // self.scale, 0), WIDTH - 1)
        y = min(max(e.y // self.scale, 0), HEIGHT - 1)
        # The window shows the picture upright, so turn the point the way the panel sits.
        self.mouse = (pressed, *((WIDTH - 1 - x, HEIGHT - 1 - y) if self.rotation else (x, y)))

    def next_skin(self):
        names = list(SKINS)
        ui = self.app.ui
        ui.skin = SKINS[names[(names.index(ui.skin.name) + 1) % len(names)]]
        self.app.redraw.set()

    def idle(self):
        self.app.ui.go("home" if self.app.ui.page == "idle" else "idle")
        self.app.redraw.set()

    def hot(self):
        if self.toggle_hot:
            self.toggle_hot()
            self.app.redraw.set()

    def zoom(self):
        self.scale = self.scale % 3 + 1
        self._shown = None

    def refresh(self):
        fb = np.rot90(self.sim.fb, 2) if self.rotation else self.sim.fb
        if self._shown is None or not np.array_equal(fb, self._shown):
            self._shown = fb.copy()
            im = rgb565_to_image(self._shown).resize(
                (WIDTH * self.scale, HEIGHT * self.scale), Image.Resampling.NEAREST)
            self._photo = ImageTk.PhotoImage(im)
            self.view.configure(image=self._photo)
        ui, last = self.app.ui, self.app.last
        self.root.title("PC stats preview: %s, %s" % (ui.skin.label, ui.page))
        self.status.configure(text=("SAMPLE NUMBERS  " if self.is_sample() else "") +
                              "last update %5.1f KB  %4.0f ms on the wire (estimate)  draw %3.0f ms"
                              % (last["bytes"] / 1000, last["ms"], last["render_ms"]))
        self.root.after(30, self.refresh)

    def run(self):
        worker = threading.Thread(target=self.app.run, name="display", daemon=True)
        worker.start()
        self.refresh()
        self.root.mainloop()
        self.app.stop()
        worker.join(3)
