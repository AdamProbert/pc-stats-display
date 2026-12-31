"""Starts a voice chat in the Claude app. voice.ps1 does the work, it takes a
few seconds, so never call this from the display loop."""
import logging
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

SCRIPT = Path(__file__).with_name("voice.ps1")
TIMEOUT_S = 45
SAYS = {
    "started": "Claude is listening",
    "ready": "Voice is ready",              # only with -DryRun
    "busy": "Already in a call",
    "nobutton": "No voice button found",    # the chat is open though
    "nochat": "Claude didn't open",
}


def start(run=subprocess.run):
    """Returns what to show on the display."""
    done = run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                "-File", str(SCRIPT)], capture_output=True, text=True, errors="replace",
               timeout=TIMEOUT_S, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    result = done.stdout.strip()
    if done.returncode or result not in SAYS:
        raise RuntimeError("voice.ps1 failed: " + (done.stderr.strip() or result or "no answer"))
    log.info("voice chat: %s", result)
    return SAYS[result]
