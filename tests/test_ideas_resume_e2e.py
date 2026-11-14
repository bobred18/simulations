"""Resume, the I9 empty week, I18, and a short fake run to a blind sheet."""

from __future__ import annotations

import ast
import inspect
import json
import pkgutil
import tempfile
import unittest
from pathlib import Path

import sim.ideas
from sim.core import config as config_module
from sim.core.forks import fork as create_fork
from sim.ideas.runner import run_cycle
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.model.types import Generation
from tests import support

FORKS = (("A", "A", None), ("E", "E", None), ("E2", "E", "E"))


def _short_run(directory: Path, *, forks: bool = False) -> Path:
    root = support.make_measure_run(directory, run_id="ideas")
    support.run_fake_day(root, 1)
    support.run_fake_day(root, 2)
    if forks:
        for child, diet, twin in FORKS:
            create_fork(root, "S", 2, child, diet, "", twin)
        for child, _diet, _twin in FORKS:
            support.run_fake_day(root, 3, fork=child)
            support.run_fake_day(root, 4, fork=child)
    return root


def _port(root: Path, backend: FakeBackend) -> ModelPort:
    config, _ = config_module.load_run_config(root)
    return ModelPort(config, backend, meter=CostMeter(float("inf")),
                     run_dir=root)


class ScriptedBackend:
    mode = "fake"

    def __init__(self) -> None:
        self.call_count = 0
        self.purposes: list[str] = []

    def complete(self, *, call_id: str, purpose: str, request: dict,
                 request_hash: str, on_error=None, **_kwargs) -> Generation:
        self.call_count += 1
        self.purposes.append(purpose)
        if purpose == "harvest.collide":
            text = "NOTHING"
        elif purpose == "harvest.scan":
            text = "NONE"
        else:
            text = "NONE"
        return Generation(text=text, usage={"in": 1, "out": 1, "cache_hit": 0},
                          cost_usd=0.0)


class EmptyWeekTests(unittest.TestCase):
    def test_none_and_nothing_give_zero_sparks_and_the_pipeline_completes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _short_run(Path(directory))
            backend = ScriptedBackend()
            config, _ = config_module.load_run_config(root)
            port = ModelPort(config, backend, meter=CostMeter(float("inf")),
                             run_dir=root)
            summary = run_cycle(root, 1, 2, port)
            self.assertEqual(summary["sparks"], 0)
            self.assertEqual(summary["baseline_count"], 0)
            self.assertEqual(summary["baseline_made"], 0)
            self.assertEqual(summary["sheet_rows"], 0)
            self.assertTrue(backend.call_count >= 2)
            self.assertTrue(set(backend.purposes) <= {"harvest.scan",
                                                       "harvest.collide"})
            key = root / "report" / "cycle-01" / "blind_key.json"
            payload = json.loads(key.read_text(encoding="utf-8"))
            self.assertTrue(payload["_shortfall"]["note"])

    def test_no_template_contains_at_least_one(self) -> None:
        path = support.REPO / "world_src" / "prompts.json"
        text = path.read_text(encoding="utf-8").lower()
        self.assertNotIn("at least one", text)


class OfflineTests(unittest.TestCase):
    def test_public_functions_take_no_fetch_port(self) -> None:
        modules = [sim.ideas]
        for info in pkgutil.iter_modules(sim.ideas.__path__, "sim.ideas."):
            modules.append(__import__(info.name, fromlist=["x"]))
        offenders: list[str] = []
        for module in modules:
            for name, value in vars(module).items():
                if name.startswith("_") or not inspect.isfunction(value):
                    continue
                if value.__module__ != module.__name__:
                    continue
                for parameter in inspect.signature(value).parameters.values():
                    if "fetch" in parameter.name.lower():
                        offenders.append(f"{module.__name__}.{name}")
        self.assertEqual(offenders, [])

    def test_import_scan_finds_no_web_module(self) -> None:
        root = Path(sim.ideas.__file__).resolve().parent
        forbidden = {"socket", "ssl", "http", "urllib"}
        offenders: list[str] = []
        for path in sorted(root.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            modules: list[str] = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules.append(node.module)
            for module in modules:
                roots = module.split(".")
                if module.startswith("sim.room") or \
                        roots[0] in forbidden:
                    offenders.append(f"{path.name}: {module}")
        self.assertEqual(offenders, [])


class ResumeAndEndToEndTests(unittest.TestCase):
    def test_second_run_makes_no_new_model_calls(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _short_run(Path(directory))
            config, _ = config_module.load_run_config(root)
            first = FakeBackend(config, day_registry())
            run_cycle(root, 1, 2, _port(root, first))
            self.assertGreater(first.call_count, 0)
            second = FakeBackend(config, day_registry())
            summary = run_cycle(root, 1, 2, _port(root, second))
            self.assertEqual(second.call_count, 0)
            self.assertGreater(summary["sparks"], 0)

    def test_short_fake_run_reaches_a_blind_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _short_run(Path(directory), forks=True)
            config, _ = config_module.load_run_config(root)
            backend = FakeBackend(config, day_registry())
            summary = run_cycle(root, 1, 2, _port(root, backend))
            self.assertGreater(summary["sparks"], 0)
            rows = [json.loads(line) for line in
                    (root / "ideas" / "cycle-01" / "sparks.jsonl")
                    .read_text(encoding="utf-8").splitlines() if line.strip()]
            origins = {row["origin"] for row in rows}
            self.assertIn("in_life", origins)
            self.assertIn("harvested", origins)
            self.assertIn("baseline", origins)
            self.assertTrue(any(row["status"] == "lensed" for row in rows))
            self.assertFalse(any(row["fork"] == "E2" for row in rows))
            life = [row for row in rows
                    if row["origin"] in ("in_life", "harvested")
                    and row["fork"] != "E2"]
            self.assertEqual(summary["baseline_count"], len(life))
            self.assertEqual(summary["baseline_made"], len(life))
            sheet = root / "report" / "cycle-01" / "blind_sheet.md"
            self.assertTrue(sheet.is_file())
            self.assertTrue(sheet.read_text(encoding="utf-8").strip())
            key = json.loads((root / "report" / "cycle-01" / "blind_key.json")
                             .read_text(encoding="utf-8"))
            self.assertEqual(len(key) - 1, summary["sheet_rows"])
            self.assertFalse(any(
                (value or {}).get("fork") == "E2"
                for name, value in key.items() if name != "_shortfall"))


if __name__ == "__main__":
    unittest.main()
