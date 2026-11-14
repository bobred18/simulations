"""The body at night (contracts 5, step 7).

``compute_body`` is pure: it reads the state, the config and the life draws and
returns the night's numbers.  ``apply_body`` writes them as one set of
``formula:body_night`` ops.  Tonight's sleep is computed before the dream
degrades (step 5) and applied here (step 7).
"""

from __future__ import annotations

from datetime import date as date_type, timedelta
from typing import Any, Mapping, Sequence

from sim.core.ops import StateRecorder
from sim.night import decay


def marek_home_tonight(world: Any, state: Any, day: int) -> bool:
    """Whether Marek is home for the night from ``day`` to ``day + 1``.

    The rule is people.md 3.1.  A shift week is keyed by its Monday in
    ``availability.weeks`` and is ``nights``, ``mornings``, ``afternoons`` or
    ``nights_monday_then_mornings``.  He is away only when the shift covering
    the night is nights: in a ``nights`` week the worked nights are Sunday to
    Thursday, counted by the week of the morning after (so the night of Sunday
    8 November belongs to the nights week starting Monday 9 November).  In a
    ``nights_monday_then_mornings`` week only Monday's night is worked.  A
    night whose evening date is in ``shut`` is at home (11 November 2026).
    Weeks, mornings and afternoons are home every night.  Without the Marek
    file (or with no usable availability map) the function cannot show him
    home, so it returns False.

    ``state`` is part of the night's formula signature and is not read here.
    """
    people = getattr(world, "people", None) or {}
    marek = people.get("marek") if isinstance(people, Mapping) else None
    if not isinstance(marek, Mapping):
        return False
    availability = marek.get("availability")
    if not isinstance(availability, Mapping):
        return False
    weeks = availability.get("weeks")
    if not isinstance(weeks, Mapping) or not weeks:
        return False

    night = date_type.fromisoformat(str(world.date(day)))
    morning = night + timedelta(days=1)
    week_start = morning - timedelta(days=morning.weekday())
    shift = weeks.get(week_start.isoformat())
    if shift not in ("nights", "nights_monday_then_mornings"):
        return True

    shut = availability.get("shut") or []
    if isinstance(shut, (list, tuple, set, frozenset)):
        if night.isoformat() in {str(item) for item in shut}:
            return True

    if shift == "nights":
        # Sunday to Thursday nights: the morning after is Monday to Friday.
        return morning.weekday() > 4
    # The last night shift of this week: Monday's night only.
    return night != week_start


def compute_body(state: Any, day: int, world: Any, draws: Any,
                 config: Mapping[str, Any],
                 fragments_today: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    night = decay.night_section(config)
    sleep_spec = config.get("sleep") or {}
    base_hours = float(sleep_spec.get("hours", 7.0))
    short_hours = float(sleep_spec.get("hours_when_woken_at_4", 6.0))
    p_woken = float(sleep_spec.get("p_woken_at_4", 5.0 / 7.0))
    window_hours = float(sleep_spec.get("window_open_hours", -1.0))
    hard_hours = float(sleep_spec.get("hard_day_hours", -0.5))

    window_open = False
    if marek_home_tonight(world, state, day):
        u = draws.life(f"window:{day}", "window open", beat="night", step=7)
        window_open = u < float(config.get("window_open_p", 0.3))
    else:
        window_open = False

    woken = draws.life(f"sleep:{day}:woken_at_4", "woken at 4",
                       beat="night", step=7)
    if woken < p_woken:
        sleep_hours = short_hours
        woke_at = "04:00"
    else:
        sleep_hours = base_hours
        woke_at = "05:00"
    if window_open:
        sleep_hours += window_hours
    hard_day = any(int(fragment.get("salience", 0)) >= 5
                   for fragment in fragments_today)
    if not hard_day:
        hard_day = any(
            float(relationship.get("hidden_tension", 0.0)) >= 0.4
            for relationship in state["person"].get("relationships", {}).values()
        )
    if hard_day:
        sleep_hours += hard_hours

    hours_driven = float(state["person"]["body"].get("hours_driven", 0.0))
    back = 3 if hours_driven >= float(night.get("back_threshold_hours", 8)) else 1
    energy_spec = decay.section(config, "energy")
    energy = (
        float(energy_spec.get("sleep_coefficient", 0.85)) * sleep_hours
        / float(energy_spec.get("sleep_divisor", 8))
        - float(energy_spec.get("back_coefficient", 0.03)) * back
    )
    energy = max(float(energy_spec.get("minimum", 0.1)),
                 min(float(energy_spec.get("maximum", 1.0)), energy))
    return {
        "sleep_hours": round(sleep_hours, 4),
        "woke_at": woke_at,
        "back": back,
        "energy": round(energy, 4),
        "window_open": window_open,
    }


def apply_body(state: Any, day: int, log: Any, body: Mapping[str, Any]) -> None:
    recorder = StateRecorder(state, log, day=day, beat="night", step=7)
    recorder.set_if_changed("/person/body/sleep_hours",
                            body["sleep_hours"], "formula:body_night")
    recorder.set_if_changed("/person/body/woke_at", body["woke_at"],
                            "formula:body_night")
    recorder.set_if_changed("/person/body/back", body["back"],
                            "formula:body_night")
    recorder.set_if_changed("/person/mood/energy", body["energy"],
                            "formula:body_night")
    recorder.set_if_changed("/next_morning/sleep_hours",
                            body["sleep_hours"], "formula:body_night")
    recorder.set_if_changed("/next_morning/woke_at", body["woke_at"],
                            "formula:body_night")
    recorder.set_if_changed("/next_morning/back", body["back"],
                            "formula:body_night")
    recorder.set_if_changed("/person/flags/window_open", body["window_open"],
                            "formula:body_night")


__all__ = ["apply_body", "compute_body", "marek_home_tonight"]
