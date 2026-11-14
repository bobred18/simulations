from __future__ import annotations

import copy
import shutil
import tempfile
import unittest
from pathlib import Path

from sim.cli.new_run import create_run
from sim.world.deck import DeckError, validate_card
from sim.world.world import World
from tests.support import FIXTURES, make_world_run


class DeckValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = create_run(Path(cls.temp.name), "5eed0100", 1.0,
                              run_id="deckvalid")
        cls.world = World.load(cls.root)
        cls.card = copy.deepcopy(cls.world.deck_by_id["fx_roadworks"])

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def errors(self, card):
        return validate_card(card, self.world)

    def test_all_1043_loaded_cards_are_valid(self) -> None:
        self.assertEqual(len(self.world.deck), 1043)
        self.assertEqual(self.errors(self.card), [])

    def test_missing_effect_is_an_i7_error(self) -> None:
        card = copy.deepcopy(self.card)
        card["effects"] = []
        card["options"] = None
        self.assertTrue(any("I7" in error for error in self.errors(card)))

    def test_options_need_exactly_one_default(self) -> None:
        card = copy.deepcopy(self.world.deck_by_id["p1"])
        card["options"][0]["default"] = False
        card["options"][1]["default"] = False
        self.assertTrue(any("exactly one default" in error
                            for error in self.errors(card)))

    def test_needs_parse_at_load(self) -> None:
        card = copy.deepcopy(self.card)
        card["needs"] = ["nonsense:thing"]
        self.assertTrue(any("unknown needs form" in error
                            for error in self.errors(card)))

    def test_unknown_person_is_rejected(self) -> None:
        card = copy.deepcopy(self.card)
        card["people"] = ["nobody_at_all"]
        self.assertTrue(any("unknown person" in error
                            for error in self.errors(card)))

    def test_feeling_word_in_text_is_rejected(self) -> None:
        card = copy.deepcopy(self.card)
        words = card["text"].split()
        words[0] = "anger"
        card["text"] = " ".join(words)
        self.assertTrue(any("I14" in error for error in self.errors(card)))

    def test_unknown_effect_and_constraint_are_rejected(self) -> None:
        card = copy.deepcopy(self.card)
        card["effects"] = [{"bogus": {}}]
        card["options"] = None
        self.assertTrue(any("unknown effect form" in error
                            for error in self.errors(card)))
        card = copy.deepcopy(self.card)
        card["effects"][0]["consequence"]["constraint"] = "not_in_the_table"
        self.assertTrue(any("unknown constraint" in error
                            for error in self.errors(card)))

    def test_duplicate_id_is_a_deck_error(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name), run_id="dupe")
            shutil.copyfile(FIXTURES / "deck_b2.jsonl",
                            root / "world" / "cards_people.jsonl")
            with self.assertRaises(DeckError):
                World.load(root)


if __name__ == "__main__":
    unittest.main()
