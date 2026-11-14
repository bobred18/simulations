from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sim.core import log, run
from sim.core.config import load_config
from sim.model.deepseek import LiveBackend
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.model.types import ModelCallError
from tests.support import make_run_dir

TEST_KEY = "FAKE-API-KEY-THAT-MUST-NOT-LEAK"


class FakeResponse:
    def __init__(self, status: int, payload: dict):
        self.status = status
        self._data = json.dumps(payload).encode("utf-8")
        self.closed = False

    def read(self) -> bytes:
        return self._data

    def close(self) -> None:
        self.closed = True


class FakeOpener:
    def __init__(self, responses: list[FakeResponse]):
        self.responses = list(responses)
        self.requests = []
        self.timeouts = []

    def open(self, req, timeout=None):
        self.requests.append(req)
        self.timeouts.append(timeout)
        return self.responses.pop(0)


def ok_payload() -> dict:
    return {
        "choices": [{"message": {"content": "ready",
                                 "reasoning_content": "A short thought."}}],
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "prompt_cache_hit_tokens": 20,
            "prompt_cache_miss_tokens": 80,
        },
    }


class LiveBackendTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.run_dir = make_run_dir(self.base)
        self.config, _ = load_config()

    def make_port(self, opener: FakeOpener, sleeps: list[float]) -> ModelPort:
        backend = LiveBackend(
            self.config,
            api_key=TEST_KEY,
            opener=opener,
            sleep=lambda seconds: sleeps.append(seconds),
        )
        return ModelPort(self.config, backend, meter=CostMeter(1.0),
                         run_dir=self.run_dir)

    def log_path(self) -> Path:
        return run.day_log_path(run.fork_dir(self.run_dir, "S"), 0)

    def test_500_then_200_logs_one_error_and_one_model_call(self) -> None:
        opener = FakeOpener([FakeResponse(500, {}), FakeResponse(200, ok_payload())])
        sleeps: list[float] = []
        port = self.make_port(opener, sleeps)
        reply = port.complete(
            "S/00/ping/0/0", "ping", [
                {"role": "user", "content": "Reply with the single word: ready"}
            ],
        )
        self.assertEqual(reply, "ready")
        self.assertEqual(sleeps, [2])
        self.assertEqual(opener.timeouts, [120.0, 120.0])
        entries = log.read_log(self.log_path())
        self.assertEqual([entry["kind"] for entry in entries],
                         ["error", "model_call"])
        error = entries[0]["payload"]
        self.assertEqual(error["call_id"], "S/00/ping/0/0")
        self.assertEqual(error["attempt"], 1)
        self.assertEqual(error["error"], "HTTP 500")
        self.assertIsInstance(error["wall_ms"], int)
        payload = entries[1]["payload"]
        self.assertEqual(payload["usage"], {"in": 100, "out": 50, "cache_hit": 20})
        self.assertEqual(payload["response_text"], "ready")
        self.assertEqual(payload["reasoning_text"], "A short thought.")
        self.assertGreater(payload["cost_usd"], 0.0)

    def test_key_never_appears_in_logs_blobs_or_run_json(self) -> None:
        opener = FakeOpener([FakeResponse(500, {}), FakeResponse(200, ok_payload())])
        port = self.make_port(opener, [])
        port.complete(
            "S/00/ping/0/0", "ping",
            [{"role": "user", "content": "Reply with the single word: ready"}],
        )
        contents = b"\n".join(
            path.read_bytes()
            for path in sorted(self.run_dir.rglob("*"))
            if path.is_file()
        )
        self.assertNotIn(TEST_KEY.encode("utf-8"), contents)
        self.assertNotIn(b"Authorization", contents)
        request_blob = log.read_log(self.log_path())[-1]["payload"]["request_blob"]
        blob = (self.run_dir / "blobs" / f"{request_blob}.json").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("Bearer", blob)
        self.assertIn("Reply with the single word: ready", blob)

    def test_final_failure_logs_each_attempt_and_raises(self) -> None:
        opener = FakeOpener([FakeResponse(503, {}) for _ in range(4)])
        sleeps: list[float] = []
        port = self.make_port(opener, sleeps)
        with self.assertRaises(ModelCallError):
            port.complete(
                "S/00/ping/0/0", "ping",
                [{"role": "user", "content": "Reply with the single word: ready"}],
            )
        self.assertEqual(sleeps, [2, 4, 8])
        entries = log.read_log(self.log_path())
        self.assertEqual(len(entries), 4)
        self.assertTrue(all(entry["kind"] == "error" for entry in entries))
        self.assertEqual([entry["payload"]["attempt"] for entry in entries],
                         [1, 2, 3, 4])
        contents = self.log_path().read_bytes()
        self.assertNotIn(TEST_KEY.encode("utf-8"), contents)


if __name__ == "__main__":
    unittest.main()
