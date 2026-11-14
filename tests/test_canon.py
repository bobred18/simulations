from __future__ import annotations

import json
import math
import unittest

from sim.core import canon


class CanonTests(unittest.TestCase):
    def test_sorted_compact_and_one_final_lf(self) -> None:
        data = canon.dumps({"b": 1, "a": [2, 3]})
        self.assertEqual(data, b'{"a":[2,3],"b":1}\n')
        self.assertTrue(data.endswith(b"\n"))
        self.assertFalse(data.endswith(b"\n\n"))

    def test_float_rounding_is_recursive(self) -> None:
        payload = {
            "outer": 1.23456,
            "nested": [{"x": 0.00006}, 2.99996],
            "integer": 4,
            "boolean": True,
        }
        data = canon.dumps(payload)
        parsed = json.loads(data)
        self.assertEqual(parsed["outer"], 1.2346)
        self.assertEqual(parsed["nested"][0]["x"], 0.0001)
        self.assertEqual(parsed["nested"][1], 3.0)
        self.assertEqual(parsed["integer"], 4)
        self.assertIs(parsed["boolean"], True)
        self.assertEqual(parsed["outer"], round(payload["outer"], 4))

    def test_nan_and_infinity_are_rejected(self) -> None:
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(canon.CanonicalJSONError):
                    canon.dumps({"value": value})
        with self.assertRaises(canon.CanonicalJSONError):
            canon.dumps({"value": [1.0, {"deep": math.nan}]})

    def test_non_ascii_is_kept(self) -> None:
        data = canon.dumps({"word": "Zażółć gęślą jaźń"})
        self.assertIn("Zażółć gęślą jaźń".encode("utf-8"), data)
        self.assertNotIn(b"\\u", data)

    def test_sha_and_hash(self) -> None:
        data = b"abc"
        self.assertEqual(
            canon.sha256_hex(data),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )
        self.assertEqual(
            canon.canonical_hash({"b": 1, "a": 2}),
            canon.sha256_hex(b'{"a":2,"b":1}\n'),
        )

    def test_non_string_key_is_rejected(self) -> None:
        with self.assertRaises(canon.CanonicalJSONError):
            canon.dumps({1: "x"})


if __name__ == "__main__":
    unittest.main()
