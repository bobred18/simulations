"""Tests for the harvester: quote checks, restatement cut, collision pairs."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sim.core import log as log_module
from sim.ideas.harvest import collision_pairs, parse_scan
from sim.world.world import Draws


def _config() -> dict:
    from tests import support

    return support.default_config()


def _fragment(fragment_id: str, day: int, *, people=(), place=None,
              feeling="none", salience=2, retrievable=True) -> dict:
    return {
        "id": fragment_id,
        "day": day,
        "people": list(people),
        "place": place,
        "feeling": feeling,
        "salience": salience,
        "retrievable": retrievable,
        "text": f"text for {fragment_id}",
    }


class ScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = log_module.LogWriter(Path(self.tmp.name) / "calls.log.jsonl")
        self.texts = {
            "w01": {"id": "w01", "day": 1, "text": "The kettle is on. The fog sits."},
            "j01": {"id": "j01", "day": 1, "text": "A plain line."},
        }

    def _answer(self, *items: dict) -> str:
        return "\n".join(json.dumps(item, ensure_ascii=False) for item in items)

    def test_good_quote_kept_bad_quote_dropped_and_restatement_cut(self) -> None:
        result = parse_scan(
            self._answer({
                "src": ["w01"],
                "quotes": ["The kettle is on.", "no such words"],
                "restatement": " ".join(["word"] * 55),
            }),
            self.texts, max_words=40, log=self.log, day=0, beat="scan")
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["sparks"]), 1)
        spark = result["sparks"][0]
        self.assertEqual(spark["quotes"], ["The kettle is on."])
        self.assertEqual(len(spark["restatement"].split()), 40)
        self.assertIn("not_verbatim", result["drops"])
        entries = log_module.read_log(self.log.path)
        notes = [entry["payload"] for entry in entries
                 if entry["kind"] == "note"]
        self.assertTrue(any(note.get("what") == "quote_dropped" for note in notes))
        self.assertTrue(any(note.get("what") == "restatement_cut"
                            for note in notes))

    def test_spark_with_no_quote_left_is_dropped_and_logged(self) -> None:
        result = parse_scan(
            self._answer({"src": ["w01"], "quotes": ["not there"],
                          "restatement": "a thought"}),
            self.texts, log=self.log, day=0, beat="scan")
        self.assertTrue(result["ok"])
        self.assertEqual(result["sparks"], [])
        self.assertIn("no_quote_left", result["drops"])
        entries = log_module.read_log(self.log.path)
        self.assertTrue(any(
            (entry["payload"] or {}).get("what") == "spark_dropped"
            and (entry["payload"] or {}).get("reason") == "no_quote_left"
            for entry in entries))

    def test_quote_must_be_in_a_cited_source(self) -> None:
        result = parse_scan(
            self._answer({"src": ["j01"], "quotes": ["The kettle is on."],
                          "restatement": "a thought"}),
            self.texts, log=self.log, day=0, beat="scan")
        self.assertEqual(result["sparks"], [])
        self.assertIn("not_verbatim", result["drops"])

    def test_none_is_a_valid_empty_week(self) -> None:
        result = parse_scan("NONE", self.texts, log=self.log, day=0,
                            beat="scan")
        self.assertTrue(result["ok"])
        self.assertEqual(result["sparks"], [])

    def test_bad_json_is_a_parse_failure(self) -> None:
        result = parse_scan("not json at all", self.texts, log=self.log,
                            day=0, beat="scan")
        self.assertFalse(result["ok"])
        self.assertIn("bad_json", result["drops"])


class CollisionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = _config()
        self.draws = Draws("5eed0009", "", None, 0)

    def _pairs(self, candidates, week=1, first=1, last=7):
        return collision_pairs(candidates, week, first, last, self.config,
                               self.draws)

    def test_shared_person_place_or_feeling_excludes(self) -> None:
        pairs = self._pairs([
            _fragment("f1", 1, people=["oliwia"]),
            _fragment("f2", 4, people=["oliwia"]),
        ])
        self.assertEqual(pairs, [])
        pairs = self._pairs([
            _fragment("f3", 1, place="garage"),
            _fragment("f4", 4, place="garage"),
        ])
        self.assertEqual(pairs, [])
        pairs = self._pairs([
            _fragment("f5", 1, feeling="pride"),
            _fragment("f6", 4, feeling="pride"),
        ])
        self.assertEqual(pairs, [])
        pairs = self._pairs([
            _fragment("f7", 1, feeling="pride"),
            _fragment("f8", 4, feeling="none"),
        ])
        self.assertEqual(len(pairs), 1)

    def test_same_day_and_both_old_exclude(self) -> None:
        self.assertEqual(self._pairs([
            _fragment("f9", 2), _fragment("f10", 2),
        ]), [])
        self.assertEqual(self._pairs([
            _fragment("f11", -10), _fragment("f12", -8),
        ]), [])

    def test_valid_pair_and_at_most_ten(self) -> None:
        candidates = [
            _fragment(f"g{day}", day) for day in (1, 2, 3, 4, 5, 6, 7)
        ]
        pairs = self._pairs(candidates)
        self.assertEqual(len(pairs), 10)
        self.assertTrue(all(first["id"] != second["id"] for first, second in pairs))

    def test_same_picks_when_candidates_are_in_another_order(self) -> None:
        candidates = [
            _fragment(f"g{day:02d}", day) for day in (1, 2, 3, 4, 5, 6, 7)
        ]
        forward = self._pairs(candidates)
        reverse = self._pairs(list(reversed(candidates)))
        self.assertEqual(
            [(a["id"], b["id"]) for a, b in forward],
            [(a["id"], b["id"]) for a, b in reverse],
        )


if __name__ == "__main__":
    unittest.main()
