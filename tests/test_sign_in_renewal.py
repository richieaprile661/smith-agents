"""Claude Code's sign-in lapses some hours after Claude Code last ran. With the
switch on, the widget has Claude Code renew it: the widget still never reads,
renews, copies or logs the token itself."""
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from test_core import core, SmithAgentsWidget
from smith_agents import app, sign_in_renewal

READING = ({"seven_day": {"utilization": 12, "resets_at": None}}, {"subscriptionType": "max"})


class CommandTests(unittest.TestCase):
    def renew(self, **result):
        run = Mock(**dict({"return_value": Mock(returncode=0)}, **result))
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(sign_in_renewal, "executable", return_value="/somewhere/claude"), \
             patch.object(sign_in_renewal.subprocess, "run", run):
            outcome = sign_in_renewal.renew(str(Path(folder, "renewal")))
            made = Path(folder, "renewal").is_dir()
        return outcome, run, made

    def test_it_runs_claude_code_once_with_no_tools_and_nothing_saved(self):
        outcome, run, made = self.renew()
        self.assertEqual(outcome, "ran")
        self.assertTrue(made)
        (command,), options = run.call_args
        self.assertEqual(command[:2], ["/somewhere/claude", "-p"])
        for flag in ("--no-session-persistence", "--strict-mcp-config", "--disable-slash-commands"):
            self.assertIn(flag, command)
        # No tool can be called, so the run can do nothing but answer.
        self.assertEqual(command[command.index("--tools") + 1], "")
        # --bare never reads the saved sign-in, so it could not renew it.
        self.assertNotIn("--bare", command)
        self.assertTrue(options["cwd"].endswith("renewal"))
        self.assertGreater(options["timeout"], 0)
        self.assertNotIn("shell", options)

    def test_what_claude_code_prints_is_never_kept(self):
        _, run, _ = self.renew()
        options = run.call_args[1]
        self.assertEqual((options["stdin"], options["stdout"], options["stderr"]),
                         (subprocess.DEVNULL, subprocess.DEVNULL, subprocess.DEVNULL))
        self.assertNotIn("capture_output", options)

    def test_it_uses_claude_codes_own_sign_in_and_never_an_api_key(self):
        """A key or a route left in the environment would be used in place of
        the sign-in: the key would be billed and the sign-in left lapsed."""
        grubby = {"PATH": "/bin", "HOME": "/home/me", "ANTHROPIC_API_KEY": "k", "ANTHROPIC_BASE_URL": "u",
                  "CLAUDE_CODE_ENTRYPOINT": "x", "CLAUDECODE": "1", "claude_config_dir": "/elsewhere"}
        self.assertEqual(sign_in_renewal.environment(grubby), {"PATH": "/bin", "HOME": "/home/me"})
        with patch.dict(sign_in_renewal.os.environ, grubby, clear=True):
            _, run, _ = self.renew()
        self.assertEqual(run.call_args[1]["env"], {"PATH": "/bin", "HOME": "/home/me"})

    def test_each_way_it_can_go_wrong_has_its_own_outcome(self):
        self.assertEqual(self.renew(return_value=Mock(returncode=1))[0], "failed")
        self.assertEqual(self.renew(side_effect=subprocess.TimeoutExpired("claude", 1))[0], "timeout")
        self.assertEqual(self.renew(side_effect=OSError("gone"))[0], "failed")
        with patch.object(sign_in_renewal, "executable", return_value=None), \
             patch.object(sign_in_renewal.subprocess, "run") as run:
            self.assertEqual(sign_in_renewal.renew("/nowhere"), "missing")
        run.assert_not_called()
        self.assertEqual(set(sign_in_renewal.SAID), {"ran", "failed", "timeout", "missing"})

    def test_a_script_shim_is_not_run(self):
        """A .cmd shim needs a shell, and nothing here goes through a shell."""
        with tempfile.TemporaryDirectory() as folder:
            real = Path(folder, "claude.exe")
            real.write_text("")
            with patch.object(sign_in_renewal.shutil, "which", return_value=str(Path(folder, "claude.cmd"))), \
                 patch.object(sign_in_renewal, "_usual_places", return_value=[]):
                self.assertIsNone(sign_in_renewal.executable())
            with patch.object(sign_in_renewal.shutil, "which", return_value=str(real)):
                self.assertEqual(sign_in_renewal.executable(), str(real))
            with patch.object(sign_in_renewal.shutil, "which", return_value=None), \
                 patch.object(sign_in_renewal, "_usual_places", return_value=[Path(folder, "absent"), real]), \
                 patch.object(sign_in_renewal.os, "access", return_value=True):
                self.assertEqual(sign_in_renewal.executable(), str(real))


class RejectedTokenTests(unittest.TestCase):
    def fetch(self, error):
        self.addCleanup(error.close)
        with patch.object(core, "read_oauth", return_value={"accessToken": "not-a-real-token"}), \
             patch.object(core.urllib.request, "urlopen", side_effect=error):
            with self.assertRaises(core.UsageError) as raised:
                core.fetch_usage()
        return raised.exception

    def test_only_a_token_the_endpoint_turned_down_is_one_to_renew(self):
        def http(code):
            return core.urllib.error.HTTPError("https://example.invalid", code, "no", {}, None)
        self.assertTrue(self.fetch(http(401)).rejected)
        self.assertTrue(self.fetch(http(403)).rejected)
        self.assertFalse(self.fetch(http(429)).rejected)
        self.assertFalse(self.fetch(http(500)).rejected)
        # Never signed in: there is nothing for Claude Code to renew.
        with patch.object(core.platform, "read_credentials", side_effect=OSError("absent")):
            with self.assertRaises(core.UsageError) as raised:
                core.read_oauth()
        self.assertFalse(raised.exception.rejected)


class WidgetTests(unittest.TestCase):
    def setUp(self):
        widget = SmithAgentsWidget.__new__(SmithAgentsWidget)
        widget.lock = threading.Lock()
        widget.stopping = threading.Event()
        widget.config = dict(core.DEFAULTS)
        widget.cached_at = None
        widget._scan_local = Mock()
        widget._save_config = Mock()
        widget.wake = Mock()
        self.widget = widget
        self.lines = []
        log = patch.object(app, "log_line", self.lines.append)
        log.start()
        self.addCleanup(log.stop)

    def poll(self, *results, outcome="ran", waits=None):
        """Run the Claude poll over ``results``; the loop stops at its last wait."""
        widget = self.widget
        left = [waits or len(results)]

        def wait(_delay=None):
            left[0] -= 1
            if left[0] <= 0:
                widget.stopping.set()
        widget.wake.wait.side_effect = wait
        with patch.object(app, "fetch_usage", side_effect=list(results)) as fetch, \
             patch.object(app, "save_cache"), patch.object(app.allowance_log, "record"), \
             patch.object(sign_in_renewal, "renew", return_value=outcome) as renew:
            widget._poll_loop()
        return fetch, renew

    def rejected(self):
        return core.UsageError("auth", "token rejected (401) - run claude to refresh", rejected=True)

    def test_it_is_off_until_switched_on(self):
        self.assertIs(core.DEFAULTS["renew_sign_in"], False)
        _, renew = self.poll(self.rejected())
        renew.assert_not_called()
        self.assertEqual(self.lines, ["Claude usage: auth: token rejected (401) - run claude to refresh"])

    def test_a_rejected_token_is_renewed_and_usage_is_read_again_at_once(self):
        self.widget.config["renew_sign_in"] = True
        fetch, renew = self.poll(self.rejected(), READING, waits=1)
        renew.assert_called_once_with(core.RENEWAL_DIR)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(self.widget.wake.wait.call_count, 1)      # no wait between the two reads
        self.assertIsNone(self.widget.error)
        self.assertEqual([metric["key"] for metric in self.widget.metrics], ["weekly"])
        self.assertEqual(self.lines, ["Claude sign-in: asked Claude Code to renew it"])

    def test_it_is_asked_once_an_hour_at_most(self):
        self.widget.config["renew_sign_in"] = True
        clock = [1_000_000.0]
        with patch.object(app.time, "time", side_effect=lambda: clock[0]):
            _, renew = self.poll(self.rejected(), self.rejected(), self.rejected(), waits=2)
            self.assertEqual(renew.call_count, 1)
            self.assertEqual(self.lines, ["Claude sign-in: asked Claude Code to renew it",
                                          "Claude usage: auth: token rejected (401) - run claude to refresh"])
            clock[0] += sign_in_renewal.GAP_S + 1
            self.widget.stopping.clear()
            _, renew = self.poll(self.rejected(), READING, waits=1)
            self.assertEqual(renew.call_count, 1)

    def test_a_renewal_that_did_not_run_leaves_the_failure_showing(self):
        self.widget.config["renew_sign_in"] = True
        for outcome, said in (("failed", "Claude Code could not renew it"),
                              ("timeout", "Claude Code did not answer in time"),
                              ("missing", "Claude Code was not found")):
            self.lines.clear()
            self.widget.__dict__.pop("_renewal_at", None)
            self.widget.__dict__.pop("_poll_faults", None)
            self.widget.stopping.clear()
            fetch, _ = self.poll(self.rejected(), outcome=outcome)
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(self.widget.error[0], "auth")
            self.assertEqual(self.lines, ["Claude sign-in: " + said,
                                          "Claude usage: auth: token rejected (401) - run claude to refresh"])

    def test_other_failures_are_not_a_reason_to_run_claude_code(self):
        self.widget.config["renew_sign_in"] = True
        _, renew = self.poll(core.UsageError("auth", "Run Claude Code and sign in to connect usage."),
                             core.UsageError("ratelimit", "rate limited by the usage endpoint"),
                             core.UsageError("network", "offline: timed out"))
        renew.assert_not_called()

    def test_the_switch_is_saved_and_switching_it_on_reads_usage_now(self):
        widget = self.widget
        widget._renew_var = Mock()
        widget.toggle_renew_sign_in()
        self.assertIs(widget.config["renew_sign_in"], True)
        widget._renew_var.set.assert_called_with(True)
        widget._save_config.assert_called_once()
        widget.wake.set.assert_called_once()
        widget.toggle_renew_sign_in()
        self.assertIs(widget.config["renew_sign_in"], False)
        widget.wake.set.assert_called_once()

    def test_every_menu_has_the_switch(self):
        package = Path(core.SCRIPT_DIR)
        found = {name: (package / name).read_text(encoding="utf-8").count('"Keep Claude sign-in fresh"')
                 for name in ("platform_darwin.py", "platform_win32.py")}
        # macOS has one menu; Windows has the tray menu and the right-click menu.
        self.assertEqual(found, {"platform_darwin.py": 1, "platform_win32.py": 2})


class RowTests(unittest.TestCase):
    def test_the_renewal_run_never_shows_as_a_session(self):
        """Claude Code lists itself as a session for the two seconds it runs."""
        with tempfile.TemporaryDirectory() as directory:
            for name, cwd in (("1.json", core.RENEWAL_DIR), ("2.json", str(Path(directory, "shop")))):
                Path(directory, name).write_text(json.dumps(
                    {"pid": 4000 + int(name[0]), "sessionId": "session-" + name[0], "cwd": cwd,
                     "startedAt": 1000, "status": "busy"}), encoding="utf-8")
            with patch.object(core, "SESSIONS_DIR", directory), \
                 patch.object(core.platform, "session_process_start", return_value=0), \
                 patch.object(core, "_pid_alive", return_value=True), \
                 patch.object(core, "_agent_transcript", return_value=None), \
                 patch.object(core, "list_subagents", return_value=[]):
                rows = core._list_claude_agents()
        self.assertEqual([row["id"] for row in rows], ["session-2"])
        self.assertEqual(Path(core.RENEWAL_DIR).parent, Path(core.CONFIG_DIR))


if __name__ == "__main__":
    unittest.main()
