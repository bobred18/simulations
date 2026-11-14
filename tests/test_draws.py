from __future__ import annotations

import random
import unittest

from sim.core.draws import DrawScopeError, choose, draw, shuffle


class DrawFormulaTests(unittest.TestCase):
    def test_formula_literal(self) -> None:
        # Computed once by hand with hashlib, then frozen here:
        #   sha256(b"5eed0001|world|weather:1:high").digest()[:8]
        #   = 9f49... (big-endian) / 2**64 = 0.6222139709855806
        self.assertEqual(
            draw("5eed0001", "world", "weather:1:high"),
            0.6222139709855806,
        )

    def test_scope_validation(self) -> None:
        for scope in ("", "world:", "life", "World", "life", "moon"):
            with self.subTest(scope=scope):
                with self.assertRaises(DrawScopeError):
                    draw("abc", scope, "k")
        self.assertGreaterEqual(draw("abc", "life:", "k"), 0.0)
        self.assertLess(draw("abc", "life:", "k"), 1.0)
        self.assertNotEqual(
            draw("abc", "world", "k"),
            draw("abc", "life:", "k"),
        )

    def test_scopes_are_strings_and_keys_are_strings(self) -> None:
        with self.assertRaises(TypeError):
            draw(1, "world", "k")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            draw("s", "world", 1)  # type: ignore[arg-type]


class I8Tests(unittest.TestCase):
    def test_order_does_not_matter_for_200_draws(self) -> None:
        keys = [f"weather:9:thing:{index}" for index in range(200)]
        expected = {key: draw("5eed0001", "world", key) for key in keys}
        shuffled = list(keys)
        random.Random(20261114).shuffle(shuffled)
        got = {key: draw("5eed0001", "world", key) for key in shuffled}
        self.assertEqual(got, expected)

    def test_a_new_key_moves_no_old_draw(self) -> None:
        keys = [f"weather:9:old:{index}" for index in range(50)]
        before = {key: draw("5eed0001", "world", key) for key in keys}
        draw("5eed0001", "world", "weather:9:a-brand-new-question")
        after = {key: draw("5eed0001", "world", key) for key in keys}
        self.assertEqual(after, before)

    def test_choose_is_stable_and_uses_inverse_cumulative(self) -> None:
        first = {"b": 1.0, "a": 1.0}
        second = {"a": 1.0, "b": 1.0}
        for u in (0.0, 0.25, 0.499999, 0.5, 0.75, 0.999999):
            with self.subTest(u=u):
                self.assertEqual(choose(first, u), choose(second, u))
        self.assertEqual(choose({"a": 1.0, "b": 1.0}, 0.0), "a")
        self.assertEqual(choose({"a": 1.0, "b": 1.0}, 0.499999), "a")
        self.assertEqual(choose({"a": 1.0, "b": 1.0}, 0.5), "b")
        self.assertEqual(choose({"a": 2.0, "b": 1.0}, 0.66), "a")
        self.assertEqual(choose({"a": 2.0, "b": 1.0}, 0.67), "b")
        self.assertEqual(choose({"a": 0.0, "b": 1.0}, 0.0), "b")

    def test_choose_rejects_bad_input(self) -> None:
        with self.assertRaises(ValueError):
            choose({}, 0.5)
        with self.assertRaises(ValueError):
            choose({"a": 0.0}, 0.5)
        with self.assertRaises(ValueError):
            choose({"a": -1.0, "b": 1.0}, 0.5)
        with self.assertRaises(ValueError):
            choose({"a": 1.0}, 1.0)
        with self.assertRaises(TypeError):
            choose({"a": 1.0}, True)  # type: ignore[arg-type]

    def test_shuffle_is_stable_and_uses_the_key(self) -> None:
        first = shuffle(["a", "b", "c", "d"], "5eed0001", "life:", "weather:9")
        second = shuffle(["d", "b", "a", "c"], "5eed0001", "life:", "weather:9")
        self.assertEqual(first, second)
        self.assertEqual(sorted(first), ["a", "b", "c", "d"])
        # The two hand-computed draws for weather:9:a and weather:9:b are
        # 0.7133... and 0.7106..., so b must precede a for this key.
        self.assertEqual(
            shuffle(["a", "b"], "5eed0001", "world", "weather:9"),
            ["b", "a"],
        )
        self.assertNotEqual(
            first,
            shuffle(["a", "b", "c", "d"], "5eed0001", "life:", "another:key"),
        )

    def test_shuffle_rejects_duplicates_and_bad_scope(self) -> None:
        with self.assertRaises(ValueError):
            shuffle(["a", "a"], "s", "world", "k")
        with self.assertRaises(DrawScopeError):
            shuffle(["a"], "s", "bad", "k")


if __name__ == "__main__":
    unittest.main()
