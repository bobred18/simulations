from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sim.core import log, run
from sim.core.config import load_config
from sim.model.fake import FakeBackend
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.model.replay import ReplayBackend, ReplayMismatch, ReplayMissing
from tests.support import make_run_dir


class ReplayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.run_dir = make_run_dir(self.base)
        self.config, _ = load_config()
        self.log_path = run.day_log_path(run.fork_dir(self.run_dir, "S"), 1)
        self.calls = []
        backend = FakeBackend(self.config)
        port = ModelPort(self.config, backend, meter=CostMeter(1),
                         run_dir=self.run_dir)
        for step in range(3):
            call_id = f"S/01/wake/{step}/0"
            messages = [{"role": "user", "content": f"message {step}"}]
            text = port.complete(call_id, "wake", messages)
            self.calls.append((call_id, messages, text))
        self.original_bytes = self.log_path.read_bytes()

    def replay_port(self) -> ModelPort:
        return ModelPort(
            self.config,
            ReplayBackend(self.log_path),
            meter=CostMeter(0.0),
            run_dir=self.run_dir,
        )

    def test_three_fake_calls_replay_to_the_same_texts(self) -> None:
        port = self.replay_port()
        for call_id, messages, expected in self.calls:
            with self.subTest(call_id=call_id):
                self.assertEqual(port.complete(call_id, "wake", messages), expected)
        self.assertEqual(self.log_path.read_bytes(), self.original_bytes)

    def test_changed_message_is_a_mismatch(self) -> None:
        port = self.replay_port()
        call_id, messages, _ = self.calls[1]
        changed = [{"role": "user", "content": "changed"}]
        with self.assertRaises(ReplayMismatch):
            port.complete(call_id, "wake", changed)

    def test_unknown_call_id_is_missing(self) -> None:
        port = self.replay_port()
        messages = [{"role": "user", "content": "anything"}]
        with self.assertRaises(ReplayMissing):
            port.complete("S/01/wake/99/0", "wake", messages)

    def test_replay_does_not_need_the_network(self) -> None:
        port = self.replay_port()
        with mock.patch("socket.socket", side_effect=AssertionError("network used")):
            for call_id, messages, expected in self.calls:
                self.assertEqual(port.complete(call_id, "wake", messages), expected)

    def test_replay_does_not_update_run_cost_or_call_the_meter(self) -> None:
        before = run.read_run(self.run_dir)
        port = self.replay_port()
        for call_id, messages, _ in self.calls:
            port.complete(call_id, "wake", messages)
        self.assertEqual(run.read_run(self.run_dir)["cost_usd"], before["cost_usd"])
        # A cap of zero would fail immediately if meter.check() were reached.
        self.assertEqual(port.meter.cap_nusd, 0)

    def test_replay_ignores_error_entries(self) -> None:
        writer = log.LogWriter(self.log_path)
        writer.write(1, "wake", 9, "error", {"call_id": "S/01/wake/9/0",
                                             "error": "HTTP 500"})
        backend = ReplayBackend(self.log_path)
        self.assertEqual(len(backend.entries), 3)


if __name__ == "__main__":
    unittest.main()
