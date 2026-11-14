from __future__ import annotations

import copy
import unittest

from sim.core import schema
from sim.core.ops import StateRecorder, apply_ops
from sim.day.runner import MemoryLogWriter
from sim.room import habituation
from tests.support import default_config


def make_recorder(state, day: int = 2) -> tuple[MemoryLogWriter, StateRecorder]:
    log = MemoryLogWriter()
    return log, StateRecorder(state, log, day=day, beat="free", step=0)


class CountsTests(unittest.TestCase):
    def test_content_counts_are_lower_case_and_drop_stop_words(self) -> None:
        counts = habituation.content_counts("The Radio plays the radio.")
        self.assertEqual(counts, {"radio": 2, "plays": 1})

    def test_possessives_lose_their_s(self) -> None:
        self.assertEqual(habituation.content_counts("Marek's boot"),
                         {"marek": 1, "boot": 1})

    def test_sim_hab_is_the_highest_cosine_of_the_last_five(self) -> None:
        recent = [
            {"counts": {"apple": 1}},
            {"counts": {"pear": 1, "plum": 1}},
            {"counts": {"apple": 1, "pear": 1}},
        ]
        self.assertAlmostEqual(habituation.sim_hab("apple", recent), 1.0)
        self.assertGreater(habituation.sim_hab("apple pear", recent), 0.7)
        self.assertEqual(habituation.sim_hab("diesel engine", recent), 0.0)

    def test_sim_hab_reads_only_the_last_five(self) -> None:
        recent = [{"counts": {"old": 1}}] + [
            {"counts": {"new": 1}} for _ in range(5)
        ]
        self.assertEqual(habituation.sim_hab("old", recent), 0.0)

    def test_empty_text_has_no_similarity(self) -> None:
        self.assertEqual(habituation.sim_hab("", [{"counts": {"a": 1}}]), 0.0)

    def test_levels_are_the_8_4_boundaries(self) -> None:
        config = default_config()
        self.assertEqual(habituation.level_for(0.0, 1, config), "full")
        self.assertEqual(habituation.level_for(0.3499, 1, config), "full")
        self.assertEqual(habituation.level_for(0.35, 1, config), "half")
        self.assertEqual(habituation.level_for(0.5999, 1, config), "half")
        self.assertEqual(habituation.level_for(0.6, 1, config), "flat")

    def test_three_steps_on_the_same_thing_make_at_least_half(self) -> None:
        self.assertEqual(habituation.level_for(0.0, 2, default_config()), "full")
        self.assertEqual(habituation.level_for(0.0, 3, default_config()), "half")


class StateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = default_config()
        self.state = schema.fixture_fork_state()
        self.state["habituation"] = schema.new("Habituation", recent=[], things={})

    def test_update_appends_counts_and_keeps_five(self) -> None:
        log, recorder = make_recorder(self.state)
        for step in range(1, 7):
            habituation.update(recorder, self.state, "window",
                               f"word{step} other", 2, step, self.config)
        recent = self.state["habituation"]["recent"]
        self.assertEqual(len(recent), 5)
        self.assertEqual(recent[-1]["step"], 6)
        self.assertEqual(recent[0]["step"], 2)
        self.assertEqual(recent[-1]["counts"], {"word6": 1, "other": 1})
        self.assertEqual(recent[-1]["day"], 2)
        self.assertEqual(len(recent[-1]["text_hash"]), 64)

    def test_same_thing_runs_and_resets(self) -> None:
        log, recorder = make_recorder(self.state)
        levels = []
        for step, text in ((1, "alpha beta"), (2, "gamma delta"),
                           (3, "epsilon zeta")):
            levels.append(habituation.update(
                recorder, self.state, "radio", text, 2, step, self.config))
        self.assertEqual(self.state["habituation"]["things"]["radio"], 3)
        self.assertEqual(levels[-1], "half")

        habituation.update(recorder, self.state, "notes", "eta theta", 2, 4,
                           self.config)
        self.assertEqual(self.state["habituation"]["things"]["radio"], 0)

    def test_switching_thing_resets_the_other_counts(self) -> None:
        log, recorder = make_recorder(self.state)
        habituation.update(recorder, self.state, "radio", "alpha", 2, 1,
                           self.config)
        habituation.update(recorder, self.state, "radio", "beta", 2, 2,
                           self.config)
        habituation.update(recorder, self.state, "shelf", "gamma", 2, 3,
                           self.config)
        things = self.state["habituation"]["things"]
        self.assertEqual(things["radio"], 0)
        self.assertEqual(things["shelf"], 1)

    def test_repeating_her_text_reaches_flat(self) -> None:
        log, recorder = make_recorder(self.state)
        level = ""
        for step in range(1, 3):
            level = habituation.update(recorder, self.state, "window",
                                       "The street is empty.", 2, step,
                                       self.config)
        self.assertEqual(level, "flat")

    def test_ops_use_the_named_formula_cause_and_rebuild_the_state(self) -> None:
        before = copy.deepcopy(self.state)
        log, recorder = make_recorder(self.state)
        habituation.update(recorder, self.state, "radio", "alpha beta", 2, 1,
                           self.config)
        habituation.update(recorder, self.state, "radio", "alpha beta", 2, 2,
                           self.config)
        ops = [entry for entry in log.entries if entry["kind"] == "state_op"]
        self.assertTrue(ops)
        self.assertEqual({entry["payload"]["cause"] for entry in ops},
                         {"formula:habituation"})
        rebuilt = apply_ops(before, [entry["payload"] for entry in ops])
        self.assertEqual(rebuilt["habituation"], self.state["habituation"])


if __name__ == "__main__":
    unittest.main()
