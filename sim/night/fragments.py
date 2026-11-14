"""The day's texts and the fragmenter (contracts 5, step 1; I11).

The fragmenter is a harness-side call.  Every quote it returns is checked
against the text it names, character for character, and dropped when it is not
a substring.  Kept fragments are logged as ``fragment`` entries and appended
to the memory with one ``state_op`` each.
"""

from __future__ import annotations

import json
import re
from datetime import date as date_type
from typing import Any, Mapping, Sequence

from sim.core import schema
from sim.core.ops import StateRecorder
from sim.night import decay

NONE_RE = re.compile(r"^\s*NONE\s*$")


def word_count(text: str) -> int:
    return len(str(text).split())


def people_index(world: Any) -> list[tuple[str, str]]:
    """Every person id, every pupil id and Jakub, as ``(id, Name)``."""
    ids: set[str] = set(getattr(world, "people", {}) or {})
    ids.update(getattr(world, "pupils_by_id", {}) or {})
    ids.add("jakub")
    rows: list[tuple[str, str]] = []
    for person_id in sorted(ids):
        if person_id in (getattr(world, "people", {}) or {}):
            name = world.person_name(person_id)
        elif person_id in (getattr(world, "pupils_by_id", {}) or {}):
            name = world.pupil_name(person_id)
        else:
            name = "Jakub" if person_id == "jakub" else person_id
        rows.append((person_id, name))
    return rows


def place_index(world: Any) -> list[str]:
    """The town index's place ids, plus the timetable's free-text places.

    Old fragments still carry timetable strings such as ``Sulmierz`` or
    ``the garage``; both forms are kept so they continue to tag (B4c).
    """
    places: set[str] = {"home", "garage"}
    for entry_id, entry in (getattr(world, "index", {}) or {}).items():
        if entry.get("kind") in ("place", "town"):
            places.add(str(entry_id))
    timetable = getattr(world, "timetable", {}) or {}
    for entries in timetable.values():
        for entry in entries or []:
            place = entry.get("place")
            if place:
                places.add(str(place))
    return sorted(places)


def render_day_texts(blocks: Sequence[Mapping[str, Any]]) -> str:
    parts = [
        f"[{block['tid']}] {block.get('label', '')}\n{block.get('text', '')}"
        for block in blocks
    ]
    return "\n\n".join(parts)


def _whole_word(term: str, text: str) -> bool:
    if not term:
        return False
    return re.search(r"\b" + re.escape(term) + r"\b", text, re.IGNORECASE) is not None


def salience(state: Mapping[str, Any], text: str, people: Sequence[str],
             entry: Mapping[str, Any], valence_start: float,
             config: Mapping[str, Any]) -> int:
    """The salience rules of contracts 5, step 1 (tune, in config ``night``)."""
    spec = decay.section(config, "salience")
    score = int(spec.get("start", 2))
    if entry.get("had_effect"):
        score += int(spec.get("had_effect", 1))
    tension_min = float(spec.get("tension_min", 0.5))
    relationships = state["person"].get("relationships") or {}
    named = False
    for person_id in people:
        relationship = relationships.get(person_id)
        if relationship is None:
            continue
        if max(float(relationship.get("tension", 0.0)),
               float(relationship.get("hidden_tension", 0.0))) >= tension_min:
            named = True
            break
    if not named:
        for lingering in state["person"].get("mood", {}).get("lingering", []):
            obj = str(lingering.get("object", ""))
            if obj and (obj in people or _whole_word(obj, text)):
                named = True
                break
    if named:
        score += 1
    valence_now = float(state["person"]["mood"]["valence"])
    if abs(valence_now - float(valence_start)) >= float(
            spec.get("valence_move", 0.2)):
        score += 1
    if entry.get("routine_no_card"):
        score += int(spec.get("routine_no_card", -1))
    low = int(spec.get("min", 1))
    high = int(spec.get("max", 5))
    return max(low, min(high, score))


def _drop(log: Any, day: int, payload: dict[str, Any]) -> None:
    if log is not None:
        log.write(day, "night", 1, "note", payload)


def _parse_picks(text: str, sources: Mapping[str, Mapping[str, Any]],
                 log: Any, day: int, max_words: int = 80
                 ) -> list[dict[str, Any]]:
    picks: list[dict[str, Any]] = []
    for line in str(text or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if NONE_RE.match(stripped):
            break
        try:
            item = json.loads(stripped)
        except json.JSONDecodeError:
            _drop(log, day, {"what": "fragment_dropped", "line": stripped,
                             "reason": "bad_json"})
            continue
        if not isinstance(item, dict):
            _drop(log, day, {"what": "fragment_dropped", "line": stripped,
                             "reason": "bad_json"})
            continue
        src = str(item.get("src", ""))
        quote = item.get("quote")
        if not isinstance(quote, str) or not quote:
            _drop(log, day, {"what": "fragment_dropped", "src": src,
                             "quote": quote if isinstance(quote, str) else "",
                             "reason": "empty_quote"})
            continue
        if src not in sources:
            _drop(log, day, {"what": "fragment_dropped", "src": src,
                             "quote": quote, "reason": "unknown_src"})
            continue
        if word_count(quote) > int(max_words):
            _drop(log, day, {"what": "fragment_dropped", "src": src,
                             "quote": quote, "reason": "over_80_words"})
            continue
        source_text = str(sources[src].get("text", ""))
        index = source_text.find(quote)
        if index < 0:
            _drop(log, day, {"what": "fragment_dropped", "src": src,
                             "quote": quote, "reason": "not_verbatim"})
            continue
        picks.append({
            "src": src,
            "quote": quote,
            "span": [index, index + len(quote)],
            "people": item.get("people"),
            "place": item.get("place"),
            "feeling": item.get("feeling"),
        })
    return picks


def _call(port: Any, world: Any, fork_id: str, day: int, call_step: int,
          blocks: Sequence[Mapping[str, Any]], max_fragments: int,
          feeling_list: str) -> str:
    people = ", ".join(f"{person_id}: {name}" for person_id, name in people_index(world))
    places = ", ".join(place_index(world))
    slots = {
        "max_fragments": str(max_fragments),
        "people_index": people,
        "place_index": places,
        "feeling_list": feeling_list,
        "day_texts": render_day_texts(blocks),
    }
    messages = world.render_prompt("fragmenter", slots)
    call_id = f"{fork_id}/{day:02d}/night/{call_step}/0"
    return port.complete(call_id, "fragmenter", messages)


def _fragment(fork_id: str, day: int, number: int, pick: Mapping[str, Any],
              entry: Mapping[str, Any], state: Mapping[str, Any],
              world: Any, config: Mapping[str, Any], valence_start: float,
              people_ids: set[str], places: set[str]) -> dict[str, Any]:
    score = salience(state, str(pick["quote"]), _clean_people(
        pick.get("people"), people_ids), entry, valence_start, config)
    feeling = pick.get("feeling")
    if feeling not in schema.FEELINGS:
        feeling = "none"
    place = pick.get("place")
    if place not in places:
        place = None
    year = date_type.fromisoformat(world.date(day)).year
    kind = str(entry.get("kind", "beat"))
    if kind not in ("beat", "said", "letter", "read"):
        kind = "beat"
    return schema.new(
        "Fragment",
        id=f"{fork_id}-{day:02d}-{number:02d}",
        text=str(pick["quote"]),
        source=schema.new(
            "FragmentSource",
            kind=kind,
            ref=str(entry.get("ref", "")),
            span=list(pick["span"]),
        ),
        day=day,
        year=year,
        people=_clean_people(pick.get("people"), people_ids, sort=True),
        place=place,
        feeling=feeling,
        salience=score,
        strength=1.0,
        stability=decay.new_stability(score, config),
        last_recalled=day,
        recalls=0,
        retrievable=True,
    )


def _clean_people(value: Any, ids: set[str], *, sort: bool = False) -> list[str]:
    if not isinstance(value, list):
        return []
    kept = [str(item) for item in value if str(item) in ids]
    if sort:
        return sorted(set(kept))
    return list(dict.fromkeys(kept))


def _next_number(state: Mapping[str, Any], fork_id: str, day: int) -> int:
    prefix = f"{fork_id}-{day:02d}-"
    return 1 + sum(
        1 for fragment in state["person"].get("memory", [])
        if str(fragment.get("id", "")).startswith(prefix)
    )


def run_fragmenter(state: Any, day: int, world: Any, port: Any, log: Any,
                   fork_id: str, day_texts: Sequence[Mapping[str, Any]],
                   valence_start: float) -> list[dict[str, Any]]:
    """Step 1: log the day's texts, call the fragmenter, append the picks."""
    config = world.config
    night = decay.night_section(config)
    max_fragments = int(night.get("max_fragments", 8))
    max_words = int(night.get("max_fragment_words", 80))
    split_words = int(night.get("fragmenter_split_words", 3000))

    blocks: list[dict[str, Any]] = []
    for entry in day_texts:
        text = str(entry.get("text", "")).strip()
        if not text:
            continue
        blocks.append({
            "tid": entry.get("tid") or f"t{len(blocks) + 1}",
            "kind": entry.get("kind", "beat"),
            "ref": entry.get("ref", ""),
            "label": entry.get("label", ""),
            "beat": entry.get("beat", ""),
            "card_id": entry.get("card_id"),
            "had_effect": bool(entry.get("had_effect")),
            "routine_no_card": bool(entry.get("routine_no_card")),
            "text": text,
        })
    if log is not None:
        log.write(day, "night", 1, "note", {"what": "day_texts", "texts": blocks})
    if not blocks:
        return []

    people_ids = {person_id for person_id, _name in people_index(world)}
    places = set(place_index(world))
    feeling_list = ", ".join(schema.FEELING_VALUES)

    total_words = sum(word_count(block["text"]) for block in blocks)
    if total_words > split_words and len(blocks) > 1:
        middle = len(blocks) // 2
        calls = [
            (1000, blocks[:middle]),
            (1001, blocks[middle:]),
        ]
    else:
        calls = [(1000, blocks)]

    fragments: list[dict[str, Any]] = []
    recorder = StateRecorder(state, log, day=day, beat="night", step=1)
    for call_step, call_blocks in calls:
        if not call_blocks:
            continue
        text = _call(port, world, fork_id, day, call_step, call_blocks,
                     max_fragments, feeling_list)
        sources = {block["tid"]: block for block in call_blocks}
        for pick in _parse_picks(text, sources, log, day, max_words):
            if len(fragments) >= max_fragments:
                break
            entry = sources[pick["src"]]
            number = _next_number(state, fork_id, day)
            fragment = _fragment(fork_id, day, number, pick, entry, state,
                                 world, config, valence_start, people_ids,
                                 places)
            recorder.append("/person/memory", fragment, "formula:fragmenter")
            if log is not None:
                log.write(day, "night", 1, "fragment", fragment)
            fragments.append(fragment)
    return fragments


__all__ = [
    "NONE_RE",
    "people_index",
    "place_index",
    "render_day_texts",
    "run_fragmenter",
    "salience",
    "word_count",
]
