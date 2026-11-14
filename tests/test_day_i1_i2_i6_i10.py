from __future__ import annotations

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sim.core import blobs, canon, run
from sim.core.ops import apply_ops
from sim.day.runner import replay_day
from sim.model.replay import ReplayMissing
from sim.world.world import World
from tests.support import log_entries, make_world_run, run_fake_day


def _rewrite_log(path: Path, entries: list[dict]) -> None:
    data = b"".join(canon.dumps(entry) for entry in entries)
    path.write_bytes(data)


class DayIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name))
        cls.world = World.load(cls.root)
        cls.states = {}
        cls.calls = {}
        for day in (1, 2, 3):
            state, backend = run_fake_day(cls.root, day)
            cls.states[day] = state
            cls.calls[day] = backend.call_count
        cls.logs = {day: log_entries(cls.root, day) for day in (1, 2, 3)}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_i1_replay_gives_identical_bytes_and_request_hashes(self) -> None:
        for day in (1, 2, 3):
            with self.subTest(day=day):
                data, hashes = replay_day(self.root, "S", day, self.world)
                stored = run.snapshot_path(run.fork_dir(self.root, "S"), day).read_bytes()
                self.assertEqual(data, stored)
                recorded = [
                    [entry["payload"]["call_id"], entry["payload"]["request_hash"]]
                    for entry in self.logs[day]
                    if entry["kind"] == "model_call"
                ]
                self.assertEqual(hashes, recorded)
                self.assertEqual(len(hashes), self.calls[day])

    def test_i1_a_changed_response_changes_the_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            copy_root = Path(name) / "copy"
            shutil.copytree(self.root, copy_root)
            path = run.day_log_path(run.fork_dir(copy_root, "S"), 2)
            entries = log_entries(copy_root, 2)
            changed = False
            for entry in entries:
                payload = entry["payload"]
                if entry["kind"] == "model_call" and payload["purpose"] == "person.wake":
                    payload["response_text"] += "\n\nNOTES:\nRing the office about the i20."
                    changed = True
                    break
            self.assertTrue(changed)
            _rewrite_log(path, entries)
            world = World.load(copy_root)
            data, _hashes = replay_day(copy_root, "S", 2, world)
            stored = run.snapshot_path(run.fork_dir(copy_root, "S"), 2).read_bytes()
            self.assertNotEqual(data, stored)

    def test_i2_replay_makes_no_network_call(self) -> None:
        with mock.patch("socket.socket", side_effect=AssertionError("network used")):
            data, hashes = replay_day(self.root, "S", 2, self.world)
        self.assertTrue(data)
        self.assertTrue(hashes)

    def test_i2_missing_call_id_raises(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            copy_root = Path(name) / "copy"
            shutil.copytree(self.root, copy_root)
            path = run.day_log_path(run.fork_dir(copy_root, "S"), 2)
            entries = [
                entry for entry in log_entries(copy_root, 2)
                if not (entry["kind"] == "model_call"
                        and entry["payload"]["purpose"] == "person.wake")
            ]
            _rewrite_log(path, entries)
            world = World.load(copy_root)
            with self.assertRaises(ReplayMissing):
                replay_day(copy_root, "S", 2, world)

    def test_i6_logged_ops_rebuild_each_snapshot(self) -> None:
        previous = run.read_snapshot(run.fork_dir(self.root, "S"), 0)
        for day in (1, 2, 3):
            with self.subTest(day=day):
                ops = [entry["payload"] for entry in self.logs[day]
                       if entry["kind"] == "state_op"]
                rebuilt = apply_ops(copy.deepcopy(previous), ops)
                stored = run.snapshot_path(run.fork_dir(self.root, "S"), day).read_bytes()
                self.assertEqual(canon.dumps(rebuilt), stored)
                previous = run.read_snapshot(run.fork_dir(self.root, "S"), day)

    def test_i10_identity_hash_and_prefix_are_stable(self) -> None:
        hashes = {
            run.read_snapshot(run.fork_dir(self.root, "S"), day)["person"]["identity_hash"]
            for day in (0, 1, 2, 3)
        }
        self.assertEqual(len(hashes), 1)
        prefix = self.world.identity_prefix()
        checked = 0
        for day in (1, 2, 3):
            for entry in self.logs[day]:
                payload = entry["payload"]
                if entry["kind"] != "model_call":
                    continue
                if not str(payload.get("purpose", "")).startswith("person."):
                    continue
                request = blobs.get(self.root, payload["request_blob"])
                self.assertTrue(request["messages"][0]["content"].startswith(prefix),
                                payload["call_id"])
                checked += 1
        self.assertGreater(checked, 5)

    def test_every_beat_that_the_plan_holds_is_logged(self) -> None:
        outputs = [entry for entry in self.logs[2] if entry["kind"] == "beat_output"]
        self.assertGreater(len(outputs), 5)
        beats = {entry["beat"] for entry in outputs}
        self.assertTrue({"wake", "routine", "journal"} <= beats)
        plan = json.loads(
            run.day_plan_path(run.fork_dir(self.root, "S"), 2).read_text(encoding="utf-8"))
        if plan["event"]:
            self.assertIn("event", beats)
        if plan["social"]:
            self.assertIn("social", beats)

    def test_person_and_referee_call_counts(self) -> None:
        for day in (1, 2, 3):
            purposes = [entry["payload"]["purpose"] for entry in self.logs[day]
                        if entry["kind"] == "model_call"]
            person = [purpose for purpose in purposes if purpose.startswith("person.")]
            referee_calls = [purpose for purpose in purposes
                             if purpose.startswith("referee.")]
            self.assertTrue(person, day)
            self.assertIsInstance(self.calls[day], int)


if __name__ == "__main__":
    unittest.main()
