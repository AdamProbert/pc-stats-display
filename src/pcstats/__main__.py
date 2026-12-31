"""python -m pcstats [--preview | --calibrate | --background | --stop] [--sample] [--skin NAME] [--config FILE]"""
import argparse
import faulthandler
import logging
import os
import threading
import time
from pathlib import Path

from . import actions, background
from .app import App
from .calibrate import calibrate
from .config import Config, load
from .mel007 import screen
from .pace import Pace
from .providers import ProviderThread, from_config
from .sample import sample
from .store import Store
from .ui.pages import Ui
from .ui.skins import SKINS, set_pages

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "config.toml"
CALIBRATION = ROOT / "calibration.json"


def supervise_me(app, stalled_s=60):
    """Stop when the background process goes away, and if the loop hangs, log
    what every thread was doing and exit so it gets started again."""
    faulthandler.enable()
    armed = [0.0]

    def beat():
        if time.monotonic() - armed[0] > stalled_s / 12:
            armed[0] = time.monotonic()
            faulthandler.dump_traceback_later(stalled_s, exit=True)

    def watch():
        # Returns once the other end is gone. Not sys.stdin: Python crashes on exit
        # when a thread is still waiting in there.
        os.read(0, 1)
        app.stop()
        time.sleep(5)
        os._exit(0)

    app.beat = beat
    threading.Thread(target=watch, name="parent", daemon=True).start()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pcstats")
    ap.add_argument("--preview", action="store_true", help="show a window, no hardware needed")
    ap.add_argument("--calibrate", action="store_true", help="press 5 crosses first, then run")
    ap.add_argument("--background", action="store_true",
                    help="no window, restarts after a crash, logs to logs/pcstats.log")
    ap.add_argument("--stop", action="store_true", help="stop the one in the background")
    ap.add_argument("--supervised", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--sample", action="store_true", help="made-up numbers")
    ap.add_argument("--skin", choices=list(SKINS))
    ap.add_argument("--config", type=Path)
    args = ap.parse_args(argv)
    if args.preview and args.calibrate:
        ap.error("the preview window has no touch to calibrate")
    if args.stop:
        print("stopped" if background.stop() else "it wasn't running in the background")
        return
    if args.background:
        extra = ["--sample"] * args.sample + (["--skin", args.skin] if args.skin else [])
        background.run(extra + (["--config", str(args.config.resolve())] if args.config else []))
        return
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    path = args.config or DEFAULT_CONFIG
    cfg = load(path) if args.config or path.exists() else Config()
    set_pages(cfg.pages)
    ui = Ui(SKINS[args.skin or cfg.skin], order=cfg.pages)
    store = Store(cfg.p_threads)
    threads = [] if args.sample else [ProviderThread(p, store) for p in from_config(cfg)]
    kind = {"now": "normal" if args.sample else None}

    def snapshot():
        return sample(kind["now"]) if kind["now"] else store.snapshot()

    def toggle_hot():
        kind["now"] = ("normal" if args.sample else None) if kind["now"] == "hot" else "hot"

    pace = Pace(snapshot, cfg.refresh_s, cfg.busy_refresh_s, cfg.normal_usage, cfg.normal_temp)
    if args.preview:
        from .preview import Preview
        app = App(None, ui, snapshot, cfg.refresh_s, pace=pace)
        run = Preview(app, cfg.rotation, toggle_hot=toggle_hot,
                      is_sample=lambda: bool(kind["now"])).run
    else:
        from .ports import open_display
        if args.calibrate:
            display = open_display(cfg.port, cfg.rotation)
            try:
                calibrate(display, CALIBRATION)
            finally:
                display.dev.close()
        calibration, found = screen.Calibration.load(CALIBRATION)
        if not found:
            logging.warning("touch isn't calibrated, run this once with --calibrate")
        app = App(lambda: open_display(cfg.port, cfg.rotation), ui, snapshot, cfg.refresh_s,
                  calibration, pace)
        run = app.run
        if args.supervised:
            supervise_me(app)

    def say(text, count=0):
        ui.say(text, time.monotonic() + (1 if count else 3), count)
        app.redraw.set()

    app.on_button = actions.Actions(cfg.buttons, actions.from_config(cfg), say).press
    for t in threads:
        t.start()
    try:
        run()
    except KeyboardInterrupt:
        app.stop()
    finally:
        for t in threads:
            t.stop()


if __name__ == "__main__":
    main()
