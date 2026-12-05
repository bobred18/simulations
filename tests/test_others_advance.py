"""``others.advance`` at night (B4b choice 4)."""

from __future__ import annotations

import copy
import re
import tempfile
import unittest
from pathlib import Path

from sim.core import run
from sim.core.ops import StateRecorder
from sim.day import slots
from sim.day.runner import MemoryLogWriter
from sim.model.fake_day import day_registry
from sim.night import others
from sim.world.world import World
from tests.support import run_fake_day

TODAY_RE = re.compile(r"^TODAY:\s*(.+)$", re.MULTILINE)
MOOD_RE = re.compile(r"^MOOD:\s*([-0+])\s*$", re.MULTILINE)


class StubPort:
    def __init__(self, text: str):
        self.text = text
        self.calls: list[tuple[str, str, list]] = []

    def complete(self, call_id: str, purpose: str, messages: list) -> str:
        self.calls.append((call_id, purpose, messages))
        return self.text


class OthersAdvanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        from sim.cli.new_run import create_run

        cls.root = create_run(Path(cls.temp.name) / "runs", "5eed0007", 1.0,
                              "adv")
        cls.world = World.load(cls.root)
        cls.day0 = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def setUp(self) -> None:
        self.state = copy.deepcopy(self.day0)
        self.log = MemoryLogWriter()

    def advance(self, day: int, text: str,
                day_texts: list[dict] | None = None):
        port = StubPort(text)
        others.advance_others(self.state, day, self.world, port, self.log,
                              "S", day_texts or [])
        return port

    # -- who -------------------------------------------------------------
    def test_selected_people_by_contact_agenda_and_every_third_day(self) -> None:
        self.state["others"]["rysiek"]["last_contact_day"] = 5
        # Day 5: only the contact.
        self.assertEqual(others.selected_people(self.state, self.world, 5),
                         ["rysiek"])
        # Day 10: tomorrow is 21 November, Rysiek's coal delivery.
        self.assertEqual(others.selected_people(self.state, self.world, 10),
                         ["rysiek"])
        # Day 3: everyone.
        self.assertEqual(others.selected_people(self.state, self.world, 3),
                         ["bogusia", "marek", "rysiek", "teresa", "weronika",
                          "zbigniew"])
        self.state["others"]["rysiek"]["last_contact_day"] = -1
        # Day 2: tomorrow is 13 November, Teresa's yard walkround.
        self.assertEqual(others.selected_people(self.state, self.world, 2),
                         ["teresa"])

    def test_one_call_per_person_in_id_order(self) -> None:
        port = self.advance(3, "TODAY: The van needs fuel.\nMOOD: 0")
        self.assertEqual([call[1] for call in port.calls],
                         ["others.advance"] * 6)
        self.assertEqual([call[0] for call in port.calls], [
            "S/03/night/600/0", "S/03/night/601/0", "S/03/night/602/0",
            "S/03/night/603/0", "S/03/night/604/0", "S/03/night/605/0",
        ])

    # -- what is written -------------------------------------------------
    def test_today_mood_and_offscreen(self) -> None:
        self.state["others"]["marek"]["today"] = "The old line."
        port = self.advance(3, "TODAY: The van needs fuel.\nMOOD: -")
        self.assertEqual(self.state["others"]["marek"]["today"],
                         "The van needs fuel.")
        self.assertAlmostEqual(self.state["others"]["marek"]["mood"], -0.1,
                               places=4)
        self.assertEqual(self.state["others"]["marek"]["offscreen"], [
            {"day": 3, "line": "The van needs fuel."}])
        causes = {entry["payload"].get("cause") for entry in self.log.entries
                  if entry["kind"] == "state_op"}
        self.assertIn("formula:others_advance", causes)

    def test_missing_mood_is_zero_and_missing_today_keeps_yesterday(self) -> None:
        self.state["others"]["marek"]["today"] = "The old line."
        self.state["others"]["marek"]["mood"] = 0.2
        self.advance(3, "TODAY: A new line.\n")
        self.assertEqual(self.state["others"]["marek"]["today"], "A new line.")
        self.assertAlmostEqual(self.state["others"]["marek"]["mood"], 0.2,
                               places=4)
        self.state["others"]["marek"]["today"] = "Kept."
        self.advance(3, "MOOD: +")
        self.assertEqual(self.state["others"]["marek"]["today"], "Kept.")
        self.assertAlmostEqual(self.state["others"]["marek"]["mood"], 0.3,
                               places=4)

    def test_mood_clamps_and_moves_by_one_step(self) -> None:
        self.state["others"]["marek"]["mood"] = 0.95
        self.advance(3, "TODAY: x.\nMOOD: +")
        self.assertEqual(self.state["others"]["marek"]["mood"], 1.0)
        self.state["others"]["marek"]["mood"] = -0.95
        self.advance(3, "TODAY: x.\nMOOD: -")
        self.assertEqual(self.state["others"]["marek"]["mood"], -1.0)

    def test_offscreen_keeps_the_last_seven(self) -> None:
        for day in range(1, 10):
            self.state["others"]["marek"]["today"] = ""
            self.advance(3, f"TODAY: line {day}.\nMOOD: 0")
        lines = self.state["others"]["marek"]["offscreen"]
        self.assertEqual(len(lines), 7)
        self.assertEqual(lines[-1]["line"], "line 9.")

    # -- memory and slots ------------------------------------------------
    def test_her_lines_become_at_most_three_fragments_longest_first(self) -> None:
        day_texts = [
            {"beat": "social", "who": "marek", "speaker": "her",
             "ref": "S/03/social/0/0", "text": "short"},
            {"beat": "social", "who": "marek", "speaker": "her",
             "ref": "S/03/social/2/0", "text": "a middle length line"},
            {"beat": "social", "who": "marek", "speaker": "her",
             "ref": "S/03/social/4/0", "text": "the longest line of the three"},
            {"beat": "social", "who": "marek", "speaker": "her",
             "ref": "S/03/social/6/0", "text": "this one is left out"},
            {"beat": "social", "who": "marek", "speaker": "them",
             "ref": "S/03/social/1/0", "text": "not her line"},
        ]
        self.advance(3, "TODAY: x.\nMOOD: 0", day_texts)
        memory = self.state["others"]["marek"]["memory"]
        self.assertEqual(len(memory), 3)
        self.assertEqual([item["text"] for item in memory], [
            "the longest line of the three", "a middle length line",
            "this one is left out"])
        for item in memory:
            self.assertEqual(item["source"]["kind"], "said")
            self.assertIn(item["source"]["ref"], {
                "S/03/social/2/0", "S/03/social/4/0", "S/03/social/6/0"})
            self.assertEqual(item["source"]["span"],
                             [0, len(item["text"])])
            self.assertEqual(item["salience"], 2)
            self.assertEqual(item["stability"], 8.0)
            self.assertEqual(item["day"], 3)
        self.assertEqual(self.state["others"]["rysiek"]["memory"], [])

    def test_memory_decays_like_hers(self) -> None:
        from sim.core import schema

        fragment = schema.new(
            "Fragment", id="x", text="old", source={"kind": "said", "ref": "r",
                                                    "span": [0, 3]},
            day=1, year=2026, people=["dorota", "marek"], place=None,
            feeling="none", salience=2, strength=1.0, stability=8.0,
            last_recalled=1, recalls=0, retrievable=True)
        self.state["others"]["marek"]["memory"] = [fragment]
        self.advance(28, "TODAY: x.\nMOOD: 0")
        stored = self.state["others"]["marek"]["memory"][0]
        self.assertLess(stored["strength"], 1.0)
        self.assertFalse(stored["retrievable"])

    def test_contact_slot_holds_the_scene_and_outcomes(self) -> None:
        day_texts = [
            {"beat": "social", "who": "marek", "speaker": "her",
             "text": "You are late.", "outcomes": ["friction_aloud"]},
            {"beat": "social", "who": "marek", "speaker": "them",
             "text": "The van needed fuel.", "outcomes": ["friction_aloud"]},
        ]
        text = others.contact_text(day_texts, "marek")
        self.assertIn("Dorota: You are late.", text)
        self.assertIn("You: The van needed fuel.", text)
        self.assertIn("a hard thing was said aloud", text)
        self.assertEqual(others.contact_text([], "marek"), "")

    def test_long_contact_scene_trims_oldest_turns_and_keeps_outcomes(self) -> None:
        day_texts = [
            {"beat": "social", "who": "zbigniew",
             "speaker": "her" if i % 2 == 0 else "them",
             "text": f"Turn {i} " + " ".join(["word"] * 45),
             "outcomes": ["friction_aloud"]}
            for i in range(8)
        ]
        fitted = others.fit_contact(day_texts, "zbigniew", budget=300)
        self.assertTrue(fitted)
        self.assertLessEqual(len(fitted.split()), 300)
        self.assertIn("What came of it: a hard thing was said aloud.", fitted)
        self.assertIn("Turn 7", fitted)
        self.assertNotIn("Turn 0", fitted)
        self.assertEqual(others.fit_contact([], "zbigniew"), others.NO_CONTACT_LINE)

    def test_o_memory_mixes_seeds_and_their_own_fragments(self) -> None:
        day_texts = [{"beat": "social", "who": "marek", "speaker": "her",
                      "ref": "S/03/social/0/0",
                      "text": "You left the window open again."}]
        self.advance(3, "TODAY: x.\nMOOD: 0", day_texts)
        text = slots.other_memory(self.state, self.world, "marek", 3,
                                  {"date": self.world.date(3)})
        self.assertIn("(years ago)", text)
        self.assertIn("(today)", text)
        self.assertIn("You left the window open again.", text)

    def test_o_state_is_shared_with_the_day_call(self) -> None:
        self.advance(3, "TODAY: The van needs fuel.\nMOOD: 0")
        text = slots.other_state(self.state, self.world, "marek", 3)
        self.assertIn("The van needs fuel.", text)

    def test_advance_prompt_guides_minus_plus_and_zero(self) -> None:
        template = self.world.prompt_spec("others.advance")["template"]
        self.assertNotIn("most days are", template)
        self.assertIn("- :", template)
        self.assertIn("+ :", template)
        self.assertIn("0 :", template)


class FakeAdvanceTests(unittest.TestCase):
    def test_fake_others_advance_has_the_two_lines(self) -> None:
        function = day_registry()["others.advance"]
        text = function([])
        self.assertIsNotNone(TODAY_RE.search(text))
        self.assertIsNotNone(MOOD_RE.search(text))

    def test_a_fake_day_calls_advance_for_every_person(self) -> None:
        from sim.core.log import read_log

        with tempfile.TemporaryDirectory() as name:
            from sim.cli.new_run import create_run

            root = create_run(Path(name) / "runs", "5eed0007", 1.0, "advfake")
            for day in (1, 2, 3):
                run_fake_day(root, day)
            entries = read_log(run.day_log_path(
                run.fork_dir(root, "S"), 3))
            calls = [entry for entry in entries
                     if entry["kind"] == "model_call"
                     and entry["payload"]["purpose"] == "others.advance"]
            self.assertEqual(len(calls), 6)
            for entry in calls:
                self.assertIsNotNone(MOOD_RE.search(
                    entry["payload"]["response_text"]))
                self.assertIsNotNone(TODAY_RE.search(
                    entry["payload"]["response_text"]))
            state = run.read_snapshot(run.fork_dir(root, "S"), 3)
            self.assertTrue(all(other["today"] for other in
                                state["others"].values()))


if __name__ == "__main__":
    unittest.main()
