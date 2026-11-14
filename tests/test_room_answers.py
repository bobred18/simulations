from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.core import run, schema
from sim.core.draws import choose
from sim.day import beats
from sim.day.runner import MemoryLogWriter
from sim.room import answers
from sim.world.plan import plan_day
from sim.world.world import World
from tests.support import default_config, make_room_run


class FakeDraws:
    """One explicit value per key, and the keys it was asked for."""

    def __init__(self, life: dict[str, float] | None = None,
                 world: dict[str, float] | None = None) -> None:
        self.life_values = dict(life or {})
        self.world_values = dict(world or {})
        self.keys: list[str] = []

    def life(self, key: str, used_for: str, beat: str = "plan",
             step: int = 0) -> float:
        del used_for, beat, step
        self.keys.append(key)
        return self.life_values.get(key, 0.0)

    def world(self, key: str, used_for: str, beat: str = "plan",
              step: int = 0) -> float:
        del used_for, beat, step
        self.keys.append(key)
        return self.world_values.get(key, 0.0)

    @staticmethod
    def choose(weights, u):
        return choose(weights, u)


class FakeWorld:
    def __init__(self, radio=(), shelf=(), lines=None) -> None:
        self.radio = list(radio)
        self.shelf = list(shelf)
        self.lines = dict(lines or {})

    def line(self, group: str, key: str) -> str:
        return self.lines.get(f"{group}.{key}", "")


def song_item(item_id: str = "ra-1") -> dict:
    return {"id": item_id, "kind": "song",
            "text": '"Eye of the Tiger" by Survivor (1982).'}


class RadioTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = default_config()
        self.world = FakeWorld(
            radio=[song_item()],
            lines={"nothing.radio_flat": "The radio plays more of the same."},
        )

    def test_a_song_is_artist_title_year(self) -> None:
        self.assertEqual(answers.radio_text(song_item()),
                         "On the radio: Survivor, Eye of the Tiger, 1982.")

    def test_explicit_artist_title_year_fields_win(self) -> None:
        item = {"id": "x", "kind": "song", "artist": "Republika",
                "title": "Biała flaga", "year": "1982", "text": "ignored"}
        self.assertEqual(answers.radio_text(item),
                         "On the radio: Republika, Biała flaga, 1982.")

    def test_a_talk_item_keeps_its_text(self) -> None:
        item = {"id": "t", "kind": "talk", "text": "The kettle boils faster."}
        self.assertEqual(answers.radio_text(item),
                         "On the radio: The kettle boils faster.")

    def test_full_half_and_flat(self) -> None:
        draws = FakeDraws({"radio:2:1": 0.0})
        full = answers.radio_answer(self.world, draws, 2, 1, "full",
                                    self.config)
        self.assertEqual(full, "On the radio: Survivor, Eye of the Tiger, 1982.")
        self.assertEqual(draws.keys, ["radio:2:1"])
        half = answers.radio_answer(self.world, draws, 2, 1, "half",
                                    self.config)
        self.assertLessEqual(len(half.split()), len(full.split()) // 2)
        flat = answers.radio_answer(self.world, draws, 2, 1, "flat",
                                    self.config)
        self.assertEqual(flat, "The radio plays more of the same.")


def shelf_items() -> list[dict]:
    return [
        {"id": "art1", "kind": "art", "title": "Art Book",
         "excerpt": "This is art. " * 80},
        {"id": "eve1", "kind": "everyday", "title": "Everyday Book",
         "excerpt": "This is the everyday. " * 80},
        {"id": "his1", "kind": "history", "title": "History Book",
         "excerpt": "This is history. " * 80},
        {"id": "how1", "kind": "how_things_work", "title": "How Book",
         "excerpt": "This is how it works. " * 80},
        {"id": "nat1", "kind": "nature", "title": "Nature Book",
         "excerpt": "This is nature. " * 80},
        {"id": "tra1", "kind": "trades", "title": "Trade Book",
         "excerpt": "This is a trade. " * 80},
    ]


class ShelfTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = default_config()
        self.state = schema.fixture_fork_state()
        self.state["person"]["dials"]["openness"] = 30
        self.state["person"]["dials"]["intellect"] = 68
        self.world = FakeWorld(
            shelf=shelf_items(),
            lines={"nothing.shelf_flat":
                   "The shelf is the same shelf. You have had all of it in "
                   "your hands this week."},
        )

    def test_kind_weights_follow_the_two_dials(self) -> None:
        weights = answers.shelf_kind_weights(self.state)
        self.assertAlmostEqual(weights["art"], 0.085)
        self.assertAlmostEqual(weights["nature"], 0.085)
        self.assertAlmostEqual(weights["history"], 0.508 / 3)
        self.assertAlmostEqual(weights["how_things_work"], 0.508 / 3)
        self.assertAlmostEqual(weights["trades"], 0.508 / 3)
        rest = 1.0 - 0.17 - 0.508
        self.assertAlmostEqual(weights["motoring"], rest / 2)
        self.assertAlmostEqual(weights["everyday"], rest / 2)
        self.assertAlmostEqual(sum(weights.values()), 1.0)

    def test_full_answer_names_and_quotes_the_item(self) -> None:
        draws = FakeDraws()
        text = answers.shelf_answer(self.state, self.world, draws, 2, 1,
                                    "full", self.config)
        self.assertTrue(text.startswith(
            'From the shelf you take down "Art Book". It opens here:\n\n"'))
        self.assertTrue(text.endswith('"'))
        self.assertLessEqual(len(text.split()), 300 + 15)
        self.assertEqual(draws.keys,
                         ["shelf:2:1:kind", "shelf:2:1:item"])

    def test_half_is_an_everyday_item_and_150_words(self) -> None:
        text = answers.shelf_answer(self.state, self.world, FakeDraws(), 2, 1,
                                    "half", self.config)
        self.assertIn('take down "Everyday Book"', text)
        self.assertLessEqual(len(text.split()), 150 + 15)

    def test_flat_is_the_b5_line(self) -> None:
        text = answers.shelf_answer(self.state, self.world, FakeDraws(), 2, 1,
                                    "flat", self.config)
        self.assertEqual(
            text,
            "The shelf is the same shelf. You have had all of it in your "
            "hands this week.")


class WindowAndTvTests(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = {"weather": {"line": "Fog until 9. 4 degrees.",
                                 "items": []}}

    def test_window_keeps_the_weather_and_street(self) -> None:
        text = answers.window_answer(self.plan, "", "full")
        self.assertEqual(
            text, "From the window: Fog until 9. 4 degrees. The street is empty.")

    def test_window_adds_a_due_variation_card(self) -> None:
        text = answers.window_answer(self.plan, "A car goes by.", "full")
        self.assertTrue(text.endswith("The street is empty.\n\nA car goes by."))

    def test_window_half_and_flat(self) -> None:
        full = answers.window_answer(self.plan, "", "full")
        half = answers.window_answer(self.plan, "", "half")
        self.assertLessEqual(len(half.split()), len(full.split()) // 2)
        self.assertEqual(
            answers.window_answer(self.plan, "", "flat"),
            "From the window: the street, as it was an hour ago.")

    def test_a_bare_season_row_is_not_a_broadcast(self) -> None:
        plan = {"weather": {"items": ["The ski-jumping season opens"]}}
        self.assertFalse(answers.tv_available(plan))
        self.assertEqual(answers.tv_line(plan), "")

    def test_a_calendar_row_with_hill_and_round_gives_the_b4_line(self) -> None:
        plan = {"weather": {
            "items": ["Ski jumping from Planica, the first round, 17:30"]}}
        self.assertTrue(answers.tv_available(plan))
        self.assertEqual(answers.tv_line(plan),
                         "On television: ski jumping from Planica, "
                         "the first round.")


class ComputerOfferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_room_run(Path(cls.temp.name), seed="5eed0008")
        cls.world = World.load(cls.root)
        cls.state = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)
        cls.plan = plan_day(cls.state, 2, cls.world, write_plan=False)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def setUp(self) -> None:
        self.state["lookups"] = []

    def day_run(self):
        return beats.DayRun(self.state, self.world, self.plan,
                            MemoryLogWriter(), None, 2, "S", 0.0)

    def keys(self) -> list[str]:
        return [offer["key"] for offer in self.day_run()._offers(1)]

    def test_computer_is_offered_until_two_lookups(self) -> None:
        self.assertIn("computer", self.keys())
        self.state["lookups"] = [
            schema.new("LookupRecord", day=2, want="a", q="a", k=0,
                       mode="hit", url="u", title="t", excerpt_hash="h",
                       words=1),
            schema.new("LookupRecord", day=2, want="b", q="b", k=0,
                       mode="hit", url="u", title="t", excerpt_hash="h",
                       words=1),
        ]
        self.assertNotIn("computer", self.keys())

    def test_tv_is_not_offered_when_the_calendar_has_no_broadcast(self) -> None:
        self.assertNotIn("tv", self.keys())


if __name__ == "__main__":
    unittest.main()
