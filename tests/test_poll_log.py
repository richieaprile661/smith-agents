"""A usage poll that starts failing, fails differently or recovers leaves one
line in the log, so a stale reading can be explained afterwards."""
import threading
import unittest
from unittest.mock import Mock, patch

from test_core import core, SmithAgentsWidget
from smith_agents import app, codex_usage, hermes_account, hermes_usage


def rounds(widget, event, count):
    """Let a poll loop run ``count`` rounds, then stop it."""
    left = [count]

    def wait(_delay=None):
        left[0] -= 1
        if left[0] <= 0:
            widget.stopping.set()
        return widget.stopping.is_set()
    event.wait.side_effect = wait


class PollLogTests(unittest.TestCase):
    def setUp(self):
        widget = SmithAgentsWidget.__new__(SmithAgentsWidget)
        widget.lock = threading.Lock()
        widget.stopping = threading.Event()
        widget.config = dict(core.DEFAULTS)
        widget.cached_at = None
        widget._scan_local = Mock()
        self.widget = widget
        self.lines = []
        log = patch.object(app, "log_line", self.lines.append)
        log.start()
        self.addCleanup(log.stop)

    def claude(self, *results):
        widget = self.widget
        widget.wake = Mock()
        rounds(widget, widget.wake, len(results))
        with patch.object(app, "fetch_usage", side_effect=list(results)), \
             patch.object(app, "save_cache"), patch.object(app.allowance_log, "record"):
            widget._poll_loop()

    def test_a_claude_fetch_that_keeps_failing_is_logged_once(self):
        lapsed = core.UsageError("auth", "Run Claude Code and sign in to connect usage.")
        self.claude(lapsed, lapsed, lapsed)
        self.assertEqual(self.lines, ["Claude usage: auth: Run Claude Code and sign in to connect usage."])

    def test_a_new_reason_and_the_recovery_are_each_logged(self):
        reading = ({"five_hour": {"utilization": 12, "resets_at": None}}, {"subscriptionType": "max"})
        self.claude(core.UsageError("ratelimit", "rate limited by the usage endpoint"),
                    core.UsageError("network", "offline: timed out"), reading, reading)
        self.assertEqual(self.lines, ["Claude usage: ratelimit: rate limited by the usage endpoint",
                                      "Claude usage: network: offline: timed out",
                                      "Claude usage: working again"])

    def test_a_fetch_that_works_from_the_start_says_nothing(self):
        self.claude(({"five_hour": {"utilization": 12, "resets_at": None}}, {}))
        self.assertEqual(self.lines, [])

    def test_an_unexpected_failure_is_named_by_type_and_its_text_stays_out(self):
        self.claude(RuntimeError("Authorization: Bearer secret-token"))
        self.assertEqual(self.lines, ["Claude usage: other: RuntimeError"])

    def codex(self, *results):
        widget = self.widget
        widget.codex_data = {"metrics": [], "stats": None, "credits": None,
                             "usage_error": "Loading Codex usage…", "stats_error": "Loading Codex stats…"}
        widget.codex_wake = Mock()
        rounds(widget, widget.codex_wake, len(results))
        with patch.object(codex_usage, "fetch", side_effect=list(results)), \
             patch("smith_agents.codex_hooks.atomic_json"), patch.object(app.allowance_log, "record"):
            widget._codex_poll_loop()

    def test_a_codex_failure_is_logged_once_and_so_is_its_recovery(self):
        closed = codex_usage.Unavailable("Codex usage connection closed.")
        self.codex(closed, closed, {"limits": {}, "activity": {}})
        self.assertEqual(self.lines, ["Codex usage: Codex usage connection closed.",
                                      "Codex usage: working again"])

    def test_a_codex_reading_that_fails_alone_is_named(self):
        self.codex({"limits": {}, "activity_error": "Update Codex to read these account statistics."},
                   ValueError("/srv/private/thing"))
        self.assertEqual(self.lines, ["Codex usage: statistics: Update Codex to read these account statistics.",
                                      "Codex usage: Codex usage unavailable (ValueError)"])

    def test_codex_limits_failing_alone_or_with_statistics_read_plainly(self):
        self.codex({"limits_error": "Sign in to Codex to read account usage.", "activity": {}},
                   {"limits_error": "Codex usage request timed out.",
                    "activity_error": "Update Codex to read these account statistics."})
        self.assertEqual(self.lines, [
            "Codex usage: Sign in to Codex to read account usage.",
            "Codex usage: Codex usage request timed out.; statistics: Update Codex to read these account statistics."])

    def test_a_saved_usage_failure_is_logged_once_and_so_is_its_recovery(self):
        widget = self.widget
        widget.hermes_data = {"error": None}
        widget.hermes_wake = Mock()
        rounds(widget, widget.hermes_wake, 4)
        busy = hermes_usage.Unavailable("Hermes database unavailable · retrying")
        with patch.object(hermes_usage, "fetch", side_effect=[busy, busy, {"error": None}, {"error": None}]):
            widget._hermes_poll_loop()
        self.assertEqual(self.lines, ["Hermes usage: Hermes database unavailable · retrying",
                                      "Hermes usage: working again"])

    def test_a_balance_failure_is_logged_once_and_so_is_its_recovery(self):
        widget = self.widget
        widget.hermes_account = {"reading": None, "spend": None, "updated": None, "error": None}
        widget.hermes_spend = Mock()
        widget.stopping = Mock(wraps=widget.stopping)
        rounds(widget, widget.stopping, 4)
        away = hermes_account.Unavailable("Nous balance unavailable · retrying")
        with patch.object(hermes_account, "install", return_value="/hermes"), \
             patch.object(hermes_account, "read", side_effect=[away, away, OSError("/srv/private/thing"), {"left": 3.0}]):
            widget._hermes_account_loop()
        self.assertEqual(self.lines, ["Nous balance: Nous balance unavailable · retrying",
                                      "Nous balance: Nous balance unavailable (OSError)",
                                      "Nous balance: working again"])


if __name__ == "__main__":
    unittest.main()
