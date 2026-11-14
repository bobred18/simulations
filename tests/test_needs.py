from __future__ import annotations

import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from sim.core import schema
from sim.world import needs


class FakeDraws:
    def __init__(self, values=None):
        self.values = dict(values or {})
        self.calls = []

    def world(self, key, used_for, beat="plan", step=0):
        self.calls.append((key, used_for))
        return self.values.get(key, 0.5)


def _world():
    days = []
    start = date(2026, 11, 11)
    for number in range(1, 9):
        current = start + timedelta(days=number - 1)
        days.append({
            "day": number, "date": current.isoformat(),
            "weekday": current.strftime("%A"),
            "frost": number == 2, "fog": False, "rain": number == 3,
            "snow": number == 4, "line": "weather",
        })
    people = {
        "marek": {
            "availability": {"weeks": {
                "2026-11-09": "nights", "2026-11-16": "mornings",
            }},
            "agenda": [{"date": "2026-11-12", "what": "work",
                        "draw_key": "agenda:marek:leave", "p": 0.8}],
        },
        "weronika": {
            "availability": {"pattern": "phone_only"},
            "agenda": [{"date": "2026-12-02", "what": "exam",
                        "draw_key": "exam:weronika:2026-12-02", "p": 0.45}],
        },
    }
    return SimpleNamespace(
        days=lambda: len(days), day=lambda number: days[number - 1],
        date=lambda number: days[number - 1]["date"],
        people=people,
        pupils_by_id={
            "sebastian": {"id": "sebastian", "p_pass": 1 / 3},
        },
    )


class NeedsGrammarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = _world()
        self.state = schema.fixture_fork_state()
        self.state["person"]["flags"].update({
            "works_at_wiraz": True, "window_open": True, "other": False,
        })
        self.state["pupils"]["sebastian"] = schema.new(
            "PupilState", hours=0, exams=[], status="active")
        self.ctx = needs.NeedsContext(
            state=self.state, day=2, world=self.world,
            draws=FakeDraws({"exam:sebastian:2026-11-12": 0.1}),
        )

    def check(self, text, expected, ctx=None):
        parsed = needs.parse(text, self.world)
        self.assertEqual(needs.holds(parsed, ctx or self.ctx), expected, text)

    def test_flags_and_negation(self) -> None:
        self.check("works_at_wiraz", True)
        self.check("flag:works_at_wiraz", True)
        self.check("!flag:works_at_wiraz", False)
        self.check("!flag:other", True)
        self.check({"flag": "window_open", "value": True}, True)
        self.check({"weekday": ["tue", "Thursday"]}, True)
        self.check({"weekday": "Thursday"}, True)

    def test_wants_secrets_projects_and_verdicts(self) -> None:
        self.state["others"]["zbigniew"]["wants"]["half_garage"] = "open"
        self.check("want:zbigniew.half_garage=open", True)
        self.check("want:zbigniew.half_garage=granted", False)
        self.check("secret:zbigniew.manual=hidden", True)
        self.state["others"]["zbigniew"]["secrets"]["manual"]["revealed_day"] = 3
        self.check("secret:zbigniew.manual=revealed", True)
        self.check("project:overlock=open", True)
        self.check("project:overlock!=gone", True)
        self.check("pupil:szymon.verdict in [first]", True)
        self.check("pupil:szymon.verdict in [never, third_or_later]", False)
        self.check("pupil:sebastian.verdict in [never]", False)

    def test_draw_forms_use_the_world_and_log_needs(self) -> None:
        draws = FakeDraws({"exam:sebastian:2026-11-12": 0.1,
                           "agenda:marek:leave": 0.9})
        ctx = needs.NeedsContext(self.state, 2, self.world, draws=draws)
        self.check("draw:exam:sebastian:2026-11-12=pass", True, ctx)
        self.check("draw:agenda:marek:leave=fail", True, ctx)
        self.check("draw:exam:sebastian:2026-11-12 < 0.2", True, ctx)
        self.assertEqual([call[1] for call in draws.calls], ["needs"] * 3)

    def test_draw_without_p_is_a_load_error(self) -> None:
        with self.assertRaises(needs.NeedsError):
            needs.parse("draw:made_up:key=pass", self.world)
        self.assertAlmostEqual(
            needs.draw_p(self.world, "exam:sebastian:2026-11-12"), 1 / 3)

    def test_weather_first_relationship_last_night_and_shift(self) -> None:
        self.check("weather:frost", True)
        self.check("weather:sleet_or_snow", False)
        self.check("first:frost", True)
        self.check("first:rain", False)
        self.check("rel:weronika.closeness >= 0.5", True)
        self.check("rel:weronika.hidden_tension < 0.2", False)
        self.check("last_night:window_open", True)
        self.state["date"] = "2026-11-18"
        shift_ctx = needs.NeedsContext(self.state, 6, self.world,
                                       draws=self.ctx.draws)
        self.check("marek_shift:mornings", True, shift_ctx)
        self.check("marek_shift:afternoons", False, shift_ctx)

    def test_malformed_predicates_are_rejected(self) -> None:
        for text in ("want:marek", "secret:a.b=maybe", "project:x",
                     "rel:a.b ~ 1", "draw:key=maybe", "weather:hot",
                     "pupil:x.verdict in []", {"flag": "x"}):
            with self.subTest(text=text):
                with self.assertRaises(needs.NeedsError):
                    needs.parse(text, self.world)


if __name__ == "__main__":
    unittest.main()
