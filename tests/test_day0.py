from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.cli.new_run import create_run
from sim.core import canon, run, schema
from sim.world.world import World
from tests.support import make_world_run


class Day0Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name))
        cls.world = World.load(cls.root)
        cls.state = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_state_validates(self) -> None:
        self.assertEqual(schema.validate("ForkState", self.state), [])
        self.assertEqual(self.state["day"], 0)
        self.assertEqual(self.state["date"], "2026-11-11")

    def test_dials_and_mood(self) -> None:
        person = self.state["person"]
        self.assertEqual(person["dials"], {
            "openness": 30, "intellect": 68, "industriousness": 72,
            "orderliness": 80, "enthusiasm": 28, "assertiveness": 70,
            "compassion": 38, "politeness": 22, "volatility": 35,
            "withdrawal": 60,
        })
        self.assertEqual(person["mood"]["valence"], -0.15)
        self.assertEqual(person["mood"]["baseline"], -0.15)
        self.assertEqual(person["mood"]["energy"], 0.55)
        lingering = {item["name"]: item for item in person["mood"]["lingering"]}
        self.assertEqual(set(lingering), {"resentment", "unease", "stubbornness"})
        self.assertEqual(lingering["resentment"]["object"], "zbigniew")
        self.assertEqual(lingering["resentment"]["strength"], 0.6)
        self.assertEqual(lingering["unease"]["strength"], 0.6)
        self.assertEqual(lingering["stubbornness"]["strength"], 0.5)

    def test_body_money_files_projects(self) -> None:
        person = self.state["person"]
        self.assertEqual(person["body"]["sleep_hours"], 6.0)
        self.assertEqual(person["body"]["back"], 3)
        self.assertEqual(person["money"]["deposit"], 23400)
        self.assertEqual(person["money"]["tin"], 2150)
        self.assertEqual(
            set(person["files"]),
            {"overlock.md", "queue.md", "notebook-hours.md"},
        )
        self.assertEqual(set(self.state["projects"]),
                         {"overlock", "jadzia_lucznik", "singer_treadle",
                          "notebook-hours"})
        for project in self.state["projects"].values():
            self.assertEqual(project["status"], "open")
            self.assertEqual(project["causes"], [])
            self.assertEqual(project["marks"], {})

    def test_pupils_and_hours(self) -> None:
        self.assertEqual(len(self.state["pupils"]), 9)
        self.assertEqual(self.state["pupils"]["oliwia"]["hours"], 14)
        self.assertEqual(self.state["pupils"]["teresa"]["hours"], 52)
        self.assertEqual(self.state["pupils"]["banas"]["hours"], 17)
        for pupil in self.state["pupils"].values():
            self.assertEqual(pupil["status"], "active")

    def test_identity_hash_is_the_identity_bundle(self) -> None:
        from sim.world.world import identity_bundle_hash

        digest = identity_bundle_hash(self.world)
        self.assertEqual(self.state["person"]["identity_hash"], digest)
        self.assertEqual(len(digest), 64)
        # The bundle covers the identity and voice slots, the seed memories
        # and the day-0 dials (contracts 3.2, B4b choice 2).
        self.assertNotEqual(
            digest,
            canon.sha256_hex(self.world.identity_slot_text().encode("utf-8")))

    def test_others_and_relationships_follow_the_people_files(self) -> None:
        self.assertEqual(set(self.state["person"]["relationships"]), {"rysiek"})
        self.assertEqual(set(self.state["others"]), {"rysiek"})
        relationship = self.state["person"]["relationships"]["rysiek"]
        self.assertAlmostEqual(relationship["tension"], 0.45)
        self.assertEqual(self.state["others"]["rysiek"]["wants"]["be_asked"], "open")


class NewRunWritesDay0Tests(unittest.TestCase):
    def test_new_run_writes_a_valid_day_zero_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = create_run(Path(name) / "runs", "5eed0002", 1.0, "d0")
            fork = run.fork_dir(root, "S")
            self.assertTrue(run.snapshot_path(fork, 0).is_file())
            self.assertTrue((fork / "day-00.state.sha256").is_file())
            state = run.read_snapshot(fork, 0)
            self.assertEqual(schema.validate("ForkState", state), [])
            self.assertEqual(state["day"], 0)
            self.assertEqual(len(state["pupils"]), 9)


if __name__ == "__main__":
    unittest.main()
