"""The compiled real prompts (B4b choice 1, decisions-5 E7/E9)."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from sim.core import config as config_module
from sim.day import parse, stub_templates, templates
from sim.world import build_src
from sim.world.world import CALLED_PURPOSES, World
from tests.support import REPO, make_world_run

TEXT_BLOCK = REPO / "world_src" / "prompts.json"


def _read_prompts() -> dict:
    return json.loads(TEXT_BLOCK.read_text(encoding="utf-8"))


class CompiledPromptsBytesTests(unittest.TestCase):
    def test_committed_file_is_the_rebuild(self) -> None:
        committed = TEXT_BLOCK.read_bytes()
        self.assertEqual(build_src.prompts_bytes(), committed)
        self.assertTrue(committed.endswith(b"\n"))
        self.assertNotIn(b"\r", committed)

    def test_rebuild_is_deterministic(self) -> None:
        self.assertEqual(build_src.prompts_bytes(), build_src.prompts_bytes())

    def test_file_shape(self) -> None:
        prompts = _read_prompts()
        self.assertEqual(sorted(prompts), ["blocks", "lines", "purposes", "slots"])
        self.assertEqual(len(prompts["purposes"]), 40)  # librarian.local (decisions-5 P11)
        for name in ("identity", "voice"):
            self.assertTrue(prompts["slots"][name].strip())
            # The slot ends with one blank line, like the stub slots.
            self.assertTrue(prompts["slots"][name].endswith("\n\n"))
            self.assertFalse(prompts["slots"][name].endswith("\n\n\n"))
        for name in ("frame", "referee", "judge"):
            self.assertTrue(prompts["blocks"][name].strip())
        self.assertEqual(set(prompts["lines"]), {"nothing", "gate", "mood", "reask"})
        self.assertEqual(set(prompts["lines"]["gate"]), {"hide", "if_asked", "tell"})
        self.assertEqual(set(prompts["lines"]["mood"]), {"below", "above"})

    def test_voice_is_the_two_seed_pieces_without_marks(self) -> None:
        prompts = _read_prompts()
        voice = prompts["slots"]["voice"]
        self.assertNotIn(">", voice)
        self.assertNotIn("A journal entry", voice)
        self.assertEqual(voice.count("* * *"), 1)
        for opening in ("Tuesday. 9 hours. Rio.", "Kuba,"):
            self.assertIn(opening, voice)
        # T33: the fridge note (gas man, blue pot) stays out of voice and frame.
        self.assertNotIn("gas man", voice.lower())
        self.assertNotIn("blue pot", voice.lower())
        self.assertNotIn("gas man", prompts["blocks"]["frame"].lower())

    def test_identity_keeps_the_last_line_as_the_lead_in(self) -> None:
        identity = _read_prompts()["slots"]["identity"]
        self.assertTrue(identity.rstrip().endswith(
            "Two things you wrote this past year follow."))

    def test_every_purpose_has_the_three_parts(self) -> None:
        for purpose, spec in _read_prompts()["purposes"].items():
            with self.subTest(purpose=purpose):
                self.assertEqual(sorted(spec), ["limit_words", "output", "template"])
                self.assertTrue(spec["template"].strip())
                self.assertTrue(spec["output"].strip())
                self.assertIsInstance(spec["limit_words"], int)
                self.assertGreater(spec["limit_words"], 0)


class RealPromptRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name))
        shutil.copyfile(REPO / "world_src" / "prompts.json",
                        cls.root / "world" / "prompts.json")
        cls.world = World.load(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_every_called_purpose_is_present(self) -> None:
        purposes = self.world.prompts["purposes"]
        for purpose in CALLED_PURPOSES:
            with self.subTest(purpose=purpose):
                self.assertIn(purpose, purposes)

    def test_every_called_purpose_renders_with_fixture_slots(self) -> None:
        for purpose in CALLED_PURPOSES:
            spec = self.world.prompt_spec(purpose)
            compiled = templates.compile_template(
                spec["template"], self.world.prompts["blocks"])
            names = set(templates.SLOT_RE.findall(compiled))
            slots = {name: f"fixture {name}" for name in names}
            with self.subTest(purpose=purpose):
                messages = self.world.render_prompt(purpose, slots)
                self.assertTrue(messages)
                self.assertTrue(all(message["content"] for message in messages))

    def test_person_templates_begin_with_identity_then_voice(self) -> None:
        for purpose in CALLED_PURPOSES:
            if not purpose.startswith("person."):
                continue
            spec = self.world.prompt_spec(purpose)
            with self.subTest(purpose=purpose):
                self.assertTrue(spec["template"].startswith("{identity}{voice}\n<<frame>>"))
                names = templates.SLOT_RE.findall(
                    templates.compile_template(spec["template"],
                                               self.world.prompts["blocks"]))
                slots = {name: f"fixture {name}" for name in names}
                slots["identity"] = self.world.identity_slot_text()
                slots["voice"] = self.world.voice_slot_text()
                messages = self.world.render_prompt(purpose, slots)
                content = messages[0]["content"]
                self.assertTrue(content.startswith(self.world.identity_slot_text()))
                self.assertIn(self.world.voice_slot_text(), content)

    def test_missing_called_purpose_fails_load(self) -> None:
        data = _read_prompts()
        del data["purposes"]["person.wake"]
        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name), run_id="missing")
            (root / "world" / "prompts.json").write_text(
                json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError) as caught:
                World.load(root)
            self.assertIn("person.wake", str(caught.exception))

    def test_stub_world_still_uses_the_stub_registry(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name), run_id="stub")
            world = World.load(root)
            self.assertEqual(world.prompts["purposes"],
                             stub_templates.STUB_PROMPTS["purposes"])


class RealPromptConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config, _hash = config_module.load_config(
            REPO / "config" / "default.json")
        cls.prompts = _read_prompts()

    def test_every_called_purpose_has_params(self) -> None:
        purposes = self.config.get("purposes", {})
        for purpose in CALLED_PURPOSES:
            with self.subTest(purpose=purpose):
                self.assertIn(purpose, purposes)
                self.assertIn("params", purposes[purpose])

    def test_max_tokens_is_twice_the_limit(self) -> None:
        purposes = self.config["purposes"]
        # Session 6 (live phase 0): the strip's limit is per piece (up to 5
        # pieces), so it was cut mid-text at 2 x limit.  T33 tightened
        # person.routine back to 2 x 400 = 800.
        overrides = {"dream.strip": 400}
        for purpose in CALLED_PURPOSES:
            limit = self.prompts["purposes"][purpose]["limit_words"]
            with self.subTest(purpose=purpose):
                self.assertEqual(
                    purposes[purpose]["params"]["max_tokens"],
                    overrides.get(purpose, 2 * limit))

    def test_temperature_and_thinking_match_decisions_5(self) -> None:
        purposes = self.config["purposes"]
        expectations = {
            "person.wake": (1.0, "disabled"),
            "person.routine": (1.0, "disabled"),
            "person.event": (1.0, "disabled"),
            "person.social": (1.0, "disabled"),
            "person.free": (1.0, "disabled"),
            "person.letter": (1.0, "disabled"),
            "person.journal": (1.0, "disabled"),
            "other.<id>": (1.0, "disabled"),
            "referee.event": (0.0, "disabled"),
            "referee.social": (0.0, "disabled"),
            "referee.free": (0.0, "disabled"),
            "referee.verdict": (0.0, "disabled"),
            "fragmenter": (0.0, "disabled"),
            "dream.strip": (0.0, "disabled"),
            "dream.recombine": (1.0, "disabled"),  # 1.5 until session 6
            "others.advance": (0.7, "disabled"),
        }
        for purpose, (temperature, thinking) in expectations.items():
            params = purposes[purpose]["params"]
            with self.subTest(purpose=purpose):
                self.assertEqual(params["temperature"], temperature)
                self.assertEqual(params["thinking"]["type"], thinking)


class ReaskWordingTests(unittest.TestCase):
    def test_parse_reask_lines_equal_b7(self) -> None:
        lines = build_src.lines_from_design()["reask"]
        self.assertEqual(parse.REASK_FREE, lines["person.free"])
        self.assertEqual(parse.REASK_SOCIAL, lines["person.social"])
        self.assertEqual(parse.REASK_SOCIAL, lines["other.<id>"])
        self.assertEqual(parse.REASK_PROSE, lines["person.wake"])
        self.assertEqual(parse.REASK_PROSE, lines["person.routine"])
        self.assertEqual(parse.REASK_HARNESS, lines["harness"])

    def test_gate_and_mood_lines_are_the_stub_fallback(self) -> None:
        lines = build_src.lines_from_design()
        self.assertEqual(lines["gate"], stub_templates.LINES["gate"])
        self.assertEqual(lines["mood"], stub_templates.LINES["mood"])
        self.assertEqual(lines["nothing"], stub_templates.LINES["nothing"])


if __name__ == "__main__":
    unittest.main()
