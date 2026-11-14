"""The room's answers: radio, shelf, window, tv and computer (contracts 4.5).

The wordings are B.3 and B.4; the flat lines are B.5.  Everything here is
deterministic: the caller's :class:`~sim.world.world.Draws` chooses the radio
item and the shelf kind and item, and the habituation level decides whether
the full answer, half of it, or the flat line is used.

No model is called in this module.
"""

from __future__ import annotations

import re
from typing import Any, Mapping

from sim.room import room_settings

# B.3: a song is "On the radio: {artist}, {title}, {year}."
SONG_RE = re.compile(
    r'^"?(?P<title>.+?)"?\s+by\s+(?P<artist>.+?)\s+\((?P<year>\d{4})\)\.?$'
)
SENTENCE_END_RE = re.compile(r'[.?!]["\')\]]*$')

TV_RE = re.compile(
    r"ski[\s-]jumping from\s+(?P<hill>[^,.;]+?)"
    r"(?:,\s*|\s+)(?:the\s+)?(?P<round>[a-z0-9]+(?:\s+[a-z0-9]+)?)\s+round",
    re.IGNORECASE,
)

SHELF_GROUPS = (
    "art", "nature", "how_things_work", "history", "trades", "motoring",
)
SHELF_KINDS = (
    "art", "nature", "how_things_work", "history", "trades", "motoring",
    "everyday",
)


def cut_words(text: str, max_words: int) -> str:
    """Cut to ``max_words`` at a sentence end inside the last 40 words."""
    words = str(text or "").split()
    if max_words <= 0:
        return ""
    if len(words) <= max_words:
        return str(text).strip()
    lower_bound = max(0, max_words - 40)
    cut = max_words
    for index in range(max_words - 1, lower_bound - 1, -1):
        if SENTENCE_END_RE.search(words[index]):
            cut = index + 1
            break
    return " ".join(words[:cut])


def _room(config: Mapping[str, Any] | None) -> dict[str, Any]:
    return room_settings(config)


def _flat(world: Any, key: str) -> str:
    return world.line("nothing", key)


# ---------------------------------------------------------------------------
# Radio (contracts 4.5, 7.10; prompts B.3).
# ---------------------------------------------------------------------------

def radio_item(items: list[Mapping[str, Any]], u: float) -> Mapping[str, Any] | None:
    """Pick one feed item by a [0, 1) draw, in id order."""
    ordered = sorted(items, key=lambda item: str(item.get("id", "")))
    if not ordered:
        return None
    index = min(int(float(u) * len(ordered)), len(ordered) - 1)
    return ordered[index]


def radio_text(item: Mapping[str, Any]) -> str:
    """The item's text after "On the radio: " (B.3)."""
    artist = str(item.get("artist", "") or "").strip()
    title = str(item.get("title", "") or "").strip()
    year = str(item.get("year", "") or "").strip()
    if artist and title and year:
        return f"On the radio: {artist}, {title}, {year}."
    text = str(item.get("text", "") or "").strip()
    if str(item.get("kind", "")) == "song":
        match = SONG_RE.match(text)
        if match:
            return (
                f"On the radio: {match.group('artist')}, "
                f"{match.group('title')}, {match.group('year')}."
            )
    return f"On the radio: {text}"


def radio_answer(world: Any, draws: Any, day: int, step: int, level: str,
                 config: Mapping[str, Any] | None = None) -> str:
    if level == "flat":
        return _flat(world, "radio_flat")
    room = _room(config)
    u = draws.life(f"radio:{day}:{step}", "radio item", beat="free", step=step)
    item = radio_item(getattr(world, "radio", []) or [], u)
    if item is None:
        return ""
    text = radio_text(item)
    if level == "half":
        words = text.split()
        return " ".join(words[:max(1, len(words) // 2)])
    return text


# ---------------------------------------------------------------------------
# Shelf (contracts 4.5, 7.10; prompts B.3).
# ---------------------------------------------------------------------------

def shelf_kind_weights(state: Mapping[str, Any]) -> dict[str, float]:
    """The 7.10 group weights from Openness and Intellect, split over kinds."""
    dials = (state.get("person") or {}).get("dials") or {}
    openness = float(dials.get("openness", 0)) / 100.0
    intellect = float(dials.get("intellect", 0)) / 100.0
    art_nature = 0.05 + 0.4 * openness
    idea_dense = 0.1 + 0.6 * intellect
    weights: dict[str, float] = {}
    for kind in ("art", "nature"):
        weights[kind] = art_nature / 2.0
    for kind in ("how_things_work", "history", "trades"):
        weights[kind] = idea_dense / 3.0
    # 7.10 names no weight for motoring: it shares "the rest" with everyday
    # (Opus, B5b review).
    rest = max(0.0, 1.0 - sum(weights.values()))
    weights["motoring"] = rest / 2.0
    weights["everyday"] = rest / 2.0
    return weights


def shelf_item(items: list[Mapping[str, Any]], kind: str,
               u: float) -> Mapping[str, Any] | None:
    ordered = sorted(
        (item for item in items if str(item.get("kind", "")) == kind),
        key=lambda item: str(item.get("id", "")),
    )
    if not ordered:
        return None
    index = min(int(float(u) * len(ordered)), len(ordered) - 1)
    return ordered[index]


def shelf_answer(state: Mapping[str, Any], world: Any, draws: Any, day: int,
                 step: int, level: str,
                 config: Mapping[str, Any] | None = None) -> str:
    if level == "flat":
        return _flat(world, "shelf_flat")
    room = _room(config)
    u_kind = draws.life(f"shelf:{day}:{step}:kind", "shelf kind",
                        beat="free", step=step)
    weights = shelf_kind_weights(state)
    kind = draws.choose(weights, u_kind)
    if level == "half":
        kind = "everyday"
    u_item = draws.life(f"shelf:{day}:{step}:item", "shelf item",
                        beat="free", step=step)
    item = shelf_item(getattr(world, "shelf", []) or [], kind, u_item)
    if item is None:
        return ""
    limit = int(room["shelf_excerpt_words"])
    if level == "half":
        limit //= 2
    excerpt = cut_words(str(item.get("excerpt", "")), limit)
    title = str(item.get("title", "") or "")
    return f'From the shelf you take down "{title}". It opens here:\n\n"{excerpt}"'


# ---------------------------------------------------------------------------
# Window and tv (contracts 4.5; prompts B.4, B.5).
# ---------------------------------------------------------------------------

STREET_LINE = "The street is empty."


def window_answer(plan: Mapping[str, Any], variation: str, level: str,
                  config: Mapping[str, Any] | None = None) -> str:
    if level == "flat":
        return "From the window: the street, as it was an hour ago."
    weather = str((plan.get("weather") or {}).get("line", ""))
    text = f"From the window: {weather} {STREET_LINE}"
    if variation:
        text += "\n\n" + str(variation)
    if level == "half":
        return cut_words(text, max(1, len(text.split()) // 2))
    return text


def tv_line(plan: Mapping[str, Any]) -> str:
    """The B.4 television line, when the calendar spells out hill and round.

    A bare "the ski-jumping season opens" row is not a broadcast, so it gives
    no tv answer and the offer stays out of the room (B5b report).
    """
    for item in (plan.get("weather") or {}).get("items", []) or []:
        match = TV_RE.search(str(item))
        if match:
            hill = " ".join(match.group("hill").split())
            rnd = " ".join(match.group("round").split())
            return f"On television: ski jumping from {hill}, the {rnd} round."
    return ""


def tv_available(plan: Mapping[str, Any]) -> bool:
    return bool(tv_line(plan))


__all__ = [
    "SHELF_GROUPS",
    "SHELF_KINDS",
    "SONG_RE",
    "STREET_LINE",
    "TV_RE",
    "cut_words",
    "radio_answer",
    "radio_item",
    "radio_text",
    "shelf_answer",
    "shelf_item",
    "shelf_kind_weights",
    "tv_available",
    "tv_line",
    "window_answer",
]
