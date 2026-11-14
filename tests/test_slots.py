from __future__ import annotations

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from sim.day import slots, templates
from sim.world.plan import plan_day
from sim.world.world import World
from tests.support import make_world_run


class SlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name))
        cls.world = World.load(cls.root)
        cls.state = cls.world_state()

    @classmethod
    def world_state(cls):
        from sim.core import run

        return run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def plan(self, day: int = 1):
        return plan_day(self.state, day, self.world)

    def test_when_words_cases(self) -> None:
        day = "2026-11-16"
        self.assertEqual(slots.when_words(7, 7, day), "today")
        self.assertEqual(slots.when_words(6, 7, day), "yesterday")
        self.assertEqual(slots.when_words(5, 7, day), "last Saturday")
        self.assertEqual(slots.when_words(4, 7, day), "three days ago")
        self.assertEqual(slots.when_words(0, 20, day), "two weeks ago")
        far_year = (date(2026, 11, 16) - timedelta(days=4380)).year
        self.assertEqual(slots.when_words(0, 4380, day), f"in {far_year}")

    def test_fit_items_drops_lowest_score_first(self) -> None:
        result = slots.fit_items([(3.0, "a a a"), (1.0, "b b b")], 3)
        self.assertEqual(result, "a a a")

    def test_each_budget_drops_whole_items(self) -> None:
        offers = [
            {"key": f"k{index}", "line": " ".join(["word"] * 20)}
            for index in range(10)
        ]
        rendered = slots.room(offers)
        self.assertTrue(rendered)
        for line in rendered.splitlines():
            self.assertEqual(len(line.split()), 21, line)
        self.assertLessEqual(len(rendered.split()), slots.BUDGET["room"])

    def test_earlier_today_drops_the_oldest_first(self) -> None:
        outputs = [
            {"time": "06:00", "beat": "wake",
             "text": f"item{index} " + " ".join(["word"] * 20)}
            for index in range(25)
        ]
        rendered = slots.earlier_today(outputs)
        self.assertNotIn("item0 ", rendered)
        self.assertIn("item24 ", rendered)
        self.assertLessEqual(len(rendered.split()), slots.BUDGET["earlier_today"])

    def test_empty_slot_renders_as_nothing(self) -> None:
        messages = templates.render("[[{today}\n]]tail", {"today": ""})
        self.assertEqual(messages[0]["content"], "tail")

    def test_today_line_and_journal_line(self) -> None:
        plan = self.plan(2)
        line = slots.today(self.state, plan, self.world, "06:40")
        self.assertIn("Thursday 12 November", line)
        self.assertIn("You slept 6 hours", line)
        journal = slots.today(self.state, plan, self.world, "21:30", journal=True)
        self.assertIn("21:30", journal)
        self.assertIn("degrees", journal)

    def test_dream_nothing_line(self) -> None:
        self.assertEqual(slots.dream(self.state), "You do not remember your dreams.")

    def test_room_lines_are_key_colon_line(self) -> None:
        text = slots.room([
            {"key": "notes", "line": "the pad, a pen on it"},
            {"key": "project:overlock", "line": "the overlock on the bench"},
        ])
        self.assertEqual(
            text,
            "notes: the pad, a pen on it\nproject:overlock: the overlock on the bench",
        )

    def test_preoccupations_carry_the_file_tail(self) -> None:
        text = slots.preoccupations(self.state, 1, self.world)
        self.assertIn("overlock.md, the last lines:", text)
        self.assertIn("Textima", text)


if __name__ == "__main__":
    unittest.main()
