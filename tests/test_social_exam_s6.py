"""Session 6 fixes: who is available for the social beat, and the exam line.

The live phase 0 run showed no social beat on days 2 and 3 although the
draw said yes (no person file matched `_available`), and the day-2 exams
never reached her text (the routine slot ignored ``block["exams"]``).
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.cli.new_run import create_run
from sim.day import slots
from sim.world import day0, select
from sim.world.world import World


class SocialAndExamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = create_run(Path(cls.temp.name), "5eed0106", 1.0,
                              run_id="s6")
        cls.world = World.load(cls.root)
        cls.state = day0.initial_state(cls.world,
                                       cls.world.run_record["versions"])

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def who(self, day: int, lesson_day: bool) -> set[str]:
        return {
            person_id for person_id, person in self.world.people.items()
            if select._available(person, day, self.world, lesson_day)
        }

    def test_every_file_has_a_social_rule(self) -> None:
        for person_id, person in self.world.people.items():
            self.assertIn("social", person["availability"], person_id)

    def test_contracts_7_8_who(self) -> None:
        # Day 1, Wed 11 Nov, a holiday: no lessons.  Marek's week is nights.
        self.assertEqual(self.who(1, False), {"marek", "rysiek"})
        # Day 2, Thu 12 Nov, a lesson day.
        self.assertEqual(self.who(2, True), {"marek", "rysiek", "zbigniew"})
        # Day 4, Sat 14 Nov.
        self.assertEqual(self.who(4, False), {"marek", "rysiek", "bogusia"})
        # Day 14, Tue 24 Nov: Marek's afternoons week, home after 22:15.
        self.assertEqual(self.world.date(14), "2026-11-24")
        self.assertEqual(self.who(14, True), {"rysiek", "zbigniew"})

    def test_exam_line_in_order(self) -> None:
        block = {
            "time": "07:00", "place": "Sulmierz",
            "pupils": [{"id": "oliwia", "time": "07:00",
                        "cues": ["answers in short sentences",
                                 "takes both hands off the wheel"]},
                       {"id": "damian", "time": "11:00"}],
            "exams": [{"pupil_id": "szymon", "date": "2026-11-12",
                       "time": "09:20", "result": "pass"}],
        }
        text = slots.pupils(self.state, self.world, block, 2)
        lines = text.splitlines()
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("7:00 Oliwia"))
        self.assertIn("Answers in short sentences; takes both hands", lines[0])
        self.assertTrue(lines[1].startswith("9:20 Szymon"))
        self.assertIn("without you", lines[1])
        self.assertIn("rings afterwards: passed", lines[1])
        self.assertTrue(lines[2].startswith("11:00"))


if __name__ == "__main__":
    unittest.main()
