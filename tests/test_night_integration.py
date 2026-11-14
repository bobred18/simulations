from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.core import config as config_module, run, schema
from sim.day.runner import MemoryLogWriter
from sim.night import night
from tests.support import log_entries, make_world_run, run_fake_day

SEED = "5eed0003"


class FakeNightDays(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name), seed=SEED)
        cls.states = {0: run.read_snapshot(run.fork_dir(cls.root, "S"), 0)}
        for day in range(1, 8):
            state, _backend = run_fake_day(cls.root, day)
            cls.states[day] = state
        cls.logs = {day: log_entries(cls.root, day) for day in range(1, 8)}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_seed_memories_enter_the_day_zero_store(self) -> None:
        memory = self.states[0]["person"]["memory"]
        self.assertEqual(len(memory), 15)
        first = memory[0]
        self.assertEqual(first["id"], "M01")
        self.assertEqual(first["source"]["kind"], "seed")
        self.assertEqual(first["source"]["ref"], "seed:M01")
        self.assertEqual(first["stability"], 800.0)
        self.assertEqual(first["last_recalled"], 0)
        self.assertEqual(first["strength"], 1.0)
        self.assertTrue(first["retrievable"])
        self.assertTrue(all(fragment["day"] < 0 for fragment in memory))
        self.assertEqual(self.states[0]["person"]["mood"]["lingering"][1]["strength"],
                         0.6)

    def test_day_five_has_the_night_log_entries(self) -> None:
        entries = self.logs[5]
        self.assertTrue(any(entry["kind"] == "note"
                            and entry["payload"].get("what") == "day_texts"
                            for entry in entries))
        self.assertTrue(any(entry["kind"] == "fragment" for entry in entries))
        purposes = [entry["payload"]["purpose"] for entry in entries
                    if entry["kind"] == "model_call"]
        self.assertIn("fragmenter", purposes)
        self.assertIn("dream.strip", purposes)
        self.assertIn("dream.recombine", purposes)

    def test_every_night_ends_with_the_body_and_the_ticks(self) -> None:
        for day in range(1, 8):
            state = self.states[day]
            self.assertEqual(state["next_morning"]["sleep_hours"],
                             state["person"]["body"]["sleep_hours"])
            self.assertEqual(state["next_morning"]["back"],
                             state["person"]["body"]["back"])
            self.assertEqual(state["day"], day)
            causes = {entry["payload"]["cause"] for entry in self.logs[day]
                      if entry["kind"] == "state_op"}
            self.assertIn("formula:body_night", causes)
            self.assertIn("formula:skill_practice", causes)

    def test_energy_leaves_free_time_steps_on_days_three_to_seven(self) -> None:
        for day in range(3, 8):
            with self.subTest(day=day):
                state = self.states[day]
                self.assertGreaterEqual(
                    float(state["person"]["mood"]["energy"]), 0.1)
                calls = [entry for entry in self.logs[day]
                         if entry["kind"] == "model_call"
                         and entry["payload"]["purpose"] == "person.free"]
                self.assertTrue(calls, day)

    def test_fragments_accumulate_and_most_stay_retrievable(self) -> None:
        memory = self.states[7]["person"]["memory"]
        self.assertGreaterEqual(len(memory), 60)
        made = [fragment for fragment in memory if fragment["id"].startswith("S-")]
        self.assertEqual(len(made), len(memory) - 15)
        self.assertTrue(all(fragment["retrievable"] for fragment in memory))
        self.assertEqual(
            len({fragment["id"] for fragment in memory}), len(memory))

    def test_the_monthly_clock_moves_to_tomorrow(self) -> None:
        unease = [item for item in
                  self.states[1]["person"]["mood"]["lingering"]
                  if item["object"] == "weronika"]
        self.assertEqual(unease[0]["strength"], 0.4)


class TickTests(unittest.TestCase):
    def test_expired_consequences_and_idle_skills(self) -> None:
        config, _hash = config_module.load_config(None)
        state = schema.fixture_fork_state()
        state["consequences"] = [
            schema.new("Consequence", id="ill", card_id="c1", start_day=1,
                       end_day=3, until_flag=None, constraint="ill",
                       text="ill", trace=None),
            schema.new("Consequence", id="open", card_id="c2", start_day=1,
                       end_day=None, until_flag=None, constraint="open",
                       text="open", trace=None),
        ]
        skill = state["person"]["skills"]["sewing"]
        skill["level"] = 0.05
        skill["last_day"] = 0
        log = MemoryLogWriter()
        world = type("World", (), {"config": config})()
        night._ticks(state, 3, world, log)
        self.assertEqual([item["id"] for item in state["consequences"]],
                         ["open"])
        self.assertAlmostEqual(skill["level"], 0.048, places=4)


if __name__ == "__main__":
    unittest.main()
