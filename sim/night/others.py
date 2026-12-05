"""The others' advance at night (contracts 5, step 6; B4b choice 4).

Who is asked: every person she was in contact with today, every person with an
agenda item tomorrow, and on every third day everyone else.  One
``others.advance`` call per person, in id order.  The reply's ``TODAY:`` line
becomes their ``today``; ``MOOD: -``, ``0`` or ``+`` moves their mood by one
step.  Her lines to them today become fragments in their memory of her.

The call does not rerun the day: it writes the state the next day will read.
"""

from __future__ import annotations

import re
from datetime import date as date_type
from typing import Any, Mapping, Sequence

from sim.core import schema
from sim.core.ops import StateRecorder
from sim.day import slots
from sim.night import decay
from sim.world import secrets as secrets_module
from sim.world.world import Draws

TODAY_RE = re.compile(r"^TODAY:\s*(.+)$", re.MULTILINE)
MOOD_RE = re.compile(r"^MOOD:\s*([-0+])\s*$", re.MULTILINE)
MOOD_STEP = {"-": -1.0, "0": 0.0, "+": 1.0}

NO_CONTACT_LINE = "Nothing. You did not see her today and did not speak to her."

OUTCOME_WORDS = {
    "matter_settled": "what stood between them was closed",
    "friction_aloud": "a hard thing was said aloud",
    "friction_swallowed": "something was held back",
    "apology_her": "Dorota said she was sorry",
    "apology_them": "you said you were sorry",
}


def outcome_words(outcome_id: str) -> str:
    if outcome_id in OUTCOME_WORDS:
        return OUTCOME_WORDS[outcome_id]
    prefix, _, argument = outcome_id.partition(":")
    if prefix == "secret_told":
        return f"a secret came out: {argument}"
    if prefix == "asked":
        return f"she asked about {argument}"
    if prefix == "granted":
        return f"she agreed to {argument}"
    if prefix == "refused":
        return f"she refused {argument}"
    return outcome_id.replace("_", " ")


def _contact_lines(day_texts: Sequence[Mapping[str, Any]], who: str) -> list[str]:
    """Today's scene turns and lessons with her, plus referee outcomes."""
    lines: list[str] = []
    outcomes: list[str] = []
    for entry in day_texts:
        if entry.get("beat") == "routine":
            for lesson in entry.get("pupils") or []:
                if lesson.get("id") == who:
                    when = f" at {lesson['time']}" if lesson.get("time") else ""
                    lines.append(f"Your driving lesson with her{when}.")
            continue
        if entry.get("beat") != "social" or entry.get("who") != who:
            continue
        speaker = "Dorota" if entry.get("speaker") == "her" else "You"
        text = str(entry.get("text", "")).strip()
        if text:
            lines.append(f"{speaker}: {text}")
        for outcome in entry.get("outcomes", []) or []:
            if outcome not in outcomes:
                outcomes.append(str(outcome))
    if outcomes:
        lines.append("What came of it: " + "; ".join(
            outcome_words(outcome) for outcome in outcomes) + ".")
    return lines


def contact_text(day_texts: Sequence[Mapping[str, Any]], who: str) -> str:
    """Today's scene lines with her, plus the referee's outcomes in words."""
    return "\n".join(_contact_lines(day_texts, who))


def fit_contact(day_texts: Sequence[Mapping[str, Any]], who: str,
                budget: int = 300) -> str:
    """Render ``contact`` within ``budget`` words without dropping long scenes.

    Passing the full transcript as one ``fit_items`` entry drops any scene over
    300 words to ``""``, hiding ``With her today:`` from ``others.advance``.
    Keep the ``What came of it:`` line at highest priority and keep the latest
    turns within budget.
    """
    lines = _contact_lines(day_texts, who)
    if not lines:
        return NO_CONTACT_LINE
    items = [
        (1000.0 if line.startswith("What came of it:") else float(index + 1), line)
        for index, line in enumerate(lines)
    ]
    fitted = slots.fit_items(items, budget)
    return fitted or slots._cut_words(lines[-1], budget)


def _decay_memory(state: Any, day: int, world: Any, rec: Any) -> None:
    """Their memory decays like hers (contracts 5, step 4)."""
    minimum = decay.retrieve_min(world.config)
    for person_id in sorted(state.get("others", {})):
        other = state["others"][person_id]
        for index, fragment in enumerate(other.get("memory", []) or []):
            value = decay.strength(day, int(fragment.get("last_recalled", 0)),
                                   float(fragment.get("stability", 0.0)))
            rec.set_if_changed(
                f"/others/{person_id}/memory/{index}/strength",
                round(value, 4), "formula:decay_memory")
            rec.set_if_changed(
                f"/others/{person_id}/memory/{index}/retrievable",
                value >= minimum, "formula:decay_memory")


def selected_people(state: Any, world: Any, day: int) -> list[str]:
    """The people asked tonight, in id order."""
    people = getattr(world, "people", {}) or {}
    tomorrow = None
    if day < int(getattr(world, "days", lambda: 28)()):
        try:
            tomorrow = world.date(day + 1)
        except (KeyError, IndexError):
            tomorrow = None
    selected: set[str] = set()
    for person_id in people:
        other = (state.get("others") or {}).get(person_id) or {}
        if int(other.get("last_contact_day", -1)) == day:
            selected.add(person_id)
            continue
        if tomorrow is not None:
            for item in people[person_id].get("agenda", []) or []:
                if item.get("date") == tomorrow:
                    selected.add(person_id)
                    break
    if day % 3 == 0:
        selected.update(people)
    return sorted(selected)


def _agenda_tomorrow(world: Any, person: Mapping[str, Any], day: int) -> str:
    if day >= int(getattr(world, "days", lambda: 28)()):
        return ""
    try:
        tomorrow = world.date(day + 1)
    except (KeyError, IndexError):
        return ""
    for item in person.get("agenda", []) or []:
        if item.get("date") == tomorrow:
            return slots.agenda_text(item)
    return ""


def _her_lines(day_texts: Sequence[Mapping[str, Any]], who: str
               ) -> list[Mapping[str, Any]]:
    entries = [
        entry
        for entry in day_texts
        if entry.get("beat") == "social" and entry.get("who") == who
        and entry.get("speaker") == "her" and str(entry.get("text", "")).strip()
    ]
    # At most 3 a day, the longest first.
    return sorted(entries, key=lambda entry: len(str(entry.get("text", ""))),
                  reverse=True)[:3]


def _append_memory(state: Any, world: Any, rec: Any, day: int, who: str,
                   entries: Sequence[Mapping[str, Any]]) -> None:
    config = world.config
    year = date_type.fromisoformat(world.date(day)).year
    for offset, entry in enumerate(entries):
        text = str(entry.get("text", "")).strip()
        if not text:
            continue
        fragment = schema.new(
            "Fragment",
            id=f"{state['fork_id']}-{day:02d}-told-{who}-{offset:02d}",
            text=text,
            source=schema.new(
                "FragmentSource",
                kind="said",
                ref=str(entry.get("ref", "")),
                span=[0, len(text)],
            ),
            day=day,
            year=year,
            people=["dorota", who],
            place=None,
            feeling="none",
            salience=2,
            strength=1.0,
            stability=decay.new_stability(2, config),
            last_recalled=day,
            recalls=0,
            retrievable=True,
        )
        rec.append(f"/others/{who}/memory", fragment, "formula:others_advance")


def _advance_one(state: Any, day: int, world: Any, port: Any, log: Any,
                 fork_id: str, who: str, day_texts: Sequence[Mapping[str, Any]],
                 draws: Any, number: int) -> None:
    person = world.people[who]
    other = state["others"][who]
    gates = secrets_module.gate_for(state, world, draws, day, who,
                                    beat="night", step=6)
    contact = fit_contact(day_texts, who, budget=300)
    agenda = _agenda_tomorrow(world, person, day)
    values = {
        "o_life": slots.fit_items([(1.0, person.get("life", ""))], 300),
        "o_state": slots.other_state(state, world, who, day, gates=gates),
        "contact": contact,
        "agenda": slots.fit_items([(1.0, agenda)], 120) if agenda else "",
    }
    messages = world.render_prompt("others.advance", values)
    # Night step 6 has one call per person; the reserved range keeps each
    # call id unique (contracts 2.3).
    call_id = f"{fork_id}/{day:02d}/night/{600 + number}/0"
    text = port.complete(call_id, "others.advance", messages)
    rec = StateRecorder(state, log, day=day, beat="night", step=6)
    today = TODAY_RE.search(text or "")
    mood = MOOD_RE.search(text or "")
    if today:
        rec.set_if_changed(f"/others/{who}/today", today.group(1).strip(),
                           "formula:others_advance")
    if mood:
        step = MOOD_STEP.get(mood.group(1), 0.0)
        if step:
            amount = step * float((world.config.get("others") or {}).get(
                "mood_step", 0.1))
            rec.add_if_changed(f"/others/{who}/mood", amount,
                               "formula:others_advance", lo=-1.0, hi=1.0)
    if today:
        line = today.group(1).strip()
        offscreen = list(other.get("offscreen", []) or [])
        offscreen.append(schema.new("OffscreenLine", day=day, line=line))
        rec.set(f"/others/{who}/offscreen", offscreen[-7:],
                "formula:others_advance")
    _append_memory(state, world, rec, day, who, _her_lines(day_texts, who))


def advance_others(state: Any, day: int, world: Any, port: Any, log: Any,
                   fork_id: str, day_texts: Sequence[dict[str, Any]]) -> None:
    """Advance the six others at night (contracts 5, step 6)."""
    draws = Draws(world.root_seed, world.salt(fork_id), log, day)
    _decay_memory(state, day, world, StateRecorder(
        state, log, day=day, beat="night", step=6))
    chosen = set(selected_people(state, world, day))
    # A lesson with a main person is contact too (Teresa is a pupil).
    for entry in day_texts:
        if entry.get("beat") == "routine":
            chosen.update(lesson.get("id") for lesson in entry.get("pupils") or []
                          if lesson.get("id") in world.people)
    for number, who in enumerate(sorted(chosen)):
        _advance_one(state, day, world, port, log, fork_id, who, day_texts,
                     draws, number)


__all__ = [
    "MOOD_RE",
    "TODAY_RE",
    "advance_others",
    "contact_text",
    "fit_contact",
    "outcome_words",
    "selected_people",
]
