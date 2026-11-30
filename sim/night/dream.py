"""The dream (contracts 5, step 5; decisions-5 P1).

Select, strip, recombine, degrade.  The full dream goes to a ``note``; the
remembered remainder goes to ``next_morning.dream`` and becomes a fragment.
"""

from __future__ import annotations

import math
import re
from datetime import date as date_type
from typing import Any, Mapping, Sequence

from sim.core import draws as draws_module, schema
from sim.core.ops import StateRecorder
from sim.night import decay
from sim.night.keys import draw_id_map, fragment_draw_id

PIECE_RE = re.compile(r"^\s*(\d+)[.)]\s+(.+)$")
NAME_WORD_RE = re.compile(r"[^\W\d_]{3,}", re.UNICODE)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.?!])\s+")

EXTRA_NAMES = ("Jakub", "Dorota", "Gawlik", "Sulmierz", "Mirogoszcz")

MAX_RECOMBINE_WORDS = 150   # contracts 5, step 5.3
MAX_DREAM_FRAGMENT_WORDS = 80   # contracts 3.4


def _tie_order(fragments: Sequence[Mapping[str, Any]], draws: Any, day: int
               ) -> list[Mapping[str, Any]]:
    ordered: list[Mapping[str, Any]] = []
    index = 0
    while index < len(fragments):
        end = index + 1
        while (end < len(fragments)
               and fragments[end]["salience"] == fragments[index]["salience"]):
            end += 1
        group = list(fragments[index:end])
        if len(group) > 1:
            group.sort(key=lambda fragment: (
                draws.life(
                    f"dream:{day}:today:{fragment_draw_id(fragment)}",
                    "dream today tie", beat="night", step=5),
                fragment_draw_id(fragment),
            ))
        ordered.extend(group)
        index = end
    return ordered


def _weighted(fragments: Sequence[Mapping[str, Any]], draws: Any, key: str,
              used_for: str, weight_field: str, excluded: set[str]
              ) -> Mapping[str, Any] | None:
    pool = [fragment for fragment in fragments if fragment.get("id") not in excluded]
    by_draw_id = draw_id_map(pool)
    weights = {
        draw_id: max(0.0, float(fragment.get(weight_field, 0.0)))
        for draw_id, fragment in by_draw_id.items()
    }
    weights = {key_id: value for key_id, value in weights.items() if value > 0}
    if not weights:
        return None
    chosen = draws.choose(weights, draws.life(
        key, used_for, beat="night", step=5))
    return by_draw_id[chosen]


def select(state: Mapping[str, Any], day: int, draws: Any,
           config: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The five selection rules of contracts 5, step 5.1 (P1 for the fifth)."""
    spec = decay.section(config, "dream")
    memory = list(state["person"].get("memory", []))
    selected: list[dict[str, Any]] = []
    chosen: set[str] = set()

    today = [fragment for fragment in memory
             if int(fragment.get("day", 0)) == day
             and (fragment.get("source") or {}).get("kind") != "dream"]
    today.sort(key=lambda fragment: -int(fragment.get("salience", 0)))
    for fragment in _tie_order(today, draws, day)[:int(spec.get("today", 3))]:
        if fragment["id"] not in chosen:
            selected.append(fragment)
            chosen.add(fragment["id"])

    old_threshold = day - int(spec.get("old_after_days", 7))
    old_pool = [fragment for fragment in memory
                if int(fragment.get("day", 0)) < old_threshold
                and fragment.get("retrievable")]
    old = _weighted(old_pool, draws, f"dream:{day}:old", "dream old",
                    "strength", chosen)
    if old is not None:
        selected.append(old)
        chosen.add(old["id"])

    lost_pool = [fragment for fragment in memory if not fragment.get("retrievable")]
    lost = _weighted(lost_pool, draws, f"dream:{day}:lost", "dream lost",
                     "salience", chosen)
    if lost is not None:
        selected.append(lost)
        chosen.add(lost["id"])

    relationships = state["person"].get("relationships") or {}
    strongest: tuple[str, float] | None = None
    for person_id, relationship in relationships.items():
        hidden = float(relationship.get("hidden_tension", 0.0))
        if strongest is None or hidden > strongest[1]:
            strongest = (person_id, hidden)
    if strongest is not None and strongest[1] >= float(
            spec.get("hidden_tension_min", 0.3)):
        person_id, p = strongest
        if draws.life(f"dream:{day}:hidden", "dream hidden tension",
                      beat="night", step=5) < p:
            hidden_pool = [
                fragment for fragment in memory
                if person_id in (fragment.get("people") or [])
            ]
            hidden = _weighted(hidden_pool, draws, f"dream:{day}:hidden_pick",
                               "dream hidden pick", "strength", chosen)
            if hidden is not None:
                selected.append(hidden)
                chosen.add(hidden["id"])
    return selected


def _index_names(world: Any) -> set[str]:
    names: set[str] = {name.lower() for name in EXTRA_NAMES}
    for person in (getattr(world, "people", {}) or {}).values():
        for word in NAME_WORD_RE.findall(str(person.get("name", ""))):
            names.add(word.lower())
    for pupil in (getattr(world, "pupils_by_id", {}) or {}).values():
        for word in NAME_WORD_RE.findall(str(pupil.get("name", ""))):
            names.add(word.lower())
    return {name for name in names if name}


def place_terms(world: Any) -> set[str]:
    """The B3 place index: timetable places, home and garage (see fragments)."""
    from sim.night.fragments import place_index

    return {place.lower() for place in place_index(world)}


def name_hits(text: str, world: Any) -> list[str]:
    """Whole-word, case-insensitive hits of every indexed name."""
    terms = _index_names(world) | place_terms(world)
    if not terms:
        return []
    pattern = re.compile(
        r"\b(?:" + "|".join(
            re.escape(term) for term in sorted(terms, key=len, reverse=True))
        + r")\b",
        re.IGNORECASE,
    )
    return sorted({match.group(0).lower() for match in pattern.finditer(str(text or ""))})


STRIP_LIMIT_WORDS = 25


def parse_pieces(text: str) -> list[tuple[int, str]]:
    pieces: list[tuple[int, str]] = []
    for line in str(text or "").splitlines():
        match = PIECE_RE.match(line)
        if match:
            pieces.append((int(match.group(1)), match.group(2).strip()))
    return pieces


def _strip(selected: Sequence[Mapping[str, Any]], world: Any, port: Any,
           fork_id: str, day: int) -> str:
    numbered = "\n".join(
        f"{index}. {fragment.get('text', '')}"
        for index, fragment in enumerate(selected, 1)
    )
    messages = world.render_prompt("dream.strip", {"fragments": numbered})
    call_id = f"{fork_id}/{day:02d}/night/1010/0"
    text = port.complete(call_id, "dream.strip", messages)
    hits = name_hits(text, world)
    if hits:
        from sim.day import parse

        line = f"These must not appear: {', '.join(hits)}. Give the lines again."
        messages = parse.append_reask(messages, line)
        call_id = f"{fork_id}/{day:02d}/night/1010/1"
        text = port.complete(call_id, "dream.strip", messages)
    kept: list[str] = []
    for _number, piece in parse_pieces(text):
        if name_hits(piece, world):
            continue
        # prompts.md dream.strip limits: a line over 25 words is cut there.
        piece = " ".join(piece.split()[:STRIP_LIMIT_WORDS])
        if piece:
            kept.append(piece)
    return "\n".join(kept)


def _noise_words(world: Any, draws: Any, state: Mapping[str, Any], day: int
                 ) -> list[str]:
    openness = float(state["person"].get("dials", {}).get("openness", 30))
    count = 3 + round(5.0 * openness / 100.0)
    source = list(getattr(world, "noise", []) or [])
    scope = f"life:{draws.salt}"
    ordered = sorted(
        source,
        key=lambda word: draws_module.draw(
            draws.root_seed, scope, f"dream:{day}:noise:{word}"),
    )[:count]
    for word in ordered:
        draws.life(f"dream:{day}:noise:{word}", "dream noise",
                   beat="night", step=5)
    return ordered


def _recombine(world: Any, port: Any, fork_id: str, day: int,
               stripped: str, noise: Sequence[str]) -> tuple[str, str]:
    messages = world.render_prompt("dream.recombine", {
        "stripped": stripped,
        "noise_words": ", ".join(noise),
    })
    call_id = f"{fork_id}/{day:02d}/night/1020/0"
    text = port.complete(call_id, "dream.recombine", messages)
    text = " ".join(str(text or "").split()[:MAX_RECOMBINE_WORDS])
    return text, call_id


def _degrade(full: str, day: int, sleep_hours: float, draws: Any,
             config: Mapping[str, Any]) -> str | None:
    remember = config.get("dream_remember_nothing") or {}
    p_forget = float(remember.get("p", 0.35))
    short_sleep = float(remember.get("short_sleep_hours", 5))
    if float(sleep_hours) < short_sleep:
        p_forget = float(remember.get("p_after_under_5h", 0.65))
    if draws.life(f"dream:{day}:forget", "dream forget",
                  beat="night", step=5) < p_forget:
        return None
    sentences = [part.strip() for part in SENTENCE_SPLIT_RE.split(str(full).strip())
                 if part.strip()]
    if not sentences:
        return None
    kept_spec = config.get("dream_kept") or {}
    low = float(kept_spec.get("min_fraction", 0.25))
    high = float(kept_spec.get("max_fraction", 0.5))
    u = draws.life(f"dream:{day}:keep", "dream keep", beat="night", step=5)
    n = max(1, round((low + (high - low) * u) * len(sentences)))
    n = min(n, len(sentences))
    u2 = draws.life(f"dream:{day}:start", "dream start", beat="night", step=5)
    start = math.floor(u2 * (len(sentences) - n + 1))
    kept = sentences[start:start + n]
    last_words = kept[-1].split()
    half = max(1, len(last_words) // 2)
    kept[-1] = " ".join(last_words[:half]).rstrip(".!?")
    remembered = " ".join(part for part in kept if part)
    # contracts 3.4: a stored dream fragment holds at most 80 words.
    return " ".join(remembered.split()[:MAX_DREAM_FRAGMENT_WORDS])


def run_dream(state: Any, day: int, world: Any, port: Any, log: Any,
              fork_id: str, draws: Any, sleep_hours: float,
              config: Mapping[str, Any]) -> None:
    """Step 5.  ``sleep_hours`` is tonight's computed sleep (body step 7)."""
    recorder = StateRecorder(state, log, day=day, beat="night", step=5)
    recorder.set_if_changed("/next_morning/dream", None, "formula:dream")
    selected = select(state, day, draws, config)
    if not selected:
        return
    stripped = _strip(selected, world, port, fork_id, day)
    if not stripped:
        return
    numbered = "\n".join(
        f"{index}. {line}" for index, line in enumerate(stripped.splitlines(), 1)
    )
    full, call_id = _recombine(world, port, fork_id, day, numbered,
                               _noise_words(world, draws, state, day))
    full = str(full or "").strip()
    if not full:
        return
    if log is not None:
        log.write(day, "night", 5, "note", {"what": "dream", "full": full})
    kept = _degrade(full, day, sleep_hours, draws, config)
    if kept is None:
        return
    recorder.set_if_changed("/next_morning/dream", kept, "formula:dream")

    span = [0, 0]
    index = full.find(kept)
    if index >= 0:
        span = [index, index + len(kept)]
    number = 1 + sum(
        1 for fragment in state["person"].get("memory", [])
        if str(fragment.get("id", "")).startswith(f"{fork_id}-{day:02d}-")
    )
    fragment = schema.new(
        "Fragment",
        id=f"{fork_id}-{day:02d}-{number:02d}",
        text=kept,
        source=schema.new("FragmentSource", kind="dream",
                          ref=call_id, span=span),
        day=day,
        year=date_type.fromisoformat(world.date(day)).year,
        people=[],
        place=None,
        feeling="none",
        salience=2,
        strength=1.0,
        stability=decay.new_stability(2, config),
        last_recalled=day,
        recalls=0,
        retrievable=True,
    )
    recorder.append("/person/memory", fragment, "formula:dream")
    if log is not None:
        log.write(day, "night", 5, "fragment", fragment)


__all__ = [
    "name_hits",
    "parse_pieces",
    "run_dream",
    "select",
]
