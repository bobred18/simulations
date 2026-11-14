from __future__ import annotations

import copy
import unittest

from sim.core import schema


class FixtureTests(unittest.TestCase):
    def test_fixture_is_valid(self) -> None:
        state = schema.fixture_fork_state()
        self.assertEqual(schema.validate("ForkState", state), [])
        self.assertEqual(len(state["person"]["memory"]), 2)
        self.assertEqual(len(state["person"]["relationships"]), 1)
        self.assertEqual(len(state["others"]), 1)
        self.assertEqual(len(state["pupils"]), 1)
        self.assertEqual(len(state["projects"]), 1)

    def test_every_kind_has_valid_defaults(self) -> None:
        for kind in schema.SCHEMAS:
            with self.subTest(kind=kind):
                record = schema.new(kind)
                self.assertEqual(schema.validate(kind, record), [])

    def test_new_fills_defaults_and_accepts_a_kind_field(self) -> None:
        entry = schema.new("LogEntry", kind="draw")
        self.assertEqual(entry["kind"], "draw")
        self.assertEqual(entry["seq"], 0)
        source = schema.new("FragmentSource", kind="seed")
        self.assertEqual(source["span"], [0, 0])
        with self.assertRaises(ValueError):
            schema.new("ForkState", not_a_field=1)


class ErrorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = schema.fixture_fork_state()

    def test_missing_field_is_reported(self) -> None:
        broken = copy.deepcopy(self.state)
        del broken["person"]["mood"]["valence"]
        errors = schema.validate("ForkState", broken)
        self.assertTrue(any("person.mood" in e and "missing field" in e
                            and "'valence'" in e for e in errors), errors)

    def test_unknown_field_is_reported(self) -> None:
        broken = copy.deepcopy(self.state)
        broken["person"]["mood"]["unexpected"] = 1
        errors = schema.validate("ForkState", broken)
        self.assertTrue(any("person.mood" in e and "unknown field" in e
                            and "'unexpected'" in e for e in errors), errors)

    def test_wrong_types_are_reported(self) -> None:
        broken = copy.deepcopy(self.state)
        broken["person"]["mood"]["valence"] = "very happy"
        broken["person"]["body"]["back"] = True
        broken["person"]["memory"][0]["source"]["span"] = [0]
        errors = schema.validate("ForkState", broken)
        self.assertTrue(any("valence" in e and "expected number" in e for e in errors), errors)
        self.assertTrue(any("back" in e and "expected integer" in e for e in errors), errors)
        self.assertTrue(any("span" in e and "expected 2 items" in e for e in errors), errors)

    def test_enum_and_bounds_are_reported(self) -> None:
        broken = copy.deepcopy(self.state)
        broken["person"]["body"]["health"] = "dying"
        broken["person"]["mood"]["valence"] = 1.5
        broken["person"]["memory"][0]["salience"] = 0
        errors = schema.validate("ForkState", broken)
        self.assertTrue(any("health" in e and "expected one of" in e for e in errors), errors)
        self.assertTrue(any("valence" in e and "must be <=" in e for e in errors), errors)
        self.assertTrue(any("salience" in e and "must be >=" in e for e in errors), errors)

    def test_town_fact_and_run_fork_validate(self) -> None:
        fact = schema.new(
            "TownFact",
            fact_id="f1",
            entity="sulmierz",
            attribute="population",
            text="About four thousand people.",
            source="invented",
            created_by=schema.new("CreatedBy", fork="S", day=3),
        )
        self.assertEqual(schema.validate("TownFact", fact), [])
        run = schema.new("Run")
        fork = schema.new(
            "Fork", fork_id="E2", parent="S", at_day=7, diet="E",
            salt="", twin_of="E", status="new",
        )
        self.assertEqual(schema.validate("Run", run), [])
        self.assertEqual(schema.validate("Fork", fork), [])
        bad = dict(fork, diet="F")
        self.assertTrue(any("expected one of" in e for e in schema.validate("Fork", bad)))

    def test_unknown_kind_and_non_object(self) -> None:
        self.assertEqual(schema.validate("Nope", {}), ["unknown record kind 'Nope'"])
        errors = schema.validate("Mood", [])
        self.assertTrue(errors)
        self.assertIn("Mood", errors[0])


if __name__ == "__main__":
    unittest.main()
