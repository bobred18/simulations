from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from sim.core import config as config_module, schema
from sim.day.runner import MemoryLogWriter
from sim.night import body

CONFIG, _HASH = config_module.load_config(None)


class FakeDraws:
    def __init__(self, values=None):
        self.values = dict(values or {})
        self.keys = []

    def life(self, key, used_for, beat="plan", step=0):
        self.keys.append(key)
        return self.values.get(key, 0.9)


def _state(hours_driven: float = 0.0):
    state = schema.fixture_fork_state()
    state["person"]["body"]["hours_driven"] = hours_driven
    state["person"]["flags"]["window_open"] = False
    state["person"]["relationships"]["weronika"]["hidden_tension"] = 0.0
    return state


def _world():
    return SimpleNamespace(config=CONFIG, root_seed="5eed0003")


class BodyTests(unittest.TestCase):
    def test_six_hours_and_back_three_give_energy_05475(self) -> None:
        state = _state(hours_driven=8)
        draws = FakeDraws({"sleep:1:woken_at_4": 0.1})
        values = body.compute_body(state, 1, _world(), draws, CONFIG, [])
        self.assertEqual(values["sleep_hours"], 6.0)
        self.assertEqual(values["back"], 3)
        self.assertAlmostEqual(values["energy"], 0.5475, places=4)
        self.assertFalse(values["window_open"])

    def test_back_three_after_eight_hours_driven(self) -> None:
        for hours, expected in ((7.9, 1), (8.0, 3)):
            with self.subTest(hours=hours):
                values = body.compute_body(_state(hours), 1, _world(),
                                           FakeDraws(), CONFIG, [])
                self.assertEqual(values["back"], expected)

    def test_window_open_and_a_salience_five_fragment_cut_sleep(self) -> None:
        state = _state(hours_driven=0)
        fragment = schema.new(
            "Fragment", id="S-01-01", text="A hard day.", day=1, year=2026,
            source=schema.new("FragmentSource", kind="beat", ref="1"),
            people=[], place=None, feeling="none", salience=5, strength=1.0,
            stability=17.0, last_recalled=1, recalls=0, retrievable=True)
        draws = FakeDraws({"sleep:1:woken_at_4": 0.1, "window:1": 0.1})
        with mock.patch.object(body, "marek_home_tonight", return_value=True):
            values = body.compute_body(state, 1, _world(), draws, CONFIG,
                                       [fragment])
        self.assertTrue(values["window_open"])
        self.assertEqual(values["sleep_hours"], 4.5)

    def test_apply_body_writes_the_contract_fields(self) -> None:
        state = _state(hours_driven=8)
        log = MemoryLogWriter()
        values = body.compute_body(state, 1, _world(),
                                   FakeDraws({"sleep:1:woken_at_4": 0.1}),
                                   CONFIG, [])
        body.apply_body(state, 1, log, values)
        self.assertEqual(state["person"]["body"]["sleep_hours"], 6.0)
        self.assertEqual(state["person"]["body"]["woke_at"], "04:00")
        self.assertEqual(state["person"]["body"]["back"], 3)
        self.assertEqual(state["next_morning"]["sleep_hours"], 6.0)
        self.assertEqual(state["next_morning"]["woke_at"], "04:00")
        self.assertEqual(state["next_morning"]["back"], 3)
        causes = {entry["payload"]["cause"] for entry in log.entries}
        self.assertEqual(causes, {"formula:body_night"})

    def test_hidden_tension_also_cuts_sleep_once(self) -> None:
        state = _state()
        state["person"]["relationships"]["weronika"]["hidden_tension"] = 0.5
        draws = FakeDraws({"sleep:1:woken_at_4": 0.1})
        values = body.compute_body(state, 1, _world(), draws, CONFIG, [])
        self.assertEqual(values["sleep_hours"], 5.5)

    def test_no_marek_means_the_window_is_shut(self) -> None:
        state = _state()
        state["person"]["flags"]["window_open"] = True
        values = body.compute_body(state, 1, _world(), FakeDraws(), CONFIG, [])
        self.assertFalse(values["window_open"])


if __name__ == "__main__":
    unittest.main()
