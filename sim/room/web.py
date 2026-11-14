"""Resolve one lookup into a page and an excerpt.

``resolve`` is the single entry point B5b uses.  It reads the run-wide cache
for a search, chooses ``hit``, ``neighbour`` or ``far`` from the caller's
draws, and returns the fetch entries the caller logs (contracts 3.13 and
7.10).  No draw is computed here.  It never returns ``None``: a search with
no results, or with no usable page left, gives ``mode == "none"`` and the
fetch entries are kept.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Mapping

from sim.room.passage import best_passage

MODE_ORDER = ("hit", "neighbour", "far")


@dataclass
class WebResult:
    """One resolved lookup and the cache entries behind it."""

    mode: str
    url: str
    title: str
    excerpt: str
    words: int
    fetches: list[dict[str, Any]] = field(default_factory=list)

    def __getitem__(self, key: str) -> Any:
        if key in {"mode", "url", "title", "excerpt", "words", "fetches"}:
            return getattr(self, key)
        raise KeyError(key)

    def __contains__(self, key: object) -> bool:
        return key in {"mode", "url", "title", "excerpt", "words", "fetches"}

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    def keys(self) -> tuple[str, ...]:
        return ("mode", "url", "title", "excerpt", "words", "fetches")

    def items(self) -> tuple[tuple[str, Any], ...]:
        return tuple((key, getattr(self, key)) for key in self.keys())

    def as_dict(self) -> dict[str, Any]:
        return {key: getattr(self, key) for key in self.keys()}


def _field(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, Mapping):
        return value.get(name, default)
    return getattr(value, name, default)


def _key(cache: Any, method: str, value: str) -> str:
    lookup = getattr(cache, method, None)
    if callable(lookup):
        return str(lookup(value))
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:20]


def _choose_mode(u_mode: float, weights: Mapping[str, Any]) -> str:
    cumulative = 0.0
    for name in MODE_ORDER:
        cumulative += float(weights[name])
        if u_mode < cumulative:
            return name
    return "far"


def _neighbour_index(results: list[Any], u_pick: float) -> int:
    if len(results) < 2:
        return 0
    span = min(2, len(results) - 1)
    return 1 + int(u_pick * span)


def _link_index(links: list[str], u_pick: float) -> int:
    return min(max(0, int(u_pick * len(links))), len(links) - 1)


def _page_url(page: Any) -> str:
    return str(_field(page, "final_url", "") or _field(page, "url", ""))


def _page_title(page: Any, fallback: str) -> str:
    return str(_field(page, "title", "") or fallback)


def _build(
    mode: str,
    page: Any,
    q: str,
    max_words: int,
    fallback_title: str,
    fetches: list[dict[str, Any]],
) -> WebResult:
    excerpt = best_passage(str(_field(page, "text", "")), q, max_words)
    return WebResult(
        mode=mode,
        url=_page_url(page),
        title=_page_title(page, fallback_title),
        excerpt=excerpt,
        words=len(excerpt.split()),
        fetches=list(fetches),
    )


def _none_result(fetches: list[dict[str, Any]]) -> WebResult:
    """The deterministic empty answer (B5b): never ``None``."""
    return WebResult(
        mode="none",
        url="",
        title="",
        excerpt="",
        words=0,
        fetches=list(fetches),
    )


def resolve(
    cache: Any,
    q: str,
    u_mode: float,
    u_pick: float,
    weights: Mapping[str, Any] | None = None,
    max_words: int = 400,
) -> WebResult:
    """Resolve one query; ``mode == "none"`` when no usable page remains.

    ``u_mode`` and ``u_pick`` are plain floats drawn by the caller.  Every
    page attempt, including a refused one, appears in ``fetches`` in order.
    """
    config = getattr(cache, "config", None) or {}
    max_tries = int(config["lookup_max_tries"])
    results, search_hit = cache.search(q)
    fetches: list[dict[str, Any]] = [
        {
            "query": q,
            "cache_key": _key(cache, "search_key", q),
            "hit": search_hit,
        }
    ]
    if not results:
        return _none_result(fetches)

    page_calls = 0

    def load(url: str) -> Any | None:
        nonlocal page_calls
        if page_calls >= max_tries:
            return None
        page_calls += 1
        page, hit = cache.page(url)
        fetches.append(
            {
                "url": url,
                "cache_key": _key(cache, "page_key", url),
                "hit": hit,
            }
        )
        return page

    chosen_weights = dict(config["lookup_weights"])
    if weights is not None:
        chosen_weights.update(weights)
    mode = _choose_mode(u_mode, chosen_weights)

    if mode == "hit":
        for result in results[:max_tries]:
            url = str(_field(result, "url", ""))
            page = load(url)
            if page is not None:
                return _build(
                    mode, page, q, max_words, str(_field(result, "title", "")), fetches
                )
        return _none_result(fetches)

    if mode == "neighbour":
        start = _neighbour_index(results, u_pick)
        for result in results[start:start + max_tries]:
            url = str(_field(result, "url", ""))
            page = load(url)
            if page is not None:
                return _build(
                    mode, page, q, max_words, str(_field(result, "title", "")), fetches
                )
        return _none_result(fetches)

    # far: fetch result pages in order until one has a page, follow one link.
    for index, result in enumerate(results[:max_tries]):
        base_url = str(_field(result, "url", ""))
        base_page = load(base_url)
        if base_page is None:
            continue
        links = [str(link) for link in _field(base_page, "links", []) or []]
        if links:
            link = links[_link_index(links, u_pick)]
            linked_page = load(link)
            if linked_page is not None:
                return _build(
                    mode,
                    linked_page,
                    q,
                    max_words,
                    _page_title(base_page, str(_field(result, "title", ""))),
                    fetches,
                )
            continue

        # No links: use the neighbour rule.  If that is the same result page,
        # it is already in hand and needs no second cache call.
        target = _neighbour_index(results, u_pick)
        if target == index:
            return _build(
                mode, base_page, q, max_words, str(_field(result, "title", "")), fetches
            )
        for fallback in results[target:target + max_tries]:
            page = load(str(_field(fallback, "url", "")))
            if page is not None:
                return _build(
                    mode,
                    page,
                    q,
                    max_words,
                    str(_field(fallback, "title", "")),
                    fetches,
                )
        return _none_result(fetches)
    return _none_result(fetches)


__all__ = ["WebResult", "resolve"]
