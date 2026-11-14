"""The fake cycle end to end, resume, twin, parallel equality and the I17 stop."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from sim.cli import cycle as cycle_cli
from sim.cli.new_run import create_run
from sim.core import canon, config as config_module, log as log_module, run
from sim.core.forks import fork
from sim.day.runner import run_day
from sim.measure import cold as cold_module
from sim.measure import sources
from sim.measure.probe import run_probe
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.world.world import World
from tests import support

HEADINGS = (
    "## Cost and calls by purpose",
    "## Divergence curve and floor",
    "## Persona integrity",
    "## Canary table",
    "## Calibration traces",
    "## Idea funnel",
    "## Day-20 replies",
    "## Lookups",
    "## Town facts created",
    "## Scan hits and parse failures",
    "## judge.near calibration",
    "## Blind sheet",
)


def _cycle(root: Path, *, fake: bool = True, priced: bool = False) -> int:
    args = argparse.Namespace(
        run=str(root), cycle=1, split=2, end=4, jobs=6,
        fake=fake, priced_fake=priced,
    )
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = cycle_cli.command(args)
    if code not in (0, 3, 4):
        raise AssertionError(f"cycle failed ({code}):\n{output.getvalue()}")
    return code


def _model_call_count(root: Path) -> int:
    paths = [
        *(root.glob("forks/*/day-*.log.jsonl")),
        *(root.glob("probes/*/day-*/probe.log.jsonl")),
        root / "cold" / "calls.log.jsonl",
        root / "ideas" / "cycle-01" / "calls.log.jsonl",
    ]
    total = 0
    for path in paths:
        if path.is_file():
            total += sum(1 for entry in log_module.read_log(path)
                         if entry["kind"] == "model_call")
    return total


def _cost_nusd(root: Path) -> int:
    paths = [
        *(root.glob("forks/*/day-*.log.jsonl")),
        *(root.glob("probes/*/day-*/probe.log.jsonl")),
        root / "cold" / "calls.log.jsonl",
        root / "ideas" / "cycle-01" / "calls.log.jsonl",
    ]
    total = 0
    for path in paths:
        if path.is_file():
            total += sum(entry["payload"].get("cost_nusd", 0)
                         for entry in log_module.read_log(path)
                         if entry["kind"] == "model_call")
    return total


def _snapshots(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.glob("forks/*/day-*.state.json"))
    }


def _normalised_log(root: Path, fork_id: str, day: int) -> bytes:
    path = run.day_log_path(run.fork_dir(root, fork_id), day)
    rows = log_module.read_log(path)
    for row in rows:
        # wall_time and wall_ms are recorded for reading and never read back
        # (contracts 2.4); they are the only fields that can differ by timing.
        row["wall_time"] = ""
        if row.get("kind") == "model_call":
            row["payload"]["wall_ms"] = 0
    return b"".join(canon.dumps(row) for row in rows)


class CycleEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.temp.name)
        cls.root = create_run(
            cls.base / "runs", "5eed00b7", 1.0, "b7b-test",
            letters_dir=support.FIXTURES / "letters")
        cls.code = _cycle(cls.root)
        if cls.code != 0:
            raise AssertionError(f"cycle exited {cls.code}")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_the_cycle_wrote_seven_forks_and_a_report(self) -> None:
        self.assertEqual(self.code, 0)
        record = run.read_run(self.root)
        self.assertEqual(record["status"], "done")
        self.assertEqual(record["cost_nusd"], 0)
        self.assertEqual(sorted(record["forks"]),
                         ["A", "B", "C", "D", "E", "E2", "S"])
        for fork_id in ("A", "B", "C", "D", "E", "E2"):
            self.assertTrue((self.root / "forks" / fork_id).is_dir())
            for day in (3, 4):
                self.assertTrue(run.snapshot_path(
                    run.fork_dir(self.root, fork_id), day).is_file())
        self.assertTrue((self.root / "report" / "cycle-01" / "report.md").is_file())
        self.assertTrue(
            (self.root / "report" / "cycle-01" / "blind_sheet.md").is_file())
        self.assertTrue((self.root / "ideas" / "cycle-01").is_dir())

    def test_the_twin_e2_is_e_with_the_empty_salt(self) -> None:
        record = run.read_fork(run.fork_dir(self.root, "E2"))
        self.assertEqual(record["diet"], "E")
        self.assertEqual(record["salt"], "")
        self.assertEqual(record["twin_of"], "E")
        self.assertEqual(record["at_day"], 2)
        self.assertEqual(record["parent"], "S")

    def test_report_has_every_section_and_the_cost_matches(self) -> None:
        text = (self.root / "report" / "cycle-01" / "report.md").read_text(
            encoding="utf-8")
        for heading in HEADINGS:
            with self.subTest(heading=heading):
                self.assertIn(heading, text)
        cost = _cost_nusd(self.root)
        self.assertEqual(cost, run.read_run(self.root)["cost_nusd"])
        self.assertIn(f"Cost accounted: {cost} nusd", text)
        self.assertIn("match: yes", text)
        self.assertIn("[blind sheet](blind_sheet.md)", text)
        self.assertNotIn("blind_key", text)

    def test_a_second_cycle_makes_no_call_and_no_snapshot(self) -> None:
        before_calls = _model_call_count(self.root)
        before_snapshots = _snapshots(self.root)
        code = _cycle(self.root)
        self.assertEqual(code, 0)
        self.assertEqual(_model_call_count(self.root), before_calls)
        self.assertEqual(_snapshots(self.root), before_snapshots)
        self.assertEqual(run.read_run(self.root)["status"], "done")

    def test_fork_a_is_the_same_alone_as_in_the_parallel_cycle(self) -> None:
        solo = create_run(
            self.base / "runs", "5eed00b7", 1.0, "b7b-solo",
            letters_dir=support.FIXTURES / "letters")
        support.run_fake_day(solo, 1)
        support.run_fake_day(solo, 2)
        fork(solo, "S", 2, "A", "A")
        support.run_fake_day(solo, 3, fork="A")
        support.run_fake_day(solo, 4, fork="A")
        for day in (3, 4):
            parallel = run.snapshot_path(run.fork_dir(self.root, "A"), day)
            alone = run.snapshot_path(run.fork_dir(solo, "A"), day)
            self.assertEqual(parallel.read_bytes(), alone.read_bytes(), day)
            self.assertEqual(_normalised_log(self.root, "A", day),
                             _normalised_log(solo, "A", day), day)


class CycleBudgetStopTests(unittest.TestCase):
    def test_i17_cap_stop_keeps_the_last_complete_day_and_writes_a_report(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = create_run(
                Path(temp) / "runs", "5eed00c1", 1.0, "b7b-cap",
                letters_dir=support.FIXTURES / "letters")
            config, _ = config_module.load_run_config(root)
            world = World.load(root)
            record = run.read_run(root)
            backend = FakeBackend(config, day_registry(), priced=True)
            port = ModelPort(
                config, backend,
                meter=CostMeter(float(record["budget_usd"]),
                                spent_nusd=int(record.get("cost_nusd", 0))),
                run_dir=root)
            for day in (1, 2):
                run_day(root, "S", day, port, world)
            run_probe(root, "S", 0, port)
            run_probe(root, "S", 2, port)
            cold_module.ensure_cold_store(root, port, world, config)
            self.assertGreater(run.read_cost(root), 100_000)

            def cap(record: dict) -> None:
                record["budget_usd"] = 0.0001

            run.update_run(root, cap)
            self.assertEqual(_cycle(root, priced=True), 3)
            record = run.read_run(root)
            self.assertEqual(record["status"], "stopped_budget")
            self.assertTrue(run.snapshot_path(
                run.fork_dir(root, "S"), 2).is_file())
            self.assertFalse(run.snapshot_path(
                run.fork_dir(root, "S"), 3).is_file())
            # The forks exist (made from the complete day 2), but no child
            # could run day 3: each exits 3 before its first call.
            self.assertTrue((root / "forks" / "A").is_dir())
            self.assertFalse(run.snapshot_path(
                run.fork_dir(root, "A"), 3).is_file())
            child_log = (root / "report" / "cycle-01" / "logs" /
                         "A.txt").read_text(encoding="utf-8")
            self.assertIn("budget stopped", child_log)
            report = root / "report" / "cycle-01" / "report.md"
            self.assertTrue(report.is_file())
            text = report.read_text(encoding="utf-8")
            self.assertIn("stopped", text.lower())
            self.assertEqual(_cost_nusd(root), run.read_cost(root))




class ReportCostLogsTest(unittest.TestCase):
    """run.json counts the whole run, so the report reads every call log."""

    def test_every_cycle_and_the_near_calibration_are_counted(self) -> None:
        from sim.cycle.report import _cycle_logs

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wanted = [
                root / "ideas" / "cycle-01" / "calls.log.jsonl",
                root / "ideas" / "cycle-02" / "calls.log.jsonl",
                root / "ideas" / "near_calibration.log.jsonl",
                root / "cold" / "calls.log.jsonl",
            ]
            for path in wanted:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"")
            listed = {path for _source, _fork, path in _cycle_logs(root, 2)}
            self.assertEqual(listed, set(wanted))


if __name__ == "__main__":
    unittest.main()
