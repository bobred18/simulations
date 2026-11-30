from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from sim.room.cache import CacheMiss, CacheRefused, WebCache as _WebCache
from sim.room.fetch import FetchRefused, NoNetwork, Page
from sim.room.search import Result
from tests.support import web_config

CACHE_CONFIG = web_config()


class WebCache(_WebCache):
    """Every test cache gets the full run config (B5b settings rule)."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("config", CACHE_CONFIG)
        super().__init__(*args, **kwargs)


class CountingSearcher:
    def __init__(self, results: list[Result]) -> None:
        self.results = results
        self.calls = 0

    def search(self, q: str) -> list[Result]:
        del q
        self.calls += 1
        return self.results


class CountingFetcher:
    def __init__(self, page: Page | None = None, refusal: str | None = None) -> None:
        self.page = page
        self.refusal = refusal
        self.calls = 0

    def fetch(self, url: str, method: str = "GET", accept=None):
        del method, accept
        self.calls += 1
        if self.refusal is not None:
            raise FetchRefused(self.refusal)
        if self.page is None:
            raise FetchRefused("status")
        return self.page


def make_page(url: str, text: str = "Some page text.", published: str | None = None) -> Page:
    return Page(
        url=url,
        final_url=url,
        status=200,
        content_type="text/html; charset=utf-8",
        title="A title",
        text=text,
        links=[],
        published=published,
    )


class SearchCacheTests(unittest.TestCase):
    def test_live_search_is_written_then_read_as_a_hit(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            searcher = CountingSearcher(
                [Result(url="https://example.org/a", title="A", snippet="snippet")]
            )
            cache = WebCache(root, searcher, NoNetwork(), live=True)
            first, first_hit = cache.search("q")
            second, second_hit = cache.search("q")
            self.assertFalse(first_hit)
            self.assertTrue(second_hit)
            self.assertEqual(searcher.calls, 1)
            self.assertEqual(first, second)
            self.assertEqual(first[0].url, "https://example.org/a")
            self.assertEqual(second[0].title, "A")

    def test_search_record_is_canonical_json_with_lf(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            cache = WebCache(
                root,
                CountingSearcher([Result("https://example.org/a", "A", "s")]),
                NoNetwork(),
                live=True,
            )
            cache.search("q")
            path = cache.search_path("q")
            self.assertEqual(path.name, f"{WebCache.search_key('q')}.json")
            data = path.read_bytes()
            self.assertTrue(data.endswith(b"\n"))
            self.assertNotIn(b"\r", data)
            self.assertTrue(data.startswith(b'{"fetched_at":'))
            record = json.loads(data)
            self.assertEqual(record["q"], "q")
            self.assertEqual(record["results"][0]["url"], "https://example.org/a")


class RefusingSearcher:
    def __init__(self) -> None:
        self.calls = 0

    def search(self, q: str):
        del q
        self.calls += 1
        raise FetchRefused("connect")


class SearchRefusalCacheTests(unittest.TestCase):
    def test_a_search_refusal_is_cached_and_replayed(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            searcher = RefusingSearcher()
            live = WebCache(root, searcher, NoNetwork(), live=True)
            with self.assertRaises(CacheRefused) as first:
                live.search("q")
            self.assertEqual(first.exception.reason, "connect")
            self.assertEqual(searcher.calls, 1)
            record = json.loads(live.search_path("q").read_bytes())
            self.assertEqual(record["refused"], "connect")
            self.assertEqual(record["results"], [])

            replay = WebCache(root, NoNetwork(), NoNetwork(), live=False)
            with self.assertRaises(CacheRefused) as second:
                replay.search("q")
            self.assertEqual(second.exception.reason, "connect")
            self.assertEqual(searcher.calls, 1)


class PageCacheTests(unittest.TestCase):
    def test_live_page_is_written_then_read_as_a_hit(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            fetcher = CountingFetcher(
                make_page("https://example.org/a", "Page text.", "2000-01-01")
            )
            cache = WebCache(root, NoNetwork(), fetcher, live=True)
            first, first_hit = cache.page("https://example.org/a")
            second, second_hit = cache.page("https://example.org/a")
            self.assertFalse(first_hit)
            self.assertTrue(second_hit)
            self.assertEqual(fetcher.calls, 1)
            self.assertEqual(first.text, "Page text.")
            self.assertEqual(second.title, "A title")
            record = json.loads(cache.page_path("https://example.org/a").read_bytes())
            self.assertEqual(record["fetched_at"].endswith("Z"), True)

    def test_refusal_is_cached_as_a_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            fetcher = CountingFetcher(refusal="status")
            cache = WebCache(root, NoNetwork(), fetcher, live=True)
            first = cache.page("https://example.org/missing")
            second = cache.page("https://example.org/missing")
            self.assertEqual(first, (None, False))
            self.assertEqual(second, (None, True))
            self.assertEqual(fetcher.calls, 1)
            record = json.loads(cache.page_path("https://example.org/missing").read_bytes())
            self.assertEqual(record, {"refused": "status", "url": "https://example.org/missing"})

    def test_recent_page_is_refused_and_cached_as_recent(self) -> None:
        # T61: the cache dates a fetch in UTC.  The test used the local
        # date.today(), which is a day ahead of UTC from 00:00 to 01:00 in
        # Poland, so the page looked one day in the future and the test
        # failed.  The cache clock is fixed here instead.
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            fetcher = CountingFetcher(
                make_page("https://example.org/news", "Fresh.", "2026-11-30")
            )
            cache = WebCache(root, NoNetwork(), fetcher, live=True)
            with mock.patch("sim.room.cache._now_iso",
                            return_value="2026-11-30T23:30:00Z"):
                self.assertEqual(cache.page("https://example.org/news"), (None, False))
            self.assertEqual(cache.page("https://example.org/news"), (None, True))
            self.assertEqual(fetcher.calls, 1)
            record = json.loads(cache.page_path("https://example.org/news").read_bytes())
            self.assertEqual(record["refused"], "recent")

    def test_news_age_limit_can_be_overridden(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            fetcher = CountingFetcher(
                make_page("https://example.org/old", "Old.", "2000-01-01")
            )
            cache = WebCache(
                root,
                NoNetwork(),
                fetcher,
                live=True,
                config=web_config(news_max_age_days=100_000),
            )
            self.assertEqual(cache.page("https://example.org/old"), (None, False))
            record = json.loads(cache.page_path("https://example.org/old").read_bytes())
            self.assertEqual(record["refused"], "recent")


class ReplayCacheTests(unittest.TestCase):
    def test_replay_reads_stored_files_and_raises_cache_miss_on_missing(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            live = WebCache(
                root,
                CountingSearcher([Result("https://example.org/a", "A", "s")]),
                CountingFetcher(make_page("https://example.org/a", "Stored.")),
                live=True,
            )
            live.search("stored query")
            live.page("https://example.org/a")

            replay = WebCache(root, NoNetwork(), NoNetwork(), live=False)
            results, search_hit = replay.search("stored query")
            page, page_hit = replay.page("https://example.org/a")
            self.assertTrue(search_hit)
            self.assertTrue(page_hit)
            self.assertEqual(results[0].url, "https://example.org/a")
            self.assertEqual(page.text, "Stored.")
            with self.assertRaises(CacheMiss) as search_miss:
                replay.search("missing query")
            self.assertEqual(search_miss.exception.key, WebCache.search_key("missing query"))
            with self.assertRaises(CacheMiss) as page_miss:
                replay.page("https://example.org/missing")
            self.assertEqual(page_miss.exception.key, WebCache.page_key("https://example.org/missing"))

    def test_replay_never_calls_the_searcher_or_fetcher(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            searcher = CountingSearcher([])
            fetcher = CountingFetcher(refusal="status")
            replay = WebCache(root, searcher, fetcher, live=False)
            with self.assertRaises(CacheMiss):
                replay.search("q")
            with self.assertRaises(CacheMiss):
                replay.page("https://example.org/a")
            self.assertEqual(searcher.calls, 0)
            self.assertEqual(fetcher.calls, 0)
            self.assertFalse((root / "web").exists())


class RaceTests(unittest.TestCase):
    def test_two_live_caches_return_the_first_stored_page(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            url = "https://example.org/race"
            barrier = threading.Barrier(2)
            real_link = os.link
            pages: list[Page] = []
            errors: list[BaseException] = []

            def linked(src, dst, *args, **kwargs):
                barrier.wait(timeout=5)
                return real_link(src, dst, *args, **kwargs)

            def worker(text: str) -> None:
                try:
                    cache = WebCache(
                        root,
                        NoNetwork(),
                        CountingFetcher(make_page(url, text)),
                        live=True,
                    )
                    page, _hit = cache.page(url)
                    if page is not None:
                        pages.append(page)
                except BaseException as exc:  # pragma: no cover - reported below
                    errors.append(exc)

            with mock.patch("sim.room.cache.os.link", side_effect=linked):
                threads = [
                    threading.Thread(target=worker, args=("first body",)),
                    threading.Thread(target=worker, args=("second body",)),
                ]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join(timeout=10)

            self.assertEqual(errors, [])
            self.assertEqual(len(pages), 2)
            self.assertEqual(len({page.text for page in pages}), 1)
            stored = json.loads((root / "web" / "pages" / f"{WebCache.page_key(url)}.json").read_bytes())
            self.assertEqual(stored["text"], pages[0].text)
            leftovers = [path.name for path in (root / "web" / "pages").iterdir()
                         if not path.name.endswith(".json")]
            self.assertEqual(leftovers, [])


if __name__ == "__main__":
    unittest.main()
