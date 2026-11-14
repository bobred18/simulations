from __future__ import annotations

import unittest
from pathlib import Path

from sim.room.extract import extract, extract_html

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "web"


class WikipediaExtractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = (FIXTURES / "wikipedia_like.html").read_text(encoding="utf-8")
        cls.base = "https://en.wikipedia.org/wiki/Steam_engine"
        cls.page = extract(cls.html, cls.base)

    def test_title_loses_the_wikipedia_suffix(self) -> None:
        self.assertEqual(self.page.title, "Steam engine")

    def test_paragraph_text_is_kept_and_whitespace_is_collapsed(self) -> None:
        self.assertEqual(
            self.page.text,
            "A steam engine uses steam to drive a piston. steam, piston and mail.\n\n"
            "The first practical steam engines pumped water from mines. "
            "Newcomen improved the design. piston again and outside.\n\n"
            "Later engines turned wheels and drove machines. "
            "The boiler is heated by coal.",
        )

    def test_navigation_furniture_script_style_and_tables_are_dropped(self) -> None:
        lowered = self.page.text.lower()
        for junk in (
            "header text",
            "navigation text",
            "role navigation",
            "contents text",
            "aside text",
            "form text",
            "infobox text",
            "edit this page",
            "reference list text",
            "navbox text",
            "table text",
            "footer text",
            "noscript text",
            "script text",
            "window.junk",
            "a list item",
        ):
            self.assertNotIn(junk, lowered)

    def test_reference_marks_are_removed(self) -> None:
        self.assertNotIn("[1]", self.page.text)
        self.assertNotIn("[citation needed]", self.page.text.lower())

    def test_links_are_absolute_ordered_and_deduplicated(self) -> None:
        self.assertEqual(
            self.page.links,
            [
                "https://en.wikipedia.org/wiki/Steam_engine",
                "https://en.wikipedia.org/wiki/Piston",
                "https://en.wikipedia.org/wiki/Thomas_Newcomen",
                "https://other.example/page",
            ],
        )
        self.assertNotIn("#", " ".join(self.page.links))
        self.assertNotIn("mailto:", " ".join(self.page.links))

    def test_published_uses_the_strongest_meta_date(self) -> None:
        self.assertEqual(self.page.published, "2016-08-04")

    def test_extract_html_is_an_alias(self) -> None:
        self.assertEqual(extract_html(self.html, self.base), self.page)


class BlogExtractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = (FIXTURES / "blog_like.html").read_text(encoding="utf-8")
        cls.page = extract(cls.html, "https://wood.example/workbench")

    def test_plain_title_is_unchanged(self) -> None:
        self.assertEqual(self.page.title, "Building a workbench")

    def test_json_ld_published_date_is_used_and_modified_date_is_not(self) -> None:
        self.assertEqual(self.page.published, "2019-05-06")
        self.assertNotEqual(self.page.published, "2026-01-09")

    def test_list_items_are_kept_when_there_are_fewer_than_three_paragraphs(self) -> None:
        self.assertIn("Measure twice and cut once.", self.page.text)
        self.assertIn("Keep the offcuts for small repairs.", self.page.text)

    def test_anchor_fragment_is_dropped(self) -> None:
        self.assertEqual(self.page.links, ["https://wood.example/photos"])


class SmallExtractTests(unittest.TestCase):
    def test_en_dash_title_suffix_and_entities(self) -> None:
        page = extract(
            "<title>Tom &amp; Jerry \u2013 Wikipedia</title>"
            "<main><p>One &amp; two.</p></main>",
            "https://example.org/",
        )
        self.assertEqual(page.title, "Tom & Jerry")
        self.assertEqual(page.text, "One & two.")

    def test_empty_html_has_empty_parts(self) -> None:
        page = extract("", "https://example.org/")
        self.assertEqual((page.title, page.text, page.links, page.published),
                         ("", "", [], None))

    def test_list_without_main_content_is_not_kept(self) -> None:
        page = extract("<body><ul><li>Loose item.</li></ul></body>", "https://x/")
        self.assertEqual(page.text, "")

    def test_bracketed_non_reference_text_is_kept(self) -> None:
        page = extract(
            "<main><p>A note [not a reference] remains.</p></main>",
            "https://x/",
        )
        self.assertIn("[not a reference]", page.text)



class ClassTokenTests(unittest.TestCase):
    def test_a_class_that_only_contains_a_marker_is_kept(self) -> None:
        # Wikipedia's <html> has the class "vector-toc-available"; a substring
        # rule dropped the whole page (found by the B5a live smoke).
        html = (
            '<html class="client-js vector-toc-available"><body>'
            '<div class="mw-body-content"><p>Kept text.</p>'
            '<div class="toc"><p>Dropped toc.</p></div>'
            '<ol class="references"><li>Dropped ref.</li></ol>'
            '<p>More kept.</p></div></body></html>'
        )
        page = extract(html, "https://en.wikipedia.org/wiki/X")
        self.assertEqual(page.text, "Kept text.\n\nMore kept.")


if __name__ == "__main__":
    unittest.main()
