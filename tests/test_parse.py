from __future__ import annotations

import unittest

from sim.day import parse
from sim.day.runner import MemoryLogWriter


class FakePort:
    def __init__(self, texts):
        self.texts = list(texts)
        self.calls = []

    def complete(self, call_id, purpose, messages, params=None):
        self.calls.append((call_id, purpose, messages))
        return self.texts.pop(0)


class ParserTests(unittest.TestCase):
    def test_wake_with_notes_and_without(self) -> None:
        result = parse.parse_wake("A morning.\n\nNOTES:\nRing the office.")
        self.assertTrue(result.ok)
        self.assertEqual(result.fields["prose"], "A morning.")
        self.assertEqual(result.fields["notes"], "Ring the office.")
        result = parse.parse_wake("A morning only.")
        self.assertTrue(result.ok)
        self.assertEqual(result.fields["notes"], "")
        self.assertFalse(parse.parse_wake("   ").ok)

    def test_routine_writes_and_bad_marker(self) -> None:
        text = "The car was cold.\n\nWRITE notebook-hours.md:\nOliwia: 3 hill starts."
        result = parse.parse_routine(text)
        self.assertTrue(result.ok)
        self.assertEqual(result.fields["prose"], "The car was cold.")
        self.assertEqual(result.fields["writes"]["notebook-hours.md"],
                         "Oliwia: 3 hill starts.")
        bad = parse.parse_routine("A day.\n\nWRITE Bad Name.md:\nwords")
        self.assertTrue(bad.ok)
        self.assertEqual(bad.fields["writes"], {})
        self.assertTrue(bad.fields["bad_writes"])
        self.assertIn("WRITE Bad Name.md:", bad.fields["prose"])

    def test_event_and_journal(self) -> None:
        self.assertTrue(parse.parse_event("I stopped the car.").ok)
        self.assertFalse(parse.parse_event("").ok)
        self.assertEqual(parse.parse_journal("Wednesday. 8 hours.").fields["text"],
                         "Wednesday. 8 hours.")

    def test_social_end_bracket_and_speaker_cut(self) -> None:
        result = parse.parse_social("I saw the light.\n(She nods.)\nEND")
        self.assertTrue(result.ok)
        self.assertTrue(result.fields["ended"])
        self.assertIn("(She nods.)", result.fields["text"])
        self.assertNotIn("END", result.fields["text"])
        cut = parse.parse_social("I said it was late.\nDorota: and then more")
        self.assertTrue(cut.ok)
        self.assertTrue(cut.fields["cut"])
        self.assertEqual(cut.fields["text"], "I said it was late.")
        self.assertTrue(parse.parse_social("END").ok)
        self.assertFalse(parse.parse_social("").ok)

    def test_other_uses_the_same_social_rules(self) -> None:
        result = parse.parse_other("The radio is on.\nEND")
        self.assertTrue(result.ok)
        self.assertTrue(result.fields["ended"])

    def test_free_action_notes_write_and_lookup(self) -> None:
        text = (
            "I put the kettle on.\n\nNOTES:\nRing the office.\n\n"
            "WRITE overlock.md:\nMoved the looper back.\n\n"
            "LOOK UP: needle bar height\nACTION: computer"
        )
        result = parse.parse_free(text, ["computer", "bed"])
        self.assertTrue(result.ok)
        self.assertEqual(result.fields["prose"], "I put the kettle on.")
        self.assertEqual(result.fields["notes"], "Ring the office.")
        self.assertEqual(result.fields["writes"]["overlock.md"],
                         "Moved the looper back.")
        self.assertEqual(result.fields["lookup"], "needle bar height")
        self.assertEqual(result.fields["action"], "computer")
        missing = parse.parse_free("I sat down.", ["bed"])
        self.assertFalse(missing.ok)
        unoffered = parse.parse_free("I sat down.\nACTION: garage", ["bed"])
        self.assertFalse(unoffered.ok)
        self.assertTrue(parse.parse_free("I sat down.\nACTION: bed", ["bed"]).ok)

    def test_free_accepts_lookup_or_notes_after_action(self) -> None:
        after_lookup = (
            "I sit down at the desk.\n\n"
            "ACTION: computer\n\n"
            "LOOK UP: Textima 517 service manual"
        )
        result = parse.parse_free(after_lookup, ["computer", "bed"])
        self.assertTrue(result.ok)
        self.assertEqual(result.fields["prose"], "I sit down at the desk.")
        self.assertEqual(result.fields["action"], "computer")
        self.assertEqual(result.fields["lookup"], "Textima 517 service manual")

        after_notes = (
            "I put the envelope down.\n"
            "ACTION: notes\n"
            "NOTES: Letter on the table."
        )
        result = parse.parse_free(after_notes, ["notes", "bed"])
        self.assertTrue(result.ok)
        self.assertEqual(result.fields["prose"], "I put the envelope down.")
        self.assertEqual(result.fields["action"], "notes")
        self.assertEqual(result.fields["notes"], "Letter on the table.")

        between_notes_and_prose = (
            "NOTES:\nFirst note.\n"
            "ACTION: project:overlock\n"
            "I check the plate."
        )
        result = parse.parse_free(between_notes_and_prose, ["project:overlock"])
        self.assertTrue(result.ok)
        self.assertEqual(result.fields["notes"], "First note.")
        self.assertEqual(result.fields["action"], "project:overlock")
        self.assertEqual(result.fields["prose"], "I check the plate.")

        trailing_dot = parse.parse_free("I turn off the light.\nACTION: bed.", ["bed"])
        self.assertTrue(trailing_dot.ok)
        self.assertEqual(trailing_dot.fields["action"], "bed")

    def test_free_fallback_keeps_blocks_and_lookup(self) -> None:
        from sim.day.beats import DayRun

        class StubPort:
            def complete(self, call_id, purpose, messages, params=None):
                return "computer"

        class StubWorld:
            def prompt_spec(self, purpose):
                return {}

            def render_prompt(self, purpose, slots):
                return [{"role": "user", "content": str(slots)}]

        run = object.__new__(DayRun)
        run.port = StubPort()
        run.log = MemoryLogWriter()
        run.world = StubWorld()
        run.fork_id = "S"
        run.day = 2
        fallback = run._free_fallback(
            [{"key": "computer", "line": "the computer"}], step=3)
        res = fallback(
            "I go to the desk.\nNOTES: check 517\n"
            "WRITE overlock.md\n517 plate\n\n"
            "LOOK UP: Textima 517 lower looper\nACTION: bad_key"
        )
        self.assertTrue(res.ok)
        self.assertEqual(res.fields["action"], "computer")
        self.assertEqual(res.fields["prose"], "I go to the desk.")
        self.assertEqual(res.fields["notes"], "check 517")
        self.assertEqual(res.fields["writes"], {"overlock.md": "517 plate"})
        self.assertEqual(res.fields["lookup"], "Textima 517 lower looper")

    def test_letter_not_tonight_and_reply(self) -> None:
        nothing = parse.parse_letter("NOT TONIGHT")
        self.assertTrue(nothing.ok)
        self.assertIsNone(nothing.fields["reply"])
        reply = parse.parse_letter("Kuba,\n\nIt is cold here.")
        self.assertTrue(reply.ok)
        self.assertIn("Kuba", reply.fields["reply"])
        self.assertFalse(parse.parse_letter(" ").ok)

    def test_referee_event_known_unknown_number_prose_and_default(self) -> None:
        ids = ["take_jar", "leave_jar"]
        self.assertEqual(parse.choose_single("take_jar", ids, "take_jar"), "take_jar")
        self.assertEqual(parse.choose_single("leave_jar", ids, "take_jar"), "leave_jar")
        for answer in ("7", "unknown_id", "she takes the jar", "default", ""):
            self.assertEqual(parse.choose_single(answer, ids, "take_jar"), "take_jar")

    def test_referee_social_and_verdict(self) -> None:
        ids = ["matter_settled", "asked:be_asked", "nothing"]
        self.assertEqual(
            parse.parse_referee_social("matter_settled, asked:be_asked", ids),
            ["matter_settled", "asked:be_asked"],
        )
        self.assertEqual(
            parse.parse_referee_social("matter_settled, unknown_id", ids),
            ["matter_settled"],
        )
        self.assertEqual(parse.parse_referee_social("prose here", ids), ["nothing"])
        self.assertEqual(parse.parse_referee_social("default", ids), ["nothing"])
        self.assertEqual(parse.parse_referee_verdict("third_or_later"),
                         "third_or_later")
        self.assertEqual(parse.parse_referee_verdict("default"), "none")


class ReaskTests(unittest.TestCase):
    def test_reask_then_success_with_attempt_call_ids(self) -> None:
        port = FakePort(["", "Prose here.\nNOTES:\nThe pad line."])
        log = MemoryLogWriter()
        result = parse.call_with_reask(
            port, log, fork_id="S", day=1, beat="wake", step=0,
            purpose="person.wake", messages=[{"role": "user", "content": "Begin."}],
            parser=parse.parse_wake,
        )
        self.assertTrue(result.ok)
        self.assertEqual([call[0] for call in port.calls],
                         ["S/01/wake/0/0", "S/01/wake/0/1"])
        self.assertTrue(port.calls[1][2][-1]["content"].endswith(
            "The page is empty. Write it."))
        parse_entries = [e for e in log.entries if e["kind"] == "parse"]
        self.assertEqual(len(parse_entries), 2)
        self.assertEqual([e["payload"]["ok"] for e in parse_entries], [False, True])
        outputs = [e for e in log.entries if e["kind"] == "beat_output"]
        self.assertEqual(len(outputs), 1)
        self.assertFalse(outputs[0]["payload"]["fallback"])
        self.assertEqual(outputs[0]["payload"]["notes"], "The pad line.")

    def test_second_failure_uses_empty_fallback(self) -> None:
        port = FakePort(["", ""])
        log = MemoryLogWriter()
        result = parse.call_with_reask(
            port, log, fork_id="S", day=3, beat="event", step=0,
            purpose="person.event", messages=[{"role": "user", "content": "Go."}],
            parser=parse.parse_event,
        )
        self.assertFalse(result.ok)
        outputs = [e for e in log.entries if e["kind"] == "beat_output"]
        self.assertTrue(outputs[-1]["payload"]["fallback"])
        self.assertEqual(outputs[-1]["payload"]["prose"], "")

    def test_free_reask_line_carries_the_offers_and_referee_fallback(self) -> None:
        port = FakePort(["", "I did nothing in particular."])
        log = MemoryLogWriter()
        called = {}

        def fallback(text: str) -> parse.ParseResult:
            called["text"] = text
            return parse.ParseResult(True, {"action": "window", "fallback": "referee.free"})

        result = parse.call_with_reask(
            port, log, fork_id="S", day=2, beat="free", step=1,
            purpose="person.free",
            messages=[{"role": "user", "content": "The room."}],
            parser=parse.parser_for("person.free", ["window", "bed"]),
            offers=["window", "bed"], fallback=fallback,
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.fields["action"], "window")
        self.assertIn("copied exactly: window, bed",
                      port.calls[1][2][-1]["content"])
        self.assertEqual(called["text"], "I did nothing in particular.")


if __name__ == "__main__":
    unittest.main()
