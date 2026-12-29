"""python -m pcstats [--preview | --calibrate] [--sample] [--skin NAME] [--config FILE]"""
import argparse
import logging
from pathlib import Path

from .app import App
from .calibrate import calibrate
from .config import Config, load
from .mel007 import screen
from .providers import ProviderThread, from_config
from .sample import sample
from .store import Store
from .ui.pages import Ui
from .ui.skins import SKINS, set_pages

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "config.toml"
CALIBRATION = ROOT / "calibration.json"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pcstats")
    ap.add_argument("--preview", action="store_true", help="show a window, no hardware needed")
    ap.add_argument("--calibrate", action="store_true", help="press 5 crosses first, then run")
    ap.add_argument("--sample", action="store_true", help="made-up numbers")
    ap.add_argument("--skin", choices=list(SKINS))
    ap.add_argument("--config", type=Path)
    args = ap.parse_args(argv)
    if args.preview and args.calibrate:
        ap.error("the preview window has no touch to calibrate")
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

    if args.preview:
        from .preview import Preview
        app = App(None, ui, snapshot, cfg.refresh_s)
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
        app = App(lambda: open_display(cfg.port, cfg.rotation), ui, snapshot, cfg.refresh_s, calibration)
        run = app.run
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
