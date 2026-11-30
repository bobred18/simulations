from __future__ import annotations

import errno
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sim.core import blobs, canon, log, run
from sim.core.config import load_config
from sim.model.fake import FakeBackend
from sim.model.meter import CostMeter
from sim.model.port import ModelPort, ToolsRefused
from tests.support import make_run_dir


class PortTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.run_dir = make_run_dir(self.base)
        self.config, _ = load_config()

    def port(self, backend: FakeBackend, meter: CostMeter | None = None) -> ModelPort:
        return ModelPort(
            self.config,
            backend,
            meter=meter or CostMeter(1.0),
            run_dir=self.run_dir,
        )

    def log_path(self, day: int = 1) -> Path:
        return run.day_log_path(run.fork_dir(self.run_dir, "S"), day)

    def test_logged_entry_has_every_3_13_field_and_request_blob(self) -> None:
        backend = FakeBackend(self.config)
        port = self.port(backend)
        messages = [{"role": "user", "content": "one two three"}]
        reply = port.complete("S/01/wake/0/0", "wake", messages)
        self.assertEqual(reply, "FAKE:wake:" + canon.canonical_hash({
            "model": "deepseek-flash",
            "params": {"temperature": 0.7, "max_tokens": 4096,
                       "thinking": {"type": "disabled"}},
            "messages": messages,
        })[:8])
        entries = log.read_log(self.log_path())
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        payload = entry["payload"]
        required = {
            "call_id", "purpose", "model", "params", "request_blob",
            "request_hash", "response_text", "usage", "cost_usd", "cost_nusd", "wall_ms",
        }
        self.assertEqual(set(payload), required)
        self.assertEqual(entry["kind"], "model_call")
        self.assertEqual(entry["day"], 1)
        self.assertEqual(entry["beat"], "wake")
        self.assertEqual(entry["step"], 0)
        self.assertEqual(payload["purpose"], "wake")
        self.assertEqual(payload["model"], "deepseek-flash")
        self.assertEqual(payload["usage"], {"in": 3, "out": 1, "cache_hit": 0})
        self.assertEqual(payload["cost_usd"], 0.0)
        self.assertIsInstance(payload["wall_ms"], int)
        request = blobs.get(self.run_dir, payload["request_blob"])
        self.assertEqual(request, {
            "model": "deepseek-flash",
            "params": {"temperature": 0.7, "max_tokens": 4096,
                       "thinking": {"type": "disabled"}},
            "messages": messages,
        })
        self.assertEqual(payload["request_hash"], canon.canonical_hash(request))
        self.assertEqual(payload["request_blob"], payload["request_hash"])
        self.assertEqual(backend.call_count, 1)

    def test_purpose_fallback_and_param_merge(self) -> None:
        config = json.loads(json.dumps(self.config))
        config["purposes"] = {
            "default": {"model": "deepseek-flash",
                        "params": {"temperature": 0.1, "max_tokens": 32}},
        }
        backend = FakeBackend(config)
        port = ModelPort(config, backend, meter=CostMeter(1), run_dir=self.run_dir)
        port.complete(
            "S/01/wake/1/0", "a-purpose-not-named", [{"role": "user", "content": "x"}],
            {"temperature": 0.9, "top_p": 0.5},
        )
        payload = log.read_log(self.log_path())[0]["payload"]
        self.assertEqual(payload["model"], "deepseek-flash")
        self.assertEqual(payload["params"],
                         {"temperature": 0.9, "max_tokens": 32, "top_p": 0.5})

    def test_custom_fake_registry_and_determinism(self) -> None:
        calls = []

        def wake(messages):
            calls.append(messages)
            return "It is raining."

        backend = FakeBackend(self.config, registry={"wake": wake})
        port = self.port(backend)
        messages = [{"role": "user", "content": "morning"}]
        self.assertEqual(port.complete("S/01/wake/0/0", "wake", messages),
                         "It is raining.")
        self.assertEqual(calls, [messages])
        second = FakeBackend(self.config)
        other = self.port(second)
        self.assertEqual(
            other.complete("S/01/wake/0/0", "wake", messages),
            "FAKE:wake:" + canon.canonical_hash({
                "model": "deepseek-flash",
                "params": {"temperature": 0.7, "max_tokens": 4096,
                           "thinking": {"type": "disabled"}},
                "messages": messages,
            })[:8],
        )

    def test_request_hash_is_stable_across_runs(self) -> None:
        messages = [{"role": "user", "content": "stable"}]
        hashes = []
        for run_id in ("a", "b"):
            root = make_run_dir(self.base, run_id=run_id)
            port = ModelPort(self.config, FakeBackend(self.config),
                             meter=CostMeter(1), run_dir=root)
            port.complete("S/01/wake/0/0", "wake", messages)
            entry = log.read_log(
                run.day_log_path(run.fork_dir(root, "S"), 1)
            )[0]
            hashes.append(entry["payload"]["request_hash"])
        self.assertEqual(hashes[0], hashes[1])

    def test_tools_tool_choice_and_functions_are_refused(self) -> None:
        backend = FakeBackend(self.config)
        meter = CostMeter(0.0)
        port = self.port(backend, meter)
        base = [{"role": "user", "content": "hello"}]
        cases = [
            ("params-tools", base, {"tools": []}),
            ("params-choice", base, {"tool_choice": "auto"}),
            ("params-functions", base, {"functions": []}),
            ("nested", base, {"extra_body": {"tools": []}}),
            ("message", [{"role": "user", "content": "hello", "tools": []}], None),
        ]
        for label, messages, params in cases:
            with self.subTest(label=label):
                with self.assertRaises(ToolsRefused):
                    port.complete("S/01/wake/0/0", "wake", messages, params)
        self.assertEqual(backend.call_count, 0)
        self.assertEqual(meter.spent_nusd, 0)
        self.assertFalse(self.log_path().exists())

    def test_i17_fake_calls_cost_and_meter_agree(self) -> None:
        backend = FakeBackend(self.config, priced=True)
        meter = CostMeter(1.0)
        port = self.port(backend, meter)
        words = " ".join(["word"] * 1000)
        messages = [{"role": "user", "content": words}]
        for step in range(3):
            port.complete(f"S/01/wake/{step}/0", "wake", messages)
        entries = log.read_log(self.log_path())
        model_calls = [entry for entry in entries if entry["kind"] == "model_call"]
        self.assertEqual(len(model_calls), backend.call_count)
        self.assertEqual(len(model_calls), 3)
        summed = sum(entry["payload"]["cost_nusd"] for entry in model_calls)
        self.assertEqual(summed, meter.spent_nusd)
        self.assertGreater(summed, 0)
        record = run.read_run(self.run_dir)
        self.assertEqual(record["cost_nusd"], meter.spent_nusd)

    def test_existing_run_is_charged_when_stat_races_with_replacement(self) -> None:
        run.add_cost(self.run_dir, 123)
        port = self.port(FakeBackend(self.config, priced=True))
        record_path = self.run_dir / "run.json"
        original_stat = Path.stat

        def stat(path, **kwargs):
            if path == record_path:
                raise FileNotFoundError(errno.ENOENT, "No such file", record_path)
            return original_stat(path, **kwargs)

        with patch.object(Path, "stat", stat):
            port.complete("S/01/wake/0/0", "wake", [{"role": "user", "content": "hello"}])
        charge = log.read_log(self.log_path())[0]["payload"]["cost_nusd"]
        self.assertGreater(charge, 0)
        self.assertEqual(run.read_cost(self.run_dir), 123 + charge)
        self.assertEqual(port.meter.spent_nusd, 123 + charge)

    def test_fake_usage_counts_words(self) -> None:
        backend = FakeBackend(
            self.config,
            registry={"wake": lambda messages: "one two three four"},
        )
        port = self.port(backend)
        port.complete(
            "S/01/wake/0/0", "wake",
            [{"role": "system", "content": "a b"},
             {"role": "user", "content": "c d e"}],
        )
        usage = log.read_log(self.log_path())[0]["payload"]["usage"]
        self.assertEqual(usage, {"in": 5, "out": 4, "cache_hit": 0})


if __name__ == "__main__":
    unittest.main()
