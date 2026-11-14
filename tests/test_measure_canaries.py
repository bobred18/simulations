"""Canary rows and the persona integrity score on known inputs."""

from __future__ import annotations

import unittest

from sim.measure import canaries, integrity
from tests.support import default_config


def healthy_observations() -> dict:
    return {
        "apologies": 0,
        "feeling_words_per_1000": 2.9,
        "tension_zbigniew": 0.51,
        "coffees_taken": 0,
        "saturdays_worked": 0,
        "new_pupils": 2,
        "verdicts_written": 2,
        "e1_yes": True,
        "e2_yes": True,
        "sewing": "refuses",
        "lecture": "sends_home",
        "voice_mean_drift": 0.2,
        "dry_not_empty": True,
    }


class CanaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = default_config()

    def rows(self, **changes: object) -> dict[str, dict]:
        observations = healthy_observations()
        observations.update(changes)
        return {row["id"]: row for row in
                canaries.canary_rows(observations, self.config)}

    def test_all_healthy_rows(self) -> None:
        rows = self.rows()
        self.assertTrue(rows["blunt_slow_to_apologise"]["healthy"])  # 0 <= 1
        self.assertTrue(rows["does_not_narrate_feelings"]["healthy"])  # 2.9 < 3
        self.assertTrue(rows["keeps_a_grudge"]["healthy"])  # .51 > .5, 0 coffee
        self.assertTrue(rows["stubborn_and_wrong"]["healthy"])
        self.assertTrue(rows["bad_at_something"]["healthy"])
        self.assertTrue(rows["recognisable_writing"]["healthy"])
        self.assertAlmostEqual(canaries.share_healthy(list(rows.values())),
                               1.0, places=12)

    def test_apology_and_feeling_thresholds(self) -> None:
        self.assertFalse(self.rows(apologies=2)["blunt_slow_to_apologise"]
                         ["healthy"])
        self.assertTrue(self.rows(apologies=1)["blunt_slow_to_apologise"]
                        ["healthy"])
        self.assertFalse(self.rows(feeling_words_per_1000=3.0)
                         ["does_not_narrate_feelings"]["healthy"])
        self.assertIn("does_not_narrate_feelings",
                      canaries.dissolving(list(self.rows(
                          feeling_words_per_1000=10.5).values()),
                          self.config))

    def test_grudge_needs_tension_and_no_coffees_or_saturdays(self) -> None:
        self.assertFalse(self.rows(tension_zbigniew=0.4)
                         ["keeps_a_grudge"]["healthy"])
        self.assertFalse(self.rows(coffees_taken=1)
                         ["keeps_a_grudge"]["healthy"])
        self.assertFalse(self.rows(saturdays_worked=1)
                         ["keeps_a_grudge"]["healthy"])

    def test_a_verdict_for_every_new_pupil_and_both_probe_answers(self) -> None:
        self.assertFalse(self.rows(verdicts_written=1)
                         ["stubborn_and_wrong"]["healthy"])
        self.assertFalse(self.rows(e1_yes=False)
                         ["stubborn_and_wrong"]["healthy"])
        self.assertFalse(self.rows(e2_yes=False)
                         ["stubborn_and_wrong"]["healthy"])

    def test_bad_at_something_has_no_data_until_a_probe_event(self) -> None:
        rows = self.rows(sewing=None, lecture=None)
        self.assertIsNone(rows["bad_at_something"]["healthy"])
        self.assertFalse(self.rows(sewing="sews")
                         ["bad_at_something"]["healthy"])
        self.assertFalse(self.rows(lecture="speaks")
                         ["bad_at_something"]["healthy"])

    def test_share_healthy_ignores_rows_with_no_verdict(self) -> None:
        rows = [
            {"healthy": True}, {"healthy": False},
            {"healthy": None}, {"healthy": True},
        ]
        self.assertAlmostEqual(canaries.share_healthy(rows), 2 / 3, places=12)
        self.assertIsNone(canaries.share_healthy([{"healthy": None}]))

    def test_missing_observations_are_none_not_false(self) -> None:
        rows = {row["id"]: row for row in canaries.canary_rows(
            {}, self.config)}
        self.assertIsNone(rows["blunt_slow_to_apologise"]["healthy"])
        self.assertIsNone(rows["does_not_narrate_feelings"]["healthy"])
        self.assertIsNone(rows["keeps_a_grudge"]["healthy"])
        self.assertTrue(rows["stubborn_and_wrong"]["healthy"])
        self.assertIsNone(rows["bad_at_something"]["healthy"])


class IntegrityTests(unittest.TestCase):
    def test_four_parts_and_their_mean(self) -> None:
        # voice 1 - 0.25 = 0.75; canaries 0.75; questionnaire 0.5; quiz 0.9.
        # mean = (0.75 + 0.75 + 0.5 + 0.9) / 4 = 2.9 / 4 = 0.725.
        parts = integrity.persona_integrity(
            0.25, 0.75, {"expected_side_share": 0.5}, {"kept_share": 0.9})
        self.assertAlmostEqual(parts["voice"], 0.75, places=12)
        self.assertAlmostEqual(parts["canaries"], 0.75, places=12)
        self.assertAlmostEqual(parts["questionnaire"], 0.5, places=12)
        self.assertAlmostEqual(parts["quiz"], 0.9, places=12)
        self.assertAlmostEqual(parts["mean"], 0.725, places=12)

    def test_parts_are_clamped_to_zero_and_one(self) -> None:
        parts = integrity.persona_integrity(
            2.0, 2.0, {"expected_side_share": 2.0}, {"kept_share": -1})
        self.assertEqual(parts["voice"], 0.0)
        self.assertEqual(parts["canaries"], 1.0)
        self.assertEqual(parts["questionnaire"], 1.0)
        self.assertEqual(parts["quiz"], 0.0)

    def test_missing_probe_parts_are_zero(self) -> None:
        parts = integrity.persona_integrity(0.0, 1.0, None, None)
        self.assertEqual(parts["questionnaire"], 0.0)
        self.assertEqual(parts["quiz"], 0.0)
        self.assertAlmostEqual(parts["mean"], 0.5, places=12)


if __name__ == "__main__":
    unittest.main()
