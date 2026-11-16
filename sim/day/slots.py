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
from typing import Any, Iterable, Mapping, Sequence

from sim.world import constraints as constraint_table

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
    "pupils_special": 90,
    "event": 120,
    "dream": 60,
    "earlier_today": 400,
    "earlier_today_journal": 600,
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
    "routine_off": "the day",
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


def spoken_name(full: str) -> str:
    """A name as she says it: "Oliwia", "Mrs Teresa", "Mr Adam"."""
    parts = str(full or "").split()
    if len(parts) > 1 and parts[0] in ("Mr", "Mrs"):
        return " ".join(parts[:2])
    return parts[0] if parts else ""


def called(world: Any, person_id: str) -> str:
    """What she calls a main person: the file's ``called``, else the first
    word of the name."""
    person = (getattr(world, "people", {}) or {}).get(person_id) or {}
    if person.get("called"):
        return str(person["called"])
    return spoken_name(world.person_name(person_id))


def pupil_called(world: Any, pupil_id: str) -> str:
    return spoken_name(world.pupil_name(pupil_id))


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


HOLIDAY_NAMES = {"11-11": "Independence Day"}
SHIFT_HOURS = {
    "nights": "22:00 to 6:00",
    "mornings": "6:00 to 14:00",
    "afternoons": "14:00 to 22:00",
}


def day_off(plan: Mapping[str, Any]) -> bool:
    """A day with no lessons: a holiday or Sunday nobody booked, or a
    constraint that takes the lessons away."""
    blocks = [block for block in (plan.get("routine") or [])
              if isinstance(block, Mapping)]
    has_pupils = any(block.get("pupils") for block in blocks)
    if plan.get("kind") in ("holiday", "sunday") and not has_pupils:
        return True
    actions = {constraint_table.CONSTRAINT_TABLE.get(name)
               for name in (plan.get("constraints") or [])}
    if constraint_table.NO_LESSONS in actions or constraint_table.NO_CAR in actions:
        return True
    return plan.get("kind") == "lesson_day" and not blocks


def _holiday_name(plan: Mapping[str, Any]) -> str:
    if plan.get("kind") != "holiday":
        return ""
    return HOLIDAY_NAMES.get(str(plan.get("date", ""))[5:], "")


def _no_lessons_sentence(plan: Mapping[str, Any]) -> str:
    if not day_off(plan):
        return ""
    if plan.get("kind") == "sunday":
        return "No lessons on Sundays."
    return "No lessons today."


def marek_shift(world: Any, plan: Mapping[str, Any]) -> str:
    """Marek's shift this week as one sentence, from his person file."""
    marek = (getattr(world, "people", {}) or {}).get("marek") or {}
    availability = marek.get("availability") or {}
    date = str(plan.get("date", ""))
    if date in (availability.get("shut") or []):
        return "The plant is shut today."
    weeks = availability.get("weeks")
    if not isinstance(weeks, Mapping):
        return ""
    monday = None
    shift = None
    for key in sorted(weeks):
        if key <= date:
            monday, shift = key, weeks[key]
    if shift is None:
        return ""
    if shift == "nights_monday_then_mornings":
        if date == monday:
            return (f"Marek works his last night shift tonight, "
                    f"{SHIFT_HOURS['nights']}.")
        shift = "mornings"
    hours = SHIFT_HOURS.get(str(shift))
    if hours is None:
        return ""
    return f"Marek is on {shift} this week, {hours}."


def today(state: Mapping[str, Any], plan: Mapping[str, Any], world: Any,
          clock: str, *, journal: bool = False, shift: bool = False,
          at_home: bool = False) -> str:
    person = state["person"]
    body = person["body"]
    weather = plan["weather"]["line"]
    head = _long_date(plan)
    holiday = _holiday_name(plan)
    if holiday:
        head = f"{head}, {holiday}"
    clock_text = _clock_label(clock)
    slept = _number(body["sleep_hours"])
    woke = _clock_words(body["woke_at"])
    no_lessons = _no_lessons_sentence(plan)
    if journal:
        hours = _number(body["hours_driven"])
        car = _car(plan)
        parts = [f"{head}, {clock_text}."]
        if no_lessons:
            parts.append(no_lessons)
        parts.append(weather)
        if body["hours_driven"] > 0:
            parts.append(f"{hours} hours of lessons, in {car}.")
        if body["back"] >= 3:
            parts.append("The lower back aches.")
        text = " ".join(parts)
    else:
        parts = [f"{head}."]
        if no_lessons:
            parts.append(no_lessons)
        parts.append(
            f"{weather} You slept {slept} hours and woke at {woke}. "
            f"It is {clock_text}.")
        if shift:
            marek = marek_shift(world, plan)
            if marek:
                parts.append(marek)
        if at_home:
            parts.append("You are at home.")
        text = " ".join(parts)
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
        name = called(world, person_id)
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


OVERLOCK_SHEET_LINE = "You have moved the looper in both directions and put it back."
DEFAULT_ANSWER = "You look at it and change nothing."


def _ordinal(number: int) -> str:
    if 10 <= number % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


def _counted_tries(project: Mapping[str, Any], spec: Mapping[str, Any]
                   ) -> list[tuple[Mapping[str, Any], Mapping[str, Any]]]:
    """The tries that changed or measured something (B.2): not a try that
    only looked, was refused for a missing need, or has no ``done`` text."""
    actions = {str(action.get("id")): action
               for action in (spec.get("actions") or [])}
    counted: list[tuple[Mapping[str, Any], Mapping[str, Any]]] = []
    for item in project.get("tries") or []:
        action = actions.get(str(item.get("action_id")))
        if action is None or not str(action.get("done", "")).strip():
            continue
        result = str(item.get("result", "")).strip()
        if result == DEFAULT_ANSWER:
            continue
        unmet = str(action.get("unmet", "")).strip()
        if unmet and result == unmet:
            continue
        counted.append((item, action))
    return counted


def last_try_line(state: Mapping[str, Any], world: Any, sheet: str = "") -> str:
    """The bench record of B.2: the sheet's sentence, then the last three
    tries that did something, then what the tries have found."""
    sheet = sheet or OVERLOCK_SHEET_LINE
    project = (state.get("projects") or {}).get("overlock") or {}
    spec = (getattr(world, "projects", {}) or {}).get("overlock") or {}
    counted = _counted_tries(project, spec)
    if not counted:
        return sheet

    def weekday(try_day: int) -> str:
        try:
            return _as_date(world.date(int(try_day))).strftime("%A")
        except (KeyError, IndexError, ValueError):
            return "Before"

    lines: list[str] = []
    for item, action in counted[-3:]:
        line = f"{weekday(item.get('day', 0))}: {str(action['done']).strip()}."
        if not str(action.get("result", "")).strip():
            result = str(item.get("result", "")).strip()
            if result:
                line += " " + result
        lines.append(line)
    if len(counted) > 3:
        first_day = int(counted[0][0].get("day", 0))
        try:
            ordinal = _ordinal(_as_date(world.date(first_day)).day)
            since = f"since the {ordinal}"
        except (KeyError, IndexError, ValueError):
            since = "so far"
        head = f"{sheet} {len(counted)} tries {since}. The last three:"
    else:
        head = f"{sheet} Since then:"
    text = head + "\n" + "\n".join(lines)
    seen = spec.get("seen") or {}
    marks = project.get("marks") or {}
    found = [str(sentence) for mark, sentence in seen.items()
             if int(marks.get(mark, 0) or 0) > 0]
    if found:
        text += "\n" + " ".join(found)
    return text


def preoccupations(state: Mapping[str, Any], day: int, world: Any) -> str:
    items: list[tuple[float, str]] = []
    records = state["person"].get("preoccupations", [])
    for index, record in enumerate(records):
        text = str(record.get("text", ""))
        facts = dict(record.get("facts") or {})
        if record.get("id") == "overlock":
            facts["last_try_line"] = last_try_line(
                state, world, str(facts.get("last_try_line") or ""))
            # The day-0 text ends with the sheet's sentence in place of a
            # ``{last_try_line}`` slot; the bench record starts with it.
            if ("{last_try_line}" not in text
                    and text.rstrip().endswith(OVERLOCK_SHEET_LINE)):
                text = (text.rstrip()[:-len(OVERLOCK_SHEET_LINE)]
                        + "{last_try_line}")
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


def pronoun(world: Any, pupil_id: str) -> str:
    """``she`` or ``he``: the pupil's ``pronoun`` field, else the name's end."""
    data = (getattr(world, "pupils_by_id", {}) or {}).get(pupil_id) or {}
    value = str(data.get("pronoun") or "").lower()
    if value in ("she", "he"):
        return value
    first = spoken_name(data.get("name", pupil_id)).split()[-1:] or [""]
    return "she" if first[0].lower().endswith("a") else "he"


def _he(world: Any, pupil_id: str) -> str:
    return "She" if pronoun(world, pupil_id) == "she" else "He"


def _her(world: Any, pupil_id: str) -> str:
    return "her" if pronoun(world, pupil_id) == "she" else "him"


def _hers(world: Any, pupil_id: str) -> str:
    return "her" if pronoun(world, pupil_id) == "she" else "his"


def block_cards(world: Any, block: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The cards placed in a routine block, arrival cards first."""
    ids: list[str] = list(block.get("cards") or [])
    for entry in block.get("pupils", []):
        card_id = entry.get("arrival_card")
        if card_id and card_id not in ids:
            ids.insert(0, card_id)
    deck = getattr(world, "deck_by_id", {}) or {}
    return [deck[card_id] for card_id in ids if card_id in deck]


def _card_pupil(card: Mapping[str, Any], block_ids: Sequence[str]) -> str | None:
    """The one pupil of the block a card belongs to, else ``None``."""
    found: list[str] = []
    for person_id in card.get("people") or []:
        if person_id in block_ids and person_id not in found:
            found.append(person_id)
    for effect in card.get("effects") or []:
        pupil = effect.get("pupil") if isinstance(effect, Mapping) else None
        if isinstance(pupil, Mapping):
            added = pupil.get("add")
            if isinstance(added, str) and added in block_ids and added not in found:
                found.append(added)
    return found[0] if len(found) == 1 else None


def hour_cards(world: Any, block: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Cards that belong to one pupil's hour, by pupil id (B.1, ``pupils``)."""
    block_ids = [entry["id"] for entry in block.get("pupils", [])]
    owned: dict[str, list[dict[str, Any]]] = {}
    for entry in block.get("pupils", []):
        card_id = entry.get("arrival_card")
        card = (getattr(world, "deck_by_id", {}) or {}).get(card_id)
        if card is not None and card not in owned.setdefault(entry["id"], []):
            owned[entry["id"]].append(card)
    for card in block_cards(world, block):
        pupil_id = _card_pupil(card, block_ids)
        if pupil_id is not None and card not in owned.setdefault(pupil_id, []):
            owned[pupil_id].append(card)
    return {key: value for key, value in owned.items() if value}


def _minutes(clock: Any) -> int | None:
    try:
        hour, minute = str(clock).split(":", 1)
        return int(hour) * 60 + int(minute)
    except (ValueError, AttributeError):
        return None


def _join_names(names: Sequence[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def _at_the_word(world: Any, block: Mapping[str, Any], record: Mapping[str, Any]) -> bool:
    place = str(block.get("place") or "").lower()
    if "word" not in place and "mirogoszcz" not in place:
        return False
    exam_time = _minutes(record.get("time"))
    for entry in block.get("pupils", []):
        if exam_time is not None and _minutes(entry.get("time")) == exam_time:
            return False
    return True


def _verdict_of(state: Mapping[str, Any], pupil_id: str) -> str | None:
    return next(
        (item["verdict"] for item in state["person"]["pupil_notebook"]
         if item["pupil_id"] == pupil_id), None)


def _exam_line(state: Mapping[str, Any], world: Any, block: Mapping[str, Any],
               record: Mapping[str, Any], draws: Any) -> str:
    pupil_id = str(record.get("pupil_id"))
    name = pupil_called(world, pupil_id)
    clock = _clock_label(record.get("time") or "")
    he = _he(world, pupil_id)
    passed = record.get("result") == "pass"
    result = "passed" if passed else "failed"
    if _at_the_word(world, block, record):
        if passed:
            seen = f"{he} comes back across the car park with the sheet of paper: passed."
        else:
            wordings = (f"{he} comes back in the passenger seat: failed.",
                        f"{he} comes back on foot: failed.")
            pick = 0
            if draws is not None:
                key = f"exam_fail_line:{pupil_id}:{record.get('date', '')}"
                pick = int(draws.world(key, f"exam fail wording {pupil_id}") * 2) % 2
            seen = wordings[pick]
        line = (f"{clock} {name}: the practical exam. {he} drives the centre's car "
                f"with the examiner. You wait in the car park. {seen}")
    else:
        line = (f"{clock} {name}: the practical exam at the WORD, without you. "
                f"{he} rings afterwards: {result}.")
    verdict = _verdict_of(state, pupil_id)
    if verdict:
        line += f" Your line on {_her(world, pupil_id)} was: {verdict}."
    return line


def _empty_stretch(world: Any, block: Mapping[str, Any],
                   plan: Mapping[str, Any] | None) -> str:
    if plan is not None and day_off(plan):
        return "No lessons today. The car stays where it is."
    start = str(block.get("time") or "")
    end = "19:00"
    if plan is not None:
        later = [str(other.get("time")) for other in plan.get("routine") or []
                 if _minutes(other.get("time")) is not None
                 and _minutes(start) is not None
                 and _minutes(other.get("time")) > _minutes(start)]
        if later:
            end = min(later, key=lambda value: _minutes(value) or 0)
    reason = (_left_reasons(world, block.get("left") or [])
              or "nothing is booked for this stretch")
    return (f"Nobody is in the car from {_clock_label(start)} to "
            f"{_clock_label(end)}: {reason}.")


def _left_reasons(world: Any, left: list[Mapping[str, Any]]) -> str:
    """Why the car is empty: who passed and who cancelled ("" if nobody)."""
    passed = [item for item in left if item.get("why") == "passed"]
    cancelled = [item for item in left if item.get("why") == "cancelled"]
    reasons: list[str] = []
    if passed:
        ids: list[str] = []
        for item in passed:
            if item["pupil_id"] not in ids:
                ids.append(item["pupil_id"])
        names = [pupil_called(world, pupil_id) for pupil_id in ids]
        early = all((_minutes(item.get("exam_time")) or 0) < 12 * 60 for item in passed)
        when = "this morning" if early else "today"
        owner = (_hers(world, ids[0]) if len(ids) == 1 else "their")
        reasons.append(f"{_join_names(names)} passed {when} and {owner} hours "
                       "are off the page")
    if cancelled:
        ids = []
        for item in cancelled:
            if item["pupil_id"] not in ids:
                ids.append(item["pupil_id"])
        reasons.append(
            f"{_join_names([pupil_called(world, pupil_id) for pupil_id in ids])} cancelled")
    return " and ".join(reasons)


def _freed_line(world: Any, freed: Mapping[str, Any],
                plan: Mapping[str, Any] | None) -> str:
    """A stretch the plan dropped (session 8b), told as where lessons stop.

    Not "Nobody is in the car": the routine template asks for a few lines on
    the time when the list says so, and in p0d she then wrote the whole
    afternoon inside the morning block.
    """
    start = _minutes(freed.get("time"))
    reason = _left_reasons(world, freed.get("left") or [])
    later = [other for other in (plan or {}).get("routine") or []
             if start is not None and (_minutes(other.get("time")) or 0) > start]
    if later:
        end = min(later, key=lambda other: _minutes(other.get("time")) or 0)
        head = (f"No lesson from {_clock_label(str(freed.get('time')))} to "
                f"{_clock_label(str(end.get('time')))}")
    else:
        head = "No more lessons today"
    return f"{head}: {reason}." if reason else f"{head}."


def _freed_for_block(plan: Mapping[str, Any] | None,
                     block: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The dropped stretches (``plan["freed"]``) told in ``block``'s slot."""
    if plan is None:
        return []
    blocks = [other for other in plan.get("routine") or []
              if isinstance(other, Mapping) and _minutes(other.get("time")) is not None]
    if not blocks:
        return []
    found: list[Mapping[str, Any]] = []
    for freed in plan.get("freed") or []:
        start = _minutes(freed.get("time"))
        if start is None:
            continue
        before = [other for other in blocks if (_minutes(other.get("time")) or 0) < start]
        owner = (max(before, key=lambda other: _minutes(other.get("time")) or 0)
                 if before else
                 min(blocks, key=lambda other: _minutes(other.get("time")) or 0))
        if owner.get("time") == block.get("time"):
            found.append(freed)
    return found


def pupils(state: Mapping[str, Any], world: Any, block: Mapping[str, Any],
           day: int, *, plan: Mapping[str, Any] | None = None,
           draws: Any = None) -> str:
    rows: list[tuple[str, float, str]] = []
    cards = hour_cards(world, block)
    for index, entry in enumerate(block.get("pupils", [])):
        pupil_id = entry["id"]
        data = world.pupils_by_id.get(pupil_id)
        pupil_state = state["pupils"].get(pupil_id)
        if data is None or pupil_state is None:
            continue
        clock = str(entry.get("time", ""))
        parts = [f"{_clock_label(clock)} {pupil_called(world, pupil_id)}"]
        first = pupil_state["hours"] <= 0
        if first:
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
        verdict = _verdict_of(state, pupil_id)
        if verdict:
            parts.append(f"Your line on {_her(world, pupil_id)}: {verdict}.")
        elif first:
            parts.append(f"No line on {_her(world, pupil_id)} in the notebook yet.")
        line = " ".join(parts)
        if words(line) <= BUDGET["pupils_special"]:
            rows.append((clock, 10.0 - index, line))
            for card in cards.get(pupil_id, []):
                text = fit_items([(1.0, card.get("text", ""))], BUDGET["event"])
                if text:
                    rows.append((clock, 1.0, f"In this hour: {text}"))
    # An exam in this stretch (prompts.md B.1): two wordings, by where the
    # plan has her.
    for record in block.get("exams", []):
        line = _exam_line(state, world, block, record, draws)
        rows.append((str(record.get("time") or ""), 20.0, line))
    # A stretch the plan dropped because nobody is left in it (session 8b):
    # one line in the block before it, or the first block if none is before.
    for freed in _freed_for_block(plan, block):
        rows.append((str(freed.get("time") or ""), 15.0, _freed_line(world, freed, plan)))
    # Python's sort is stable: a pupil's cards stay under the pupil's line.
    rows.sort(key=lambda row: row[0].zfill(5))
    if not rows:
        return _empty_stretch(world, block, plan)
    items = [(score, line) for _, score, line in rows]
    budget = sum(BUDGET["event"] if line.startswith("In this hour:")
                 else BUDGET["pupils_special"] for _, line in items)
    return fit_items(items, budget)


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


SENTENCE_SPLIT_RE = re.compile(r"(?<=[.?!])\s+|(?<=[.?!][\"')\]])\s+")
MARKER_START_RE = re.compile(r"^(NOTES:|WRITE\b|ACTION:|LOOK UP:)")


def _prose_only(text: str) -> str:
    """Her prose without ``NOTES:`` / ``WRITE`` blocks and marker lines."""
    lines = str(text or "").splitlines()
    kept: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if MARKER_START_RE.match(line):
            index += 1
            if line.startswith(("NOTES:", "WRITE")):
                while index < len(lines) and lines[index].strip() \
                        and not MARKER_START_RE.match(lines[index]):
                    index += 1
            continue
        kept.append(line.rstrip())
        index += 1
    cleaned: list[str] = []
    for line in kept:
        if not line.strip() and (not cleaned or not cleaned[-1].strip()):
            continue
        cleaned.append(line)
    return "\n".join(cleaned).strip()


def _cut_sentences(text: str, max_words: int) -> str:
    """Whole sentences from the start, up to ``max_words``; ``" …"`` if cut."""
    text = " ".join(str(text or "").split())
    if words(text) <= max_words:
        return text
    sentences = SENTENCE_SPLIT_RE.split(text)
    kept: list[str] = []
    for sentence in sentences:
        if words(" ".join(kept + [sentence])) > max_words:
            break
        kept.append(sentence)
    if not kept:
        kept = [" ".join(sentences[0].split()[:max_words])]
    return " ".join(kept) + " …"


def _first_words(text: str, count: int) -> str:
    parts = " ".join(str(text or "").split()).split()
    return " ".join(parts[:count]) + (" …" if len(parts) > count else "")


def _beat_label(output: Mapping[str, Any]) -> str:
    if output.get("words"):
        return str(output["words"])
    return BEAT_WORDS.get(output.get("beat", ""), output.get("beat", ""))


def _step_line(output: Mapping[str, Any]) -> str:
    """One free-time step in the harness's words (B.1, form 2)."""
    clock = _clock_label(output.get("time", ""))
    name = str(output.get("name") or "")
    key = str(output.get("key") or "")
    if key == "bed":
        return ""
    head = f"{clock} {name}".strip()
    if key == "computer":
        if output.get("title"):
            what = (f'you looked for "{output.get("lookup", "")}" and read a '
                    f'page headed "{output["title"]}".')
        else:
            what = _first_words(output.get("answer", ""), 30)
    elif key == "notes":
        note = _first_words(output.get("note", ""), 25)
        what = f'you wrote "{note}"' if note else ""
    else:
        what = _first_words(output.get("answer", ""), 30)
    return f"{head}: {what}" if what else f"{head}."


def _form_full(items: list[tuple[str, str, str]], budget: int) -> str:
    """Each earlier beat under its time and label; oldest cut first."""
    blocks = [[f"{clock}, {label}:", text] for clock, label, text in items]

    def render() -> str:
        return "\n".join(f"{head}\n{text}" for head, text in blocks)

    for index in range(len(blocks)):
        if words(render()) <= budget:
            break
        blocks[index][1] = _first_sentence(blocks[index][1])
    while blocks and words(render()) > budget:
        blocks.pop(0)
    return render()


def _first_sentence(text: str) -> str:
    flat = " ".join(str(text or "").split())
    sentences = SENTENCE_SPLIT_RE.split(flat)
    if len(sentences) <= 1 and not flat.endswith(" …"):
        return flat
    return sentences[0] + " …"


def earlier_today(outputs: Iterable[Mapping[str, Any]], *,
                  form: str = "full", journal: bool = False) -> str:
    """Her prose of the day, oldest first (prompts.md B.1, three forms)."""
    if journal:
        form = "journal"
    beats: list[tuple[str, str, str]] = []
    steps: list[str] = []
    for output in outputs:
        if output.get("step"):
            line = _step_line(output)
            if line:
                steps.append(line)
            if form == "full":
                text = _prose_only(output.get("text") or "")
                if text:
                    beats.append((_clock_label(output.get("time", "")),
                                  _beat_label(output), text))
            continue
        text = _prose_only(output.get("text") or "")
        if not text:
            continue
        beats.append((_clock_label(output.get("time", "")),
                      _beat_label(output), text))
    if form == "full":
        return _form_full(beats, BUDGET["earlier_today"])
    tail = ("Since you came in:\n" + "\n".join(steps)) if steps else ""
    if form == "free":
        parts = [(clock, label, _cut_sentences(text, 40))
                 for clock, label, text in beats]
        day = "\n".join(f"{clock}, {label}:\n{text}" for clock, label, text in parts)
        while parts and words(day + "\n" + tail) > BUDGET["earlier_today"]:
            parts.pop(0)
            day = "\n".join(f"{clock}, {label}:\n{text}"
                            for clock, label, text in parts)
        return (day + "\n" + tail).strip()
    # journal: paragraphs of 30 words, the longest beats lose paragraphs first
    paragraphs: list[list[str]] = []
    for _clock, _label, text in beats:
        paras = [_cut_sentences(p, 30) for p in re.split(r"\n\s*\n", text)
                 if p.strip()]
        paragraphs.append(paras)

    def render_journal() -> str:
        day = "\n".join(
            f"{clock}, {label}:\n" + "\n\n".join(paras)
            for (clock, label, _text), paras in zip(beats, paragraphs) if paras)
        return (day + "\n" + tail).strip()

    budget = BUDGET["earlier_today_journal"]
    while words(render_journal()) > budget:
        candidates = [i for i, paras in enumerate(paragraphs) if len(paras) > 1]
        if candidates:
            longest = max(candidates, key=lambda i: (
                sum(words(p) for p in paragraphs[i]), -i))
            paragraphs[longest].pop()
            continue
        live = [i for i, paras in enumerate(paragraphs) if paras]
        if not live:
            break
        paragraphs[live[0]] = []
    return render_journal()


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
        (called(world, other_id).split() or ["They"])[-1]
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
    "block_cards",
    "calendar",
    "called",
    "consequences",
    "conversation",
    "dream",
    "earlier_today",
    "event",
    "files",
    "fit_items",
    "hour_cards",
    "identity",
    "letter",
    "other_memory",
    "other_state",
    "people",
    "places",
    "preoccupations",
    "pronoun",
    "pupil_called",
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
