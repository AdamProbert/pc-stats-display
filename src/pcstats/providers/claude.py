"""Claude session and week usage, as shown by /usage in Claude Code.

Uses the login Claude Code keeps on this PC. It's only read, never written or
logged, and only sent to api.anthropic.com. When it has expired, Claude Code is
run once to renew it: the desktop app keeps a login of its own and leaves this
one alone. The address isn't a documented one, so it may change. Off unless
claude_usage is on in config.toml.
"""
import datetime as dt
import json
import logging
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from .base import Provider

log = logging.getLogger(__name__)

URL = "https://api.anthropic.com/api/oauth/usage"
LOGIN = Path.home() / ".claude" / ".credentials.json"
# The smallest request there is. Only a request renews the login, "auth status" doesn't.
ASK = ["-p", "hi", "--model", "haiku", "--safe-mode", "--tools", "", "--no-session-persistence"]
RENEW_EVERY_S = 3600        # each try uses a little of the allowance


class Expired(LookupError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib would send the login along to wherever a redirect points."""

    def redirect_request(self, *args):
        return None


def token():
    login = json.loads(LOGIN.read_text(encoding="utf-8")).get("claudeAiOauth") or {}
    value = login.get("accessToken")
    if not value or not value.isprintable():    # http.client quotes bad headers in its errors
        raise LookupError("no Claude login here")
    if float(login.get("expiresAt") or 0) / 1000 < time.time():
        raise Expired("login expired")
    return value


def renew():
    """Has Claude Code renew its login. Doing that ourselves could sign it out."""
    program = shutil.which("claude") or shutil.which("claude", path=Path.home() / ".local" / "bin")
    if not program:
        raise LookupError("login expired, no Claude Code")
    # Started from a Claude session or with an API key set, it would use that login instead.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CLAUDE", "ANTHROPIC"))}
    try:
        subprocess.run([program, *ASK], env=env, cwd=Path.home(), timeout=120,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("running Claude Code failed: %s", type(e).__name__)


def fetch():
    request = urllib.request.Request(URL, headers={
        "Authorization": "Bearer " + token(), "anthropic-beta": "oauth-2025-04-20",
        "User-Agent": "pc-stats-display"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=10) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as e:
        raise LookupError("Anthropic answered %d" % e.code) from None
    except urllib.error.URLError:
        raise LookupError("can't reach Anthropic") from None


def parse(answer):
    """Percent used and local reset time of both limits."""
    out = {}
    for name, key in (("session", "five_hour"), ("week", "seven_day")):
        limit = answer[key] or {}
        at = limit.get("resets_at")
        if at:      # to the nearest minute, it can come as 11:59:59.9
            at = dt.datetime.fromisoformat(at).astimezone().replace(tzinfo=None)
            at = (at + dt.timedelta(seconds=30)).replace(second=0, microsecond=0)
        out[name] = limit.get("utilization")
        out[name + "_resets"] = at
    return out


class Claude(Provider):
    name, interval = "claude", 600.0

    def __init__(self):
        self._renewed = None

    def read(self):
        try:
            token()
        except Expired:
            self._renew()
        return parse(fetch())

    def _renew(self):
        now = time.monotonic()
        if self._renewed is not None and now - self._renewed < RENEW_EVERY_S:
            return
        self._renewed = now
        renew()
        try:
            token()     # the exit code says nothing about the login
        except Expired:
            raise LookupError("login expired, run claude") from None
        log.info("Claude Code renewed its login")
