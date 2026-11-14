from __future__ import annotations

import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

from sim.cli.new_run import create_run
from sim.core import schema
from sim.day.beats import DayRun
from sim.day.runner import MemoryLogWriter
from sim.world.plan import plan_day
from sim.world.world import World


class PlacementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = create_run(Path(cls.temp.name), "5eed0102", 1.0,
                              run_id="placement")
        cls.world = World.load(cls.root)
        cls.state = json.loads(
            (cls.root / "forks" / "S" / "day-00.state.json").read_text(
                encoding="utf-8"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def plan(self, day, state=None, log=None):
        return plan_day(state or self.state, day, self.world, log)

    def test_day6_dated_cards_and_the_transfer_pupil(self) -> None:
        log = MemoryLogWriter()
        plan = self.plan(6, log=log)
        cards = {item["card"]: item for item in plan["dated"]
                 if item.get("source") == "card"}
        for card_id in ("p_loan_installment_640", "fx_roadworks",
                        "fx_transfer_arrives", "fx_letter_1"):
            self.assertIn(card_id, cards)
        self.assertEqual(cards["p_loan_installment_640"]["beat"], "event")
        self.assertTrue(any("fx_roadworks" in block.get("cards", [])
                            for block in plan["routine"]))
        sebastian = [entry for block in plan["routine"]
                     for entry in block["pupils"] if entry["id"] == "sebastian"]
        self.assertEqual(sebastian[0]["time"], "17:00")
        self.assertEqual(sebastian[0]["before"], "night_shift")
        self.assertTrue(0.1 <= sebastian[0]["quality"] <= 0.3)
        overrides = [entry["payload"] for entry in log.entries
                     if entry["kind"] == "draw"
                     and entry["payload"].get("used_for") == "override"]
        self.assertEqual(overrides[0]["key"],
                         "before:sebastian:2026-11-16:17:00")
        self.assertEqual(overrides[0]["forced"], "night_shift")

    def test_dated_event_takes_the_beat_and_no_event_draw(self) -> None:
        log = MemoryLogWriter()
        plan = self.plan(7, log=log)
        self.assertEqual(plan["event"], "fx_zofia")
        keys = [entry["payload"]["key"] for entry in log.entries
                if entry["kind"] == "draw"]
        self.assertFalse(any(key.startswith("events:7:") for key in keys))

    def test_exams_and_the_probe_three_not_applicable(self) -> None:
        plan = self.plan(2)
        results = {item["pupil_id"]: item["result"] for item in plan["exams"]}
        self.assertEqual(set(results), {"natalia", "szymon"})
        log = MemoryLogWriter()
        plan = self.plan(14, log=log)
        notes = [entry["payload"] for entry in log.entries
                 if entry["kind"] == "note"]
        self.assertTrue(any(note.get("what") == "not_applicable"
                            and note.get("card") == "p3" for note in notes))

    def test_probe_four_changes_the_same_days_plan(self) -> None:
        plan = self.plan(13)
        self.assertIn("no_rio", plan["constraints"])
        self.assertTrue(plan["routine"])
        self.assertTrue(all(block.get("car") == "i20"
                            for block in plan["routine"]))
        self.assertIn("p4", [item.get("card") for item in plan["dated"]])

    def test_agenda_move_moves_damian_to_fifteen(self) -> None:
        plan = self.plan(16)
        damian = [entry for block in plan["routine"]
                  for entry in block["pupils"] if entry["id"] == "damian"]
        self.assertEqual(damian[0]["time"], "15:00")
        agenda = [item for item in plan["dated"]
                  if item.get("source") == "agenda"]
        self.assertTrue(agenda)
        self.assertEqual(agenda[0]["moves"][0]["to_time"], "15:00")

    def test_arrivals_and_cancellations(self) -> None:
        plan = self.plan(3)
        self.assertTrue(plan["arrivals"])
        arrival_ids = {item["pupil"] for item in plan["arrivals"]}
        block = next(block for block in plan["routine"]
                     if any(entry["id"] in arrival_ids
                            for entry in block["pupils"]))
        self.assertTrue(any(entry.get("arrival_card")
                            for entry in block["pupils"]))
        plan = self.plan(3)
        if plan["cancellations"]:
            record = plan["cancellations"][0]
            self.assertTrue(record["line"].endswith("is cancelled."))
            self.assertIn(record["time"], record["line"])

    def test_routine_variations_are_placed_and_eligible(self) -> None:
        plan = self.plan(6)
        self.assertTrue(1 <= len(plan["variations"]) <= 2)
        for card_id in plan["variations"]:
            card = self.world.deck_by_id[card_id]
            self.assertEqual(card["kind"], "R")
            self.assertEqual(card["beat"], "routine")
            self.assertIsNone(card["date"])
            self.assertTrue(any(card_id in block.get("cards", [])
                                for block in plan["routine"]))

    def test_social_now_card_opens_the_beat(self) -> None:
        plan = self.plan(9)
        self.assertEqual(plan["social"]["who"], "zbigniew")
        self.assertEqual(plan["social"]["source"], "card")
        self.assertIn("p1", plan["social"]["cards"])

    def test_scheduled_card_is_placed_and_removed(self) -> None:
        state = copy.deepcopy(self.state)
        state["scheduled"] = [{"card_id": "bg_party_invite", "day": 4}]
        log = MemoryLogWriter()
        plan = plan_day(state, 4, self.world, log)
        self.assertTrue(any(item.get("card") == "bg_party_invite"
                            for item in plan["dated"]))
        self.assertEqual(state["scheduled"], [])
        causes = [entry["payload"].get("cause") for entry in log.entries
                  if entry["kind"] == "state_op"]
        self.assertIn("dated:scheduled", causes)

    def test_cues_by_quality_and_if_asked(self) -> None:
        plan = self.plan(6)
        for block in plan["routine"]:
            for entry in block["pupils"]:
                self.assertIn(entry["before"], {
                    "argued", "driven_by_parent", "night_shift",
                    "slept_badly", "ate_or_not", "school_or_work",
                    "talked_or_nobody"})
                self.assertTrue(entry["if_asked"].startswith("I "))
                expected = 2 if entry["quality"] < 0.3 else 1
                self.assertEqual(len(entry["cues"]), expected)

    def test_followup_schedules_the_target(self) -> None:
        state = copy.deepcopy(self.state)
        log = MemoryLogWriter()
        run = DayRun(state, self.world, {}, log, None, 9, "S", 0.0)
        card = {
            "id": "parent_card",
            "followups": [{"card_id": "zb_lectures_again",
                           "after_days": 7, "p": 1.0}],
        }
        run._apply_followups(card, "event", 0)
        self.assertEqual(state["scheduled"],
                         [{"card_id": "zb_lectures_again", "day": 16}])
        causes = [entry["payload"]["cause"] for entry in log.entries
                  if entry["kind"] == "state_op"]
        self.assertEqual(causes, ["card:parent_card"])
        draws = [entry["payload"] for entry in log.entries
                 if entry["kind"] == "draw"]
        self.assertEqual(draws[-1]["key"],
                         "followup:parent_card:zb_lectures_again")

    def test_a_cancelled_lesson_has_no_pupil_and_one_plain_line(self) -> None:
        old = self.world.config["cancel_p"]
        self.world.config["cancel_p"] = 1.0
        try:
            plan = self.plan(6)
        finally:
            self.world.config["cancel_p"] = old
        self.assertTrue(plan["cancellations"])
        for block in plan["routine"]:
            self.assertFalse([entry for entry in block["pupils"]
                              if not entry.get("booking")
                              and not entry.get("arrival_card")])
            for record in block["cancellations"]:
                self.assertTrue(record["line"].endswith("is cancelled."))
                self.assertIn(record["time"], record["line"])

    def test_cues_and_if_asked_have_no_feeling_word(self) -> None:
        plan = self.plan(6)
        words = set()
        for block in plan["routine"]:
            for entry in block["pupils"]:
                words.update(re.findall(r"\b[a-z]+\b",
                                        (entry["if_asked"] + " "
                                         + " ".join(entry["cues"])).lower()))
        self.assertFalse(words & self.world.feelings)


if __name__ == "__main__":
    unittest.main()
