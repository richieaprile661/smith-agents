"""Plan usage read from the file the Claude desktop app's sessions keep."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from PIL import ImageDraw

from test_core import core, SmithAgentsWidget
from smith_agents import usage_feed

NOW = 1_800_000_000.0
HOUR = 3600


def iso(at):
    return datetime.fromtimestamp(at, timezone.utc).isoformat()


def feed(at=NOW, limits=None, **extra):
    if limits is None:
        limits = [{"kind": "seven_day", "percent_used": 17, "resets_at": iso(NOW + 100 * HOUR)}]
    return dict({"version": 1, "updated_at": int(at * 1000), "rate_limits": limits}, **extra)


def signed(key, pct, reset, label=None):
    return {"key": key, "label": label or key, "detail": key, "pct": pct, "severity": "normal",
            "resets_at": reset, "active": False}


class ParseTests(unittest.TestCase):
    def test_the_app_windows_become_the_widgets_session_and_week(self):
        metrics, at = usage_feed.parse(feed(limits=[
            {"kind": "five_hour", "percent_used": 23.5, "resets_at": iso(NOW + HOUR)},
            {"kind": "seven_day", "percent_used": 17, "resets_at": iso(NOW + 100 * HOUR)}]), NOW)
        self.assertEqual(at, NOW)
        self.assertEqual([(m["key"], m["label"], m["pct"]) for m in metrics],
                         [("session", "5h", 23.5), ("weekly", "week", 17.0)])
        self.assertEqual(metrics[1]["resets_at"], iso(NOW + 100 * HOUR))
        self.assertEqual(metrics[1]["detail"], "Week · all")
        self.assertTrue(all(m["read_at"] == NOW and m["source"] == "app" for m in metrics))

    def test_a_window_the_widget_has_no_place_for_or_cannot_read_is_passed_over(self):
        metrics, _ = usage_feed.parse(feed(limits=[
            {"kind": "spend_limit", "percent_used": 40},
            {"kind": "five_hour", "percent_used": True},
            {"kind": "five_hour", "percent_used": float("nan")},
            "seven_day",
            {"kind": "seven_day", "percent_used": 130, "resets_at": 7}]), NOW)
        self.assertEqual([(m["key"], m["pct"], m["resets_at"]) for m in metrics], [("weekly", 100.0, None)])

    def test_a_file_with_no_usable_reading_is_no_reading(self):
        for data in ([], "x", None, {}, feed(version=2), feed(limits=[]), feed(limits="none"),
                     feed(limits=[{"kind": "spend_limit", "percent_used": 3}]),
                     dict(feed(), updated_at="today"), dict(feed(), updated_at=True),
                     feed(at=NOW + HOUR)):          # written in the future: a wrong clock
            self.assertIsNone(usage_feed.parse(data, NOW), data)


class ReadTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.dir = Path(self.home.name)

    def write(self, folder, content):
        path = self.dir / "plugins" / "data" / folder / "usage.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path

    def test_without_the_mod_there_is_nothing_to_read(self):
        self.assertIsNone(usage_feed.read(self.dir, NOW))
        self.write("some-other-mod-local", feed())
        self.assertIsNone(usage_feed.read(self.dir, NOW))

    def test_the_newest_reading_wins_whichever_copy_of_the_mod_wrote_it(self):
        self.write("smith-usage-feed-local-mods", feed(at=NOW - 2 * HOUR, limits=[
            {"kind": "seven_day", "percent_used": 11}]))
        self.write("smith-usage-feed-smith-agents", feed(at=NOW - 60))
        self.write("smith-usage-feed-inline", "{ half written")
        metrics, at = usage_feed.read(self.dir, NOW)
        self.assertEqual((metrics[0]["pct"], at), (17.0, NOW - 60))

    def test_a_file_too_large_to_be_a_reading_is_not_opened(self):
        self.write("smith-usage-feed-x", json.dumps(feed(padding="x" * usage_feed.MAX_FILE)))
        self.assertIsNone(usage_feed.read(self.dir, NOW))


class MergeTests(unittest.TestCase):
    def test_each_reading_is_judged_by_when_it_was_taken(self):
        old = dict(signed("session", 80, iso(NOW - HOUR)), read_at=NOW - 3 * HOUR)
        new = dict(signed("weekly", 17, iso(NOW + 100 * HOUR)), read_at=NOW - 60)
        # The list's own time would keep the session reading; its own drops it.
        self.assertEqual(core.current_readings([old, new], NOW - 30, NOW), [new])

    def test_the_newer_reading_of_each_limit_is_shown(self):
        week_signed = dict(signed("weekly", 9, iso(NOW + 100 * HOUR)), read_at=NOW - 30 * HOUR)
        fable = dict(signed("scoped", 16, iso(NOW + 100 * HOUR), "Fable"), read_at=NOW - 30 * HOUR)
        week_app = dict(signed("weekly", 17, iso(NOW + 100 * HOUR)), read_at=NOW - 60)
        five_app = dict(signed("session", 4, iso(NOW + HOUR)), read_at=NOW - 60)
        merged = core.merge_readings([week_signed, fable], [week_app, five_app])
        self.assertEqual([(m["key"], m["pct"]) for m in merged],
                         [("session", 4), ("weekly", 17), ("scoped", 16)])
        fresh_signed = dict(week_signed, read_at=NOW - 10)
        self.assertEqual(core.merge_readings([fresh_signed], [week_app])[0]["pct"], 9)
        self.assertEqual(core.merge_readings([], [week_app]), [week_app])
        self.assertEqual(core.merge_readings([fable], []), [fable])

    def test_a_live_signed_in_reading_is_not_displaced_by_a_newer_one_from_the_app(self):
        """The two sources round differently. Taking whichever came last would
        flip the number by a point every few minutes."""
        week_signed = dict(signed("weekly", 18, iso(NOW + 100 * HOUR)), read_at=NOW - 240, live=True)
        week_app = dict(signed("weekly", 17, iso(NOW + 100 * HOUR)), read_at=NOW - 5)
        five_app = dict(signed("session", 4, iso(NOW + HOUR)), read_at=NOW - 5)
        merged = core.merge_readings([week_signed], [week_app, five_app])
        self.assertEqual([(m["key"], m["pct"]) for m in merged], [("session", 4), ("weekly", 18)])


class HeaderTests(unittest.TestCase):
    def texts(self, metrics, **kwargs):
        chip = core.console_base((core.CONSOLE_W, core.BAR_H))
        pen = Mock(wraps=ImageDraw.Draw(chip))
        core.render_header_signal(pen, metrics, 'claude', **kwargs)
        return pen.text.call_args_list

    def mixed(self):
        return [dict(signed("weekly", 17, iso(NOW + 100 * HOUR), "week"), live=True),
                signed("scoped", 16, iso(NOW + 100 * HOUR), "Fable")]

    def test_a_live_week_beside_a_kept_model_limit_is_not_called_a_last_reading(self):
        calls = self.texts(self.mixed(), stale=True)
        texts = [call.args[1] for call in calls]
        self.assertEqual(texts[:4], ['week', '17%', 'Fable', '16%'])
        self.assertEqual(texts[-1], 'used')
        fills = {call.args[1]: call.kwargs['fill'] for call in calls}
        self.assertEqual(fills['17%'], core.provider_accent('claude'))
        self.assertNotEqual(fills['16%'], core.provider_accent('claude'))    # kept, not live: dim

    def test_readings_that_are_all_kept_still_say_so(self):
        kept = [dict(metric, live=False) for metric in self.mixed()]
        self.assertEqual(self.texts(kept, stale=True)[-1].args[1], 'Last reading · used')

    def test_the_account_line_follows_the_reading_it_names(self):
        self.assertFalse(core.account_summary(self.mixed(), 'claude', data_notice='x').startswith('Last reading'))
        kept = [dict(metric, live=False) for metric in self.mixed()]
        self.assertTrue(core.account_summary(kept, 'claude', data_notice='x').startswith('Last reading'))


class WidgetTests(unittest.TestCase):
    def widget(self, error=("ratelimit", "rate limited by the usage endpoint")):
        w = SmithAgentsWidget.__new__(SmithAgentsWidget)
        w.lock = threading.Lock()
        w.config = {"usage_provider": "claude", "bar_mode": "worst", "console_tab": "usage", "interval": 300}
        w.metrics = [signed("weekly", 9, iso(NOW + 100 * HOUR), "week"),
                     signed("scoped", 16, iso(NOW + 100 * HOUR), "Fable")]
        w.stats, w.spend, w.plan, w.active, w.agents = {}, None, None, [], []
        w.error, w.updated_at = error, datetime.fromtimestamp(NOW - 30 * HOUR)
        w.codex_data = {"metrics": [], "stats": {}, "usage_error": None, "stats_error": None}
        w.feed = usage_feed.parse(feed(at=NOW - 60), NOW)
        return w

    def at(self, moment=NOW):
        return patch("smith_agents.app.time.time", return_value=moment)

    def test_the_apps_week_replaces_the_kept_one_and_the_model_limit_stays(self):
        w = self.widget()
        with self.at():
            shown = w._snapshot()[0]
        self.assertEqual([(m["key"], m["pct"], bool(m.get("live"))) for m in shown],
                         [("weekly", 17.0, True), ("scoped", 16, False)])
        with self.at():
            self.assertEqual(w._data_notice(), "Fable cached " + core.reading_stamp(
                w.updated_at, datetime.fromtimestamp(NOW)))

    def test_with_only_the_apps_readings_the_notice_says_what_is_missing(self):
        w = self.widget()
        w.metrics = []
        with self.at():
            self.assertEqual([m["key"] for m in w._snapshot()[0]], ["weekly"])
            self.assertEqual(w._data_notice(), "From the Claude app · model limits need sign-in")
        w.error = None
        with self.at():
            self.assertIsNone(w._data_notice())

    def test_a_fresh_signed_in_reading_is_shown_over_an_older_one_from_the_app(self):
        w = self.widget(error=None)
        w.updated_at = datetime.fromtimestamp(NOW - 200)      # older than the app's, and live
        with self.at():
            self.assertEqual([(m["key"], m["pct"]) for m in w._snapshot()[0]], [("weekly", 9), ("scoped", 16)])

    def test_the_apps_reading_stops_counting_as_live_after_a_day_and_goes_at_its_reset(self):
        w = self.widget()
        w.metrics = []
        with self.at(NOW + 25 * HOUR):
            self.assertEqual([bool(m.get("live")) for m in w._snapshot()[0]], [False])
        with self.at(NOW + 101 * HOUR):
            self.assertEqual(w._snapshot()[0], [])

    def test_a_failed_sign_in_fetch_is_no_alarm_while_the_app_supplies_the_reading(self):
        w = self.widget()
        with self.at():
            self.assertIsNone(w._snapshot()[4])
            self.assertFalse(w.usage_alert())
        w.feed = usage_feed.parse(feed(at=NOW - 60, limits=[{"kind": "seven_day", "percent_used": 95}]), NOW)
        with self.at():
            self.assertTrue(w.usage_alert())           # a limit nearly spent still flags
        w.feed = None
        with self.at():
            self.assertEqual(w._snapshot()[4], w.error)
            self.assertTrue(w.usage_alert())

    def test_the_tucked_view_labels_a_kept_reading_and_not_a_live_one(self):
        w = self.widget()
        with self.at():
            shown = w._snapshot()[0]
        week, fable = shown
        self.assertIsNone(w._usage_notice(week))
        self.assertEqual(w._usage_notice(fable), w.error[1])
        self.assertEqual(w._usage_notice(None), w.error[1])
        w.error = None
        self.assertIsNone(w._usage_notice(fable))

    def test_the_dashboard_is_handed_the_same_readings_the_widget_shows(self):
        """With the sign-in lapsed the page had only the kept week, while the
        widget beside it showed the app's newer one."""
        from smith_agents.dashboard import account
        w = self.widget()
        with self.at(), patch("smith_agents.app.hermes_account.install", return_value=None):
            claude = w._account_readings()[0]
            page = account.Readings(w._account_readings).snapshot()["providers"][0]
        self.assertEqual([(m["key"], m["pct"]) for m in claude["metrics"]], [("weekly", 17.0), ("scoped", 16)])
        self.assertEqual((claude["observed_at"], claude["error"]), (NOW - 60, None))
        self.assertEqual([(limit["key"], limit["used"]) for limit in page["limits"]],
                         [("weekly", 17.0), ("scoped", 16)])
        self.assertFalse(page["stale"])

    def test_the_dashboard_is_not_handed_a_reading_whose_window_has_reset(self):
        w = self.widget()
        w.feed = None
        with self.at(NOW + 101 * HOUR), patch("smith_agents.app.hermes_account.install", return_value=None):
            claude = w._account_readings()[0]
        self.assertEqual((claude["metrics"], claude["error"]), ([], w.error[1]))

    def test_a_widget_without_a_feed_shows_what_it_did_before(self):
        w = self.widget()
        w.feed = None
        with self.at():
            self.assertEqual([m["pct"] for m in w._snapshot()[0]], [9, 16])
            self.assertTrue(w._data_notice().startswith("Cached "))


if __name__ == "__main__":
    unittest.main()
