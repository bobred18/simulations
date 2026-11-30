from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.day import referee
from sim.day.runner import MemoryLogWriter
from sim.world.world import World
from tests.support import make_world_run


class FakePort:
    def __init__(self, answer: str):
        self.answer = answer
        self.calls = []

    def complete(self, call_id, purpose, messages, params=None):
        self.calls.append({
            "call_id": call_id,
            "purpose": purpose,
            "messages": messages,
            "params": params,
        })
        return self.answer


class RefereeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_world_run(Path(cls.temp.name))
        cls.world = World.load(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def call(self, answer: str, options=None, default_id="take_jar"):
        options = options or [("take_jar", "she takes the jar"),
                              ("leave_jar", "she leaves the jar")]
        port = FakePort(answer)
        log = MemoryLogWriter()
        chosen = referee.call_single(
            port, log, self.world, fork_id="S", day=1, beat="event", step=0,
            purpose="referee.event",
            slots={"situation": "A jar.", "her_text": "She took it.",
                   "options": referee.option_lines(options)},
            options=options, default_id=default_id,
        )
        entry = [item for item in log.entries if item["kind"] == "referee"][-1]
        return chosen, entry["payload"], port

    def test_ids_numbers_unknown_prose_and_default_all_choose_as_specified(self) -> None:
        chosen, payload, _ = self.call("take_jar")
        self.assertEqual(chosen, "take_jar")
        self.assertFalse(payload["defaulted"])
        for answer in ("leave_jar", "7", "unknown_id", "she takes the jar", "default", ""):
            with self.subTest(answer=answer):
                chosen, payload, _ = self.call(answer)
                expected = "leave_jar" if answer == "leave_jar" else "take_jar"
                self.assertEqual(chosen, expected)
                self.assertEqual(payload["chosen"], expected)
                self.assertEqual(payload["answer"], answer)
                self.assertEqual(payload["options"], ["take_jar", "leave_jar"])
                self.assertIn("defaulted", payload)

    def test_referee_calls_temperature_zero_and_logs_the_list(self) -> None:
        _chosen, _payload, port = self.call("take_jar")
        self.assertEqual(port.calls[-1]["params"], {"temperature": 0})
        self.assertEqual(port.calls[-1]["purpose"], "referee.event")
        self.assertEqual(port.calls[-1]["call_id"], "S/01/event/1000/0")

    def test_social_option_list_and_unknown_dropping(self) -> None:
        options = referee.social_options(
            {"person": {"relationships": {}}, "others": {}},
            self.world, "rysiek", self.world.config)
        self.assertIn(("matter_settled",
                       "something that stood between them is closed in this talk"),
                      options)
        self.assertIn(("asked:be_asked", "she asks: that she asks about the manual"),
                      options)
        port = FakePort("matter_settled, not_a_real_id")
        log = MemoryLogWriter()
        chosen = referee.call_social(
            port, log, self.world, fork_id="S", day=1, beat="social", step=0,
            slots={"conversation": "Rysiek: Tej.", "options": "matter_settled: x"},
            options=options,
        )
        self.assertEqual(chosen, ["matter_settled"])
        payload = [item for item in log.entries if item["kind"] == "referee"][-1]["payload"]
        self.assertFalse(payload["defaulted"])
        self.assertIn("nothing", payload["options"])

    def test_secret_label_quotes_the_tells(self) -> None:
        # T32 (run c1, E2 day 8): Rysiek said the manual was in a box in his
        # cellar with eleven loopers, but the referee saw only "the manual
        # comes out" and did not tick secret_told:manual.
        import json
        people_dir = Path(__file__).resolve().parents[1] / "world_src" / "people"
        rysiek = json.loads((people_dir / "rysiek.json").read_text(encoding="utf-8"))

        class OneWorld:
            people = {"rysiek": rysiek}
            trigger_index: list = []

        options = dict(referee.social_options(
            {"person": {"relationships": {}}, "others": {}},
            OneWorld(), "rysiek", self.world.config))
        label = options["secret_told:manual"]
        self.assertTrue(label.startswith('Rysiek gives away the secret "manual"'))
        for tell in ("in my cellar", "eleven loopers", "the needle bar sits high"):
            self.assertIn(f'"{tell}"', label)
        self.assertIn("other words", label)
        self.assertNotIn("comes out", label)
        # A revealed secret leaves the list.
        revealed = {"person": {"relationships": {}}, "others": {"rysiek": {
            "secrets": {"manual": {"revealed_day": 8}}}}}
        ids = [option_id for option_id, _label in referee.social_options(
            revealed, OneWorld(), "rysiek", self.world.config)]
        self.assertNotIn("secret_told:manual", ids)
        self.assertIn("secret_told:hands", ids)
        # Every secret of every person gets its tells into its label.
        for path in sorted(people_dir.glob("*.json")):
            person = json.loads(path.read_text(encoding="utf-8"))
            for secret in person.get("secrets", []):
                with self.subTest(person=person["id"], secret=secret["id"]):
                    text = referee.secret_label(person, secret)
                    for tell in secret["tells"]:
                        self.assertIn(tell, text)

    def test_secret_label_without_tells_or_called(self) -> None:
        label = referee.secret_label({"id": "x", "name": "Jan Nowak"},
                                     {"id": "old_debt", "tells": []})
        self.assertEqual(label, 'Jan Nowak gives away the secret "old debt"')

    def test_social_prose_is_nothing_and_logged_as_defaulted(self) -> None:
        options = referee.social_options(
            {"person": {"relationships": {}}, "others": {}},
            self.world, "rysiek", self.world.config)
        port = FakePort("I think they made peace.")
        log = MemoryLogWriter()
        chosen = referee.call_social(
            port, log, self.world, fork_id="S", day=1, beat="social", step=0,
            slots={"conversation": "x", "options": "y"}, options=options,
        )
        self.assertEqual(chosen, ["nothing"])
        payload = [item for item in log.entries if item["kind"] == "referee"][-1]["payload"]
        self.assertTrue(payload["defaulted"])

    def test_verdict_known_and_unknown(self) -> None:
        for answer, expected, defaulted in (
            ("first", "first", False),
            ("none", "none", False),
            ("default", "none", True),
            ("third time", "none", True),
        ):
            with self.subTest(answer=answer):
                port = FakePort(answer)
                log = MemoryLogWriter()
                chosen = referee.call_verdict(
                    port, log, self.world, fork_id="S", day=1, beat="routine",
                    step=0, pupil_name="Oliwia", her_text="She drove well.",
                )
                self.assertEqual(chosen, expected)
                payload = [item for item in log.entries
                           if item["kind"] == "referee"][-1]["payload"]
                self.assertEqual(payload["defaulted"], defaulted)


if __name__ == "__main__":
    unittest.main()
