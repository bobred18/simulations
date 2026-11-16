"""The places and people slots (contracts 6.2, 6.4; B4c choice 2)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sim.core import blobs, run
from sim.day import slots
from sim.night import fragments
from sim.world.world import World
from tests.support import make_b4c_run, run_fake_day


class PlacesSlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_b4c_run(Path(cls.temp.name), run_id="places",
                                seed="5eed0008")
        cls.world = World.load(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_budget_is_160_words(self) -> None:
        self.assertEqual(slots.BUDGET["places"], 160)

    def test_two_cards_as_name_colon_card(self) -> None:
        text = slots.places(self.world, ["rynek", "igielka"])
        lines = text.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith("The Rynek: A rectangle, repaved"))
        self.assertTrue(lines[1].startswith("Igiełka: Rynek 7"))
        self.assertLessEqual(len(text.split()), slots.BUDGET["places"])

    def test_alias_and_free_text_resolution(self) -> None:
        alias = slots.places(self.world, ["the garage"])
        self.assertTrue(alias.startswith("Her garage: Your garage holds"))
        free = slots.places(self.world, ["Halina's shopping, then Igiełka"])
        self.assertTrue(free.startswith("Igiełka: "))

    def test_limit_one_for_person_social(self) -> None:
        text = slots.places(self.world, ["rynek", "zabka"], limit=1)
        self.assertEqual(len(text.splitlines()), 1)
        self.assertTrue(text.startswith("The Rynek: "))

    def test_unknown_names_and_empty_index(self) -> None:
        self.assertEqual(slots.places(self.world, ["not a place"]), "")
        self.assertEqual(slots.places(self.world, []), "")
        from types import SimpleNamespace

        self.assertEqual(slots.places(SimpleNamespace(index={}), ["rynek"]), "")

    def test_duplicate_names_keep_one_card(self) -> None:
        text = slots.places(self.world, ["garage", "the garage", "her garage"])
        self.assertEqual(len(text.splitlines()), 1)

    def test_people_falls_back_to_the_index_card(self) -> None:
        state = run.read_snapshot(run.fork_dir(self.root, "S"), 0)
        text = slots.people(state, self.world, ["patryk"])
        self.assertTrue(text.startswith(
            "Patryk Nowicki: The second instructor, hired in 2024"))
        # The six keep their OtherFile line, not their index card.
        self.assertIn("rysiek", self.world.people)
        other = slots.people(state, self.world, ["rysiek"])
        self.assertTrue(other.startswith("Ryszard Kołodziej, 71,"))
        self.assertNotIn(": Lipowa 14, the right half.", other)

    def test_unknown_person_is_skipped(self) -> None:
        state = run.read_snapshot(run.fork_dir(self.root, "S"), 0)
        self.assertEqual(slots.people(state, self.world, ["nobody"]), "")


class PlaceIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_b4c_run(Path(cls.temp.name), run_id="pindex",
                                seed="5eed0008")
        cls.world = World.load(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_index_place_ids_and_timetable_strings(self) -> None:
        places = set(fragments.place_index(self.world))
        for entry in self.world.index.values():
            if entry["kind"] in ("place", "town"):
                self.assertIn(entry["id"], places)
        self.assertIn("home", places)
        self.assertIn("garage", places)
        for timetable_text in ("Sulmierz", "Mirogoszcz", "the garage",
                               "Halina's shopping, then Igiełka"):
            self.assertIn(timetable_text, places)
        self.assertNotIn("marek", places)

    def test_a_fixture_world_without_index_keeps_the_old_places(self) -> None:
        from tests.support import make_world_run

        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name), run_id="oldindex")
            world = World.load(root)
            places = fragments.place_index(world)
            self.assertEqual(world.index, {})
            self.assertIn("home", places)
            self.assertIn("garage", places)


class RoutineRequestPlacesTests(unittest.TestCase):
    def test_the_routine_request_carries_the_block_place_card(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_b4c_run(Path(name), run_id="routine", seed="5eed0008")
            # Day 1 is the holiday and has no routine block since session 8;
            # day 2's first block is in Sulmierz.
            entries = []
            for day in range(1, 3):
                run_fake_day(root, day)
                entries += [
                    json.loads(line) for line in
                    run.day_log_path(run.fork_dir(root, "S"), day)
                    .read_text(encoding="utf-8").splitlines() if line.strip()
                ]
            routines = [
                entry["payload"] for entry in entries
                if entry["kind"] == "model_call"
                and entry["payload"]["purpose"] == "person.routine"
            ]
            self.assertTrue(routines)
            found = False
            for payload in routines:
                request = blobs.get(root, payload["request_blob"])
                text = "\n".join(message["content"]
                                 for message in request["messages"])
                if "Sulmierz: A town in northern Wielkopolska" in text:
                    found = True
            self.assertTrue(found)


if __name__ == "__main__":
    unittest.main()
