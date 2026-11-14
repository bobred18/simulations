"""The EventCard validator (contracts 7.1, I7, I14; B4a choice 3)."""

from __future__ import annotations

import re
from datetime import date as date_type
from typing import Any, Mapping

from sim.world import constraints, needs


class DeckError(ValueError):
    """The frozen deck has invalid cards; the message lists up to 20 errors."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        shown = "\n".join(f"- {item}" for item in self.errors[:20])
        more = "" if len(self.errors) <= 20 else (
            f"\n... and {len(self.errors) - 20} more")
        super().__init__(f"invalid deck ({len(self.errors)} errors):\n{shown}{more}")


EFFECT_FORMS = frozenset({
    "mood", "lingering", "rel", "money", "consequence", "flag", "skill",
    "pupil", "project", "schedule", "other", "social",
})
SCALES = frozenset({"personal", "local", "world"})
KINDS = frozenset({"R", "P", "S", "W"})
BEATS = frozenset({"wake", "routine", "event", "social", "free"})
SOURCE_TYPES = frozenset({"real_news", "record", "authored", "seed", "probe", "want"})
CARD_FIELDS = frozenset({
    "id", "kind", "scale", "beat", "title", "text", "source", "date", "window",
    "needs", "people", "places", "options", "effects", "followups", "trace",
    "weight", "cooldown_days", "max_uses", "salience_bonus", "tags",
})
_WORD_RE = re.compile(r"\b[a-z]+\b")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_effect(effect: Any, path: str, errors: list[str], world: Any) -> None:
    if not isinstance(effect, dict) or len(effect) != 1:
        errors.append(f"{path}: effect must be an object with exactly one form")
        return
    form, body = next(iter(effect.items()))
    if form not in EFFECT_FORMS:
        errors.append(f"{path}: unknown effect form {form!r}")
        return
    if not isinstance(body, dict):
        errors.append(f"{path}.{form}: body must be an object")
        return
    if form == "consequence":
        constraint = body.get("constraint")
        if not isinstance(constraint, str) or not constraint:
            errors.append(f"{path}.consequence: constraint must be a string")
        elif constraint not in constraints.CONSTRAINT_TABLE:
            errors.append(
                f"{path}.consequence: unknown constraint {constraint!r}")
        if body.get("days") is not None and not _is_int(body.get("days")):
            errors.append(f"{path}.consequence: days must be an integer or null")
        if body.get("until_flag") is not None and not isinstance(
                body.get("until_flag"), str):
            errors.append(f"{path}.consequence: until_flag must be a string or null")
    elif form == "mood":
        for key, value in body.items():
            if key not in ("valence", "energy"):
                errors.append(f"{path}.mood: unknown field {key!r}")
            elif not isinstance(value, str):
                errors.append(f"{path}.mood.{key}: must be a size word")
    elif form == "rel":
        if not isinstance(body.get("who"), str):
            errors.append(f"{path}.rel: who must be a string")
    elif form == "flag":
        if not isinstance(body.get("name"), str):
            errors.append(f"{path}.flag: name must be a string")
        if "value" not in body:
            errors.append(f"{path}.flag: value is required")
    elif form == "pupil":
        if not (isinstance(body.get("add"), str) or isinstance(body.get("id"), str)):
            errors.append(f"{path}.pupil: needs add or id")
        if "add" in body and body["add"] not in getattr(
                world, "pupils_by_id", {}):
            errors.append(f"{path}.pupil: unknown pupil {body['add']!r}")
    elif form == "project":
        if not isinstance(body.get("id"), str):
            errors.append(f"{path}.project: id must be a string")
    elif form == "schedule":
        if not isinstance(body.get("card"), str):
            errors.append(f"{path}.schedule: card must be a string")
        if body.get("after_days") is not None and not _is_int(body.get("after_days")):
            errors.append(f"{path}.schedule: after_days must be an integer")
        if body.get("p") is not None and not _is_number(body.get("p")):
            errors.append(f"{path}.schedule: p must be a number")
    elif form == "other":
        if not isinstance(body.get("who"), str):
            errors.append(f"{path}.other: who must be a string")
        if "revealed" in body and body.get("revealed") is not True:
            errors.append(f"{path}.other: revealed must be true")
        if not any(key in body for key in ("want", "readiness", "revealed")):
            errors.append(f"{path}.other: needs want, readiness or revealed")
    elif form == "social":
        if not isinstance(body.get("who"), str):
            errors.append(f"{path}.social: who must be a string")
        if body.get("now") is not True:
            errors.append(f"{path}.social: now must be true")


def _check_options(options: Any, path: str, errors: list[str], world: Any) -> None:
    if options is None:
        return
    if not isinstance(options, list):
        errors.append(f"{path}.options: must be a list or null")
        return
    if not options:
        errors.append(f"{path}.options: an empty list is not null")
        return
    ids: list[str] = []
    defaults = 0
    for index, option in enumerate(options):
        here = f"{path}.options[{index}]"
        if not isinstance(option, dict):
            errors.append(f"{here}: must be an object")
            continue
        option_id = option.get("id")
        if not isinstance(option_id, str) or not option_id:
            errors.append(f"{here}.id: must be a non-empty string")
        else:
            ids.append(option_id)
        if not isinstance(option.get("label"), str):
            errors.append(f"{here}.label: must be a string")
        if not isinstance(option.get("default"), bool):
            errors.append(f"{here}.default: must be a boolean")
        elif option["default"]:
            defaults += 1
        effects = option.get("effects")
        if not isinstance(effects, list):
            errors.append(f"{here}.effects: must be a list")
            continue
        for effect_index, effect in enumerate(effects):
            _check_effect(effect, f"{here}.effects[{effect_index}]", errors, world)
    if len(ids) != len(set(ids)):
        errors.append(f"{path}.options: duplicate option id")
    if defaults != 1:
        errors.append(f"{path}.options: exactly one default is required")


def validate_card(card: Any, world: Any) -> list[str]:
    """Return every error in one card; empty means valid."""
    errors: list[str] = []
    if not isinstance(card, dict):
        return ["card must be an object"]
    card_id = card.get("id", "?")
    path = str(card_id)
    unknown = set(card) - CARD_FIELDS
    missing = CARD_FIELDS - {"tags"} - set(card)
    for key in sorted(unknown):
        errors.append(f"{path}: unknown field {key!r}")
    for key in sorted(missing):
        errors.append(f"{path}: missing field {key!r}")
    if not isinstance(card_id, str) or not card_id:
        errors.append(f"{path}: id must be a non-empty string")
    if card.get("kind") not in KINDS:
        errors.append(f"{path}.kind: expected one of {sorted(KINDS)}")
    if card.get("scale") not in SCALES:
        errors.append(f"{path}.scale: expected one of {sorted(SCALES)}")
    if card.get("beat") not in BEATS:
        errors.append(f"{path}.beat: expected one of {sorted(BEATS)}")
    if not isinstance(card.get("title"), str) or not card.get("title"):
        errors.append(f"{path}.title: must be a non-empty string")
    text = card.get("text")
    if not isinstance(text, str):
        errors.append(f"{path}.text: must be a string")
    else:
        length = len(text.split())
        if length < 40 or length > 120:
            errors.append(f"{path}.text: expected 40 to 120 words, got {length}")
    source = card.get("source")
    if not isinstance(source, dict):
        errors.append(f"{path}.source: must be an object")
    else:
        if source.get("type") not in SOURCE_TYPES:
            errors.append(f"{path}.source.type: unknown source type")
        if not isinstance(source.get("ref"), str):
            errors.append(f"{path}.source.ref: must be a string")
        if not isinstance(source.get("transposed"), bool):
            errors.append(f"{path}.source.transposed: must be a boolean")
        if not isinstance(source.get("real_people"), list):
            errors.append(f"{path}.source.real_people: must be a list")
    date = card.get("date")
    if date is not None:
        if not isinstance(date, str):
            errors.append(f"{path}.date: must be a string or null")
        else:
            try:
                date_type.fromisoformat(date)
            except ValueError:
                errors.append(f"{path}.date: not an ISO date")
    window = card.get("window")
    if not isinstance(window, dict):
        errors.append(f"{path}.window: must be an object")
    else:
        for key in ("from_day", "to_day"):
            if not _is_int(window.get(key)):
                errors.append(f"{path}.window.{key}: must be an integer")
        weekdays = window.get("weekdays")
        if not isinstance(weekdays, list) or not all(
                isinstance(item, str) for item in weekdays):
            errors.append(f"{path}.window.weekdays: must be a list of strings")
        if window.get("time") is not None and not isinstance(window.get("time"), str):
            errors.append(f"{path}.window.time: must be a string or null")
    needs_list = card.get("needs")
    if not isinstance(needs_list, list):
        errors.append(f"{path}.needs: must be a list")
    else:
        for index, predicate in enumerate(needs_list):
            try:
                needs.parse(predicate, world)
            except needs.NeedsError as exc:
                errors.append(f"{path}.needs[{index}]: {exc}")
    for field_name in ("people", "places", "followups"):
        value = card.get(field_name)
        if not isinstance(value, list):
            errors.append(f"{path}.{field_name}: must be a list")
    people = card.get("people")
    if isinstance(people, list):
        known = set(getattr(world, "known_people", set()))
        for person_id in people:
            if not isinstance(person_id, str):
                errors.append(f"{path}.people: every id must be a string")
            elif known and person_id not in known:
                errors.append(f"{path}.people: unknown person {person_id!r}")
    places = card.get("places")
    if isinstance(places, list) and not all(isinstance(item, str) for item in places):
        errors.append(f"{path}.places: every id must be a string")
    effects = card.get("effects")
    if not isinstance(effects, list):
        errors.append(f"{path}.effects: must be a list")
        effects = []
    else:
        for index, effect in enumerate(effects):
            _check_effect(effect, f"{path}.effects[{index}]", errors, world)
    _check_options(card.get("options"), path, errors, world)
    all_effects = list(effects) + [
        effect
        for option in (card.get("options") or [])
        if isinstance(option, dict)
        for effect in (option.get("effects") or [])
    ]
    if not all_effects:
        errors.append(f"{path}.effects: a card needs at least one effect (I7)")
    followups = card.get("followups")
    if isinstance(followups, list):
        for index, item in enumerate(followups):
            here = f"{path}.followups[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{here}: must be an object")
                continue
            target = item.get("card_id")
            if not isinstance(target, str):
                errors.append(f"{here}.card_id: must be a string")
            elif target not in getattr(world, "deck_by_id", {}):
                errors.append(f"{here}.card_id: unknown card {target!r}")
            if not _is_int(item.get("after_days")) or item.get("after_days") < 0:
                errors.append(f"{here}.after_days: must be a non-negative integer")
            if not _is_number(item.get("p")) or not 0 <= item.get("p") <= 1:
                errors.append(f"{here}.p: must be a number in 0..1")
    trace = card.get("trace")
    if trace is not None:
        if not isinstance(trace, dict):
            errors.append(f"{path}.trace: must be an object or null")
        else:
            if not isinstance(trace.get("terms"), list) or not all(
                    isinstance(item, str) for item in trace["terms"]):
                errors.append(f"{path}.trace.terms: must be a list of strings")
            if not isinstance(trace.get("check_days"), list) or not all(
                    _is_int(item) for item in trace["check_days"]):
                errors.append(f"{path}.trace.check_days: must be a list of integers")
    weight = card.get("weight")
    if not _is_number(weight) or weight < 0:
        errors.append(f"{path}.weight: must be a non-negative number")
    if not _is_int(card.get("cooldown_days")) or card.get("cooldown_days") < 0:
        errors.append(f"{path}.cooldown_days: must be a non-negative integer")
    if not _is_int(card.get("max_uses")) or card.get("max_uses") < 1:
        errors.append(f"{path}.max_uses: must be a positive integer")
    bonus = card.get("salience_bonus")
    if not _is_int(bonus) or not 0 <= bonus <= 2:
        errors.append(f"{path}.salience_bonus: must be an integer in 0..2")
    tags = card.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(item, str) for item in tags):
        errors.append(f"{path}.tags: must be a list of strings")
    if isinstance(text, str):
        feelings = set(getattr(world, "feelings", set()))
        hits = sorted(set(_WORD_RE.findall(text.lower())) & feelings)
        if hits:
            errors.append(f"{path}.text: feeling word(s) {hits} (I14)")
    return errors


def validate_cards(cards: list[Mapping[str, Any]], world: Any) -> list[str]:
    errors: list[str] = []
    for card in cards:
        errors.extend(validate_card(card, world))
    return errors


__all__ = [
    "BEATS", "CARD_FIELDS", "DeckError", "EFFECT_FORMS", "KINDS", "SCALES",
    "SOURCE_TYPES", "validate_card", "validate_cards",
]
