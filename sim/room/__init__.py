"""The room's web layer: feeds, fetcher, search cache and passages.

This package implements the web half of contracts 7.10 and the safety rules
of I16.  ``fetch.py`` is the only module here that opens a connection to the
outside world; ``extract.py`` additionally imports ``urllib.parse`` for URL
joining.  The other modules stay offline (contracts section 1 and I4).

All tunable values live in :data:`WEB_DEFAULTS`.  A caller may override any of
them with the optional ``config`` mapping accepted by every function that
reads one; B5b later moves these values into ``config/default.json``.
"""

from __future__ import annotations

from typing import Any, Mapping

WEB_DEFAULTS: dict[str, Any] = {
    # Fetcher (contracts 7.10 and I16).
    "user_agent": "sulmierz-sim/0.1 (research simulation)",
    "timeout_seconds": 10.0,
    "max_bytes": 2_000_000,
    "read_chunk_bytes": 65_536,
    "max_redirects": 3,
    "redirect_codes": (301, 302, 303, 307, 308),
    "allowed_ports": (80, 443),
    "accept": ("text/html", "text/plain"),
    # Lookup policy (contracts 7.10 and 8.4).
    "news_max_age_days": 60,
    "news_domains": [
        "onet.pl",
        "wp.pl",
        "interia.pl",
        "tvn24.pl",
        "gazeta.pl",
        "rp.pl",
        "wyborcza.pl",
        "polsatnews.pl",
        "rmf24.pl",
        "tokfm.pl",
        "radiozet.pl",
        "se.pl",
        "fakt.pl",
        "niezalezna.pl",
        "wpolityce.pl",
        "natemat.pl",
        "bbc.co.uk",
        "bbc.com",
        "cnn.com",
        "reuters.com",
        "theguardian.com",
        "nytimes.com",
        "apnews.com",
        "washingtonpost.com",
        "dw.com",
        "aljazeera.com",
        "bloomberg.com",
        "ft.com",
    ],
    "search_limit": 10,
    "shelf_limit": 5,
    "shelf_snippet_words": 30,
    "lookup_weights": {"hit": 0.75, "neighbour": 0.18, "far": 0.07},
    "lookup_max_tries": 3,
    # Passage picking (contracts 7.10 and 8.4).
    "passage_target_words": 250,
    "passage_max_words": 400,
    "habituated_max_words": 120,
}


def settings(config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return a copy of :data:`WEB_DEFAULTS` with ``config`` laid over it."""
    merged = dict(WEB_DEFAULTS)
    if config:
        merged.update(dict(config))
    return merged


__all__ = ["WEB_DEFAULTS", "settings"]
