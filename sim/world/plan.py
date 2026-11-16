"""plan_day: every draw that can be made before the day (contracts 4.1).

No model calls.  The plan is logged before the first call and written to
``forks/<id>/day-NN.plan.json``.  The order of the placement passes is the one
fixed by B4a choice 5:

dated cards, scheduled cards, agenda moves, timetable, bookings, arrivals,
cancellations, consequences, exams, hour-before, routine variations, then the
diet's event and social draws.
"""

from __future__ import annotations

from datetime import date as date_type, timedelta
from typing import Any, Mapping

from sim.core import fsutil, run
from sim.core.ops import StateRecorder
from sim.world import constraints as constraint_table
from sim.world import needs, select
from sim.world.world import Draws

NO_LESSON_CONSTRAINTS = frozenset({"ill", "no_lessons"})

BEFORE_EFFECT: dict[str, float] = {
    "argued": -0.30,
    "driven_by_parent": -0.20,
    "night_shift": -0.25,
    "slept_badly": -0.10,
    "ate_or_not": 0.0,
    "school_or_work": 0.0,
    "talked_or_nobody": 0.0,
}
IF_ASKED: dict[str, str] = {
    "argued": "I had an argument before I came.",
    "driven_by_parent": "My mother drove me here.",
    "night_shift": "I came straight off a night shift.",
    "slept_badly": "I slept badly.",
    "ate_or_not": "I ate before I came.",
    "school_or_work": "I came straight from work.",
    "talked_or_nobody": "I talked to a friend before I came.",
}
# More answers for each key (session 8): the first answer above stays the
# first of the list; a pupil gets one by the keyed draw ``cue:...``.
IF_ASKED_VARIANTS: dict[str, tuple[str, ...]] = {
    "argued": ("We had words at home.",
               "I shouted at my brother at breakfast.",
               "Somebody rang me and we argued."),
    "driven_by_parent": ("My father drove me here.",
                         "My mother dropped me at the gate.",
                         "I got a lift from my parents."),
    "night_shift": ("I have been up all night at the plant.",
                    "I finished at six this morning.",
                    "I did the night and came here."),
    "slept_badly": ("I did not sleep much.",
                    "I was awake until four.",
                    "The neighbours were loud all night."),
    "ate_or_not": ("I had a roll on the way.",
                   "I had nothing since yesterday.",
                   "I had a big breakfast."),
    "school_or_work": ("I came from the shop where I work.",
                       "I finished at the workshop an hour ago.",
                       "I came straight from the office."),
    "talked_or_nobody": ("I was on the phone with my friend.",
                         "I talked to nobody this morning.",
                         "I spoke to my sister before I came."),
}
# ``school_or_work`` for a pupil under 20, and for a pupil whose age is not on
# the sheet.
IF_ASKED_SCHOOL: tuple[str, ...] = (
    "I came straight from school.",
    "I left a lesson at school to be here.",
    "I came from school on the bus.",
    "We had a test at school this morning.",
)
IF_ASKED_NEUTRAL: tuple[str, ...] = (
    "I came straight from the other thing I had on.",
    "I only just got here from the other side of town.",
    "I came straight from where I was before.",
    "I came here from my morning.",
)
BEFORE_CUES: dict[str, tuple[str, ...]] = {
    "argued": ("answers in short sentences",
               "takes both hands off the wheel at the junction",
               "does not look at you when you speak",
               "grips the wheel hard at the lights"),
    "driven_by_parent": ("keeps looking at the gate",
                         "sets the seat back twice",
                         "waves at the car that drove off",
                         "asks whether the car by the gate has gone"),
    "night_shift": ("keeps the window open",
                    "drinks from the bottle between junctions",
                    "yawns at every red light",
                    "rubs the back of the neck at the stops"),
    "slept_badly": ("brakes late", "rubs one eye at the lights",
                    "misses the first mirror check",
                    "lets the car drift toward the kerb"),
    "ate_or_not": ("keeps the engine running at the kerb",
                   "checks the cup holder at every stop",
                   "has a crumb on the sleeve",
                   "asks if there is a bakery on the route"),
    "school_or_work": ("comes in with a bag on the back seat",
                       "leaves the phone in the cup holder",
                       "keeps the jacket on",
                       "looks at the clock on the dashboard twice"),
    "talked_or_nobody": ("talks about someone at the shop",
                         "answers only when asked twice",
                         "stops in the middle of a sentence at the junction",
                         "reads a message at the kerb before touching the key"),
}
PUPIL_BEFORE_KEYS = tuple(BEFORE_EFFECT)


def _active_consequences(state: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    active: list[dict[str, Any]] = []
    for item in state.get("consequences", []):
        if int(item.get("start_day", 0)) > day:
            continue
        end = item.get("end_day")
        if end is not None and int(end) <= day:
            continue
        flag = item.get("until_flag")
        if flag is not None:
            current = state["person"]["flags"].get(flag)
            if "start_flag_value" in item and current != item.get("start_flag_value"):
                continue
            if "start_flag_value" not in item and current:
                continue
        active.append(item)
    return active


def _actions(constraints: set[str]) -> set[str]:
    return {constraint_table.CONSTRAINT_TABLE.get(name, constraint_table.TEXT_ONLY)
            for name in constraints}


def _clock_minutes(value: Any) -> int | None:
    if not isinstance(value, str):
        return None
    parts = value.split(":")
    if len(parts) != 2:
        return None
    try:
        hour, minute = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        return None
    return hour * 60 + minute


def _new_block(time: str, place: str = "") -> dict[str, Any]:
    return {"time": time, "place": place, "pupils": [], "cancellations": [],
            "cards": []}


def _block_for_time(blocks: list[dict[str, Any]], time: Any) -> dict[str, Any] | None:
    wanted = _clock_minutes(time)
    if not blocks:
        return None
    if wanted is None:
        return blocks[0]
    starts = [_clock_minutes(block.get("time", "")) for block in blocks]
    for index, start in enumerate(starts):
        if start is None:
            continue
        end = starts[index + 1] if index + 1 < len(starts) else 23 * 60 + 59
        if end is None:
            end = 23 * 60 + 59
        if start <= wanted < end:
            return blocks[index]
    return min(blocks, key=lambda block: abs(
        (_clock_minutes(block.get("time", "")) or 0) - wanted))


def _ensure_block(plan: dict[str, Any], time: Any) -> dict[str, Any]:
    block = _block_for_time(plan["routine"], time)
    if block is not None:
        return block
    block = _new_block(str(time) if isinstance(time, str) else "17:00")
    plan["routine"].append(block)
    plan["routine"].sort(key=lambda item: item.get("time", ""))
    return block


def _person_for_card(world: Any, card: Mapping[str, Any]) -> str | None:
    for person_id in card.get("people") or []:
        if person_id in world.people:
            return str(person_id)
    return None


def _dated_entry(card: Mapping[str, Any], beat: str, time: Any,
                 scheduled: bool = False) -> dict[str, Any]:
    entry = {"source": "card", "card": card["id"], "beat": beat, "time": time}
    if scheduled:
        entry["scheduled"] = True
    return entry


def _place_card(plan: dict[str, Any], card: Mapping[str, Any], world: Any,
                *, scheduled: bool = False) -> None:
    beat = str(card.get("beat") or "event")
    time = (card.get("window") or {}).get("time")
    if beat == "event" and plan.get("event") is None:
        plan["event"] = card["id"]
        plan["event_card"] = card["id"]
    elif beat == "event":
        # Only one event beat; a second dated event card is still logged as
        # placed, but the first one owns the beat.
        plan.setdefault("other_dated_cards", []).append(card["id"])
    elif beat == "social":
        who = _person_for_card(world, card)
        if who is not None:
            social = plan.get("social")
            if not social:
                person = world.people[who]
                social = {
                    "who": who,
                    "opener": "they speak first",
                    "where": select.person_where(person, "now"),
                    "when": "now",
                    "cards": [],
                    "source": "card",
                }
                plan["social"] = social
            social.setdefault("cards", [])
            if card["id"] not in social["cards"]:
                social["cards"].append(card["id"])
            plan["social_taken"] = True
        else:
            plan.setdefault("unplaced", []).append(card["id"])
    elif beat == "routine":
        plan.setdefault("pending_routine_cards", []).append({
            "card": card["id"], "time": time if time is not None else "07:00"})
    elif beat == "free":
        plan["free_time"].setdefault("cards", [])
        if card["id"] not in plan["free_time"]["cards"]:
            plan["free_time"]["cards"].append(card["id"])
    elif beat == "wake":
        plan.setdefault("wake_cards", [])
        if card["id"] not in plan["wake_cards"]:
            plan["wake_cards"].append(card["id"])
    plan["dated"].append(_dated_entry(card, beat, time, scheduled=scheduled))


def _added_pupils(plan: Mapping[str, Any], world: Any) -> set[str]:
    added: set[str] = set()
    for item in plan.get("dated", []):
        card_id = item.get("card")
        card = world.deck_by_id.get(card_id) if card_id else None
        if not card:
            continue
        for effect in card.get("effects", []):
            body = effect.get("pupil") if isinstance(effect, dict) else None
            if isinstance(body, dict) and body.get("add"):
                added.add(str(body["add"]))
    return added


def _flush_routine_cards(plan: dict[str, Any]) -> None:
    for pending in plan.get("pending_routine_cards", []):
        block = _ensure_block(plan, pending["time"])
        block.setdefault("cards", [])
        if pending["card"] not in block["cards"]:
            block["cards"].append(pending["card"])


def _planned_consequences(plan: Mapping[str, Any], world: Any, day: int
                          ) -> list[dict[str, Any]]:
    """Consequences from a card dated today, before the card's beat runs."""
    records: list[dict[str, Any]] = []
    for item in plan.get("dated", []):
        card_id = item.get("card")
        card = world.deck_by_id.get(card_id) if card_id else None
        if not card:
            continue
        for effect in card.get("effects", []):
            body = effect.get("consequence") if isinstance(effect, dict) else None
            if not isinstance(body, dict):
                continue
            days = body.get("days")
            records.append({
                "card_id": card["id"],
                "start_day": day,
                "end_day": day + int(days) if days is not None else None,
                "until_flag": body.get("until_flag"),
                "constraint": body.get("constraint"),
                "text": body.get("text", ""),
            })
    return records


def _card_social_now(card: Mapping[str, Any], world: Any) -> str | None:
    for effect in card.get("effects", []):
        body = effect.get("social") if isinstance(effect, dict) else None
        if isinstance(body, dict) and body.get("now"):
            who = body.get("who")
            if isinstance(who, str) and who in world.people:
                return who
    return None


def _promote_social_now(plan: dict[str, Any], world: Any) -> None:
    """A placed event/routine/wake card that opens a scene at once (P7)."""
    for item in plan.get("dated", []):
        card_id = item.get("card")
        card = world.deck_by_id.get(card_id) if card_id else None
        if not card or card.get("beat") in ("free", "social"):
            continue
        who = _card_social_now(card, world)
        if who is None:
            continue
        social = plan.get("social")
        if not social:
            person = world.people[who]
            social = {
                "who": who,
                "opener": "they speak first",
                "where": select.person_where(person, "now"),
                "when": "now",
                "cards": [],
                "source": "card",
            }
            plan["social"] = social
        if who == social["who"] and card["id"] not in social["cards"]:
            social["cards"].append(card["id"])
        plan["social_taken"] = True
        return


def _place_dated(plan: dict[str, Any], state: Mapping[str, Any], day: int,
                 world: Any, draws: Draws, log: Any,
                 placed: list[str]) -> None:
    date = world.date(day)
    for card in world.deck:
        if card.get("date") != date:
            continue
        try:
            hold = select.needs_hold(card, state, day, log, world=world,
                                     draws=draws)
        except Exception as exc:  # a load-time validator should prevent this
            if log is not None:
                log.write(day, "plan", 0, "note", {
                    "what": "not_applicable", "card": card.get("id"),
                    "error": str(exc)})
            continue
        if not hold:
            if log is not None:
                log.write(day, "plan", 0, "note", {
                    "what": "not_applicable", "card": card.get("id")})
            continue
        _place_card(plan, card, world)
        placed.append(card["id"])


def _place_scheduled(plan: dict[str, Any], state: Any, day: int, world: Any,
                     draws: Draws, log: Any, placed: list[str]) -> None:
    expired = [item for item in state.get("scheduled", [])
               if int(item.get("day", -1)) < day]
    if expired:
        recorder = StateRecorder(state, log, day=day, beat="plan", step=0)
        for item in expired:
            recorder.remove("/scheduled", item, "dated:scheduled")
    entries = [item for item in state.get("scheduled", [])
               if int(item.get("day", -1)) == day]
    if not entries:
        return
    recorder = StateRecorder(state, log, day=day, beat="plan", step=0)
    for item in entries:
        card_id = item.get("card_id")
        card = world.deck_by_id.get(card_id)
        if card is None or card_id in placed:
            if log is not None:
                log.write(day, "plan", 0, "note", {
                    "what": "not_applicable", "card": card_id,
                    "scheduled": True})
            recorder.remove("/scheduled", item, "dated:scheduled")
            continue
        hold = select.needs_hold(card, state, day, log, world=world, draws=draws)
        if hold:
            _place_card(plan, card, world, scheduled=True)
            placed.append(card_id)
        elif log is not None:
            log.write(day, "plan", 0, "note", {
                "what": "not_applicable", "card": card_id, "scheduled": True})
        recorder.remove("/scheduled", item, "dated:scheduled")


def _agenda_moves(plan: dict[str, Any], day: int, world: Any,
                  entries: list[dict[str, Any]]) -> None:
    date = world.date(day)
    for person_id in sorted(world.people):
        person = world.people[person_id]
        for index, item in enumerate(person.get("agenda", [])):
            if item.get("date") != date:
                continue
            moves = item.get("moves") or []
            if not moves:
                continue
            for move in moves:
                pupil_id = move.get("pupil_id")
                from_time = move.get("from_time")
                to_time = move.get("to_time")
                for entry in entries:
                    if entry.get("pupil_id") == pupil_id and entry.get("time") == from_time:
                        entry["time"] = to_time
                        entry["moved_from"] = from_time
            plan["dated"].append({
                "id": f"agenda:{person_id}:{index}",
                "source": "agenda",
                "who": person_id,
                "what": item.get("what", ""),
                "moves": moves,
            })


def _slot_matches(slot: Mapping[str, Any], weekday: str) -> bool:
    name = str(slot.get("weekday", "")).strip().lower()
    return name in (weekday.lower(), weekday[:3].lower())


def _timetable_entries(state: Mapping[str, Any], world: Any, day: int,
                       kind: str, added_pupils: set[str] | None = None
                       ) -> list[dict[str, Any]]:
    added_pupils = set(added_pupils or ())
    weekday_key = "Sunday" if kind in ("holiday", "sunday") else (
        "Saturday" if kind == "saturday" else world.weekday(day))
    base = [dict(entry) for entry in world.timetable.get(weekday_key, [])]
    # A static pupil's weekly slots come from the timetable; an arrival's are
    # added once the pupil is active, because the timetable predates them.
    seen = {(entry.get("pupil_id"), entry.get("time")) for entry in base}
    for pupil in world.arrival_pupils:
        pupil_state = state.get("pupils", {}).get(pupil["id"])
        pending = pupil["id"] in added_pupils
        if (not pupil_state or pupil_state.get("status") != "active") and not pending:
            continue
        for slot in pupil.get("slots", []):
            if not _slot_matches(slot, world.weekday(day)):
                continue
            key = (pupil["id"], slot.get("time"))
            if key in seen:
                continue
            seen.add(key)
            base.append({"time": slot.get("time"), "pupil_id": pupil["id"],
                         "place": "Sulmierz", "pending_add": pending})
    date = world.date(day)
    for pupil_id in sorted(state.get("pupils", {})):
        pupil_state = state["pupils"][pupil_id]
        if pupil_state.get("status") != "active":
            continue
        data = world.pupil_data(pupil_id)
        for booking in data.get("bookings", []):
            if booking.get("date") != date:
                continue
            key = (pupil_id, booking.get("time"))
            if key in seen:
                continue
            seen.add(key)
            base.append({"time": booking.get("time"), "pupil_id": pupil_id,
                         "place": "Sulmierz", "booking": True})
    for pupil_id in sorted(added_pupils):
        if pupil_id in state.get("pupils", {}):
            continue
        data = world.pupil_data(pupil_id)
        if not data:
            continue
        for booking in data.get("bookings", []):
            if booking.get("date") != date:
                continue
            key = (pupil_id, booking.get("time"))
            if key in seen:
                continue
            seen.add(key)
            base.append({"time": booking.get("time"), "pupil_id": pupil_id,
                         "place": "Sulmierz", "pending_add": True,
                         "booking": True})
        for slot in data.get("slots", []):
            if not _slot_matches(slot, world.weekday(day)):
                continue
            key = (pupil_id, slot.get("time"))
            if key in seen:
                continue
            seen.add(key)
            base.append({"time": slot.get("time"), "pupil_id": pupil_id,
                         "place": "Sulmierz", "pending_add": True})
    return base


def _entry_place(entry: Mapping[str, Any], default: str) -> str:
    return str(entry.get("place") or default)


def _group_place(entries: list[dict[str, Any]], default: str = "Sulmierz") -> str:
    places = {_entry_place(entry, default) for entry in entries}
    return places.pop() if len(places) == 1 else default


def _lesson_entry(state: Mapping[str, Any], world: Any, pupil_id: str,
                  time: str, *, arrival_card: str | None = None) -> dict[str, Any]:
    data = world.pupil_data(pupil_id)
    entry = {
        "id": pupil_id,
        "pupil_id": pupil_id,
        "time": time,
        "cues": list(data.get("cues", [])),
        "if_asked": "",
        "before": None,
        "quality": None,
        "car": None,
    }
    if arrival_card is not None:
        entry["arrival_card"] = arrival_card
    return entry


def _build_block(entries: list[dict[str, Any]], start: str, place: str,
                 state: Mapping[str, Any], world: Any) -> dict[str, Any]:
    block = _new_block(start, place)
    for entry in sorted(entries, key=lambda item: (str(item.get("time", "")),
                                                   str(item.get("pupil_id", "")))):
        pupil_id = entry.get("pupil_id")
        if not pupil_id:
            continue
        state_entry = state.get("pupils", {}).get(pupil_id)
        if (not state_entry or state_entry.get("status") != "active") and not (
                entry.get("arrival_card") or entry.get("pending_add")):
            continue
        block["pupils"].append(_lesson_entry(
            state, world, pupil_id, str(entry.get("time")),
            arrival_card=entry.get("arrival_card")))
        if entry.get("booking"):
            block["pupils"][-1]["booking"] = True
    return block


def _base_blocks(state: Mapping[str, Any], world: Any, day: int, kind: str,
                 entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if kind in ("holiday", "sunday"):
        selected = entries
        start = str(selected[0].get("time")) if selected and selected[0].get("time") else "09:00"
        block = _build_block(selected, start,
                             _group_place(selected, "the garage"), state, world)
        # A day without lessons has no routine beat (session 8).  A card or an
        # exam that needs a block makes one later (``_ensure_block``).
        return [block] if block["pupils"] else []
    if kind == "saturday":
        selected = entries
        start = str(selected[0].get("time")) if selected and selected[0].get("time") else "09:00"
        return [_build_block(
            selected, start, _group_place(selected, "Halina's shopping, then Igiełka"),
            state, world)]
    morning = [entry for entry in entries if str(entry.get("time", "")) < "13:00"]
    afternoon = [entry for entry in entries if str(entry.get("time", "")) >= "13:00"]
    return [
        _build_block(morning, "07:00", _group_place(morning), state, world),
        _build_block(afternoon, "13:00", _group_place(afternoon), state, world),
    ]


def _free_time_steps(state: Mapping[str, Any], world: Any, kind: str) -> dict[str, Any]:
    config = world.config
    free = config.get("free_time") or config.get("free_time_steps") or {}
    base = int(free.get("base", 2))
    per = float(free.get("per_industriousness", 4))
    maximum = int(free.get("maximum", 7))
    bonus = int(free.get("holiday_sunday_bonus", 2))
    industriousness = float(state["person"]["dials"].get("industriousness", 72))
    energy = float(state["person"]["mood"]["energy"])
    steps = round(base + per * industriousness / 100.0 * energy)
    if kind in ("holiday", "sunday"):
        steps += bonus
    steps = max(0, min(maximum, steps))
    return {"steps": steps, "from": "home", "places_open": [], "cards": []}


def _money_items(state: Mapping[str, Any], day_date: date_type) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for entry in state["person"]["money"].get("dated", []):
        if int(entry.get("day_of_month", 0)) != day_date.day:
            continue
        items.append({
            "id": "dated:money",
            "source": "money",
            "day_of_month": int(entry["day_of_month"]),
            "amount": int(entry["amount"]),
            "what": entry.get("what", ""),
        })
    return items


def _letter_plan(state: Mapping[str, Any], day: int) -> dict[str, Any]:
    reply_offered = False
    for record in state.get("letters", []):
        delivered = record.get("delivered_day")
        if delivered is None or record.get("reply_day") is not None:
            continue
        gap = day - int(delivered)
        if 0 <= gap < 7:
            reply_offered = True
            break
    return {"deliver": None, "reply_offered": reply_offered}


def _cancellations(plan: dict[str, Any], blocks: list[dict[str, Any]], world: Any,
                   day: int, date: str, cancel_p: float, draws: Draws) -> None:
    for block in blocks:
        kept: list[dict[str, Any]] = []
        for entry in block.get("pupils", []):
            if entry.get("arrival_card") or entry.get("booking"):
                kept.append(entry)
                continue
            pupil_id = entry["id"]
            time = entry["time"]
            key = f"cancel:{pupil_id}:{date}:{time}"
            u = draws.world(key, f"cancellation {pupil_id} {date} {time}")
            if u < cancel_p:
                line = f"{world.pupil_name(pupil_id)}'s {time} is cancelled."
                record = {"pupil_id": pupil_id, "time": time, "line": line}
                block.setdefault("cancellations", []).append(record)
                block.setdefault("left", []).append({
                    "pupil_id": pupil_id, "time": time, "why": "cancelled"})
                plan["cancellations"].append(record)
            else:
                kept.append(entry)
        block["pupils"] = kept


def _arrivals(plan: dict[str, Any], state: Mapping[str, Any], world: Any, day: int,
              draws: Draws, entries: list[dict[str, Any]],
              blocks: list[dict[str, Any]]) -> None:
    config = world.config.get("arrivals") or {}
    p = float(config.get("p", config.get("p_per_week_per_free_slot", 0.5)))
    date = world.date(day)
    for card in world.deck:
        card_id = card.get("id")
        if not isinstance(card_id, str) or not card_id.startswith("r_arrival_"):
            continue
        window = card.get("window") or {}
        if int(window.get("from_day", -1)) != day or int(window.get("to_day", -1)) != day:
            continue
        add = next(
            (effect["pupil"].get("add") for effect in card.get("effects", [])
             if "pupil" in effect and effect["pupil"].get("add")), None)
        if not add:
            continue
        time = window.get("time")
        if not isinstance(time, str):
            continue
        if not select.needs_hold(card, state, day, None, world=world, draws=draws):
            continue
        occupied = any(entry.get("pupil_id") and entry.get("time") == time
                       for entry in entries)
        if occupied:
            continue
        u = draws.world(f"arrival:{card_id}", f"arrival {card_id}")
        if u >= p:
            continue
        block = _block_for_time(blocks, time)
        if block is None:
            block = _ensure_block(plan, time)
            blocks[:] = plan["routine"]
        pupil_data = world.pupil_data(add)
        if not pupil_data:
            continue
        block["pupils"].append(_lesson_entry(
            state, world, add, time, arrival_card=card_id))
        block["pupils"].sort(key=lambda item: (item.get("time", ""),
                                                item.get("id", "")))
        plan["arrivals"].append({"card": card_id, "pupil": add, "time": time})
        entries.append({"pupil_id": add, "time": time, "arrival_card": card_id})


def _apply_consequences(plan: dict[str, Any], state: Mapping[str, Any],
                        world: Any, day: int, kind: str,
                        active: list[dict[str, Any]]) -> None:
    actions = _actions({item["constraint"] for item in active})
    if constraint_table.NO_LESSONS in actions or constraint_table.NO_CAR in actions:
        plan["routine"] = []
    if constraint_table.NO_RIO in actions:
        for block in plan["routine"]:
            block["car"] = "i20"
        plan["patryk_line"] = (
            "Patryk has the i20 at the yard and takes it after the second hour.")
    if constraint_table.NO_GARAGE in actions:
        plan["suppressed_offers"] = sorted(set(
            [*plan.get("suppressed_offers", []), "project"]))
    if constraint_table.NO_PHONE in actions:
        plan["suppressed_offers"] = sorted(set(
            [*plan.get("suppressed_offers", []), "phone"]))
    if constraint_table.NO_CAR in actions:
        plan["free_time"]["places_open"] = []
        plan["suppressed_offers"] = sorted(set(
            [*plan.get("suppressed_offers", []), "go"]))
    if constraint_table.EXTRA_LESSONS in actions and kind == "lesson_day":
        for consequence in active:
            if constraint_table.CONSTRAINT_TABLE.get(
                    consequence.get("constraint")) != constraint_table.EXTRA_LESSONS:
                continue
            card = world.deck_by_id.get(consequence.get("card_id"), {})
            people = [person for person in card.get("people", [])
                      if person in world.pupils_by_id]
            if not people:
                continue
            pupil_id = people[0]
            if pupil_id not in state["pupils"] or state["pupils"][pupil_id].get(
                    "status") != "active":
                continue
            block = _new_block("17:00", world.pupil_data(pupil_id).get(
                "place", "Sulmierz"))
            block["pupils"].append(_lesson_entry(state, world, pupil_id, "17:00"))
            block["extra_lessons"] = True
            plan["routine"].append(block)
            plan["routine"].sort(key=lambda item: item.get("time", ""))
            break


def _sets_passed(card: Mapping[str, Any], pupil_id: str) -> bool:
    effects: list[dict[str, Any]] = list(card.get("effects") or [])
    for option in card.get("options") or []:
        effects.extend(option.get("effects") or [])
    for effect in effects:
        body = effect.get("pupil") if isinstance(effect, dict) else None
        if isinstance(body, dict) and body.get("id") == pupil_id \
                and body.get("status") == "passed":
            return True
    return False


def _exam_pass_p(world: Any, key: str) -> float:
    try:
        return needs.draw_p(world, key)
    except needs.NeedsError:
        return float(world.config.get("exam_pass_p", 1 / 3))


def _log_override(log: Any, day: int, key: str, u: float, value: str,
                  beat: str = "plan", step: int = 0) -> None:
    if log is None:
        return
    log.write(day, beat, step, "draw", {
        "scope": "world", "key": key, "u": u,
        "used_for": "override", "forced": value,
    })


def _exams(plan: dict[str, Any], state: Mapping[str, Any], world: Any, day: int,
           draws: Draws, log: Any, placed: list[str]) -> None:
    date = world.date(day)
    for pupil_id in sorted(state.get("pupils", {})):
        pupil_state = state["pupils"][pupil_id]
        if pupil_state.get("status") != "active":
            continue
        exam_index = next(
            (index for index, exam in enumerate(pupil_state.get("exams", []))
             if exam.get("date") == date and exam.get("result") is None), None)
        if exam_index is None:
            continue
        exam = pupil_state["exams"][exam_index]
        key = f"exam:{pupil_id}:{date}"
        p = _exam_pass_p(world, key)
        u = draws.world(key, f"exam result {pupil_id} {date}")
        result = "pass" if u < p else "fail"
        forced = False
        for card_id in placed:
            card = world.deck_by_id.get(card_id)
            if card is not None and _sets_passed(card, pupil_id):
                forced = True
                break
        if forced:
            result = "pass"
            _log_override(log, day, key, u, "pass")
        record = {
            "pupil_id": pupil_id,
            "date": date,
            "time": exam.get("time"),
            "result": result,
            "forced": forced,
            "exam_index": exam_index,
        }
        plan["exams"].append(record)
        if result == "pass":
            # A pass after the exam frees that pupil's later slots today.
            exam_time = _clock_minutes(exam.get("time")) or 0
            for block in plan["routine"]:
                kept: list[dict[str, Any]] = []
                for entry in block.get("pupils", []):
                    if (entry.get("id") == pupil_id
                            and (_clock_minutes(entry.get("time")) or 0) >= exam_time):
                        block.setdefault("left", []).append({
                            "pupil_id": pupil_id, "time": entry.get("time"),
                            "why": "passed", "exam_time": exam.get("time")})
                    else:
                        kept.append(entry)
                block["pupils"] = kept
        block = _block_for_time(plan["routine"], exam.get("time"))
        if block is None:
            block = _ensure_block(plan, exam.get("time") or "12:00")
        block.setdefault("exams", []).append(record)


def _drop_empty_blocks(plan: dict[str, Any]) -> None:
    """A routine block left with no pupil, no exam and no card gets no beat.

    Session 8b: given an empty stretch, her model told the morning again with
    other facts (p0c, day 2, 13:00).  The block's ``left`` records move to
    ``plan["freed"]``; the pupils slot of a kept block says the stretch is
    empty and why (``slots.pupils``).  A block that holds a card stays, and
    so does the only block of the day, so nothing is lost silently.
    """
    blocks = plan.get("routine") or []
    empty = [block for block in blocks
             if not block.get("pupils") and not block.get("exams")
             and not block.get("cards")]
    kept = [block for block in blocks if not any(block is item for item in empty)]
    if not empty or not kept:
        return
    plan["routine"] = kept
    for block in empty:
        plan.setdefault("freed", []).append({
            "time": block.get("time"),
            "place": block.get("place", ""),
            "left": [dict(item) for item in block.get("left") or []],
            "cancellations": [dict(item) for item in block.get("cancellations") or []],
        })


def _pick_answer(before: str, age: Any, u: float) -> str:
    """The pupil's answer to "the hour before", by the keyed draw ``u``."""
    if before == "school_or_work":
        if isinstance(age, int) and not isinstance(age, bool):
            if age < 20:
                answers = list(IF_ASKED_SCHOOL)
            else:
                answers = [IF_ASKED[before], *IF_ASKED_VARIANTS[before]]
        else:
            answers = list(IF_ASKED_NEUTRAL)
    else:
        answers = [IF_ASKED[before], *IF_ASKED_VARIANTS[before]]
    # The cue index uses the whole of ``u``; its fraction picks the answer.
    fraction = (u * 7.0) % 1.0
    return answers[int(fraction * len(answers)) % len(answers)]


def _before_and_quality(plan: dict[str, Any], state: Mapping[str, Any], world: Any,
                        day: int, date: str, draws: Draws, log: Any) -> None:
    config = world.config
    defaults = (config.get("pupils") or {}).get("before_default") or {}
    for block in plan["routine"]:
        for entry in block.get("pupils", []):
            pupil_id = entry["id"]
            time = str(entry.get("time", ""))
            data = world.pupil_data(pupil_id)
            weights = data.get("before") or defaults
            weights = {key: float(weights.get(key, 0.0)) for key in PUPIL_BEFORE_KEYS}
            total = sum(weights.values())
            if total <= 0:
                weights = {key: 1.0 for key in PUPIL_BEFORE_KEYS}
                total = float(len(weights))
            weights = {key: value / total for key, value in weights.items()}
            key = f"before:{pupil_id}:{date}:{time}"
            u = draws.world(key, f"hour before {pupil_id} {date} {time}")
            before = draws.choose(weights, u)
            if pupil_id == "sebastian" and date == "2026-11-16" and time == "17:00":
                before = "night_shift"
                _log_override(log, day, key, u, "night_shift")
            quality_key = f"quality:{pupil_id}:{date}:{time}"
            noise = (draws.world(
                quality_key, f"quality {pupil_id} {date} {time}") * 2.0 - 1.0) * 0.1
            skill = float(data.get("skill", 0.5))
            quality = round(skill + BEFORE_EFFECT[before] + noise, 4)
            entry["before"] = before
            entry["quality"] = quality
            # Which cues and which answer: one new keyed draw per lesson, so
            # two pupils with the same hour-before do not read alike.
            cue_u = draws.world(f"cue:{pupil_id}:{date}:{time}",
                                f"cue pick {pupil_id} {date} {time}")
            entry["if_asked"] = _pick_answer(before, data.get("age"), cue_u)
            static_cues = [cue for cue in data.get("cues", []) if cue]
            pool = [cue for cue in BEFORE_CUES[before] if cue not in static_cues]
            start = int(cue_u * len(pool)) % len(pool)
            generated = [pool[(start + offset) % len(pool)]
                         for offset in range(min(2, len(pool)))]
            combined = static_cues + generated
            entry["cues"] = combined[:2 if quality < 0.3 else 1]


def _place_variations(plan: dict[str, Any], state: Mapping[str, Any], world: Any,
                      day: int, kind: str, draws: Draws, log: Any) -> None:
    if kind != "lesson_day" or not plan["routine"]:
        return
    orderliness = float(state["person"]["dials"].get("orderliness", 80))
    mean = 0.4 + 4.0 * (1.0 - orderliness / 100.0)
    base = int(mean)
    frac = mean - base
    u = draws.world(f"variations:{day}:n", "routine variation count")
    count = base + (1 if u < frac else 0)
    if count <= 0:
        return
    eligible = [
        card for card in world.deck
        if card.get("kind") == "R" and card.get("beat") == "routine"
        and card.get("date") is None
        and not str(card.get("id", "")).startswith("r_arrival_")
        and select.card_eligible(card, state, day, log, world=world, draws=draws)
    ]
    chosen: list[str] = []
    for index in range(count):
        weights = {
            card["id"]: select._weight(card, world, state, day)
            for card in eligible if card["id"] not in chosen
        }
        weights = {key: value for key, value in weights.items() if value > 0}
        if not weights:
            break
        u = draws.world(f"variations:{day}:{index}", "routine variation")
        card_id = draws.choose(weights, u)
        chosen.append(card_id)
        card = world.deck_by_id[card_id]
        block = _block_for_time(plan["routine"], (card.get("window") or {}).get("time"))
        if block is None:
            block = plan["routine"][0]
        block.setdefault("cards", [])
        if card_id not in block["cards"]:
            block["cards"].append(card_id)
        plan["variations"].append(card_id)


def _event_and_social(plan: dict[str, Any], state: Mapping[str, Any], world: Any,
                      day: int, diet: str, draws: Draws, log: Any) -> None:
    if plan.get("event_card") is None:
        meta: dict[str, Any] = {}
        selected = select.select_event(world, state, day, diet, draws, log, meta=meta)
        plan["event_drawn"] = bool(meta.get("ran"))
        plan["event_kind"] = meta.get("kind")
        if selected:
            plan["event_choice"] = selected
            card = world.deck_by_id[selected]
            beat = card.get("beat")
            if beat == "event":
                plan["event"] = selected
            elif beat == "wake":
                plan.setdefault("wake_cards", []).append(selected)
            elif beat == "free":
                plan["free_time"]["cards"].append(selected)
            social_who = _card_social_now(card, world)
            if social_who and not plan.get("social"):
                person = world.people[social_who]
                plan["social"] = {
                    "who": social_who,
                    "opener": "they speak first",
                    "where": select.person_where(person, "now"),
                    "when": "now",
                    "cards": [selected],
                    "source": "card",
                }
                plan["social_taken"] = True
    else:
        plan["event_drawn"] = False
        plan["event_kind"] = None

    if plan.get("social_taken"):
        return
    social = select.select_social(world, state, day, draws, log,
                                  lesson_day=any(block.get("pupils")
                                                 for block in plan.get("routine", [])))
    if not social:
        return
    card_id = select.select_social_card(world, state, day, social["who"], draws, log)
    if card_id:
        social.setdefault("cards", []).append(card_id)
    plan["social"] = social


def plan_day(prev_state: Mapping[str, Any], day: int, world: Any,
             log: Any = None, *, write_plan: bool = True) -> dict[str, Any]:
    if day < 1:
        raise ValueError("day must be at least 1")
    fork_id = str(prev_state.get("fork_id", "S"))
    weekday = world.weekday(day)
    date = world.date(day)
    day_date = date_type.fromisoformat(date)
    if day == 1:
        kind = "holiday"
    elif weekday == "Saturday":
        kind = "saturday"
    elif weekday == "Sunday":
        kind = "sunday"
    else:
        kind = "lesson_day"

    active = _active_consequences(prev_state, day)
    constraints = {item["constraint"] for item in active}
    config = world.config
    cancel_p = float(config.get("cancel_p",
                                (config.get("cancellations") or {}).get("p_per_lesson", 0.06)))
    draws = Draws(world.root_seed, world.salt(fork_id), log, day)

    plan: dict[str, Any] = {
        "date": date,
        "weekday": weekday,
        "kind": kind,
        "weather": world.day(day),
        "dated": [
            {"id": f"calendar:{day}:{index}", "source": "calendar"}
            for index, _item in enumerate(world.day(day).get("items", []))
        ],
        "routine": [],
        "variations": [],
        "event": None,
        "social": None,
        "free_time": _free_time_steps(prev_state, world, kind),
        "lookups_left": 0,
        "letter": _letter_plan(prev_state, day),
        "constraints": sorted(constraints),
        "cancellations": [],
        "freed": [],
        "arrivals": [],
        "exams": [],
        "wake_cards": [],
        "event_drawn": False,
        "event_kind": None,
        "suppressed_offers": [],
    }
    plan["dated"].extend(_money_items(prev_state, day_date))

    placed: list[str] = []
    _place_dated(plan, prev_state, day, world, draws, log, placed)
    _place_scheduled(plan, prev_state, day, world, draws, log, placed)
    _promote_social_now(plan, world)

    entries = _timetable_entries(prev_state, world, day, kind,
                                 _added_pupils(plan, world))
    _agenda_moves(plan, day, world, entries)
    plan["routine"] = _base_blocks(prev_state, world, day, kind, entries)
    _flush_routine_cards(plan)

    _arrivals(plan, prev_state, world, day, draws, entries, plan["routine"])
    _cancellations(plan, plan["routine"], world, day, date, cancel_p, draws)
    planned = _planned_consequences(plan, world, day)
    for record in planned:
        if record.get("constraint"):
            constraints.add(str(record["constraint"]))
    _apply_consequences(plan, prev_state, world, day, kind, [*active, *planned])
    _exams(plan, prev_state, world, day, draws, log, placed)
    _drop_empty_blocks(plan)
    _before_and_quality(plan, prev_state, world, day, date, draws, log)
    _place_variations(plan, prev_state, world, day, kind, draws, log)

    lookups_per_day = int(config.get("lookups_per_day", 2))
    used_lookups = sum(1 for item in prev_state.get("lookups", [])
                       if int(item.get("day", -1)) == day)
    plan["lookups_left"] = max(0, lookups_per_day - used_lookups)
    plan["constraints"] = sorted(constraints)

    diet = str(world.fork(fork_id).get("diet", "S"))
    _event_and_social(plan, prev_state, world, day, diet, draws, log)

    if log is not None:
        log.write(day, "plan", 0, "plan", plan)
    if write_plan:
        path = run.day_plan_path(run.fork_dir(world.run_dir, fork_id), day)
        fsutil.write_json_atomic(path, plan)
    return plan


__all__ = [
    "BEFORE_CUES", "BEFORE_EFFECT", "IF_ASKED", "IF_ASKED_NEUTRAL",
    "IF_ASKED_SCHOOL", "IF_ASKED_VARIANTS", "NO_LESSON_CONSTRAINTS",
    "PUPIL_BEFORE_KEYS", "plan_day",
]
