from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sim.room.cache import WebCache as _WebCache
from sim.room.fetch import FakeFetcher, NoNetwork, Page
from sim.room.passage import best_passage, passages
from sim.room.search import (
    Result,
    ShelfFetcher,
    ShelfSearch as _ShelfSearch,
    WikipediaSearch as _WikipediaSearch,
    _is_news,
)
from sim.room.web import resolve
from tests.support import web_config

SHELF = Path(__file__).resolve().parents[1] / "world_src" / "shelf.jsonl"
WEB = web_config()


def WebCache(*args, **kwargs):
    kwargs.setdefault("config", WEB)
    return _WebCache(*args, **kwargs)


def ShelfSearch(*args, **kwargs):
    kwargs.setdefault("config", WEB)
    return _ShelfSearch(*args, **kwargs)


def WikipediaSearch(*args, **kwargs):
    kwargs.setdefault("config", WEB)
    return _WikipediaSearch(*args, **kwargs)


def load_shelf() -> list[dict]:
    items = []
    for line in SHELF.read_text(encoding="utf-8").splitlines():
        if line.strip():
            items.append(json.loads(line))
    return items


def make_page(
    url: str,
    title: str = "A page",
    text: str = "Some useful text about the subject.",
    links: list[str] | None = None,
    published: str | None = None,
) -> Page:
    return Page(
        url=url,
        final_url=url,
        status=200,
        content_type="text/html; charset=utf-8",
        title=title,
        text=text,
        links=list(links or []),
        published=published,
    )


class StaticSearch:
    def __init__(self, results: list[Result]) -> None:
        self.results = results

    def search(self, q: str) -> list[Result]:
        del q
        return list(self.results)


def cache_for(root: Path, results: list[Result], pages: dict[str, Page]) -> WebCache:
    return WebCache(root, StaticSearch(results), FakeFetcher(pages), live=True)


class ResolveModeTests(unittest.TestCase):
    def test_mode_boundaries_are_hit_neighbour_far(self) -> None:
        r0 = "https://example.org/0"
        r1 = "https://example.org/1"
        r2 = "https://example.org/2"
        results = [Result(r0, "Zero", ""), Result(r1, "One", ""), Result(r2, "Two", "")]
        pages = {
            r0: make_page(r0, links=[r1, r2]),
            r1: make_page(r1),
            r2: make_page(r2),
        }
        with tempfile.TemporaryDirectory() as name:
            cache = cache_for(Path(name), results, pages)
            cases = [
                (0.0, "hit"),
                (0.7499, "hit"),
                (0.75, "neighbour"),
                (0.9299, "neighbour"),
                (0.93, "far"),
                (0.9999, "far"),
            ]
            for index, (u_mode, expected) in enumerate(cases):
                with self.subTest(u_mode=u_mode):
                    result = resolve(cache, f"boundary-{index}", u_mode, 0.0)
                    self.assertIsNotNone(result)
                    self.assertEqual(result.mode, expected)

    def test_custom_weights_move_the_boundaries(self) -> None:
        r0 = "https://example.org/0"
        r1 = "https://example.org/1"
        results = [Result(r0, "Zero", ""), Result(r1, "One", "")]
        pages = {r0: make_page(r0, links=[r1]), r1: make_page(r1)}
        weights = {"hit": 0.5, "neighbour": 0.3, "far": 0.2}
        with tempfile.TemporaryDirectory() as name:
            cache = cache_for(Path(name), results, pages)
            self.assertEqual(resolve(cache, "cw-0", 0.49, 0.0, weights).mode, "hit")
            self.assertEqual(resolve(cache, "cw-1", 0.5, 0.0, weights).mode, "neighbour")
            self.assertEqual(resolve(cache, "cw-2", 0.79, 0.0, weights).mode, "neighbour")
            self.assertEqual(resolve(cache, "cw-3", 0.8, 0.0, weights).mode, "far")

    def test_neighbour_index_uses_u_pick(self) -> None:
        urls = [f"https://example.org/{index}" for index in range(4)]
        results = [Result(url, f"R{index}", "") for index, url in enumerate(urls)]
        pages = {url: make_page(url) for url in urls}
        cases = [(0.0, urls[1]), (0.49, urls[1]), (0.5, urls[2]), (0.99, urls[2])]
        with tempfile.TemporaryDirectory() as name:
            cache = cache_for(Path(name), results, pages)
            for index, (u_pick, expected) in enumerate(cases):
                with self.subTest(u_pick=u_pick):
                    result = resolve(cache, f"neighbour-{index}", 0.8, u_pick)
                    self.assertIsNotNone(result)
                    self.assertEqual(result.mode, "neighbour")
                    self.assertEqual(result.url, expected)

    def test_neighbour_uses_hit_when_there_is_only_one_result(self) -> None:
        url = "https://example.org/only"
        results = [Result(url, "Only", "")]
        pages = {url: make_page(url)}
        with tempfile.TemporaryDirectory() as name:
            cache = cache_for(Path(name), results, pages)
            result = resolve(cache, "one-result", 0.8, 0.99)
            self.assertEqual(result.mode, "neighbour")
            self.assertEqual(result.url, url)

    def test_far_follows_the_link_selected_by_u_pick(self) -> None:
        base = "https://example.org/base"
        links = [f"https://example.org/link-{index}" for index in range(3)]
        results = [Result(base, "Base", "")]
        pages = {base: make_page(base, links=links)}
        pages.update({url: make_page(url) for url in links})
        with tempfile.TemporaryDirectory() as name:
            cache = cache_for(Path(name), results, pages)
            first = resolve(cache, "far-0", 0.95, 0.0)
            last = resolve(cache, "far-1", 0.95, 0.999)
            self.assertEqual(first.mode, "far")
            self.assertEqual(first.url, links[0])
            self.assertEqual(last.url, links[2])
            self.assertEqual([entry["url"] for entry in first.fetches[1:]], [base, links[0]])

    def test_far_without_links_uses_the_neighbour_rule(self) -> None:
        r0 = "https://example.org/base"
        r1 = "https://example.org/next"
        results = [Result(r0, "Base", ""), Result(r1, "Next", "")]
        pages = {r0: make_page(r0), r1: make_page(r1)}
        with tempfile.TemporaryDirectory() as name:
            cache = cache_for(Path(name), results, pages)
            result = resolve(cache, "far-no-links", 0.95, 0.0)
            self.assertEqual(result.mode, "far")
            self.assertEqual(result.url, r1)


class ResolveFailureTests(unittest.TestCase):
    def test_a_refused_page_tries_the_next_result(self) -> None:
        urls = [f"https://example.org/{index}" for index in range(3)]
        results = [Result(url, f"R{index}", "") for index, url in enumerate(urls)]
        pages = {urls[1]: make_page(urls[1], text="Second result text.")}
        with tempfile.TemporaryDirectory() as name:
            cache = cache_for(Path(name), results, pages)
            result = resolve(cache, "fallback", 0.0, 0.0)
            self.assertIsNotNone(result)
            self.assertEqual(result.url, urls[1])
            self.assertEqual(result.excerpt, "Second result text.")
            self.assertEqual(
                [entry["url"] for entry in result.fetches[1:]],
                [urls[0], urls[1]],
            )
            self.assertFalse(result.fetches[1]["hit"])
            self.assertFalse(result.fetches[2]["hit"])

    def test_at_most_three_pages_are_tried(self) -> None:
        urls = [f"https://example.org/{index}" for index in range(5)]
        results = [Result(url, f"R{index}", "") for index, url in enumerate(urls)]
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            cache = cache_for(root, results, {})
            result = resolve(cache, "all-refused", 0.0, 0.0)
            self.assertEqual(result.mode, "none")
            self.assertEqual(len(result.fetches), 4)
            stored = list((root / "web" / "pages").glob("*.json"))
            self.assertEqual(len(stored), 3)

    def test_no_search_results_returns_a_none_result_with_its_fetch(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            cache = cache_for(root, [], {})
            result = resolve(cache, "nothing", 0.0, 0.0)
            self.assertEqual(result.mode, "none")
            self.assertEqual((result.url, result.title, result.excerpt),
                             ("", "", ""))
            self.assertEqual(result.words, 0)
            self.assertEqual(len(result.fetches), 1)
            self.assertEqual(result.fetches[0]["query"], "nothing")
            self.assertFalse(result.fetches[0]["hit"])

    def test_no_results_is_deterministic_on_a_second_call(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            cache = cache_for(root, [], {})
            first = resolve(cache, "nothing", 0.5, 0.5)
            second = resolve(cache, "nothing", 0.5, 0.5)
            self.assertEqual(first.mode, "none")
            self.assertEqual(second.mode, "none")
            self.assertTrue(second.fetches[0]["hit"])


class ResolveExcerptTests(unittest.TestCase):
    def test_max_words_caps_the_excerpt(self) -> None:
        url = "https://example.org/long"
        text = " ".join(f"word{index}" for index in range(300))
        with tempfile.TemporaryDirectory() as name:
            cache = cache_for(
                Path(name),
                [Result(url, "Long", "")],
                {url: make_page(url, text=text)},
            )
            result = resolve(cache, "word5", 0.0, 0.0, max_words=120)
            self.assertIsNotNone(result)
            self.assertEqual(result.words, 120)
            self.assertEqual(len(result.excerpt.split()), 120)

    def test_words_is_the_excerpt_word_count(self) -> None:
        url = "https://example.org/a"
        with tempfile.TemporaryDirectory() as name:
            cache = cache_for(
                Path(name),
                [Result(url, "A", "")],
                {url: make_page(url, text="one two three four five")},
            )
            result = resolve(cache, "three", 0.0, 0.0)
            self.assertEqual(result.words, len(result.excerpt.split()))

    def test_two_forks_over_one_folder_agree(self) -> None:
        r0 = "https://example.org/base"
        r1 = "https://example.org/linked"
        results = [Result(r0, "Base", "")]
        pages = {
            r0: make_page(r0, links=[r1], text="The base page explains the loom."),
            r1: make_page(r1, text="The linked page explains the loom."),
        }
        q = "loom"
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            live = cache_for(root, results, pages)
            first = resolve(live, q, 0.95, 0.0)
            replay = WebCache(root, NoNetwork(), NoNetwork(), live=False)
            second = resolve(replay, q, 0.95, 0.0)
            self.assertIsNotNone(first)
            self.assertEqual((first.url, first.excerpt), (second.url, second.excerpt))
            self.assertTrue(second.fetches[0]["hit"])
            self.assertTrue(all(entry["hit"] for entry in second.fetches[1:]))


class ShelfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.items = load_shelf()

    def test_shelf_search_ranks_shared_words_and_breaks_ties_by_id(self) -> None:
        items = [
            {"id": "b", "title": "Robin song", "excerpt": "A bird sings."},
            {"id": "a", "title": "Robin song", "excerpt": "A bird sings."},
            {"id": "c", "title": "Unrelated", "excerpt": "Nothing here."},
            {"id": "d", "title": "Robin notes", "excerpt": "One shared word."},
        ]
        search = ShelfSearch(items)
        results = search.search("robin song")
        self.assertEqual([item.url for item in results], ["shelf://a", "shelf://b", "shelf://d"])
        self.assertEqual(results[0]["title"], "Robin song")
        self.assertEqual(results[0].snippet, "A bird sings.")
        self.assertEqual(search.search("zzzz"), [])

    def test_shelf_fetcher_serves_items_and_three_next_links(self) -> None:
        fetcher = ShelfFetcher(self.items[:5])
        page = fetcher.fetch("shelf://sh-0001")
        self.assertEqual(page.title, self.items[0]["title"])
        self.assertEqual(page.text, self.items[0]["excerpt"])
        self.assertEqual(
            page.links,
            ["shelf://sh-0002", "shelf://sh-0003", "shelf://sh-0004"],
        )
        self.assertIsNone(page.published)

    def test_five_shelf_queries_resolve_deterministically(self) -> None:
        queries = [
            "sewing machine looper",
            "history of the post office",
            "how a diesel engine works",
            "robin song",
            "concrete",
        ]
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            cache = WebCache(
                root,
                ShelfSearch(self.items),
                ShelfFetcher(self.items),
                live=True,
            )
            for q in queries:
                with self.subTest(q=q):
                    first = resolve(cache, q, 0.0, 0.0)
                    second = resolve(cache, q, 0.0, 0.0)
                    self.assertIsNotNone(first)
                    self.assertGreater(first.words, 0)
                    self.assertTrue(first.excerpt)
                    self.assertEqual(
                        (first.url, first.excerpt),
                        (second.url, second.excerpt),
                    )
            self.assertEqual(resolve(cache, "zzzz qqqq", 0.0, 0.0).mode, "none")


class PassageTests(unittest.TestCase):
    def test_a_short_paragraph_takes_the_next_one(self) -> None:
        short = " ".join(["short"] * 80)
        long = " ".join(["long"] * 200)
        third = " ".join(["third"] * 200)
        result = passages(f"{short}\n\n{long}\n\n{third}", target=250)
        self.assertEqual([len(item.split()) for item in result], [280, 200])

    def test_a_long_paragraph_is_split_at_sentence_ends(self) -> None:
        sentence = " ".join(["word"] * 20) + "."
        paragraph = " ".join([sentence] * 8)
        chunks = passages(paragraph, target=20)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(chunk.endswith(".") for chunk in chunks))
        self.assertTrue(all(len(chunk.split()) <= 20 for chunk in chunks))

    def test_best_passage_prefers_the_most_overlap_and_keeps_earlier_ties(self) -> None:
        text = "robin song first.\n\nrobin song second.\n\nunrelated end."
        config = web_config(passage_target_words=4)
        self.assertEqual(
            best_passage(text, "robin song", config=config),
            "robin song first.",
        )
        self.assertEqual(best_passage(text, "zzzz", config=config), "robin song first.")

    def test_cut_falls_back_to_the_word_or_the_last_sentence_end(self) -> None:
        no_sentence_end = " ".join(["word"] * 200)
        self.assertEqual(len(best_passage(no_sentence_end, "word", max_words=120).split()), 120)
        with_an_end = ("word " * 80) + "stop. " + ("word " * 100) + "end."
        excerpt = best_passage(with_an_end, "word", max_words=120)
        self.assertTrue(excerpt.endswith("stop."))
        self.assertEqual(len(excerpt.split()), 81)


class SearchAdapterTests(unittest.TestCase):
    def test_wikipedia_search_parses_and_cleans_results(self) -> None:
        page = Page(
            url="https://en.wikipedia.org/w/api.php",
            final_url="https://en.wikipedia.org/w/api.php",
            content_type="application/json",
            text=json.dumps(
                {
                    "query": {
                        "search": [
                            {
                                "title": "Sewing machine",
                                "snippet": "<span class=\"searchmatch\">Sewing</span> &amp; stitch",
                            }
                        ]
                    }
                }
            ),
        )
        calls: list[dict] = []

        class Capturing:
            def fetch(self, url: str, method: str = "GET", accept=None):
                calls.append({"url": url, "method": method, "accept": accept})
                return page

        results = WikipediaSearch(Capturing()).search("sewing machine looper")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, "https://en.wikipedia.org/wiki/Sewing_machine")
        self.assertEqual(results[0].title, "Sewing machine")
        self.assertEqual(results[0].snippet, "Sewing & stitch")
        self.assertIn("srsearch=sewing%20machine%20looper", calls[0]["url"])
        self.assertIn("srlimit=10", calls[0]["url"])
        self.assertEqual(calls[0]["accept"], ("application/json",))

    def test_wikipedia_search_percent_quotes_special_characters(self) -> None:
        calls: list[str] = []
        page = Page("u", "u", text='{"query": {"search": []}}')
        page.final_url = "u"
        page.content_type = "application/json"

        class Capturing:
            def fetch(self, url: str, method: str = "GET", accept=None):
                del method, accept
                calls.append(url)
                return page

        WikipediaSearch(Capturing()).search("C++ & robin")
        self.assertIn("srsearch=C%2B%2B%20%26%20robin", calls[0])

    def test_wikipedia_search_falls_back_to_any_word(self) -> None:
        # T32 (run c1): Wikipedia's search needs every word, so all 16 web
        # lookups ("textima 517 overlock manual") came back empty.
        empty = json.dumps({"query": {"searchinfo": {"totalhits": 0}, "search": []}})
        found = json.dumps({"query": {"search": [
            {"title": "Overlock", "snippet": "An overlock is a stitch"},
        ]}})
        calls: list[str] = []

        class Capturing:
            def fetch(self, url: str, method: str = "GET", accept=None):
                del method, accept
                calls.append(url)
                text = found if "%20OR%20" in url else empty
                return Page(url, url, content_type="application/json", text=text)

        results = WikipediaSearch(Capturing()).search(
            "Textima 517 overlock manual the manual")
        self.assertEqual([item.title for item in results], ["Overlock"])
        self.assertEqual(len(calls), 2)
        self.assertIn("srsearch=Textima%20517%20overlock%20manual", calls[0])
        self.assertIn(
            "srsearch=textima%20OR%20517%20OR%20overlock%20OR%20manual&", calls[1])

    def test_wikipedia_search_no_fallback_for_one_word_or_a_hit(self) -> None:
        calls: list[str] = []
        hit = json.dumps({"query": {"search": [{"title": "Overlock"}]}})
        empty = json.dumps({"query": {"search": []}})

        class Capturing:
            def __init__(self, text: str) -> None:
                self.text = text

            def fetch(self, url: str, method: str = "GET", accept=None):
                del method, accept
                calls.append(url)
                return Page(url, url, content_type="application/json",
                            text=self.text)

        self.assertEqual(WikipediaSearch(Capturing(empty)).search("textima"), [])
        self.assertEqual(len(calls), 1)
        calls.clear()
        results = WikipediaSearch(Capturing(hit)).search("overlock stitch")
        self.assertEqual([item.title for item in results], ["Overlock"])
        self.assertEqual(len(calls), 1)

    def test_news_domains_match_parents_and_subdomains(self) -> None:
        domains = ["onet.pl", "bbc.co.uk"]
        self.assertTrue(_is_news("https://www.onet.pl/story", domains))
        self.assertTrue(_is_news("https://news.bbc.co.uk/today", domains))
        self.assertFalse(_is_news("https://notonet.pl/story", domains))
        self.assertFalse(_is_news("shelf://sh-0001", domains))


if __name__ == "__main__":
    unittest.main()
