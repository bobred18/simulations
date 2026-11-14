from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.core import config as config_module, run, schema
from sim.core.log import LogWriter, read_log
from sim.model.fake import FakeBackend
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.night import dream
from sim.world.world import World
from tests.support import make_world_run


class StubDraws:
    def __init__(self, values=None):
        self.values = dict(values or {})
        self.keys = []
        self.salt = ""
        self.root_seed = "5eed0003"

    def life(self, key, used_for, beat="plan", step=0):
        self.keys.append(key)
        return self.values.get(key, 0.9)

    def choose(self, weights, u):
        return sorted(weights)[0]


def _fragment(fragment_id, text, *, people=(), day=9, strength=0.9,
              salience=3, retrievable=True):
    return schema.new(
        "Fragment",
        id=fragment_id,
        text=text,
        source=schema.new("FragmentSource", kind="beat", ref="1"),
        day=day,
        year=2026,
        people=list(people),
        place=None,
        feeling="none",
        salience=salience,
        strength=strength,
        stability=8.0,
        last_recalled=day,
        recalls=0,
        retrievable=retrievable,
    )


def _state(fragments):
    state = schema.fixture_fork_state()
    state["person"]["memory"] = list(fragments)
    return state


class DreamSelectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config, _hash = config_module.load_config(None)
        self.state = _state([
            _fragment("F-today", "A kettle on the step.", people=[],
                      day=10, salience=3),
            _fragment("F-old", "A road long past.", day=-100, strength=0.8),
            _fragment("F-hidden", "The car park in the rain.",
                      people=["weronika"], day=9, strength=0.7),
        ])

    def ids(self, draws):
        return [fragment["id"] for fragment in
                dream.select(self.state, 10, draws, self.config)]

    def test_hidden_pick_runs_when_the_draw_is_below_the_tension(self) -> None:
        draws = StubDraws({"dream:10:hidden": 0.4})
        self.assertIn("F-hidden", self.ids(draws))
        self.assertIn("dream:10:hidden", draws.keys)

    def test_hidden_pick_does_not_run_at_point_six(self) -> None:
        draws = StubDraws({"dream:10:hidden": 0.6})
        self.assertNotIn("F-hidden", self.ids(draws))
        self.assertIn("dream:10:hidden", draws.keys)

    def test_hidden_tension_point_two_never_runs_the_pick(self) -> None:
        self.state["person"]["relationships"]["weronika"]["hidden_tension"] = 0.2
        draws = StubDraws()
        self.assertNotIn("F-hidden", self.ids(draws))
        self.assertNotIn("dream:10:hidden", draws.keys)

    def test_the_three_highest_salience_made_today(self) -> None:
        fragments = [
            _fragment(f"F{index}", "Text.", day=10, salience=index)
            for index in (1, 2, 3, 4, 5)
        ]
        state = _state(fragments)
        draws = StubDraws()
        selected = [fragment["id"] for fragment in
                    dream.select(state, 10, draws, self.config)]
        self.assertEqual(selected, ["F5", "F4", "F3"])

    def test_nothing_selected_writes_null_and_makes_no_call(self) -> None:
        state = _state([])
        state["person"]["relationships"] = {}
        self.assertEqual(dream.select(state, 10, StubDraws(), self.config), [])


class DreamStripTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name))
        cls.world = World.load(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_a_name_triggers_one_reask_with_the_b7_line(self) -> None:
        class Port:
            def __init__(self):
                self.calls = []

            def complete(self, call_id, purpose, messages, **kwargs):
                self.calls.append((call_id, purpose, messages))
                if len(self.calls) == 1:
                    return "1. Ryszard waits by the fence."
                return "1. Someone waits by the fence."

        selected = [_fragment("F1", "Rysiek waits by the fence.", day=1)]
        port = Port()
        text = dream._strip(selected, self.world, port, "S", 1)
        self.assertEqual(text, "Someone waits by the fence.")
        self.assertEqual([call[0] for call in port.calls],
                         ["S/01/night/1010/0", "S/01/night/1010/1"])
        last = port.calls[1][2][-1]["content"]
        self.assertIn("These must not appear: ryszard.", last)

    def test_a_piece_that_still_holds_a_name_is_dropped(self) -> None:
        class Port:
            def complete(self, call_id, purpose, messages, **kwargs):
                return "1. Ryszard waits by the fence."

        selected = [_fragment("F1", "Rysiek waits by the fence.", day=1)]
        self.assertEqual(dream._strip(selected, self.world, Port(), "S", 1), "")

    def test_name_hits_are_whole_words(self) -> None:
        self.assertEqual(dream.name_hits("Ryszard waits.", self.world),
                         ["ryszard"])
        self.assertEqual(dream.name_hits("Rysiek waits.", self.world), [])
        self.assertEqual(dream.name_hits("Someone waits.", self.world), [])


class DreamDegradeTests(unittest.TestCase):
    FULL = " ".join(f"The thing number {index} happens." for index in range(1, 11))

    def setUp(self) -> None:
        self.config, _hash = config_module.load_config(None)

    def test_keeps_a_quarter_to_a_half_and_cuts_the_last_sentence(self) -> None:
        draws = StubDraws({"dream:1:forget": 0.9, "dream:1:keep": 0.5,
                           "dream:1:start": 0.0})
        kept = dream._degrade(self.FULL, 1, 6.0, draws, self.config)
        self.assertIsNotNone(kept)
        sentences = kept.split(". ")
        # n = round(0.375 * 10) = 4, and the last one is cut.
        self.assertEqual(len(sentences), 4)
        self.assertTrue(kept.startswith("The thing number 1 happens."))
        self.assertFalse(kept.endswith("."))
        # The fourth sentence is cut to half its words: "The thing".
        self.assertTrue(kept.endswith("The thing"))

    def test_forget_draw_uses_the_low_probability_on_a_short_sleep(self) -> None:
        short = StubDraws({"dream:1:forget": 0.6, "dream:1:keep": 0.5,
                           "dream:1:start": 0.0})
        self.assertIsNone(dream._degrade(self.FULL, 1, 4.5, short, self.config))
        long_sleep = StubDraws({"dream:1:forget": 0.6, "dream:1:keep": 0.5,
                                "dream:1:start": 0.0})
        self.assertIsNotNone(
            dream._degrade(self.FULL, 1, 6.0, long_sleep, self.config))

    def test_ordinary_forget_draw_is_035(self) -> None:
        forgotten = StubDraws({"dream:1:forget": 0.3})
        self.assertIsNone(
            dream._degrade(self.FULL, 1, 6.0, forgotten, self.config))
        kept = StubDraws({"dream:1:forget": 0.4, "dream:1:keep": 0.5,
                          "dream:1:start": 0.0})
        self.assertIsNotNone(dream._degrade(self.FULL, 1, 6.0, kept, self.config))


class DreamStoreTests(unittest.TestCase):
    def test_a_remembered_dream_becomes_a_fragment(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name))
            world = World.load(root)
            state = run.read_snapshot(run.fork_dir(root, "S"), 0)
            fragment = schema.new(
                "Fragment", id="S-01-01", text="The kettle is on.", day=1,
                year=2026,
                source=schema.new("FragmentSource", kind="beat", ref="1"),
                people=[], place=None, feeling="none", salience=2,
                strength=1.0, stability=8.0, last_recalled=1, recalls=0,
                retrievable=True)
            state["person"]["memory"].append(fragment)

            def strip(messages, call_id=""):
                return "1. Someone does something.\n2. Someone waits."

            def recombine(messages, call_id=""):
                return " ".join(f"The thing number {index} happens."
                                for index in range(1, 11))

            config = world.config
            backend = FakeBackend(config, {"dream.strip": strip,
                                           "dream.recombine": recombine})
            log = LogWriter(run.day_log_path(run.fork_dir(root, "S"), 1))
            port = ModelPort(config, backend, meter=CostMeter(float("inf")),
                             log=log, run_dir=root)
            draws = StubDraws({"dream:1:forget": 0.9, "dream:1:keep": 0.5,
                               "dream:1:start": 0.0})
            dream.run_dream(state, 1, world, port, log, "S", draws, 6.0,
                            config)
            remembered = state["next_morning"]["dream"]
            self.assertIsNotNone(remembered)
            stored = [item for item in state["person"]["memory"]
                      if item["source"]["kind"] == "dream"]
            self.assertEqual(len(stored), 1)
            self.assertEqual(stored[0]["text"], remembered)
            self.assertEqual(stored[0]["salience"], 2)
            self.assertEqual(stored[0]["feeling"], "none")
            entries = read_log(run.day_log_path(run.fork_dir(root, "S"), 1))
            self.assertTrue(any(
                entry["kind"] == "model_call"
                and entry["payload"]["call_id"] == "S/01/night/1020/0"
                for entry in entries))
            self.assertEqual(stored[0]["source"]["ref"], "S/01/night/1020/0")
            self.assertTrue(any(entry["kind"] == "note"
                                and entry["payload"].get("what") == "dream"
                                for entry in entries))


if __name__ == "__main__":
    unittest.main()
