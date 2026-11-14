"""plan_day: every draw that can be made before the day (contracts 4.1).

No model calls.  The plan is logged before the first call and written to
``forks/<id>/day-NN.plan.json``.
"""

from __future__ import annotations

from datetime import date as date_type
from typing import Any, Mapping

from sim.core import fsutil, run
from sim.world import select
from sim.world.world import Draws

NO_LESSON_CONSTRAINTS = frozenset({"ill", "no_lessons"})


def _active_consequences(state: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    active: list[dict[str, Any]] = []
    for item in state.get("consequences", []):
        if int(item.get("start_day", 0)) > day:
            continue
        end = item.get("end_day")
        if end is not None and int(end) < day:
            continue
        flag = item.get("until_flag")
        if flag is not None and state["person"]["flags"].get(flag):
            continue
        active.append(item)
    return active


def _pupil_entry(state: Mapping[str, Any], world: Any, pupil_id: str,
                 time: str) -> dict[str, Any]:
    data = world.pupils_by_id.get(pupil_id, {})
    return {
        "id": pupil_id,
        "time": time,
        "cues": list(data.get("cues", [])),
        "if_asked": "",
    }


def _block(entries: list[dict[str, Any]], start: str, place: str,
           state: Mapping[str, Any], world: Any, draws: Draws,
           date: str, cancel_p: float, day: int,
           constraints: set[str]) -> dict[str, Any]:
    pupils: list[dict[str, Any]] = []
    cancellations: list[dict[str, Any]] = []
    if "ill" not in constraints and "no_lessons" not in constraints:
        for entry in sorted(entries, key=lambda item: item.get("time", "")):
            pupil_id = entry.get("pupil_id")
            if not pupil_id:
                continue
            pupil_state = state["pupils"].get(pupil_id)
            if pupil_state is None or pupil_state.get("status") != "active":
                continue
            time = entry.get("time", start)
            key = f"cancel:{pupil_id}:{date}:{time}"
            u = draws.world(key, f"cancellation {pupil_id} {date} {time}")
            if u < cancel_p:
                cancellations.append({"pupil_id": pupil_id, "time": time})
                continue
            pupils.append(_pupil_entry(state, world, pupil_id, time))
    return {
        "time": start,
        "place": place,
        "pupils": pupils,
        "cancellations": cancellations,
    }


def _group_place(entries: list[dict[str, Any]], default: str = "Sulmierz") -> str:
    places = {entry.get("place") or default for entry in entries}
    return places.pop() if len(places) == 1 else default


def _lesson_blocks(state: Mapping[str, Any], world: Any, draws: Draws,
                   day: int, date: str, constraints: set[str],
                   cancel_p: float) -> list[dict[str, Any]]:
    entries = list(world.timetable.get(world.weekday(day), []))
    morning = [entry for entry in entries if str(entry.get("time", "")) < "13:00"]
    afternoon = [entry for entry in entries if str(entry.get("time", "")) >= "13:00"]
    blocks = [
        _block(morning, "07:00", _group_place(morning), state, world, draws,
               date, cancel_p, day, constraints),
        _block(afternoon, "13:00", _group_place(afternoon), state, world, draws,
               date, cancel_p, day, constraints),
    ]
    return blocks


def _single_block(state: Mapping[str, Any], world: Any, draws: Draws,
                  day: int, date: str, constraints: set[str],
                  cancel_p: float, weekday_key: str,
                  default_time: str, default_place: str) -> list[dict[str, Any]]:
    entries = list(world.timetable.get(weekday_key, []))
    start = str(entries[0].get("time")) if entries else default_time
    place = _group_place(entries, default_place) if entries else default_place
    return [
        _block(entries, start, place, state, world, draws, date, cancel_p,
               day, constraints)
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
    return {"steps": steps, "from": "home", "places_open": []}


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

    constraints = {item["constraint"] for item in _active_consequences(prev_state, day)}
    config = world.config
    cancel_p = float(config.get("cancel_p",
                                (config.get("cancellations") or {}).get("p_per_lesson", 0.06)))
    draws = Draws(world.root_seed, world.salt(fork_id), log, day)

    if kind in ("holiday", "sunday"):
        routine = _single_block(prev_state, world, draws, day, date, constraints,
                                cancel_p, "Sunday", "09:00", "the garage")
    elif kind == "saturday":
        routine = _single_block(prev_state, world, draws, day, date, constraints,
                                cancel_p, "Saturday", "09:00",
                                "Halina's shopping, then Igiełka")
    else:
        routine = _lesson_blocks(prev_state, world, draws, day, date,
                                 constraints, cancel_p)

    dated: list[dict[str, Any]] = [
        {"id": f"calendar:{day}:{index}", "source": "calendar"}
        for index, _item in enumerate(world.day(day).get("items", []))
    ]
    dated.extend(_money_items(prev_state, day_date))

    diet = str(world.fork(fork_id).get("diet", "S"))
    event = select.select_event(world, prev_state, day, diet, draws, log)
    social = select.select_social(world, prev_state, day, draws, log)
    lookups_per_day = int(config.get("lookups_per_day", 2))
    used_lookups = sum(1 for item in prev_state.get("lookups", [])
                       if int(item.get("day", -1)) == day)
    plan = {
        "date": date,
        "weekday": weekday,
        "kind": kind,
        "weather": world.day(day),
        "dated": dated,
        "routine": routine,
        "variations": [],
        "event": event,
        "social": social,
        "free_time": _free_time_steps(prev_state, world, kind),
        "lookups_left": max(0, lookups_per_day - used_lookups),
        "letter": _letter_plan(prev_state, day),
        "constraints": sorted(constraints),
    }
    if log is not None:
        log.write(day, "plan", 0, "plan", plan)
    if write_plan:
        path = run.day_plan_path(run.fork_dir(world.run_dir, fork_id), day)
        fsutil.write_json_atomic(path, plan)
    return plan


__all__ = ["NO_LESSON_CONSTRAINTS", "plan_day"]
