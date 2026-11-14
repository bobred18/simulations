"""The trigger table and its firing points (B4b choice 3)."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from sim.core import run
from sim.core.log import read_log
from sim.day.runner import MemoryLogWriter
from sim.core.ops import StateRecorder
from sim.world import triggers
from sim.world.world import Draws, World
from tests.support import REPO, make_run_dir

PEOPLE = REPO / "world_src" / "people"
TRIGGERS = REPO / "world_src" / "triggers.json"


def _people() -> dict:
    people = {}
    for path in sorted(PEOPLE.glob("*.json")):
        person = json.loads(path.read_text(encoding="utf-8"))
        people[person["id"]] = person
    return people


class TriggerLoadTests(unittest.TestCase):
    def test_every_trigger_has_exactly_one_entry(self) -> None:
        people = _people()
        table = triggers.load_triggers(TRIGGERS, people)
        expected = triggers._pairs(people)
        self.assertEqual(sum(len(value) for value in table.values()), len(expected))
        self.assertEqual(len(expected), 32)
        index = triggers.build_index(people, table)
        self.assertEqual(len(index), 32)
        kinds: dict[str, int] = {}
        for record in index:
            for alternative in record["alternatives"]:
                kinds[alternative["kind"]] = kinds.get(alternative["kind"], 0) + 1
        self.assertEqual(kinds, {
            "outcome": 6,
            "option": 6,
            "agenda": 9,
            "project": 1,
            "secret_told": 2,
            "scene": 1,
            "asked_about": 9,
        })
        self.assertNotIn("unmapped", kinds)

    def test_a_people_edit_that_is_not_mirrored_fails(self) -> None:
        people = copy.deepcopy(_people())
        people["marek"]["secrets"][0]["triggers"] = (
            people["marek"]["secrets"][0]["triggers"] + [{
                "when": "a new trigger nobody mapped", "add": 0.1}])
        with self.assertRaises(triggers.TriggerError) as caught:
            triggers.load_triggers(TRIGGERS, people)
        self.assertIn("a new trigger nobody mapped", str(caught.exception))

    def test_an_extra_entry_fails(self) -> None:
        data = json.loads(TRIGGERS.read_text(encoding="utf-8"))
        data["marek.hanover"]["a trigger that does not exist"] = [
            {"kind": "unmapped"}]
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "triggers.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(triggers.TriggerError):
                triggers.load_triggers(path, _people())

    def test_bad_needs_fail_validation(self) -> None:
        data = json.loads(TRIGGERS.read_text(encoding="utf-8"))
        data["marek.hanover"]["outcome:granted:garage"][0]["needs"] = [
            "unknown:thing"]
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "triggers.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(triggers.TriggerError):
                triggers.load_triggers(path, _people())

    def test_agenda_label(self) -> None:
        self.assertEqual(triggers.agenda_label("agenda:visit. The owner"),
                         "visit")
        self.assertEqual(
            triggers.agenda_label("agenda:weronika.exam. Practical exam"),
            "weronika.exam")
        self.assertIsNone(triggers.agenda_label("The party, Pod Dębem"))


class TriggerFireTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        from sim.cli.new_run import create_run

        cls.root = create_run(Path(cls.temp.name) / "runs", "5eed0007", 1.0,
                              "trig")
        cls.world = World.load(cls.root)
        cls.day0 = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def setUp(self) -> None:
        self.state = copy.deepcopy(self.day0)
        self.log = MemoryLogWriter()
        self.rec = StateRecorder(self.state, self.log, day=3, beat="social",
                                 step=0)
        self.draws = Draws(self.world.root_seed, self.world.salt("S"),
                           self.log, 3)

    def readiness(self, who: str, secret: str) -> float:
        return self.state["others"][who]["secrets"][secret]["readiness"]

    def fired(self, who: str, secret: str) -> list[int]:
        return self.state["others"][who]["secrets"][secret]["fired"]

    def notes(self) -> list[dict]:
        return [entry["payload"] for entry in self.log.entries
                if entry["kind"] == "note"]

    def test_agenda_trigger_fires_on_its_date_once(self) -> None:
        before = self.readiness("teresa", "cataract")
        fired = triggers.fire_agenda(self.state, self.world, self.rec,
                                     self.log, 3, self.draws)
        self.assertIn("teresa.cataract#1", fired)
        self.assertAlmostEqual(self.readiness("teresa", "cataract"),
                               before + 0.15, places=4)
        self.assertEqual(self.fired("teresa", "cataract"), [1])
        notes = self.notes()
        self.assertTrue(any(note.get("what") == "trigger"
                            and note.get("secret") == "teresa.cataract"
                            and note.get("index") == 1 for note in notes))
        # At most once.
        again = triggers.fire_agenda(self.state, self.world, self.rec,
                                     self.log, 3, self.draws)
        self.assertEqual(again, [])
        self.assertEqual(self.readiness("teresa", "cataract"),
                         before + 0.15)

    def test_agenda_result_reads_the_world_draw(self) -> None:
        self.state["person"]["flags"]["exam_passed"] = False
        # The exam trigger is day 16; the item has a draw_key and p 0.2.
        draws = Draws(self.world.root_seed, self.world.salt("S"), self.log, 16)
        triggers.fire_agenda(self.state, self.world, self.rec, self.log, 16,
                             draws)
        entries = [entry["payload"] for entry in self.log.entries
                   if entry["kind"] == "draw"]
        exam_draws = [entry for entry in entries
                      if entry["key"] == "exam:teresa:2026-11-26"]
        self.assertEqual(len(exam_draws), 1)
        self.assertEqual(exam_draws[0]["scope"], "world")
        result = "pass" if exam_draws[0]["u"] < 0.2 else "fail"
        fired_cataract = 2 in self.fired("teresa", "cataract")
        fired_son = 0 in self.fired("teresa", "son")
        self.assertEqual(fired_cataract, result == "fail")
        self.assertEqual(fired_son, result == "fail")

    def test_agenda_needs_hold_the_trigger_back(self) -> None:
        # 1 December: Bogusia's deadline, with the overlock open.
        draws = Draws(self.world.root_seed, self.world.salt("S"), self.log, 21)
        triggers.fire_agenda(self.state, self.world, self.rec, self.log, 21,
                             draws)
        self.assertIn(1, self.fired("bogusia", "overlock_sold"))
        self.state["projects"]["overlock"]["status"] = "solved"
        fresh = copy.deepcopy(self.day0)
        fresh["projects"]["overlock"]["status"] = "solved"
        rec = StateRecorder(fresh, self.log, day=21, beat="night", step=6)
        triggers.fire_agenda(fresh, self.world, rec, self.log, 21, draws)
        self.assertEqual(fresh["others"]["bogusia"]["secrets"]
                         ["overlock_sold"]["fired"], [])

    def test_option_trigger(self) -> None:
        before = self.readiness("zbigniew", "sale")
        fired = triggers.fire_option(self.state, self.world, self.rec,
                                     self.log, 3, "p1", "takes")
        self.assertEqual(fired, ["zbigniew.sale#0"])
        self.assertAlmostEqual(self.readiness("zbigniew", "sale"),
                               before + 0.25, places=4)

    def test_outcome_trigger(self) -> None:
        before = self.readiness("marek", "hanover")
        fired = triggers.fire_outcomes(self.state, self.world, self.rec,
                                       self.log, 3, "marek",
                                       ["granted:garage"])
        self.assertEqual(fired, ["marek.hanover#2"])
        self.assertAlmostEqual(self.readiness("marek", "hanover"),
                               before + 0.15, places=4)
        # An outcome of another person does not fire it.
        self.assertEqual(triggers.fire_outcomes(
            self.state, self.world, self.rec, self.log, 3, "rysiek",
            ["granted:garage"]), [])

    def test_asked_about_trigger(self) -> None:
        before = self.readiness("marek", "hanover")
        fired = triggers.fire_outcomes(
            self.state, self.world, self.rec, self.log, 3, "marek",
            ["asked_about:marek.night_shift"])
        self.assertEqual(fired, ["marek.hanover#1"])
        self.assertAlmostEqual(self.readiness("marek", "hanover"),
                               before + 0.2, places=4)
        # The id is in this person's referee options with its label.
        from sim.day import referee

        options = referee.social_options(self.state, self.world, "marek",
                                         self.world.config)
        ids = {option_id for option_id, _label in options}
        self.assertIn("asked_about:marek.night_shift", ids)

    def test_scene_trigger_needs_two_exchanges_and_no_friction(self) -> None:
        before = self.readiness("marek", "hanover")
        fired = triggers.fire_scene(self.state, self.world, self.rec, self.log,
                                    3, "marek", in_person=True, exchanges=1,
                                    without=[])
        self.assertEqual(fired, [])
        self.assertEqual(self.readiness("marek", "hanover"), before)
        fired = triggers.fire_scene(self.state, self.world, self.rec, self.log,
                                    3, "marek", in_person=True, exchanges=2,
                                    without=[])
        self.assertEqual(fired, ["marek.hanover#3"])
        self.assertAlmostEqual(self.readiness("marek", "hanover"),
                               before + 0.1, places=4)
        fresh = copy.deepcopy(self.day0)
        rec = StateRecorder(fresh, self.log, day=3, beat="social", step=0)
        self.assertEqual(triggers.fire_scene(
            fresh, self.world, rec, self.log, 3, "marek", in_person=True,
            exchanges=2, without=["friction_aloud"]), [])
        self.assertEqual(triggers.fire_scene(
            fresh, self.world, rec, self.log, 3, "marek", in_person=False,
            exchanges=2, without=[]), [])

    def test_project_trigger(self) -> None:
        self.state["projects"]["overlock"]["status"] = "solved"
        before = self.readiness("bogusia", "overlock_sold")
        fired = triggers.fire_project(self.state, self.world, self.rec,
                                      self.log, 3)
        self.assertEqual(fired, ["bogusia.overlock_sold#3"])
        self.assertAlmostEqual(self.readiness("bogusia", "overlock_sold"),
                               min(1.0, before + 0.5), places=4)

    def test_secret_told_trigger(self) -> None:
        self.state["others"]["weronika"]["secrets"]["lessons"]["revealed_day"] = 2
        before = self.readiness("marek", "weronika_lessons")
        fired = triggers.fire_secret_told(self.state, self.world, self.rec,
                                          self.log, 3)
        self.assertEqual(fired, ["marek.weronika_lessons#2"])
        self.assertAlmostEqual(self.readiness("marek", "weronika_lessons"),
                               min(1.0, before + 0.9), places=4)

    def test_readiness_clamps_at_one(self) -> None:
        self.state["others"]["marek"]["secrets"]["hanover"]["readiness"] = 0.95
        triggers.fire_outcomes(self.state, self.world, self.rec, self.log, 3,
                               "marek", ["granted:garage"])
        self.assertEqual(self.readiness("marek", "hanover"), 1.0)

    def test_unmapped_trigger_never_fires(self) -> None:
        table = triggers.load_triggers(TRIGGERS, _people())
        table["marek.hanover"]["outcome:granted:garage"] = [
            {"kind": "unmapped"}]
        index = triggers.build_index(_people(), table)
        record = next(item for item in index
                      if item["key"] == "marek.hanover" and item["index"] == 2)
        self.assertEqual(record["alternatives"][0]["kind"], "unmapped")

        class OnlyIndex:
            trigger_index = index

        before = self.readiness("marek", "hanover")
        self.assertEqual(triggers.fire_outcomes(
            self.state, OnlyIndex(), self.rec, self.log, 3, "marek",
            ["granted:garage"]), [])
        self.assertEqual(self.readiness("marek", "hanover"), before)


if __name__ == "__main__":
    unittest.main()
