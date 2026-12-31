"""What the physical buttons do. Actions run one at a time in their own thread,
so a slow one never holds up the display."""
import logging
import queue
import threading

log = logging.getLogger(__name__)

# name -> what the countdown calls it
TITLES = {"monitors": "Switch monitors", "split": "One monitor each",
          "monitors_off": "Monitors off", "voice": "Claude voice"}
NAMES = tuple(TITLES)


def from_config(cfg):
    """name -> function that does it and returns what to show."""
    from . import voice
    from .monitors import INPUTS, Power, Switch
    out = {"voice": voice.start, "monitors_off": Power().toggle}
    if cfg.monitors:
        switch = Switch({n: INPUTS[v] for n, v in cfg.monitors.items()}, cfg.split)
        out |= {"monitors": switch.toggle, "split": switch.split}
    return out


class Actions:
    def __init__(self, keys, actions, say):
        """keys: button number as text -> [short press, long press] by name.
        say(text, count=0) shows a message on the display, or a countdown."""
        self.keys, self.actions, self.say = keys, actions, say
        self._jobs = queue.Queue(maxsize=1)
        self._busy = threading.Event()
        threading.Thread(target=self._work, name="actions", daemon=True).start()

    def press(self, button, kind):
        """Called by the display loop. A press while one is running is ignored."""
        short, long = (list(self.keys.get(str(button), [])) + ["", ""])[:2]
        busy = self._busy.is_set()
        # only when holding it does something else than a short press
        counts = long in self.actions and long != short
        if kind.isdigit():
            if counts and not busy:
                self.say(TITLES[long], int(kind))
            return
        if kind == "late" and counts:
            log.info("button %s let go during the countdown", button)
            if not busy:
                self.say("Cancelled")
            return
        name = {"short": short, "late": short, "long": long}.get(kind, "")
        log.info("button %s %s: %s%s", button, kind, name or "nothing",
                 ", ignored, still busy" if busy and name else "")
        if name not in self.actions or busy:
            return
        self._busy.set()
        self.say("One moment...")
        self._jobs.put_nowait(name)

    def _work(self):
        while True:
            name = self._jobs.get()
            try:
                self.say(self.actions[name]())
            except Exception:
                log.exception("the %s button failed", name)
                self.say("That didn't work")
            finally:
                self._busy.clear()
