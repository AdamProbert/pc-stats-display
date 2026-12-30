"""Keeps the app running without a window: starts it, writes what it says to a
log file and starts it again when it dies.

The app is a separate process, so even a hard crash can be logged. It holds the
other end of a pipe and stops when this process is gone.
"""
import logging
import logging.handlers
import os
import subprocess
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "logs" / "pcstats.log"
PID = ROOT / "logs" / "pcstats.pid"
FIRST_WAIT_S, MAX_WAIT_S = 2, 60
GOOD_RUN_S = 300            # after this long the next crash counts as the first


def running():
    """The background process that's already there, or None."""
    try:
        p = psutil.Process(int(PID.read_text()))
        return p if "--background" in p.cmdline() else None
    except (OSError, ValueError, psutil.Error):
        return None


def app_command(extra=()):
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":    # that one has no output to log
        python = python.with_name("python.exe")
    return [str(python), str(ROOT / "src"), "--supervised", *extra]


def supervise(command, write, sleep=time.sleep, clock=time.monotonic):
    """Runs the command until it ends by itself with exit code 0."""
    wait = FIRST_WAIT_S
    while True:
        started = clock()
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, cwd=ROOT, text=True, encoding="utf-8",
                              errors="replace",
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as app:
            for line in app.stdout:
                write(line.rstrip())
        if app.returncode == 0:
            write(stamp("the app was closed"))
            return
        if clock() - started > GOOD_RUN_S:
            wait = FIRST_WAIT_S
        write(stamp("the app stopped unexpectedly (exit code 0x%X), starting it again in %d s"
                    % (app.returncode & 0xFFFFFFFF, wait), "ERROR"))
        sleep(wait)
        wait = min(wait * 2, MAX_WAIT_S)


def stamp(text, level="INFO"):
    return "%s %s %s" % (time.strftime("%Y-%m-%d %H:%M:%S,000"), level, text)


def run(extra=()):
    if running():
        return
    LOG.parent.mkdir(exist_ok=True)
    PID.write_text(str(os.getpid()))
    handler = logging.handlers.RotatingFileHandler(LOG, maxBytes=1_000_000, backupCount=3,
                                                   encoding="utf-8")
    log = logging.Logger("background")
    log.addHandler(handler)
    log.info(stamp("starting"))
    try:
        supervise(app_command(extra), log.info)
    except Exception:
        log.exception(stamp("the background process failed", "ERROR"))
        raise


def stop():
    p = running()
    if p:
        p.terminate()
        p.wait(10)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(stamp("stopped with --stop") + "\n")
    return bool(p)
