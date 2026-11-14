"""A live retry logs an `error` entry that replay skips; replay must still match.

B3 review finding: fragment source refs were log seq numbers, so an error
entry in the live log shifted every later seq and replay gave other refs.
Refs are now call ids.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.core import canon, config as config_module, run
from sim.day.runner import replay_day
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.world.world import World
from tests.support import log_entries, make_world_run, run_fake_day


class _OneErrorBackend(FakeBackend):
    """Reports one failed attempt before the first wake call, then answers."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.failed = False

    def complete(self, *, call_id, purpose, request, request_hash,
                 on_error=None, **kwargs):
        if not self.failed and purpose == "person.wake" and on_error is not None:
            self.failed = True
            on_error({"attempt": 1, "error": "timeout (test)"})
        return super().complete(call_id=call_id, purpose=purpose,
                                request=request, request_hash=request_hash,
                                on_error=on_error, **kwargs)


class ReplayAfterRetryTests(unittest.TestCase):
    def test_replay_matches_when_the_live_log_holds_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name))
            config, _ = config_module.load_run_config(root)
            backend = _OneErrorBackend(config, day_registry())
            run_fake_day(root, 1, backend=backend)
            entries = log_entries(root, 1)
            self.assertTrue(any(entry["kind"] == "error" for entry in entries))
            self.assertTrue(any(entry["kind"] == "fragment" for entry in entries))
            stored = run.snapshot_path(run.fork_dir(root, "S"), 1).read_bytes()
            replayed, _hashes = replay_day(root, "S", 1, World.load(root))
            self.assertEqual(replayed, stored)
            self.assertEqual(canon.loads(replayed)["day"], 1)


if __name__ == "__main__":
    unittest.main()
