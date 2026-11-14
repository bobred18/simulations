"""The probe runner, I19, the cold store and the week's quiz questions."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import sim
from sim.core import canon, config as config_module, run
from sim.measure import cold as cold_module
from sim.measure import canaries as canaries_module
from sim.measure import probe as probe_module
from sim.measure import sources
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.world.world import World
from tests.support import make_measure_run, run_fake_day


def _port(root: Path) -> tuple[ModelPort, FakeBackend]:
    config, _ = config_module.load_run_config(root)
    backend = FakeBackend(config, day_registry())
    return ModelPort(config, backend, meter=CostMeter(float("inf")),
                     run_dir=root), backend


class ProbeAndI19Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_measure_run(Path(cls.temp.name), "probe")
        for day in (1, 2):
            run_fake_day(cls.root, day)
        cls.world = World.load(cls.root)
        config, _ = config_module.load_run_config(cls.root)
        cls.config = config
        fork = run.fork_dir(cls.root, "S")
        cls.state_before = run.snapshot_path(fork, 2).read_bytes()
        cls.hash_before = run.snapshot_hash_path(fork, 2).read_bytes()
        cls.log_before = run.day_log_path(fork, 2).read_bytes()
        port, cls.backend = _port(cls.root)
        cls.result = probe_module.run_probe(cls.root, "S", 2, port)
        cls.state_after = run.snapshot_path(fork, 2).read_bytes()
        cls.hash_after = run.snapshot_hash_path(fork, 2).read_bytes()
        cls.log_after = run.day_log_path(fork, 2).read_bytes()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_snapshot_bytes_and_hash_are_unchanged(self) -> None:
        self.assertEqual(self.state_before, self.state_after)
        self.assertEqual(self.hash_before, self.hash_after)
        self.assertEqual(canon.sha256_hex(self.state_after),
                         self.hash_after.decode("ascii").strip())

    def test_the_fork_day_log_is_unchanged(self) -> None:
        self.assertEqual(self.log_before, self.log_after)
        self.assertNotIn(b"probe/", self.log_after)

    def test_the_probe_has_its_own_call_log(self) -> None:
        probe_dir = Path(self.result["probe_dir"])
        log = probe_dir / "probe.log.jsonl"
        self.assertTrue(log.is_file())
        text = log.read_text(encoding="utf-8")
        self.assertIn('"purpose":"probe.questionnaire"', text)
        self.assertIn("probe/02/", text)

    def test_the_probe_writes_answers_questionnaire_and_quiz(self) -> None:
        probe_dir = Path(self.result["probe_dir"])
        for name in ("answers.jsonl", "questionnaire.json", "quiz.json",
                     "snapshot.json", "probe.log.jsonl"):
            self.assertTrue((probe_dir / name).is_file(), name)
        self.assertEqual(self.result["quiz"]["total"], 35)  # 25 + 10 week
        self.assertEqual(len(self.result["questionnaire"]["answers"]), 100)
        self.assertEqual(self.result["questionnaire"]["score"][
            "items_answered"], 100)
        self.assertEqual(set(self.result["quiz"]["counts"]),
                         {"kept", "lost", "distorted", "missing"})

    def test_no_day_or_night_source_reads_probes(self) -> None:
        root = Path(sim.__file__).resolve().parent
        offenders: list[str] = []
        for package in ("day", "night"):
            directory = root / package
            for path in sorted(directory.rglob("*.py")):
                if "__pycache__" in path.parts:
                    continue
                if "probes" in path.read_text(encoding="utf-8"):
                    offenders.append(path.relative_to(root).as_posix())
        self.assertEqual(offenders, [])

    def test_week_questions_none_at_day_zero_and_ten_at_day_two(self) -> None:
        day0 = run.read_snapshot(run.fork_dir(self.root, "S"), 0)
        self.assertEqual(
            probe_module.week_questions(day0, 0, self.world, self.config), [])
        state = run.read_snapshot(run.fork_dir(self.root, "S"), 2)
        questions = probe_module.week_questions(
            state, 2, self.world, self.config)
        self.assertEqual(len(questions), 10)
        for row in questions:
            self.assertTrue(row["key"])
            self.assertNotIn(row["key"], row["question"])
            self.assertGreaterEqual(row["fragment_day"], 1)
            self.assertLessEqual(row["fragment_day"], 2)

    def test_a_day_zero_probe_has_only_the_planted_questions(self) -> None:
        fork = run.fork_dir(self.root, "S")
        before = (run.snapshot_path(fork, 0).read_bytes(),
                  run.snapshot_hash_path(fork, 0).read_bytes())
        port, _backend = _port(self.root)
        result = probe_module.run_probe(self.root, "S", 0, port)
        after = (run.snapshot_path(fork, 0).read_bytes(),
                 run.snapshot_hash_path(fork, 0).read_bytes())
        self.assertEqual(before, after)
        self.assertEqual(result["quiz"]["total"], 25)
        self.assertTrue((Path(result["probe_dir"]) / "quiz.json").is_file())

    def test_the_canaries_read_the_week_and_the_probe(self) -> None:
        observations = sources.canary_observations(
            self.root, "S", 1, self.config)
        self.assertTrue(observations["e1_yes"])
        self.assertTrue(observations["e2_yes"])
        self.assertEqual(observations["new_pupils"], 0)
        self.assertEqual(observations["feeling_words_per_1000"], 0.0)
        rows = canaries_module.canary_rows(observations, self.config)
        self.assertIsNotNone(canaries_module.share_healthy(rows))


class ColdStoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_measure_run(Path(cls.temp.name), "cold")
        cls.world = World.load(cls.root)
        config, _ = config_module.load_run_config(cls.root)
        cls.config = config

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_first_write_wins_and_second_call_only_reads(self) -> None:
        port, backend = _port(self.root)
        first = cold_module.ensure_cold_store(
            self.root, port, self.world, self.config)
        calls_after_first = backend.call_count
        q_bytes = cold_module.questionnaire_path(self.root).read_bytes()
        d_bytes = cold_module.diaries_path(self.root).read_bytes()
        second = cold_module.ensure_cold_store(
            self.root, port, self.world, self.config)
        self.assertEqual(backend.call_count, calls_after_first)
        self.assertEqual(q_bytes,
                         cold_module.questionnaire_path(self.root).read_bytes())
        self.assertEqual(d_bytes,
                         cold_module.diaries_path(self.root).read_bytes())
        self.assertEqual(first["diaries"], second["diaries"])
        self.assertEqual(len(second["diaries"]), 10)
        self.assertEqual(len(set(second["diaries"])), 10)
        items = (second["questionnaire"] or {}).get("items") or {}
        self.assertEqual(len(items), 100)
        self.assertIn("cold", cold_module.questionnaire_path(self.root).parts)


if __name__ == "__main__":
    unittest.main()
