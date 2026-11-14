"""Tests for the baseline arm and the blind sheet."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from sim.core import config as config_module
from sim.ideas.baseline import (
    baseline_count,
    baseline_pool,
    padding_for,
    pick_baseline_stimuli,
)
from sim.ideas.sheet import build_sheet, render_sheet, write_sheet_files
from sim.ideas.sources import harvest_request_chars, stimulus_text
from sim.world.world import Draws, World
from tests import support


class StubWorld:
    root_seed = "stub"

    def __init__(self, diets: dict[str, str]) -> None:
        self.diets = diets

    def fork(self, fork: str) -> dict:
        return {"diet": self.diets.get(fork, "S")}


def _lensed(spark_id: str, fork: str, origin: str = "harvested",
            **extra) -> dict:
    return {
        "id": spark_id,
        "fork": fork,
        "origin": origin,
        "status": "lensed",
        "title": "A Small Game",
        "pitch": "The player does the thing and the game answers.",
        "loop": ["one", "two", "three"],
        **extra,
    }


class BaselineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = support.make_measure_run(Path(self.tmp.name))
        self.world = World.load(self.root)
        self.config, _ = config_module.load_run_config(self.root)

    def test_count_excludes_e2_and_baseline_rows(self) -> None:
        sparks = [
            {"id": "S-w01-l01", "fork": "S", "origin": "in_life"},
            {"id": "A-w01-h01", "fork": "A", "origin": "harvested"},
            {"id": "E2-w01-l01", "fork": "E2", "origin": "in_life"},
            {"id": "base-c01-b01", "fork": "base", "origin": "baseline"},
        ]
        self.assertEqual(baseline_count(sparks), 2)

    def test_padding_stops_before_the_memory_that_would_pass(self) -> None:
        card_id = str(self.world.deck[0]["id"])
        shelf_id = str(self.world.shelf[0]["id"])
        text_a = stimulus_text(self.root, self.world, card_id)
        text_b = stimulus_text(self.root, self.world, shelf_id)
        full = padding_for(self.world, 10**9, text_a, text_b)
        self.assertGreater(full["memories_used"], 1)
        target = float(full["chars"] - 1)
        stopped = padding_for(self.world, target, text_a, text_b)
        self.assertLessEqual(stopped["chars"], target)
        self.assertEqual(stopped["memories_used"],
                         full["memories_used"] - 1)
        next_memory = self.world.seed_memories[stopped["memories_used"]]["text"]
        candidate = stopped["padding"] + "\n\n" + str(next_memory)
        messages = self.world.render_prompt("baseline.spark", {
            "identity": self.world.identity_slot_text(),
            "padding": candidate,
            "stimulus_a": text_a,
            "stimulus_b": text_b,
        })
        self.assertGreater(harvest_request_chars(messages), target)

    def test_stimuli_come_from_deck_and_shelf_only(self) -> None:
        pool = baseline_pool(self.world)
        deck = {str(card["id"]) for card in self.world.deck}
        shelf = {str(item["id"]) for item in self.world.shelf}
        self.assertTrue(pool)
        self.assertTrue(all(row["id"] in deck | shelf for row in pool))
        picked = pick_baseline_stimuli(
            self.world, Draws("5eed0009", "", None, 0), 1, 1)
        self.assertEqual(len(picked), 2)
        self.assertNotEqual(picked[0]["id"], picked[1]["id"])
        self.assertTrue(all(row["id"] in deck | shelf for row in picked))


class SheetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config, _ = config_module.load_config()
        self.world = StubWorld({diet: diet for diet in "ABCDE"})

    def _sparks(self, quality: int = 0) -> list[dict]:
        rows: list[dict] = []
        for diet in "ABCDE":
            for index in range(1, 6):
                rows.append(_lensed(f"{diet}-w01-h{index:02d}", diet,
                                    quality=quality))
        for index in range(1, 21):
            rows.append(_lensed(f"base-c01-b{index:02d}", "base",
                                origin="baseline", quality=quality))
        return rows

    def test_half_and_half_and_diets_spread_round_robin(self) -> None:
        result = build_sheet(self._sparks(), self.world, self.config, 1,
                             "5eed0009")
        self.assertEqual(len(result["rows"]), 20)
        life = [row for row in result["rows"] if row["origin"] != "baseline"]
        base = [row for row in result["rows"] if row["origin"] == "baseline"]
        self.assertEqual(len(life), 10)
        self.assertEqual(len(base), 10)
        counts: dict[str, int] = {}
        for row in life:
            counts[row["diet"]] = counts.get(row["diet"], 0) + 1
        self.assertEqual(counts, {diet: 2 for diet in "ABCDE"})
        self.assertEqual(result["shortfall"]["note"], "")

    def test_picks_change_with_seed_but_not_with_a_quality_field(self) -> None:
        one = build_sheet(self._sparks(quality=1), self.world, self.config, 1,
                          "seed-one")
        two = build_sheet(self._sparks(quality=99), self.world, self.config, 1,
                          "seed-one")
        three = build_sheet(self._sparks(quality=1), self.world, self.config, 1,
                            "seed-two")
        self.assertEqual([row["spark_id"] for row in one["rows"]],
                         [row["spark_id"] for row in two["rows"]])
        self.assertNotEqual([row["spark_id"] for row in one["rows"]],
                            [row["spark_id"] for row in three["rows"]])

    def test_sheet_text_holds_no_labels_or_ids(self) -> None:
        result = build_sheet(self._sparks(), self.world, self.config, 1,
                             "5eed0009")
        text = render_sheet(result["rows"])
        for forbidden in ("baseline", "life", "-w01-", "base-c01"):
            self.assertNotIn(forbidden, text.lower())
        self.assertNotIn("harvested", text.lower())

    def test_key_and_ratings_match_the_sheet_numbers(self) -> None:
        result = build_sheet(self._sparks(), self.world, self.config, 1,
                             "5eed0009")
        with tempfile.TemporaryDirectory() as directory:
            paths = write_sheet_files(Path(directory), 1, result["rows"],
                                      result["shortfall"])
            key = json.loads(paths["key"].read_text(encoding="utf-8"))
            self.assertEqual(len(key) - 1, len(result["rows"]))
            for row in result["rows"]:
                entry = key[str(row["n"])]
                self.assertEqual(entry["spark_id"], row["spark_id"])
                self.assertEqual(entry["diet"], row["diet"])
            with paths["ratings"].open("r", encoding="utf-8", newline="") as handle:
                rows = list(csv.reader(handle))
            self.assertEqual(rows[0], ["n", "steal", "note"])
            self.assertEqual(len(rows) - 1, len(result["rows"]))
            self.assertEqual([row[0] for row in rows[1:]],
                             [str(row["n"]) for row in result["rows"]])

    def test_empty_sheet_carries_the_shortfall_in_the_key(self) -> None:
        result = build_sheet([], self.world, self.config, 1, "5eed0009")
        self.assertEqual(result["rows"], [])
        self.assertIn("short", result["shortfall"]["note"])
        with tempfile.TemporaryDirectory() as directory:
            paths = write_sheet_files(Path(directory), 1, [], result["shortfall"])
            key = json.loads(paths["key"].read_text(encoding="utf-8"))
            self.assertIn("_shortfall", key)
            self.assertTrue(key["_shortfall"]["note"])
            self.assertEqual(paths["sheet"].read_text(encoding="utf-8").strip(),
                             "# Blind sheet")


if __name__ == "__main__":
    unittest.main()
