from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.core import run
from sim.core.config import load_config
from sim.model.fake import FakeBackend
from sim.model.meter import BudgetExceeded, CostMeter
from sim.model.port import ModelPort
from tests.support import all_log_entries, make_run_dir


class MeterTests(unittest.TestCase):
    def test_check_refuses_at_the_cap(self) -> None:
        meter = CostMeter(0.01)
        meter.check()
        meter.add(9_000_000)
        meter.check()
        meter.add(1_000_000)
        with self.assertRaises(BudgetExceeded):
            meter.check()
        self.assertEqual(meter.spent_nusd, 10_000_000)

    def test_negative_cost_and_cap_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            CostMeter(-0.01)
        meter = CostMeter(1.0)
        with self.assertRaises(ValueError):
            meter.add(-1)


class StubRunnerCapTests(unittest.TestCase):
    """The test-only day runner required by fact 6 / I17."""

    def test_cap_stops_on_the_partial_day_without_overwriting_the_last_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            run_dir = make_run_dir(base, budget=1.0)
            fork = run.fork_dir(run_dir, "S")
            config, _ = load_config()
            backend = FakeBackend(
                config,
                registry={"stub": lambda messages: " ".join(["x"] * 1500)},
                priced=True,
            )
            meter = CostMeter(0.01)
            port = ModelPort(config, backend, meter=meter, run_dir=run_dir)
            messages = [{"role": "user", "content": " ".join(["word"] * 1000)}]
            stopped_on = None

            for day in range(1, 6):
                try:
                    for step in range(3):
                        port.complete(
                            f"S/{day:02d}/stub/{step}/0", "stub", messages
                        )
                    run.write_snapshot(fork, day, {"day": day, "complete": True})
                except BudgetExceeded:
                    stopped_on = day
                    break

            self.assertEqual(stopped_on, 2)
            self.assertEqual(backend.call_count, 5)
            self.assertEqual(meter.spent_nusd, 10_500_000)
            self.assertTrue(run.snapshot_path(fork, 1).exists())
            self.assertEqual(run.read_snapshot(fork, 1),
                             {"day": 1, "complete": True})
            self.assertFalse(run.snapshot_path(fork, 2).exists())
            self.assertFalse(run.snapshot_path(fork, 3).exists())
            model_calls = [
                entry for entry in all_log_entries(run_dir)
                if entry["kind"] == "model_call"
            ]
            self.assertEqual(len(model_calls), backend.call_count)
            self.assertEqual(
                sum(entry["payload"]["cost_nusd"] for entry in model_calls),
                meter.spent_nusd,
            )
            self.assertEqual(run.read_run(run_dir)["cost_nusd"], meter.spent_nusd)


if __name__ == "__main__":
    unittest.main()
