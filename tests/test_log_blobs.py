from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sim.core import blobs, canon, log


def model_payload(call_id: str = "S/01/wake/0/0") -> dict:
    return {
        "call_id": call_id,
        "purpose": "wake",
        "model": "deepseek-flash",
        "params": {"temperature": 0.2},
        "request_blob": "a" * 64,
        "request_hash": "b" * 64,
        "response_text": "Morning.",
        "usage": {"in": 10, "out": 2, "cache_hit": 0},
        "cost_usd": 0.0001,
        "cost_nusd": 100000,
        "wall_ms": 12,
    }


class LogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "forks" / "S" / "day-01.log.jsonl"

    def test_write_read_round_trip_and_sequence(self) -> None:
        writer = log.LogWriter(self.path, clock=lambda: "2026-11-14T10:00:00.000Z")
        first = writer.write(
            1, "wake", 0, "draw",
            {"scope": "world", "key": "weather:1:high", "u": 0.25,
             "used_for": "test"},
        )
        second = writer.write(
            1, "wake", 1, "state_op",
            {"op": "set", "path": "person.mood.valence", "before": 0.1,
             "after": 0.2, "cause": "beat"},
        )
        self.assertEqual(first["seq"], 0)
        self.assertEqual(second["seq"], 1)
        self.assertEqual(first["wall_time"], "2026-11-14T10:00:00.000Z")
        entries = log.read_log(self.path)
        self.assertEqual(entries, [first, second])
        self.assertEqual([entry["seq"] for entry in entries], [0, 1])
        raw = self.path.read_bytes()
        self.assertTrue(raw.endswith(b"\n"))
        for line in raw.splitlines():
            self.assertEqual(line + b"\n", canon.dumps(json.loads(line)))

    def test_append_continues_sequence(self) -> None:
        first = log.LogWriter(self.path, clock=lambda: "t")
        first.write(1, "wake", 0, "draw",
                    {"scope": "world", "key": "k1", "u": 0.1, "used_for": "x"})
        second = log.LogWriter(self.path, clock=lambda: "t2")
        third = second.write(1, "wake", 1, "fact",
                             {"entity": "e", "attribute": "a",
                              "fact_id": "f", "created": True})
        self.assertEqual(third["seq"], 1)
        self.assertEqual(len(log.read_log(self.path)), 2)

    def test_known_payloads_are_validated(self) -> None:
        writer = log.LogWriter(self.path)
        invalid = [
            ("model_call", {"call_id": "S/01/wake/0/0"}),
            ("draw", {"scope": "world", "key": "k", "u": 1.5, "used_for": "x"}),
            ("draw", {"scope": "world", "key": "k", "u": -0.1, "used_for": "x"}),
            ("state_op", {"op": "set", "path": "x", "before": 1, "after": 2}),
            ("fetch", {"cache_key": "k", "hit": False}),
            ("fact", {"entity": "e"}),
            ("model_call", dict(model_payload(), extra=1)),
        ]
        for kind, payload in invalid:
            with self.subTest(kind=kind, payload=payload):
                with self.assertRaises(log.LogValidationError):
                    writer.write(1, "wake", 0, kind, payload)
        self.assertFalse(self.path.exists())

    def test_valid_payload_shapes(self) -> None:
        writer = log.LogWriter(self.path)
        writer.write(1, "wake", 0, "model_call", model_payload())
        writer.write(1, "routine", 1, "fetch",
                     {"query": "q", "cache_key": "c", "hit": False})
        writer.write(1, "routine", 2, "fact",
                     {"entity": "e", "attribute": "a", "fact_id": "f",
                      "created": "2026-11-11"})
        self.assertEqual(len(log.read_log(self.path)), 3)

    def test_draw_near_one_reads_back(self) -> None:
        # Run c1, E2 day 14: a draw of 0.9999978 was written as 1.0 (4
        # decimals) and the reader refused the log.
        writer = log.LogWriter(self.path)
        writer.write(1, "free", 4, "draw",
                     {"scope": "life:", "key": "k", "u": 0.9999978,
                      "used_for": "recall tie"})
        entries = log.read_log(self.path)
        self.assertEqual(entries[0]["payload"]["u"], 1.0)

    def test_read_missing_log_is_empty(self) -> None:
        self.assertEqual(log.read_log(self.path), [])

    def test_wrong_day_for_existing_log_is_refused(self) -> None:
        writer = log.LogWriter(self.path)
        writer.write(1, "wake", 0, "draw",
                     {"scope": "world", "key": "k", "u": 0.1, "used_for": "x"})
        with self.assertRaises(log.LogValidationError):
            writer.write(2, "wake", 0, "draw",
                         {"scope": "world", "key": "k", "u": 0.1, "used_for": "x"})


class BlobTests(unittest.TestCase):
    def test_round_trip_and_content_addressing(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            obj = {"model": "deepseek-flash", "params": {}, "messages": [
                {"role": "user", "content": "Zażółć"}
            ]}
            sha = blobs.put(run_dir, obj)
            self.assertEqual(sha, canon.canonical_hash(obj))
            path = run_dir / "blobs" / f"{sha}.json"
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_bytes(), canon.dumps(obj))
            self.assertEqual(blobs.get(run_dir, sha), obj)
            self.assertEqual(blobs.put(run_dir, obj), sha)

    def test_tampered_blob_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            sha = blobs.put(run_dir, {"a": 1})
            path = run_dir / "blobs" / f"{sha}.json"
            path.write_bytes(path.read_bytes().replace(b"1", b"2"))
            with self.assertRaises(ValueError):
                blobs.get(run_dir, sha)

    def test_bad_sha_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                blobs.get(Path(temp), "../../escape")


if __name__ == "__main__":
    unittest.main()
