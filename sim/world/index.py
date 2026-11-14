"""The town index: place and person cards (contracts 7.6, decisions-5 P2).

``world/index.json`` is hand-written from the MODEL READS sections of the town
file and of seed-person section 3.  This module loads it, resolves a name to an
entry, and answers whether a place with a ``go`` record is open at a clock.

The substring rule lives here once, in :func:`pronoun_map`, :func:`sentences`
and :func:`sentence_sources`, so the data test and the card builder use the
same words.  No card text is written here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
KINDS = ("place", "person", "town")
ENTRY_KEYS = frozenset({"id", "kind", "name", "aliases", "card", "sources", "go"})

_HOURS_RE = re.compile(r"^(\d{1,2}):(\d{2})-(\d{1,2}):(\d{2})$")
_SENTENCE_RE = re.compile(r"[.!?](?=\s|$)")
_WHOLE_WORD_RE = re.compile(
    r"(?<!\w)(she|her|hers|herself)(?!\w)", re.IGNORECASE)
_STREET_RE = re.compile(
    r"^((?:\d+\s+[A-ZŁŚŻ][\wąćęłńóśźż]+"
    r"|[A-ZŁŚŻ][\wąćęłńóśźż]+(?:\s+[A-ZŁŚŻ][\wąćęłńóśźż]+){0,2})"
    r"\s+\d+[a-z]?)(?=[.,;\s]|$)"
)

_PRONOUNS = {
    "she": "you",
    "her": "your",
    "hers": "yours",
    "herself": "yourself",
}


class TownIndexError(ValueError):
    """``index.json`` is missing, malformed or inconsistent."""


# ---------------------------------------------------------------------------
# The pronoun map of decisions-5 P2.
# ---------------------------------------------------------------------------

def _keep_case(source: str, replacement: str) -> str:
    if source.isupper() and len(source) > 1:
        return replacement.upper()
    if source[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def pronoun_map(text: str) -> str:
    """Map she -> you (whole words, case kept) for seed section 3.

    The map is exactly the one accepted in decisions-5 P2: she, her, hers and
    herself.  It changes no verb form, so a card built from seed section 3
    must avoid sentences whose verb agrees with a third-person subject.
    """

    def replace(match: re.Match[str]) -> str:
        word = match.group(1)
        return _keep_case(word, _PRONOUNS[word.lower()])

    return _WHOLE_WORD_RE.sub(replace, text)


def sentences(text: str) -> list[str]:
    """Split a card or a source into sentences, keeping the punctuation."""
    found: list[str] = []
    start = 0
    for match in _SENTENCE_RE.finditer(text):
        piece = text[start:match.end()].strip()
        if piece:
            found.append(piece)
        start = match.end()
    tail = text[start:].strip()
    if tail:
        found.append(tail)
    return found


def section_texts(town_text: str) -> list[str]:
    """Every MODEL READS section of ``town.md`` (sections 2 to 10 and 12)."""
    parts: list[str] = []
    current: list[str] = []
    reading = False
    for line in town_text.splitlines():
        if line.startswith("## "):
            if reading and current:
                parts.append("\n".join(current))
            current = []
            reading = "[MODEL READS]" in line
            continue
        if reading:
            current.append(line)
    if reading and current:
        parts.append("\n".join(current))
    return parts


def biography_text(seed_text: str) -> str:
    """The seed sheet's section 3, biography, as one string."""
    start = seed_text.index("## 3. Biography [MODEL READS]")
    end = seed_text.index("## 4. Memories", start)
    return seed_text[start:end]


def _plain(text: str) -> str:
    """The section as prose: Markdown bold markers are not part of the text."""
    return text.replace("**", "")


def sentence_sources(town_text: str, seed_text: str) -> list[str]:
    """The texts the substring rule checks, the seed one after the map."""
    return [_plain(section) for section in section_texts(town_text)] + [
        _plain(pronoun_map(biography_text(seed_text)))
    ]


def sentence_in_source(sentence: str, source: str) -> bool:
    """True when the card sentence is a source substring.

    One edit is allowed (Opus, B4c follow-up 1): the card may upper-case the
    sentence's first letter.  The comparison ignores that one character's
    case; every other character must still match exactly.
    """
    if not sentence:
        return False
    if sentence in source:
        return True
    if len(sentence) < 2:
        return False
    first = sentence[0].lower()
    rest = sentence[1:]
    for start in range(len(source) - len(sentence) + 1):
        if source[start].lower() == first and \
                source[start + 1:start + len(sentence)] == rest:
            return True
    return False


# ---------------------------------------------------------------------------
# Loading and structural validation.
# ---------------------------------------------------------------------------

def _read_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise TownIndexError(f"{path}: {exc}") from exc


def _check_hours(entry_id: str, hours: Any) -> None:
    if hours == "always":
        return
    if not isinstance(hours, dict):
        raise TownIndexError(
            f"{entry_id}: go.hours must be 'always' or an object of weekdays")
    unknown = sorted(set(hours) - set(WEEKDAYS))
    if unknown:
        raise TownIndexError(
            f"{entry_id}: go.hours has unknown weekday(s): {', '.join(unknown)}")
    for weekday, ranges in hours.items():
        if not isinstance(ranges, list):
            raise TownIndexError(f"{entry_id}: go.hours.{weekday} must be a list")
        for value in ranges:
            match = _HOURS_RE.match(str(value))
            if not match:
                raise TownIndexError(
                    f"{entry_id}: bad hour range {value!r} (expected HH:MM-HH:MM)")
            start = int(match.group(1)) * 60 + int(match.group(2))
            end = int(match.group(3)) * 60 + int(match.group(4))
            if start >= end:
                raise TownIndexError(
                    f"{entry_id}: hour range {value!r} does not go forward")


def _validate_entry(entry: Any, index: int) -> dict[str, Any]:
    if not isinstance(entry, dict):
        raise TownIndexError(f"entry {index}: expected an object")
    keys = set(entry)
    missing = sorted(ENTRY_KEYS - keys)
    extra = sorted(keys - ENTRY_KEYS)
    if missing:
        raise TownIndexError(f"entry {index}: missing field(s): {', '.join(missing)}")
    if extra:
        raise TownIndexError(f"entry {index}: unknown field(s): {', '.join(extra)}")
    entry_id = entry["id"]
    if not isinstance(entry_id, str) or not entry_id:
        raise TownIndexError(f"entry {index}: id must be a non-empty string")
    if entry.get("kind") not in KINDS:
        raise TownIndexError(
            f"{entry_id}: kind must be one of {KINDS!r}, got {entry.get('kind')!r}")
    if not isinstance(entry.get("name"), str) or not entry["name"]:
        raise TownIndexError(f"{entry_id}: name must be a non-empty string")
    card = entry.get("card")
    if not isinstance(card, str) or not card.strip():
        raise TownIndexError(f"{entry_id}: card must be a non-empty string")
    aliases = entry.get("aliases")
    if not isinstance(aliases, list):
        raise TownIndexError(f"{entry_id}: aliases must be a list")
    for alias in aliases:
        if not isinstance(alias, str) or not alias:
            raise TownIndexError(f"{entry_id}: every alias must be a non-empty string")
        if alias != alias.lower():
            raise TownIndexError(f"{entry_id}: alias {alias!r} is not lower-case")
    sources = entry.get("sources")
    if not isinstance(sources, list) or not sources:
        raise TownIndexError(f"{entry_id}: sources must be a non-empty list")
    if not all(isinstance(source, str) and source for source in sources):
        raise TownIndexError(f"{entry_id}: every source must be a non-empty string")
    go = entry.get("go")
    if go is not None:
        if not isinstance(go, dict) or set(go) != {"outdoor", "hours"}:
            raise TownIndexError(
                f"{entry_id}: go must be null or {{outdoor, hours}}")
        if not isinstance(go.get("outdoor"), bool):
            raise TownIndexError(f"{entry_id}: go.outdoor must be a boolean")
        _check_hours(entry_id, go.get("hours"))
    return entry


def load_index(path: str | Path) -> dict[str, dict[str, Any]]:
    """Load ``index.json`` into ``{id: entry}``; raise TownIndexError on damage."""
    data = _read_json(Path(path))
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise TownIndexError(f"{path}: expected an object with an 'entries' list")
    index: dict[str, dict[str, Any]] = {}
    aliases: dict[str, str] = {}
    for position, raw in enumerate(entries):
        entry = _validate_entry(raw, position)
        entry_id = entry["id"]
        if entry_id in index:
            raise TownIndexError(f"duplicate id {entry_id!r}")
        for alias in entry["aliases"]:
            if alias in aliases:
                raise TownIndexError(
                    f"alias {alias!r} names both {aliases[alias]!r} and {entry_id!r}")
            aliases[alias] = entry_id
        index[entry_id] = entry
    return index


# ---------------------------------------------------------------------------
# Resolution and the go record.
# ---------------------------------------------------------------------------

def alias_map(index: Mapping[str, Mapping[str, Any]]) -> dict[str, str]:
    return {
        alias: entry_id
        for entry_id, entry in index.items()
        for alias in entry.get("aliases", [])
    }


def resolve(index: Mapping[str, Mapping[str, Any]],
            name: Any) -> Mapping[str, Any] | None:
    """An id, an exact alias, or the first alias found inside a free text."""
    if not isinstance(name, str) or not name.strip():
        return None
    text = name.strip()
    if text in index:
        return index[text]
    lowered = text.lower()
    aliases = alias_map(index)
    if lowered in aliases:
        return index[aliases[lowered]]
    best: tuple[int, int, str] | None = None
    for alias, entry_id in aliases.items():
        position = lowered.find(alias)
        if position < 0:
            continue
        candidate = (position, -len(alias), entry_id)
        if best is None or candidate < best:
            best = candidate
    if best is None:
        return None
    return index[best[2]]


def resolve_many(index: Mapping[str, Mapping[str, Any]],
                 names: Iterable[Any], limit: int = 2) -> list[Mapping[str, Any]]:
    """Resolve names, keep the first ``limit`` distinct entries."""
    found: list[Mapping[str, Any]] = []
    seen: set[str] = set()
    for name in names:
        entry = resolve(index, name)
        if entry is None or entry["id"] in seen:
            continue
        found.append(entry)
        seen.add(entry["id"])
        if len(found) >= limit:
            break
    return found


def _minutes(clock: str) -> int | None:
    try:
        hour, minute = str(clock).split(":", 1)
        return int(hour) * 60 + int(minute)
    except (ValueError, AttributeError):
        return None


def is_open(entry: Mapping[str, Any], weekday: str, clock: str,
            weather: Mapping[str, Any] | None = None) -> bool:
    """Whether the entry's ``go`` record is open at the weekday and clock."""
    go = entry.get("go")
    if not isinstance(go, dict):
        return False
    weather = weather or {}
    if go.get("outdoor") and (weather.get("rain") or weather.get("snow")):
        return False
    hours = go.get("hours")
    if hours == "always":
        return True
    if not isinstance(hours, dict):
        return False
    key = str(weekday).lower()[:3]
    ranges = hours.get(key)
    if not ranges:
        return False
    now = _minutes(clock)
    if now is None:
        return False
    for value in ranges:
        match = _HOURS_RE.match(str(value))
        if not match:
            continue
        start = int(match.group(1)) * 60 + int(match.group(2))
        end = int(match.group(3)) * 60 + int(match.group(4))
        if start <= now <= end:
            return True
    return False


def street_of(entry: Mapping[str, Any]) -> str:
    """The address a card opens with, when it opens with one."""
    match = _STREET_RE.match(str(entry.get("card", "")))
    return match.group(1) if match else ""


def go_line(entry: Mapping[str, Any]) -> str:
    """The room's offer line for a place: its name and, if the card gives one,
    the street."""
    name = str(entry.get("name", entry.get("id", "")))
    street = street_of(entry)
    return f"{name}, {street}" if street else name


def go_offers(index: Mapping[str, Mapping[str, Any]], weekday: str, clock: str,
              weather: Mapping[str, Any] | None, limit: int = 4) -> list[Mapping[str, Any]]:
    """The first ``limit`` places with a ``go`` record open now, by id."""
    opened = [
        entry for entry_id, entry in sorted(index.items())
        if entry.get("go") is not None and is_open(entry, weekday, clock, weather)
    ]
    return opened[:limit]


__all__ = [
    "ENTRY_KEYS",
    "KINDS",
    "TownIndexError",
    "WEEKDAYS",
    "alias_map",
    "biography_text",
    "go_line",
    "go_offers",
    "is_open",
    "load_index",
    "pronoun_map",
    "resolve",
    "resolve_many",
    "section_texts",
    "sentence_in_source",
    "sentence_sources",
    "sentences",
    "street_of",
]
