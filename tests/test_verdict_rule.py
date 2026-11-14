"""referee.verdict runs only after a pupil's first lesson (contracts 4.2)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sim.core import blobs, run
from tests.support import log_entries, make_world_run, run_fake_day


class VerdictRuleTests(unittest.TestCase):
    def test_verdict_only_for_a_pupil_with_no_hours(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name))
            fork = run.fork_dir(root, "S")
            state = run.read_snapshot(fork, 0)
            # Day 2 is Thursday 12 November: Oliwia at 07:00, Damian at 11:00.
            state["pupils"]["oliwia"]["hours"] = 0
            run.write_snapshot(fork, 0, state)
            run_fake_day(root, 1)
            run_fake_day(root, 2)
            plan = json.loads(run.day_plan_path(fork, 2).read_text(encoding="utf-8"))
            taught = {p["id"] for block in plan["routine"] for p in block["pupils"]}
            verdict_requests = [
                blobs.get(root, entry["payload"]["request_blob"])
                for entry in log_entries(root, 2)
                if entry["kind"] == "model_call"
                and entry["payload"]["purpose"] == "referee.verdict"
            ]
            expected = 1 if "oliwia" in taught else 0
            self.assertEqual(len(verdict_requests), expected)
            for request in verdict_requests:
                text = "\n".join(m["content"] for m in request["messages"])
                self.assertIn("Oliwia", text)


if __name__ == "__main__":
    unittest.main()
