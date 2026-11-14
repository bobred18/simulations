from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from sim.core import config as config_module, run
from sim.core.forks import fork
from sim.core.log import read_log
from sim.day.runner import replay_day, run_day
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.night.keys import fragment_draw_id
from sim.world.world import World
from tests.support import make_world_run, run_fake_day

SEED = "5eed0003"


def _seven_days(base: Path) -> Path:
    root = make_world_run(base, run_id="r", seed=SEED)
    for day in range(1, 8):
        run_fake_day(root, day)
    return root


def _run_days(root: Path, fork_id: str, days, registry=None) -> None:
    world = World.load(root)
    config, _hash = config_module.load_run_config(root)
    for day in days:
        backend = FakeBackend(config, registry or day_registry())
        port = ModelPort(config, backend, meter=CostMeter(float("inf")),
                         run_dir=root)
        run_day(root, fork_id, day, port, world)


def _event(root: Path, fork_id: str, day: int):
    entries = read_log(run.day_log_path(run.fork_dir(root, fork_id), day))
    plan = next(entry["payload"] for entry in entries
                if entry["kind"] == "plan")
    return plan.get("event")


def _normalise(state, fork_id: str) -> str:
    data = json.dumps(state, sort_keys=True, ensure_ascii=False)
    data = data.replace(f'"{fork_id}"', '"FORK"')
    data = re.sub(rf'"{re.escape(fork_id)}-(\d\d)-(\d\d)"',
                  r'"FORK-\1-\2"', data)
    # Fragment source refs are call ids, which start with the fork id.
    data = re.sub(rf'"{re.escape(fork_id)}/(\d\d)/', r'"FORK/\1/', data)
    # Twin forks legitimately differ in their own fork settings record.
    data = re.sub(r'"fork_settings":\s*\{[^}]*\}', '"fork_settings":"FORK"', data)
    return data


class ForkTests(unittest.TestCase):
    def test_m2_fragment_draw_id_drops_only_the_fork_prefix(self) -> None:
        self.assertEqual(fragment_draw_id("E-09-02"), "09-02")
        self.assertEqual(fragment_draw_id("E2-09-02"), "09-02")
        self.assertEqual(fragment_draw_id("M01"), "M01")

    def test_the_child_snapshot_is_a_byte_copy(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            record = fork(root, "S", 7, "A", "A")
            self.assertEqual(record["parent"], "S")
            self.assertEqual(record["at_day"], 7)
            self.assertEqual(record["diet"], "A")
            self.assertEqual(record["status"], "ready")
            parent = run.fork_dir(root, "S")
            child = run.fork_dir(root, "A")
            for suffix in ("state.json", "state.sha256"):
                parent_path = parent / f"day-07.{suffix}"
                child_path = child / f"day-07.{suffix}"
                self.assertEqual(parent_path.read_bytes(), child_path.read_bytes())
            written = json.loads((child / "fork.json").read_text(encoding="utf-8"))
            self.assertEqual(written["fork_id"], "A")
            self.assertEqual(written["parent"], "S")
            self.assertEqual(written["at_day"], 7)
            self.assertEqual(written["diet"], "A")
            self.assertIn("A", run.read_run(root)["forks"])

    def test_fork_refuses_an_existing_child_and_a_missing_day(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            fork(root, "S", 7, "A", "A")
            with self.assertRaises(FileExistsError):
                fork(root, "S", 7, "A", "B")
            with self.assertRaises(FileNotFoundError):
                fork(root, "S", 8, "C", "C")
            with self.assertRaises(ValueError):
                fork(root, "S", 7, "X", "A")

    def test_run_day_sets_the_child_fork_id(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            fork(root, "S", 7, "A", "A")
            _run_days(root, "A", [8])
            state = run.read_snapshot(run.fork_dir(root, "A"), 8)
            self.assertEqual(state["fork_id"], "A")
            made = [fragment["id"] for fragment in state["person"]["memory"]
                    if fragment["day"] == 8]
            self.assertTrue(made)
            self.assertTrue(all(item.startswith("A-08-") for item in made))

    def test_a_and_b_pick_different_events_on_days_eight_to_ten(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            fork(root, "S", 7, "A", "A")
            fork(root, "S", 7, "B", "B")
            _run_days(root, "A", [8, 9, 10])
            _run_days(root, "B", [8, 9, 10])
            a_events = [_event(root, "A", day) for day in (8, 9, 10)]
            b_events = [_event(root, "B", day) for day in (8, 9, 10)]
            self.assertEqual(a_events, [None, None, "p_tyre"])
            self.assertEqual(b_events, [None, "p_jar", "p_tyre"])
            self.assertNotEqual(a_events, b_events)

    def test_twin_forks_e_e2_have_the_same_snapshots(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            fork(root, "S", 7, "E", "E")
            fork(root, "S", 7, "E2", "E", twin_of="E")
            _run_days(root, "E", [8, 9, 10])
            _run_days(root, "E2", [8, 9, 10])
            for day in (8, 9, 10):
                first = run.read_snapshot(run.fork_dir(root, "E"), day)
                second = run.read_snapshot(run.fork_dir(root, "E2"), day)
                self.assertEqual(_normalise(first, "E"),
                                 _normalise(second, "E2"), day)

    def test_m2_twin_requests_are_equal_with_an_echoing_strip(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            fork(root, "S", 7, "E", "E")
            fork(root, "S", 7, "E2", "E", twin_of="E")

            def echo_strip(messages, call_id=""):
                return messages[-1]["content"]

            registry = dict(day_registry())
            registry["dream.strip"] = echo_strip
            _run_days(root, "E", [8, 9, 10], registry)
            _run_days(root, "E2", [8, 9, 10], registry)

            def requests(fork_id: str, day: int) -> list[list[str]]:
                entries = read_log(run.day_log_path(
                    run.fork_dir(root, fork_id), day))
                return [
                    [entry["payload"]["call_id"].split("/", 1)[1],
                     entry["payload"]["request_hash"]]
                    for entry in entries if entry["kind"] == "model_call"
                ]

            for day in (8, 9, 10):
                with self.subTest(day=day):
                    first = requests("E", day)
                    self.assertEqual(first, requests("E2", day))
                    self.assertTrue(
                        any("/night/1010/" in call_id
                            for call_id, _hash in first),
                        "the echoing strip must have been called",
                    )

    def test_m4_fork_settings_are_stored_and_a_later_edit_raises(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            fork(root, "S", 7, "A", "A")
            _run_days(root, "A", [8])
            state = run.read_snapshot(run.fork_dir(root, "A"), 8)
            self.assertEqual(state["fork_settings"], {
                "diet": "A", "salt": "", "twin_of": None,
            })
            record = run.read_fork(run.fork_dir(root, "A"))
            record["diet"] = "B"
            run.write_fork(run.fork_dir(root, "A"), record)
            with self.assertRaises(ValueError):
                _run_days(root, "A", [9])

    def test_m4_world_fork_refuses_a_missing_fork_json(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            (run.fork_dir(root, "S") / "fork.json").unlink()
            with self.assertRaises(FileNotFoundError):
                World.load(root).fork("S")

    def test_a_is_unchanged_by_running_b_between_its_days(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            fork(root, "S", 7, "A", "A")
            fork(root, "S", 7, "B", "B")
            alone = Path(name) / "alone"
            shutil.copytree(root, alone)
            _run_days(root, "A", [8])
            _run_days(root, "B", [8])
            _run_days(root, "A", [9])
            _run_days(root, "B", [9])
            _run_days(root, "A", [10])
            _run_days(root, "B", [10])
            _run_days(alone, "A", [8, 9, 10])
            for day in (8, 9, 10):
                interleaved = run.snapshot_path(run.fork_dir(root, "A"), day).read_bytes()
                solo = run.snapshot_path(run.fork_dir(alone, "A"), day).read_bytes()
                self.assertEqual(interleaved, solo, day)

    def test_editing_a_leaves_the_parent_snapshot_and_hash_alone(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            fork(root, "S", 7, "A", "A")
            _run_days(root, "A", [8])
            parent_state = run.snapshot_path(run.fork_dir(root, "S"), 7)
            parent_hash = run.snapshot_hash_path(run.fork_dir(root, "S"), 7)
            before_state = parent_state.read_bytes()
            before_hash = parent_hash.read_bytes()
            child_state = run.snapshot_path(run.fork_dir(root, "A"), 8)
            child_state.write_bytes(b'{"tampered":true}\n')
            self.assertEqual(parent_state.read_bytes(), before_state)
            self.assertEqual(parent_hash.read_bytes(), before_hash)

    def test_replay_of_a_child_day_prints_ok(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = _seven_days(Path(name))
            fork(root, "S", 7, "A", "A")
            _run_days(root, "A", [8])
            world = World.load(root)
            data, hashes = replay_day(root, "A", 8, world)
            stored = run.snapshot_path(run.fork_dir(root, "A"), 8).read_bytes()
            self.assertEqual(data, stored)
            entries = read_log(run.day_log_path(run.fork_dir(root, "A"), 8))
            recorded = [[entry["payload"]["call_id"],
                         entry["payload"]["request_hash"]]
                        for entry in entries if entry["kind"] == "model_call"]
            self.assertEqual(hashes, recorded)


if __name__ == "__main__":
    unittest.main()
