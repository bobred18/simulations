from __future__ import annotations

import contextlib
import io
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from sim.cli.new_run import MISSING_DAY_06_WARNING, create_run
from sim.core import run, schema
from sim.world.world import World
from tests.support import REPO

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "letters" / "day-06.md"
IDEA_WORDS = ("idea", "ideas", "game", "brainstorm", "creative", "invent",
              "inspiration")


def feelings() -> set[str]:
    path = REPO / "world_src" / "feelings.txt"
    return {
        line.strip().lower()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }


def make_minimal_repo(base: Path, with_world_src_letters: bool) -> Path:
    """A repo root with only the config, plus optional world_src letters."""
    repo = base / "repo"
    (repo / "config").mkdir(parents=True)
    shutil.copyfile(REPO / "config" / "default.json",
                    repo / "config" / "default.json")
    if with_world_src_letters:
        letters = repo / "world_src" / "letters"
        letters.mkdir(parents=True)
        (letters / "day-06.md").write_text(
            "The old day-six letter from world_src.\n",
            encoding="utf-8", newline="\n")
        (letters / "day-20.md").write_text(
            "The second letter, kept from world_src.\n",
            encoding="utf-8", newline="\n")
    return repo


class LetterFixtureTests(unittest.TestCase):
    def test_fixture_exists_and_is_about_two_hundred_words(self) -> None:
        self.assertTrue(FIXTURE.is_file(), FIXTURE)
        text = FIXTURE.read_text(encoding="utf-8")
        count = len(text.split())
        self.assertGreaterEqual(count, 180)
        self.assertLessEqual(count, 230)

    def test_fixture_has_no_feeling_word_as_a_whole_word(self) -> None:
        text = FIXTURE.read_text(encoding="utf-8")
        tokens = {
            token.lower()
            for token in re.findall(r"[^\W\d_]+", text, flags=re.UNICODE)
        }
        self.assertEqual(sorted(tokens & feelings()), [])

    def test_fixture_is_a_letter_from_kuba_in_warsaw(self) -> None:
        text = FIXTURE.read_text(encoding="utf-8")
        self.assertIn("Warsaw", text)
        self.assertIn("passed my test with you", text)
        self.assertTrue(text.rstrip().endswith("Kuba"))
        for word in IDEA_WORDS:
            self.assertNotRegex(text, rf"\b{re.escape(word)}\b")
        # A question about her life is fine; asking her for ideas is not.
        self.assertNotIn("your ideas", text.lower())
        self.assertNotIn("any ideas", text.lower())


class LettersDirTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.runs = self.base / "runs"

    def test_new_run_parser_accepts_letters_dir(self) -> None:
        import argparse

        from sim.cli import new_run

        parser = argparse.ArgumentParser()
        new_run.add_arguments(parser)
        args = parser.parse_args([
            "--seed", "5eed0010", "--budget", "1",
            "--letters-dir", "some/letters",
        ])
        self.assertEqual(args.letters_dir, "some/letters")
        args_without = parser.parse_args([
            "--seed", "5eed0010", "--budget", "1",
        ])
        self.assertIsNone(args_without.letters_dir)

    def test_letters_dir_overwrites_by_stem_and_keeps_other_letters(self) -> None:
        repo = make_minimal_repo(self.base, with_world_src_letters=True)
        supplied = self.base / "supplied"
        supplied.mkdir()
        (supplied / "day-06.md").write_bytes(FIXTURE.read_bytes())
        (supplied / "day-21.md").write_text(
            "A third letter, added by the flag.\n",
            encoding="utf-8", newline="\n")
        (supplied / "notes.txt").write_text(
            "not a letter\n", encoding="utf-8", newline="\n")

        root = create_run(self.runs, "5eed0010", 1.0, "letters",
                          repo_root=repo, letters_dir=supplied)

        letters = root / "world" / "letters"
        self.assertEqual((letters / "day-06.md").read_bytes(),
                         FIXTURE.read_bytes())
        self.assertEqual(
            (letters / "day-20.md").read_text(encoding="utf-8"),
            "The second letter, kept from world_src.\n",
        )
        self.assertTrue((letters / "day-21.md").is_file())
        self.assertFalse((letters / "notes.txt").exists())

        world = World.load(root)
        self.assertEqual(world.letters["day-06"],
                         FIXTURE.read_text(encoding="utf-8"))
        record = run.read_run(root)
        self.assertEqual(schema.validate("Run", record), [])
        self.assertEqual(record["versions"]["world_hash"],
                         run.world_hash(root / "world"))

    def test_missing_day_06_warns_once_and_still_creates_a_valid_run(self) -> None:
        repo = make_minimal_repo(self.base, with_world_src_letters=False)
        supplied = self.base / "supplied"
        supplied.mkdir()
        (supplied / "day-20.md").write_text(
            "Only the second letter is supplied.\n",
            encoding="utf-8", newline="\n")

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            root = create_run(self.runs, "5eed0011", 1.0, "missing",
                              repo_root=repo, letters_dir=supplied)

        lines = output.getvalue().splitlines()
        self.assertEqual(lines.count(MISSING_DAY_06_WARNING), 1)
        self.assertEqual([line for line in lines
                          if line.startswith("new-run: warning:")],
                         [MISSING_DAY_06_WARNING])
        self.assertFalse((root / "world" / "letters" / "day-06.md").exists())
        self.assertTrue((root / "world" / "letters" / "day-20.md").is_file())

        record = run.read_run(root)
        self.assertEqual(schema.validate("Run", record), [])
        self.assertIn("letters/day-06.md", record["world_missing"])
        state = run.read_snapshot(run.fork_dir(root, "S"), 0)
        self.assertEqual(schema.validate("ForkState", state), [])
        self.assertTrue(World.load(root).letters["day-20"].startswith(
            "Only the second letter"))


class LetterDeliveryTests(unittest.TestCase):
    """The delivery card, the letter beat and the day's texts (choice 5)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = create_run(Path(cls.temp.name) / "runs", "5eed0012", 1.0,
                              "letters-live", letters_dir=FIXTURE.parent)
        from tests.support import run_fake_day

        for day in range(1, 8):
            cls.state, _backend = run_fake_day(cls.root, day)
        cls.world = World.load(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_the_letter_is_delivered_read_and_answered_on_day_six(self) -> None:
        state = run.read_snapshot(run.fork_dir(self.root, "S"), 6)
        self.assertEqual(len(state["letters"]), 1)
        record = state["letters"][0]
        self.assertEqual(record["id"], "day-06")
        self.assertEqual(record["from"], "jakub")
        self.assertEqual(record["delivered_day"], 6)
        self.assertEqual(record["read_day"], 6)
        self.assertEqual(record["reply_day"], 6)
        self.assertTrue(record["reply_text"].strip())

    def test_the_letter_beat_holds_the_text_verbatim(self) -> None:
        from sim.core import blobs
        from sim.core.log import read_log

        letter_text = FIXTURE.read_text(encoding="utf-8")
        entries = read_log(run.day_log_path(run.fork_dir(self.root, "S"), 6))
        calls = [entry for entry in entries
                 if entry["kind"] == "model_call"
                 and entry["payload"]["purpose"] == "person.letter"]
        self.assertEqual(len(calls), 1)
        request = blobs.get(self.root, calls[0]["payload"]["request_blob"])
        body = request["messages"][-1]["content"]
        self.assertIn("From Kuba. It came with the post on Monday.", body)
        self.assertIn(letter_text.strip(), body)

    def test_the_letter_and_the_reply_are_in_the_fragmenter_texts(self) -> None:
        from sim.core.log import read_log

        notes = [entry["payload"] for entry in
                 read_log(run.day_log_path(run.fork_dir(self.root, "S"), 6))
                 if entry["kind"] == "note"
                 and entry["payload"].get("what") == "day_texts"]
        self.assertEqual(len(notes), 1)
        texts = notes[0]["texts"]
        letters = [text for text in texts if text.get("kind") == "letter"]
        self.assertEqual(len(letters), 1)
        self.assertEqual(letters[0]["ref"], "day-06")
        self.assertIn(FIXTURE.read_text(encoding="utf-8").strip()[:80],
                      letters[0]["text"])
        replies = [text for text in texts
                   if text.get("beat") == "letter" and text.get("kind") == "beat"]
        self.assertEqual(len(replies), 1)
        self.assertTrue(replies[0]["ref"].startswith("S/06/letter/"))

    def test_the_letter_is_not_offered_after_the_reply(self) -> None:
        from sim.core.log import read_log

        entries = read_log(run.day_log_path(run.fork_dir(self.root, "S"), 7))
        self.assertFalse([entry for entry in entries
                          if entry["kind"] == "model_call"
                          and entry["payload"]["purpose"] == "person.letter"])


class MissingLetterTests(unittest.TestCase):
    def test_a_missing_letter_file_logs_one_note_and_appends_nothing(self) -> None:
        from sim.core.log import read_log
        from tests.support import run_fake_day

        with tempfile.TemporaryDirectory() as name:
            root = create_run(Path(name) / "runs", "5eed0013", 1.0, "noletter")
            for day in range(1, 7):
                state, _backend = run_fake_day(root, day)
            self.assertEqual(state["letters"], [])
            notes = [entry["payload"] for entry in
                     read_log(run.day_log_path(run.fork_dir(root, "S"), 6))
                     if entry["kind"] == "note"
                     and entry["payload"].get("what") == "letter_missing"]
            self.assertTrue(notes)
            self.assertEqual(notes[0]["id"], "day-06")


if __name__ == "__main__":
    unittest.main()
