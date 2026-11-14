"""The secret gate, readiness growth and the tell scan (B4b choice 3)."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from sim.core import run
from sim.core.ops import StateRecorder
from sim.day import slots
from sim.day.runner import MemoryLogWriter
from sim.world import secrets
from sim.world.world import World

# people.md section 4, readiness with no trigger: readiness0 + growth * day.
TABLE = {
    "marek.hanover": [0.32, 0.44, 0.58, 0.72, 0.86],
    "marek.weronika_lessons": [0.10, 0.10, 0.10, 0.10, 0.10],
    "weronika.lessons": [0.05, 0.05, 0.05, 0.05, 0.05],
    "zbigniew.sale": [0.16, 0.22, 0.29, 0.36, 0.43],
    "bogusia.overlock_sold": [0.21, 0.27, 0.34, 0.41, 0.48],
    "bogusia.lease": [0.36, 0.43, 0.52, 0.60, 0.69],
    "rysiek.manual": [0.15, 0.18, 0.21, 0.23, 0.26],
    "rysiek.hands": [0.05, 0.07, 0.09, 0.11, 0.13],
    "teresa.cataract": [0.16, 0.21, 0.26, 0.32, 0.37],
    "teresa.son": [0.45, 0.45, 0.45, 0.45, 0.45],
}
CHECK_DAYS = (1, 7, 14, 21, 28)


class FakeDraws:
    """One life draw value for every secret gate, with the keys recorded."""

    def __init__(self, u: float):
        self.u = u
        self.keys: list[str] = []

    def life(self, key: str, used_for: str, beat: str = "plan",
             step: int = 0) -> float:
        self.keys.append(key)
        return self.u


class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        from sim.cli.new_run import create_run

        cls.root = create_run(Path(cls.temp.name) / "runs", "5eed0007", 1.0,
                              "gate")
        cls.world = World.load(cls.root)
        cls.day0 = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def setUp(self) -> None:
        self.state = copy.deepcopy(self.day0)
        self.log = MemoryLogWriter()

    def test_readiness_with_no_trigger_matches_people_md(self) -> None:
        for day in range(1, 29):
            if day in CHECK_DAYS:
                column = CHECK_DAYS.index(day)
                for key, values in TABLE.items():
                    who, secret = key.split(".", 1)
                    with self.subTest(day=day, secret=key):
                        self.assertEqual(
                            round(self.state["others"][who]["secrets"][secret]
                                  ["readiness"], 2),
                            values[column])
            rec = StateRecorder(self.state, self.log, day=day, beat="night",
                                step=6)
            secrets.grow_readiness(self.state, day, self.world, rec)

    def test_day_zero_starts_at_readiness0_plus_one_day(self) -> None:
        self.assertAlmostEqual(
            self.state["others"]["marek"]["secrets"]["hanover"]["readiness"],
            0.32, places=4)
        self.assertAlmostEqual(
            self.state["others"]["bogusia"]["secrets"]["lease"]["readiness"],
            0.362, places=4)

    def test_gate_reads_readiness_plus_jitter(self) -> None:
        hanover = self.state["others"]["marek"]["secrets"]["hanover"]
        hanover["readiness"] = 0.5
        draws = FakeDraws(0.5)
        gates = secrets.gate_for(self.state, self.world, draws, 5, "marek",
                                 beat="social", step=0)
        self.assertEqual(gates["hanover"], "if_asked")
        self.assertEqual(draws.keys[0], "gate:5:social:marek:hanover")
        self.assertIn("weronika_lessons", gates)  # every unrevealed secret

    def test_thresholds_and_jitter(self) -> None:
        hanover = self.state["others"]["marek"]["secrets"]["hanover"]
        for readiness, u, expected in (
            (0.3, 0.5, "hide"),
            (0.3, 0.0, "hide"),
            (0.5, 0.5, "if_asked"),
            (0.4, 0.0, "hide"),
            (0.4, 1.0, "if_asked"),
            (0.9, 0.0, "tell"),
            (0.9, 1.0, "tell"),
        ):
            hanover["readiness"] = readiness
            with self.subTest(readiness=readiness, u=u):
                gates = secrets.gate_for(
                    self.state, self.world, FakeDraws(u), 5, "marek")
                self.assertEqual(gates["hanover"], expected)

    def test_revealed_secrets_have_no_gate(self) -> None:
        secret = self.state["others"]["weronika"]["secrets"]["lessons"]
        secret["revealed_day"] = 2
        draws = FakeDraws(0.5)
        gates = secrets.gate_for(self.state, self.world, draws, 5, "weronika")
        self.assertEqual(gates, {})

    def test_growth_is_one_op_per_unrevealed_secret(self) -> None:
        rec = StateRecorder(self.state, self.log, day=1, beat="night", step=6)
        secrets.grow_readiness(self.state, 1, self.world, rec)
        causes = [entry["payload"].get("cause") for entry in self.log.entries
                  if entry["kind"] == "state_op"]
        self.assertTrue(causes)
        self.assertEqual(set(causes), {"formula:secret_growth"})
        # The three secrets with growth 0 write no op.
        self.assertEqual(len(causes), 7)

    def test_tell_scan_only_reads_hide_gates(self) -> None:
        person = self.world.people["marek"]
        text = "I signed for the crew VAN near hanover."
        gates = {"hanover": "hide"}
        hits = secrets.tell_hits(text, person, gates)
        self.assertIn(("hanover", "the crew van"), hits)
        self.assertIn(("hanover", "near Hanover"), hits)
        self.assertEqual(secrets.tell_hits(text, person,
                                           {"hanover": "if_asked"}), [])
        self.assertEqual(secrets.tell_hits("Nothing to say.", person, gates), [])

    def test_o_state_carries_gate_and_revealed_lines(self) -> None:
        gates = {"hanover": "hide"}
        text = slots.other_state(self.state, self.world, "marek", 3,
                                 gates=gates)
        self.assertIn("The crew van", text)
        self.assertIn(self.world.line("gate", "hide"), text)
        self.state["others"]["marek"]["secrets"]["hanover"]["revealed_day"] = 2
        self.state["others"]["marek"]["secrets"]["weronika_lessons"]["revealed_day"] = 2
        text = slots.other_state(self.state, self.world, "marek", 3, gates={})
        self.assertIn("She knows this now.", text)
        self.assertNotIn(self.world.line("gate", "hide"), text)

    def test_o_state_mood_line_appears_only_past_the_threshold(self) -> None:
        self.state["others"]["marek"]["mood"] = -0.31
        text = slots.other_state(self.state, self.world, "marek", 3)
        self.assertIn(self.world.line("mood", "below"), text)
        self.state["others"]["marek"]["mood"] = 0.0
        text = slots.other_state(self.state, self.world, "marek", 3)
        self.assertNotIn(self.world.line("mood", "below"), text)
        self.assertNotIn(self.world.line("mood", "above"), text)

    def test_o_state_shows_the_agenda_item_without_its_label(self) -> None:
        text = slots.other_state(self.state, self.world, "teresa", 3)
        self.assertIn("Friday 11:00", text)
        self.assertNotIn("agenda:yard_walkround", text)

    def test_o_memory_is_at_most_five_and_a_bracket(self) -> None:
        memory = self.world.people["marek"].get("memory_of_her", [])
        self.assertEqual(len(memory), 5)
        text = slots.other_memory(self.state, self.world, "marek", 6,
                                  {"date": self.world.date(6)})
        lines = [line for line in text.splitlines() if line.strip()]
        self.assertLessEqual(len(lines), 5)
        self.assertTrue(lines[0].startswith("("))


class OtherCallLeakTests(unittest.TestCase):
    """The re-ask after a tell and the second-hit leak note."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        from sim.cli.new_run import create_run

        cls.root = create_run(Path(cls.temp.name) / "runs", "5eed0007", 1.0,
                              "leak")
        cls.world = World.load(cls.root)
        cls.state = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def _run_reply(self, replies: list[str]):
        from sim.day.beats import DayRun
        from sim.core import blobs, canon
        from sim.model.meter import CostMeter
        from sim.model.port import ModelPort
        from sim.model.fake import FakeBackend

        calls: list[dict] = []

        def other(messages, call_id: str = "") -> str:
            calls.append({"call_id": call_id,
                          "last": messages[-1]["content"]})
            return replies[min(len(calls) - 1, len(replies) - 1)]

        backend = FakeBackend(self.world.config, {"other.marek": other})
        port = ModelPort(self.world.config, backend,
                         meter=CostMeter(float("inf")), run_dir=self.root)
        log = MemoryLogWriter()
        plan = {"date": self.world.date(1), "weather": {"line": "Fog."}}
        day_run = DayRun(copy.deepcopy(self.state), self.world, plan, log,
                         port, 1, "S", -0.15)
        day_run.current_gates = {"hanover": "hide"}
        person = self.world.people["marek"]
        social = {"who": "marek", "where": "the kitchen", "when": "evening"}
        turns = [{"speaker": "her", "text": "You are late."}]
        result = day_run._other_call("marek", person, social, turns, 1, False)
        return result, calls, log

    def test_first_leaf_gets_the_hide_line_repeated(self) -> None:
        result, calls, log = self._run_reply(
            ["I signed for the crew van on Tuesday.",
             "The shift was long. That is all."])
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["call_id"], "S/01/social/1/0")
        self.assertEqual(calls[1]["call_id"], "S/01/social/1/1")
        self.assertIn("You said more than you meant to", calls[1]["last"])
        self.assertIn(self.world.people["marek"]["secrets"][0]["text"],
                      calls[1]["last"])
        self.assertEqual(result.fields["text"], "The shift was long. That is all.")
        self.assertFalse([entry for entry in log.entries
                          if entry["kind"] == "note"
                          and entry["payload"].get("what") == "leak"])

    def test_a_second_hit_is_kept_and_logged(self) -> None:
        result, calls, log = self._run_reply(
            ["I signed for the crew van on Tuesday.",
             "The crew van goes at six; I signed for it."])
        self.assertEqual(len(calls), 2)
        self.assertIn("crew van", result.fields["text"])
        leaks = [entry["payload"] for entry in log.entries
                 if entry["kind"] == "note"
                 and entry["payload"].get("what") == "leak"]
        self.assertTrue(leaks)
        self.assertTrue(all(leak["who"] == "marek" for leak in leaks))
        self.assertTrue(all(leak["secret"] == "hanover" for leak in leaks))
        self.assertTrue(any("crew van" in leak["tell"] for leak in leaks))

    def test_a_clean_reply_is_one_call(self) -> None:
        result, calls, log = self._run_reply(["The shift was long."])
        self.assertEqual(len(calls), 1)
        self.assertEqual(result.fields["text"], "The shift was long.")


if __name__ == "__main__":
    unittest.main()
