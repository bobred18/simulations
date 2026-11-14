"""The hand-written trigger table and the firing rules (B4b choice 3).

``world_src/triggers.json`` maps ``<person>.<secret>`` and a trigger's ``when``
text to a list of structured alternatives.  The loader refuses a table that
does not mirror the people files exactly, so a people-file edit that is not
mirrored fails the run (and the suite).

A trigger fires at most once per fork: the index of the trigger in its
secret's ``triggers`` list goes into ``OtherSecretState.fired``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from sim.world import needs

TRIGGER_KINDS = frozenset({
    "outcome", "option", "agenda", "project", "secret_told", "scene", "card",
    "asked_about", "unmapped",
})

_REQUIRED_FIELDS = {
    "outcome": ("id",),
    "option": ("card", "option"),
    "agenda": ("label",),
    "project": ("id", "status"),
    "secret_told": ("secret",),
    "scene": ("who",),
    "card": ("card",),
    "asked_about": ("id", "label"),
    "unmapped": (),
}


class TriggerError(ValueError):
    """The trigger table and the people files do not agree."""


def _pairs(people: Mapping[str, Mapping[str, Any]]
           ) -> dict[tuple[str, str], tuple[str, str, int, Mapping[str, Any]]]:
    expected: dict[tuple[str, str], tuple[str, str, int, Mapping[str, Any]]] = {}
    for person_id, person in people.items():
        for secret in person.get("secrets", []) or []:
            key = f"{person_id}.{secret['id']}"
            for index, trigger in enumerate(secret.get("triggers", []) or []):
                expected[(key, str(trigger["when"]))] = (
                    person_id, str(secret["id"]), index, trigger)
    return expected


def load_triggers(path: str | Path, people: Mapping[str, Mapping[str, Any]]
                 ) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """Read and validate the trigger table against the people files."""
    path = Path(path)
    with path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, dict):
        raise TriggerError(f"{path}: expected an object")
    expected = _pairs(people)
    table: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for key, triggers in raw.items():
        if not isinstance(triggers, dict):
            raise TriggerError(f"{path}: {key!r} must map a when text to a list")
        table[key] = {}
        for when, alternatives in triggers.items():
            if not isinstance(alternatives, list) or not alternatives:
                raise TriggerError(f"{path}: {key}/{when!r} must be a non-empty list")
            for alternative in alternatives:
                _validate_alternative(path, key, when, alternative)
            table[key][when] = [dict(item) for item in alternatives]
    matched = {(key, when) for key in table for when in table[key]}
    missing = sorted(set(expected) - matched)
    extra = sorted(matched - set(expected))
    if missing or extra:
        parts = []
        if missing:
            parts.append("missing entries: " + ", ".join(
                f"{key}/{when!r}" for key, when in missing))
        if extra:
            parts.append("entries with no trigger: " + ", ".join(
                f"{key}/{when!r}" for key, when in extra))
        raise TriggerError(f"{path}: " + "; ".join(parts))
    return table


def _validate_alternative(path: Path, key: str, when: str,
                          alternative: Any) -> None:
    if not isinstance(alternative, dict):
        raise TriggerError(f"{path}: {key}/{when!r}: alternative must be an object")
    kind = alternative.get("kind")
    if kind not in TRIGGER_KINDS:
        raise TriggerError(f"{path}: {key}/{when!r}: unknown kind {kind!r}")
    for field in _REQUIRED_FIELDS[kind]:
        if not isinstance(alternative.get(field), str) or not alternative[field]:
            raise TriggerError(
                f"{path}: {key}/{when!r}: kind {kind!r} needs a string {field!r}")
    if "result" in alternative and alternative["result"] not in ("pass", "fail"):
        raise TriggerError(f"{path}: {key}/{when!r}: result must be pass or fail")
    needs_list = alternative.get("needs") or []
    if not isinstance(needs_list, list):
        raise TriggerError(f"{path}: {key}/{when!r}: needs must be a list")
    for predicate in needs_list:
        try:
            needs.parse(predicate)
        except needs.NeedsError as exc:
            raise TriggerError(f"{path}: {key}/{when!r}: {exc}") from exc


def build_index(people: Mapping[str, Mapping[str, Any]],
                table: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]]
                ) -> list[dict[str, Any]]:
    """One record per trigger, with its secret and its structured alternatives."""
    index: list[dict[str, Any]] = []
    for person_id, person in people.items():
        for secret in person.get("secrets", []) or []:
            key = f"{person_id}.{secret['id']}"
            triggers = table.get(key, {})
            for position, trigger in enumerate(secret.get("triggers", []) or []):
                when = str(trigger["when"])
                index.append({
                    "key": key,
                    "who": person_id,
                    "secret": str(secret["id"]),
                    "index": position,
                    "when": when,
                    "add": float(trigger.get("add", 0.0)),
                    "alternatives": list(triggers.get(when, [])),
                })
    return index


# ---------------------------------------------------------------------------
# Firing.
# ---------------------------------------------------------------------------

def _fired(secret_state: Mapping[str, Any]) -> list[int]:
    value = secret_state.get("fired")
    return list(value) if isinstance(value, list) else []


def _needs_hold(alternative: Mapping[str, Any], state: Any, day: int, world: Any,
                draws: Any, log: Any, beat: str, step: int) -> bool:
    predicates = alternative.get("needs") or []
    if not predicates:
        return True
    ctx = needs.NeedsContext(state=state, day=day, world=world, draws=draws,
                             log=log, beat=beat, step=step)
    try:
        for predicate in predicates:
            if not needs.holds(needs.parse(predicate, world), ctx):
                return False
    except needs.NeedsError:
        return False
    return True


def _mark(world: Any, state: Any, record: Mapping[str, Any], rec: Any,
          log: Any, day: int, by: str) -> bool:
    who = record["who"]
    secret_id = record["secret"]
    other = state.get("others", {}).get(who)
    if not isinstance(other, dict):
        return False
    secret_state = other.get("secrets", {}).get(secret_id)
    if not isinstance(secret_state, dict):
        return False
    fired = _fired(secret_state)
    index = int(record["index"])
    if index in fired:
        return False
    beat = getattr(rec, "beat", "night")
    step = getattr(rec, "step", 0)
    if record["add"]:
        rec.add(f"/others/{who}/secrets/{secret_id}/readiness", record["add"],
                "formula:secret_trigger", lo=0.0, hi=1.0)
    rec.append(f"/others/{who}/secrets/{secret_id}/fired", index,
               "formula:secret_trigger")
    if log is not None:
        log.write(day, beat, step, "note", {
            "what": "trigger",
            "secret": f"{who}.{secret_id}",
            "index": index,
            "by": by,
        })
    return True


def _fire(state: Any, world: Any, rec: Any, log: Any, day: int, *,
          wanted: Iterable[str], match: Any, draws: Any = None,
          by: str, who: str | None = None) -> list[str]:
    fired: list[str] = []
    wanted = set(wanted)
    for record in getattr(world, "trigger_index", []) or []:
        if who is not None and record["who"] != who:
            continue
        other = state.get("others", {}).get(record["who"])
        secret_state = ((other or {}).get("secrets", {}) or {}).get(record["secret"])
        if not isinstance(secret_state, dict):
            continue
        if record["index"] in _fired(secret_state):
            continue
        for alternative in record["alternatives"]:
            if alternative.get("kind") not in wanted:
                continue
            if not match(alternative):
                continue
            if not _needs_hold(alternative, state, day, world, draws, log,
                               getattr(rec, "beat", "night"),
                               getattr(rec, "step", 0)):
                continue
            if _mark(world, state, record, rec, log, day, by):
                fired.append(f"{record['key']}#{record['index']}")
            break
    return fired


def fire_outcomes(state: Any, world: Any, rec: Any, log: Any, day: int, who: str,
                  outcomes: Sequence[str], draws: Any = None,
                  by: str = "referee.social") -> list[str]:
    """Social outcomes and ``asked_about`` ids the referee picked for a person."""
    chosen = set(outcomes)

    def match(alternative: Mapping[str, Any]) -> bool:
        return alternative["id"] in chosen

    return _fire(state, world, rec, log, day,
                 wanted=("outcome", "asked_about"), match=match,
                 draws=draws, by=by, who=who)


def fire_option(state: Any, world: Any, rec: Any, log: Any, day: int,
                card_id: str, option_id: str, draws: Any = None) -> list[str]:
    def match(alternative: Mapping[str, Any]) -> bool:
        return (alternative["kind"] == "option"
                and alternative["card"] == card_id
                and alternative["option"] == option_id)

    return _fire(state, world, rec, log, day, wanted=("option",), match=match,
                 draws=draws, by=f"option:{card_id}:{option_id}")


def fire_card(state: Any, world: Any, rec: Any, log: Any, day: int,
              card_id: str, draws: Any = None) -> list[str]:
    def match(alternative: Mapping[str, Any]) -> bool:
        return alternative["kind"] == "card" and alternative["card"] == card_id

    return _fire(state, world, rec, log, day, wanted=("card",), match=match,
                 draws=draws, by=f"card:{card_id}")


def fire_scene(state: Any, world: Any, rec: Any, log: Any, day: int, who: str, *,
               in_person: bool, exchanges: int, without: Iterable[str],
               draws: Any = None) -> list[str]:
    forbidden = set(without)

    def match(alternative: Mapping[str, Any]) -> bool:
        if alternative["kind"] != "scene":
            return False
        if alternative["who"] != who:
            return False
        if bool(alternative.get("in_person")) and not in_person:
            return False
        if int(alternative.get("min_exchanges", 0)) > exchanges:
            return False
        return alternative.get("without") not in forbidden

    return _fire(state, world, rec, log, day, wanted=("scene",), match=match,
                 draws=draws, by="scene")


def agenda_label(what: str) -> str | None:
    """The label of an ``agenda:<label>.`` item, or None."""
    if not isinstance(what, str) or not what.startswith("agenda:"):
        return None
    body = what[len("agenda:"):]
    marker = body.find(". ")
    if marker >= 0:
        return body[:marker].strip()
    return body.split(".", 1)[0].strip()


def fire_agenda(state: Any, world: Any, rec: Any, log: Any, day: int,
                draws: Any) -> list[str]:
    """Fire the agenda triggers of today's dated items (world draws first)."""
    from sim.world.needs import draw_p

    results: dict[str, str] = {}
    labels: set[str] = set()
    for person_id in sorted(getattr(world, "people", {})):
        person = world.people[person_id]
        for item in person.get("agenda", []) or []:
            if item.get("date") != world.date(day):
                continue
            draw_key = item.get("draw_key")
            if draw_key and str(draw_key) not in results:
                u = draws.world(str(draw_key), f"agenda {draw_key}",
                                beat="night", step=6)
                try:
                    p = draw_p(world, str(draw_key))
                except needs.NeedsError:
                    p = 0.5
                results[str(draw_key)] = "pass" if u < p else "fail"
            label = agenda_label(str(item.get("what", "")))
            if label is not None:
                labels.add(label)

    def match(alternative: Mapping[str, Any]) -> bool:
        if alternative["kind"] != "agenda":
            return False
        label = alternative["label"]
        if label not in labels:
            return False
        result = alternative.get("result")
        if result is None:
            return True
        # Only an item with a draw_key can satisfy a result; the key is found
        # by the label's dated item.
        for person in getattr(world, "people", {}).values():
            for item in person.get("agenda", []) or []:
                if item.get("date") != world.date(day):
                    continue
                if agenda_label(str(item.get("what", ""))) != label:
                    continue
                if item.get("draw_key") and results.get(str(item["draw_key"])) == result:
                    return True
        return False

    fired: list[str] = []
    for label in sorted(labels):
        fired.extend(_fire(state, world, rec, log, day, wanted=("agenda",),
                           match=lambda alt, label=label: (
                               alt["kind"] == "agenda"
                               and alt["label"] == label
                               and match(alt)), draws=draws,
                           by=f"agenda:{label}"))
    return fired


def fire_project(state: Any, world: Any, rec: Any, log: Any, day: int,
                 draws: Any = None) -> list[str]:
    statuses = {
        project_id: str((record or {}).get("status"))
        for project_id, record in state.get("projects", {}).items()
    }

    def match(alternative: Mapping[str, Any]) -> bool:
        return (alternative["kind"] == "project"
                and statuses.get(alternative["id"]) == alternative["status"])

    return _fire(state, world, rec, log, day, wanted=("project",), match=match,
                 draws=draws, by="project")


def fire_secret_told(state: Any, world: Any, rec: Any, log: Any, day: int,
                     draws: Any = None) -> list[str]:
    """Every trigger naming a now-revealed secret fires once."""
    revealed: set[str] = set()
    for person_id, other in (state.get("others") or {}).items():
        for secret_id, secret_state in ((other or {}).get("secrets") or {}).items():
            if isinstance(secret_state, dict) and secret_state.get("revealed_day") is not None:
                revealed.add(f"{person_id}.{secret_id}")

    def match(alternative: Mapping[str, Any]) -> bool:
        return (alternative["kind"] == "secret_told"
                and alternative["secret"] in revealed)

    return _fire(state, world, rec, log, day, wanted=("secret_told",),
                 match=match, draws=draws, by="secret_told")


__all__ = [
    "TRIGGER_KINDS",
    "TriggerError",
    "agenda_label",
    "build_index",
    "fire_agenda",
    "fire_card",
    "fire_option",
    "fire_outcomes",
    "fire_project",
    "fire_scene",
    "fire_secret_told",
    "load_triggers",
]
