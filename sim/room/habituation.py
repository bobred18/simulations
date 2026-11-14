"""Habituation inside the day (contracts 8.4, B5b).

The measure is the highest cosine of plain content-word counts between a text
and each of her last five free-time outputs.  No IDF, no masking: names count
here, because the same person again is repetition.

After every free step her prose is appended to ``/habituation/recent`` (last
five kept) and ``/habituation/things`` counts how many steps running she chose
the same room thing.  Both are logged state ops with the named formula cause
``formula:habituation``, so replay rebuilds them like any other change.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any, Mapping

from sim.core import schema
from sim.core.ops import StateRecorder
from sim.room import room_settings
from sim.room.passage import content_words

CAUSE = "formula:habituation"
RECENT_LIMIT = 5
THINGS = ("radio", "shelf", "window", "tv", "computer")


def content_counts(text: str) -> dict[str, int]:
    """Lower-case content-word counts, using the passage stop list."""
    counts: dict[str, int] = {}
    for word in content_words(str(text or "")):
        counts[word] = counts.get(word, 0) + 1
    return counts


def cosine(first: Mapping[str, int], second: Mapping[str, int]) -> float:
    """Cosine similarity of two count vectors; 0.0 when either is empty."""
    if not first or not second:
        return 0.0
    dot = 0
    for word, count in first.items():
        other = second.get(word)
        if other:
            dot += count * other
    if not dot:
        return 0.0
    norm_first = math.sqrt(sum(count * count for count in first.values()))
    norm_second = math.sqrt(sum(count * count for count in second.values()))
    if not norm_first or not norm_second:
        return 0.0
    value = dot / (norm_first * norm_second)
    # Rounding keeps replay's float comparison out of the last bit's way.
    return max(0.0, min(1.0, round(value, 12)))


def sim_hab(text: str, recent: list[Mapping[str, Any]]) -> float:
    """Highest cosine against each of the last five entries (0..1)."""
    counts = content_counts(text)
    best = 0.0
    for entry in list(recent)[-RECENT_LIMIT:]:
        stored = entry.get("counts") if isinstance(entry, Mapping) else None
        if not isinstance(stored, Mapping):
            continue
        best = max(best, cosine(counts, stored))
    return best


def things_after(things: Mapping[str, int] | None,
                 action: str | None) -> dict[str, int]:
    """The next ``things`` map: the chosen thing's run grows, the rest reset."""
    current = things if isinstance(things, Mapping) else {}
    if action in THINGS:
        return {
            thing: (int(current.get(thing, 0)) + 1 if thing == action else 0)
            for thing in THINGS
        }
    return {thing: 0 for thing in THINGS}


def level_for(h: float, streak: int,
              config: Mapping[str, Any] | None) -> str:
    """``full`` below 0.35, ``half`` to 0.6, ``flat`` at 0.6 and above."""
    room = room_settings(config)
    full_below = float(room["habituation_full_below"])
    flat_at = float(room["habituation_flat_at"])
    # Three steps running on the same room thing counts as at least 0.35.
    effective = max(float(h), full_below) if int(streak) >= 3 else float(h)
    if effective < full_below:
        return "full"
    if effective < flat_at:
        return "half"
    return "flat"


def entry(day: int, step: int, text: str) -> dict[str, Any]:
    """One ``/habituation/recent`` entry: day, step, hash and counts."""
    cleaned = str(text or "")
    return schema.new(
        "HabituationEntry",
        day=int(day),
        step=int(step),
        text_hash=hashlib.sha256(cleaned.encode("utf-8")).hexdigest(),
        counts=content_counts(cleaned),
    )


def update(recorder: StateRecorder, state: Mapping[str, Any],
           action: str | None, prose: str, day: int, step: int,
           config: Mapping[str, Any] | None = None) -> str:
    """Record this free step and return its habituation level.

    ``state`` is read before the ops are written, so the level belongs to the
    text being answered, not to itself.  The ops keep the last five entries
    and the running count per room thing.
    """
    habituation = state.get("habituation") or {}
    recent = list(habituation.get("recent") or [])
    things = habituation.get("things") or {}
    h = sim_hab(prose, recent)
    updated = things_after(things, action)
    streak = int(updated.get(action, 0)) if action in THINGS else 0
    level = level_for(h, streak, config)
    kept = (recent + [entry(day, step, prose)])[-RECENT_LIMIT:]
    recorder.set("/habituation/recent", kept, CAUSE)
    if dict(things) != updated:
        recorder.set("/habituation/things", updated, CAUSE)
    return level


__all__ = [
    "CAUSE",
    "RECENT_LIMIT",
    "THINGS",
    "content_counts",
    "cosine",
    "entry",
    "level_for",
    "sim_hab",
    "things_after",
    "update",
]
