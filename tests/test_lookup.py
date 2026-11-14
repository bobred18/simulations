from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from sim.core import run, schema
from sim.core.ops import StateRecorder
from sim.day import parse
from sim.day.runner import MemoryLogWriter
from sim.room.cache import CacheMiss, CacheRefused, WebCache
from sim.room.fetch import FakeFetcher, FetchRefused, NoNetwork
from sim.room.lookup import run_lookup
from sim.room.search import Result, ShelfFetcher, ShelfSearch
from sim.world.world import Draws, World
from tests.support import make_room_run


class ScriptedPort:
    """Answers named purposes; records every call id it was asked for."""

    def __init__(self, responses: dict[str, str]) -> None:
        self.responses = dict(responses)
        self.calls: list[tuple[str, str]] = []

    def complete(self, call_id: str, purpose: str, messages) -> str:
        del messages
        self.calls.append((call_id, purpose))
        if purpose not in self.responses:
            raise AssertionError(f"unscripted purpose {purpose!r}")
        return self.responses[purpose]


class StaticSearch:
    def __init__(self, results: list[Result]) -> None:
        self.results = list(results)

    def search(self, q: str):
        del q
        return list(self.results)


class RefusingSearch:
    def search(self, q: str):
        del q
        raise FetchRefused("connect")


class LookupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_room_run(Path(cls.temp.name), seed="5eed0008")
        cls.world = World.load(cls.root)
        cls.initial = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)
        cls.shelf_cache = WebCache(
            cls.root,
            ShelfSearch(cls.world.shelf, cls.world.config),
            ShelfFetcher(cls.world.shelf, cls.world.config),
            live=True, config=cls.world.config)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def state(self) -> dict:
        return copy.deepcopy(self.initial)

    def go(self, port, cache, state, *, want, down=False, step=1,
           offer_open=False):
        log = MemoryLogWriter()
        recorder = StateRecorder(state, log, day=1, beat="free", step=0)
        draws = Draws(self.world.root_seed, self.world.salt("S"), log, 1)
        outcome = run_lookup(
            state=state, world=self.world, cache=cache, port=port, log=log,
            recorder=recorder, draws=draws, fork_id="S", day=1, beat="free",
            step=step, want=want, down=down, offer_open=offer_open)
        return outcome, log, state

    def test_local_goes_through_librarian_local_and_town_fact(self) -> None:
        port = ScriptedPort({
            "librarian.query": "LOCAL",
            "librarian.local": "office hours",
            "world.fact": "The school office opens at eight in the morning and closes at four in the afternoon.",
        })
        outcome, log, state = self.go(
            port, self.shelf_cache, self.state(), want="the office opening hours")
        self.assertEqual(
            [(call_id, purpose) for call_id, purpose in port.calls],
            [("S/01/free/3001/0", "librarian.query"),
             ("S/01/free/4001/0", "librarian.local"),
             ("S/01/free/5001/0", "world.fact")])
        self.assertIn("The town's page about The school office says:", outcome.read)
        self.assertIn("opens at eight", outcome.read)
        record = state["lookups"][0]
        self.assertEqual(record["mode"], "local")
        self.assertEqual(record["q"], "local")
        self.assertEqual(record["title"], "The school office")
        self.assertEqual(record["words"], 16)
        self.assertTrue(record["excerpt_hash"])
        fact_entries = [entry for entry in log.entries if entry["kind"] == "fact"]
        self.assertEqual(len(fact_entries), 1)

    def test_an_unknown_local_entry_gives_the_no_result_line(self) -> None:
        port = ScriptedPort({
            "librarian.query": "LOCAL",
            "librarian.local": "nowhere hours",
        })
        outcome, log, state = self.go(port, self.shelf_cache, self.state(),
                                      want="where is nowhere")
        self.assertEqual(outcome.read, "The search gives nothing that answers it.")
        self.assertEqual(state["lookups"][0]["mode"], "none")
        self.assertEqual(len(port.calls), 2)

    def test_a_web_lookup_reads_the_page_and_logs_every_fetch(self) -> None:
        port = ScriptedPort({"librarian.query": "sewing machine looper"})
        outcome, log, state = self.go(
            port, self.shelf_cache, self.state(),
            want="a new lower looper for the overlock")
        self.assertEqual(port.calls[0][1], "librarian.query")
        self.assertIn("mode", outcome.record)
        self.assertIn(outcome.record["mode"], ("hit", "neighbour", "far"))
        self.assertTrue(outcome.read.startswith(
            "You typed it in with two fingers. The page that came up is headed "))
        self.assertIn("The page goes on.", outcome.read)
        self.assertGreater(outcome.record["words"], 0)
        self.assertTrue(outcome.record["url"].startswith("shelf://"))
        web_entries = [entry for entry in log.entries if entry["kind"] == "web"]
        self.assertEqual(len(web_entries), len(outcome.fetches))
        for entry in web_entries:
            self.assertIn("cache_key", entry["payload"])
            self.assertIn("hit", entry["payload"])
        self.assertTrue(outcome.offer is not None)
        self.assertIn("lower looper", outcome.read)
        self.assertGreaterEqual(outcome.offer["price"], 60)
        self.assertLessEqual(outcome.offer["price"], 90)

    def test_k_counts_earlier_records_with_the_same_query(self) -> None:
        port = ScriptedPort({"librarian.query": "sewing machine looper"})
        state = self.state()
        first, _log, state = self.go(port, self.shelf_cache, state,
                                     want="a lower looper", step=1)
        self.assertEqual(state["lookups"][0]["k"], 0)
        second, log, state = self.go(port, self.shelf_cache, state,
                                     want="a lower looper", step=2)
        self.assertEqual(second.record["k"], 1)
        self.assertEqual(state["lookups"][1]["k"], 1)
        keys = [entry["payload"]["key"] for entry in log.entries
                if entry["kind"] == "draw"]
        self.assertIn("lib:sewing machine looper:1", keys)
        self.assertIn("lib:sewing machine looper:1:pick", keys)

    def test_a_query_with_no_result_gives_the_no_result_line(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            cache = WebCache(Path(name), StaticSearch([]),
                             FakeFetcher({}), live=True,
                             config=self.world.config)
            port = ScriptedPort({"librarian.query": "concrete"})
            outcome, _log, state = self.go(port, cache, self.state(),
                                           want="what is concrete")
            self.assertEqual(outcome.read,
                             "The search gives nothing that answers it.")
            self.assertEqual(state["lookups"][0]["mode"], "none")
            self.assertEqual(outcome.record["q"], "concrete")
            self.assertEqual(outcome.fetches[0]["query"], "concrete")

    def test_connection_down_makes_no_library_call_but_counts(self) -> None:
        port = ScriptedPort({})
        outcome, _log, state = self.go(
            port, self.shelf_cache, self.state(), want="the office hours",
            down=True)
        self.assertEqual(port.calls, [])
        self.assertEqual(outcome.read,
                         "The page does not load. The connection is down again.")
        self.assertEqual(state["lookups"][0]["mode"], "down")
        self.assertEqual(state["lookups"][0]["q"], "")

    def test_a_refused_search_is_cached_and_replays_as_the_down_line(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            live = WebCache(root, RefusingSearch(), NoNetwork(), live=True,
                            config=self.world.config)
            port = ScriptedPort({"librarian.query": "sewing machine looper"})
            outcome, _log, state = self.go(
                port, live, self.state(), want="a lower looper")
            self.assertEqual(outcome.read,
                             "The page does not load. The connection is down again.")
            self.assertEqual(state["lookups"][0]["mode"], "down")

            replay = WebCache(root, NoNetwork(), NoNetwork(), live=False,
                              config=self.world.config)
            with self.assertRaises(CacheRefused):
                replay.search("sewing machine looper")
            replay_outcome, _log, replay_state = self.go(
                ScriptedPort({"librarian.query": "sewing machine looper"}),
                replay, self.state(), want="a lower looper")
            self.assertEqual(replay_outcome.read, outcome.read)
            self.assertEqual(replay_state["lookups"][0]["mode"], "down")

    def test_a_missing_cache_in_replay_is_a_cache_miss(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            cache = WebCache(Path(name), NoNetwork(), NoNetwork(), live=False,
                             config=self.world.config)
            port = ScriptedPort({"librarian.query": "concrete"})
            with self.assertRaises(CacheMiss):
                self.go(port, cache, self.state(), want="concrete")

    def test_habituated_query_shortens_the_excerpt(self) -> None:
        port = ScriptedPort({"librarian.query": "sewing machine looper"})
        state = self.state()
        state["lookups"] = [
            schema.new("LookupRecord", day=1, want="looper", q="sewing machine looper",
                       k=index, mode="hit", url="u", title="t",
                       excerpt_hash="h", words=1)
            for index in range(5)
        ]
        outcome, log, _state = self.go(
            port, self.shelf_cache, state, want="a lower looper", step=2)
        self.assertLessEqual(outcome.record["words"], 120)
        draws = [entry["payload"] for entry in log.entries
                 if entry["kind"] == "draw"]
        keys = {draw["key"] for draw in draws}
        self.assertIn("lib:sewing machine looper:5", keys)
        self.assertIn("lib:sewing machine looper:5:pick", keys)


class QueryParseTests(unittest.TestCase):
    def test_local_is_kept_upper_case(self) -> None:
        self.assertEqual(parse.parse_librarian_query(" LOCAL \n"), "LOCAL")

    def test_a_long_line_is_cut_to_eight_words_and_lowered(self) -> None:
        self.assertEqual(
            parse.parse_librarian_query(
                "One Two Three Four Five Six Seven Eight Nine Ten"),
            "one two three four five six seven eight")

    def test_empty_answer_gives_no_query(self) -> None:
        self.assertEqual(parse.parse_librarian_query("  \n\n"), "")

    def test_local_parse_uses_the_closed_attribute_list_and_the_index(self) -> None:
        self.assertEqual(
            parse.parse_librarian_local("office hours", ["office"]),
            ("office", "hours"))
        self.assertIsNone(parse.parse_librarian_local("office weather", ["office"]))
        self.assertIsNone(parse.parse_librarian_local("nowhere hours", ["office"]))
        self.assertIsNone(parse.parse_librarian_local("none", ["office"]))


if __name__ == "__main__":
    unittest.main()
