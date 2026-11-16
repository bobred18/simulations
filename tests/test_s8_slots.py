"""Session 8: the slot contents prompts.md session 7 describes."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from sim.day import parse, slots
from sim.night import others
from sim.world import select
from sim.world.plan import plan_day
from sim.world.world import World
from tests.support import make_world_run


class BlockSplitterTests(unittest.TestCase):
    def test_notes_on_its_own_line_and_after_the_marker(self) -> None:
        split = parse.split_blocks("Prose one.\nNOTES: the belt\nsecond line\n\nProse two.")
        self.assertEqual(split["notes"], "the belt\nsecond line")
        self.assertEqual(split["prose"], "Prose one.\n\nProse two.")

    def test_write_without_colon(self) -> None:
        split = parse.split_blocks("Prose.\nWRITE overlock.md\nTried the looper.\n\nMore prose.")
        self.assertEqual(split["writes"], {"overlock.md": "Tried the looper."})
        self.assertEqual(split["prose"], "Prose.\n\nMore prose.")
        self.assertEqual(split["bad_writes"], [])

    def test_write_with_colon_and_block_in_the_middle(self) -> None:
        split = parse.split_blocks("Start.\nWRITE notebook-hours.md:\n9 hours\n\nEnd.")
        self.assertEqual(split["writes"], {"notebook-hours.md": "9 hours"})
        self.assertEqual(split["prose"], "Start.\n\nEnd.")

    def test_several_notes_blocks_join_with_a_newline(self) -> None:
        split = parse.split_blocks("NOTES: a\n\nText.\nNOTES: b")
        self.assertEqual(split["notes"], "a\nb")
        self.assertEqual(split["prose"], "Text.")

    def test_free_keeps_prose_after_a_leading_notes_block(self) -> None:
        result = parse.parse_free(
            "NOTES: new needles, 15\n\nI look at it again.\nACTION: notes", ["notes", "bed"])
        self.assertTrue(result.ok)
        self.assertEqual(result.fields["notes"], "new needles, 15")
        self.assertEqual(result.fields["prose"], "I look at it again.")


class SlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name))
        cls.world = World.load(cls.root)
        from sim.core import run

        cls.state = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_first_lesson_line_and_pronoun(self) -> None:
        state = copy.deepcopy(self.state)
        state["pupils"]["oliwia"]["hours"] = 0
        block = {"time": "09:00", "place": "Sulmierz",
                 "pupils": [{"id": "oliwia", "time": "09:00"}]}
        text = slots.pupils(state, self.world, block, 2)
        self.assertIn("9:00 Oliwia (first lesson).", text)
        self.assertIn("No line on her in the notebook yet.", text)

    def test_verdict_line_uses_the_pronoun(self) -> None:
        state = copy.deepcopy(self.state)
        state["person"]["pupil_notebook"] = [
            {"pupil_id": "damian", "day": 1, "verdict": "second", "exams": []}]
        block = {"time": "09:00", "place": "Sulmierz",
                 "pupils": [{"id": "damian", "time": "09:00"}]}
        text = slots.pupils(state, self.world, block, 2)
        self.assertIn("Your line on him: second.", text)

    def test_exam_at_the_word_and_without_you(self) -> None:
        state = copy.deepcopy(self.state)
        record = {"pupil_id": "szymon", "date": "2026-11-12", "time": "10:00",
                  "result": "pass"}
        at_word = {"time": "10:00", "place": "Mirogoszcz", "pupils": [],
                   "exams": [record]}
        text = slots.pupils(state, self.world, at_word, 2)
        self.assertIn("the practical exam. He drives the centre's car", text)
        self.assertIn("comes back across the car park with the sheet of paper: passed.", text)
        elsewhere = {"time": "10:00", "place": "Sulmierz", "pupils": [],
                     "exams": [dict(record, result="fail")]}
        text = slots.pupils(state, self.world, elsewhere, 2)
        self.assertIn("without you. He rings afterwards: failed.", text)

    def test_empty_stretch_lines(self) -> None:
        plan = {"date": "2026-11-12", "kind": "lesson_day", "routine": [
            {"time": "13:00", "pupils": []}, {"time": "17:00", "pupils": []}]}
        block = {"time": "13:00", "pupils": [], "left": [
            {"pupil_id": "szymon", "time": "13:00", "why": "passed", "exam_time": "09:20"},
            {"pupil_id": "natalia", "time": "13:00", "why": "passed", "exam_time": "09:20"}]}
        text = slots.pupils(self.state, self.world, block, 2, plan=plan)
        self.assertEqual(
            text, "Nobody is in the car from 13:00 to 17:00: Szymon and Natalia "
                  "passed this morning and their hours are off the page.")
        block = {"time": "13:00", "pupils": [], "left": [
            {"pupil_id": "teresa", "time": "13:00", "why": "cancelled"}]}
        text = slots.pupils(self.state, self.world, block, 2, plan=plan)
        self.assertIn("Teresa cancelled.", text)
        text = slots.pupils(self.state, self.world, {"time": "13:00", "pupils": []},
                            2, plan=plan)
        self.assertIn("nothing is booked for this stretch", text)
        off = {"date": "2026-11-15", "kind": "sunday", "routine": []}
        text = slots.pupils(self.state, self.world, {"time": "09:00", "pupils": []},
                            5, plan=off)
        self.assertEqual(text, "No lessons today. The car stays where it is.")

    def test_an_empty_block_gets_no_beat(self) -> None:
        from sim.world import plan as plan_module

        left = [{"pupil_id": "szymon", "time": "13:00", "why": "passed",
                 "exam_time": "09:20"}]
        plan = {"routine": [
            {"time": "07:00", "pupils": [{"id": "oliwia", "time": "07:00"}], "cards": []},
            {"time": "13:00", "place": "Mirogoszcz", "pupils": [], "cards": [],
             "left": left},
            {"time": "15:00", "pupils": [], "cards": ["r_card"]},
        ]}
        plan_module._drop_empty_blocks(plan)
        self.assertEqual([block["time"] for block in plan["routine"]], ["07:00", "15:00"])
        self.assertEqual(plan["freed"], [{"time": "13:00", "place": "Mirogoszcz",
                                          "left": left, "cancellations": []}])
        alone = {"routine": [{"time": "07:00", "pupils": [], "cards": [], "left": left}]}
        plan_module._drop_empty_blocks(alone)
        self.assertEqual(len(alone["routine"]), 1)
        self.assertNotIn("freed", alone)

    def test_a_dropped_stretch_is_told_in_the_block_before_it(self) -> None:
        block = {"time": "07:00", "place": "Sulmierz",
                 "pupils": [{"id": "oliwia", "time": "07:00"}]}
        plan = {"date": "2026-11-12", "kind": "lesson_day", "routine": [block],
                "freed": [{"time": "13:00", "place": "Mirogoszcz", "left": [
                    {"pupil_id": "szymon", "time": "13:00", "why": "passed",
                     "exam_time": "09:20"}], "cancellations": []}]}
        text = slots.pupils(self.state, self.world, block, 2, plan=plan)
        self.assertTrue(text.startswith("7:00 Oliwia"))
        self.assertIn("No more lessons today: Szymon passed this morning and his "
                      "hours are off the page.", text)
        self.assertNotIn("Nobody is in the car", text)
        later = {"time": "15:00", "pupils": [{"id": "oliwia", "time": "15:00"}]}
        plan = dict(plan, routine=[later], freed=[dict(plan["freed"][0], time="07:00")])
        text = slots.pupils(self.state, self.world, later, 2, plan=plan)
        self.assertTrue(text.startswith("No lesson from 7:00 to 15:00: Szymon passed"))

    def test_earlier_today_three_forms(self) -> None:
        outputs = [
            {"time": "07:00", "beat": "routine",
             "text": "First sentence here. Second sentence follows it.\nNOTES: the belt"},
            {"time": "18:10", "beat": "free", "step": True, "key": "project:overlock",
             "name": "the overlock", "text": "I try it.",
             "answer": "You change both needles for new ones.", "lookup": "", "note": ""},
            {"time": "18:40", "beat": "free", "step": True, "key": "notes",
             "name": "the pad", "text": "", "answer": "", "lookup": "",
             "note": "new needles, 15"},
            {"time": "19:10", "beat": "free", "step": True, "key": "bed",
             "name": "bed", "text": "", "answer": "", "lookup": "", "note": ""},
        ]
        full = slots.earlier_today(outputs)
        self.assertIn("7:00, the lessons:", full)
        self.assertNotIn("NOTES", full)
        free = slots.earlier_today(outputs, form="free")
        self.assertIn("Since you came in:", free)
        self.assertIn("18:10 the overlock: You change both needles for new ones.", free)
        self.assertIn('18:40 the pad: you wrote "new needles, 15"', free)
        self.assertNotIn("19:10", free)
        self.assertNotIn("I try it.", free)
        journal = slots.earlier_today(outputs, form="journal")
        self.assertIn("Since you came in:", journal)

    def test_today_clock_and_day_off(self) -> None:
        plan = plan_day(self.state, 1, self.world)
        text = slots.today(self.state, plan, self.world, "06:40", shift=True)
        self.assertIn("It is 6:40.", text)
        self.assertIn("No lessons today.", text)
        home = slots.today(self.state, plan, self.world, "19:10", at_home=True)
        self.assertIn("You are at home.", home)

    def test_others_advance_no_contact_line(self) -> None:
        self.assertIn("did not speak to her", others.NO_CONTACT_LINE)

    def test_a_lesson_with_a_main_person_is_contact(self) -> None:
        texts = [{"beat": "routine", "text": "Mrs Teresa, 11:00.",
                  "pupils": [{"id": "julia", "time": "09:00"},
                             {"id": "teresa", "time": "11:00"}]}]
        self.assertEqual(others.contact_text(texts, "teresa"),
                         "Your driving lesson with her at 11:00.")
        self.assertEqual(others.contact_text(texts, "marek"), "")

    def test_person_where_evening_is_home(self) -> None:
        person = {"where": "Mirogoszcz; the house on the lake road"}
        self.assertEqual(select.person_where(person, "now"), "Mirogoszcz")
        self.assertEqual(select.person_where(person, "the evening"),
                         "the house on the lake road")

    def test_event_filter_drops_only_places_shut_all_day(self) -> None:
        class StubWorld:
            index = {
                "shop": {"go": {"hours": {"mon": ["07:00-21:00"]}}},
                "church": {"go": {"hours": {"mon": ["06:45-07:45"],
                                            "sun": ["09:15-10:30"]}}},
            }

            def weekday(self, day: int) -> str:
                return {1: "Wednesday", 2: "Monday", 3: "Sunday"}[day]

        world = StubWorld()
        shop = {"beat": "event", "places": ["shop"]}
        church = {"beat": "event", "places": ["church"]}
        call = {"beat": "event", "places": ["home"], "people": ["weronika"]}
        free = {"beat": "free", "places": ["shop"]}
        self.assertTrue(select._event_playable(shop, world, 2))
        self.assertFalse(select._event_playable(shop, world, 3))
        self.assertFalse(select._event_playable(shop, world, 1))  # the holiday
        self.assertTrue(select._event_playable(church, world, 2))  # 16:40 is not mass
        self.assertTrue(select._event_playable(church, world, 1))
        self.assertTrue(select._event_playable(call, world, 3))
        self.assertTrue(select._event_playable(free, world, 3))

    def test_dream_strip_lines_are_cut_at_25_words(self) -> None:
        from sim.night import dream

        self.assertEqual(dream.STRIP_LIMIT_WORDS, 25)


if __name__ == "__main__":
    unittest.main()
