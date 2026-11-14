"""d_lex and the divergence fixtures, with hand-worked distances."""

from __future__ import annotations

import math
import unittest

from sim.measure import divergence
from sim.measure.distance import d_lex, distance


# Five journals: each has two unique content words and one shared block.
# Content-word terms per journal: 2 unique unigrams + 2 unique bigrams and
# the 3 shared terms common, ground, "common ground".  Corpus N = 5 and every
# unique term has df = 1, so q = 1 + ln((5+1)/(1+1)) = 1 + ln 3.  The shared
# terms have df = 5, so their idf is 1.  Dot = 3; each norm^2 = 3 + 4q^2.
# cosine = 3 / (3 + 4q^2); d = 1 - cosine.
SHARED_TEXTS = [
    "apple river common ground",
    "brick tunnel common ground",
    "cedar meadow common ground",
    "delta harbour common ground",
    "ember valley common ground",
]
Q = 1 + math.log(3)
TEXT_DISTANCE = 1 - 3 / (3 + 4 * Q * Q)
# q = 2.0986122887, cosine = 3 / 20.616744... = 0.1455131447,
# d = 0.8544868553.


class DLexTests(unittest.TestCase):
    def test_identical_texts_have_zero_distance(self) -> None:
        self.assertEqual(d_lex("red apple", "red apple", ["red apple"]), 0.0)

    def test_texts_with_no_shared_content_word_have_distance_one(self) -> None:
        self.assertEqual(
            d_lex("red apple", "blue engine", ["red apple", "blue engine"]),
            1.0)

    def test_one_small_pair_worked_by_hand(self) -> None:
        # Corpus N=2.  Terms a: red(1), apple(1), "red apple"(1); b:
        # red(1), pear(1), "red pear"(1).  df(red)=2 -> idf 1; df(apple)=
        # df(pear)=df(each bigram)=1 -> q = 1 + ln(3/2) = 1.4054651081.
        # dot = 1 (red only), norm^2 = 1 + 2q^2 on each side.
        # cosine = 1 / (1 + 2q^2) = 0.2019930925; d = 0.7980069075.
        q = 1 + math.log(1.5)
        expected = 1 - 1 / (1 + 2 * q * q)
        self.assertAlmostEqual(
            d_lex("red apple", "red pear", ["red apple", "red pear"]),
            expected, places=12)
        self.assertAlmostEqual(expected, 0.798006907502, places=12)

    def test_town_names_are_masked_as_person_and_place(self) -> None:
        index = {
            "marek": {"kind": "person", "name": "Marek Gawlik",
                      "aliases": ["marek"]},
            "rysiek": {"kind": "person", "name": "Rysiek Kołodziej",
                       "aliases": ["rysiek"]},
            "rynek": {"kind": "place", "name": "Rynek", "aliases": []},
            "park": {"kind": "place", "name": "Park Miejski", "aliases": []},
        }
        first = "Marek came by in the Rynek"
        second = "Rysiek came by in the Park Miejski"
        # Marek and Rysiek both become "person"; Rynek and Park Miejski both
        # become "place", so the two masked texts are identical.
        self.assertEqual(d_lex(first, second, [first, second], index), 0.0)

    def test_distance_dispatch_has_lex_and_hab(self) -> None:
        self.assertEqual(distance("lex", "red apple", "red apple",
                                  corpus=["red apple"]), 0.0)
        recent = [{"counts": {"apple": 1}}]
        self.assertEqual(distance("hab", "apple", recent=recent), 0.0)
        self.assertEqual(distance("hab", "diesel", recent=recent), 1.0)
        with self.assertRaises(ValueError):
            distance("embedding", "a", "b")


class DivergenceFixtureTests(unittest.TestCase):
    def test_pairwise_distances_are_all_the_same_by_hand(self) -> None:
        self.assertAlmostEqual(TEXT_DISTANCE, 0.854486855274, places=12)
        rows = divergence.pairwise(SHARED_TEXTS, SHARED_TEXTS)
        self.assertEqual(len(rows), 10)  # C(5, 2)
        for row in rows:
            self.assertAlmostEqual(row["d"], TEXT_DISTANCE, places=12)
        self.assertAlmostEqual(divergence.pairwise_mean(
            SHARED_TEXTS, SHARED_TEXTS), TEXT_DISTANCE, places=12)

    def test_curve_starts_at_day_eight(self) -> None:
        journals = {7: SHARED_TEXTS, 8: SHARED_TEXTS}
        curve = divergence.curve(journals, SHARED_TEXTS)
        self.assertEqual([row["day"] for row in curve], [8])
        self.assertEqual(curve[0]["n"], 5)
        self.assertAlmostEqual(curve[0]["d"], TEXT_DISTANCE, places=12)

    def test_floor_is_the_twin_pair_distance(self) -> None:
        got = divergence.floor_mean([SHARED_TEXTS[0]], [SHARED_TEXTS[1]],
                                    SHARED_TEXTS)
        self.assertAlmostEqual(got, TEXT_DISTANCE, places=12)
        self.assertIsNone(divergence.floor_mean([], [], SHARED_TEXTS))

    def test_attractor_distance_to_identical_diaries_is_zero(self) -> None:
        rows = divergence.attractor_distance([SHARED_TEXTS[0]],
                                             [SHARED_TEXTS[0]])
        self.assertAlmostEqual(rows[0]["d"], 0.0, places=12)

    def test_same_stimulus_pairwise_and_against_reference(self) -> None:
        replies = ["apple", "banana"]
        result = divergence.same_stimulus(
            replies, "zebra", [*replies, "zebra"])
        self.assertEqual(len(result["pairwise"]), 1)
        self.assertAlmostEqual(result["pairwise_mean"], 1.0, places=12)
        self.assertEqual(result["against_reference"], [1.0, 1.0])
        self.assertAlmostEqual(result["against_reference_mean"], 1.0,
                               places=12)


if __name__ == "__main__":
    unittest.main()
