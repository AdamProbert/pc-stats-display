"""The 3 physical buttons on J1. They need the firmware from flash/buttons.patch.

    python -m pcstats.buttons       shows presses, to try the wiring
"""
import time

from .mel007 import host, screen

CMD_BUTTONS = 0x40
FLAG_BUTTONS = 0x40             # in the ping answer
SINGLE = {0b001: 1, 0b010: 2, 0b100: 3}


def supported(dev):
    """Whether this display has the firmware with buttons."""
    _, flags = dev.ping_raw()
    return bool(flags & FLAG_BUTTONS) and not flags & host.FLAG_BOOTLOADER


def read(dev):
    """0 to 3, the button that's down. Two at once look the same whichever they
    are, so that counts as none."""
    return SINGLE.get(dev.request(CMD_BUTTONS)[0], 0)


class Buttons:
    """Turns readings into presses. feed() returns (button, "down"), then "3",
    "2", "1" and "long" while it's held. Letting go before "2" is "short", after
    that it's "late". Otherwise None."""
    STEADY_S, LONG_S = 0.03, 1.5
    STEPS = ((0.2, "3"), (0.6, "2"), (1.05, "1"), (LONG_S, "long"))

    def __init__(self):
        self.down = 0               # the button we believe is held
        self._raw, self._since = 0, 0.0
        self._t0, self._step = 0.0, 0

    def feed(self, raw, now):
        if raw != self._raw:
            self._raw, self._since = raw, now
        if raw != self.down and now - self._since >= self.STEADY_S:
            was, self.down = self.down, 0
            if was:                 # first let go, a new one follows next time
                if self._step == len(self.STEPS):
                    return None
                return was, "short" if self._step < 2 else "late"
            self.down, self._t0, self._step = raw, now, 0
            return raw, "down"
        if (self.down and raw == self.down and self._step < len(self.STEPS)
                and now - self._t0 >= self.STEPS[self._step][0]):
            self._step += 1
            return self.down, self.STEPS[self._step - 1][1]
        return None

    def poll(self, read, sleep=time.sleep):
        """Like feed(), but stays until a change has settled. Drawing can take
        longer than a quick press, so waiting for the next round could miss it."""
        end = time.monotonic() + 0.1        # a bad contact mustn't stop the display
        event = self.feed(read(), time.monotonic())
        while not event and self._raw != self.down and time.monotonic() < end:
            sleep(0.005)
            event = self.feed(read(), time.monotonic())
        return event


def show_presses(dev):
    """The wiring test: a beep and a big number for every press."""
    dev.fill(0, 0, host.WIDTH, host.HEIGHT, 0)
    dev.text(12, 12, "BUTTON TEST", 4)
    for i, line in enumerate(("1 = RX TO GROUND", "2 = TX TO GROUND", "3 = RX TO TX")):
        dev.text(12, 64 + 26 * i, line, 2, 0x8FF7)
    buttons = Buttons()
    while True:
        event = buttons.feed(read(dev), time.monotonic())
        if event and not event[1].isdigit():
            print("button %d %s" % event, flush=True)
            dev.text(12, 200, "%d %-5s" % event, 8, 0xFFE0)
            if event[1] == "down":
                dev.beep(60, 1500 + 500 * event[0])
        time.sleep(0.01)


def main():
    """Carries on after the display has been unplugged. Ctrl+C stops it."""
    from .ports import open_display
    waiting = False
    while True:
        dev = None
        try:
            dev = open_display().dev
            if not supported(dev):
                print("This display's firmware doesn't know buttons yet.")
                return 1
            waiting = False
            print("ready", flush=True)
            show_presses(dev)
        except KeyboardInterrupt:
            return 0
        except screen.PORT_ERRORS as e:
            if not waiting:
                print("waiting for the display: %s" % e, flush=True)
            waiting = True
            time.sleep(1)
        finally:
            if dev:
                try:
                    dev.close()
                except screen.PORT_ERRORS:
                    pass


if __name__ == "__main__":
    raise SystemExit(main())
