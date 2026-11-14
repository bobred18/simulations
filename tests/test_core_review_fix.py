"""Regression tests for the core-review findings B1, M1, M3 and the minors."""

from __future__ import annotations

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from sim.core import canon, config as config_module, run
from sim.day import slots
from sim.day.runner import DrawMismatch, MemoryLogWriter, replay_day, run_day
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.model.replay import ReplayBackend
from sim.night import body, dream, night
from sim.world.world import World
from tests.support import log_entries, make_world_run, run_fake_day

CONFIG, _HASH = config_module.load_config(None)


class _Draws:
    def __init__(self, values=None):
        self.values = dict(values or {})
        self.keys: list[str] = []

    def life(self, key, used_for, beat="plan", step=0):
        self.keys.append(key)
        return self.values.get(key, 0.9)


def _port(root: Path) -> ModelPort:
    config, _ = config_module.load_run_config(root)
    return ModelPort(config, FakeBackend(config, day_registry()),
                     meter=CostMeter(float("inf")), run_dir=root)


class CoreReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name), seed="5eed0007")
        run_fake_day(cls.root, 1)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def copy_run(self, name: str) -> Path:
        target = Path(name) / "run"
        shutil.copytree(self.root, target)
        return target

    def _run_day(self, root: Path, day: int):
        return run_day(root, "S", day, _port(root), World.load(root))

    def test_b1_a_rerun_day_rotates_the_aborted_log_and_replays(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = self.copy_run(name)
            registry = dict(day_registry())

            def stop(messages, call_id=""):
                raise RuntimeError("stopped at the fragmenter")

            registry["fragmenter"] = stop
            with self.assertRaises(RuntimeError):
                run_fake_day(root, 2, registry=registry)
            fork = run.fork_dir(root, "S")
            self.assertGreater(
                run.day_log_path(fork, 2).stat().st_size, 0)
            run_fake_day(root, 2)
            aborted = sorted(path.name for path in
                             fork.glob("day-02.aborted-*.jsonl"))
            self.assertEqual(aborted, ["day-02.aborted-0.jsonl"])
            entries = log_entries(root, 2)
            self.assertEqual(
                len([entry for entry in entries if entry["kind"] == "plan"]), 1)
            call_ids = [entry["payload"]["call_id"] for entry in entries
                        if entry["kind"] == "model_call"]
            self.assertEqual(len(call_ids), len(set(call_ids)))
            data, _hashes = replay_day(root, "S", 2, World.load(root))
            stored = run.snapshot_path(fork, 2).read_bytes()
            self.assertEqual(data, stored)

    def test_b1_a_second_model_call_with_the_same_id_raises(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            entries = log_entries(self.root, 1)
            duplicate = copy.deepcopy(
                next(entry for entry in entries
                     if entry["kind"] == "model_call"))
            duplicate["seq"] = entries[-1]["seq"] + 1
            path = Path(name) / "duplicate.jsonl"
            path.write_bytes(b"".join(
                canon.dumps(entry) for entry in entries + [duplicate]))
            with self.assertRaises(ValueError):
                ReplayBackend(path)

    def test_m1_editing_world_noise_makes_run_and_replay_raise(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = self.copy_run(name)
            with (root / "world" / "noise.txt").open("ab") as handle:
                handle.write(b"a new noise word\n")
            with self.assertRaises(run.VersionMismatch):
                self._run_day(root, 2)
            with self.assertRaises(run.VersionMismatch):
                replay_day(root, "S", 1, World.load(root))

    def test_m1_editing_world_config_makes_run_and_replay_raise(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = self.copy_run(name)
            path = root / "world" / "config.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["window_open_p"] = 0.31
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(run.VersionMismatch):
                self._run_day(root, 2)
            with self.assertRaises(run.VersionMismatch):
                replay_day(root, "S", 1, World.load(root))

    def test_m1_an_untouched_run_passes_and_replays(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = self.copy_run(name)
            self._run_day(root, 2)
            data, _hashes = replay_day(root, "S", 2, World.load(root))
            stored = run.snapshot_path(run.fork_dir(root, "S"), 2).read_bytes()
            self.assertEqual(data, stored)

    def test_m3_world_load_refuses_a_missing_config(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = self.copy_run(name)
            (root / "world" / "config.json").unlink()
            with self.assertRaises(FileNotFoundError):
                World.load(root)

    def test_m8_a_tampered_draw_u_makes_replay_raise(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = self.copy_run(name)
            self._run_day(root, 2)
            path = run.day_log_path(run.fork_dir(root, "S"), 2)
            entries = log_entries(root, 2)
            draw = next(entry for entry in entries
                        if entry["kind"] == "draw")
            draw["payload"]["u"] = (float(draw["payload"]["u"]) + 0.25) % 1.0
            path.write_bytes(b"".join(
                canon.dumps(entry) for entry in entries))
            with self.assertRaises(DrawMismatch):
                replay_day(root, "S", 2, World.load(root))


class DreamLengthTests(unittest.TestCase):
    def test_m3_the_dream_slot_cuts_instead_of_rendering_nothing(self) -> None:
        for count, expected in ((20, 20), (55, 54), (200, 54)):
            with self.subTest(words=count):
                text = " ".join(f"w{index}" for index in range(count))
                rendered = slots.dream({"next_morning": {"dream": text}})
                heading, kept = rendered.split("\n", 1)
                self.assertEqual(heading, slots.DREAM_HEADING)
                self.assertEqual(len(kept.split()), expected)
                self.assertLessEqual(len(rendered.split()), slots.BUDGET["dream"])

    def test_m3_an_empty_dream_still_renders_the_nothing_line(self) -> None:
        self.assertEqual(slots.dream({"next_morning": {"dream": "   "}}),
                         slots.DREAM_NOTHING)

    def test_m3_recombine_and_stored_dream_are_capped(self) -> None:
        long_text = " ".join(f"word{index}" for index in range(200))
        world = SimpleNamespace(render_prompt=lambda purpose, values: [
            {"role": "user", "content": "dream"}])

        class Port:
            def complete(self, call_id, purpose, messages):
                return long_text

        full, _call_id = dream._recombine(world, Port(), "S", 1, "", [])
        self.assertEqual(len(full.split()), dream.MAX_RECOMBINE_WORDS)

        sentence = " ".join(["word"] * 20) + "."
        draws = _Draws({"dream:1:forget": 0.9, "dream:1:keep": 1.0,
                        "dream:1:start": 0.0})
        kept = dream._degrade(" ".join([sentence] * 10), 1, 6.0, draws, CONFIG)
        self.assertIsNotNone(kept)
        self.assertEqual(len(kept.split()), dream.MAX_DREAM_FRAGMENT_WORDS)


class PeopleCapTests(unittest.TestCase):
    def test_m9_the_people_slot_holds_at_most_three(self) -> None:
        world = SimpleNamespace(people={
            f"p{index}": {"name": f"Name{index}", "age": 40 + index,
                          "where": "Borki"}
            for index in range(1, 5)
        })
        state = {"day": 9, "person": {"relationships": {}}}
        rendered = slots.people(state, world, ["p1", "p2", "p3", "p4"], day=9)
        self.assertEqual(len(rendered.splitlines()), 3)


class NightNitTests(unittest.TestCase):
    def test_n1_tensions_under_00005_snap_to_zero(self) -> None:
        state = schema_state()
        relationship = state["person"]["relationships"]["weronika"]
        relationship["tension"] = 0.0004
        relationship["hidden_tension"] = 0.0004
        world = SimpleNamespace(config=CONFIG)
        night._relationships(state, 1, world, MemoryLogWriter())
        self.assertEqual(relationship["tension"], 0.0)
        self.assertEqual(relationship["hidden_tension"], 0.0)

    def test_n2_sentences_split_after_a_bang(self) -> None:
        draws = _Draws({"dream:1:forget": 0.9, "dream:1:keep": 1.0,
                        "dream:1:start": 0.0})
        kept = dream._degrade(
            "Alpha beta gamma! Delta epsilon zeta! Eta theta iota! "
            "Kappa lambda mu!", 1, 6.0, draws, CONFIG)
        self.assertEqual(kept, "Alpha beta gamma! Delta")

    def test_n5_compute_body_never_reads_the_stale_window_flag(self) -> None:
        class NoWindowRead(dict):
            def get(self, key, default=None):
                if key == "window_open":
                    raise AssertionError("stale window_open was read")
                return super().get(key, default)

        state = schema_state()
        state["person"]["flags"] = NoWindowRead(
            {"rio_ok": True, "works_at_wiraz": True})
        world = SimpleNamespace(config=CONFIG, root_seed="5eed0007")
        with mock.patch.object(body, "marek_home_tonight", return_value=False):
            values = body.compute_body(state, 1, world, _Draws(), CONFIG, [])
        self.assertFalse(values["window_open"])


def schema_state():
    from sim.core import schema

    return schema.fixture_fork_state()


if __name__ == "__main__":
    unittest.main()
