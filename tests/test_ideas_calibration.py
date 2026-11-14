"""The judge.near calibration fixture and its agreement / flip arithmetic."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from sim.core import config as config_module
from sim.ideas.calibrate import (
    load_fixture,
    run_calibration,
    summarize_calibration,
    validate_fixture,
)
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.model.types import Generation
from sim.world.world import World
from tests import support

PITCH_RE = re.compile(r"(?m)^\s*(\d+)\.\s+")


class ScriptedJudge:
    mode = "fake"

    def __init__(self) -> None:
        self.call_count = 0

    def complete(self, *, call_id: str, purpose: str, request: dict,
                 request_hash: str, on_error=None, **_kwargs) -> Generation:
        self.call_count += 1
        text = "\n".join(str(message.get("content", ""))
                         for message in request["messages"])
        pitches = text.split("The pitches:", 1)[-1]
        numbers = [int(match.group(1)) for match in PITCH_RE.finditer(pitches)]
        step = int(call_id.split("/")[3])
        chosen = min(numbers) if step == 0 else max(numbers)
        lines = [
            f"{number}: P2 S2" if number == chosen else f"{number}: P0 S0"
            for number in numbers
        ]
        return Generation(text="\n".join(lines),
                          usage={"in": 1, "out": 1, "cache_hit": 0},
                          cost_usd=0.0)


class FixtureTests(unittest.TestCase):
    def test_fixture_shape(self) -> None:
        items = load_fixture()
        self.assertEqual(validate_fixture(items), [])
        self.assertEqual(len(items), 30)
        counts = {label: 0 for label in ("paraphrase", "near", "far")}
        for item in items:
            counts[item["label"]] += 1
            self.assertEqual(len(item["pitches"]), 8)
            self.assertGreaterEqual(item["partner"], 0)
            self.assertLess(item["partner"], 8)
            self.assertTrue(item.get("id"))
        self.assertEqual(counts, {"paraphrase": 10, "near": 10, "far": 10})

    def test_agreement_and_flip_arithmetic(self) -> None:
        items = []
        for index in range(30):
            items.append({
                "agree": index < 20,
                "forward_near": index < 3,
                "reversed_near": False,
            })
        summary = summarize_calibration(items)
        self.assertEqual(summary["agreements"], 20)
        self.assertAlmostEqual(summary["agreement"], 0.6667)
        self.assertEqual(summary["flips"], 3)
        self.assertAlmostEqual(summary["flip_share"], 0.1)
        self.assertFalse(summary["passed"])
        passing = []
        for index in range(30):
            passing.append({
                "agree": index < 24,
                "forward_near": index < 2,
                "reversed_near": False,
            })
        result = summarize_calibration(passing)
        self.assertAlmostEqual(result["agreement"], 0.8)
        self.assertAlmostEqual(result["flip_share"], 0.0667)
        self.assertTrue(result["passed"])


class CalibrationRunTests(unittest.TestCase):
    def test_scripted_judge_matches_the_fixture_arithmetic(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = support.make_measure_run(Path(directory))
            world = World.load(root)
            config, _ = config_module.load_run_config(root)
            items = load_fixture()
            backend = ScriptedJudge()
            port = ModelPort(config, backend, meter=CostMeter(float("inf")),
                             run_dir=root)
            result = run_calibration(root, port, world=world, config=config)
            self.assertEqual(backend.call_count, 60)
            expected_agree = 0
            expected_flips = 0
            for item in items:
                partner = int(item["partner"]) + 1
                forward_near = partner == 1
                reversed_near = partner == 8
                merged_near = forward_near or reversed_near
                expected = item["label"] in ("paraphrase", "near")
                expected_agree += int(merged_near == expected)
                expected_flips += int(forward_near != reversed_near)
            self.assertEqual(result["agreements"], expected_agree)
            self.assertEqual(result["flips"], expected_flips)
            path = root / "ideas" / "near_calibration.json"
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["items"], 30)
            self.assertIn("agreement", payload)
            self.assertIn("passed", payload)


if __name__ == "__main__":
    unittest.main()
