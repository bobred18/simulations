from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from sim.cli.new_run import create_run
from sim.core import schema
from sim.core.ops import StateRecorder
from sim.day import effects
from sim.day.beats import DayRun
from sim.day.runner import MemoryLogWriter
from sim.world import day0
from sim.world.plan import plan_day
from sim.world.world import World
from tests.support import REPO


class PupilDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = create_run(Path(cls.temp.name), "5eed0101", 1.0,
                              run_id="pupilb4")
        cls.world = World.load(cls.root)
        cls.state = day0.initial_state(cls.world, cls.world.run_record["versions"])

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_static_before_tables_and_exams(self) -> None:
        pupils = json.loads((REPO / "world_src" / "pupils.json").read_text(
            encoding="utf-8"))
        keys = {
            "argued", "driven_by_parent", "night_shift", "slept_badly",
            "ate_or_not", "school_or_work", "talked_or_nobody",
        }
        self.assertEqual(len(pupils), 9)
        for pupil in pupils:
            self.assertEqual(set(pupil["before"]), keys)
            self.assertAlmostEqual(sum(pupil["before"].values()), 1.0)
            self.assertEqual(schema.validate("Pupil", pupil), [])
        by_id = {pupil["id"]: pupil for pupil in pupils}
        self.assertEqual(by_id["szymon"]["exam"],
                         {"date": "2026-11-12", "time": "09:20"})
        self.assertEqual(by_id["natalia"]["exam"],
                         {"date": "2026-11-12", "time": "11:00"})
        self.assertEqual(by_id["teresa"]["exam"],
                         {"date": "2026-11-26", "time": "10:20"})
        self.assertEqual(by_id["teresa"]["before"]["talked_or_nobody"], 0.5)

    def test_sebastian_is_an_arrival_pupil(self) -> None:
        pupil = self.world.pupil_data("sebastian")
        self.assertEqual(pupil["name"], "Sebastian Wawrzyniak")
        self.assertEqual(pupil["age"], 31)
        self.assertEqual(len(pupil["cues"]), 4)
        self.assertAlmostEqual(pupil["skill"], 0.45)
        self.assertAlmostEqual(pupil["p_pass"], 1 / 3)
        self.assertEqual([booking["date"] for booking in pupil["bookings"]],
                         ["2026-11-16", "2026-11-18", "2026-11-20",
                          "2026-11-23"])
        self.assertEqual(pupil["exam"],
                         {"date": "2026-11-24", "time": "13:40"})
        self.assertAlmostEqual(pupil["before"]["night_shift"], 0.30)
        self.assertEqual(self.world.pupil_name("sebastian"),
                         "Sebastian Wawrzyniak")
        self.assertNotIn("sebastian", self.state["pupils"])

    def test_day_zero_copies_the_static_exam(self) -> None:
        self.assertEqual(self.state["pupils"]["szymon"]["exams"], [{
            "date": "2026-11-12", "time": "09:20", "result": None}])
        self.assertEqual(self.state["pupils"]["teresa"]["exams"], [{
            "date": "2026-11-26", "time": "10:20", "result": None}])
        self.assertEqual(self.state["pupils"]["oliwia"]["exams"], [])

    def test_pupil_add_copies_his_exam(self) -> None:
        state = copy.deepcopy(self.state)
        log = MemoryLogWriter()
        rec = StateRecorder(state, log, day=6, beat="routine", step=0)
        effects.apply_effects(
            state, [{"pupil": {"add": "sebastian"}}], cause="card:fx_transfer",
            rec=rec, config=self.world.config, world=self.world)
        self.assertEqual(state["pupils"]["sebastian"]["status"], "active")
        self.assertEqual(state["pupils"]["sebastian"]["exams"], [{
            "date": "2026-11-24", "time": "13:40", "result": None}])

    def test_bookings_and_active_arrivals_make_blocks(self) -> None:
        state = copy.deepcopy(self.state)
        log = MemoryLogWriter()
        rec = StateRecorder(state, log, day=6, beat="routine", step=0)
        effects.apply_effects(
            state, [{"pupil": {"add": "sebastian"}}], cause="card:fx_transfer",
            rec=rec, config=self.world.config, world=self.world)
        plan = plan_day(state, 8, self.world)
        times = {(entry["id"], entry["time"])
                 for block in plan["routine"] for entry in block["pupils"]}
        self.assertIn(("sebastian", "11:00"), times)
        self.assertTrue(any(entry.get("arrival_card") == "fx_transfer_arrives"
                            for block in plan["routine"]
                            for entry in block["pupils"]) is False)

    def test_passed_or_left_pupils_have_no_blocks(self) -> None:
        state = copy.deepcopy(self.state)
        state["pupils"]["banas"]["status"] = "left"
        state["pupils"]["natalia"]["status"] = "passed"
        plan = plan_day(state, 6, self.world)
        ids = {entry["id"] for block in plan["routine"]
               for entry in block["pupils"]}
        self.assertNotIn("banas", ids)
        self.assertNotIn("natalia", ids)

    def test_failed_exam_books_the_next_one_twenty_one_days_later(self) -> None:
        state = copy.deepcopy(self.state)
        state["pupils"]["sebastian"] = schema.new(
            "PupilState", hours=10, exams=[schema.new(
                "PupilExam", date="2026-11-24", time="13:40", result=None)],
            status="active")
        log = MemoryLogWriter()
        run = DayRun(state, self.world, {}, log, None, 14, "S", 0.0)
        run._apply_exams({"exams": [{
            "pupil_id": "sebastian", "date": "2026-11-24",
            "time": "13:40", "result": "fail"}]}, "routine", 1)
        exams = state["pupils"]["sebastian"]["exams"]
        self.assertEqual(exams[0]["result"], "fail")
        self.assertEqual(exams[1], {
            "date": "2026-12-15", "time": "13:40", "result": None})
        self.assertEqual(state["pupils"]["sebastian"]["status"], "active")


if __name__ == "__main__":
    unittest.main()
