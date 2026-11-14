from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from sim.core import config as config_module
from sim.core import schema
from sim.core.ops import (
    DATED_CAUSES, FORMULA_CAUSES, OpError, make_op, validate_cause,
)
from sim.day.runner import MemoryLogWriter
from sim.night import night
from tests.support import all_log_entries, make_world_run, run_fake_day


class ClosedCauseTests(unittest.TestCase):
    def test_the_closed_lists_are_accepted(self) -> None:
        state = schema.fixture_fork_state()
        for name in sorted(DATED_CAUSES):
            self.assertEqual(validate_cause(f"dated:{name}"), f"dated:{name}")
            make_op(state, "set", "/day", f"dated:{name}", value=1)
        for name in sorted(FORMULA_CAUSES):
            self.assertEqual(validate_cause(f"formula:{name}"),
                             f"formula:{name}")
        for cause in ("card:p_jar", "option:p_jar:take_jar",
                      "formula:closeness_drift"):
            self.assertEqual(validate_cause(cause), cause)

    def test_bare_and_unknown_causes_are_rejected(self) -> None:
        state = schema.fixture_fork_state()
        for cause in ("p_jar", "card:bad:extra", "option:card",
                      "dated:exams", "formula:decay", "init:day0", "beat"):
            with self.subTest(cause=cause):
                with self.assertRaises(OpError):
                    make_op(state, "set", "/day", cause, value=1)

    def test_a_fake_day_has_only_closed_causes(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name), run_id="causes")
            run_fake_day(root, 1)
            causes = {
                entry["payload"]["cause"] for entry in all_log_entries(root)
                if entry["kind"] == "state_op"
            }
            self.assertTrue(causes)
            for cause in causes:
                with self.subTest(cause=cause):
                    validate_cause(cause)

    def test_closeness_drift_has_its_own_formula_cause(self) -> None:
        config, _hash = config_module.load_config(None)
        state = copy.deepcopy(schema.fixture_fork_state())
        state["day"] = 20
        state["person"]["relationships"]["weronika"]["last_contact_day"] = 0
        log = MemoryLogWriter()
        night._relationships(state, 20, SimpleNamespace(config=config), log)
        causes = {entry["payload"]["cause"] for entry in log.entries
                  if entry["kind"] == "state_op"}
        self.assertIn("formula:closeness_drift", causes)
        closeness = [
            entry["payload"]["cause"] for entry in log.entries
            if entry["kind"] == "state_op"
            and entry["payload"]["path"].endswith("/closeness")
        ]
        self.assertEqual(closeness, ["formula:closeness_drift"])


if __name__ == "__main__":
    unittest.main()
