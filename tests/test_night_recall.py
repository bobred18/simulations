from __future__ import annotations

import unittest
from types import SimpleNamespace

from sim.core import config as config_module, schema
from sim.day.runner import MemoryLogWriter
from sim.night import recall
from sim.world.world import Draws

CONFIG, _HASH = config_module.load_config(None)


def _fragment(fragment_id, text, *, people=(), place=None, feeling="none",
              strength=0.9, day=9, salience=3, stability=8.0,
              retrievable=True):
    return schema.new(
        "Fragment",
        id=fragment_id,
        text=text,
        source=schema.new("FragmentSource", kind="seed",
                          ref=f"seed:{fragment_id}"),
        day=day,
        year=2026,
        people=list(people),
        place=place,
        feeling=feeling,
        salience=salience,
        strength=strength,
        stability=stability,
        last_recalled=0,
        recalls=0,
        retrievable=retrievable,
    )


def _state(fragments, *, valence=0.0, lingering=None):
    state = schema.fixture_fork_state()
    state["person"]["memory"] = list(fragments)
    state["person"]["mood"]["valence"] = valence
    state["person"]["mood"]["lingering"] = list(lingering or [])
    return state


def _world():
    return SimpleNamespace(config=CONFIG)


SITUATION = {
    "people": ["rysiek"],
    "places": ["home"],
    "text": "The overlock on the bench skipped a stitch.",
}


class RecallScoringTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fragments = [
            _fragment("F1", "The overlock skipped a stitch on thick cloth.",
                      people=["rysiek"], place="home", strength=0.9),
            _fragment("F2", "Rysiek brought a box of loopers.",
                      people=["rysiek"], place="garage", strength=0.8),
            _fragment("F3", "The kettle boiled dry on the stove.",
                      place="home", strength=0.7),
            _fragment("F4", "Weronika called about the weather in Poznań.",
                      people=["weronika"], strength=0.95),
            _fragment("F5", "A jar of pickled cucumbers stood on the step.",
                      strength=0.6),
            _fragment("F6", "The overlock on the bench.", people=["rysiek"],
                      place="home", strength=0.5),
        ]

    def test_hand_computed_top_three(self) -> None:
        state = _state(self.fragments)
        draws = Draws("5eed0003", "", MemoryLogWriter(), 10)
        shown: set[str] = set()
        picks = recall.recall_for_beat(state, "routine", 10, None, _world(),
                                       situation=SITUATION, draws=draws,
                                       shown=shown)
        self.assertEqual([fragment["id"] for fragment in picks],
                         ["F1", "F6", "F2"])
        self.assertEqual(shown, {"F1", "F6", "F2"})

    def test_a_second_beat_does_not_show_the_same_fragment(self) -> None:
        state = _state(self.fragments)
        draws = Draws("5eed0003", "", MemoryLogWriter(), 10)
        shown: set[str] = set()
        first = recall.recall_for_beat(state, "routine", 10, None, _world(),
                                       situation=SITUATION, draws=draws,
                                       shown=shown)
        second = recall.recall_for_beat(state, "routine", 10, None, _world(),
                                        situation=SITUATION, draws=draws,
                                        shown=shown)
        self.assertTrue(second)
        self.assertFalse({fragment["id"] for fragment in first}
                         & {fragment["id"] for fragment in second})

    def test_mood_pick_follows_the_strongest_lingering_feeling(self) -> None:
        fragments = [
            _fragment("F7", "He said it in the yard.", feeling="resentment",
                      strength=0.9, day=9),
            _fragment("F8", "The road was wet on the bend.", feeling="fear",
                      strength=0.6, day=9),
        ]
        lingering = [schema.new("Lingering", id="resent_zbigniew",
                                name="resentment", object="zbigniew",
                                strength=0.6, clock="grudge")]
        state = _state(fragments, valence=-0.4, lingering=lingering)
        draws = Draws("5eed0003", "", MemoryLogWriter(), 10)
        picks = recall.recall_for_beat(state, "wake", 10, None, _world(),
                                       draws=draws, shown=set())
        self.assertEqual([fragment["id"] for fragment in picks], ["F7"])

    def test_old_pick_only_from_fragments_older_than_thirty_days(self) -> None:
        fragments = [
            _fragment("F8", "A day long past.", day=-100, strength=0.9),
            _fragment("F9", "A day last week.", day=3, strength=0.9),
        ]
        state = _state(fragments, valence=0.0)
        draws = Draws("5eed0003", "", MemoryLogWriter(), 10)
        picks = recall.recall_for_beat(state, "wake", 10, None, _world(),
                                       draws=draws, shown=set())
        self.assertEqual([fragment["id"] for fragment in picks], ["F8"])

    def test_withdrawal_adds_one_negative_fragment_to_later_beats(self) -> None:
        fragments = [
            _fragment("F10", "The examiner said it again.", feeling="fear",
                      salience=4, day=9),
            _fragment("F11", "A small thing.", feeling="fear", salience=3,
                      day=9),
        ]
        state = _state(fragments, valence=0.0)
        draws = Draws("5eed0003", "", MemoryLogWriter(), 10)
        picks = recall.recall_for_beat(state, "journal", 10, None, _world(),
                                       draws=draws, shown=set(),
                                       withdrew=True)
        self.assertEqual([fragment["id"] for fragment in picks], ["F10"])

    def test_recall_ops_land_in_the_log_and_in_state(self) -> None:
        fragment = _fragment("F1", "The overlock skipped a stitch.",
                             stability=500.0)
        state = _state([fragment])
        log = MemoryLogWriter()
        recall.apply_recall(state, list(state["person"]["memory"]), 10, log,
                            "event", 0, CONFIG)
        updated = state["person"]["memory"][0]
        self.assertEqual(updated["last_recalled"], 10)
        self.assertEqual(updated["stability"], 720.0)
        self.assertEqual(updated["recalls"], 1)
        ops = [entry["payload"] for entry in log.entries
               if entry["kind"] == "state_op"]
        self.assertEqual(len(ops), 3)
        self.assertEqual({op["cause"] for op in ops}, {"formula:recall"})

    def test_retrievable_fragments_only(self) -> None:
        fragments = [
            _fragment("F1", "The overlock skipped a stitch.",
                      people=["rysiek"], place="home", retrievable=False),
        ]
        state = _state(fragments)
        draws = Draws("5eed0003", "", MemoryLogWriter(), 10)
        picks = recall.recall_for_beat(state, "routine", 10, None, _world(),
                                       situation=SITUATION, draws=draws,
                                       shown=set())
        self.assertEqual(picks, [])


if __name__ == "__main__":
    unittest.main()
