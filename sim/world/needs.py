"""The ``needs`` grammar of contracts 7.1 (decisions-5 P6 and P8).

Every predicate is parsed once, at deck load, into a :class:`Pred`.  At use
time :func:`holds` reads the state, the calendar and (for ``draw:``) a world
draw, so no unsupported predicate can reach the day.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date as date_type
from typing import Any, Mapping

WEATHER_FIELDS: dict[str, str] = {
    "frost": "frost",
    "fog": "fog",
    "rain": "rain",
    "snow": "snow",
    "sleet": "snow",
    "sleet_or_snow": "snow",
}
WEEKDAY_NAMES = {
    "mon": "Monday", "tue": "Tuesday", "wed": "Wednesday",
    "thu": "Thursday", "fri": "Friday", "sat": "Saturday", "sun": "Sunday",
}

_FLOAT = r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"


class NeedsError(ValueError):
    """A predicate is malformed or its draw has no probability."""


@dataclass(frozen=True)
class Pred:
    """One parsed predicate."""

    op: str
    args: dict[str, Any] = field(default_factory=dict)
    negated: bool = False
    text: str = ""

    def __str__(self) -> str:
        return self.text


@dataclass
class NeedsContext:
    """Everything a predicate may read; the beat/step are for draw logging."""

    state: Mapping[str, Any]
    day: int
    world: Any
    draws: Any = None
    log: Any = None
    beat: str = "plan"
    step: int = 0
    project_id: str = ""


def _error(text: str, detail: str) -> NeedsError:
    return NeedsError(f"{text!r}: {detail}")


def _parse_weekdays(value: Any) -> set[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        raise ValueError("weekday must be a string or a list")
    names: set[str] = set()
    for item in value:
        name = str(item).strip().lower()
        names.add(WEEKDAY_NAMES.get(name[:3], name).lower())
    return names


def weather_field(kind: str) -> str:
    """Map a predicate's weather kind to its calendar field."""
    try:
        return WEATHER_FIELDS[str(kind).strip().lower()]
    except KeyError as exc:
        raise NeedsError(
            f"unknown weather kind {kind!r}; expected one of "
            f"{sorted(WEATHER_FIELDS)}"
        ) from exc


def _weekday(day: int) -> str:
    # Kept independent of the world for the legacy weekday dict form.
    from datetime import timedelta

    from sim.core.run import DAY1

    return (date_type.fromisoformat(DAY1) + timedelta(days=day - 1)).strftime("%A")


def draw_p(world: Any, key: str) -> float:
    """The p behind a draw key: a people-file agenda item, else pupil p_pass."""
    for person in getattr(world, "people", {}).values():
        for item in person.get("agenda", []):
            if item.get("draw_key") == key and item.get("p") is not None:
                return float(item["p"])
    if key.startswith("exam:"):
        parts = key.split(":", 2)
        if len(parts) == 3:
            pupil = getattr(world, "pupils_by_id", {}).get(parts[1])
            if pupil is not None and pupil.get("p_pass") is not None:
                return float(pupil["p_pass"])
    raise NeedsError(f"no p for draw key {key!r}")


def parse(predicate: Any, world: Any = None) -> Pred:
    """Parse one predicate; a malformed predicate raises :class:`NeedsError`."""
    if isinstance(predicate, dict):
        return _parse_dict(predicate)
    if not isinstance(predicate, str) or not predicate.strip():
        raise NeedsError(f"predicate must be a non-empty string: {predicate!r}")
    text = predicate.strip()
    negated = text.startswith("!")
    if negated:
        text = text[1:].strip()
    try:
        pred = _parse_string(text)
    except NeedsError:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        raise _error(predicate, str(exc)) from exc
    if world is not None and pred.op == "draw":
        draw_p(world, pred.args["key"])
    return Pred(pred.op, dict(pred.args), negated, predicate)


def _parse_dict(predicate: Mapping[str, Any]) -> Pred:
    keys = set(predicate)
    if keys == {"flag", "value"}:
        return Pred("flag_eq", {"name": predicate["flag"],
                                "value": predicate["value"]}, False, str(predicate))
    if keys == {"weekday"}:
        return Pred("weekday", {"names": sorted(_parse_weekdays(predicate["weekday"]))},
                    False, str(predicate))
    raise NeedsError(f"unsupported needs dict: {dict(predicate)!r}")


def _parse_string(text: str) -> Pred:
    if text.startswith("flag:"):
        name = text[5:].strip()
        if not name:
            raise NeedsError("empty flag name")
        return Pred("flag", {"name": name}, False, text)

    if text.startswith("want:"):
        match = re.fullmatch(r"want:([^.\s]+)\.([^=\s]+)=([A-Za-z_]+)", text)
        if not match:
            raise NeedsError("expected want:<who>.<want>=<status>")
        return Pred("want", {"who": match.group(1), "want": match.group(2),
                             "status": match.group(3)}, False, text)

    if text.startswith("secret:"):
        match = re.fullmatch(r"secret:([^.\s]+)\.([^=\s]+)=(hidden|revealed)", text)
        if not match:
            raise NeedsError("expected secret:<who>.<id>=hidden|revealed")
        return Pred("secret", {"who": match.group(1), "secret": match.group(2),
                               "status": match.group(3)}, False, text)

    if text.startswith("project:"):
        match = re.fullmatch(r"project:([^\s!=]+)(!?=)([^\s]+)", text)
        if not match:
            raise NeedsError("expected project:<id>=<status> or project:<id>!=<status>")
        return Pred("project", {"id": match.group(1), "status": match.group(3),
                                "not": match.group(2) == "!="}, False, text)

    if text.startswith("pupil:"):
        match = re.fullmatch(
            r"pupil:([^.\s]+)\.verdict\s+in\s+\[([^\]]*)\]", text)
        if not match:
            raise NeedsError(
                "expected pupil:<id>.verdict in [a, b]")
        values = [item.strip() for item in match.group(2).split(",") if item.strip()]
        if not values:
            raise NeedsError("the verdict list is empty")
        return Pred("verdict", {"pupil": match.group(1), "values": values},
                    False, text)

    if text.startswith("draw:"):
        body = text[5:].strip()
        match = re.fullmatch(r"(.+?)=(pass|fail)", body)
        if match:
            return Pred("draw", {"key": match.group(1).strip(),
                                 "expect": match.group(2)}, False, text)
        match = re.fullmatch(rf"(.+?)\s*<\s*({_FLOAT})", body)
        if match:
            return Pred("draw", {"key": match.group(1).strip(),
                                 "less_than": float(match.group(2))}, False, text)
        raise NeedsError("expected draw:<key>=pass|fail or draw:<key> < <p>")

    if text.startswith("weather:"):
        kind = text[8:].strip()
        field = weather_field(kind)
        return Pred("weather", {"kind": kind, "field": field}, False, text)

    if text.startswith("first:"):
        kind = text[6:].strip()
        field = weather_field(kind)
        return Pred("first", {"kind": kind, "field": field}, False, text)

    if text.startswith("rel:"):
        match = re.fullmatch(
            rf"rel:([^.\s]+)\.([^\s<>=]+)\s*(>=|<=|>|<)\s*({_FLOAT})", text)
        if not match:
            raise NeedsError("expected rel:<who>.<field> <op> <number>")
        return Pred("rel", {"who": match.group(1), "field": match.group(2),
                            "op": match.group(3), "value": float(match.group(4))},
                    False, text)

    if text.startswith("mark:"):
        name = text[5:].strip()
        if not name:
            raise NeedsError("empty mark name")
        return Pred("mark", {"name": name}, False, text)

    if text.startswith("last_night:"):
        name = text[11:].strip()
        if not name:
            raise NeedsError("empty last-night flag")
        return Pred("last_night", {"name": name}, False, text)

    if text.startswith("marek_shift:"):
        shift = text[12:].strip()
        if not shift:
            raise NeedsError("empty shift")
        return Pred("marek_shift", {"shift": shift}, False, text)

    if ":" in text:
        raise NeedsError(f"unknown needs form {text.split(':', 1)[0]!r}")
    # A bare flag name, as in cards-people.md.
    return Pred("flag", {"name": text}, False, text)


def _draw_enabled(ctx: NeedsContext) -> Any:
    if ctx.draws is None:
        raise NeedsError("a draw predicate needs a Draws object")
    return ctx.draws


def holds(pred: Pred, ctx: NeedsContext) -> bool:
    """Evaluate one predicate; the caller must have parsed it already."""
    if isinstance(pred, str):
        pred = parse(pred, ctx.world)
    result = _holds_one(pred, ctx)
    return not result if pred.negated else result


def _holds_one(pred: Pred, ctx: NeedsContext) -> bool:
    args = pred.args
    state = ctx.state
    if pred.op == "flag_eq":
        value = state["person"]["flags"].get(args["name"])
        return value == args["value"]
    if pred.op == "weekday":
        today = _weekday(ctx.day)
        names = args["names"]
        return today.lower() in names or today[:3].lower() in names
    if pred.op == "flag":
        return bool(state["person"]["flags"].get(args["name"]))
    if pred.op == "want":
        status = (state.get("others", {}).get(args["who"], {})
                  .get("wants", {}).get(args["want"]))
        return status == args["status"]
    if pred.op == "secret":
        secret = (state.get("others", {}).get(args["who"], {})
                  .get("secrets", {}).get(args["secret"]))
        if not isinstance(secret, dict):
            return False
        revealed = secret.get("revealed_day") is not None
        return revealed if args["status"] == "revealed" else not revealed
    if pred.op == "project":
        status = state.get("projects", {}).get(args["id"], {}).get("status")
        same = status == args["status"]
        return not same if args["not"] else same
    if pred.op == "verdict":
        latest = None
        for item in state["person"].get("pupil_notebook", []):
            if item.get("pupil_id") == args["pupil"]:
                latest = item
        return bool(latest and latest.get("verdict") in args["values"])
    if pred.op == "draw":
        draws = _draw_enabled(ctx)
        key = args["key"]
        u = draws.world(key, "needs", beat=ctx.beat, step=ctx.step)
        if "expect" in args:
            p = draw_p(ctx.world, key)
            passed = u < p
            return passed if args["expect"] == "pass" else not passed
        return u < args["less_than"]
    if pred.op == "weather":
        entry = ctx.world.day(ctx.day)
        return bool(entry.get(args["field"]))
    if pred.op == "first":
        fields = [ctx.world.day(day).get(args["field"])
                  for day in range(1, ctx.world.days() + 1)]
        try:
            first = next(index for index, value in enumerate(fields, 1) if value)
        except StopIteration:
            return False
        return first == ctx.day
    if pred.op == "rel":
        relationship = state["person"]["relationships"].get(args["who"])
        if not isinstance(relationship, dict):
            return False
        value = relationship.get(args["field"])
        if value is None:
            return False
        op = args["op"]
        target = args["value"]
        return {
            ">=": value >= target,
            "<=": value <= target,
            ">": value > target,
            "<": value < target,
        }[op]
    if pred.op == "mark":
        record = state.get("projects", {}).get(ctx.project_id)
        if not isinstance(record, dict):
            return False
        value = (record.get("marks") or {}).get(args["name"], 0)
        return isinstance(value, int) and value > 0
    if pred.op == "last_night":
        return bool(state["person"]["flags"].get(args["name"]))
    if pred.op == "marek_shift":
        marek = getattr(ctx.world, "people", {}).get("marek")
        if not marek:
            return False
        weeks = (marek.get("availability") or {}).get("weeks") or {}
        today = date_type.fromisoformat(ctx.world.date(ctx.day))
        starts: list[tuple[date_type, str]] = []
        for key, value in weeks.items():
            try:
                starts.append((date_type.fromisoformat(str(key)), str(value)))
            except ValueError:
                continue
        starts.sort()
        current = None
        for start, value in starts:
            if start <= today:
                current = value
        if current is None:
            return False
        wanted = args["shift"]
        return wanted == current or wanted in current.split("_")
    raise NeedsError(f"unknown parsed predicate {pred.op!r}")


__all__ = [
    "NeedsContext",
    "NeedsError",
    "Pred",
    "WEATHER_FIELDS",
    "draw_p",
    "holds",
    "parse",
    "weather_field",
]
