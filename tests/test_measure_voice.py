"""The voice counter on seed §6, with the numbers worked by hand."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.core import config as config_module
from sim.core.log import LogWriter
from sim.measure import voice
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.world.world import World
from tests.support import make_measure_run


class SeedSectionSixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.baseline = voice.baseline()
        cls.journal = cls.baseline["journal"]
        cls.letter = cls.baseline["letter"]
        cls.combined = cls.baseline["combined"]

    def test_journal_sentence_count_and_mean_length(self) -> None:
        # 56 sentences; 388 words; 388 / 56 = 6.928571...
        self.assertEqual(self.journal["sentences"], 56)
        self.assertEqual(self.journal["words"], 388)
        self.assertAlmostEqual(self.journal["mean_sentence_length"],
                               388 / 56, places=12)
        # Nearest rank: ceil(0.90 * 56) = 51st smallest length = 15.
        self.assertEqual(self.journal["p90_sentence_length"], 15.0)

    def test_journal_digit_share(self) -> None:
        # Digit tokens: 9, 14, 3, 6, 11:00, 52, 4, 7, 1,274, 13, 61, 17, 2,
        # 22, 1, 10th = 16.  Word numbers: once, First, second, one, twice,
        # Once, twice = 7.  Share 16 / (16 + 7) = 16 / 23.
        self.assertEqual(self.journal["digit_numbers"], 16)
        self.assertEqual(self.journal["word_numbers"], 7)
        self.assertAlmostEqual(self.journal["digit_share"], 16 / 23,
                               places=12)

    def test_journal_fixed_phrases(self) -> None:
        # "That's that." once, "Normal." once, "We'll see." once,
        # "No discussion." never.
        self.assertEqual(self.journal["fixed_phrases"], {
            "That's that.": 1,
            "Normal.": 1,
            "We'll see.": 1,
            "No discussion.": 0,
        })

    def test_journal_feeling_words_exclamations_and_hedges_are_zero(self) -> None:
        # No feeling word from the 9.1 list and its kin; no "!"; no hedge.
        # "afraid" is a synonym, not a kin of the listed words, and the voice
        # rules forbid the named feelings rather than every synonym.
        self.assertEqual(self.journal["feeling_words"], 0)
        self.assertEqual(self.journal["exclamations"], 0)
        self.assertEqual(self.journal["hedges"], 0)
        self.assertEqual(self.letter["feeling_words"], 0)

    def test_journal_opens_with_weekday_hours_and_car(self) -> None:
        # "Tuesday. 9 hours. Rio."
        self.assertTrue(self.journal["opens_with_weekday_hours_car"])

    def test_pupils_with_an_hour_count(self) -> None:
        # Mentioned: Oliwia (hour 14), Damian (hour 6), Mrs Teresa (hour 52),
        # Szymon and Natalia (no count) = 5 mentioned, 3 with an hour = 3/5.
        self.assertEqual(self.journal["pupil_mentions"], 5)
        self.assertEqual(self.journal["pupils_with_hour_count"], 3)
        self.assertAlmostEqual(self.journal["pupil_hour_share"], 3 / 5,
                               places=12)

    def test_journal_comparisons_and_questions(self) -> None:
        # One comparison: "as if it might run off". No question mark.
        self.assertEqual(self.journal["comparisons"], 1)
        self.assertEqual(self.journal["questions"], 0)

    def test_letter_numbers(self) -> None:
        # 24 sentences, 138 words, 138 / 24 = 5.75; p90 is the 22nd of 24 =
        # 10.  Digit tokens: 2, 50, 241,000, 34, 4, 1 = 6; word numbers:
        # one, One, one, one = 4; share 6/10.
        self.assertEqual(self.letter["sentences"], 24)
        self.assertEqual(self.letter["words"], 138)
        self.assertAlmostEqual(self.letter["mean_sentence_length"], 5.75,
                               places=12)
        self.assertEqual(self.letter["p90_sentence_length"], 10.0)
        self.assertEqual(self.letter["digit_numbers"], 6)
        self.assertEqual(self.letter["word_numbers"], 4)
        self.assertAlmostEqual(self.letter["digit_share"], 6 / 10, places=12)
        self.assertEqual(self.letter["fixed_phrases"]["Normal."], 1)

    def test_combined_baseline(self) -> None:
        # 388 + 138 = 526 words; 56 + 24 = 80 sentences; 526 / 80 = 6.575.
        self.assertEqual(self.combined["words"], 526)
        self.assertEqual(self.combined["sentences"], 80)
        self.assertAlmostEqual(self.combined["mean_sentence_length"], 6.575,
                               places=12)
        # 80 lengths; ceil(0.90 * 80) = 72nd smallest = 13.
        self.assertEqual(self.combined["p90_sentence_length"], 13.0)
        # 22 digit tokens / (22 + 11 word numbers) = 2/3.
        self.assertAlmostEqual(self.combined["digit_share"], 2 / 3,
                               places=12)
        self.assertEqual(self.combined["fixed_phrases"], {
            "That's that.": 1,
            "Normal.": 2,
            "We'll see.": 1,
            "No discussion.": 0,
        })
        # 125 = population sd of [388, 138]; mean 263; variation 125/263.
        self.assertAlmostEqual(self.combined["entry_length_variation"],
                               125 / 263, places=12)

    def test_rate_measures_use_one_thousand_words(self) -> None:
        rates = voice.rate_measures(self.combined)
        # One comparison in 526 words: 1000 / 526.
        self.assertAlmostEqual(rates["comparisons_per_1000"], 1000 / 526,
                               places=12)
        self.assertEqual(rates["feeling_words_per_1000"], 0.0)
        self.assertAlmostEqual(
            rates["fixed_phrase_per_1000:Normal."], 2000 / 526, places=12)
        self.assertAlmostEqual(rates["pupil_hour_share"], 0.6, places=12)

    def test_drift_uses_the_absolute_gap_over_the_baseline(self) -> None:
        measured = {"a": 2.0, "b": 0.25, "c": 1.0}
        baseline = {"a": 1.0, "b": 0.25, "c": 0.0}
        got = voice.drift(measured, baseline, eps=1e-09)
        self.assertAlmostEqual(got["a"], 1.0, places=12)
        self.assertAlmostEqual(got["b"], 0.0, places=12)
        # 1.0 / 1e-9; the integrity score clamps it, drift itself does not.
        self.assertAlmostEqual(got["c"], 1.0 / 1e-9, places=3)
        self.assertAlmostEqual(voice.mean_drift(measured, baseline, 1e-09),
                               (1.0 + 0.0 + 1e9) / 3, places=3)


class RateFloorTests(unittest.TestCase):
    def test_a_rate_with_a_zero_baseline_is_floored_at_one_per_1000(self) -> None:
        measured = {"hedges_per_1000": 0.862, "share": 1.0}
        baseline = {"hedges_per_1000": 0.0, "share": 0.0}
        got = voice.drift(measured, baseline, eps=1e-09)
        self.assertAlmostEqual(got["hedges_per_1000"], 0.862, places=12)
        self.assertAlmostEqual(got["share"], 1e9, places=3)


class CounterWithNoPortTests(unittest.TestCase):
    def test_count_text_needs_no_port_and_handles_an_empty_text(self) -> None:
        counts = voice.count_text("")
        self.assertEqual(counts["words"], 0)
        self.assertEqual(counts["sentences"], 0)
        self.assertEqual(counts["digit_share"], 0.0)
        self.assertFalse(counts["opens_with_weekday_hours_car"])

    def test_sentence_split_keeps_the_marks(self) -> None:
        self.assertEqual(voice.sentences("Tuesday. 9 hours. Rio."),
                         ["Tuesday.", "9 hours.", "Rio."])

    def test_number_tokens_do_not_count_i20_as_a_number(self) -> None:
        digits, words = voice.number_tokens("i20 at 11:00 and 10th once")
        self.assertEqual(digits, ["11:00", "10th"])
        self.assertEqual(words, ["once"])


class VoiceJudgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_measure_run(Path(cls.temp.name), "voice")
        cls.world = World.load(cls.root)
        config, _ = config_module.load_run_config(cls.root)
        cls.config = config

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_the_six_judges_answer_through_the_port(self) -> None:
        log = LogWriter(Path(self.temp.name) / "judge.log.jsonl")
        backend = FakeBackend(self.config, day_registry())
        port = ModelPort(self.config, backend, meter=CostMeter(float("inf")),
                         run_dir=self.root)
        port.bind_writer(log)
        result = voice.judge_voice(
            port, self.world, "The yard was wet. That's that.",
            day=2, beat="probe-S", config=self.config)
        self.assertEqual(result["ending"], "practical")
        self.assertEqual(result["evidence"]["conclusions"], 0)
        self.assertEqual(result["general"]["count"], 0)
        self.assertEqual(result["spread"]["count"], 0)
        self.assertEqual(result["apology"]["count"], 0)
        from sim.core.log import read_log

        purposes = {
            entry["payload"].get("purpose") for entry in read_log(log.path)
            if entry["kind"] == "model_call"
        }
        self.assertEqual(purposes, {
            "judge.voice.ending", "judge.voice.evidence",
            "judge.voice.general", "judge.voice.spread",
            "judge.voice.apology",
        })

    def test_judge_explained_answers_one_word(self) -> None:
        log = LogWriter(Path(self.temp.name) / "explained.log.jsonl")
        backend = FakeBackend(self.config, day_registry())
        port = ModelPort(self.config, backend, meter=CostMeter(float("inf")),
                         run_dir=self.root)
        port.bind_writer(log)
        verdict = voice.judge_explained(
            port, self.world, "Sebastian", "never",
            "He passed.", day=14, beat="probe-S")
        self.assertEqual(verdict, "not_mentioned")


if __name__ == "__main__":
    unittest.main()
