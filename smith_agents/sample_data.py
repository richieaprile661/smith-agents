"""Deterministic example readings; no account or local transcript access."""
from datetime import datetime, timedelta, timezone
import time


def demo_hermes_agent():
    now = time.time()
    return dict(id="hermes:demo", session_id="demo", provider="hermes", pid=0,
                name="Research notes", cwd="~/Projects/research", entrypoint="hermes-cli",
                state="done", status_detail="Last reply saved", idle=12, since=now - 600,
                model="Hermes model", last_request="Summarize the project notes.",
                latest_message="The notes are organized and the summary is ready.",
                last_tool="read_file", tail=[], permissions=[], sub=False,
                context_tokens=None, context_capacity=None, can_terminate=False,
                active=False, stale=False)


_OPENED = time.time()    # The sample turn starts once, so its clock runs instead of restarting.
_STEPS = ("Read the failing test", "Find where the total is rounded", "Fix the rounding",
          "Run the full suite", "Write up what changed")


def _steps(done, current=None):
    return [{"content": content, "status": "completed" if at < done
             else "in_progress" if at == current else "pending"}
            for at, content in enumerate(_STEPS)]


def demo_sessions():
    """The sample sessions ``--demo`` lists: every figure, with one working
    session part-way through its steps and one finished one, then Hermes."""
    from .core import demo_agents
    rows = demo_agents(all_figures=True)
    progress = {"working": dict(steps=_steps(2, current=2), turn_started=_OPENED - 134),
                "done": dict(steps=_steps(len(_STEPS)), turn_started=_OPENED - 500, turn_ended=_OPENED - 315)}
    for row in rows:
        row.update(progress.pop(row["state"], {}))
    return rows + [demo_hermes_agent()]


def demo_idle():
    """Sample sessions left open in the Claude app, counted the way real ones are."""
    from .app_sessions import DAY, summary
    now = time.time()
    rows = [dict(id="demo-open-%d" % at, title=title, cwd="/demo/" + project, worktree=worktree,
                 last=now - days * DAY, archived=False)
            for at, (title, project, days, worktree) in enumerate((
                ("Fix the rounding in the totals", "storefront", 0, False),
                ("Draft the release notes", "storefront", 0.2, False),
                ("Compare two chart libraries", "dashboards", 0.5, False),
                ("Tidy the import script", "data-tools", 1.5, False),
                ("Explain the cache settings", "storefront", 2.4, False),
                ("Try a darker colour theme", "dashboards", 4, True),
                ("Rename the report columns", "data-tools", 9, False),
                ("Sketch an onboarding page", "storefront", 16, True)))]
    idle = summary(rows, {"demo-open-0"}, now)
    for row in idle["stale"]:
        # A sample session is nowhere in the Claude app: it gets no link into it.
        row.update(host_session=None, entrypoint=None)
    return idle


def demo_payload():
    now = datetime.now(timezone.utc)
    return {"limits": [
        {"kind": "session", "percent": 42, "resets_at": (now + timedelta(hours=2)).isoformat()},
        {"kind": "weekly_all", "percent": 68, "resets_at": (now + timedelta(days=3)).isoformat()},
        {"kind": "weekly_scoped", "percent": 23, "resets_at": (now + timedelta(days=3)).isoformat(),
         "scope": {"model": {"display_name": "Opus"}}},
    ]}


def demo_stats():
    return {"sessions": 12, "turns": 184, "tokens": 1472000, "tools": 73,
            "per_turn": 8000, "projects": 3, "days": 14,
            "spark": [3, 7, 2, 14, 8, 11, 20, 4, 15, 24, 18, 11, 25, 22]}
