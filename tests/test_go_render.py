"""Going out: go: offers, world.render and the fallback (contracts 4.5)."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from sim.core import run
from sim.day import beats
from sim.day.runner import MemoryLogWriter
from sim.world.plan import plan_day
from sim.world.world import World
from tests.support import make_b4c_run


class ScriptedPort:
    def __init__(self, answers: list[str]):
        self.answers = list(answers)
        self.calls: list[tuple[str, str, list[dict[str, str]]]] = []

    def complete(self, call_id: str, purpose: str,
                 messages: list[dict[str, str]], **_kwargs) -> str:
        self.calls.append((call_id, purpose, messages))
        if self.answers:
            return self.answers.pop(0)
        return "The shelves are full."


class GoRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_b4c_run(Path(cls.temp.name), run_id="go",
                                seed="5eed0008")
        cls.world = World.load(cls.root)
        cls.day0 = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def make_run(self, answers: list[str], plan: dict | None = None):
        state = copy.deepcopy(self.day0)
        log = MemoryLogWriter()
        if plan is None:
            plan = plan_day(state, 1, self.world, None, write_plan=False)
        port = ScriptedPort(answers)
        day_run = beats.DayRun(state, self.world, plan, log, port, 1, "S", 0.0)
        return day_run, port, log, plan

    def test_offers_place_go_after_projects_and_before_bed(self) -> None:
        day_run, _port, _log, _plan = self.make_run([])
        keys = [offer["key"] for offer in day_run._offers(1)]
        go_keys = [key for key in keys if key.startswith("go:")]
        self.assertEqual(go_keys, [
            "go:allotments", "go:biedronka", "go:cemetery",
            "go:dabrowka_bend",
        ])
        self.assertLess(keys.index("project:notebook-hours"),
                        keys.index("go:allotments"))
        self.assertEqual(keys[-1], "bed")
        self.assertEqual(keys.count("go:allotments"), 1)

    def test_rain_removes_the_outdoor_offers(self) -> None:
        day_run, _port, _log, plan = self.make_run([])
        plan["weather"]["rain"] = True
        plan["weather"]["snow"] = False
        keys = [offer["key"] for offer in day_run._offers(1)]
        self.assertEqual([key for key in keys if key.startswith("go:")], [
            "go:biedronka", "go:dino", "go:lewiatan", "go:orlen",
        ])

    def test_after_going_out_the_next_offers_are_the_rooms(self) -> None:
        day_run, _port, _log, _plan = self.make_run(["The street is empty."])
        self.assertTrue(day_run._step_answer("go:zabka", 2, ""))
        keys = [offer["key"] for offer in day_run._offers(3)]
        self.assertFalse(any(key.startswith("go:") for key in keys))
        self.assertIn("bed", keys)
        day_run2, _port2, _log2, _plan2 = self.make_run([])
        keys2 = [offer["key"] for offer in day_run2._offers(2)]
        self.assertTrue(any(key.startswith("go:") for key in keys2))

    def test_world_render_request_and_answer(self) -> None:
        day_run, port, _log, _plan = self.make_run(["The shelves are full."])
        answer = day_run._go_step("zabka", 2)
        self.assertEqual(answer, "The shelves are full.")
        self.assertEqual(len(port.calls), 1)
        call_id, purpose, messages = port.calls[0]
        self.assertEqual(purpose, "world.render")
        self.assertEqual(call_id, "S/01/free/1002/0")
        text = "\n".join(message["content"] for message in messages)
        self.assertIn("Rynek 15. Every day 6:00 to 23:00", text)
        self.assertIn("Weather: 5 degrees.", text)
        self.assertIn("Time: 18:40", text)
        self.assertNotIn("Also there today", text)

    def test_the_variation_card_is_used_and_marked(self) -> None:
        day_run, port, _log, plan = self.make_run(["A woman is stacking bread."])
        card = {"id": "v_zabka", "kind": "variation", "places": ["zabka"],
                "text": "A woman is stacking the bread that came at four."}
        self.world.deck_by_id["v_zabka"] = card
        plan["variations"] = ["v_zabka"]
        answer = day_run._go_step("zabka", 2)
        self.assertEqual(answer, "A woman is stacking bread.")
        text = "\n".join(message["content"] for message in port.calls[0][2])
        self.assertIn("A woman is stacking the bread that came at four.", text)
        self.assertIn("Also there today", text)
        use = day_run.state["deck_use"]["v_zabka"]
        self.assertEqual(use, {"uses": 1, "last_day": 1})

    def test_unknown_place_is_empty_and_makes_no_call(self) -> None:
        day_run, port, _log, _plan = self.make_run(["No."])
        self.assertEqual(day_run._go_step("atlantis", 2), "")
        self.assertEqual(port.calls, [])

    def test_one_feeling_hit_gets_one_reask(self) -> None:
        day_run, port, _log, _plan = self.make_run([
            "You feel glad at the window.",
            "The shelves are full. A woman is at the till.",
        ])
        answer = day_run._go_step("zabka", 2)
        self.assertEqual(answer, "The shelves are full. A woman is at the till.")
        self.assertEqual(len(port.calls), 2)
        self.assertEqual(port.calls[1][0], "S/01/free/1002/1")
        self.assertIn("no word for a feeling",
                      port.calls[1][2][-1]["content"].lower())

    def test_two_feeling_hits_fall_back_to_the_card_and_a_note(self) -> None:
        day_run, port, log, _plan = self.make_run([
            "You feel glad at the window.",
            "The shelves are full and you are happy.",
        ])
        answer = day_run._go_step("zabka", 2)
        self.assertEqual(answer, self.world.index["zabka"]["card"])
        self.assertEqual(len(port.calls), 2)
        notes = [entry["payload"] for entry in log.entries
                 if entry["kind"] == "note"]
        self.assertEqual(notes, [{"what": "render_fallback", "place": "zabka"}])


if __name__ == "__main__":
    unittest.main()
