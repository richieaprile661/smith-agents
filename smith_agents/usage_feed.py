"""Plan usage as the Claude desktop app reports it to its own sessions.

Every reply the app's sessions receive carries the account's rate-limit
windows. A small mod running inside the app (``mods/smith-usage-feed``) writes
those figures to a file in its data folder, and this module reads that file.
No sign-in, token, or network request is involved, so the reading does not
lapse when Claude Code's sign-in does. Only the figures are written: a window's
name, the percentage used, and when it resets.
"""
import json
import math
from pathlib import Path

MOD = "smith-usage-feed"
FILE = "usage.json"
VERSION = 1
MAX_FILE = 64 * 1024
CLOCK_SLACK_S = 300
POLL_S = 10               # How often the widget looks at the file.
# The app reports only while its sessions run. A reading older than this is
# kept, as the last one known, but no longer counted as live.
LIVE_S = 24 * 3600
# The app's windows, as the widget names them. It reports no per-model limit.
KINDS = {
    "five_hour": ("session", "5h", "Session · 5h"),
    "seven_day": ("weekly", "week", "Week · all"),
}


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def parse(data, now):
    """(metrics, read_at) from the mod's file, or None when it holds no
    reading the widget can show."""
    if not isinstance(data, dict) or data.get("version") != VERSION:
        return None
    written = _number(data.get("updated_at"))
    limits = data.get("rate_limits")
    if written is None or not isinstance(limits, list):
        return None
    read_at = written / 1000.0
    if read_at <= 0 or read_at > now + CLOCK_SLACK_S:
        return None
    metrics = {}
    for limit in limits:
        if not isinstance(limit, dict) or limit.get("kind") not in KINDS:
            continue
        used = _number(limit.get("percent_used"))
        if used is None:
            continue
        key, label, detail = KINDS[limit["kind"]]
        reset = limit.get("resets_at")
        metrics[key] = {
            "key": key, "label": label, "detail": detail,
            "pct": min(100.0, max(0.0, used)), "severity": "normal",
            "resets_at": reset if isinstance(reset, str) else None,
            "active": False, "read_at": read_at, "source": "app",
        }
    ordered = [metrics[key] for key, _, _ in KINDS.values() if key in metrics]
    return (ordered, read_at) if ordered else None


def paths(claude_dir):
    """The mod's file under each name its data folder can have: the folder is
    named after the mod and the marketplace it was installed from."""
    return sorted(Path(claude_dir, "plugins", "data").glob(MOD + "*/" + FILE))


def read(claude_dir, now):
    """The newest reading any copy of the mod has written, or None."""
    best = None
    for path in paths(claude_dir):
        try:
            if path.stat().st_size > MAX_FILE:
                continue
            found = parse(json.loads(path.read_text(encoding="utf-8")), now)
        except (OSError, ValueError):
            continue
        if found and (best is None or found[1] > best[1]):
            best = found
    return best
