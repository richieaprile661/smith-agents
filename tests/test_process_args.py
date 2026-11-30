"""psutil 7.2.2 on macOS answers cmdline() for a process that exits mid-read by
returning a result with an error set, which Python raises as SystemError.
Every reader must take that as "this process cannot be read", not as a crash."""
import ast
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import psutil

from test_core import core
from smith_agents import codex_hooks, codex_sessions, hermes_sessions, process_args

PACKAGE = Path(core.__file__).parent


def exit_race():
    error = SystemError("<built-in function proc_cmdline> returned a result with an exception set")
    error.__cause__ = PermissionError(13, "force permission denied (originated from sysctl(KERN_PROCARGS2) -> errno 0)")
    return error


def process(pid, arguments, name="codex"):
    found = Mock(pid=pid, info={"pid": pid, "name": name})
    found.exe.return_value = "/opt/tools/" + name
    found.create_time.return_value = 100.0
    found.open_files.return_value = []
    found.cmdline.side_effect = [arguments] if isinstance(arguments, BaseException) else None
    found.cmdline.return_value = arguments
    return found


class ProcessArgumentsTests(unittest.TestCase):
    def test_a_process_that_exits_mid_read_is_reported_as_unreadable(self):
        with self.assertRaises(psutil.AccessDenied):
            process_args.cmdline(process(7, exit_race()))

    def test_arguments_are_returned_as_psutil_gives_them(self):
        self.assertEqual(process_args.cmdline(process(7, ["codex", "app-server"])), ["codex", "app-server"])

    def test_any_other_system_error_is_not_hidden(self):
        with self.assertRaises(SystemError):
            process_args.cmdline(process(7, SystemError("bad argument to internal function")))

    def test_codex_scan_passes_over_the_exiting_process_and_keeps_the_rest(self):
        found = [process(7, exit_race()), process(8, ["codex", "app-server"])]
        with patch.object(psutil, "process_iter", return_value=found), \
             patch.object(codex_sessions, "open_files", return_value=[]):
            self.assertEqual(codex_sessions.processes(), [
                {"pid": 8, "created": 100.0, "server": True, "files": [], "files_known": True}])

    def test_codex_hook_finds_no_owner_in_an_exiting_parent(self):
        with patch.object(psutil, "Process") as own:
            own.return_value.parents.return_value = [process(7, exit_race())]
            self.assertIsNone(codex_hooks.owner_process())

    def test_hermes_owner_is_unknown_while_its_process_exits(self):
        found = process(42, exit_race(), "python3")
        with patch.object(psutil, "Process", return_value=found):
            self.assertIsNone(hermes_sessions.owner({"pid": 42, "process_start_time": 100.0}))

    @unittest.skipUnless(sys.platform == "darwin", "macOS backend")
    def test_mac_never_signals_a_process_it_could_not_identify(self):
        from smith_agents import platform_darwin as mac
        found = process(42, exit_race(), "claude")
        found.uids.return_value = Mock(real=os.getuid())
        with patch.object(psutil, "Process", return_value=found), patch.object(mac, "pid_alive", return_value=True):
            self.assertFalse(mac.terminate_agent({"pid": 42, "started_at": 100.0}))
        found.send_signal.assert_not_called()

    def test_no_reader_asks_psutil_for_arguments_directly(self):
        direct = []
        for path in sorted(PACKAGE.glob("*.py")):
            if path.name == "process_args.py":
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                        and node.func.attr == "cmdline" and not (isinstance(node.func.value, ast.Name)
                                                                 and node.func.value.id == "process_args"):
                    direct.append("%s:%d" % (path.name, node.lineno))
        self.assertEqual(direct, [])


if __name__ == "__main__":
    unittest.main()
