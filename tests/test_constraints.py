from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from sim.cli.new_run import create_run
from sim.core import schema
from sim.world import constraints
from sim.world.plan import plan_day
from sim.world.world import World
from tests.support import REPO


class ConstraintTableTests(unittest.TestCase):
    def test_every_data_constraint_has_a_row(self) -> None:
        found: set[str] = set()
        for name in ("deck.jsonl", "cards_people.jsonl"):
            path = REPO / "world_src" / name
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                card = json.loads(line)
                effects = list(card.get("effects") or [])
                for option in card.get("options") or []:
                    effects.extend(option.get("effects") or [])
                for effect in effects:
                    if "consequence" in effect:
                        found.add(effect["consequence"]["constraint"])
        self.assertTrue(found)
        self.assertEqual(found - set(constraints.CONSTRAINT_TABLE), set())
        self.assertEqual(constraints.CONSTRAINT_TABLE["no_rio"],
                         constraints.NO_RIO)
        self.assertEqual(constraints.CONSTRAINT_TABLE["phone_broken"],
                         constraints.NO_PHONE)
        self.assertIn("back_bad", constraints.TEXT_ONLY_CONSTRAINTS)


class ConstraintPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = create_run(Path(cls.temp.name), "5eed0103", 1.0,
                              run_id="constraints")
        cls.world = World.load(cls.root)
        cls.state = json.loads(
            (cls.root / "forks" / "S" / "day-00.state.json").read_text(
                encoding="utf-8"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def consequence(self, constraint, **fields):
        return schema.new("Consequence", id=f"c:{constraint}",
                          card_id=fields.get("card_id", "c"),
                          start_day=1, end_day=fields.get("end_day"),
                          until_flag=fields.get("until_flag"),
                          start_flag_value=fields.get("start_flag_value"),
                          constraint=constraint, text=f"{constraint} text",
                          trace=None)

    def plan(self, state, day=6):
        return plan_day(state, day, self.world)

    def test_no_lessons_and_no_car_remove_the_blocks(self) -> None:
        for constraint in ("no_lessons", "no_car"):
            with self.subTest(constraint=constraint):
                state = copy.deepcopy(self.state)
                state["consequences"] = [self.consequence(constraint, end_day=9)]
                plan = self.plan(state)
                self.assertEqual(plan["routine"], [])
                self.assertIn(constraint, plan["constraints"])

    def test_no_rio_puts_every_block_in_the_i20(self) -> None:
        state = copy.deepcopy(self.state)
        state["consequences"] = [self.consequence("no_rio", end_day=9)]
        plan = self.plan(state)
        self.assertTrue(plan["routine"])
        self.assertTrue(all(block["car"] == "i20" for block in plan["routine"]))
        self.assertTrue(plan["patryk_line"])

    def test_phone_and_garage_offers_are_suppressed(self) -> None:
        state = copy.deepcopy(self.state)
        state["consequences"] = [
            self.consequence("no_phone", end_day=9),
            self.consequence("no_garage", end_day=9),
        ]
        plan = self.plan(state)
        self.assertEqual(plan["suppressed_offers"], ["phone", "project"])

    def test_text_only_keeps_the_blocks_but_reaches_the_slot(self) -> None:
        state = copy.deepcopy(self.state)
        state["consequences"] = [self.consequence("back_bad", end_day=9)]
        plan = self.plan(state)
        self.assertTrue(plan["routine"])
        self.assertIn("back_bad", plan["constraints"])

    def test_extra_lessons_adds_one_block_at_five(self) -> None:
        card = {
            "id": "test_extra", "people": ["banas"], "effects": [],
        }
        self.world.deck_by_id["test_extra"] = card
        try:
            state = copy.deepcopy(self.state)
            state["consequences"] = [schema.new(
                "Consequence", id="extra", card_id="test_extra",
                start_day=1, end_day=9, until_flag=None,
                start_flag_value=None, constraint="extra_lessons",
                text="Extra lesson.", trace=None)]
            plan = self.plan(state)
            extra = [block for block in plan["routine"]
                     if block.get("extra_lessons")]
            self.assertEqual(len(extra), 1)
            self.assertEqual(extra[0]["time"], "17:00")
            self.assertEqual(extra[0]["pupils"][0]["id"], "banas")
        finally:
            self.world.deck_by_id.pop("test_extra", None)

    def test_until_flag_ends_on_any_change_from_the_start_value(self) -> None:
        state = copy.deepcopy(self.state)
        state["person"]["flags"]["test_flag"] = True
        state["consequences"] = [schema.new(
            "Consequence", id="until", card_id="c", start_day=1, end_day=None,
            until_flag="test_flag", start_flag_value=True,
            constraint="no_lessons", text="Until the flag changes.",
            trace=None)]
        self.assertEqual(self.plan(state)["routine"], [])
        state["person"]["flags"]["test_flag"] = False
        self.assertTrue(self.plan(state)["routine"])


if __name__ == "__main__":
    unittest.main()
