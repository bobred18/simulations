"""P9: the day-20 letter, the pause, add-letter and the frozen versions."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from sim.cli.add_letter import add_letter
from sim.cli.new_run import create_run
from sim.core import canon, run, schema
from sim.core.forks import fork
from sim.day.runner import replay_day
from sim.world.world import World
from tests import support


class LaterLetterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = create_run(self.base / "runs", "5eed0021", 1.0, "p9")
        for day in (1, 2):
            support.run_fake_day(self.root, day)

    def test_fork_refuses_without_the_letter_then_adds_it_once(self) -> None:
        with self.assertRaises(FileNotFoundError):
            fork(self.root, "S", 2, "A", "A")
        self.assertFalse((self.root / "forks" / "A").exists())

        before_hash = run.world_hash(self.root / "world")
        run.update_run(
            self.root,
            lambda record: record.__setitem__("status", "paused_for_letter"),
        )
        target = add_letter(self.root, support.FIXTURES / "letters" / "day-20.md")
        self.assertTrue(target.is_file())
        record = run.read_run(self.root)
        self.assertEqual(record["status"], "ready")
        expected = canon.sha256_hex(target.read_bytes())
        self.assertEqual(record["later_world"]["letters/day-20.md"], expected)
        self.assertEqual(before_hash, run.world_hash(self.root / "world"))
        self.assertEqual(run.check_later_world(self.root)["letters/day-20.md"],
                         expected)
        with self.assertRaises(FileExistsError):
            add_letter(self.root, support.FIXTURES / "letters" / "day-20.md")
        child = fork(self.root, "S", 2, "A", "A")
        self.assertEqual(child["diet"], "A")

    def test_changed_letter_bytes_raise(self) -> None:
        add_letter(self.root, support.FIXTURES / "letters" / "day-20.md")
        path = self.root / "world" / "letters" / "day-20.md"
        with path.open("ab") as handle:
            handle.write(b"\nA changed byte.\n")
        with self.assertRaises(ValueError):
            run.check_later_world(self.root)
        with self.assertRaises(ValueError):
            fork(self.root, "S", 2, "A", "A")

    def test_an_unrecorded_letter_raises(self) -> None:
        target = self.root / "world" / "letters" / "day-20.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(support.FIXTURES / "letters" / "day-20.md", target)
        with self.assertRaises(ValueError):
            run.check_later_world(self.root)

    def test_s_days_replay_after_the_letter_is_added(self) -> None:
        world = World.load(self.root)
        before = {
            day: run.snapshot_path(run.fork_dir(self.root, "S"), day).read_bytes()
            for day in (1, 2)
        }
        add_letter(self.root, support.FIXTURES / "letters" / "day-20.md")
        world = World.load(self.root)
        for day in (1, 2):
            replayed, _hashes = replay_day(self.root, "S", day, world)
            self.assertEqual(replayed, before[day])
        self.assertEqual(world.letters["day-20"], (
            support.FIXTURES / "letters" / "day-20.md"
        ).read_text(encoding="utf-8"))

    def test_new_run_with_a_day_20_letter_records_it(self) -> None:
        root = create_run(
            self.base / "runs", "5eed0022", 1.0, "created-with-letter",
            letters_dir=support.FIXTURES / "letters")
        record = run.read_run(root)
        self.assertEqual(schema.validate("Run", record), [])
        self.assertIn("letters/day-20.md", record["later_world"])
        self.assertEqual(
            record["later_world"]["letters/day-20.md"],
            canon.sha256_hex(
                (root / "world" / "letters" / "day-20.md").read_bytes()),
        )
        self.assertEqual(run.check_later_world(root)["letters/day-20.md"],
                         record["later_world"]["letters/day-20.md"])
        # A run created with the letter does not pause; a fork is allowed.
        child = fork(root, "S", 0, "A", "A")
        self.assertEqual(child["fork_id"], "A")


if __name__ == "__main__":
    unittest.main()
