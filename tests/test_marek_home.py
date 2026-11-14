from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from sim.core import run, schema
from sim.day import slots
from sim.night.body import marek_home_tonight
from sim.world.world import World
from tests.support import REPO, make_world_run

# Hand-written from people.md 3.1, not computed by the function.  True means he
# is home for the night starting on that day.  Only the Thursday 12 November
# night (day 2) and the last night shift, Monday 30 November (day 20), are away;
# Wednesday 11 November is in the nights week but the plant is shut, so home.
EXPECTED_HOME_DAY_1_TO_28 = [
    True,   # 1  Wed 11 Nov, shut
    False,  # 2  Thu 12 Nov, nights week
    True,   # 3  Fri 13 Nov, nights week but not a worked night
    True,   # 4  Sat 14 Nov
    True,   # 5  Sun 15 Nov; the morning after is the mornings week
    True,   # 6  Mon 16 Nov, mornings
    True,   # 7  Tue 17 Nov
    True,   # 8  Wed 18 Nov
    True,   # 9  Thu 19 Nov
    True,   # 10 Fri 20 Nov
    True,   # 11 Sat 21 Nov
    True,   # 12 Sun 22 Nov
    True,   # 13 Mon 23 Nov, afternoons
    True,   # 14 Tue 24 Nov
    True,   # 15 Wed 25 Nov
    True,   # 16 Thu 26 Nov
    True,   # 17 Fri 27 Nov
    True,   # 18 Sat 28 Nov
    True,   # 19 Sun 29 Nov; not the Monday night
    False,  # 20 Mon 30 Nov, the last night shift
    True,   # 21 Tue 1 Dec, mornings from Tuesday
    True,   # 22 Wed 2 Dec
    True,   # 23 Thu 3 Dec
    True,   # 24 Fri 4 Dec
    True,   # 25 Sat 5 Dec
    True,   # 26 Sun 6 Dec
    True,   # 27 Mon 7 Dec, afternoons
    True,   # 28 Tue 8 Dec
]


class MarekHomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(
            Path(cls.temp.name),
            people=REPO / "world_src" / "people",
        )
        cls.world = World.load(cls.root)
        cls.state = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_days_one_to_twenty_eight_match_the_hand_list(self) -> None:
        self.assertEqual(len(EXPECTED_HOME_DAY_1_TO_28), 28)
        for day, expected in enumerate(EXPECTED_HOME_DAY_1_TO_28, 1):
            with self.subTest(day=day, date=self.world.date(day)):
                self.assertIs(
                    marek_home_tonight(self.world, self.state, day),
                    expected,
                    msg=f"day {day} ({self.world.date(day)})",
                )

    def test_the_shut_night_is_home_and_would_otherwise_be_a_worked_night(self) -> None:
        self.assertEqual(self.world.date(1), "2026-11-11")
        self.assertTrue(marek_home_tonight(self.world, self.state, 1))
        # Remove only the shut exception: Wednesday is a worked night in the
        # nights week starting Monday 9 November.
        availability = dict(
            self.world.people["marek"]["availability"])
        availability["shut"] = []
        open_plant = SimpleNamespace(
            people={"marek": {"availability": availability}},
            date=self.world.date,
        )
        self.assertFalse(marek_home_tonight(open_plant, self.state, 1))

    def test_sunday_night_belongs_to_the_morning_after_week(self) -> None:
        # people.md: "the night of Sunday 8 Nov is away" because the morning
        # after is Monday 9 November, in the nights week starting that day.
        world = SimpleNamespace(
            people=self.world.people,
            date=lambda day: ("2026-11-08" if day == 0
                              else self.world.date(day)),
        )
        self.assertFalse(marek_home_tonight(world, self.state, 0))

    def test_nights_monday_then_mornings_works_only_the_monday_night(self) -> None:
        self.assertEqual(self.world.date(19), "2026-11-29")
        self.assertEqual(self.world.date(20), "2026-11-30")
        self.assertEqual(self.world.date(21), "2026-12-01")
        self.assertTrue(marek_home_tonight(self.world, self.state, 19))
        self.assertFalse(marek_home_tonight(self.world, self.state, 20))
        self.assertTrue(marek_home_tonight(self.world, self.state, 21))

    def test_missing_marek_file_returns_false(self) -> None:
        empty = SimpleNamespace(people={}, date=self.world.date)
        self.assertFalse(marek_home_tonight(empty, self.state, 2))


class JournalTodayTests(unittest.TestCase):
    @staticmethod
    def state_with_nine_hours():
        state = schema.fixture_fork_state()
        state["person"]["body"]["hours_driven"] = 9.0
        state["person"]["body"]["back"] = 3
        return state

    @staticmethod
    def plan(routine=None, constraints=None):
        return {
            "date": "2026-11-19",
            "weekday": "Thursday",
            "weather": {"line": "Rain since 14."},
            "routine": routine or [],
            "constraints": constraints or [],
        }

    def test_journal_today_names_the_hours_and_the_i20_from_a_routine_block(self) -> None:
        text = slots.today(
            self.state_with_nine_hours(), self.plan([{"car": "i20"}]),
            None, "21:30", journal=True,
        )
        self.assertTrue(text.startswith("Thursday 19 November, 21:30. Rain since 14."))
        self.assertIn("9 hours of lessons, in the i20.", text)
        self.assertIn("The lower back aches.", text)

    def test_journal_today_reads_the_no_rio_constraint_too(self) -> None:
        text = slots.today(
            self.state_with_nine_hours(),
            self.plan([{"car": None}], ["no_rio"]),
            None, "21:30", journal=True,
        )
        self.assertIn("9 hours of lessons, in the i20.", text)

    def test_journal_today_without_an_i20_signal_is_the_rio(self) -> None:
        text = slots.today(
            self.state_with_nine_hours(), self.plan([{"car": None}]),
            None, "21:30", journal=True,
        )
        self.assertIn("9 hours of lessons, in the Rio.", text)


if __name__ == "__main__":
    unittest.main()
