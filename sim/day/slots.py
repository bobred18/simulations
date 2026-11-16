"""Slot rendering for contracts 6.1, 6.2 and 6.4.

Every function here writes harness text.  That text must pass the feeling-word
scan (I14), so the wordings are plain and the tests scan them.  A budget is a
maximum in words: over it, whole items are dropped, lowest score first.
"""

from __future__ import annotations

import calendar as calendar_module
import math
import re
from datetime import date as date_type, timedelta
from typing import Any, Iterable, Mapping

SENTENCE_END_RE = re.compile(r"[.?!][\"')\]]*$")

BUDGET = {
    "preoccupations": 250,
    "today": 80,
    "calendar": 60,
    "consequences": 60,
    "recall": 300,
    "people": 80,
    "places": 160,
    "pupils": 50,
    "event": 120,
    "dream": 60,
    "earlier_today": 400,
    "earlier_today_journal": 1200,
    "room": 150,
    "answer": 300,
    "read": 400,
    "letter": 1000,
    "conversation": 400,
    "files": 150,
    "o_state": 220,
    "o_memory": 300,
    "scene": 60,
}

BEAT_WORDS = {
    "wake": "waking",
    "routine": "the lessons",
    "event": "what happened",
    "social": "the talk",
    "free": "at home",
    "letter": "the letter",
    "journal": "the book",
}

CONTACT_WORDS = {
    "call": "called",
    "note": "left a note",
    "in_person": "came by",
    "letter": "wrote",
    "fence": "talked over the fence",
}

_NUMBER_WORDS = {
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
    11: "eleven",
    12: "twelve",
    13: "thirteen",
}


def words(text: str) -> int:
    return len(text.split())


def fit_items(items: Iterable[tuple[float, str]], budget: int) -> str:
    """Join items with newlines, dropping whole items lowest score first."""
    kept = [[float(score), str(text)] for score, text in items if str(text).strip()]
    while kept:
        text = "\n".join(item[1] for item in kept)
        if words(text) <= budget:
            return text
        lowest = min(range(len(kept)), key=lambda index: (kept[index][0], -index))
        kept.pop(lowest)
    return ""


def _as_date(value: Any) -> date_type:
    if isinstance(value, date_type):
        return value
    return date_type.fromisoformat(str(value))


def when_words(day_then: int, day_now: int, date: Any) -> str:
    """Relative time for a slot (6.1 rule 5). Never "day N"."""
    current = _as_date(date)
    diff = int(day_now) - int(day_then)
    then = current - timedelta(days=max(0, diff))
    if diff <= 0:
        return "today"
    if diff == 1:
        return "yesterday"
    if diff == 2:
        return f"last {then.strftime('%A')}"
    if diff <= 13:
        return f"{_NUMBER_WORDS[diff]} days ago"
    if then.year != current.year:
        return f"in {then.year}"
    if diff < 60:
        weeks = max(2, diff // 7)
        return f"{_NUMBER_WORDS.get(weeks, str(weeks))} weeks ago"
    months = max(1, round(diff / 30))
    return f"{months} months ago"


def _clock_words(value: str) -> str:
    try:
        hour, minute = str(value).split(":", 1)
        hour_i = int(hour)
    except (ValueError, AttributeError):
        return str(value)
    if hour_i == 0 and minute == "00":
        return "midnight"
    if minute == "00":
        return str(hour_i)
    return f"{hour_i}:{minute}"


def _clock_label(value: str) -> str:
    try:
        hour, minute = str(value).split(":", 1)
        return f"{int(hour)}:{minute}"
    except (ValueError, AttributeError):
        return str(value)


def _number(value: float) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _long_date(plan: Mapping[str, Any]) -> str:
    current = _as_date(plan["date"])
    return f"{plan.get('weekday', current.strftime('%A'))} {current.day} {current.strftime('%B')}"


def active_consequences(state: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    active: list[dict[str, Any]] = []
    for item in state.get("consequences", []):
        if item.get("start_day", 0) > day:
            continue
        end = item.get("end_day")
        if end is not None and end < day:
            continue
        flag = item.get("until_flag")
        if flag is not None and state["person"]["flags"].get(flag):
            continue
        active.append(item)
    return active


def identity(world: Any) -> str:
    return world.identity_text()


def voice(world: Any) -> str:
    return world.voice_text()


def base_slots(world: Any) -> dict[str, str]:
    return {"identity": world.identity_slot_text(), "voice": world.voice_slot_text()}


def today(state: Mapping[str, Any], plan: Mapping[str, Any], world: Any,
          clock: str, *, journal: bool = False) -> str:
    person = state["person"]
    body = person["body"]
    weather = plan["weather"]["line"]
    head = _long_date(plan)
    slept = _number(body["sleep_hours"])
    woke = _clock_words(body["woke_at"])
    if journal:
        hours = _number(body["hours_driven"])
        car = _car(plan)
        parts = [f"{head}, {clock}. {weather}"]
        if body["hours_driven"] > 0:
            parts.append(f"{hours} hours of lessons, in {car}.")
        if body["back"] >= 3:
            parts.append("The lower back aches.")
        text = " ".join(parts)
    else:
        text = (
            f"{head}. {weather} You slept {slept} hours and woke at {woke}. "
            f"It is {clock}."
        )
    return fit_items([(1.0, text)], BUDGET["today"])


def _car(plan: Mapping[str, Any]) -> str:
    """The car she taught in today (E8), decided by the plan alone.

    A routine block marked ``car: i20`` or the ``no_rio`` constraint means the
    i20; otherwise she had the Rio.  The ``rio_ok`` flag is not consulted: the
    plan is the B4a record of which car the lessons used.
    """
    for block in plan.get("routine", []) or []:
        if isinstance(block, Mapping) and block.get("car") == "i20":
            return "the i20"
    if "no_rio" in (plan.get("constraints") or []):
        return "the i20"
    return "the Rio"


def calendar(state: Mapping[str, Any], plan: Mapping[str, Any], world: Any,
             day: int) -> str:
    items: list[tuple[float, str]] = []
    score = 10.0
    for person_id, relationship in state["person"]["relationships"].items():
        last = relationship.get("last_contact_day")
        if last is None:
            continue
        gap = day - last
        if gap < 2:
            continue
        name = world.person_name(person_id)
        kind = CONTACT_WORDS.get(relationship.get("last_contact_kind"), "spoke")
        items.append((score, f"{gap} days since {name} {kind}."))
        score -= 1
    if plan.get("letter", {}).get("reply_offered"):
        items.append((score, "A letter is waiting for an answer."))
    today_date = _as_date(plan["date"])
    money_score = 5.0
    for entry in state["person"]["money"].get("dated", []):
        day_of_month = int(entry.get("day_of_month", 0))
        year, month = today_date.year, today_date.month
        if day_of_month < today_date.day:
            month += 1
            if month == 13:
                month, year = 1, year + 1
        days_in_month = calendar_module.monthrange(year, month)[1]
        candidate = date_type(year, month, min(day_of_month, days_in_month))
        delta = (candidate - today_date).days
        if delta > 10:
            continue
        what = str(entry.get("what", "the payment"))
        what = what[:1].upper() + what[1:]
        line = f"{what} is today." if delta == 0 else f"{what} is in {delta} days."
        items.append((money_score, line))
        money_score -= 1
    return fit_items(items, BUDGET["calendar"])


def consequences(state: Mapping[str, Any], day: int) -> str:
    items = [
        (10.0 - index, item.get("text", ""))
        for index, item in enumerate(active_consequences(state, day))
    ]
    return fit_items(items, BUDGET["consequences"])


PROJECT_FILES = {
    "overlock": "overlock.md",
    "notebook-hours": "notebook-hours.md",
    "jadzia_lucznik": "queue.md",
    "singer_treadle": "queue.md",
}


def preoccupations(state: Mapping[str, Any], day: int, world: Any) -> str:
    items: list[tuple[float, str]] = []
    records = state["person"].get("preoccupations", [])
    for index, record in enumerate(records):
        text = str(record.get("text", ""))
        facts = record.get("facts") or {}
        try:
            text = text.format(**facts)
        except (KeyError, IndexError, ValueError):
            pass
        file_name = PROJECT_FILES.get(record.get("id", ""))
        tail = state["person"]["files"].get(file_name, "") if file_name else ""
        if tail:
            text += f"\n\n{file_name}, the last lines:\n{tail}"
        items.append((10.0 - index, text + "\n"))
    return fit_items(items, BUDGET["preoccupations"])


def recall_for_beat(state: Mapping[str, Any], beat: str, day: int,
                    plan: Mapping[str, Any] | None = None,
                    world: Any = None,
                    situation: Mapping[str, Any] | None = None,
                    draws: Any = None, shown: set[str] | None = None,
                    step: int = 0, withdrew: bool = False
                    ) -> list[dict[str, Any]]:
    """B3 recall scoring (contracts 6.3); nothing without a situation/draws."""
    if draws is None or world is None:
        return []
    from sim.night import recall as night_recall

    return night_recall.recall_for_beat(
        state, beat, day, plan, world, situation=situation, draws=draws,
        shown=shown, step=step, withdrew=withdrew)


def render_recall(fragments: Iterable[Mapping[str, Any]], day: int,
                  plan: Mapping[str, Any] | None = None) -> str:
    """Render the chosen fragments in order; fit_items keeps the first."""
    items: list[tuple[float, str]] = []
    for index, fragment in enumerate(fragments):
        prefix = when_words(fragment.get("day", day), day,
                            plan["date"] if plan else "2026-11-11")
        items.append((100.0 - index, f"({prefix}) {fragment.get('text', '')}"))
    return fit_items(items, BUDGET["recall"])


def recall(state: Mapping[str, Any], beat: str, day: int,
           plan: Mapping[str, Any] | None = None, world: Any = None,
           situation: Mapping[str, Any] | None = None,
           draws: Any = None, shown: set[str] | None = None,
           step: int = 0, withdrew: bool = False) -> str:
    return render_recall(
        recall_for_beat(state, beat, day, plan, world, situation=situation,
                        draws=draws, shown=shown, step=step,
                        withdrew=withdrew),
        day, plan)


def people(state: Mapping[str, Any], world: Any,
           ids: Iterable[str] | None = None, *,
           plan: Mapping[str, Any] | None = None,
           day: int | None = None) -> str:
    selected = (
        list(state["person"]["relationships"])
        if ids is None else list(ids)
    )
    seen: list[str] = []
    index = getattr(world, "index", {}) or {}
    for person_id in selected:
        if len(seen) == 3:
            break
        if person_id in seen:
            continue
        if person_id in world.people:
            seen.append(person_id)
        elif person_id in index and index[person_id].get("kind") == "person":
            seen.append(person_id)
    items: list[tuple[float, str]] = []
    current_day = int(day if day is not None else state.get("day", 0))
    current_date = plan["date"] if plan else "2026-11-11"
    for index_position, person_id in enumerate(seen):
        if person_id not in world.people:
            entry = index[person_id]
            line = f"{entry.get('name', person_id)}: {entry.get('card', '')}"
            if words(line) <= BUDGET["people"]:
                items.append((10.0 - index_position, line))
            continue
        data = world.people[person_id]
        relationship = state["person"]["relationships"].get(person_id)
        line = f"{data.get('name', person_id)}, {data.get('age', '')}, {data.get('where', data.get('role', ''))}."
        line = line.replace(", ,", ",")
        if relationship:
            unresolved = [text for text in relationship.get("unresolved", []) if text]
            if unresolved:
                joined = " ".join(unresolved).rstrip(".")
                line += " Not settled: " + joined + "."
            last = relationship.get("last_contact_day")
            if last is not None and current_day - last >= 0:
                line += (
                    f" Last: {CONTACT_WORDS.get(relationship.get('last_contact_kind'), 'spoke')}, "
                    f"{when_words(last, current_day, current_date)}."
                )
        if words(line) <= BUDGET["people"]:
            items.append((10.0 - index_position, line))
    return fit_items(items, BUDGET["people"] * 3)


def _current_day(state: Mapping[str, Any]) -> int:
    return int(state.get("day", 0))


def places(world: Any, names: Iterable[str] | None = None,
           limit: int = 2) -> str:
    """Two place or person cards, ``{name}: {card}`` (contracts 6.2, B4c)."""
    from sim.world import index as index_module

    entries = index_module.resolve_many(
        getattr(world, "index", {}) or {}, list(names or []), limit=limit)
    items = [
        (10.0 - position,
         f"{entry.get('name', entry['id'])}: {entry.get('card', '')}")
        for position, entry in enumerate(entries)
    ]
    return fit_items(items, BUDGET["places"])


def pupils(state: Mapping[str, Any], world: Any, block: Mapping[str, Any],
           day: int) -> str:
    rows: list[tuple[str, float, str]] = []
    for index, entry in enumerate(block.get("pupils", [])):
        pupil_id = entry["id"]
        data = world.pupils_by_id.get(pupil_id)
        pupil_state = state["pupils"].get(pupil_id)
        if data is None or pupil_state is None:
            continue
        parts = [f"{entry.get('time', '')} {data['name']}"]
        if pupil_state["hours"] <= 0:
            parts.append("(first lesson).")
        else:
            parts.append(f"(hour {pupil_state['hours']}).")
        cues = [str(cue).strip().rstrip(".") for cue in
                (entry.get("cues") or data.get("cues", [])) if cue]
        if cues:
            text = "; ".join(cues)
            parts.append(text[:1].upper() + text[1:] + ".")
        if entry.get("if_asked"):
            parts.append(f"If you ask about the hour before: {entry['if_asked']}")
        verdict = next(
            (item["verdict"] for item in state["person"]["pupil_notebook"]
             if item["pupil_id"] == pupil_id),
            None,
        )
        if verdict:
            parts.append(f"Your line: {verdict}.")
        line = " ".join(parts)
        if words(line) <= BUDGET["pupils"]:
            rows.append((str(entry.get("time") or ""), 10.0 - index, line))
    # An exam in this stretch (contracts 7.2 day 2, 7.4): the pupil drives
    # the WORD's car with the examiner; the result is a world draw and
    # reaches her by phone.  Session 6 wording; prompts.md B owns it.
    for record in block.get("exams", []):
        data = world.pupils_by_id.get(record.get("pupil_id"))
        name = data["name"] if data else str(record.get("pupil_id"))
        result = "passed" if record.get("result") == "pass" else "failed"
        line = (f"{record.get('time') or ''} {name}: the practical exam at "
                f"the WORD in Mirogoszcz, in the centre's car. The phone "
                f"call afterwards: {result}.").strip()
        rows.append((str(record.get("time") or ""), 20.0, line))
    rows.sort(key=lambda row: row[0].zfill(5))
    items = [(score, line) for _, score, line in rows]
    return fit_items(items, BUDGET["pupils"] * max(1, len(items)))


def event(card: Mapping[str, Any] | None) -> str:
    if not card:
        return ""
    return fit_items([(1.0, card.get("text", ""))], BUDGET["event"])


DREAM_HEADING = "What is left of the dream:"
DREAM_NOTHING = "You do not remember your dreams."


def dream(state: Mapping[str, Any]) -> str:
    text = (state.get("next_morning") or {}).get("dream")
    if not text:
        return DREAM_NOTHING
    # The dream is the one slot allowed a mid-sentence cut (6.1 rule 6), and it
    # is never empty (rule 7); keep the heading and cut the text to budget.
    kept = " ".join(str(text).split()[:BUDGET["dream"] - words(DREAM_HEADING)])
    if not kept:
        return DREAM_NOTHING
    return DREAM_HEADING + "\n" + kept


def earlier_today(outputs: Iterable[Mapping[str, Any]], *, journal: bool = False) -> str:
    items: list[tuple[float, str]] = []
    for index, output in enumerate(outputs):
        text = (output.get("text") or "").strip()
        if not text:
            continue
        beat = BEAT_WORDS.get(output.get("beat", ""), output.get("beat", ""))
        clock = _clock_label(output.get("time", ""))
        items.append((float(index), f"{clock}, {beat}:\n{text}"))
    budget = BUDGET["earlier_today_journal"] if journal else BUDGET["earlier_today"]
    return fit_items(items, budget)


def room(offers: Iterable[Mapping[str, str]]) -> str:
    items = [
        (10.0 if offer["key"] == "bed" else 5.0,
         f"{offer['key']}: {offer['line']}")
        for offer in offers
    ]
    return fit_items(items, BUDGET["room"])


def _cut_words(text: str, max_words: int) -> str:
    """Cut to a budget at a sentence end inside the last 40 words.

    Contracts 6.1 rule 6 allows this for a read excerpt; the answer slot uses
    the same rule so a quoted shelf excerpt is never cut mid-sentence.
    """
    words = str(text or "").split()
    if max_words <= 0:
        return ""
    if len(words) <= max_words:
        # Keep the paragraph breaks of a read text or a shelf answer.
        return str(text).strip()
    lower_bound = max(0, max_words - 40)
    cut = max_words
    for index in range(max_words - 1, lower_bound - 1, -1):
        if SENTENCE_END_RE.search(words[index]):
            cut = index + 1
            break
    return " ".join(words[:cut])


def answer(text: str | None) -> str:
    if not text:
        return ""
    return _cut_words(text, BUDGET["answer"])


def read(text: str | None) -> str:
    """The librarian's excerpt, with its heading (contracts 6.2, 7.10)."""
    if not text:
        return ""
    return _cut_words(text, BUDGET["read"])


def letter(state: Mapping[str, Any], world: Any, plan: Mapping[str, Any],
           day: int) -> str:
    record = None
    for item in state.get("letters", []):
        if item.get("delivered_day") is not None and item.get("reply_day") is None:
            record = item
            break
    if record is None:
        return ""
    text = world.letter_text(record.get("id", ""))
    if not text:
        return ""
    # B.1: "From Kuba. It came with the post on {relative day}."  The relative
    # day is the weekday it came, in words.
    delivered = int(record["delivered_day"])
    when = when_words(delivered, day, plan["date"])
    if when in ("today", "yesterday") or " days ago" in when:
        try:
            when = _as_date(plan["date"]).strftime("%A")
        except (TypeError, ValueError):
            pass
    body = f"From Kuba. It came with the post on {when}.\n\n{text}"
    return fit_items([(1.0, body)], BUDGET["letter"])


def agenda_text(item: Mapping[str, Any]) -> str:
    """An agenda item without its ``agenda:<label>.`` prefix."""
    text = str(item.get("what", ""))
    if text.startswith("agenda:"):
        body = text[len("agenda:"):]
        marker = body.find(". ")
        text = body[marker + 2:] if marker >= 0 else body
    return text.strip()


def _agenda_today(world: Any, person: Mapping[str, Any], day: int) -> str:
    try:
        date = world.date(day)
    except (KeyError, IndexError):
        return ""
    for item in person.get("agenda", []) or []:
        if item.get("date") == date:
            return agenda_text(item)
    return ""


def other_state(state: Mapping[str, Any], world: Any, who: str, day: int,
                gates: Mapping[str, str] | None = None) -> str:
    """``o_state`` for ``other.<id>`` and ``others.advance`` (contracts 6.2)."""
    person = (getattr(world, "people", {}) or {}).get(who)
    other = (state.get("others") or {}).get(who)
    if not person or not isinstance(other, dict):
        return ""
    items: list[tuple[float, str]] = []
    score = 10.0
    today_line = str(other.get("today") or "")
    if today_line:
        items.append((score, today_line))
        score -= 0.1
    mood = float(other.get("mood", 0.0))
    if mood < -0.3:
        items.append((score, world.line("mood", "below")))
        score -= 0.1
    elif mood > 0.3:
        items.append((score, world.line("mood", "above")))
        score -= 0.1
    agenda = _agenda_today(world, person, day)
    if agenda:
        items.append((score, agenda))
        score -= 0.1
    for want in person.get("wants", []) or []:
        if (other.get("wants") or {}).get(want["id"]) == "open":
            items.append((score, str(want.get("text", want["id"]))))
            score -= 0.1
    for secret in person.get("secrets", []) or []:
        secret_id = str(secret["id"])
        secret_state = (other.get("secrets") or {}).get(secret_id)
        if not isinstance(secret_state, dict):
            continue
        text = str(secret.get("text", "")).strip()
        if secret_state.get("revealed_day") is not None:
            items.append((score, text + "\nShe knows this now."))
        else:
            gate = (gates or {}).get(secret_id, "hide")
            items.append((score, text + "\n" + world.line("gate", gate)))
        score -= 1.0
    return fit_items(items, BUDGET["o_state"])


def other_memory(state: Mapping[str, Any], world: Any, who: str, day: int,
                 plan: Mapping[str, Any] | None = None) -> str:
    """``o_memory``: their seed memories of her and their own fragments.

    Rendered like ``recall``: one paragraph each, a bracket in front with the
    time in words.  At most 5, the most salient first; strength and decay as
    for her (contracts 5, step 4) and seed stability as for seed memories.
    """
    person = (getattr(world, "people", {}) or {}).get(who)
    other = (state.get("others") or {}).get(who)
    if not person or not isinstance(other, dict):
        return ""
    config = getattr(world, "config", {}) or {}
    stability_spec = config.get("seed_memory_stability") or {}
    base = float(stability_spec.get("base_days", 400))
    per = float(stability_spec.get("per_salience_days", 100))
    entries: list[tuple[int, float, str]] = []
    for seed in person.get("memory_of_her", []) or []:
        salience = int(seed.get("salience", 1))
        stability = base + per * salience
        strength = math.exp(-max(0, day) / stability) if stability else 0.0
        entries.append((salience, strength, f"(years ago) {seed.get('text', '')}"))
    date = plan["date"] if plan else "2026-11-11"
    for fragment in other.get("memory", []) or []:
        text = str(fragment.get("text", "")).strip()
        if not text:
            continue
        prefix = when_words(int(fragment.get("day", day)), day, date)
        entries.append((int(fragment.get("salience", 1)),
                        float(fragment.get("strength", 0.0)),
                        f"({prefix}) {text}"))
    entries.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return fit_items([(10.0 - rank, text) for rank, (_s, _st, text) in
                      enumerate(entries[:5])], BUDGET["o_memory"])


def conversation(turns: Iterable[Mapping[str, Any]], scene: str = "",
                 *, perspective: str = "her", world: Any = None,
                 other_id: str = "") -> str:
    items: list[tuple[float, str]] = []
    if scene:
        items.append((1000.0, scene))
    other_name = (
        world.person_name(other_id).split()[0]
        if world is not None and other_id else "They"
    )
    for index, turn in enumerate(turns):
        text = (turn.get("text") or "").strip()
        if not text:
            continue
        speaker = turn.get("speaker")
        if perspective == "her":
            label = "You" if speaker == "her" else other_name
        else:
            label = "Dorota" if speaker == "her" else "You"
        items.append((float(index), f"{label}: {text}"))
    return fit_items(items, BUDGET["conversation"])


def files(state: Mapping[str, Any], project_id: str | None = None) -> str:
    if not project_id:
        return ""
    project = state["projects"].get(project_id)
    if not project:
        return ""
    text = state["person"]["files"].get(project["file"], "")
    if not text:
        return ""
    return fit_items(
        [(1.0, f"{project['file']}, the last lines:\n{text}")], BUDGET["files"]
    )


__all__ = [
    "BEAT_WORDS",
    "BUDGET",
    "CONTACT_WORDS",
    "active_consequences",
    "agenda_text",
    "answer",
    "base_slots",
    "calendar",
    "consequences",
    "conversation",
    "dream",
    "earlier_today",
    "event",
    "files",
    "fit_items",
    "identity",
    "letter",
    "other_memory",
    "other_state",
    "people",
    "places",
    "preoccupations",
    "pupils",
    "read",
    "recall",
    "recall_for_beat",
    "render_recall",
    "room",
    "today",
    "voice",
    "when_words",
    "words",
]
