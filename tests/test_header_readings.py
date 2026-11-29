import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

_config = tempfile.TemporaryDirectory(prefix="widget-header-tests-")
os.environ["SMITH_AGENTS_CONFIG_DIR"] = _config.name
# These layout tests measure the line-figure themes; Matrix portraits have
# their own fresh-process coverage in test_portraits.
Path(_config.name, "config.json").write_text('{"theme": "claude"}')

from PIL import ImageDraw
from smith_agents import core
from smith_agents.app import SmithAgentsWidget
from smith_agents.sample_data import demo_payload


class HeaderReadingTests(unittest.TestCase):
    def test_values_keep_zero_distinct_from_missing_reset(self):
        metric = {"pct": 0, "resets_at": None}
        self.assertEqual(core.header_reading_value(metric, "used"), "0%")
        self.assertEqual(core.header_reading_value(metric, "remaining"), "100%")
        self.assertEqual(core.header_reading_value(metric, "reset"), "—")
        metric.update(pct=71, resets_at="2026-09-12T12:00:00Z")
        self.assertEqual(core.header_reading_value(metric, "remaining"), "29%")
        self.assertEqual(core.header_reading_value(metric, "reset"), core.reset_stamp(metric['resets_at']))

    def test_account_strip_opens_usage_without_changing_reading_or_provider(self):
        metrics = core.build_metrics(demo_payload())
        widget = SmithAgentsWidget.__new__(SmithAgentsWidget)
        widget.config = dict(core.DEFAULTS, console_tab='agents', console_open=True)
        widget._save_config = Mock()
        widget._repaint = Mock()
        _, widget.agent_rows = core.render_console(metrics, None, {}, [], 0, provider='claude')
        box = next(b for b in widget.agent_rows if b[0] == 'account')
        widget._on_console_click(SimpleNamespace(x=(box[1]+box[3])/2, y=(box[2]+box[4])/2))
        self.assertEqual(widget.config['console_tab'], 'usage')
        self.assertEqual(widget.config['reading_view'], 'used')
        self.assertEqual(widget.config['usage_provider'], 'claude')
        self.assertTrue(widget.config['console_open'])
        widget._save_config.assert_called_once()
        widget._repaint.assert_called_once()

    def test_tucked_reading_still_cycles_individual_limits(self):
        widget = SmithAgentsWidget.__new__(SmithAgentsWidget)
        widget.config = dict(core.DEFAULTS, tucked=True)
        widget.agent_rows = [('reading', 0, 0, 100, 100, None)]
        widget._snapshot = Mock(return_value=(core.build_metrics(demo_payload()),))
        widget._save_config = Mock()
        widget._repaint = Mock()
        widget._on_console_click(SimpleNamespace(x=50, y=50))
        self.assertEqual(widget.config['bar_mode'], 'session')
        self.assertEqual(widget.config['reading_view'], 'used')

    def test_header_has_signal_fields_and_independent_provider_lamps(self):
        metrics = core.build_metrics(demo_payload())
        for provider in ('claude', 'codex', 'hermes'):
            chip = core.console_base((core.CONSOLE_W, core.BAR_H))
            pen = Mock(wraps=ImageDraw.Draw(chip))
            boxes = core.render_console_bar(chip, pen, metrics, metrics[0], None, {}, 0,
                                            False, provider=provider)
            texts = [call.args[1] for call in pen.text.call_args_list]
            expected = {'Smith', 'Tokens', 'Est. cost', 'Session · auto scale'} if provider == 'hermes' else {'Smith', '5h', 'week', 'used'}
            self.assertTrue(expected <= set(texts))
            pen.rounded_rectangle.assert_not_called()
            self.assertNotIn('reading', [box[0] for box in boxes])
            self.assertEqual([box[0] for box in boxes[:3]], ['provider:claude', 'provider:codex', 'provider:hermes'])
            widget = SmithAgentsWidget.__new__(SmithAgentsWidget)
            widget.agent_rows = boxes
            widget.set_usage_provider, widget._repaint = Mock(), Mock()
            for box in boxes[:3]:
                widget._on_console_click(SimpleNamespace(x=(box[1]+box[3])/2, y=(box[2]+box[4])/2))
                widget.set_usage_provider.assert_called_with(box[0].partition(':')[2])
            active, inactive = core.provider_lamp(provider, True), core.provider_lamp(provider, False)
            self.assertGreater(sum(active.getchannel('A').tobytes()), sum(inactive.getchannel('A').tobytes()))

    def test_header_matches_windows_not_primary_secondary_order_or_scoped_models(self):
        from smith_agents import codex_usage
        metrics = codex_usage.build_metrics({'rateLimitsByLimitId': {
            'extra': {'primary': {'usedPercent': 99, 'windowDurationMins': 300}},
            'codex': {'primary': {'usedPercent': 31, 'windowDurationMins': 10080},
                      'secondary': {'usedPercent': 71, 'windowDurationMins': 300}}}})
        five, week = core.header_usage_metrics(metrics, 'codex')
        self.assertEqual((five['pct'], week['pct']), (71, 31))
        self.assertEqual(core.header_usage_metrics(metrics[:1], 'codex'), [None, week])
        self.assertEqual(core.header_usage_metrics([], 'codex'), [None, None])
        self.assertEqual(core.header_usage_metrics(core.build_metrics(demo_payload()), 'hermes'), [None, None])

    def weekly_only(self, scoped=True):
        """A plan with no five hour limit: the account sends weekly limits alone."""
        limits = [{"kind": "weekly_all", "percent": 55, "resets_at": "2026-12-04T16:00:00Z"}]
        if scoped:
            limits.append({"kind": "weekly_scoped", "percent": 48, "resets_at": "2026-12-04T16:00:00Z",
                           "scope": {"model": {"display_name": "Fable"}}})
        return core.build_metrics({"limits": limits})

    def test_a_plan_without_a_five_hour_limit_gives_its_field_to_the_model_limit(self):
        with_session = core.build_metrics(demo_payload())
        self.assertEqual([label for label, _ in core.header_slots(with_session, 'claude')], ['5h', 'week'])
        slots = core.header_slots(self.weekly_only(), 'claude')
        self.assertEqual([(label, metric['pct']) for label, metric in slots], [('week', 55), ('Fable', 48)])
        # header_usage_metrics is the same two fields without their names.
        self.assertEqual(core.header_usage_metrics(self.weekly_only(), 'claude'), [m for _, m in slots])

    def test_the_five_hour_field_stays_when_there_is_nothing_to_put_in_it(self):
        label, metric = core.header_slots(self.weekly_only(scoped=False), 'claude')[0]
        self.assertEqual((label, metric), ('5h', None))
        self.assertEqual(core.header_slots([], 'claude'), [('5h', None), ('week', None)])

    def test_an_old_reading_keeps_the_five_hour_field_as_unknown(self):
        """A five hour reading dropped for being out of date is not a plan
        without the limit: the field stays, empty."""
        slots = core.header_slots(self.weekly_only(), 'claude', stale=True)
        self.assertEqual([label for label, _ in slots], ['5h', 'week'])
        self.assertIsNone(slots[0][1])

    def test_the_header_names_the_field_it_shows(self):
        chip = core.console_base((core.CONSOLE_W, core.BAR_H))
        pen = Mock(wraps=ImageDraw.Draw(chip))
        core.render_header_signal(pen, self.weekly_only(), 'claude')
        texts = [call.args[1] for call in pen.text.call_args_list]
        self.assertEqual(texts[:4], ['week', '55%', 'Fable', '48%'])
        self.assertNotIn('5h', texts)

    def test_signal_fields_count_used_cells_in_provider_colour(self):
        from PIL import Image
        for provider in ('codex', 'claude'):
            for used, expected in ((0, 0), (71, 71), (100, 100), (None, 0)):
                chip = Image.new('RGBA', (core.px(29), core.px(29)))
                core.draw_signal_field(ImageDraw.Draw(chip), {'pct': used} if used is not None else None,
                                       provider, 0, 0)
                lit = sum(chip.getpixel((core.px(x*3), core.px(y*3))) == core.provider_accent(provider)
                          for y in range(10) for x in range(10))
                self.assertEqual(lit, expected)

    def test_smith_and_agents_are_live_text_with_the_same_font_and_size(self):
        chip = core.console_base((core.CONSOLE_W, core.BAR_H + core.TAB_H))
        pen = Mock(wraps=ImageDraw.Draw(chip))
        with patch.object(chip, 'alpha_composite', wraps=chip.alpha_composite) as composite:
            core.render_console_bar(chip, pen, [], None, None, {'done': 4}, 0, True,
                                    provider='claude', header_frame=0)
            core.render_tabs(chip, pen, 'agents', 0)
        labels = {call.args[1]: call for call in pen.text.call_args_list}
        smith, agents = labels['Smith'], labels['Agents']
        self.assertIs(smith.kwargs['font'], agents.kwargs['font'])
        self.assertEqual(smith.kwargs['font'].size, core.px(16))
        self.assertEqual(smith.args[0][0], agents.args[0][0])
        self.assertAlmostEqual(smith.args[0][0], core.CONSOLE_W/6, delta=core.px(1))
        self.assertEqual(smith.kwargs['anchor'], 'ms')
        self.assertEqual(agents.kwargs['anchor'], 'ms')
        self.assertNotIn('Ready', labels)
        pen.ellipse.assert_not_called()
        bounds = pen.textbbox(smith.args[0], 'Smith', font=smith.kwargs['font'], anchor='ms')
        self.assertLess(bounds[3], core.BAR_H)
        figure, (figure_x, figure_y) = composite.call_args_list[0].args
        self.assertLessEqual(figure_y+figure.height, bounds[1])
        self.assertAlmostEqual(figure_x+figure.width/2, smith.args[0][0], delta=1)



if __name__ == '__main__':
    unittest.main()
