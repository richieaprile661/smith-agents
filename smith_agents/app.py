"""Shared application controller and command-line entry point."""
import argparse
import faulthandler
import signal
import json
import os
import random
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime
from . import core, allowance_log, artwork, figure_actions, portraits, tucked, codex_usage, hermes_usage, hermes_account
from . import deepseek_account, deepseek_usage, sign_in_renewal, usage_feed
from .runtime import backend
from .permissions import answer_permission
from .core import (
    AGENT_FRAME_MS,
    APP_NAME,
    BAR_H,
    CONFIG_DIR,
    CONFIG_PATH,
    CONSOLE_W,
    DEFAULTS,
    DOCKS,
    IDLE_REFRESH_MS,
    MAX_BACKOFF_S,
    SHADOW_PAD,
    TAB_H,
    THEMES,
    THEME_NAME,
    TUCK_FRAME_MS,
    TUCK_STEP,
    UsageError,
    ZOOM,
    active_projects,
    build_metrics,
    build_spend,
    build_stats,
    choose_front,
    decorate_agents,
    demo_agents,
    fetch_usage,
    list_agents,
    load_cache,
    log_line,
    next_bar_mode,
    px,
    raise_agent_window,
    hide_agent_window,
    render_console,
    render_tray,
    save_cache,
    session_metric,
    terminate_agent,
)

platform = backend()

class SmithAgentsWidget:
    def __init__(self, demo=False):
        self.demo = demo
        self.config = self._load_config()
        if demo:
            self.config.update(demo_figures=True, visible=True)
        self.lock = threading.Lock()
        self.metrics = []
        self.spend = None
        self.plan = None
        self.active = []
        self.error = None
        self.updated_at = None
        self.feed = None            # (readings, read_at) from the Claude app's sessions
        self.cached_at = 0
        self.phase = 0
        self.tuck_anim = 1.0 if self.config["tucked"] else 0.0
        self.stopping = threading.Event()
        self.wake = threading.Event()
        self.codex_wake = threading.Event()
        self.hermes_wake = threading.Event()
        self.hermes_data = {'sessions': [], 'error': 'Loading Hermes usage…'}
        # The Nous balance behind Hermes, and real spend measured from it.
        self.hermes_account = {'reading': None, 'spend': None, 'updated': None, 'error': None}
        self.hermes_spend = hermes_account.Spend()
        self.hermes_session_id = None
        self.hermes_model_index = 0
        self.deepseek_wake = threading.Event()
        self.deepseek_data = {'sessions': [], 'error': 'Loading DeepSeek usage…'}
        self.deepseek_session_id = None
        self.deepseek_model_index = 0
        # The DeepSeek balance, and real spend measured from it.
        self.deepseek_account = {'reading': None, 'spend': None, 'updated': None, 'error': None}
        self.deepseek_spend = hermes_account.Spend()
        self._drag = None
        self._tray_cache = None
        self._tick_job = None
        self._last_paint_error = None
        self._paint_xy = (0, 0)
        self._bar_size = (CONSOLE_W + SHADOW_PAD * 2, BAR_H + SHADOW_PAD * 2)
        self.stats = {}
        self.codex_data = {"metrics": [], "stats": codex_usage.build_stats({}), "credits": None,
                           "usage_error": "Loading Codex usage…", "stats_error": "Loading Codex stats…"}
        if not demo:
            try:
                with open(os.path.join(CONFIG_DIR, "codex-usage.json"), encoding="utf-8") as handle:
                    cached = json.load(handle)
                if isinstance(cached.get("metrics"), list) and isinstance(cached.get("stats"), dict):
                    self.codex_data.update(cached, usage_error="Cached Codex reading · refreshing…",
                                           stats_error="Cached Codex reading · refreshing…")
            except (OSError, ValueError, TypeError, AttributeError):
                pass
        self.agents = []
        self.agent_rows = []            # (kind, box, agent) in window coords
        self.agent_open = None          # the one row whose drawer is open
        self.idle = None                # sessions left open in the Claude app, counted
        self.idle_open = False
        self._pending_idle = None
        self._agent_scroll = 0
        self._agent_scroll_max = 0
        self._confirm_kill = None
        self._agents_scan = 0.0
        self._agent_scan_running = False
        self._pending_agents = None
        self._figure_timeline = figure_actions.Timeline()
        self._figure_assignments = artwork.FigureAssignments()
        self._portrait_assignments = portraits.Assignments()
        self._portrait_clock = portraits.Clock()
        self._reduced_motion = (False, None)
        self._peek_order = tucked.AgentOrder()
        self._peek_open_id = None
        self._peek_usage_open = False
        self._peek_scroll = 0
        self._peek_panel_scroll = 0
        self._peek_details = True
        self._peek_layout = None

        # Warm start from the last good response, so a restart shows numbers
        # immediately and does not spend a request against the rate limit.
        payload, plan, fetched_at = (None, None, 0) if demo else load_cache()
        if payload:
            self.metrics = build_metrics(payload)
            self.spend = build_spend(payload)
            self.plan = plan
            self.cached_at = fetched_at
            self.updated_at = datetime.fromtimestamp(fetched_at)
            # Only call it stale once the cache has outlived a poll interval;
            # a reading from two minutes ago is still the current answer.
            if time.time() - fetched_at > self.config["interval"]:
                self.error = ("cached", "cached reading from %s"
                              % core.reading_stamp(self.updated_at, datetime.now()))

        self.root, self.surface = platform.create_shell(self, core)

        self.menu = self._build_context_menu()
        self.tray = self._build_tray()

        if demo:
            from .sample_data import demo_payload, demo_stats
            self.metrics = build_metrics(demo_payload())
            self.stats = demo_stats()
            self.codex_data = {"metrics": codex_usage.build_metrics({"rateLimits": {
                "primary": {"usedPercent": 37, "windowDurationMins": 300},
                "secondary": {"usedPercent": 62, "windowDurationMins": 10080}}}),
                "credits": codex_usage.build_credits({"rateLimits": {"credits": {
                    "hasCredits": True, "unlimited": False, "balance": "1240"}}}),
                "stats": codex_usage.build_stats({"summary": {"lifetimeTokens": 1234567,
                    "peakDailyTokens": 345678, "longestRunningTurnSec": 321,
                    "currentStreakDays": 3, "longestStreakDays": 8}, "dailyUsageBuckets": []}),
                "usage_error": None, "stats_error": None}
            self.hermes_data = hermes_usage.demo_data()
            self.deepseek_data = deepseek_usage.demo_data()
            self.deepseek_account = deepseek_account.demo_account()
            self.hermes_account = {'reading': {'left': 15.75, 'plan': 'Plus', 'plan_spent': 22.0,
                'plan_total': 22.0, 'plan_left': 0.0, 'topup_left': 15.75, 'status': 'healthy',
                'renews': 'Oct 17, 2026', 'renews_at': None},
                'spend': {'spent': 0.42, 'since': time.time() - 1500, 'pace': 1.01, 'hours_left': 15.6},
                'updated': time.time(), 'error': None}
            self.plan = "Demo"
            self.updated_at = datetime.now()
        else:
            threading.Thread(target=self._poll_loop, daemon=True).start()
            threading.Thread(target=self._feed_loop, daemon=True).start()
            threading.Thread(target=self._codex_poll_loop, daemon=True).start()
            threading.Thread(target=self._hermes_poll_loop, daemon=True).start()
            threading.Thread(target=self._hermes_account_loop, daemon=True).start()
            threading.Thread(target=self._deepseek_poll_loop, daemon=True).start()
            threading.Thread(target=self._deepseek_account_loop, daemon=True).start()
        platform.start_tray(self.tray)
        self.root.after(120, self._tick)
        if not demo and hasattr(platform, "offer_accessibility_setup"):
            self.root.after(700, self.setup_window_controls)

    def setup_window_controls(self, force=False):
        if self.demo or self.stopping.is_set():
            return
        setup = getattr(platform, "offer_accessibility_setup", None)
        if setup:
            setup(self.config, self._save_config, force=force)

    # -- config ------------------------------------------------------------
    def _load_config(self):
        config = dict(DEFAULTS)
        try:
            with open(CONFIG_PATH, encoding="utf-8") as fh:
                saved = json.load(fh)
                if isinstance(saved, dict):
                    config.update(saved)
        except (OSError, ValueError):
            pass
        if config.get("dock") not in DOCKS:
            config["dock"] = DEFAULTS["dock"]
        for key in ("x", "y", "tuck_x", "tuck_y"):
            try:
                config[key] = int(config[key]) if config.get(key) is not None else None
            except (TypeError, ValueError, OverflowError):
                config[key] = None
        for key, default, lower, upper in (("opacity", 1.0, .4, 1.),
                                           ("interval", 300, 15, 86400),
                                           ("margin", 14, 0, 200)):
            try:
                config[key] = min(upper, max(lower, float(config.get(key, default))))
            except (TypeError, ValueError):
                config[key] = default
        if config.get("console_tab") not in ("agents", "usage", "stats"):
            config["console_tab"] = "agents"
        if config.get("tuck_side") not in tucked.EDGES:
            config["tuck_side"] = "right"
        if config.get("bar_mode") not in core.BAR_MODES:
            config["bar_mode"] = "worst"
        if config.get("reading_view") not in core.READING_VIEWS:
            config["reading_view"] = "used"
        if config.get("usage_provider") not in core.USAGE_PROVIDERS:
            config["usage_provider"] = "claude"
        config["zoom"] = ZOOM      # already clamped, and baked into the sizes
        config["theme"] = THEME_NAME    # already validated, baked into the tokens
        return config

    def _save_config(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
                json.dump(self.config, fh, indent=2)
        except OSError:
            pass

    def connect_claude(self):
        import webbrowser
        platform.show_error("Open Terminal, run claude, and sign in. Then choose Refresh now in this menu.")
        webbrowser.open("https://code.claude.com/docs/en/authentication")

    def connect_codex(self):
        from .codex_hooks import install
        try:
            install()
        except (OSError, ValueError) as error:
            platform.show_error(str(error))
            return
        platform.show_error("Codex status hooks are installed. In Codex, use /hooks to review "
                            "and trust the Widget session status hooks, then start or resume a session. "
                            "They only report activity; approvals stay in Codex. "
                            "Existing terminal and VS Code sessions are also detected automatically.")

    def _screen_bounds(self):
        point = getattr(self, '_peek_drag_point', None)
        if point is None:
            keys = ('tuck_x', 'tuck_y') if self.config.get('tucked') else ('x', 'y')
            if self.config.get(keys[0]) is None or self.config.get(keys[1]) is None:
                keys = ('x', 'y')
            if self.config.get(keys[0]) is not None and self.config.get(keys[1]) is not None:
                point = self.config[keys[0]], self.config[keys[1]]
                if keys == ('x', 'y'):
                    # x and y place the shadow canvas, which overhangs the chip.
                    # Flush against a monitor's edge that corner sits on the
                    # neighbouring monitor, so look up the chip's own corner.
                    point = point[0] + SHADOW_PAD, point[1] + SHADOW_PAD
        return platform.screen_bounds(self.root, point, work_area=not self.config.get('tucked', False))

    # -- polling -----------------------------------------------------------
    def _scan_local(self):
        """Transcript-derived state. Local and cheap, so it never waits on the
        API poll clock - a warm start has today's numbers straight away."""
        try:
            found = active_projects()
        except Exception:
            found = []
        try:
            stats = build_stats()
        except Exception:
            stats = None
        with self.lock:
            self.active = found
            if stats is not None:
                self.stats = stats

    def _note_poll(self, source, fault):
        """Log one line when a poll starts failing, fails differently or
        recovers; never one a round. ``fault`` is None while it works."""
        faults = self.__dict__.setdefault("_poll_faults", {})
        if faults.get(source) == fault:
            return
        faults[source] = fault
        log_line("%s: %s" % (source, fault or "working again"))

    def _renew_sign_in(self):
        """Have Claude Code renew the sign-in the usage endpoint turned down,
        where that is switched on, once an hour at most. True when Claude
        Code ran and ended well; the next read shows whether it helped."""
        if not self.config.get("renew_sign_in"):
            return False
        now = time.time()
        if now - self.__dict__.get("_renewal_at", 0) < sign_in_renewal.GAP_S:
            return False
        self._renewal_at = now
        outcome = sign_in_renewal.renew(core.RENEWAL_DIR)
        log_line("Claude sign-in: " + sign_in_renewal.SAID[outcome])
        return outcome == "ran"

    def _poll_loop(self):
        backoff = 0
        self._scan_local()
        # A warm cache still counts as a poll: wait out its remaining life first.
        if self.cached_at:
            remaining = self.config["interval"] - (time.time() - self.cached_at)
            if remaining > 0:
                self.wake.wait(remaining)
                self.wake.clear()
        while not self.stopping.is_set():
            try:
                payload, oauth = fetch_usage()
                metrics = build_metrics(payload)
                spend = build_spend(payload)
                plan = oauth.get("subscriptionType")
                with self.lock:
                    self.metrics, self.spend, self.plan = metrics, spend, plan
                    self.error = None
                    self.updated_at = datetime.now()
                save_cache(payload, plan)
                allowance_log.record("Claude", metrics)
                backoff = 0
                self._note_poll("Claude usage", None)
            except UsageError as exc:
                if exc.rejected and self._renew_sign_in():
                    continue    # Claude Code has renewed its sign-in: read with it now.
                with self.lock:
                    self.error = (exc.kind, str(exc))
                self._note_poll("Claude usage", "%s: %s" % (exc.kind, exc))
                if exc.kind == "ratelimit":
                    # 120, 240, 480 ... The endpoint sends Retry-After: 0, which is
                    # useless, and the real penalty outlasts a minute, so start high.
                    backoff = min(MAX_BACKOFF_S,
                                  max(exc.retry_after, backoff * 2 if backoff else 120))
                else:
                    backoff = 0
            except Exception as exc:  # never let the poller die
                with self.lock:
                    self.error = ("other", str(exc))
                # Its text is not ours to vouch for, so the log gets the type alone.
                self._note_poll("Claude usage", "other: " + type(exc).__name__)
                backoff = 0
            self._scan_local()
            # Jitter keeps the poll off Claude Code's own /usage cadence.
            delay = backoff or self.config["interval"]
            self.wake.wait(delay + random.uniform(0, delay * 0.2))
            self.wake.clear()

    def _read_feed(self):
        """Take in what the Claude app's sessions last reported, if it is new."""
        found = usage_feed.read(core.CLAUDE_DIR, time.time())
        with self.lock:
            if not found or (self.feed and found[1] <= self.feed[1]):
                return
            self.feed = found
        allowance_log.record("Claude", found[0], found[1])

    def _feed_loop(self):
        while not self.stopping.is_set():
            try:
                self._read_feed()
            except Exception:
                log_line("Claude app usage feed: " + traceback.format_exc(limit=1).strip().splitlines()[-1])
            self.stopping.wait(usage_feed.POLL_S)

    def refresh_now(self, *_args):
        self.wake.set()
        self.codex_wake.set()
        if hasattr(self, "hermes_wake"):
            self.hermes_wake.set()
        if hasattr(self, "deepseek_wake"):
            self.deepseek_wake.set()

    def _codex_poll_loop(self):
        from .codex_hooks import atomic_json
        from pathlib import Path
        while not self.stopping.is_set():
            try:
                result = codex_usage.fetch()
                with self.lock:
                    for key, target, builder in (("limits", "metrics", codex_usage.build_metrics),
                                                  ("activity", "stats", codex_usage.build_stats)):
                        error_key = "usage_error" if key == "limits" else "stats_error"
                        if key in result:
                            self.codex_data[target] = builder(result[key])
                            self.codex_data[error_key] = None
                            self.codex_data[target + "_updated"] = time.time()
                            if key == "limits":
                                self.codex_data["credits"] = codex_usage.build_credits(result[key])
                                allowance_log.record("Codex", self.codex_data["metrics"])
                        else:
                            self.codex_data[error_key] = result.get(key + "_error", "Codex reading unavailable")
                    cached = dict(self.codex_data)
                try:
                    atomic_json(Path(CONFIG_DIR) / "codex-usage.json", cached)
                except OSError:
                    pass  # A cache-write failure does not invalidate a live reading.
                usage, stats = cached["usage_error"], cached["stats_error"]
                faults = ([usage] if usage else []) + (["statistics: " + stats] if stats and stats != usage else [])
                self._note_poll("Codex usage", "; ".join(faults) or None)
            except Exception as error:
                known = isinstance(error, codex_usage.Unavailable)
                message = str(error) if known else "Codex usage unavailable"
                with self.lock:
                    self.codex_data.update(usage_error=message, stats_error=message)
                self._note_poll("Codex usage", message if known else "%s (%s)" % (message, type(error).__name__))
            self.codex_wake.wait(max(60, self.config["interval"]))
            self.codex_wake.clear()

    def _saved_usage_loop(self, owner, source, label):
        """Read one provider's saved totals every half minute. A failed read
        keeps the last totals and says so."""
        wake = getattr(self, owner + '_wake')
        while not self.stopping.is_set():
            try:
                result = source.fetch()
                with self.lock:
                    setattr(self, owner + '_data', result)
                self._note_poll(label + ' usage', None)
            except Exception as exc:
                known = isinstance(exc, source.Unavailable)
                message = str(exc) if known else label + ' usage unavailable'
                with self.lock:
                    getattr(self, owner + '_data')['error'] = message
                self._note_poll(label + ' usage', message if known else '%s (%s)' % (message, type(exc).__name__))
            wake.wait(30)
            wake.clear()

    def _balance_loop(self, owner, source, ready, label):
        """Read one provider's balance every two minutes while it is set up
        here, measuring real spend from how far the balance drops."""
        if ready() is None:
            return
        while not self.stopping.is_set():
            try:
                reading = source.read()
                spend = getattr(self, owner + '_spend').add(reading['left'])
                with self.lock:
                    setattr(self, owner + '_account', {'reading': reading, 'spend': spend,
                                                       'updated': time.time(), 'error': None})
                self._note_poll(label, None)
            except Exception as exc:
                known = isinstance(exc, source.Unavailable)
                message = str(exc) if known else label + ' unavailable'
                with self.lock:
                    setattr(self, owner + '_account', dict(getattr(self, owner + '_account'), error=message))
                self._note_poll(label, message if known else '%s (%s)' % (message, type(exc).__name__))
            if self.stopping.wait(120):
                break

    def _hermes_poll_loop(self):
        self._saved_usage_loop('hermes', hermes_usage, 'Hermes')

    def _hermes_account_loop(self):
        self._balance_loop('hermes', hermes_account, hermes_account.install, 'Nous balance')

    def _deepseek_poll_loop(self):
        self._saved_usage_loop('deepseek', deepseek_usage, 'DeepSeek')

    def _deepseek_account_loop(self):
        self._balance_loop('deepseek', deepseek_account, deepseek_account.api_key, 'DeepSeek balance')

    def _navigate_hermes(self, kind, direction):
        """Page the saved sessions of whichever saved-usage provider is selected."""
        data = self._snapshot()[6]
        owner = data.get('provider') if data.get('provider') in core.SAVED_USAGE_PROVIDERS else 'hermes'
        sessions = data.get('sessions', [])
        if kind == 'hermes-session' and sessions:
            index = (data['session_index'] + direction) % len(sessions)
            setattr(self, owner + '_session_id', sessions[index]['id'])
            setattr(self, owner + '_model_index', 0)
        elif kind == 'hermes-model':
            models = data.get('session', {}).get('models', [])
            if models:
                setattr(self, owner + '_model_index', (data['model_index'] + direction) % len(models))

    def set_usage_provider(self, provider):
        if provider not in core.USAGE_PROVIDERS:
            return
        self.config["usage_provider"] = provider
        self.config["bar_mode"] = "worst"
        self._save_config()

    def _data_notice(self):
        if self.config.get("usage_provider") in core.SAVED_USAGE_PROVIDERS:
            with self.lock:
                data = getattr(self, self.config["usage_provider"] + '_data', {})
                error = data.get('error')
                return ('Last reading · ' if data.get('updated') else '') + error if error else None
        if self.config.get("usage_provider") != "codex":
            shown = self._claude_readings()
            if not self.error or not shown:
                return None
            kept = [metric for metric in shown if not metric.get("live")]
            if not kept:
                # The app reports the account's windows, not a model's own limit.
                return "From the Claude app · model limits need sign-in"
            taken = [metric["read_at"] for metric in kept if metric.get("read_at")]
            # The day matters: a reading from last month has a clock time too.
            stamp = core.reading_stamp(datetime.fromtimestamp(min(taken)), datetime.fromtimestamp(time.time())) \
                if taken else None
            if len(kept) < len(shown):
                return ", ".join(metric["label"] for metric in kept) + " cached" + (" " + stamp if stamp else "")
            notice = "Cached " + stamp if stamp else "Cached reading"
            return notice if self.error[0] == "cached" else notice + " · " + self.error[1]
        with self.lock:
            key = "stats" if self.config.get("console_tab") == "stats" else "metrics"
            error = self.codex_data.get("stats_error" if key == "stats" else "usage_error")
            if error and self.codex_data.get(key + "_updated"):
                return "Last reading · " + error
            return error

    def _claude_readings(self):
        """Claude's limits from both sources, the newer reading of each: what
        the sign-in fetched and what the Claude app's sessions reported. A
        reading is ``live`` while its source is still supplying it."""
        now = time.time()
        read_at = self.updated_at.timestamp() if self.updated_at else None
        signed = [dict(metric, read_at=read_at, live=self.error is None) for metric in self.metrics]
        feed = getattr(self, "feed", None)
        fed = [dict(metric, live=now - metric["read_at"] <= usage_feed.LIVE_S)
               for metric in feed[0]] if feed else []
        return self._current(core.merge_readings(signed, fed), None)

    def _usage_notice(self, metric):
        """What to say under one reading: the fetch's failure, unless the
        reading shown is live from the other source."""
        if not self.error or (metric and metric.get("live")):
            return None
        return self.error[1]

    def usage_alert(self):
        """Whether Claude's usage needs a look: no source has a reading that
        is still live, or a limit is nearly spent."""
        with self.lock:
            shown = self._claude_readings()
            failing = bool(self.error) and not any(metric.get("live") for metric in shown)
        return failing or any(metric["pct"] >= 90 for metric in shown)

    def _current(self, metrics, read_at):
        """Readings without those whose window has reset since they were taken.
        A failed refresh leaves the last reading in place; this is what stops a
        number from weeks ago being drawn as the number now."""
        return core.current_readings(metrics, read_at, time.time(),
                                     2 * (self.config.get("interval") or 300))

    # -- rendering ---------------------------------------------------------
    def _snapshot(self):
        with self.lock:
            owner = self.config.get("usage_provider")
            if owner in core.SAVED_USAGE_PROVIDERS:
                data = hermes_usage.select(getattr(self, owner + '_data', {}),
                    getattr(self, owner + '_session_id', None),
                    [a.get('session_id') for a in getattr(self, 'agents', [])
                     if a.get('provider') == owner and a.get('state') != 'closed'],
                    getattr(self, owner + '_model_index', 0), provider=owner)
                data['account'] = dict(getattr(self, owner + '_account', {}))
                error, stamp = data.get('error'), data.get('updated')
                return ([], data, None, [], (owner, error) if error else None,
                        datetime.fromtimestamp(stamp) if stamp else None, data)
            if self.config.get("usage_provider") == "codex":
                data = self.codex_data
                error = data.get("usage_error")
                stamp = data.get("metrics_updated")
                return (self._current(data["metrics"], stamp), data.get("credits"), None, [],
                        ("codex", error) if error else None,
                        datetime.fromtimestamp(stamp) if stamp else None, dict(data["stats"]))
            shown = self._claude_readings()
            # A fetch that failed is no error to show while the app supplies a reading.
            error = None if any(metric.get("live") for metric in shown) else self.error
            return (shown, self.spend, self.plan, list(self.active),
                    error, self.updated_at, dict(self.stats))

    def _paint_frame(self):
        metrics, spend, plan, active, error, updated, stats = self._snapshot()
        live = bool(active) and not error
        if live:
            self.phase = (self.phase + 9) % 360

        front, _rest = choose_front(metrics)
        animating = self._step_tuck()
        now = time.time()
        animation_now = time.monotonic()
        header_frame = (figure_actions.frame_at(self._figure_timeline.elapsed(
            ('header',), artwork.HEADER, animation_now)) if self.config["visible"] else 0)

        def figure_elapsed(agent):
            if core.PORTRAITS:
                # Accumulated motion time; frozen while hidden or when motion is reduced.
                identity = agent.get('id') or agent.get('name')
                speed = portraits.rate(agent.get('state'), self._prefers_reduced_motion(animation_now))
                return self._portrait_clock.advance(
                    identity, speed if self.config["visible"] else 0, animation_now)
            if not self.config["visible"]:
                return 0
            return self._figure_timeline.elapsed(
                ('row', agent.get('id') or agent.get('name')),
                (core.agent_style(agent)[0], agent.get('state')), animation_now)

        self._scan_agents(now)
        if self.tuck_anim >= 1.0:
            rows = self._peek_order.sync(self.agents)
            if not any(a.get('id') == self._peek_open_id for a in rows):
                self._peek_open_id = None
            bounds = self._screen_bounds()
            bar_x, bar_y = self._position(self._bar_size)
            anchor_x = self.config.get('tuck_x')
            anchor_y = self.config.get('tuck_y')
            image, boxes, self._peek_layout = tucked.render(
                rows, metrics, front, now, side=self.config['tuck_side'], mode=self.config['bar_mode'],
                max_height=bounds[3]-px(28), max_width=bounds[2],
                rail_y=(bar_y+SHADOW_PAD if anchor_y is None else anchor_y)-bounds[1]-px(14),
                rail_x=(bar_x+SHADOW_PAD if anchor_x is None else anchor_x)-bounds[0],
                selected=self._peek_open_id, scroll=self._peek_scroll,
                panel_scroll=self._peek_panel_scroll, details=self._peek_details,
                confirm_id=self._confirm_kill,
                figure_elapsed=(figure_elapsed if core.PORTRAITS else
                                lambda agent: figure_actions.periodic_elapsed(figure_elapsed(agent))),
                provider=self.config.get("usage_provider", "claude"),
                usage_open=getattr(self, '_peek_usage_open', False),
                usage_notice=(self._usage_notice(core.bar_reading(metrics, front, self.config['bar_mode']))
                              if self.config.get('usage_provider', 'claude') == 'claude'
                              else error[1] if error else None), usage_data=spend)
            self._peek_scroll = min(self._peek_scroll, self._peek_layout.rail_scroll_max)
            self._peek_panel_scroll = min(self._peek_panel_scroll, self._peek_layout.panel_scroll_max)
            x, y = self._peek_position(image.size)
            self.agent_rows = [(kind, x0 + SHADOW_PAD, y0 + SHADOW_PAD,
                                x1 + SHADOW_PAD, y1 + SHADOW_PAD, agent)
                               for kind, x0, y0, x1, y1, agent in boxes]
        else:
            notice = None
            if front is None:
                kind = error[0] if error else ""
                notice = (kind, {"auth": "Sign in to Claude",
                                 "codex": error[1] if error else "Codex usage unavailable",
                                 **{name: core.PROVIDER_NAMES[name] + " usage unavailable"
                                    for name in core.SAVED_USAGE_PROVIDERS},
                                 "ratelimit": "Rate limited, retrying",
                                 "cached": "No reading yet"}.get(
                                     kind, "Usage offline"))
            max_height = self._screen_bounds()[3] - px(28) - 2 * SHADOW_PAD
            self._agent_scroll_max = max(0, BAR_H + TAB_H + core.agents_height(
                self.agents, self.agent_open, self.idle, self.idle_open) - max_height)
            self._agent_scroll = min(self._agent_scroll, self._agent_scroll_max)
            image, boxes = render_console(
                metrics, spend, stats, self.agents, now,
                self.config["console_tab"], self.agent_open,
                self._confirm_kill, self.config["console_open"],
                self.config["bar_mode"], notice, max_height=max_height, scroll=self._agent_scroll,
                figure_elapsed=figure_elapsed, header_frame=header_frame,
                provider=self.config.get("usage_provider", "claude"), data_notice=self._data_notice(),
                reading_view=self.config.get("reading_view", "used"),
                dashboard_project=self._dashboard_label(),
                idle=self.idle, idle_open=self.idle_open)
            self._bar_size = image.size
            x, y = self._slide_position(image.size)
            # boxes are shell-relative; the shadow pad offsets them in the image
            self.agent_rows = [(kind, x0 + SHADOW_PAD, y0 + SHADOW_PAD,
                                x1 + SHADOW_PAD, y1 + SHADOW_PAD, agent)
                               for kind, x0, y0, x1, y1, agent in boxes]

        if self.config["visible"]:
            self.root.geometry("%dx%d+%d+%d" % (image.size[0], image.size[1], x, y))
            self.surface.paint(image, x, y, self.config["opacity"])
        # UpdateLayeredWindow positions the surface itself, so Tk's idea of the
        # window origin cannot be trusted for hit testing - keep the real one.
        self._paint_xy = (x, y)
        self._figure_timeline.sync({
            ('header',): artwork.HEADER,
            **{('row', agent.get('id') or agent.get('name')):
               (core.agent_style(agent)[0], agent.get('state')) for agent in self.agents},
        })

        self._portrait_clock.sync({agent.get('id') or agent.get('name') for agent in self.agents})

        # the tray follows the session, not the worst limit
        self._update_tray(session_metric(metrics) or front, live, error)
        if animating:
            delay = TUCK_FRAME_MS
        elif self.config["visible"]:
            # Both the agent drawings and the header/peek stars have gentle
            # loops. Keep their timing consistent across tabs and folded views.
            delay = max(1, AGENT_FRAME_MS - round((time.monotonic() - animation_now) * 1000))
        else:
            delay = IDLE_REFRESH_MS
        self._tick_job = self.root.after(delay, self._tick)

    def _prefers_reduced_motion(self, now):
        """The system's reduce-motion setting, asked at most once a second."""
        value, checked = self._reduced_motion
        if checked is None or now - checked >= 1.0:
            try:
                value = bool(platform.reduced_motion())
            except Exception:
                value = False
            self._reduced_motion = (value, now)
        return value

    def _tick(self):
        """The paint loop's guard. An exception anywhere in a frame used to end
        the `after` chain outright - no traceback, no window, no clue, just a
        widget that stopped. Now it lands in the log and the next frame runs."""
        try:
            self._paint_frame()
            self._last_paint_error = None
        except Exception:
            self._last_paint_error = traceback.format_exc().rstrip()
            log_line("tick failed\n" + self._last_paint_error)
            self._tick_job = self.root.after(IDLE_REFRESH_MS, self._tick)

    def _tuck_side(self):
        """Which edge the chip would tuck to from where it sits now."""
        x, y = self._position(self._bar_size)
        left, top, width, height = self._screen_bounds()
        gaps = {'left': abs(x+SHADOW_PAD-left),
                'right': abs(left+width-(x+self._bar_size[0]-SHADOW_PAD)),
                'top': abs(y+SHADOW_PAD-top),
                'bottom': abs(top+height-(y+self._bar_size[1]-SHADOW_PAD))}
        return min(tucked.EDGES, key=gaps.get)

    def _on_motion(self, event):
        """Kept so a future hover treatment has somewhere to live; the console
        draws no hover state, which a layered window cannot track reliably
        anyway."""
        return None

    def _repaint(self):
        """Redraw straight away instead of waiting out the idle tick."""
        if self._tick_job:
            self.root.after_cancel(self._tick_job)
            self._tick_job = None
        self._tick()

    # -- tucking -----------------------------------------------------------
    def _step_tuck(self):
        """Advance the slide animation. Returns True while it is still moving."""
        target = 1.0 if self.config["tucked"] else 0.0
        if abs(self.tuck_anim - target) < 1e-3:
            self.tuck_anim = target
            return False
        step = TUCK_STEP if target > self.tuck_anim else -TUCK_STEP
        self.tuck_anim = min(1.0, max(0.0, self.tuck_anim + step))
        return True

    @staticmethod
    def _ease(t):
        return t * t * (3 - 2 * t)          # smoothstep

    def _slide_position(self, size):
        """Parked position, then slid toward the edge by the animation."""
        x, y = self._position(size)
        if self.tuck_anim <= 0:
            return x, y
        left, top, screen_w, screen_h = self._screen_bounds()
        chip_w = size[0] - SHADOW_PAD * 2
        if self.config['tuck_side'] in ('top', 'bottom'):
            gone = (top-size[1]+SHADOW_PAD+tucked.TOP_RAIL_H if self.config['tuck_side'] == 'top'
                    else top+screen_h-SHADOW_PAD-px(86))
            return x, int(round(y+(gone-y)*self._ease(self.tuck_anim)))
        if self.config["tuck_side"] == "left":
            gone = left - chip_w + tucked.RAIL_W - SHADOW_PAD
        else:
            gone = left + screen_w - tucked.RAIL_W - SHADOW_PAD
        return int(round(x + (gone - x) * self._ease(self.tuck_anim))), y

    def _peek_position(self, size):
        """Anchor the strip itself, so opening a panel cannot move it.

        Horizontal placement keeps its saved x; side placement keeps its saved y.
        The legacy fallback uses the console's bar until a strip is rendered.
        """
        if getattr(self, '_peek_layout', None) is not None:
            left, top, screen_w, screen_h = self._screen_bounds()
            if self._peek_layout.horizontal:
                y = (top-self._peek_layout.rail[1] if self.config['tuck_side'] == 'top'
                     else top+screen_h-self._peek_layout.rail[3])
                return left+self._peek_layout.rail_x-self._peek_layout.rail[0], y
            x = left-SHADOW_PAD if self.config['tuck_side'] == 'left' else left+screen_w-size[0]+SHADOW_PAD
            return x, top+px(14)+self._peek_layout.rail_y-self._peek_layout.rail[1]
        x, _unused = self._position(size)
        _also, y = self._position(self._bar_size)
        left, top, screen_w, screen_h = self._screen_bounds()
        if self.config['tuck_side'] in ('top', 'bottom'):
            y = (top-SHADOW_PAD if self.config['tuck_side'] == 'top'
                 else top+screen_h-size[1]+SHADOW_PAD)
        elif self.config["tuck_side"] == "left":
            x = left - SHADOW_PAD
        else:
            x = left + screen_w - tucked.RAIL_W - SHADOW_PAD
        return x, y

    def set_tuck(self, tucked, side=None):
        self._peek_open_id = None
        self._peek_usage_open = False
        self._peek_panel_scroll = 0
        self._confirm_kill = None
        if tucked:
            if not self.config['tucked']:
                x, y = self._position(self._bar_size)
                self.config['tuck_x'], self.config['tuck_y'] = x+SHADOW_PAD, y+SHADOW_PAD
            self.config['tuck_side'] = side or self._tuck_side()
            self._peek_scroll = 0
        self.config["tucked"] = bool(tucked)
        self._save_config()

    def toggle_tuck(self):
        self.set_tuck(not self.config["tucked"])

    def _position(self, size):
        """Where the shadow canvas goes, so that the chip itself lands on the dock."""
        width, height = size
        chip_w = width - SHADOW_PAD * 2
        chip_h = height - SHADOW_PAD * 2
        dock = self.config["dock"]
        margin = px(self.config["margin"])
        left, top, screen_w, screen_h = self._screen_bounds()
        if dock == "free" and self.config.get("x") is not None and self.config.get("y") is not None:
            x, y = int(self.config["x"]), int(self.config["y"])
            # Recover a saved position after unplugging a monitor, while
            # retaining the shadow margin outside the visible frame.
            return (max(left - SHADOW_PAD, min(x, left + screen_w - width + SHADOW_PAD)),
                    max(top - SHADOW_PAD, min(y, top + screen_h - height + SHADOW_PAD)))
        if dock.endswith("left"):
            chip_x = margin
        elif dock.endswith("center"):
            chip_x = (screen_w - chip_w) // 2
        else:
            chip_x = screen_w - chip_w - margin
        chip_y = margin if dock.startswith("top") else screen_h - chip_h - margin
        return left + chip_x - SHADOW_PAD, top + chip_y - SHADOW_PAD

    # -- tray --------------------------------------------------------------
    def _update_tray(self, front, live, error):
        """`front` here is the session limit, not the bar's leading one."""
        lines = []
        if error:
            lines.append("! " + error[1])
        metrics, spend, _plan, active, _err, _upd, _today = self._snapshot()
        for metric in metrics:
            lines.append("%-14s %3d%%" % (metric["detail"], round(metric["pct"])))
        if spend and spend.get('provider') == 'hermes':
            session = spend.get('session', {})
            count = session.get('tokens')
            lines.append('Hermes tokens: ' + (core.compact_tokens(count) if count is not None else '—'))
            lines.append('Estimated cost: ' + hermes_usage.cost(session.get('estimated_cost_usd')))
        elif spend and spend.get('provider') == 'deepseek':
            count = spend.get('session', {}).get('tokens')
            lines.append('DeepSeek tokens: ' + (core.compact_tokens(count) if count is not None else '—'))
            left = (spend.get('account') or {}).get('reading')
            if left:
                lines.append('DeepSeek balance: ' + deepseek_account.money(left.get('left'), left.get('currency')))
        elif spend and spend.get('provider') == 'codex':
            lines.append("%-14s %s%s" % ("Credits", spend["text"], " · in use" if spend.get("on_credits") else ""))
        elif spend:
            lines.append("%-14s %s" % ("Credits", spend["text"]))
        lines.append("Active: %s" % (", ".join(active) if active else "idle"))
        # keyed on the text it will show, not on the front metric alone: the
        # tooltip lists every limit, the spend and the active projects, and any
        # of those can move while the front one stands still
        key = (tuple(lines), bool(live), bool(error))
        if key == self._tray_cache:
            return
        self._tray_cache = key
        try:
            self.tray.icon = render_tray()
            # Shell_NotifyIcon hard-caps the tooltip at 128 chars including the title.
            self.tray.title = ("%s\n%s" % (APP_NAME, "\n".join(lines)))[:127]
        except Exception:
            pass

    def _build_tray(self):
        return platform.build_tray(self)

    # -- dashboard ---------------------------------------------------------
    def _dashboard_target(self):
        """The workspace "Open dashboard" will select.

        An open drawer is an explicit choice, so it wins. A single running
        session is unambiguous. Several sessions with nothing selected is a
        guess, so the last workspace opened from here is used instead and the
        dashboard keeps its own project picker either way.
        """
        if self.agent_open:
            agent = next((a for a in self.agents if a.get("id") == self.agent_open), None)
            if agent and agent.get("cwd"):
                return agent["cwd"]
        live = {a["cwd"] for a in self.agents
                if a.get("cwd") and not a.get("sub") and a.get("state") != "closed"}
        if len(live) == 1:
            return live.pop()
        return self.config.get("dashboard_project") or None

    def _dashboard_label(self):
        """Just the folder name; paint must not touch the disk."""
        target = self._dashboard_target()
        return os.path.basename(os.path.normpath(target)) if target else None

    def _account_readings(self):
        """What the widget has already read, for the dashboard to show.

        The dashboard does not poll the providers itself while the widget is
        running: it reports these, including how stale they are.
        """
        with self.lock:
            # The same readings the widget draws: the sign-in's and the Claude
            # app's merged, without any whose window has since reset.
            metrics = self._claude_readings()
            error = self.error
            claude_at = max((metric.get("read_at") or 0 for metric in metrics), default=0)
            codex = dict(self.codex_data)
            hermes = dict(getattr(self, 'hermes_account', {}))
            today = getattr(self, 'hermes_data', {}).get('today_cost')
        readings = [
            {"provider": "Claude", "metrics": metrics, "credits": None,
             "observed_at": claude_at,
             "error": error[1] if error and not metrics else None},
            {"provider": "Codex", "metrics": list(codex.get("metrics") or []),
             "credits": codex.get("credits"),
             "observed_at": codex.get("metrics_updated") or 0,
             "error": codex.get("usage_error")},
            {"provider": "Hermes", "metrics": [], "credits": None,
             "balance": dict(hermes.get("reading") or {}, spend=hermes.get("spend"), today=today)
             if hermes.get("reading") else None,
             "observed_at": hermes.get("updated") or 0, "error": hermes.get("error")},
        ]
        # Hermes gets a card only where it is installed.
        return readings if hermes_account.install() is not None else readings[:2]

    def open_dashboard(self, *_args):
        """Shared by the footer shortcut, the tray menu and the context menu.

        Starting the server blocks, so it happens off the UI thread. The
        dashboard window is then shown back on the UI thread.
        """
        target = self._dashboard_target()
        threading.Thread(target=self._launch_dashboard, args=(target,),
                         name="smith-dashboard-open", daemon=True).start()

    def _launch_dashboard(self, target):
        from . import dashboard
        # A workspace can be deleted between two launches. Opening the
        # dashboard with no project selected is better than failing.
        if target and not os.path.isdir(target):
            target = None
        try:
            dashboard.SERVICE.share_account_readings(self._account_readings)
            url = dashboard.launch(target)
        except dashboard.DashboardError as error:
            log_line("dashboard: %s" % error)
            self.root.after(0, lambda message=str(error): platform.show_error(message))
            return
        except Exception as error:                      # never take the widget down
            log_line("dashboard failed: %s: %s" % (type(error).__name__, error))
            self.root.after(0, lambda: platform.show_error(
                "Could not open the dashboard. See widget.log for details."))
            return
        self.root.after(0, lambda: self._show_dashboard(url, target))

    def _show_dashboard(self, url, target):
        try:
            platform.open_dashboard_window(url)
        except Exception as error:                      # never take the widget down
            log_line("dashboard window failed: %s: %s" % (type(error).__name__, error))
            platform.show_error("Could not open the dashboard window. "
                                "See widget.log for details.")
            return
        if target and self.config.get("dashboard_project") != target:
            self._remember_dashboard_project(target)

    def _remember_dashboard_project(self, target):
        self.config["dashboard_project"] = target
        self._save_config()


    # -- context menu ------------------------------------------------------
    def toggle_demo(self):
        """Swap the real sessions for every approved pose, to look at the
        figures. Nothing is terminated or touched while it is on."""
        if self.demo:
            return  # --demo never reads real sessions
        self.config["demo_figures"] = not self.config["demo_figures"]
        if hasattr(self, "_demo_var"):
            self._demo_var.set(self.config["demo_figures"])
        self.agents = []
        self._save_config()
        self._repaint()

    def _build_context_menu(self):
        return platform.build_context_menu(self)


    def _on_context(self, event):
        platform.popup_menu(self, event)


    # -- actions -----------------------------------------------------------
    def set_dock(self, name):
        self.config["dock"] = name
        if name != "free":
            self.config["x"] = self.config["y"] = None
            self.config['tuck_x'] = self.config['tuck_y'] = None
            if self.config['tucked']:
                self.config['tuck_side'] = self._tuck_side()
        self._save_config()

    def set_theme(self, name):
        """Colour, font and geometry are baked in at import, so a theme change
        relaunches the widget rather than trying to rebuild every constant."""
        if name == THEME_NAME or name not in THEMES:
            return
        self.config["theme"] = name
        self._save_config()
        self.relaunch("a theme change")

    def set_zoom(self, value):
        """Like the theme, every size is baked in at import, so changing it
        relaunches rather than trying to rebuild the constants."""
        if abs(ZOOM - value) < 0.01:
            return
        self.config["zoom"] = value
        self._save_config()
        self.relaunch("a size change")

    def relaunch(self, why=None):
        argv, cwd = platform.launch_argv()
        if self.demo:
            argv.append("--demo")
        # The child waits for the lock. Keep it until our event loop and old
        # windows have closed, so a relaunch cannot briefly create two widgets.
        try:
            platform.relaunch(argv, cwd)
        except OSError:
            return
        self.quit(reason="restarting for " + why if why else None)

    def set_opacity(self, value):
        self.config["opacity"] = value
        self._save_config()

    def toggle_bar(self):
        self.config["visible"] = not self.config["visible"]
        if self.config["visible"]:
            self.root.deiconify()
        else:
            self.root.withdraw()
        self._save_config()

    def toggle_renew_sign_in(self, *_args):
        """Switch whether Claude Code is run to renew its sign-in when it has
        lapsed. Switched on, usage is read now, not at the next round."""
        self.config["renew_sign_in"] = not self.config.get("renew_sign_in")
        if hasattr(self, "_renew_var"):
            self._renew_var.set(self.config["renew_sign_in"])
        self._save_config()
        if self.config["renew_sign_in"]:
            self.wake.set()

    def toggle_autostart(self):
        try:
            platform.set_autostart(not platform.autostart_enabled())
        except (OSError, subprocess.SubprocessError) as exc:
            log_line("autostart failed: " + type(exc).__name__)
            platform.show_error("Could not change automatic startup. Please try again.")


    def quit_from_menu(self, *_args):
        self.quit(reason="Quit chosen in the menu")

    def quit(self, *_args, reason=None):
        """Stop the widget. ``reason`` goes to the log, so a clean exit can be
        told apart afterwards: Quit, or a restart for a new theme or size. A
        signal and the smoke test log their own line before calling this."""
        if reason:
            log_line("stopping: " + reason)
        self.stopping.set()
        try:
            from . import dashboard
            dashboard.shutdown()
        except Exception:
            pass        # a stuck listener must not stop the widget from closing
        self.wake.set()
        self.codex_wake.set()
        if hasattr(self, "hermes_wake"):
            self.hermes_wake.set()
        if hasattr(self, "deepseek_wake"):
            self.deepseek_wake.set()
        try:
            self.tray.stop()
        except Exception:
            pass
        self.root.after(0, self.root.destroy)

    # -- dragging ----------------------------------------------------------
    def _on_press(self, event):
        """Every press arms a drag and remembers where it started. The console
        covers its whole surface with controls, so there is no dead margin left
        to grab it by - a press that never moves is the click, one that moves
        is the drag."""
        if self.config["tucked"]:
            self._drag = None
            layout = self._peek_layout
            if layout is None or not (layout.rail[0] <= event.x <= layout.rail[2]
                                       and layout.rail[1] <= event.y <= layout.rail[3]):
                return
            x, y = self._paint_xy
            self._peek_drag_origin = x+layout.rail[0], y+layout.rail[1]
        self._drag = (event.x_root, event.y_root,
                      self.root.winfo_x(), self.root.winfo_y(), False)

    def _on_drag(self, event):
        if not self._drag:
            return
        sx, sy, wx, wy, _moved = self._drag
        dx, dy = event.x_root - sx, event.y_root - sy
        if abs(dx) < px(4) and abs(dy) < px(4):
            return                       # still inside the slop; not a drag yet
        self._drag = (sx, sy, wx, wy, True)
        if self.config['tucked']:
            self._peek_drag_point = event.x_root, event.y_root
            bounds = self._screen_bounds()
            self.config['tuck_x'] = self._peek_drag_origin[0]+dx
            self.config['tuck_y'] = self._peek_drag_origin[1]+dy
            edge = tucked.nearest_edge(bounds, event.x_root, event.y_root)
            if edge != self.config['tuck_side']:
                self._peek_scroll = 0
            self.config['tuck_side'] = edge
            self._peek_open_id = None
            self._peek_usage_open = False
            self._confirm_kill = None
            self._repaint()
            return
        self.config["dock"] = "free"
        self.config["x"], self.config["y"] = wx + dx, wy + dy

    def _on_release(self, event):
        if self.config["tucked"]:
            moved = self._drag is not None and self._drag[4]
            self._drag = None
            if moved:
                x, y = self._paint_xy
                self.config['tuck_x'] = x+self._peek_layout.rail[0]
                self.config['tuck_y'] = y+self._peek_layout.rail[1]
                self._peek_drag_point = None
                self._save_config()
                self._repaint()
            else:
                self._on_peek_click(event)
            return
        if not self._drag:
            return
        moved = self._drag[4]
        self._drag = None
        if moved:
            self._snap()
            self._save_config()
        else:
            self._on_console_click(event)

    def _agent_scan_worker(self):
        # Accessibility IPC and transcript reads must never block painting or
        # clicks. Only publish completed rows; the UI owns its displayed rows.
        from contextlib import nullcontext
        try:
            if sys.platform == 'darwin':
                from objc import autorelease_pool
                pool = autorelease_pool()
            else:
                pool = nullcontext()
            with pool:
                found = decorate_agents(list_agents())
                self._sync_agent_windows(found)
            try:
                from . import app_sessions
                idle = app_sessions.read(found, time.time())
            except Exception:
                # The app's records are not ours; a surprise in them costs the panel, not the rows.
                log_line('open session scan failed\n' + traceback.format_exc().rstrip())
                idle = None
            with self.lock:
                self._pending_agents = found
                self._pending_idle = idle
        except Exception:
            log_line('agent scan failed\n' + traceback.format_exc().rstrip())
        finally:
            with self.lock:
                self._agent_scan_running = False

    def _scan_agents(self, now):
        """Consume a finished scan without waiting; at most one scan runs."""
        if self.config["demo_figures"]:
            if now - self._agents_scan <= 1.0:
                return
            if self.demo:
                from .sample_data import demo_idle, demo_sessions
                self.agents, self.idle = demo_sessions(), demo_idle()
            else:
                self.agents = demo_agents(all_figures=True)
            self._agents_scan = now
            return
        with self.lock:
            found = self._pending_agents
            self._pending_agents = None
            idle = getattr(self, '_pending_idle', None)
        if found is not None:
            self._apply_agent_scan(found)
            self.idle = idle
        if self.stopping.is_set() or now - self._agents_scan <= 1.0:
            return
        with self.lock:
            if self._agent_scan_running:
                return
            self._agent_scan_running = True
        self._agents_scan = now
        self._agent_scan_thread = threading.Thread(target=self._agent_scan_worker, daemon=True)
        self._agent_scan_thread.start()

    def _apply_agent_scan(self, found):
        """Merge fresh rows on the UI thread, preserving current user choices."""
        dismissed = [d for d in self.config.get("dismissed") or []
                     if any(a.get("id") == d for a in found)]
        if dismissed != (self.config.get("dismissed") or []):
            self.config["dismissed"] = dismissed
            self._save_config()
        expanded_replies = {a.get("id") for a in self.agents if a.get("_reply_expanded")}
        expanded_details = {a.get("id") for a in self.agents if a.get("_details_expanded")}
        self.agents = [a for a in found if a.get("id") not in dismissed]
        for agent in self.agents:
            agent['_reply_expanded'] = agent.get('id') in expanded_replies
            agent['_details_expanded'] = agent.get('id') in expanded_details
        self._figure_assignments.assign(self.agents)
        self._portrait_assignments.assign(self.agents)

    def _sync_agent_windows(self, agents=None):
        from .session_windows import window_agent
        agents = self.agents if agents is None else agents
        for agent in agents:
            if not agent.get('sub'):
                agent['_window_state'] = platform.agent_window_state(agent)
                agent['_window_open'] = platform.agent_window_is_visible(agent)
        for agent in agents:
            if agent.get('sub'):
                parent = window_agent(agent, agents)
                agent['_window_state'] = parent.get('_window_state', 'unknown') if parent else 'unknown'
                agent['_window_open'] = bool(parent and parent.get('_window_open'))

    def _finish_window_hide(self, agent, remaining=5):
        """Observe the target after its event loop handles the hide request."""
        if platform.agent_window_is_visible(agent):
            if remaining:
                self.root.after(150, lambda: self._finish_window_hide(agent, remaining - 1))
                return
            platform.show_error("This window could not be hidden. The agent is still running.")
        self._sync_agent_windows()
        self._repaint()

    def _dismiss(self, ids):
        """Clear a closed row away. Nothing is killed and nothing is deleted -
        the session is already over, this is the list catching up."""
        ids = [i for i in ids if i]
        if not ids:
            return
        keep = list(self.config.get("dismissed") or [])
        keep.extend(i for i in ids if i not in keep)
        self.config["dismissed"] = keep
        self._save_config()
        self.agents = [a for a in self.agents if a.get("id") not in ids]

    def _raise_agent_window(self, agent):
        """Bring that session's window forward, leaving every other alone."""
        from .session_windows import window_agent
        target = window_agent(agent, getattr(self, 'agents', ()))
        try:
            if target is None or not raise_agent_window(target):
                platform.show_error("Could not identify this session's window. Open it manually; other windows were left alone.")
        except PermissionError as error:
            platform.show_error(str(error))
        self._sync_agent_windows()

    def _on_peek_click(self, event):
        """Open compact agent and usage panels while keeping the strip tucked."""
        for kind, x0, y0, x1, y1, agent in self.agent_rows:
            if not (x0 <= event.x <= x1 and y0 <= event.y <= y1):
                continue
            if kind == 'peek-hermes-usage':
                self.config['console_tab'] = 'usage'
                self.config['console_open'] = True
                self.set_tuck(False)
            elif kind == 'peek-expand':
                self.set_tuck(False)
            elif kind.startswith('provider:') and kind.partition(':')[2] in core.USAGE_PROVIDERS:
                provider = kind.partition(':')[2]
                self._peek_usage_open = not (getattr(self, '_peek_usage_open', False)
                                             and self.config['usage_provider'] == provider)
                self._peek_open_id = None
                self._confirm_kill = None
                self.set_usage_provider(provider)
            elif kind == 'peek-usage-cycle':
                metrics = self._snapshot()[0]
                self.config['bar_mode'] = next_bar_mode(metrics, self.config['bar_mode'])
                self._save_config()
            elif kind == 'peek-usage-close':
                self._peek_usage_open = False
            elif kind == 'peek-open':
                self._raise_agent_window(agent)
            elif kind == 'peek-agent':
                self._peek_usage_open = False
                self._peek_open_id = None if self._peek_open_id == agent['id'] else agent['id']
                self._peek_details = True
                self._peek_panel_scroll = 0
                self._confirm_kill = None
            elif kind == 'peek-close':
                self._peek_open_id = None
                self._confirm_kill = None
            elif kind in ('peek-up', 'peek-down', 'peek-panel-up', 'peek-panel-down'):
                attribute = '_peek_panel_scroll' if kind.startswith('peek-panel') else '_peek_scroll'
                maximum = self._peek_layout.panel_scroll_max if kind.startswith('peek-panel') else self._peek_layout.rail_scroll_max
                step = px(120)
                if attribute == '_peek_panel_scroll':
                    viewport = self._peek_layout.panel_viewport_height
                    step = min(step, max(1, viewport//2), max(1, viewport-px(36)))
                movement = -step if kind.endswith('up') else step
                setattr(self, attribute, max(0, min(maximum, getattr(self, attribute)+movement)))
            else:
                return self._on_console_click(event)
            self._repaint()
            return True
        if self._peek_open_id is not None or getattr(self, '_peek_usage_open', False):
            self._peek_open_id = None
            self._peek_usage_open = False
            self._confirm_kill = None
            self._repaint()
        return False

    def _scroll_agents(self, pixels):
        if not self.config["console_open"] or self.config["console_tab"] != "agents":
            return
        self._agent_scroll = max(0, min(self._agent_scroll_max, self._agent_scroll + int(pixels)))
        self._repaint()

    def _on_agent_wheel(self, event):
        if self.config.get('tucked'):
            self._scroll_tucked_at(event, -event.delta/120*px(45))
            return
        if event.y >= SHADOW_PAD + BAR_H + TAB_H:
            self._scroll_agents(-event.delta / 120 * px(45))

    def _scroll_tucked_at(self, event, pixels):
        layout = self._peek_layout
        if layout is None:
            return
        for rect, attribute, maximum in ((layout.rail, '_peek_scroll', layout.rail_scroll_max),
                                          (layout.panel, '_peek_panel_scroll', layout.panel_scroll_max)):
            if rect and rect[0] <= event.x <= rect[2] and rect[1] <= event.y <= rect[3]:
                setattr(self, attribute, max(0, min(maximum, getattr(self, attribute)+int(pixels))))
                self._repaint()
                return

    def _reveal_agent(self, agent):
        # Opening a drawer or arming End session brings its identity into view.
        if getattr(self, 'config', {}).get('tucked'):
            self._peek_panel_scroll = 0
            return
        top = 0
        for row in core.sort_agents(self.agents):
            if row.get("id") == agent.get("id"):
                self._agent_scroll = top
                break
            top += core.agent_row_height(row, row.get("id") == self.agent_open)
            if row.get("id") == self.agent_open:
                top += core.agent_drawer_height(row)

    def _on_console_click(self, event):
        """The bar expands, the corner stroke tucks it away, a tab switches the
        pane, a row opens its drawer, End session arms a confirmation and
        only 'yes' ends a session."""
        for kind, x0, y0, x1, y1, agent in self.agent_rows:
            if not (x0 <= event.x <= x1 and y0 <= event.y <= y1):
                continue
            if kind in ("scroll-up", "scroll-down"):
                self._scroll_agents(px(-100 if kind == "scroll-up" else 100))
                return True
            if kind == "reading":
                if self.config.get("tucked"):
                    # The narrow strip still walks through individual limits.
                    metrics = self._snapshot()[0]
                    self.config["bar_mode"] = next_bar_mode(metrics, self.config["bar_mode"])
                else:
                    view = self.config.get("reading_view", "used")
                    self.config["reading_view"] = core.READING_VIEWS[
                        (core.READING_VIEWS.index(view) + 1) % len(core.READING_VIEWS)]
                self._save_config()
            elif kind in ('hermes-session', 'hermes-model'):
                self._navigate_hermes(kind, agent)
            elif kind.startswith("provider:"):
                provider = kind.partition(":")[2]
                if provider == "toggle":
                    provider = "claude" if self.config.get("usage_provider") == "codex" else "codex"
                self.set_usage_provider(provider)
            elif kind == "account":
                self.config["console_tab"] = "usage"
                self.config["console_open"] = True
                self._confirm_kill = None
                self._save_config()
            elif kind == "reply":
                agent['_reply_expanded'] = not agent.get('_reply_expanded', False)
            elif kind == "details":
                agent['_details_expanded'] = not agent.get('_details_expanded', False)
            elif kind == "tuck":
                self.set_tuck(True)
            elif kind == "bar":
                self.config["console_open"] = not self.config["console_open"]
                self._save_config()
            elif kind.startswith("tab:"):
                self.config["console_tab"] = kind[4:]
                self._confirm_kill = None
                self._save_config()
            elif kind == "yes":
                try:
                    if not terminate_agent(agent):
                        platform.show_error("Could not verify and stop this specific session. "
                                            "Open its chat to stop it there.")
                except PermissionError as error:
                    platform.show_error(str(error))
                self._confirm_kill = None
                self._agents_scan = 0       # refresh without clearing the other rows
            elif kind == "no":
                self._confirm_kill = None
            elif kind == "kill":
                if agent.get("state") == "closed":
                    # there is no process left to confirm killing, so the
                    # cross does the only thing left: clears the row away
                    self._dismiss([agent.get("id")])
                else:
                    self._confirm_kill = agent["id"]
                    self._reveal_agent(agent)
            elif kind == "dashboard":
                self.open_dashboard()
            elif kind == "settings":
                # The widget's settings are its own menu; the glyph opens it
                # rather than introducing a second place to change things.
                platform.popup_menu(self, event)
            elif kind == "clear":
                self._dismiss([a.get("id") for a in self.agents
                               if a.get("state") == "closed" and not a.get("sub")])
            elif kind == "open":
                self._raise_agent_window(agent)
            elif kind == "idle":
                self.idle_open = not self.idle_open
            elif kind == "idle-open":
                # A session with no process has no window to find: its link is the way in.
                if not platform.open_session_link(agent):
                    platform.show_error("Could not open this session. Open it in the Claude app.")
            elif kind == "hide":
                from .session_windows import window_agent
                target = window_agent(agent, getattr(self, 'agents', ()))
                if target is None or not hide_agent_window(target):
                    platform.show_error("Could not hide this window. It may have closed or changed. The agent was not stopped.")
                else:
                    self.root.after(150, lambda: self._finish_window_hide(target))
                self._sync_agent_windows()
            elif kind in ("permission", "permission-deny"):
                pending = agent.get("permissions") or []
                if pending:
                    item = pending[0]
                    decision = "deny" if kind == "permission-deny" else platform.review_permission(agent, item)
                    if decision:
                        result = answer_permission(os.path.join(core.CLAUDE_DIR, "widget-context"), item, decision)
                        if not result.get("ok"):
                            platform.show_error(result.get("error") or "Could not answer. Open the chat to check this request.")
                        self._agents_scan = 0
            else:                            # a row: one drawer at a time
                self._confirm_kill = None
                if getattr(self, 'config', {}).get('tucked'):
                    self._peek_details = not self._peek_details
                    self._peek_panel_scroll = 0
                    self._repaint()
                    return True
                self.agent_open = (None if self.agent_open == agent["id"]
                                   else agent["id"])
                if self.agent_open:
                    self._reveal_agent(agent)
            self._repaint()
            return True
        return False

    def _snap(self):
        """Snap back to a named dock when dropped near a corner."""
        width, height = self._bar_size
        chip_w = width - SHADOW_PAD * 2
        chip_h = height - SHADOW_PAD * 2
        left, top, screen_w, screen_h = self._screen_bounds()
        x = int(self.config["x"]) + SHADOW_PAD - left
        y = int(self.config["y"]) + SHADOW_PAD - top
        threshold = px(60)
        vertical = "top" if y < screen_h / 2 else "bottom"
        if x < threshold:
            horizontal = "left"
        elif x + chip_w > screen_w - threshold:
            horizontal = "right"
        elif abs((x + chip_w / 2) - screen_w / 2) < threshold:
            horizontal = "center"
        else:
            return
        if y < threshold or (y + chip_h) > screen_h - threshold:
            self.config["dock"] = "%s-%s" % (vertical, horizontal)
            self.config["x"] = self.config["y"] = None

    def run(self):
        self.root.mainloop()


def _stop_on_signal(widget):
    """Shut down cleanly when the process is asked to stop, and return a
    callable that puts the old handlers back.

    Default SIGTERM tears the process down where it stands, so ``main``'s
    ``finally`` never runs: the single-instance claim is left behind and the
    log gets no exit line, which makes a killed widget and a crashed one look
    identical afterwards. Ask Tk to quit instead - the handler runs between
    bytecodes, and the tick loop hands control back every frame."""
    previous = {}

    def stop(number, _frame):
        core.log_line("stopping on signal %d" % number)
        widget.quit()

    names = (signal.SIGTERM, signal.SIGINT) + ((signal.SIGHUP,) if hasattr(signal, "SIGHUP") else ())
    for number in names:
        try:
            previous[number] = signal.signal(number, stop)
        except (OSError, ValueError):
            pass            # not the main thread, or the platform lacks it

    def restore():
        for number, handler in previous.items():
            try:
                signal.signal(number, handler)
            except (OSError, ValueError):
                pass

    return restore


def main(argv=None):
    parser = argparse.ArgumentParser(description=APP_NAME + " for Windows and macOS")
    parser.add_argument("--demo", action="store_true", help="Use sample data without reading credentials or sessions")
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not platform.claim_single_instance(wait=4.0):
        # Said out loud: a restart that lost the race for the lock, or a second
        # copy opened beside a live widget, otherwise looks like nothing happened.
        core.log_line("not starting: another copy is already running")
        return 0
    core.log_line("start pid=%d python=%s platform=%s" % (os.getpid(), sys.version.split()[0], sys.platform))
    fault_log = None
    restore_signals = None
    try:
        os.makedirs(core.CONFIG_DIR, exist_ok=True)
        fault_log = open(core.LOG_PATH, "a", encoding="utf-8")
        faulthandler.enable(file=fault_log)
        widget = SmithAgentsWidget(demo=args.demo)
        restore_signals = _stop_on_signal(widget)
        smoke_errors = []
        if args.smoke_test:
            def finish_smoke():
                try:
                    widget._repaint()
                    assert widget.agent_rows, "No rendered hit targets"
                    if sys.platform == "darwin":
                        assert widget.root.view.image is not None, "No native image"
                        assert widget.root.panel.title() == APP_NAME, "Incorrect app name"
                    elif sys.platform == "win32":
                        assert widget.root.title() == APP_NAME, "Incorrect app name"
                    if args.demo:
                        from types import SimpleNamespace
                        from unittest.mock import patch
                        assert len(widget.metrics) == 3, "Demo data missing"
                        bounds = widget._screen_bounds()
                        with patch.object(widget, "_scan_agents"), patch.object(widget, "_screen_bounds",
                                return_value=(bounds[0], bounds[1], bounds[2], px(400))):
                            widget.config.update(console_open=True, console_tab="agents")
                            widget.agents = [demo_agents()[1]]
                            widget.agent_open = widget.agents[0]["id"]
                            widget._repaint()
                            assert widget._agent_scroll_max > 0, "Missing agent viewport"
                            if sys.platform == "win32":
                                widget.root.event_generate("<MouseWheel>", delta=-120,
                                    x=SHADOW_PAD + px(30), y=SHADOW_PAD + BAR_H + TAB_H + px(30))
                                assert widget._agent_scroll > 0, "Native mouse wheel did not scroll"
                            widget._scroll_agents(widget._agent_scroll_max)
                            def click(kind):
                                box = next(box for box in widget.agent_rows if box[0] == kind)
                                widget._on_console_click(SimpleNamespace(x=(box[1] + box[3]) / 2,
                                                                        y=(box[2] + box[4]) / 2))
                            click("details")
                            assert widget.agents[0]["_details_expanded"]
                            click("details")
                            assert not widget.agents[0]["_details_expanded"]
                            widget._scroll_agents(widget._agent_scroll_max)
                            click("kill")
                            assert widget._confirm_kill == widget.agents[0]["id"]
                            click("no")
                            assert widget._confirm_kill is None
                            click("provider:codex")
                            assert widget._snapshot()[0][0]['key'].startswith('codex:')
                            click("account")
                            assert widget.config['console_tab'] == 'usage'
                            click("tab:usage")
                            click("tab:stats")
                            assert widget._snapshot()[-1]['provider'] == 'codex'
                            click("provider:hermes")
                            click("tab:usage")
                            assert widget._last_paint_error is None, widget._last_paint_error
                            assert widget._snapshot()[-1]['tokens'] == 137600
                            click("tab:stats")
                            assert widget._snapshot()[-1]['session']['api_call_count'] == 12
                            click("provider:claude")
                            assert widget._snapshot()[0][0]['key'] == 'session'
                            click("tab:agents")
                            widget.config['tucked'] = True
                            widget.tuck_anim = 1.0
                            sample = widget.agents[0]
                            widget.agents = [dict(sample, id='smoke-%d' % i) for i in range(20)]
                            widget._repaint()
                            def peek_click(kind, identity=None):
                                def target():
                                    return next((box for box in widget.agent_rows if box[0] == kind
                                                 and (identity is None or box[-1]['id'] == identity)), None)
                                box = target()
                                while box is None and kind == 'peek-agent':
                                    previous_scroll = widget._peek_scroll
                                    peek_click('peek-down')
                                    assert widget._peek_scroll > previous_scroll, 'Agent scroll did not advance'
                                    box = target()
                                assert box is not None, 'Missing tuck control: '+kind
                                widget._on_peek_click(SimpleNamespace(x=(box[1]+box[3])/2,
                                                                     y=(box[2]+box[4])/2))
                            assert widget._peek_layout.rail_scroll_max > 0
                            peek_click('peek-agent', 'smoke-1')
                            assert widget._peek_open_id == 'smoke-1'
                            assert widget.config['tucked']
                            assert widget._peek_layout.panel is not None
                            peek_click('peek-agent', 'smoke-2')
                            assert widget._peek_open_id == 'smoke-2'
                            while widget._peek_panel_scroll < widget._peek_layout.panel_scroll_max:
                                peek_click('peek-panel-down')
                            peek_click('kill')
                            assert widget._confirm_kill == 'smoke-2'
                            peek_click('no')
                            peek_click('peek-close')
                            assert widget._peek_open_id is None
                            peek_click('peek-down')
                            assert widget._peek_scroll > 0
                            with patch.object(widget, '_save_config'):
                                for edge in tucked.EDGES:
                                    widget.set_tuck(True, side=edge)
                                    widget._repaint()
                                    assert widget._peek_layout.horizontal == (edge in ('top', 'bottom'))
                                    if sys.platform == 'darwin':
                                        frame = widget.root.panel.frame()
                                        actual = (round(frame.origin.x*platform.RASTER_SCALE),
                                            round((platform._desktop_top()-frame.origin.y-frame.size.height)
                                                  *platform.RASTER_SCALE))
                                        assert max(abs(a-b) for a, b in zip(actual, widget._paint_xy)) <= 1, \
                                            'Native window shifted away from its screen-edge position'
                                    previous_provider = widget.config['usage_provider']
                                    peek_click('provider:'+('codex' if previous_provider == 'claude' else 'claude'))
                                    assert widget.config['usage_provider'] != previous_provider
                                    assert widget.config['tucked'] and widget._peek_usage_open
                                    previous_mode = widget.config['bar_mode']
                                    peek_click('peek-usage-cycle')
                                    assert widget.config['bar_mode'] != previous_mode
                                    peek_click('peek-usage-close')
                                    assert not widget._peek_usage_open
                                    peek_click('peek-agent', 'smoke-1')
                                    assert widget._peek_open_id == 'smoke-1'
                                    if edge == 'top':
                                        assert widget._peek_layout.panel[1] > widget._peek_layout.rail[3]
                                    elif edge == 'bottom':
                                        assert widget._peek_layout.panel[3] < widget._peek_layout.rail[1]
                                    peek_click('peek-close')
                                # A drag ending over a control must only move.
                                rail = widget._peek_layout.rail
                                x, y = rail[0]+px(12), rail[1]+px(20)
                                origin = widget._paint_xy
                                widget._on_press(SimpleNamespace(x=x, y=y, x_root=origin[0]+x, y_root=origin[1]+y))
                                end = SimpleNamespace(x=x, y=y, x_root=bounds[0]+bounds[2]//2, y_root=bounds[1]+px(2))
                                widget._on_drag(end)
                                widget._on_release(end)
                                assert widget.config['tuck_side'] == 'top'
                                assert widget._peek_open_id is None
                                assert widget.config['tucked']
                            # Demo checks never persist their temporary layout.
                            widget.config['tucked'] = False
                    core.log_line("smoke test passed")
                except Exception:
                    smoke_errors.append(traceback.format_exc())
                    core.log_line("smoke test failed\n" + smoke_errors[-1])
                finally:
                    widget.quit()
            widget.root.after(1800, finish_smoke)
        widget.run()
        return 1 if smoke_errors else 0
    except Exception:
        core.log_line("crash\n" + traceback.format_exc().rstrip())
        raise
    finally:
        if restore_signals:
            restore_signals()
        platform.release_single_instance()
        if fault_log:
            faulthandler.disable()
            fault_log.close()
        core.log_line("exit pid=%d" % os.getpid())

if __name__ == "__main__":
    sys.exit(main())
