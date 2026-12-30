"""Claude session and week usage, as shown by /usage in Claude Code.

Uses the login Claude Code keeps on this PC. It's only read, never written,
renewed or logged, and only sent to api.anthropic.com. The address isn't a
documented one, so it may change. Off unless claude_usage is on in config.toml.
"""
import datetime as dt
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from .base import Provider

URL = "https://api.anthropic.com/api/oauth/usage"
LOGIN = Path.home() / ".claude" / ".credentials.json"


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
        # renewing it here could sign Claude Code out
        raise LookupError("login expired, open Claude")
    return value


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

    def read(self):
        return parse(fetch())
