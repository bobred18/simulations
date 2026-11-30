"""T32: the lens parser never cuts a loop line or a pitch mid-sentence."""

from __future__ import annotations

import unittest

from sim.ideas.lens import parse_lens

# A real lens.games answer from run c1 (spark behind blind-sheet idea 1).
# Line 3 has 27 words; c1's parser cut it to "... by how you filed".
C1_ANSWER = """TITLE: Four Faults in One Column

PITCH: You are a sewing-machine diagnostician who never touches the cloth. Each day a single fault arrives in words, and your only tool is a column: you stack the day's fault against every fault you have already written down, and read the column as one body. Two entries that seem unrelated become a single symptom; an entry that repeats every sixth stitch becomes a pattern you can name. The machine stays hidden. What you see is what you wrote.

LOOP:
1. Read today's fault, then choose which earlier entries to place it beside in the column, and in what order.
2. The game answers by showing what the column now implies — a contradiction, a rhythm, a cause that only appears when two lines sit adjacent.
3. The column is rewritten; some old entries are struck as symptoms, new blank lines open, and tomorrow's fault arrives already changed by how you filed today's.
"""


def answer(loop: list[str], pitch: str = "A pitch.") -> str:
    lines = [f"{index}. {line}" for index, line in enumerate(loop, 1)]
    return "TITLE: A title\nPITCH: " + pitch + "\nLOOP:\n" + "\n".join(lines) + "\n"


def words(count: int, start: int = 0) -> str:
    return " ".join(f"w{index}" for index in range(start, start + count))


class LensCutTests(unittest.TestCase):
    def test_c1_answer_keeps_whole_sentences(self) -> None:
        result = parse_lens(C1_ANSWER)
        self.assertTrue(result["ok"], result["detail"])
        self.assertTrue(result["loop"][2].endswith("by how you filed today's."))
        for line in result["loop"]:
            self.assertRegex(line, r"[.!?]$")
        self.assertTrue(result["pitch"].endswith("What you see is what you wrote."))

    def test_line_with_a_sentence_end_inside_25_words_is_cut_there(self) -> None:
        line = f"{words(10)} end. {words(20, 10)} more."
        result = parse_lens(answer([line, "Two.", "Three."]))
        self.assertTrue(result["ok"])
        self.assertEqual(result["loop"][0], f"{words(10)} end.")

    def test_one_long_sentence_is_kept_whole_up_to_40_words(self) -> None:
        line = f"{words(35)} end."
        result = parse_lens(answer([line, "Two.", "Three."]))
        self.assertEqual(result["loop"][0], line)

    def test_past_40_words_cut_at_last_sentence_end_or_marked(self) -> None:
        two = f"{words(30)} end. {words(20, 30)} more."
        result = parse_lens(answer([two, f"{words(50)} x", "Three."]))
        self.assertEqual(result["loop"][0], f"{words(30)} end.")
        self.assertEqual(result["loop"][1], words(40) + "...")

    def test_short_lines_and_closing_quotes_untouched(self) -> None:
        loop = ['You say "stop."', "The room answers (quietly.)", "It turns."]
        result = parse_lens(answer(loop))
        self.assertEqual(result["loop"], loop)
        line = f'{words(20)} "done." {words(10, 20)} tail.'
        self.assertEqual(parse_lens(answer([line, "B.", "C."]))["loop"][0],
                         f'{words(20)} "done."')

    def test_long_pitch_ends_on_a_sentence(self) -> None:
        pitch = f"{words(100)} end. {words(40, 100)} more."
        result = parse_lens(answer(["A.", "B.", "C."], pitch=pitch))
        self.assertEqual(result["pitch"], f"{words(100)} end.")
        result = parse_lens(answer(["A.", "B.", "C."], pitch=words(130)))
        self.assertEqual(result["pitch"], words(120) + "...")


if __name__ == "__main__":
    unittest.main()
