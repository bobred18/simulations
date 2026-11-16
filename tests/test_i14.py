from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from sim.core import run
from sim.day import slots, stub_templates, templates
from sim.world.plan import plan_day
from sim.world.world import World
from tests.support import FIXTURES, REPO, make_world_run, read_json

B5_LINES = [
    "You do not remember your dreams.",
    "Nothing on the phone. No missed calls.",
    "The page does not load. The connection is down again.",
    "The search gives nothing that answers it.",
    "The radio plays more of the same.",
    "The shelf is the same shelf. You have had all of it in your hands this week.",
    "From the window: the street, as it was an hour ago.",
    "The same pages come up as last time.",
    "Planica. Nothing there that was not there last time.",
]

IDEA_WORDS = re.compile(r"\b(idea|ideas|game|brainstorm|creative|invent|inspiration)\b",
                        re.IGNORECASE)

# The real prompts scan (B4b choice 1).  A hit here is a design word that can
# reach her model; Opus decides what to do with it.
KNOWN_I14_HITS: list[str] = []  # Opus decides

# decisions-5 E1: harness-side templates that map feelings are out of I14's
# scope.  The fragmenter names the charge list; the dream templates are
# harness-side too.
FEELING_TEMPLATE_EXEMPT = frozenset({
    "fragmenter", "dream.strip", "dream.recombine",
})


def _word_pattern(words: set[str]) -> re.Pattern[str]:
    ordered = sorted(words, key=len, reverse=True)
    return re.compile(r"\b(" + "|".join(re.escape(word) for word in ordered) + r")\b",
                      re.IGNORECASE)


class FeelingScanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name))
        cls.world = World.load(cls.root)
        cls.state = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)
        cls.plan = plan_day(cls.state, 2, cls.world)
        words = {
            line.strip().lower()
            for line in (REPO / "world_src" / "feelings.txt")
            .read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
        cls.words = words
        cls.pattern = _word_pattern(words)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def assertClean(self, label: str, text: str) -> None:
        hits = [match.group(0) for match in self.pattern.finditer(text or "")]
        self.assertEqual(hits, [], f"{label}: {hits}")

    def test_stub_fixed_text_is_clean(self) -> None:
        for purpose, spec in stub_templates.PURPOSES.items():
            if purpose in FEELING_TEMPLATE_EXEMPT:
                continue
            with self.subTest(purpose=purpose):
                self.assertClean(purpose, templates.fixed_text(
                    spec["template"], stub_templates.STUB_PROMPTS["blocks"]))
        for name in ("IDENTITY", "VOICE", "FRAME", "REFEREE"):
            self.assertClean(name, getattr(stub_templates, name))

    def test_stub_slot_headings_are_clean(self) -> None:
        slot_marker = re.compile(r"\{[a-z_]+\}")
        for purpose, spec in stub_templates.PURPOSES.items():
            if purpose in FEELING_TEMPLATE_EXEMPT:
                continue
            for match in templates.SPAN_RE.finditer(spec["template"]):
                body = slot_marker.sub("", match.group(1))
                with self.subTest(purpose=purpose, body=body):
                    self.assertClean(purpose + ":span", body)

    def test_stub_person_and_other_templates_hold_no_idea_word(self) -> None:
        for purpose, spec in stub_templates.PURPOSES.items():
            if not (purpose.startswith("person.") or purpose.startswith("other")):
                continue
            with self.subTest(purpose=purpose):
                text = templates.fixed_text(
                    spec["template"], stub_templates.STUB_PROMPTS["blocks"])
                self.assertEqual(IDEA_WORDS.findall(text), [])

    def test_nothing_lines_are_clean(self) -> None:
        for line in B5_LINES:
            with self.subTest(line=line):
                self.assertClean("B.5", line)

    def test_referee_labels_are_clean(self) -> None:
        from sim.day import referee

        for option_id, label in referee.SOCIAL_FIXED:
            with self.subTest(option=option_id):
                self.assertClean(option_id, label)
        for label in (
            "passes the first time", "passes the second time",
            "passes the third time or later", "never passes",
            "she gives no verdict",
        ):
            self.assertClean("verdict", label)

    def test_fixture_card_texts_are_clean(self) -> None:
        path = FIXTURES / "deck_b2.jsonl"
        cards = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                 if line.strip()]
        self.assertEqual(len(cards), 6)
        for card in cards:
            with self.subTest(card=card["id"]):
                self.assertClean(card["id"], card["text"])
                for option in card.get("options") or []:
                    self.assertClean(card["id"] + ":label", option["label"])

    def test_slot_headings_and_fixture_lines_are_clean(self) -> None:
        person_calls = {
            "preoccupations": slots.preoccupations(self.state, 2, self.world),
            "today": slots.today(self.state, self.plan, self.world, "06:40"),
            "today_journal": slots.today(self.state, self.plan, self.world,
                                          "21:30", journal=True),
            "calendar": slots.calendar(self.state, self.plan, self.world, 2),
            "consequences": slots.consequences(self.state, 2),
            "people": slots.people(self.state, self.world, ["rysiek"],
                                   plan=self.plan, day=2),
            "pupils": slots.pupils(
                self.state, self.world,
                {"pupils": [{"id": "oliwia", "time": "07:00"}]}, 2),
            "dream": slots.dream(self.state),
            "earlier_today": slots.earlier_today(
                [{"time": "06:40", "beat": "wake", "text": "Her own words."}]),
            "room": slots.room([
                {"key": "notes", "line": "the pad on the kitchen table, a pen on it"},
                {"key": "radio", "line": "the set on the shelf above the bench"},
                {"key": "shelf", "line": "the shelf of manuals and paperbacks"},
                {"key": "phone", "line": "the phone on the window sill"},
                {"key": "window", "line": "the street from the window"},
                {"key": "project:overlock", "line": "the overlock on the bench, the cover off"},
                {"key": "bed", "line": "it is late enough"},
            ]),
            "answer_phone": slots.answer(
                "Nothing on the phone. No missed calls."),
            "answer_window": slots.answer(
                "From the window: Fog until 9. 4 degrees. The street is empty."),
            "files": slots.files(self.state, "overlock"),
            "event": slots.event(self.world.deck_by_id["s_fence"]),
        }
        for name, text in person_calls.items():
            with self.subTest(slot=name):
                self.assertClean(name, text)

    def test_cues_are_clean(self) -> None:
        world = World.load(self.root)
        world.pupils_by_id["oliwia"]["cues"] = ["brakes late today"]
        text = slots.pupils(
            self.state, world,
            {"pupils": [{"id": "oliwia", "time": "07:00"}]}, 2)
        self.assertIn("Brakes late today.", text)
        self.assertClean("cue", text)


    def test_real_prompts_person_and_other_text_is_clean(self) -> None:
        prompts = read_json(REPO / "world_src" / "prompts.json")
        checked = 0
        for purpose, spec in prompts["purposes"].items():
            if not (purpose.startswith("person.")
                    or purpose == "other.<id>"):
                continue
            with self.subTest(purpose=purpose):
                text = templates.fixed_text(spec["template"],
                                            prompts["blocks"])
                hits = [match.group(0) for match in self.pattern.finditer(text)]
                self.assertEqual(hits, [], f"{purpose}: {hits}")
                checked += 1
        self.assertEqual(checked, 8)
        for group, values in prompts["lines"].items():
            for key, line in values.items():
                with self.subTest(line=f"{group}.{key}"):
                    hits = [match.group(0)
                            for match in self.pattern.finditer(line)]
                    self.assertEqual(hits, [], f"{group}.{key}: {hits}")
        self.assertEqual(KNOWN_I14_HITS, [])


if __name__ == "__main__":
    unittest.main()
