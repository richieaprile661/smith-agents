"""``--demo`` shows every part of the widget from made-up data: a session's
step list, its turn clock and the Open sessions panel included."""
import time
import unittest

from test_core import core, SmithAgentsWidget
from smith_agents import app_sessions, sample_data, session_windows


class DemoSessionTests(unittest.TestCase):
    def rows(self, state):
        return [row for row in sample_data.demo_sessions() if row["state"] == state]

    def test_a_working_session_has_a_step_in_hand_and_a_turn_clock_that_runs(self):
        row = next(row for row in self.rows("working") if row.get("steps"))
        statuses = [step["status"] for step in row["steps"]]
        self.assertIn("completed", statuses)
        self.assertEqual(statuses.count("in_progress"), 1)
        self.assertIn("pending", statuses)
        now = time.time()
        running = core.agent_turn_seconds(row, now)
        self.assertGreater(running, 60)
        # The sample rows are rebuilt every second; the turn they show is one turn.
        again = next(row for row in self.rows("working") if row.get("steps"))
        self.assertEqual(core.agent_turn_seconds(again, now + 10), running + 10)

    def test_a_finished_session_shows_its_steps_done_and_how_long_the_turn_took(self):
        row = next(row for row in self.rows("done") if row.get("steps"))
        self.assertTrue(all(step["status"] == "completed" for step in row["steps"]))
        self.assertRegex(core.agent_steps_line(row, time.time()), r"^\d+/\d+ · last turn \d\d:\d\d$")

    def test_the_figure_gallery_keeps_one_step_list_a_state_and_every_figure(self):
        plain = core.demo_agents(all_figures=True)
        rows = sample_data.demo_sessions()
        self.assertEqual([row["id"] for row in rows[:len(plain)]], [row["id"] for row in plain])
        self.assertEqual(rows[-1]["provider"], "hermes")
        self.assertEqual(sorted(row["state"] for row in rows if row.get("steps")), ["done", "working"])

    def test_the_rows_draw_with_their_steps_listed(self):
        row = next(row for row in self.rows("working") if row.get("steps"))
        shut = core.agents_height([row], None)
        self.assertGreater(core.agents_height([row], row["id"]), shut)
        self.assertGreater(shut, core.agents_height([dict(row, steps=[])], None))
        image, _boxes = core.render_console([], None, {}, [row], time.time(), tab="agents", open_id=row["id"])
        self.assertGreater(image.height, 0)


class DemoOpenSessionsTests(unittest.TestCase):
    def test_the_panel_has_sessions_of_every_age_and_some_to_close(self):
        idle = sample_data.demo_idle()
        self.assertEqual(set(idle), set(app_sessions.summary([], set(), 0)))
        for count in ("working", "today", "recent", "stale_count"):
            self.assertGreater(idle[count], 0, count)
        self.assertEqual(idle["total"], idle["working"] + idle["today"] + idle["recent"] + idle["stale_count"])
        self.assertEqual(len(idle["stale"]), idle["stale_count"])
        self.assertTrue(any(row["worktree"] for row in idle["stale"]))

    def test_the_panel_draws_shut_and_open(self):
        idle = sample_data.demo_idle()
        self.assertGreater(core.idle_panel_height(idle, True), core.idle_panel_height(idle, False))
        _image, boxes = core.render_console([], None, {}, [], 0, tab="agents", idle=idle, idle_open=True)
        self.assertEqual([box[0] for box in boxes].count("idle-open"), idle["stale_count"])

    def test_a_sample_session_has_no_link_into_the_real_claude_app(self):
        for row in sample_data.demo_idle()["stale"]:
            self.assertIsNone(session_windows.desktop_app_url(row)[0])


class DemoWidgetTests(unittest.TestCase):
    def widget(self, demo):
        widget = SmithAgentsWidget.__new__(SmithAgentsWidget)
        widget.demo = demo
        widget.config = dict(core.DEFAULTS, demo_figures=True)
        widget.agents, widget.idle, widget._agents_scan = [], None, 0
        return widget

    def test_demo_puts_the_steps_and_the_open_sessions_on_screen(self):
        widget = self.widget(True)
        widget._scan_agents(time.time())
        self.assertTrue(any(row.get("steps") for row in widget.agents))
        self.assertEqual(widget.idle["total"], sample_data.demo_idle()["total"])

    def test_demo_figures_beside_real_sessions_invents_no_open_sessions(self):
        widget = self.widget(False)
        widget._scan_agents(time.time())
        self.assertIsNone(widget.idle)
        self.assertFalse(any(row.get("steps") for row in widget.agents))


if __name__ == "__main__":
    unittest.main()
