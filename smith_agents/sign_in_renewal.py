"""Have Claude Code renew its own sign-in.

Claude Code's sign-in is good for some hours and Claude Code renews it whenever
it runs. On a computer where Claude is used only through the desktop app it is
never run, so the sign-in lapses and the readings that need it (a model's own
weekly limit, extra-usage credits) stop.

With the switch on, the widget runs Claude Code once when the usage endpoint
turns the sign-in down. Claude Code does the renewing, in its own store. The
widget still never reads, renews, copies or logs the token: it starts a
program and learns only whether that program ended well.

The run asks for a one-word answer from the smallest model, with no tools, no
MCP servers and nothing saved. It counts against the plan like any other
message, which is why it is off until it is switched on.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

GAP_S = 3600             # The least time between two runs, whatever the first one did.
TIMEOUT_S = 90
FOLDER = "sign-in-renewal"   # The run's working folder, inside the widget's settings folder.
# --bare is left out on purpose: it never reads the saved sign-in.
ARGUMENTS = ["-p", "Reply with the single word: ok", "--model", "haiku",
             "--no-session-persistence", "--tools", "", "--strict-mcp-config",
             "--disable-slash-commands"]
# What the log says for each outcome. Nothing Claude Code prints is kept.
SAID = {
    "ran": "asked Claude Code to renew it",
    "failed": "Claude Code could not renew it",
    "timeout": "Claude Code did not answer in time",
    "missing": "Claude Code was not found",
}


def _usual_places():
    """Where Claude Code is installed when the widget's PATH does not have it:
    an app opened from the Finder gets the system's short PATH."""
    home = Path.home()
    if sys.platform == "win32":
        return [home / ".local" / "bin" / "claude.exe"]
    return [home / ".local/bin/claude", Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude")]


def executable():
    """Claude Code's program, or None. A script shim is not one: it needs a
    shell, and nothing here goes through a shell."""
    found = shutil.which("claude")
    if found and Path(found).suffix.lower() not in (".cmd", ".bat", ".ps1"):
        return found
    for path in _usual_places():
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    return None


def environment(base=None):
    """The environment for the run, without anything that says which account
    or route to use. An API key left there would be used, and billed, in place
    of the sign-in; a parent session's route would bypass it."""
    base = os.environ if base is None else base
    return {name: value for name, value in base.items()
            if not name.upper().startswith(("ANTHROPIC_", "CLAUDE"))}


def renew(folder):
    """Run Claude Code once from ``folder``. Returns a key of ``SAID``."""
    program = executable()
    if program is None:
        return "missing"
    try:
        os.makedirs(folder, exist_ok=True)
        done = subprocess.run(
            [program] + ARGUMENTS, cwd=folder, env=environment(), timeout=TIMEOUT_S,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
    except subprocess.TimeoutExpired:
        return "timeout"
    except OSError:
        return "failed"
    return "ran" if done.returncode == 0 else "failed"
