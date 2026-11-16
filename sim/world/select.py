"""Event selection (7.3) and the social cast (7.8)."""

from __future__ import annotations

from datetime import date as date_type, timedelta
from typing import Any, Mapping

from sim.core import run
from sim.world import needs

KIND_TO_CARD = {"personal": "P", "social": "S", "world": "W"}
EVENT_BEATS = frozenset({"event", "wake", "free"})
_HOME_WORDS = ("house", "flat", "home", "block")


def person_where(person: Mapping[str, Any], when: str = "now") -> str:
    """Where a main person is met.  ``where`` may join places with "; ".

    An evening talk is at the person's home (the part that names a house, a
    flat or a block); at any other time it is the first place.
    """
    text = str(person.get("where") or person.get("role") or "the street")
    parts = [part.strip() for part in text.split(";") if part.strip()]
    if len(parts) <= 1:
        return parts[0] if parts else "the street"
    if "evening" in str(when).lower() or "night" in str(when).lower():
        for part in parts[1:]:
            if any(word in part.lower() for word in _HOME_WORDS):
                return part
    return parts[0]


def _weekday(day: int) -> str:
    return (date_type.fromisoformat(run.DAY1) + timedelta(days=day - 1)).strftime("%A")


def _log_note(log: Any, day: int, payload: dict[str, Any], beat: str = "plan") -> None:
    if log is not None:
        log.write(day, beat, 0, "note", payload)


def needs_hold(card: Mapping[str, Any], state: Mapping[str, Any], day: int,
               log: Any = None, beat: str = "plan", step: int = 0, *,
               world: Any = None, draws: Any = None) -> bool:
    """Every predicate parses and holds; B4 replaces B2's two dict forms."""
    if world is None:
        raise ValueError("needs_hold needs the frozen world")
    ctx = needs.NeedsContext(state=state, day=day, world=world, draws=draws,
                             log=log, beat=beat, step=step)
    for predicate in card.get("needs") or []:
        try:
            parsed = needs.parse(predicate, world)
        except needs.NeedsError:
            if log is not None:
                log.write(day, beat, step, "note", {
                    "bad_needs": predicate,
                    "card": card.get("id"),
                })
            return False
        if not needs.holds(parsed, ctx):
            return False
    return True


def window_holds(card: Mapping[str, Any], day: int) -> bool:
    window = card.get("window") or {}
    if not window:
        return True
    if "from_day" in window and day < int(window["from_day"]):
        return False
    if "to_day" in window and day > int(window["to_day"]):
        return False
    weekdays = window.get("weekdays") or []
    if weekdays:
        today = _weekday(day)
        names = {str(item).lower() for item in weekdays}
        if today.lower() not in names and today[:3].lower() not in names:
            return False
    return True


def card_eligible(card: Mapping[str, Any], state: Mapping[str, Any], day: int,
                  log: Any = None, *, world: Any = None, draws: Any = None,
                  beat: str = "plan", step: int = 0) -> bool:
    if not window_holds(card, day):
        return False
    use = state.get("deck_use", {}).get(card["id"], {})
    max_uses = card.get("max_uses")
    if max_uses is not None and int(use.get("uses", 0)) >= int(max_uses):
        return False
    cooldown = int(card.get("cooldown_days", 0) or 0)
    if cooldown > 0 and "last_day" in use and day - int(use["last_day"]) < cooldown:
        return False
    return needs_hold(card, state, day, log, beat=beat, step=step,
                      world=world, draws=draws)


def _weight(card: Mapping[str, Any], world: Any, state: Mapping[str, Any],
            day: int) -> float:
    """card.weight, halved for each recent card that shares a tag (7.3)."""
    tags = {str(tag) for tag in (card.get("tags") or [])}
    same = 0
    if tags:
        recent: set[str] = set()
        for card_id, use in state.get("deck_use", {}).items():
            last = use.get("last_day")
            if last is None:
                continue
            gap = day - int(last)
            if 0 <= gap <= 7:
                recent.add(card_id)
        for card_id in recent:
            shown = world.deck_by_id.get(card_id)
            if shown is None:
                continue
            shown_tags = {str(tag) for tag in (shown.get("tags") or [])}
            if tags & shown_tags:
                same += 1
    return float(card.get("weight", 0) or 0) * (0.5 ** same)


def _event_playable(card: Mapping[str, Any], world: Any, day: int) -> bool:
    """Pack section 6: a card the day cannot play is not in the pool.

    An event card whose first place is shut the whole weekday (a shop on
    Sunday) is left out.  The clock and the weather do not count: the event
    beat's 16:40 is nominal, and a card at the church is the board outside,
    not a mass.  ``availability.social`` is the evening talk's rule, not the
    cards': a card with Weronika is a call, one with Bogusia a bag on the door
    (session 8 review).
    """
    if card.get("beat") != "event":
        return True
    places = card.get("places") or []
    entry = (getattr(world, "index", {}) or {}).get(places[0]) if places else None
    if not isinstance(entry, Mapping) or not isinstance(entry.get("go"), Mapping):
        return True
    hours = entry["go"].get("hours")
    if hours == "always" or not isinstance(hours, Mapping):
        return True
    # Day 1 is the holiday (``plan.plan_day``): shops keep Sunday hours.
    key = "sun" if day == 1 else str(world.weekday(day)).lower()[:3]
    return bool(hours.get(key))


def select_event(world: Any, state: Mapping[str, Any], day: int, diet: str,
                 draws: Any, log: Any = None,
                 meta: dict[str, Any] | None = None) -> str | None:
    """The three 7.3 draw lines; returns the event card id or None.

    A picked card keeps its own beat (event, wake or free); floating social
    cards are left to the social beat.  ``meta`` receives the first kind drawn
    and whether the event draw ran, for the plan and the diet test.
    """
    if meta is not None:
        meta.clear()
        meta.update({"ran": False, "kind": None, "card": None})
    if not world.deck:
        return None
    config = world.config
    p_event = float(config.get("P_EVENT", {}).get(diet, 0.6))
    u_is = draws.life(f"events:{day}:is", "event is", beat="plan", step=0)
    if u_is >= p_event:
        return None
    if meta is not None:
        meta["ran"] = True
    kind_weights = dict(config.get("KIND_WEIGHTS", {}).get(diet, {}))
    if not kind_weights:
        return None
    u_kind = draws.life(f"events:{day}:kind", "event kind", beat="plan", step=0)
    first_kind = draws.choose(kind_weights, u_kind)
    if meta is not None:
        meta["kind"] = first_kind
    order = [first_kind] + [
        kind for kind in config.get("KIND_ORDER", ["personal", "social", "world"])
        if kind != first_kind
    ]
    u_card = draws.life(f"events:{day}:card", "event card", beat="plan", step=0)
    for kind in order:
        wanted = KIND_TO_CARD.get(kind)
        if wanted is None:
            continue
        eligible = [
            card for card in world.deck
            if card.get("kind") == wanted and card.get("beat") in EVENT_BEATS
            and card.get("date") is None
            and card_eligible(card, state, day, log, world=world, draws=draws)
            and _event_playable(card, world, day)
        ]
        if not eligible:
            _log_note(log, day, {"no_eligible_event_kind": kind})
            continue
        weights = {card["id"]: _weight(card, world, state, day) for card in eligible}
        weights = {key: value for key, value in weights.items() if value > 0}
        if not weights:
            _log_note(log, day, {"no_weighted_event_kind": kind})
            continue
        picked = draws.choose(weights, u_card)
        if meta is not None:
            meta["card"] = picked
        return picked
    return None


def select_social_card(world: Any, state: Mapping[str, Any], day: int,
                       who: str, draws: Any, log: Any = None) -> str | None:
    """A floating social card that opens the daily scene with ``who`` (7.3)."""
    eligible = [
        card for card in world.deck
        if card.get("beat") == "social" and card.get("date") is None
        and who in (card.get("people") or [])
        and card_eligible(card, state, day, log, world=world, draws=draws,
                          beat="social")
    ]
    if not eligible:
        return None
    u = draws.life(f"social:{day}:card", "social card", beat="social", step=0)
    if u >= 0.5:
        return None
    weights = {card["id"]: _weight(card, world, state, day) for card in eligible}
    weights = {key: value for key, value in weights.items() if value > 0}
    if not weights:
        return None
    return draws.choose(weights, u)


def _week_shift(availability: Mapping[str, Any], date: str) -> str | None:
    """The shift of the week holding ``date`` (weeks are keyed by Monday)."""
    weeks = availability.get("weeks")
    if not isinstance(weeks, Mapping):
        return None
    shift = None
    for monday in sorted(weeks):
        if monday <= date:
            shift = weeks[monday]
    return shift


def _social_rule(rule: Any, availability: Mapping[str, Any], day: int,
                 world: Any, lesson_day: bool | None) -> bool:
    """people.md 3: the planner's reading of ``availability.social``."""
    weekday = world.weekday(day)
    if isinstance(rule, list):
        names = {str(item).lower() for item in rule}
        return weekday.lower() in names or weekday[:3].lower() in names
    if rule == "every_day":
        return True
    if rule == "none":
        return False
    if rule == "lesson_days":
        if lesson_day is not None:
            return lesson_day
        return weekday not in ("Saturday", "Sunday")
    if rule == "shift":
        if weekday in ("Saturday", "Sunday"):
            return True
        return _week_shift(availability, world.date(day)) != "afternoons"
    return False


def _available(person: Mapping[str, Any], day: int, world: Any,
               lesson_day: bool | None = None) -> bool:
    availability = person.get("availability") or {}
    weekday = world.weekday(day)
    short = weekday[:3]
    if isinstance(availability, dict) and "social" in availability:
        return _social_rule(availability["social"], availability, day, world,
                            lesson_day)
    if isinstance(availability, dict):
        if not availability:
            return False
        for key in ("every_day", "daily", "always"):
            if availability.get(key):
                return True
        for key, value in availability.items():
            if str(key).lower() in (weekday.lower(), short.lower()) and value:
                return True
        for key in ("weekdays", "days"):
            values = availability.get(key)
            if isinstance(values, str):
                values = [values]
            if isinstance(values, list):
                names = {str(item).lower() for item in values}
                if weekday.lower() in names or short.lower() in names:
                    return True
        return False
    if isinstance(availability, list):
        names = {str(item).lower() for item in availability}
        return weekday.lower() in names or short.lower() in names
    return False


def _dial(person: Mapping[str, Any], name: str, default: float) -> float:
    value = float((person.get("dials") or {}).get(name, default))
    if value > 1.0:
        value /= 100.0
    return max(0.0, min(1.0, value))


def select_social(world: Any, state: Mapping[str, Any], day: int,
                  draws: Any, log: Any = None,
                  lesson_day: bool | None = None) -> dict[str, Any] | None:
    if not world.people:
        return None
    enthusiasm = float(state["person"]["dials"].get("enthusiasm", 28))
    p = 0.45 + 0.6 * enthusiasm / 100.0
    u = draws.life(f"social:{day}:is", "social is", beat="social", step=0)
    if u >= p:
        return None
    available = [
        person_id for person_id in sorted(world.people)
        if _available(world.people[person_id], day, world, lesson_day)
    ]
    if not available:
        return None
    assertiveness = float(state["person"]["dials"].get("assertiveness", 70)) / 100.0
    weights: dict[str, float] = {}
    for person_id in available:
        person = world.people[person_id]
        relationship = state["person"]["relationships"].get(person_id, {})
        unresolved = len(relationship.get("unresolved", []))
        open_wants = sum(
            1 for want in person.get("wants", [])
            if state["others"].get(person_id, {}).get("wants", {}).get(want["id"]) == "open"
        )
        weights[person_id] = (
            1.0 + unresolved * assertiveness
            + open_wants * _dial(person, "assertiveness", 0.5)
        )
    who = draws.choose(weights, draws.life(
        f"social:{day}:who", "social who", beat="social", step=0))
    relationship = state["person"]["relationships"].get(who, {})
    opens = (
        bool(relationship.get("unresolved"))
        and float(relationship.get("tension", 0.0)) >= 0.3
        and draws.life(f"social:{day}:opens", "social opener",
                       beat="social", step=0) < assertiveness
    )
    if opens:
        opener = "she speaks first"
    else:
        person = world.people[who]
        open_want = next(
            (want.get("text", want["id"]) for want in person.get("wants", [])
             if state["others"].get(who, {}).get("wants", {}).get(want["id"]) == "open"),
            "they speak first",
        )
        opener = open_want
    person = world.people[who]
    return {
        "who": who,
        "opener": opener,
        "where": person_where(person, "the evening"),
        "when": "the evening",
    }


def withdrawal(state: Mapping[str, Any], day: int, draws: Any,
               config: Mapping[str, Any]) -> bool:
    p = float(state["person"]["dials"].get("withdrawal", 60)) / 100.0
    u = draws.life(f"withdraw:{day}", "withdrawal", beat="social", step=0)
    return u < p


__all__ = [
    "EVENT_BEATS",
    "KIND_TO_CARD",
    "card_eligible",
    "needs_hold",
    "person_where",
    "select_event",
    "select_social",
    "select_social_card",
    "window_holds",
    "withdrawal",
]
