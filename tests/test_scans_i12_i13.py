"""The I12 and I13 request scans and the forbidden list (contracts 10)."""

from __future__ import annotations

import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

from sim.checks.scans import scan_run
from sim.cli.__main__ import main
from sim.core import blobs, canon, log as log_module, run
from sim.core.fsutil import write_json_atomic
from sim.day import templates
from sim.world.world import World
from tests.support import (
    REPO,
    current_versions,
    make_run_dir,
    make_world_run,
    run_fake_day,
)

TELL = "the advance is spent"
DIALS = {"compassion": 38, "orderliness": 80, "assertiveness": 70}


def _person() -> dict[str, Any]:
    return {
        "id": "zbigniew",
        "name": "Zbigniew Marczak",
        "dials": {"assertiveness": 25, "politeness": 80, "volatility": 30},
        "secrets": [{
            "id": "sale",
            "text": "He is selling the school.",
            "tells": [TELL],
        }],
    }


def make_scan_run(base: Path, run_id: str, messages: list[dict[str, str]], *,
                  day: int = 1, revealed_day: int | None = None,
                  leak_note: dict[str, Any] | None = None,
                  forbidden_lines: list[str] | None = None,
                  people: list[dict[str, Any]] | None = None,
                  purpose: str = "person.wake") -> Path:
    """A tiny run with one model_call; enough for both scans."""
    root = make_run_dir(base, run_id=run_id)
    fork = run.fork_dir(root, "S")
    world_dir = root / "world"
    people_dir = world_dir / "people"
    people_dir.mkdir(parents=True, exist_ok=True)
    if people is None:
        people = [_person()]
    for person in people:
        write_json_atomic(people_dir / f"{person['id']}.json", person)
    if forbidden_lines is not None:
        (world_dir / "forbidden.txt").write_bytes(
            ("\n".join(forbidden_lines) + "\n").encode("utf-8"))

    day_zero = {"person": {"dials": dict(DIALS)}, "others": {}}
    run.write_snapshot(fork, 0, day_zero)
    state = {
        "person": {"dials": dict(DIALS)},
        "others": {
            person["id"]: {
                "secrets": {
                    secret["id"]: {"revealed_day": revealed_day}
                    for secret in person.get("secrets", [])
                },
            }
            for person in people
        },
    }
    run.write_snapshot(fork, day, state)

    request = {"model": "fake", "params": {}, "messages": messages}
    blob = blobs.put(root, request)
    writer = log_module.LogWriter(run.day_log_path(fork, day), clock=lambda: "t")
    writer.write(day, "wake", 0, "model_call", {
        "call_id": f"S/{day:02d}/wake/0/0",
        "purpose": purpose,
        "model": "fake",
        "params": {},
        "request_blob": blob,
        "request_hash": canon.canonical_hash(request),
        "response_text": "",
        "usage": {"in": 0, "out": 0, "cache_hit": 0},
        "cost_usd": 0.0,
        "cost_nusd": 0,
        "wall_ms": 0,
    })
    if leak_note is not None:
        writer.write(day, "wake", 1, "note", leak_note)
    return root


def user_message(text: str) -> list[dict[str, str]]:
    return [{"role": "user", "content": text}]


class I12Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def test_planted_tell_before_revealed_day_is_a_hit(self) -> None:
        root = make_scan_run(
            self.base, "before",
            user_message(f"Before work I heard that {TELL}."),
            revealed_day=None,
        )
        hits = scan_run(root, "S")
        secret_hits = [
            hit for hit in hits
            if hit["invariant"] == "I12" and hit["term"] == TELL
        ]
        self.assertEqual(len(secret_hits), 1)
        hit = secret_hits[0]
        self.assertEqual(hit["day"], 1)
        self.assertEqual(hit["call_id"], "S/01/wake/0/0")
        self.assertEqual(hit["purpose"], "person.wake")
        for key in ("invariant", "day", "call_id", "purpose", "term", "detail"):
            self.assertIn(key, hit)

    def test_planted_tell_at_or_after_revealed_day_is_not_a_hit(self) -> None:
        root = make_scan_run(
            self.base, "after",
            user_message(f"Today she learned that {TELL}."),
            day=2, revealed_day=1,
        )
        hits = scan_run(root, "S")
        self.assertEqual(
            [hit for hit in hits
             if hit["invariant"] == "I12" and hit["term"] == TELL],
            [],
        )

    def test_same_day_leak_note_allows_the_hit(self) -> None:
        root = make_scan_run(
            self.base, "leak",
            user_message(f"He told her that {TELL}."),
            revealed_day=None,
            leak_note={
                "what": "leak",
                "who": "zbigniew",
                "secret": "sale",
                "tell": TELL.upper(),
            },
        )
        self.assertEqual(scan_run(root, "S"), [])

    def test_missing_day_snapshot_gives_no_reveal_allowance(self) -> None:
        root = make_scan_run(
            self.base, "missing",
            user_message(f"He told her that {TELL}."),
            day=3,
        )
        run.snapshot_path(run.fork_dir(root, "S"), 3).unlink()
        hits = scan_run(root, "S")
        self.assertIn(
            ("I12", TELL),
            [(hit["invariant"], hit["term"]) for hit in hits],
        )

    def test_forbidden_line_is_an_i12_hit(self) -> None:
        root = make_scan_run(
            self.base, "forbidden",
            user_message("The canary is in the mine."),
            forbidden_lines=["# a comment is skipped", "canary"],
        )
        hits = scan_run(root, "S")
        self.assertEqual(
            [(hit["invariant"], hit["term"]) for hit in hits],
            [("I12", "canary")],
        )

    def test_i12_scans_only_person_purposes(self) -> None:
        root = make_scan_run(
            self.base, "harness",
            user_message("The canary is in the mine."),
            forbidden_lines=["canary"],
            purpose="referee.social",
        )
        self.assertEqual(scan_run(root, "S"), [])


class I13Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def test_dial_name_before_a_number_is_a_hit(self) -> None:
        root = make_scan_run(
            self.base, "number",
            user_message("Compassion 38 at the desk."),
        )
        hits = scan_run(root, "S")
        self.assertEqual(
            [(hit["invariant"], hit["term"]) for hit in hits],
            [("I13", "compassion")],
        )

    def test_two_dial_names_on_one_line_are_a_hit(self) -> None:
        root = make_scan_run(
            self.base, "two",
            user_message("Orderliness and assertiveness both show in the yard."),
        )
        hits = scan_run(root, "S")
        two_name = [hit for hit in hits if hit["invariant"] == "I13"]
        self.assertEqual(len(two_name), 1)
        self.assertIn("orderliness", two_name[0]["term"])
        self.assertIn("assertiveness", two_name[0]["term"])

    def test_two_dial_names_on_separate_lines_are_not_a_hit(self) -> None:
        root = make_scan_run(
            self.base, "lines",
            user_message("Orderliness.\nAssertiveness."),
        )
        self.assertEqual(scan_run(root, "S"), [])

    def test_i13_scans_every_purpose(self) -> None:
        root = make_scan_run(
            self.base, "any-purpose",
            user_message("Compassion 38 at the desk."),
            purpose="referee.social",
        )
        self.assertEqual(
            [(hit["invariant"], hit["term"]) for hit in scan_run(root, "S")],
            [("I13", "compassion")],
        )


class CliScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def test_returns_one_with_a_hit_and_zero_when_clean(self) -> None:
        hit_root = make_scan_run(
            self.base / "hit", "hit",
            user_message(f"Before work I heard that {TELL}."),
        )
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(["scan", "--run", str(hit_root), "--fork", "S"])
        self.assertEqual(code, 1)
        lines = output.getvalue().splitlines()
        self.assertIn(f"I12 1 S/01/wake/0/0 person.wake: {TELL}", lines)
        self.assertEqual(lines[-1], "scan: 1 hit(s)")

        clean_root = make_scan_run(
            self.base / "clean", "clean",
            user_message("An ordinary morning at home."),
        )
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(["scan", "--run", str(clean_root), "--fork", "S"])
        self.assertEqual(code, 0)
        self.assertEqual(output.getvalue().splitlines()[-1], "scan: 0 hit(s)")


class CleanRunTests(unittest.TestCase):
    def test_clean_fake_run_scans_empty(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_world_run(Path(name))
            shutil.copyfile(REPO / "world_src" / "forbidden.txt",
                            root / "world" / "forbidden.txt")
            # The frozen world's hash changed; make the fixture records and the
            # day-0 snapshot carry the recomputed versions before the day gate.
            versions = current_versions(root)
            record = run.read_run(root)
            record["versions"] = versions
            run.write_run(root, record)
            fork = run.fork_dir(root, "S")
            day_zero = run.read_snapshot(fork, 0)
            day_zero["versions"] = versions
            run.write_snapshot(fork, 0, day_zero)
            run_fake_day(root, 1)
            self.assertEqual(scan_run(root, "S"), [])


class RealPromptTests(unittest.TestCase):
    def test_person_wake_render_contains_no_forbidden_line(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            temp = Path(name)
            root = make_world_run(temp / "world_run")
            shutil.copyfile(REPO / "world_src" / "prompts.json",
                            root / "world" / "prompts.json")
            world = World.load(root)
            spec = world.prompt_spec("person.wake")
            compiled = templates.compile_template(
                spec["template"], world.prompts["blocks"])
            slots = {slot: "" for slot in templates.SLOT_RE.findall(compiled)}
            slots["identity"] = world.identity_slot_text()
            slots["voice"] = world.voice_slot_text()
            messages = world.render_prompt("person.wake", slots)

            forbidden = [
                line.strip()
                for line in (REPO / "world_src" / "forbidden.txt")
                .read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.strip().startswith("#")
            ]
            scan_root = make_scan_run(
                temp / "scan", "prompts", messages,
                people=[], forbidden_lines=forbidden,
            )
            self.assertEqual(scan_run(scan_root, "S"), [])


if __name__ == "__main__":
    unittest.main()
