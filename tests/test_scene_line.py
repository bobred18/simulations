"""The scene line of B.1: the person sees it in conversation, the other in scene."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.core import blobs, run
from sim.core.log import read_log
from sim.day.beats import DayRun
from sim.world.world import World
from tests.support import run_fake_day


class SceneTextTests(unittest.TestCase):
    social = {"where": "the fence between the drives",
              "when": "a little after 17"}

    def test_person_scene_without_an_opener(self) -> None:
        line = DayRun._scene(None, self.social, False, "her")
        self.assertEqual(line,
                         "[the fence between the drives, a little after 17.]")

    def test_person_scene_when_she_opens(self) -> None:
        line = DayRun._scene(None, self.social, True, "her")
        self.assertEqual(
            line,
            "[the fence between the drives, a little after 17. "
            "You speak first.]")

    def test_other_scene_names_who_opens(self) -> None:
        self.assertEqual(
            DayRun._scene(None, self.social, True, "them"),
            "[the fence between the drives, a little after 17. "
            "Dorota speaks first.]")
        self.assertEqual(
            DayRun._scene(None, self.social, False, "them"),
            "[the fence between the drives, a little after 17. "
            "You speak first.]")


class SceneRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        from sim.cli.new_run import create_run

        cls.root = create_run(Path(cls.temp.name) / "runs", "5eed0007", 1.0,
                              "scene")
        for day in range(1, 5):
            run_fake_day(cls.root, day)
        cls.world = World.load(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_the_person_and_other_requests_carry_the_scene_once(self) -> None:
        import json

        plan = json.loads(run.day_plan_path(run.fork_dir(self.root, "S"), 4)
                          .read_text(encoding="utf-8"))
        social = plan["social"]
        base = f"[{social['where']}, {social['when']}."
        entries = read_log(run.day_log_path(run.fork_dir(self.root, "S"), 4))
        calls = {(entry["payload"]["purpose"]): entry["payload"]
                 for entry in entries
                 if entry["kind"] == "model_call"
                 and entry["payload"]["call_id"] in (
                     "S/04/social/0/0", "S/04/social/1/0")}
        person = blobs.get(
            self.root,
            calls["person.social"]["request_blob"])["messages"][-1]["content"]
        other = blobs.get(
            self.root,
            calls["other.bogusia"]["request_blob"])["messages"][-1]["content"]
        self.assertIn("\n" + base + "]\n", "\n" + person + "\n")
        self.assertIn(base + " You speak first.]", other)
        self.assertNotIn("speak first", person)
        self.assertEqual(other.count(base), 1)
        self.assertEqual(person.count(base), 1)


if __name__ == "__main__":
    unittest.main()
