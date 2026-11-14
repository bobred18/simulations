"""The identity bundle hash (B4b choice 2, contracts 3.2, I10)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sim.core import blobs, run
from sim.day.runner import replay_day
from sim.world.world import World, identity_bundle_hash
from tests.support import REPO, run_fake_day

SEED = "5eed0007"


class IdentityBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        from sim.cli.new_run import create_run

        cls.root = create_run(Path(cls.temp.name) / "runs", SEED, 1.0, "ident")
        cls.state1, _backend = run_fake_day(cls.root, 1)
        cls.state2, _backend = run_fake_day(cls.root, 2)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_bundle_covers_the_four_parts(self) -> None:
        world = World.load(self.root)
        bundle = identity_bundle_hash(world)
        self.assertEqual(len(bundle), 64)
        # The four parts are all in the payload: change one in memory and the
        # hash moves.
        original = world.seed_memories
        world.seed_memories = original + [{"id": "X", "text": "extra"}]
        self.assertNotEqual(identity_bundle_hash(world), bundle)
        world.seed_memories = original

    def test_untouched_run_keeps_one_identity_hash(self) -> None:
        world = World.load(self.root)
        expected = identity_bundle_hash(world)
        for day in (0, 1, 2):
            with self.subTest(day=day):
                state = run.read_snapshot(run.fork_dir(self.root, "S"), day)
                self.assertEqual(state["person"]["identity_hash"], expected)

    def test_untouched_run_replays(self) -> None:
        world = World.load(self.root)
        replay_day(self.root, "S", 2, world)

    def test_every_person_request_starts_with_identity_then_voice(self) -> None:
        world = World.load(self.root)
        prefix = world.identity_prefix()
        self.assertTrue(world.identity_slot_text())
        self.assertTrue(world.voice_slot_text())
        checked = 0
        for day in (1, 2):
            path = run.day_log_path(run.fork_dir(self.root, "S"), day)
            from sim.core.log import read_log

            for entry in read_log(path):
                payload = entry["payload"]
                if entry["kind"] != "model_call":
                    continue
                if not str(payload.get("purpose", "")).startswith("person."):
                    continue
                request = blobs.get(self.root, payload["request_blob"])
                content = request["messages"][0]["content"]
                self.assertTrue(content.startswith(prefix), payload["call_id"])
                self.assertGreater(len(world.voice_slot_text()), 100)
                checked += 1
        self.assertGreater(checked, 5)

    def test_tampered_identity_hash_fails_run_day_and_replay(self) -> None:
        from sim.cli.new_run import create_run
        from sim.model.fake import FakeBackend
        from sim.model.fake_day import day_registry
        from sim.model.meter import CostMeter
        from sim.model.port import ModelPort
        from sim.day.runner import run_day

        with tempfile.TemporaryDirectory() as name:
            root = create_run(Path(name) / "runs", SEED, 1.0, "tamper")
            run_fake_day(root, 1)
            fork = run.fork_dir(root, "S")
            state = run.read_snapshot(fork, 1)
            state["person"]["identity_hash"] = "f" * 64
            run.write_snapshot(fork, 1, state)

            world = World.load(root)
            backend = FakeBackend(world.config, day_registry())
            port = ModelPort(world.config, backend,
                             meter=CostMeter(float("inf")), run_dir=root)
            with self.assertRaises(ValueError):
                run_day(root, "S", 2, port, world)
            with self.assertRaises(ValueError):
                replay_day(root, "S", 2, world)


if __name__ == "__main__":
    unittest.main()
