from __future__ import annotations

import math
import unittest
from datetime import date
from types import SimpleNamespace

from sim.core import config as config_module, schema
from sim.day.runner import MemoryLogWriter
from sim.night import decay, night

CONFIG, _HASH = config_module.load_config(None)


def _state():
    state = schema.fixture_fork_state()
    state["person"]["mood"]["valence"] = -0.10
    state["person"]["mood"]["lingering"] = [
        schema.new("Lingering", id="resentment_zbigniew", name="resentment",
                   object="zbigniew", strength=0.6, clock="grudge"),
        schema.new("Lingering", id="unease_weronika", name="unease",
                   object="weronika", strength=0.4, clock="monthly"),
        schema.new("Lingering", id="stubbornness_overlock", name="stubbornness",
                   object="overlock", strength=0.5, clock="project"),
        schema.new("Lingering", id="fear_test", name="fear",
                   object="test", strength=0.4, clock="volatility"),
    ]
    return state


class DecayFormulaTests(unittest.TestCase):
    def test_stability_of_a_salience_three_fragment_and_eleven_days(self) -> None:
        self.assertEqual(decay.new_stability(3, CONFIG), 11.0)
        value = decay.strength(11, 0, 11.0)
        self.assertAlmostEqual(value, 0.36787944117144233, places=6)
        self.assertAlmostEqual(round(value, 4), 0.3679, places=4)

    def test_seed_memory_at_salience_four_stays_above_nine_tenths(self) -> None:
        stability = decay.seed_stability(4, CONFIG)
        self.assertEqual(stability, 800.0)
        self.assertGreater(decay.strength(28, 0, stability), 0.9)

    def test_retrievable_flips_at_the_retrieve_minimum(self) -> None:
        minimum = decay.retrieve_min(CONFIG)
        state = _state()
        state["person"]["memory"] = [
            schema.new(
                "Fragment", id="F1", text="x",
                source=schema.new("FragmentSource", kind="seed", ref="seed:F1"),
                day=0, year=2026, people=[], place=None, feeling="none",
                salience=2, strength=1.0, stability=100.0, last_recalled=0,
                recalls=0, retrievable=True),
            schema.new(
                "Fragment", id="F2", text="y",
                source=schema.new("FragmentSource", kind="seed", ref="seed:F2"),
                day=0, year=2026, people=[], place=None, feeling="none",
                salience=2, strength=1.0, stability=100.0, last_recalled=0,
                recalls=0, retrievable=True),
        ]
        log = MemoryLogWriter()
        world = SimpleNamespace(config=CONFIG)
        night._decay(state, 189, world, log)
        self.assertTrue(state["person"]["memory"][0]["retrievable"])
        self.assertGreater(state["person"]["memory"][0]["strength"], minimum)
        state["person"]["memory"][1]["last_recalled"] = -1
        night._decay(state, 190, world, log)
        self.assertFalse(state["person"]["memory"][1]["retrievable"])
        self.assertLess(state["person"]["memory"][1]["strength"], minimum)

    def test_recall_multiplies_stability_and_caps_at_720(self) -> None:
        from sim.core.ops import read_path
        from sim.night import recall

        self.assertEqual(decay.recall_stability(4.0, CONFIG), 6.4)
        self.assertEqual(decay.recall_stability(500.0, CONFIG), 720.0)
        state = _state()
        state["person"]["memory"] = [
            schema.new(
                "Fragment", id="F1", text="x",
                source=schema.new("FragmentSource", kind="seed", ref="seed:F1"),
                day=0, year=2026, people=[], place=None, feeling="none",
                salience=2, strength=0.9, stability=500.0, last_recalled=0,
                recalls=0, retrievable=True),
        ]
        log = MemoryLogWriter()
        recall.apply_recall(state, list(state["person"]["memory"]), 4, log,
                            "wake", 0, CONFIG)
        fragment = state["person"]["memory"][0]
        self.assertEqual(fragment["last_recalled"], 4)
        self.assertEqual(fragment["stability"], 720.0)
        self.assertEqual(fragment["recalls"], 1)
        self.assertTrue(any(entry["payload"]["cause"] == "formula:recall"
                            for entry in log.entries))
        self.assertEqual(read_path(state, "/person/memory/0/last_recalled"), 4)


class TensionClockTests(unittest.TestCase):
    def test_grudge_tension_after_sixty_nights(self) -> None:
        state = _state()
        relationship = state["person"]["relationships"]["weronika"]
        relationship["tension"] = 0.7
        world = SimpleNamespace(config=CONFIG)
        log = MemoryLogWriter()
        half_life = decay.grudge_half_life(state, CONFIG)
        self.assertAlmostEqual(half_life, 60.0, places=6)
        for _night in range(60):
            night._relationships(state, 1, world, log)
        self.assertAlmostEqual(relationship["tension"], 0.35, delta=0.001)

    def test_hidden_tension_override_after_three_hundred_sixty_five(self) -> None:
        state = _state()
        relationship = state["person"]["relationships"]["weronika"]
        relationship["hidden_tension"] = 0.5
        relationship["hidden_halflife"] = 365.0
        world = SimpleNamespace(config=CONFIG)
        log = MemoryLogWriter()
        for _night in range(365):
            night._relationships(state, 1, world, log)
        self.assertAlmostEqual(relationship["hidden_tension"], 0.25, delta=0.001)

    def test_closeness_drifts_only_after_fourteen_days_without_contact(self) -> None:
        state = _state()
        relationship = state["person"]["relationships"]["weronika"]
        relationship["closeness"] = 0.55
        world = SimpleNamespace(config=CONFIG)
        log = MemoryLogWriter()
        relationship["last_contact_day"] = 10 - 14
        night._relationships(state, 10, world, log)
        self.assertEqual(relationship["closeness"], 0.55)
        night._relationships(state, 11, world, log)
        self.assertAlmostEqual(relationship["closeness"], 0.548, places=4)


class MoodTests(unittest.TestCase):
    def test_valence_moves_toward_baseline_by_a_quarter(self) -> None:
        self.assertAlmostEqual(decay.mood_valence(-0.55, -0.15, 0.25), -0.45)
        state = _state()
        state["person"]["mood"]["valence"] = -0.55
        state["person"]["mood"]["baseline"] = -0.15
        world = SimpleNamespace(config=CONFIG, date=lambda day: "2026-11-11")
        log = MemoryLogWriter()
        night._mood(state, 1, world, log)
        self.assertEqual(state["person"]["mood"]["valence"], -0.45)

    def test_volatility_clock_halves_in_eight_and_a_half_nights(self) -> None:
        state = _state()
        self.assertEqual(decay.volatility_half_life(state, CONFIG), 8.5)
        factor = decay.nightly_factor(decay.volatility_half_life(state, CONFIG))
        self.assertAlmostEqual(0.4 * factor ** 8.5, 0.2, places=9)

    def test_monthly_unease_dates(self) -> None:
        self.assertEqual(decay.monthly_strength(CONFIG, date(2026, 11, 8)), 0.6)
        self.assertEqual(decay.monthly_strength(CONFIG, date(2026, 11, 11)), 0.6)
        self.assertEqual(decay.monthly_strength(CONFIG, date(2026, 11, 12)), 0.4)
        state = _state()
        state["person"]["mood"]["lingering"] = [
            schema.new("Lingering", id="unease_weronika", name="unease",
                       object="weronika", strength=0.4, clock="monthly"),
        ]
        world = SimpleNamespace(config=CONFIG, date=lambda day: "2026-11-21")
        night._mood(state, 20, world, MemoryLogWriter())
        # night 20 is 21 November; tomorrow is the 22nd, so the low value.
        self.assertEqual(state["person"]["mood"]["lingering"][0]["strength"], 0.4)

    def test_project_clock_does_not_move_at_night(self) -> None:
        state = _state()
        project = next(item for item in state["person"]["mood"]["lingering"]
                       if item["clock"] == "project")
        before = project["strength"]
        night._mood(state, 1,
                    SimpleNamespace(config=CONFIG,
                                    date=lambda day: "2026-11-11"),
                    MemoryLogWriter())
        self.assertEqual(project["strength"], before)


if __name__ == "__main__":
    unittest.main()
