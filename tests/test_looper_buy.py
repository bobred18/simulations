from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from sim.core import run, schema
from sim.core.config import load_config
from sim.core.ops import StateRecorder
from sim.day.runner import MemoryLogWriter
from sim.room.cache import WebCache
from sim.room.fetch import NoNetwork
from sim.room.lookup import (
    apply_buy,
    looper_due_day,
    looper_price,
    run_lookup,
)
from sim.room.search import ShelfFetcher, ShelfSearch
from sim.world.world import Draws, World
from tests.support import log_entries, make_room_run, run_fake_day


class FakeDraws:
    def __init__(self, value: float = 0.0) -> None:
        self.value = value
        self.keys: list[str] = []

    def life(self, key: str, used_for: str, beat: str = "plan",
             step: int = 0) -> float:
        del used_for, beat, step
        self.keys.append(key)
        return self.value


class ScriptedPort:
    def __init__(self, responses: dict[str, str]) -> None:
        self.responses = dict(responses)
        self.calls: list[tuple[str, str]] = []

    def complete(self, call_id: str, purpose: str, messages) -> str:
        del messages
        self.calls.append((call_id, purpose))
        return self.responses[purpose]


class PriceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config, _hash = load_config(None)

    def test_price_runs_from_60_to_90(self) -> None:
        low = FakeDraws(0.0)
        high = FakeDraws(0.999999)
        self.assertEqual(looper_price(low, 2, 1, self.config), 60)
        self.assertEqual(looper_price(high, 2, 1, self.config), 90)
        self.assertEqual(low.keys, ["looper_price:2"])

    def test_due_day_runs_from_three_to_six_days_after(self) -> None:
        self.assertEqual(looper_due_day(FakeDraws(0.0), 2, 1, self.config), 5)
        self.assertEqual(
            looper_due_day(FakeDraws(0.999999), 2, 1, self.config), 8)


class OfferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_room_run(Path(cls.temp.name), seed="5eed0008")
        cls.world = World.load(cls.root)
        cls.initial = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)
        cls.cache = WebCache(
            cls.root,
            ShelfSearch(cls.world.shelf, cls.world.config),
            ShelfFetcher(cls.world.shelf, cls.world.config),
            live=True, config=cls.world.config)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def lookup(self, state, query: str, want: str):
        log = MemoryLogWriter()
        recorder = StateRecorder(state, log, day=2, beat="free", step=0)
        draws = Draws(self.world.root_seed, self.world.salt("S"), log, 2)
        port = ScriptedPort({"librarian.query": query})
        outcome = run_lookup(
            state=state, world=self.world, cache=self.cache, port=port,
            log=log, recorder=recorder, draws=draws, fork_id="S", day=2,
            beat="free", step=1, want=want)
        return outcome, log

    def test_a_looper_lookup_offers_the_item_at_a_price(self) -> None:
        outcome, _log = self.lookup(
            copy.deepcopy(self.initial), "sewing machine looper",
            "a new lower looper for the overlock")
        self.assertIsNotNone(outcome.offer)
        self.assertGreaterEqual(outcome.offer["price"], 60)
        self.assertLessEqual(outcome.offer["price"], 90)
        self.assertIn(f"{outcome.offer['price']} zł", outcome.read)
        self.assertIn("a seller in Łódź", outcome.read)

    def test_no_offer_when_the_project_is_not_open(self) -> None:
        state = copy.deepcopy(self.initial)
        state["projects"]["overlock"]["status"] = "solved"
        outcome, _log = self.lookup(
            state, "sewing machine looper", "a new lower looper")
        self.assertEqual(outcome.offer, None)

    def test_no_offer_when_a_looper_is_already_ordered_or_bought(self) -> None:
        state = copy.deepcopy(self.initial)
        state["person"]["flags"]["looper_due_day"] = 6
        outcome, _log = self.lookup(
            state, "sewing machine looper", "a new lower looper")
        self.assertEqual(outcome.offer, None)

        state = copy.deepcopy(self.initial)
        state["person"]["flags"]["looper_bought"] = True
        outcome, _log = self.lookup(
            state, "sewing machine looper", "a new lower looper")
        self.assertEqual(outcome.offer, None)

    def test_no_offer_for_a_lookup_that_does_not_name_a_looper(self) -> None:
        outcome, _log = self.lookup(
            copy.deepcopy(self.initial), "concrete", "what concrete is")
        self.assertIsNone(outcome.offer)


class BuyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_room_run(Path(cls.temp.name), seed="5eed0008")
        cls.world = World.load(cls.root)
        cls.initial = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_apply_buy_takes_the_price_and_sets_the_due_flag(self) -> None:
        state = copy.deepcopy(self.initial)
        log = MemoryLogWriter()
        recorder = StateRecorder(state, log, day=2, beat="free", step=0)
        apply_buy(state, recorder, price=78, due_day=6)
        self.assertEqual(state["person"]["money"]["tin"], 2150 - 78)
        self.assertEqual(state["person"]["flags"]["looper_due_day"], 6)
        ops = [entry["payload"] for entry in log.entries
               if entry["kind"] == "state_op"]
        self.assertEqual({op["cause"] for op in ops}, {"formula:buy"})

    def test_the_tin_never_goes_below_zero(self) -> None:
        state = copy.deepcopy(self.initial)
        state["person"]["money"]["tin"] = 10
        recorder = StateRecorder(state, MemoryLogWriter(), day=2, beat="free")
        apply_buy(state, recorder, price=78, due_day=6)
        self.assertEqual(state["person"]["money"]["tin"], 0)

    def test_a_buy_step_with_too_little_in_the_tin_asks_nobody(self) -> None:
        # Opus, B5b review: the day skips referee.buy when the tin is short.
        from types import SimpleNamespace

        from sim.day.beats import DayRun

        state = copy.deepcopy(self.initial)
        state["person"]["money"]["tin"] = 10
        offer = {"price": 78, "text": "offer", "step": 1}
        fake = SimpleNamespace(looper_offer=offer, state=state, port=None)
        DayRun._buy_step(fake, 2, "I order it.")
        self.assertIs(fake.looper_offer, offer)
        self.assertEqual(state["person"]["money"]["tin"], 10)


class FakeDayLooperTests(unittest.TestCase):
    """The fake ten-day run: one offer on day 2, bought, delivered on day 6."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_room_run(Path(cls.temp.name), seed="5eed0008")
        cls.states = {}
        for day in range(1, 7):
            cls.states[day], _backend = run_fake_day(cls.root, day)
        cls.day2 = log_entries(cls.root, 2)
        cls.day6 = log_entries(cls.root, 6)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_the_looper_is_offered_and_bought_on_day_two(self) -> None:
        state = self.states[2]
        records = [record for record in state["lookups"] if record["day"] == 2]
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["mode"], "local")
        self.assertIn("looper", records[1]["q"])
        notes = [entry["payload"] for entry in self.day2
                 if entry["kind"] == "note"
                 and entry["payload"].get("what") == "looper_bought"]
        self.assertEqual(len(notes), 1)
        price = notes[0]["price"]
        self.assertGreaterEqual(price, 60)
        self.assertLessEqual(price, 90)
        self.assertEqual(state["person"]["money"]["tin"], 2150 - price)
        due = state["person"]["flags"]["looper_due_day"]
        self.assertEqual(due, notes[0]["due_day"])
        self.assertGreaterEqual(due, 2 + 3)
        self.assertLessEqual(due, 2 + 6)

    def test_the_due_day_sets_looper_bought_at_the_day_start(self) -> None:
        state = self.states[6]
        self.assertTrue(state["person"]["flags"].get("looper_bought"))
        posts = [
            entry["payload"] for entry in self.day6
            if entry["kind"] == "state_op"
            and entry["payload"].get("cause") == "formula:post_arrival"
            and entry["payload"].get("path") == "/person/flags/looper_bought"
        ]
        self.assertEqual(len(posts), 1)
        self.assertTrue(posts[0]["after"])

    def test_no_second_offer_and_no_fit_probability_draw(self) -> None:
        state = self.states[6]
        bought = [record for record in state["lookups"]
                  if "looper" in record["q"]]
        self.assertEqual(len(bought), 1)
        draw_keys = [
            entry["payload"]["key"] for day in range(1, 7)
            for entry in log_entries(self.root, day)
            if entry["kind"] == "draw"
        ]
        self.assertNotIn("fit_looper", " ".join(draw_keys))
        looper_draws = [key for key in draw_keys
                        if key.startswith(("looper_price", "looper_post"))]
        self.assertEqual(sorted(looper_draws),
                         ["looper_post:2", "looper_price:2"])


if __name__ == "__main__":
    unittest.main()
