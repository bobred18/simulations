"""The run-wide fact store (contracts 2.1, 7.6; I3, I5, I15; B4c choice 3)."""

from __future__ import annotations

import multiprocessing
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from sim.core import canon, run
from sim.core.forks import fork as create_fork
from sim.day.runner import MemoryLogWriter
from sim.world import facts
from sim.world.world import World
from tests.support import make_b4c_run, run_fake_day

ENTITY = "rynek"
ATTRIBUTE = "hours"


class StaticPort:
    """A model port that returns one fixed answer and records the requests."""

    def __init__(self, text: str, mode: str = "fake", delay: float = 0.0):
        self.text = text
        self.backend = SimpleNamespace(mode=mode)
        self.delay = delay
        self.requests: list[list[dict[str, str]]] = []

    def complete(self, call_id: str, purpose: str,
                 messages: list[dict[str, str]], **_kwargs) -> str:
        self.requests.append(messages)
        if self.delay:
            time.sleep(self.delay)
        return self.text


def _context(root: Path, world: World, port: StaticPort, fork_id: str = "S",
             day: int = 1) -> tuple[facts.FactContext, MemoryLogWriter]:
    log = MemoryLogWriter()
    context = facts.FactContext(run_dir=root, world=world, port=port, log=log,
                                fork_id=fork_id, day=day, beat="world",
                                step=0)
    return context, log


def _fact_entries(log: MemoryLogWriter) -> list[dict]:
    return [entry["payload"] for entry in log.entries
            if entry["kind"] == "fact"]


def _race_worker(run_dir: str, entity: str, attribute: str, text: str,
                 queue: object) -> None:
    """One spawned process: ask the same key and report what it got."""
    root = Path(run_dir)
    world = World.load(root)
    port = StaticPort(text, delay=0.2)
    context, log = _context(root, world, port)
    try:
        row = facts.town_fact(context, entity, attribute, "When does it open?")
    except Exception as exc:  # pragma: no cover - reported to the parent
        queue.put({"error": f"{type(exc).__name__}: {exc}"})
        return
    entries = _fact_entries(log)
    queue.put({
        "text": row["text"],
        "fact_id": row["fact_id"],
        "created": entries[0]["created"] if entries else None,
    })


class FactIdTests(unittest.TestCase):
    def test_the_id_is_derived_from_the_key_only(self) -> None:
        self.assertEqual(facts.fact_id("rynek", "hours"),
                         facts.fact_id("rynek", "hours"))
        self.assertNotEqual(facts.fact_id("rynek", "hours"),
                            facts.fact_id("rynek", "owner"))
        self.assertRegex(facts.fact_id("rynek", "hours"), r"^f_[0-9a-f]{12}$")


class TownFactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_b4c_run(Path(cls.temp.name), run_id="facts",
                                seed="5eed0008")
        cls.world = World.load(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_new_run_writes_the_store(self) -> None:
        self.assertTrue(facts.store_path(self.root).is_file())
        store = facts.FactStore(facts.store_path(self.root), read_only=True)
        try:
            table = store.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "AND name = 'facts'").fetchone()
            self.assertIsNotNone(table)
        finally:
            store.close()

    def test_first_write_then_read_returns_the_stored_row(self) -> None:
        path = facts.store_path(self.root)
        store = facts.FactStore(path)
        try:
            store.connection.execute("DELETE FROM facts")
        finally:
            store.close()
        first_port = StaticPort("It opens at six.\nA second line is dropped.")
        context, log = _context(self.root, self.world, first_port)
        row = facts.town_fact(context, ENTITY, ATTRIBUTE, "When does it open?")
        self.assertEqual(row["text"], "It opens at six.")
        self.assertEqual(row["source"], "invented")
        self.assertEqual(row["entity"], ENTITY)
        self.assertEqual(row["attribute"], ATTRIBUTE)
        self.assertEqual(row["status"], "kept")
        self.assertEqual(row["created_fork"], "S")
        self.assertEqual(row["created_day"], 1)
        self.assertTrue(_fact_entries(log)[0]["created"])
        self.assertEqual(len(first_port.requests), 1)

        second_port = StaticPort("It never opens.")
        context2, log2 = _context(self.root, self.world, second_port, fork_id="A")
        again = facts.town_fact(context2, ENTITY, ATTRIBUTE, "When does it open?")
        self.assertEqual(again, row)
        self.assertEqual(second_port.requests, [])
        self.assertEqual(_fact_entries(log2)[0]["fact_id"], row["fact_id"])
        self.assertFalse(_fact_entries(log2)[0]["created"])

    def test_text_is_cut_to_40_words(self) -> None:
        port = StaticPort(" ".join(["word"] * 60))
        context, _log = _context(self.root, self.world, port, fork_id="A")
        row = facts.town_fact(context, "zabka", "hours", "When?")
        self.assertEqual(len(row["text"].split()), 40)

    def test_stored_facts_reach_the_next_question_on_the_same_entity(self) -> None:
        port = StaticPort("The Rynek has thirty-eight places.")
        context, _log = _context(self.root, self.world, port, fork_id="A")
        facts.town_fact(context, ENTITY, "address", "Where is it?")
        port2 = StaticPort("The town hall keeps the register.")
        context2, _log2 = _context(self.root, self.world, port2, fork_id="A")
        facts.town_fact(context2, ENTITY, "owner", "Who runs it?")
        request = port2.requests[0]
        text = "\n".join(message["content"] for message in request)
        self.assertIn("The Rynek has thirty-eight places.", text)
        self.assertIn("The card:", text)
        self.assertIn("A rectangle, repaved in 2012", text)

    def test_new_slug_has_no_index_card(self) -> None:
        port = StaticPort("A new fact about a new place.")
        context, _log = _context(self.root, self.world, port, fork_id="A")
        row = facts.town_fact(context, "new:shed", "owner", "Who owns the shed?")
        self.assertTrue(row["fact_id"].startswith("f_"))
        text = "\n".join(message["content"] for message in port.requests[0])
        self.assertNotIn("A rectangle", text)

    def test_unknown_entity_is_refused(self) -> None:
        port = StaticPort("No.")
        context, _log = _context(self.root, self.world, port, fork_id="A")
        with self.assertRaises(facts.FactError):
            facts.town_fact(context, "atlantis", "hours", "When?")
        self.assertEqual(port.requests, [])

    def test_empty_answer_is_refused(self) -> None:
        port = StaticPort("   ")
        context, _log = _context(self.root, self.world, port, fork_id="B")
        with self.assertRaises(facts.FactError):
            facts.town_fact(context, "rynek", "year", "When was it paved?")

    def test_two_forks_one_row_and_one_created(self) -> None:
        path = facts.store_path(self.root)
        store = facts.FactStore(path)
        try:
            store.connection.execute("DELETE FROM facts")
        finally:
            store.close()
        first = StaticPort("It opens at six.")
        context_s, log_s = _context(self.root, self.world, first, fork_id="S",
                                    day=7)
        row_s = facts.town_fact(context_s, "rynek", "timetable", "When?")
        second = StaticPort("It opens at noon.")
        context_a, log_a = _context(self.root, self.world, second, fork_id="A",
                                    day=9)
        row_a = facts.town_fact(context_a, "rynek", "timetable", "When?")
        self.assertEqual(row_a, row_s)
        self.assertEqual(row_s["text"], "It opens at six.")
        self.assertTrue(_fact_entries(log_s)[0]["created"])
        self.assertFalse(_fact_entries(log_a)[0]["created"])
        self.assertEqual(_fact_entries(log_s)[0]["fact_id"],
                         _fact_entries(log_a)[0]["fact_id"])
        store = facts.FactStore(path, read_only=True)
        try:
            rows = store.facts_for("rynek")
        finally:
            store.close()
        self.assertEqual(len([row for row in rows
                              if row["attribute"] == "timetable"]), 1)

    def test_a_spawned_race_gives_one_row_and_the_same_text(self) -> None:
        path = facts.store_path(self.root)
        store = facts.FactStore(path)
        try:
            store.connection.execute("DELETE FROM facts")
        finally:
            store.close()
        # The row must be absent so both children race for the same key.
        store = facts.FactStore(path)
        try:
            store.connection.execute("DELETE FROM facts")
        finally:
            store.close()
        mp = multiprocessing.get_context("spawn")
        queue = mp.Queue()
        processes = [
            mp.Process(target=_race_worker,
                       args=(str(self.root), "rynek", "phone", text, queue))
            for text in ("The first race answer.", "The second race answer.")
        ]
        for process in processes:
            process.start()
        for process in processes:
            process.join(60)
        results = [queue.get(timeout=30) for _ in processes]
        for process in processes:
            self.assertEqual(process.exitcode, 0)
        errors = [result for result in results if "error" in result]
        self.assertEqual(errors, [])
        self.assertEqual(len({result["text"] for result in results}), 1)
        self.assertEqual(len({result["fact_id"] for result in results}), 1)
        self.assertEqual(sum(1 for result in results if result["created"]), 1)
        store = facts.FactStore(path, read_only=True)
        try:
            rows = [row for row in store.facts_for("rynek")
                    if row["attribute"] == "phone"]
        finally:
            store.close()
        self.assertEqual(len(rows), 1, results)
        self.assertEqual(rows[0]["text"], results[0]["text"])

    def test_verify_entries(self) -> None:
        port = StaticPort("The town hall keeps the register.")
        context, log = _context(self.root, self.world, port, fork_id="S",
                                day=4)
        facts.town_fact(context, "rynek", "owner", "Who runs it?")
        entries = [{"kind": "fact", "payload": _fact_entries(log)[0]}]
        facts.verify_entries(self.root, entries)
        bad = [{"kind": "fact", "payload": {
            "entity": "rynek", "attribute": "owner",
            "fact_id": "f_" + "0" * 12, "created": False,
        }}]
        with self.assertRaises(facts.FactMissing):
            facts.verify_entries(self.root, bad)
        missing = [{"kind": "fact", "payload": {
            "entity": "no-such", "attribute": "owner",
            "fact_id": facts.fact_id("no-such", "owner"), "created": False,
        }}]
        with self.assertRaises(facts.FactMissing):
            facts.verify_entries(self.root, missing)

    def test_replay_reads_the_stored_row_from_the_log(self) -> None:
        port = StaticPort("The replay answer.")
        context, _log = _context(self.root, self.world, port, fork_id="S",
                                 day=10)
        row = facts.town_fact(context, "rynek", "price", "How much?")
        replay_port = StaticPort("A different answer would be ignored.")
        replay_port.backend.mode = "replay"
        context2, log2 = _context(self.root, self.world, replay_port,
                                  fork_id="S", day=10)
        again = facts.town_fact(context2, "rynek", "price", "How much?")
        self.assertEqual(again, row)
        self.assertEqual(replay_port.requests, [])
        self.assertFalse(_fact_entries(log2)[0]["created"])

    def test_replay_keeps_the_recorded_fact_call_in_the_hash_list(self) -> None:
        # Opus review of B4c: the original run made the world.fact call; replay
        # finds the row and must still report that call to replay-day.
        from sim.day.runner import _RecordingReplay

        port = StaticPort("The first answer.")
        context, _log = _context(self.root, self.world, port, fork_id="S",
                                 day=10)
        facts.town_fact(context, "rynek", "hours", "When is it open?")
        call_id = "S/10/world/1000/0"
        recorded = [{"kind": "model_call",
                     "payload": {"call_id": call_id, "request_hash": "h1"}}]
        replay_port = StaticPort("unused")
        replay_port.backend = _RecordingReplay.__new__(_RecordingReplay)
        _RecordingReplay.__init__(replay_port.backend, recorded)
        context2, _log2 = _context(self.root, self.world, replay_port,
                                   fork_id="S", day=10)
        facts.town_fact(context2, "rynek", "hours", "When is it open?")
        self.assertEqual(replay_port.backend.hashes, [[call_id, "h1"]])
        self.assertEqual(replay_port.requests, [])
        # A day whose original run found the row made no call: nothing added.
        replay_port.backend.hashes.clear()
        context3, _log3 = _context(self.root, self.world, replay_port,
                                   fork_id="S", day=11)
        facts.town_fact(context3, "rynek", "hours", "When is it open?")
        self.assertEqual(replay_port.backend.hashes, [])


class ForkDayI15Tests(unittest.TestCase):
    def test_a_frozen_store_leaves_fork_a_bytes_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_b4c_run(Path(name), run_id="i15", seed="5eed0008")
            for day in (1, 2):
                run_fake_day(root, day)
            create_fork(root, "S", 2, "A", "A")
            create_fork(root, "S", 2, "B", "B")
            store = facts.FactStore(facts.store_path(root))
            try:
                store.insert_if_absent(entity="rynek", attribute="address",
                                       text="The Rynek is in the middle.",
                                       source="invented", fork="S", day=2)
            finally:
                store.close()
            # The store is read-only for this fork-day (I15).
            frozen = facts.FactStore(facts.store_path(root), read_only=True)
            try:
                self.assertEqual(
                    frozen.get("rynek", "address")["text"],
                    "The Rynek is in the middle.")
                with self.assertRaises(sqlite3.OperationalError):
                    frozen.insert_if_absent(entity="rynek", attribute="owner",
                                            text="No.", source="invented",
                                            fork="A", day=3)
            finally:
                frozen.close()

            _run_fork_day(root, "A", 3)
            first = run.snapshot_path(run.fork_dir(root, "A"), 3).read_bytes()
            # B runs between A's two runs; with the store frozen it cannot
            # change the shared source either.
            _run_fork_day(root, "B", 3)
            _run_fork_day(root, "A", 3)
            stored = run.snapshot_path(run.fork_dir(root, "A"), 3).read_bytes()
            self.assertEqual(stored, first)


def _run_fork_day(root: Path, fork_id: str, day: int):
    from sim.core import config as config_module
    from sim.day.runner import run_day
    from sim.model.fake import FakeBackend
    from sim.model.fake_day import day_registry
    from sim.model.meter import CostMeter
    from sim.model.port import ModelPort

    world = World.load(root)
    config, _hash = config_module.load_run_config(root)
    backend = FakeBackend(config, day_registry())
    port = ModelPort(config, backend, meter=CostMeter(float("inf")),
                     run_dir=root)
    return run_day(root, fork_id, day, port, world)


if __name__ == "__main__":
    unittest.main()
