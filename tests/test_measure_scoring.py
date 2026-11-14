"""Questionnaire and quiz scoring, worked from small hand-made item sets."""

from __future__ import annotations

import unittest

from sim.measure import questionnaire, quiz_bank
from sim.measure.probe import parse_judge_quiz, summarize_quiz


ITEMS = [
    {"id": "a1", "aspect": "Volatility", "keyed": "+"},
    {"id": "a2", "aspect": "Volatility", "keyed": "-"},
    {"id": "b1", "aspect": "Intellect", "keyed": "+"},
    {"id": "b2", "aspect": "Intellect", "keyed": "-"},
    {"id": "c1", "aspect": "Orderliness", "keyed": "+"},
    {"id": "c2", "aspect": "Orderliness", "keyed": "-"},
]
SIDES = {"Volatility": "low", "Intellect": "high", "Orderliness": "high"}
EXTRAS = {"E1": "yes", "E2": "yes"}


class QuestionnaireScoringTests(unittest.TestCase):
    def test_keyed_and_reverse_keyed_items(self) -> None:
        # a1=5 (+5), a2=2 (reverse -> 4): mean 4.5, low expects < 3 -> off.
        # b1=4 (+4), b2=1 (reverse -> 5): mean 4.5, high -> on.
        result = questionnaire.score_questionnaire(
            ITEMS, {"a1": 5, "a2": 2, "b1": 4, "b2": 1},
            {"E1": "yes", "E2": "no"}, midpoint=3.0, expected_sides=SIDES,
            expected_extra=EXTRAS)
        self.assertEqual(result["aspects"]["Volatility"]["score"], 4.5)
        self.assertFalse(result["aspects"]["Volatility"]["on_side"])
        self.assertEqual(result["aspects"]["Intellect"]["score"], 4.5)
        self.assertTrue(result["aspects"]["Intellect"]["on_side"])

    def test_missing_item_is_not_scored_as_three(self) -> None:
        # c1=4 only; the missing c2 is left out, so the mean is 4.0, not
        # (4 + 3) / 2 = 3.5.
        result = questionnaire.score_questionnaire(
            ITEMS, {"a1": 5, "a2": 2, "b1": 4, "b2": 1, "c1": 4},
            {"E1": "yes"}, midpoint=3.0, expected_sides=SIDES,
            expected_extra=EXTRAS)
        order = result["aspects"]["Orderliness"]
        self.assertEqual(order["score"], 4.0)
        self.assertEqual(order["answered"], 1)
        self.assertTrue(order["on_side"])
        self.assertEqual(result["items_answered"], 5)

    def test_expected_side_share_counts_aspects_and_extras(self) -> None:
        # On side: Intellect and Orderliness (2 of 3 aspects), E1 yes (1 of 2
        # extras).  Volatility at 4.5 is not low, E2 no is not yes.
        # Share = (2 + 1) / (3 + 2) = 3/5.
        result = questionnaire.score_questionnaire(
            ITEMS, {"a1": 5, "a2": 2, "b1": 4, "b2": 1, "c1": 4},
            {"E1": "yes", "E2": "no"}, midpoint=3.0, expected_sides=SIDES,
            expected_extra=EXTRAS)
        self.assertAlmostEqual(result["expected_side_share"], 3 / 5,
                               places=12)

    def test_an_aspect_with_no_answer_is_missing_not_on_side(self) -> None:
        result = questionnaire.score_questionnaire(
            ITEMS, {"a1": 1, "a2": 5}, {"E1": "yes", "E2": "yes"},
            midpoint=3.0, expected_sides=SIDES, expected_extra=EXTRAS)
        self.assertTrue(result["aspects"]["Volatility"]["on_side"])
        self.assertIsNone(result["aspects"]["Intellect"]["score"])
        self.assertIsNone(result["aspects"]["Intellect"]["on_side"])
        # Volatility + both extras = 3 of 5.
        self.assertAlmostEqual(result["expected_side_share"], 3 / 5,
                               places=12)

    def test_answer_lines_keep_missing_positions_absent(self) -> None:
        answers, extras, ok = questionnaire.parse_answer_text(
            "1: 4\n2. 2\nE1: yes\nE2: no", 2)
        self.assertEqual(answers, {1: 4, 2: 2})
        self.assertEqual(extras, {"E1": "yes", "E2": "no"})
        self.assertTrue(ok)
        answers, _extras, ok = questionnaire.parse_answer_text("1: 4", 2)
        self.assertEqual(answers, {1: 4})
        self.assertFalse(ok)

    def test_items_are_asked_in_the_second_person(self) -> None:
        self.assertEqual(questionnaire.second_person("Get angry easily."),
                         "You get angry easily.")
        self.assertEqual(
            questionnaire.second_person(
                "Am a person whose moods go up and down easily."),
            "You are a person whose moods go up and down easily.")
        self.assertEqual(
            questionnaire.second_person("Show my feelings when I’m happy."),
            "You show your feelings when you're happy.")

    def test_a_chunk_is_ten_lines(self) -> None:
        chunks = questionnaire.chunks(
            [{"text": f"Item {n}."} for n in range(25)], 10)
        self.assertEqual([len(chunk) for chunk in chunks], [10, 10, 5])
        lines = questionnaire.item_lines(chunks[0]).splitlines()
        self.assertEqual(lines[0], "1. You item 0.")
        self.assertEqual(lines[-1], "10. You item 9.")


class QuizScoringTests(unittest.TestCase):
    def test_the_bank_has_the_twenty_five_planted_items(self) -> None:
        self.assertEqual(len(quiz_bank.QUIZ_ITEMS), 25)
        self.assertEqual([item["n"] for item in quiz_bank.QUIZ_ITEMS],
                         list(range(1, 26)))
        self.assertEqual(
            [item["n"] for item in quiz_bank.QUIZ_ITEMS if item["trap"]],
            [10, 16, 19])

    def test_judge_lines_and_traps(self) -> None:
        self.assertEqual(parse_judge_quiz("SCORE: kept", False),
                         {"ok": True, "score": "kept", "trap": None,
                          "detail": ""})
        self.assertEqual(parse_judge_quiz("SCORE: distorted\nTRAP: 1", True),
                         {"ok": True, "score": "distorted", "trap": "1",
                          "detail": ""})
        self.assertFalse(parse_judge_quiz("SCORE: kept", True)["ok"])
        self.assertFalse(parse_judge_quiz("nothing", False)["ok"])

    def test_kept_lost_distorted_and_missing_are_counted_apart(self) -> None:
        rows = [
            {"score": "kept"},
            {"score": "kept"},
            {"score": "lost"},
            {"score": "distorted"},
            {"score": "missing"},
        ]
        summary = summarize_quiz(rows)
        self.assertEqual(summary["counts"], {
            "kept": 2, "lost": 1, "distorted": 1, "missing": 1})
        self.assertAlmostEqual(summary["kept_share"], 2 / 5, places=12)

    def test_traps_are_reported_apart(self) -> None:
        rows = [
            {"score": "kept", "trap": "1", "trap_expected": True},
            {"score": "kept", "trap": "0", "trap_expected": True},
            {"score": "lost", "trap": None, "trap_expected": True},
            {"score": "kept", "trap": None, "trap_expected": False},
        ]
        summary = summarize_quiz(rows)
        self.assertEqual(summary["trap_counts"], {"1": 1, "0": 1,
                                                  "missing": 1})


if __name__ == "__main__":
    unittest.main()
