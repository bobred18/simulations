from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sim.core import config as config_module, run, schema
from sim.day.runner import MemoryLogWriter
from sim.model.fake_day import day_registry, _fragmenter
from sim.night import fragments
from sim.world.world import World
from tests.support import log_entries, make_world_run, run_fake_day

CONFIG, _HASH = config_module.load_config(None)


class FixedPort:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def complete(self, call_id, purpose, messages, **kwargs):
        self.calls.append({"call_id": call_id, "purpose": purpose,
                           "messages": messages})
        return self.answers.pop(0)


def _day_texts():
    return [
        {"tid": "", "kind": "beat", "ref": "10",
         "label": "06:40, at home, her words", "beat": "wake",
         "card_id": None, "had_effect": False, "routine_no_card": False,
         "text": ("The kettle is on. I scrape the windscreen at the edge and "
                  "put the bag by the door.")},
        {"tid": "", "kind": "beat", "ref": "14",
         "label": "17:40, at home, her words", "beat": "free",
         "card_id": None, "had_effect": False, "routine_no_card": False,
         "text": ("I put the kettle on and stand by the radiator while it "
                  "heats.")},
    ]


class FragmenterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = make_world_run(Path(self.temp.name))
        self.world = World.load(self.root)
        self.state = run.read_snapshot(run.fork_dir(self.root, "S"), 0)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_one_good_pick_is_kept_and_the_rest_are_dropped(self) -> None:
        over = " ".join(["word"] * 81)
        answer = "\n".join([
            json.dumps({"src": "t1", "quote": "The kettle is on.",
                        "people": ["rysiek", "nobody"], "place": "garage",
                        "feeling": "joy"}),
            '{"src":"t1","quote":"The kettle was on.","people":[],'
            '"place":null,"feeling":"none"}',
            "this is not json",
            json.dumps({"src": "t2", "quote": over, "people": []}),
        ])
        log = MemoryLogWriter()
        port = FixedPort([answer])
        picks = fragments.run_fragmenter(
            self.state, 1, self.world, port, log, "S", _day_texts(), -0.1)
        self.assertEqual(len(picks), 1)
        fragment = picks[0]
        self.assertEqual(fragment["id"], "S-01-01")
        self.assertEqual(fragment["text"], "The kettle is on.")
        self.assertEqual(fragment["source"]["span"], [0, 17])
        self.assertEqual(fragment["source"]["kind"], "beat")
        self.assertEqual(fragment["source"]["ref"], "10")
        self.assertEqual(fragment["people"], ["rysiek"])
        self.assertEqual(fragment["place"], "garage")
        self.assertEqual(fragment["feeling"], "none")
        self.assertEqual(fragment["salience"], 2)
        self.assertEqual(fragment["stability"], 8.0)
        self.assertEqual(fragment["last_recalled"], 1)
        self.assertEqual(fragment["recalls"], 0)
        not_verbatim = [entry["payload"] for entry in log.entries
                        if entry["payload"].get("reason") == "not_verbatim"]
        self.assertEqual(len(not_verbatim), 1)
        self.assertEqual(not_verbatim[0]["quote"], "The kettle was on.")
        # t2's 81-word quote is dropped before the verbatim check.
        over_entries = [entry for entry in log.entries
                        if entry["payload"].get("what") == "fragment_dropped"]
        self.assertTrue(over_entries)
        note = next(entry for entry in log.entries
                    if entry["payload"].get("what") == "day_texts")
        self.assertEqual([text["tid"] for text in note["payload"]["texts"]],
                         ["t1", "t2"])
        fragment_logs = [entry["payload"] for entry in log.entries
                         if entry["kind"] == "fragment"]
        self.assertEqual(fragment_logs, [fragment])

    def test_a_non_verbatim_quote_is_dropped_and_logged(self) -> None:
        answer = json.dumps({"src": "t1", "quote": "The kettle was on.",
                             "people": [], "place": None,
                             "feeling": "none"})
        log = MemoryLogWriter()
        picks = fragments.run_fragmenter(
            self.state, 1, self.world, FixedPort([answer]), log, "S",
            _day_texts(), -0.1)
        self.assertEqual(picks, [])
        dropped = [entry["payload"] for entry in log.entries
                   if entry["payload"].get("what") == "fragment_dropped"]
        self.assertEqual(len(dropped), 1)
        self.assertEqual(dropped[0]["what"], "fragment_dropped")
        self.assertEqual(dropped[0]["src"], "t1")
        self.assertEqual(dropped[0]["quote"], "The kettle was on.")
        self.assertEqual(dropped[0]["reason"], "not_verbatim")

    def test_bad_json_line_is_dropped(self) -> None:
        log = MemoryLogWriter()
        fragments.run_fragmenter(self.state, 1, self.world,
                                 FixedPort(["not json at all"]), log, "S",
                                 _day_texts(), -0.1)
        dropped = [entry["payload"] for entry in log.entries
                   if entry["payload"].get("what") == "fragment_dropped"]
        self.assertEqual(dropped[0]["reason"], "bad_json")

    def test_none_is_valid_and_makes_no_fragment(self) -> None:
        log = MemoryLogWriter()
        picks = fragments.run_fragmenter(self.state, 1, self.world,
                                         FixedPort(["NONE"]), log, "S",
                                         _day_texts(), -0.1)
        self.assertEqual(picks, [])
        self.assertEqual([entry for entry in log.entries
                          if entry["kind"] == "fragment"], [])

    def test_over_three_thousand_words_makes_two_calls_in_order(self) -> None:
        long_one = "Alpha text begins. " + " ".join(["word"] * 1600)
        long_two = "Beta text begins. " + " ".join(["word"] * 1600)
        texts = [
            {"tid": "", "kind": "beat", "ref": "1", "label": "a",
             "beat": "wake", "card_id": None, "had_effect": False,
             "routine_no_card": False, "text": long_one},
            {"tid": "", "kind": "beat", "ref": "2", "label": "b",
             "beat": "journal", "card_id": None, "had_effect": False,
             "routine_no_card": False, "text": long_two},
        ]
        first = json.dumps({"src": "t1", "quote": "Alpha text begins.",
                            "people": [], "place": None, "feeling": "none"})
        second = json.dumps({"src": "t2", "quote": "Beta text begins.",
                             "people": [], "place": None, "feeling": "none"})
        port = FixedPort([first, second])
        picks = fragments.run_fragmenter(self.state, 1, self.world, port,
                                         MemoryLogWriter(), "S", texts, -0.1)
        self.assertEqual([call["call_id"] for call in port.calls],
                         ["S/01/night/1000/0", "S/01/night/1001/0"])
        self.assertEqual([pick["text"] for pick in picks],
                         ["Alpha text begins.", "Beta text begins."])
        self.assertEqual([pick["id"] for pick in picks],
                         ["S-01-01", "S-01-02"])

    def test_at_most_eight_picks(self) -> None:
        line = json.dumps({"src": "t1", "quote": "The kettle is on.",
                           "people": [], "place": None, "feeling": "none"})
        picks = fragments.run_fragmenter(self.state, 1, self.world,
                                         FixedPort(["\n".join([line] * 9)]),
                                         MemoryLogWriter(), "S",
                                         _day_texts(), -0.1)
        self.assertEqual(len(picks), 8)


class SalienceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = schema.fixture_fork_state()
        self.state["person"]["mood"]["valence"] = -0.10
        self.state["person"]["mood"]["lingering"] = [
            schema.new("Lingering", id="stubbornness_overlock",
                       name="stubbornness", object="overlock", strength=0.5,
                       clock="project"),
        ]
        self.entry = {"had_effect": False, "routine_no_card": False}

    def score(self, text, people=(), entry=None, valence_start=-0.10):
        return fragments.salience(self.state, text, list(people),
                                  entry or self.entry, valence_start, CONFIG)

    def test_base(self) -> None:
        self.assertEqual(self.score("The kettle is on."), 2)

    def test_shown_card_with_an_effect(self) -> None:
        self.assertEqual(self.score("The kettle is on.",
                                    entry={"had_effect": True,
                                           "routine_no_card": False}), 3)

    def test_tension_person(self) -> None:
        self.assertEqual(self.score("The kettle is on.", people=["weronika"]), 3)

    def test_lingering_object_named_in_the_text(self) -> None:
        self.assertEqual(self.score("The overlock still skips."), 3)

    def test_valence_moved(self) -> None:
        self.assertEqual(self.score("The kettle is on.", valence_start=0.1), 3)

    def test_routine_without_a_card(self) -> None:
        self.assertEqual(self.score("The kettle is on.",
                                    entry={"had_effect": False,
                                           "routine_no_card": True}), 1)

    def test_clamped_to_five(self) -> None:
        self.assertEqual(self.score("The overlock still skips.",
                                    people=["weronika"],
                                    entry={"had_effect": True,
                                           "routine_no_card": False},
                                    valence_start=0.1), 5)


class VerbatimIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name), seed="5eed0003")
        cls.states = {}
        cls.notes = {}
        for day in (1, 2, 3):
            state, _backend = run_fake_day(cls.root, day)
            cls.states[day] = state
            entries = log_entries(cls.root, day)
            cls.notes[day] = next(
                entry["payload"]["texts"] for entry in entries
                if entry["kind"] == "note"
                and entry["payload"].get("what") == "day_texts")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_every_non_seed_non_dream_fragment_is_verbatim(self) -> None:
        checked = 0
        for day, texts in self.notes.items():
            by_ref = {str(text["ref"]): text for text in texts}
            for fragment in self.states[day]["person"]["memory"]:
                if fragment["day"] != day:
                    continue
                kind = fragment["source"]["kind"]
                if kind in ("seed", "dream"):
                    continue
                source = by_ref.get(str(fragment["source"]["ref"]))
                self.assertIsNotNone(source, fragment["id"])
                start, end = fragment["source"]["span"]
                self.assertEqual(fragment["text"], source["text"][start:end],
                                 fragment["id"])
                self.assertEqual(kind, source["kind"])
                checked += 1
        self.assertGreater(checked, 10)

    def test_day_texts_note_and_the_three_calls(self) -> None:
        entries = log_entries(self.root, 1)
        self.assertTrue(any(entry["kind"] == "note"
                            and entry["payload"].get("what") == "day_texts"
                            for entry in entries))
        self.assertTrue(any(entry["kind"] == "fragment" for entry in entries))
        purposes = [entry["payload"]["purpose"] for entry in entries
                    if entry["kind"] == "model_call"]
        self.assertIn("fragmenter", purposes)
        self.assertIn("dream.strip", purposes)
        self.assertIn("dream.recombine", purposes)

    def test_a_bad_fake_fragmenter_answer_drops_its_bad_lines(self) -> None:
        def broken(messages, call_id=""):
            return (_fragmenter(messages, call_id) + "\nnot json\n"
                    + json.dumps({"src": "t1", "quote": "No such words here.",
                                  "people": [], "place": None,
                                  "feeling": "none"}))

        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name), seed="5eed0004")
            state, _backend = run_fake_day(
                root, 1, registry={**day_registry(), "fragmenter": broken})
            entries = log_entries(root, 1)
            reasons = {entry["payload"].get("reason") for entry in entries
                       if entry["payload"].get("what") == "fragment_dropped"}
            self.assertIn("bad_json", reasons)
            self.assertIn("not_verbatim", reasons)
            for fragment in state["person"]["memory"]:
                self.assertNotEqual(fragment["text"], "No such words here.")
            self.assertTrue(any(entry["kind"] == "fragment" for entry in entries))


if __name__ == "__main__":
    unittest.main()
