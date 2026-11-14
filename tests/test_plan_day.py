from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from sim.core import run
from sim.day.runner import MemoryLogWriter
from sim.world.plan import plan_day
from sim.world.select import _weight
from sim.world.world import World
from tests.support import make_world_run


class PlanDayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name))
        cls.world = World.load(cls.root)
        cls.state = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def plan(self, day: int, log=None):
        return plan_day(self.state, day, self.world, log)

    def test_day_kinds_on_days_one_to_five(self) -> None:
        expected = {1: "holiday", 2: "lesson_day", 3: "lesson_day",
                    4: "saturday", 5: "sunday"}
        for day, kind in expected.items():
            with self.subTest(day=day):
                self.assertEqual(self.plan(day)["kind"], kind)
                self.assertEqual(self.plan(day)["weekday"], {
                    1: "Wednesday", 2: "Thursday", 3: "Friday",
                    4: "Saturday", 5: "Sunday"}[day])

    def test_monday_and_tuesday_blocks(self) -> None:
        monday = self.plan(6)
        self.assertEqual(len(monday["routine"]), 2)
        self.assertEqual(monday["routine"][0]["time"], "07:00")
        self.assertEqual(monday["routine"][1]["time"], "13:00")
        monday_ids = {
            entry["id"] for block in monday["routine"] for entry in block["pupils"]
        } | {
            entry["pupil_id"] for block in monday["routine"]
            for entry in block["cancellations"]
        }
        self.assertEqual(monday_ids,
                         {"banas", "natalia", "damian", "julia", "oksana"})
        tuesday = self.plan(7)
        self.assertEqual(len(tuesday["routine"]), 2)
        self.assertEqual(tuesday["routine"][1]["place"], "Mirogoszcz")
        tuesday_ids = {
            entry["id"] for block in tuesday["routine"] for entry in block["pupils"]
        } | {
            entry["pupil_id"] for block in tuesday["routine"]
            for entry in block["cancellations"]
        }
        self.assertEqual(tuesday_ids, {"oliwia", "damian", "teresa", "szymon", "natalia"})

    def test_weekend_shapes(self) -> None:
        saturday = self.plan(4)
        self.assertEqual(len(saturday["routine"]), 1)
        self.assertEqual(saturday["routine"][0]["time"], "09:00")
        self.assertIn("Igiełka", saturday["routine"][0]["place"])
        sunday = self.plan(5)
        self.assertEqual(len(sunday["routine"]), 1)
        self.assertEqual(sunday["routine"][0]["place"], "the garage")
        holiday = self.plan(1)
        self.assertEqual(len(holiday["routine"]), 1)
        self.assertEqual(holiday["routine"][0]["place"], "the garage")

    def test_cancellation_draw_is_recorded(self) -> None:
        log = MemoryLogWriter()
        self.plan(6, log)
        keys = [entry["payload"]["key"] for entry in log.entries
                if entry["kind"] == "draw"]
        self.assertTrue(keys)
        self.assertTrue(any(key.startswith("cancel:") for key in keys), keys)
        self.assertTrue(all(entry["payload"]["used_for"] for entry in log.entries
                            if entry["kind"] == "draw"))

    def test_step_count_formula_and_bonus(self) -> None:
        holiday = self.plan(1)["free_time"]["steps"]
        energy = self.state["person"]["mood"]["energy"]
        base = round(2 + 4 * 72 / 100 * energy)
        self.assertEqual(holiday, min(7, base + 2))
        lesson = self.plan(2)["free_time"]["steps"]
        self.assertEqual(lesson, min(7, base))
        self.assertLessEqual(holiday, 7)

    def test_money_dated_item_on_the_fifteenth(self) -> None:
        plan = self.plan(5)
        money = [item for item in plan["dated"] if item.get("source") == "money"]
        self.assertEqual(len(money), 1)
        self.assertEqual(money[0]["id"], "dated:money")
        self.assertEqual(money[0]["amount"], -640)

    def test_event_from_the_fixture_deck(self) -> None:
        events = [self.plan(day)["event"] for day in (1, 2, 3)]
        self.assertTrue(any(events), events)
        self.assertTrue(all(card_id in self.world.deck_by_id
                            for card_id in events if card_id))
        log = MemoryLogWriter()
        self.plan(1, log)
        keys = [entry["payload"]["key"] for entry in log.entries
                if entry["kind"] == "draw"]
        self.assertIn("events:1:is", keys)
        self.assertIn("events:1:kind", keys)


class TagWeightTests(unittest.TestCase):
    def test_recent_shared_tags_halve_the_weight(self) -> None:
        world = SimpleNamespace(deck_by_id={
            "a": {"id": "a", "tags": ["fence", "phone"]},
            "b": {"id": "b", "tags": ["phone"]},
        })
        card = {"id": "c", "weight": 2.0, "tags": ["phone"]}
        state = {"deck_use": {"a": {"uses": 1, "last_day": 2}}}
        self.assertEqual(_weight(card, world, state, 3), 1.0)
        state = {"deck_use": {"a": {"uses": 1, "last_day": 1}}}
        self.assertEqual(_weight(card, world, state, 10), 2.0)


class NoDeckTests(unittest.TestCase):
    def test_no_deck_means_no_event(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name), run_id="nodeck", deck=None)
            world = World.load(root)
            state = run.read_snapshot(run.fork_dir(root, "S"), 0)
            for day in (1, 2, 3):
                with self.subTest(day=day):
                    self.assertIsNone(plan_day(state, day, world)["event"])


if __name__ == "__main__":
    unittest.main()
