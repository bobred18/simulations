from __future__ import annotations

import unittest

from sim.day import templates


class TemplateTests(unittest.TestCase):
    def test_span_vanishes_with_its_line_break(self) -> None:
        template = "A\n[[A heading:\n{x}\n]]B"
        empty = templates.render(template, {"x": ""})
        self.assertEqual(empty, [{"role": "user", "content": "A\nB"}])
        full = templates.render(template, {"x": "the text"})
        self.assertEqual(full[0]["content"], "A\nA heading:\nthe text\nB")

    def test_missing_slot_is_refused(self) -> None:
        # Strict rendering (B4b choice 1): an absent key is a caller bug, while
        # an empty string is a valid value.
        with self.assertRaises(templates.TemplateError):
            templates.render("[[{not_here}\n]]tail", {})
        messages = templates.render("[[{not_here}\n]]tail", {"not_here": ""})
        self.assertEqual(messages[0]["content"], "tail")

    def test_block_is_inlined(self) -> None:
        template = "before <<frame>> after"
        messages = templates.render(template, {}, {"frame": "MIDDLE"})
        self.assertEqual(messages[0]["content"], "before MIDDLE after")

    def test_at_at_at_splits_system_and_user(self) -> None:
        template = "You are a clerk.\n\n@@@\nHer text:\n{her_text}\n"
        messages = templates.render(template, {"her_text": "I went home."})
        self.assertEqual(messages, [
            {"role": "system", "content": "You are a clerk."},
            {"role": "user", "content": "Her text:\nI went home."},
        ])

    def test_template_without_split_is_one_user_message(self) -> None:
        self.assertEqual(
            templates.render("plain {x}", {"x": "text"}),
            [{"role": "user", "content": "plain text"}],
        )

    def test_literal_json_braces_are_untouched(self) -> None:
        template = '{"mood": {"valence": "-M"}, "n": 1}'
        self.assertEqual(templates.render(template, {})[0]["content"], template)

    def test_slot_names_are_lowercase_letters_and_underscores(self) -> None:
        template = "{x} {not-a-slot} {Upper} {two words}"
        messages = templates.render(template, {"x": "one"})
        self.assertEqual(messages[0]["content"],
                         "one {not-a-slot} {Upper} {two words}")

    def test_two_slots_in_a_span_are_refused(self) -> None:
        with self.assertRaises(templates.TemplateError):
            templates.render("[[{a}{b}\n]]", {"a": "1", "b": "2"})

    def test_unknown_block_is_refused(self) -> None:
        with self.assertRaises(templates.TemplateError):
            templates.render("<<missing>>", {}, {})

    def test_fixed_text_keeps_headings_and_drops_slots(self) -> None:
        text = templates.fixed_text("[[A heading:\n{x}\n]]tail", {})
        self.assertIn("A heading:", text)
        self.assertNotIn("{x}", text)
        self.assertNotIn("[[", text)


if __name__ == "__main__":
    unittest.main()
