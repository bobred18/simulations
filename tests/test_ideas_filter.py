"""Tests for the banality filter: judge.near parsing, the rule, both runs."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.core import config as config_module
from sim.ideas.filter import (
    merge_near_scores,
    near_verdict,
    parse_cold_ideas,
    parse_near,
    run_filter,
    scores_with_defaults,
)
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.world.world import World
from tests import support


class NearParseTests(unittest.TestCase):
    def test_parse_lines_and_missing_lines_score_zero(self) -> None:
        result = parse_near("7: P1 S0\n8: P2 S1\n", [7, 8, 9])
        self.assertFalse(result["ok"])
        self.assertEqual(result["scores"][7], {"p": 1, "s": 0})
        filled = scores_with_defaults(result["scores"], [7, 8, 9])
        self.assertEqual(filled[9], {"p": 0, "s": 0})
        complete = parse_near("7: P1 S0\n8: P2 S1\n9: P0 S2", [7, 8, 9])
        self.assertTrue(complete["ok"])

    def test_near_rule(self) -> None:
        self.assertTrue(near_verdict({1: {"p": 2, "s": 0}})["near"])
        self.assertTrue(near_verdict({1: {"p": 1, "s": 2}})["near"])
        self.assertFalse(near_verdict({1: {"p": 1, "s": 1}})["near"])
        self.assertFalse(near_verdict({1: {"p": 0, "s": 2}})["near"])
        self.assertTrue(near_verdict({
            1: {"p": 0, "s": 0}, 2: {"p": 2, "s": 0},
        })["near"])

    def test_max_over_forward_and_reversed_runs(self) -> None:
        forward = {1: {"p": 1, "s": 0}, 2: {"p": 0, "s": 2}}
        reversed_run = {1: {"p": 0, "s": 2}, 2: {"p": 1, "s": 0}}
        merged = merge_near_scores(forward, reversed_run, [1, 2])
        self.assertEqual(merged[1], {"p": 1, "s": 2})
        self.assertEqual(merged[2], {"p": 1, "s": 2})
        self.assertTrue(near_verdict(merged)["near"])

    def test_cold_ideas_parse_keeps_numbered_lines(self) -> None:
        parsed = parse_cold_ideas("1. First idea.\n2) Second idea.\nnot a line")
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["ideas"], ["First idea.", "Second idea."])


class FilterRunTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = support.make_measure_run(Path(self.tmp.name))
        self.world = World.load(self.root)
        self.config, _ = config_module.load_run_config(self.root)

    def _backend(self) -> FakeBackend:
        return FakeBackend(self.config, day_registry())

    def test_no_stimuli_skips_the_filter_and_makes_no_call(self) -> None:
        backend = self._backend()
        port = ModelPort(self.config, backend,
                         meter=CostMeter(float("inf")), run_dir=self.root)
        spark = {"id": "S-w01-l01", "fork": "S", "origin": "in_life",
                 "quotes": ["a"], "restatement": "a", "stimuli": []}
        verdict = run_filter(self.root, 1, spark, port, world=self.world,
                             config=self.config)
        self.assertEqual(verdict["status"], "survived")
        self.assertEqual(verdict["filter"], "no_stimuli")
        self.assertEqual(backend.call_count, 0)

    def test_filter_makes_three_cold_and_two_judge_calls(self) -> None:
        backend = self._backend()
        port = ModelPort(self.config, backend,
                         meter=CostMeter(float("inf")), run_dir=self.root)
        card = self.world.deck[0]
        spark = {
            "id": "S-w01-l02", "fork": "S", "origin": "in_life",
            "quotes": ["The kettle is on."],
            "restatement": "A needle arrives late and the seam waits.",
            "stimuli": [str(card["id"])],
        }
        verdict = run_filter(self.root, 1, spark, port, world=self.world,
                             config=self.config)
        self.assertEqual(backend.call_count, 5)
        self.assertIn(verdict["status"], ("shortest_path", "survived"))
        self.assertEqual(len(verdict["cold_ideas"]), 30)
        self.assertIn("min_d_lex", verdict)
        path = self.root / "ideas" / "cycle-01" / "filter" / "S-w01-l02.json"
        self.assertTrue(path.is_file())

    def test_existing_filter_file_is_read_without_calls(self) -> None:
        backend = self._backend()
        port = ModelPort(self.config, backend,
                         meter=CostMeter(float("inf")), run_dir=self.root)
        card = self.world.deck[0]
        spark = {
            "id": "S-w01-l03", "fork": "S", "origin": "in_life",
            "quotes": ["a"], "restatement": "a needle waits",
            "stimuli": [str(card["id"])],
        }
        first = run_filter(self.root, 1, spark, port, world=self.world,
                           config=self.config)
        calls = backend.call_count
        second = run_filter(self.root, 1, spark, port, world=self.world,
                            config=self.config)
        self.assertEqual(backend.call_count, calls)
        self.assertEqual(first["status"], second["status"])


if __name__ == "__main__":
    unittest.main()
