"""Search adapters for the room (contracts 7.10).

``WikipediaSearch`` is the live, keyless adapter chosen in session 5: English
Wikipedia, timeless material and no news.  ``ShelfSearch`` is the fake over
``shelf.jsonl``.  Both sit behind ``search(q) -> list[Result]`` and both drop
news hosts from their results.  This module imports no network module; the
adapter only calls the injected fetcher.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from sim.room import settings
from sim.room.fetch import FakeFetcher, Page
from sim.room.passage import content_words

TAG_RE = re.compile(r"<[^>]*>")
SPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class Result:
    """One search result; supports both attribute and mapping access."""

    url: str
    title: str
    snippet: str

    def __getitem__(self, key: str) -> str:
        if key in {"url", "title", "snippet"}:
            return getattr(self, key)
        raise KeyError(key)

    def __contains__(self, key: object) -> bool:
        return key in {"url", "title", "snippet"}

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    def keys(self) -> tuple[str, str, str]:
        return ("url", "title", "snippet")

    def items(self) -> tuple[tuple[str, str], ...]:
        return (("url", self.url), ("title", self.title), ("snippet", self.snippet))

    def as_dict(self) -> dict[str, str]:
        return {"url": self.url, "title": self.title, "snippet": self.snippet}


def _quote(value: str, safe: str = "") -> str:
    """Percent-encode UTF-8 bytes without importing ``urllib``."""
    out: list[str] = []
    for byte in value.encode("utf-8"):
        character = chr(byte)
        if (
            (48 <= byte <= 57)
            or (65 <= byte <= 90)
            or (97 <= byte <= 122)
            or character in safe
        ):
            out.append(character)
        else:
            out.append(f"%{byte:02X}")
    return "".join(out)


def _plain_text(value: Any) -> str:
    text = TAG_RE.sub(" ", str(value or ""))
    return SPACE_RE.sub(" ", html.unescape(text)).strip()


def _host(url: str) -> str:
    """Extract a lower-case host from an http(s) URL without ``urllib``."""
    if "://" not in url:
        return ""
    authority = url.split("://", 1)[1].split("/", 1)[0]
    authority = re.split(r"[?#]", authority, 1)[0]
    authority = authority.rsplit("@", 1)[-1].strip().lower()
    if authority.startswith("["):
        return authority[1:].split("]", 1)[0]
    return authority.rsplit(":", 1)[0].rstrip(".")


def _is_news(url: str, domains: Iterable[str]) -> bool:
    host = _host(url).rstrip(".")
    for domain in domains:
        parent = str(domain).strip().lower().lstrip(".").rstrip(".")
        if host == parent or host.endswith("." + parent):
            return True
    return False


def _keep(urls: list[Result], config: Mapping[str, Any] | None) -> list[Result]:
    # ``config`` is the already-resolved ``web`` section.
    domains = (config or {}).get("news_domains", [])
    return [item for item in urls if not _is_news(item.url, domains)]


def _any_word_query(q: str) -> str:
    """``a OR b OR c`` over the query's distinct content words, else ``""``."""
    words: list[str] = []
    for word in content_words(q):
        if word not in words:
            words.append(word)
    if len(words) < 2:
        return ""
    return " OR ".join(words)


class WikipediaSearch:
    """The English Wikipedia search adapter over an injected fetcher."""

    API = "https://en.wikipedia.org/w/api.php"

    def __init__(self, fetcher: Any, config: Mapping[str, Any] | None = None) -> None:
        self.fetcher = fetcher
        self.config = settings(config)

    def search(self, q: str) -> list[Result]:
        """Search for every word first, then for any of them.

        Wikipedia's search matches a page only when it holds every word, so
        a long, specific want ("textima 517 overlock manual") finds nothing.
        Run c1 had 16 of 16 web lookups end as ``none`` that way.  When the
        strict search is empty and the query has two or more content words,
        a second search joins them with ``OR`` and Wikipedia ranks the pages
        that hold most of them first.
        """
        results = self._search(q)
        if results:
            return results
        loose = _any_word_query(q)
        if not loose:
            return results
        return self._search(loose)

    def _search(self, q: str) -> list[Result]:
        limit = int(self.config["search_limit"])
        encoded = _quote(q)
        url = (
            f"{self.API}?action=query&list=search&srsearch={encoded}"
            f"&srlimit={limit}&srnamespace=0&format=json&utf8=1"
        )
        page = self.fetcher.fetch(url, accept=("application/json",))
        try:
            payload = json.loads(page.text)
        except (TypeError, ValueError, AttributeError):
            return []
        if not isinstance(payload, dict):
            return []
        query = payload.get("query")
        if not isinstance(query, dict):
            return []
        search = query.get("search")
        if not isinstance(search, list):
            return []

        results: list[Result] = []
        for item in search:
            if not isinstance(item, dict):
                continue
            title = _plain_text(item.get("title", ""))
            if not title:
                continue
            path = _quote(title.replace(" ", "_"), safe="_-./")
            result = Result(
                url=f"https://en.wikipedia.org/wiki/{path}",
                title=title,
                snippet=_plain_text(item.get("snippet", "")),
            )
            results.append(result)
        return _keep(results, self.config)


class ShelfSearch:
    """Rank the frozen shelf by shared content words."""

    def __init__(
        self,
        shelf_items: Iterable[Mapping[str, Any]],
        config: Mapping[str, Any] | None = None,
    ) -> None:
        self.items = [dict(item) for item in shelf_items]
        self.config = settings(config)

    def search(self, q: str) -> list[Result]:
        query_words = set(content_words(q))
        scored: list[tuple[int, str, Mapping[str, Any]]] = []
        for item in self.items:
            item_id = str(item.get("id", ""))
            words = set(
                content_words(
                    f"{item.get('title', '')} {item.get('excerpt', '')}"
                )
            )
            score = len(query_words & words)
            if score:
                scored.append((score, item_id, item))
        scored.sort(key=lambda row: (-row[0], row[1]))

        limit = int(self.config["shelf_limit"])
        snippet_words = int(self.config["shelf_snippet_words"])
        results: list[Result] = []
        for _score, item_id, item in scored[:limit]:
            excerpt = SPACE_RE.sub(
                " ", str(item.get("excerpt", "")).replace("\u00a0", " ")
            ).strip()
            snippet = " ".join(excerpt.split()[:snippet_words])
            results.append(
                Result(
                    url=f"shelf://{item_id}",
                    title=str(item.get("title", "")),
                    snippet=snippet,
                )
            )
        return _keep(results, self.config)


class ShelfFetcher(FakeFetcher):
    """The fake fetcher over shelf items, with local ``shelf://`` links."""

    def __init__(
        self,
        shelf_items: Iterable[Mapping[str, Any]],
        config: Mapping[str, Any] | None = None,
    ) -> None:
        del config
        ordered = sorted(
            (dict(item) for item in shelf_items),
            key=lambda item: str(item.get("id", "")),
        )
        ids = [str(item.get("id", "")) for item in ordered]
        pages: dict[str, Page] = {}
        for index, item in enumerate(ordered):
            item_id = ids[index]
            links = [f"shelf://{next_id}" for next_id in ids[index + 1:index + 4]]
            excerpt = str(item.get("excerpt", ""))
            pages[f"shelf://{item_id}"] = Page(
                url=f"shelf://{item_id}",
                final_url=f"shelf://{item_id}",
                status=200,
                content_type="text/plain",
                title=str(item.get("title", "")),
                text=excerpt,
                links=links,
                published=None,
            )
        super().__init__(pages)


__all__ = ["Result", "ShelfFetcher", "ShelfSearch", "WikipediaSearch"]
