"""Turn an HTML page into readable text.

The extractor follows contracts 7.10: ``html.parser`` only, navigation and
page furniture dropped, paragraphs kept, and links resolved to absolute
http/https URLs.  It also reads a publication date from the page metadata,
never from a modified date.  ``urllib.parse`` is used only for URL joining;
this module opens no connection.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urldefrag, urljoin

DROP_TAGS = frozenset(
    {
        "script",
        "style",
        "noscript",
        "nav",
        "header",
        "footer",
        "aside",
        "form",
        "table",
        "sup",
    }
)
CLASS_DROP_MARKERS = (
    "mw-editsection",
    "reference",
    "navbox",
    "infobox",
    "toc",
)
CLASS_DROP_EXTRA = frozenset({"references", "mw-references-wrap", "reflist"})
MAIN_IDS = frozenset({"content", "mw-content-text", "bodycontent", "main-content"})
VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
CITATION_RE = re.compile(r"\[\d+\]|\[citation needed\]", re.IGNORECASE)
WHITESPACE_RE = re.compile(r"\s+")
ISO_DATE_RE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
TITLE_SUFFIX_RE = re.compile(r"\s+[-\u2013]\s+Wikipedia\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class Extracted:
    """The parts of an HTML page the room keeps."""

    title: str
    text: str
    links: list[str]
    published: str | None


def _clean(value: str) -> str:
    """Collapse whitespace and drop reference marks from one text block."""
    value = value.replace("\u00a0", " ")
    value = CITATION_RE.sub("", value)
    return WHITESPACE_RE.sub(" ", value).strip()


def _iso_date(value: str | None) -> str | None:
    """Return the first valid ISO calendar date in ``value``."""
    if not value:
        return None
    match = ISO_DATE_RE.search(value)
    if match is None:
        return None
    candidate = match.group(1)
    try:
        return date.fromisoformat(candidate).isoformat()
    except ValueError:
        return None


def _attrs_map(attrs: list[tuple[str, str | None]]) -> dict[str, str]:
    return {name.lower(): (value or "") for name, value in attrs}


def _date_published(value: Any) -> str | None:
    """Find ``datePublished`` in a parsed JSON-LD object, if present."""
    if isinstance(value, dict):
        candidate = _iso_date(value.get("datePublished")) if isinstance(
            value.get("datePublished"), str
        ) else None
        if candidate is not None:
            return candidate
        for key, item in value.items():
            if key == "datePublished":
                continue
            found = _date_published(item)
            if found is not None:
                return found
    elif isinstance(value, list):
        for item in value:
            found = _date_published(item)
            if found is not None:
                return found
    return None


class _ExtractorParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self._open_tags: list[tuple[str, bool]] = []
        self._skip_tags: list[str] = []
        self._blocks: list[tuple[str, str]] = []
        self._links: list[str] = []
        self._seen_links: set[str] = set()
        self._title_parts: list[str] = []
        self._in_title = False
        self._block_tag: str | None = None
        self._block_depth = 0
        self._block_parts: list[str] = []
        self._block_links: list[str] = []
        self._meta_dates: list[tuple[int, str]] = []
        self._json_dates: list[str] = []
        self._json_active = False
        self._json_parts: list[str] = []

    # -- state helpers -------------------------------------------------
    def _in_main(self) -> bool:
        return any(is_main for _, is_main in self._open_tags)

    def _push_open(self, tag: str, attrs: dict[str, str]) -> None:
        if tag in VOID_TAGS:
            return
        role_tokens = set(attrs.get("role", "").lower().split())
        is_main = (
            tag in {"main", "article"}
            or attrs.get("id", "").lower() in MAIN_IDS
            or bool(role_tokens & {"main", "article"})
            or "mw-parser-output" in attrs.get("class", "").lower()
        )
        self._open_tags.append((tag, is_main))

    def _pop_open(self, tag: str) -> None:
        for index in range(len(self._open_tags) - 1, -1, -1):
            if self._open_tags[index][0] == tag:
                del self._open_tags[index:]
                return

    def _dropped(self, tag: str, attrs: dict[str, str]) -> bool:
        if tag in DROP_TAGS:
            return True
        role = attrs.get("role", "").lower()
        if "navigation" in role.split():
            return True
        if tag in {"html", "body"}:
            return False
        # Whole class tokens only: a substring rule dropped Wikipedia's <html>
        # (its classes include "vector-toc-available").
        for token in attrs.get("class", "").lower().split():
            if token in CLASS_DROP_EXTRA:
                return True
            for marker in CLASS_DROP_MARKERS:
                if token == marker or token.startswith((marker + "-", marker + "_")):
                    return True
        return False

    def _start_block(self, tag: str) -> None:
        if self._block_tag is not None:
            if self._block_tag == tag:
                self._block_depth += 1
            return
        self._block_tag = tag
        self._block_depth = 1
        self._block_parts = []
        self._block_links = []

    def _finish_block(self) -> None:
        tag = self._block_tag
        if tag is None:
            return
        text = _clean("".join(self._block_parts))
        if text:
            self._blocks.append((tag, text))
            if tag == "p":
                for link in self._block_links:
                    if link not in self._seen_links:
                        self._seen_links.add(link)
                        self._links.append(link)
        self._block_tag = None
        self._block_depth = 0
        self._block_parts = []
        self._block_links = []

    def _add_meta_date(self, attrs: dict[str, str]) -> None:
        content = attrs.get("content")
        candidate = _iso_date(content)
        if candidate is None:
            return
        prop = attrs.get("property", "").strip().lower()
        name = attrs.get("name", "").strip().lower()
        itemprop = attrs.get("itemprop", "").strip().lower()
        if prop == "article:published_time":
            self._meta_dates.append((0, candidate))
        elif name == "date":
            self._meta_dates.append((1, candidate))
        elif itemprop == "datepublished":
            self._meta_dates.append((2, candidate))

    def _store_json_ld(self) -> None:
        raw = "".join(self._json_parts).strip()
        self._json_parts = []
        self._json_active = False
        if not raw:
            return
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError):
            return
        found = _date_published(parsed)
        if found is not None:
            self._json_dates.append(found)

    # -- HTMLParser hooks ----------------------------------------------
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attributes = _attrs_map(attrs)

        if tag == "script" and not self._skip_tags:
            if "ld+json" in attributes.get("type", "").lower():
                self._json_active = True
                self._json_parts = []

        if self._skip_tags:
            self._push_open(tag, attributes)
            if tag not in VOID_TAGS:
                self._skip_tags.append(tag)
            return

        dropped = self._dropped(tag, attributes)
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            self._add_meta_date(attributes)
        elif not dropped:
            in_main = self._in_main()
            if tag == "p":
                self._start_block(tag)
            elif tag == "li" and in_main and self._block_tag is None:
                self._start_block(tag)
            elif tag == "a":
                self._record_link(attributes)
            elif tag in {"br", "hr"} and self._block_tag is not None:
                self._block_parts.append(" ")

        if dropped and tag not in VOID_TAGS:
            self._skip_tags.append(tag)

        self._push_open(tag, attributes)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # HTMLParser's default would call handle_endtag for a void element; do
        # the same, which also closes a self-closing dropped container.
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()

        if tag == "script" and self._json_active:
            self._store_json_ld()

        if self._skip_tags:
            if tag in self._skip_tags:
                index = len(self._skip_tags) - 1 - self._skip_tags[::-1].index(tag)
                del self._skip_tags[index:]
            self._pop_open(tag)
            return

        if tag == "title":
            self._in_title = False
        if tag == self._block_tag:
            self._block_depth -= 1
            if self._block_depth <= 0:
                self._finish_block()
        self._pop_open(tag)

    def handle_data(self, data: str) -> None:
        if self._json_active:
            self._json_parts.append(data)
            return
        if self._skip_tags:
            return
        if self._in_title:
            self._title_parts.append(data)
            return
        if self._block_tag is not None:
            self._block_parts.append(data)

    def _record_link(self, attributes: dict[str, str]) -> None:
        """Record an anchor inside the currently kept paragraph."""
        if self._skip_tags or self._block_tag != "p":
            return
        href = attributes.get("href", "").strip()
        if not href:
            return
        target = urljoin(self.base_url, href)
        target, _fragment = urldefrag(target)
        if not target.lower().startswith(("http://", "https://")):
            return
        self._block_links.append(target)

    def finish(self) -> Extracted:
        if self._json_active:
            self._store_json_ld()
        if self._block_tag is not None:
            self._finish_block()
        title = _clean("".join(self._title_parts))
        title = TITLE_SUFFIX_RE.sub("", title).strip()
        paragraph_count = sum(1 for kind, _ in self._blocks if kind == "p")
        kept = [
            text
            for kind, text in self._blocks
            if kind == "p" or paragraph_count < 3
        ]
        published: str | None = None
        candidates = [(priority, value) for priority, value in self._meta_dates]
        candidates.extend((3, value) for value in self._json_dates)
        if candidates:
            published = min(candidates, key=lambda item: item[0])[1]
        return Extracted(
            title=title,
            text="\n\n".join(kept),
            links=list(self._links),
            published=published,
        )


def extract(html: str | bytes, base_url: str) -> Extracted:
    """Extract title, body text, absolute links and a publication date.

    ``base_url`` resolves relative anchors.  Only anchors inside a kept
    paragraph are returned; fragments are dropped and non-http(s) URLs are
    ignored (contracts 7.10).
    """
    if isinstance(html, bytes):
        html = html.decode("utf-8", "replace")
    parser = _ExtractorParser(base_url)
    parser.feed(html)
    parser.close()
    return parser.finish()


# Two readable aliases for callers that prefer a noun or the old working name.
extract_html = extract
extract_page = extract


__all__ = ["Extracted", "extract", "extract_html", "extract_page"]
