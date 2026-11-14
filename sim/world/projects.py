"""Projects: the hidden truth and the free-time workshop (contracts 3.10, 7.11).

``world/projects.json`` holds, for each project, the causes (with which of them
are hidden from her), the actions the referee may choose from, the observe
rules and the payment.  The day-0 ``ProjectRecord`` is a copy for reading; the
engine always reads ``world.projects``, never the snapshot (B4c choice 4).

An action is applied only through logged ops and life draws.  A result line
never says whether a cause was fixed: only a test seam shows that, through the
``observe`` rule.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.core import schema
from sim.core.ops import StateRecorder
from sim.world import needs

CAUSE = "formula:project_action"
STATUS_CAUSE = "formula:project_status"
PAID_CAUSE = "formula:project_paid"
DEFAULT_ANSWER = "You look at it and change nothing."

EFFECT_KINDS = frozenset({
    "fix", "harm", "unharm", "count", "find", "learn", "reveal", "observe",
})
DAY_MARKS = frozenset({"soaked"})

_REQUIRED_PROJECT_KEYS = (
    "title", "file", "deadline", "offer_line", "situation", "causes",
    "marks", "actions", "observe", "paid_zl",
)
_REQUIRED_ACTION_KEYS = (
    "id", "label", "needs", "minutes", "effects", "result", "unmet",
)


class ProjectsError(ValueError):
    """``projects.json`` is malformed or a project name is unknown."""


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _is_bool(value: Any) -> bool:
    return isinstance(value, bool)


def _validate_effect(project_id: str, action_id: str, effect: Any,
                     causes: set[str], marks: set[str]) -> list[str]:
    errors: list[str] = []
    if not isinstance(effect, dict):
        return [f"{project_id}/{action_id}: effect must be an object"]
    kind = effect.get("kind")
    if kind not in EFFECT_KINDS:
        return [f"{project_id}/{action_id}: unknown effect kind {kind!r}"]
    if kind == "fix":
        if effect.get("cause") not in causes:
            errors.append(f"{project_id}/{action_id}: fix names unknown cause")
        p = effect.get("p")
        if not isinstance(p, (int, float)) or isinstance(p, bool) or not 0 <= p <= 1:
            errors.append(f"{project_id}/{action_id}: fix p must be in 0..1")
        p_by_alt = effect.get("p_by_alt")
        if p_by_alt is not None:
            if not isinstance(p_by_alt, list) or not all(
                    isinstance(value, (int, float)) and not isinstance(value, bool)
                    and 0 <= value <= 1 for value in p_by_alt):
                errors.append(
                    f"{project_id}/{action_id}: fix p_by_alt must be probabilities")
        p_if_mark = effect.get("p_if_mark")
        if p_if_mark is not None:
            if not isinstance(p_if_mark, dict):
                errors.append(f"{project_id}/{action_id}: p_if_mark must be an object")
            else:
                if p_if_mark.get("mark") not in marks:
                    errors.append(
                        f"{project_id}/{action_id}: p_if_mark names unknown mark")
                if not isinstance(p_if_mark.get("p"), (int, float)) or isinstance(
                        p_if_mark.get("p"), bool) or not 0 <= p_if_mark["p"] <= 1:
                    errors.append(f"{project_id}/{action_id}: p_if_mark p out of range")
                if p_if_mark.get("before_today") not in (None, True):
                    errors.append(
                        f"{project_id}/{action_id}: p_if_mark.before_today is bad")
    elif kind in ("harm", "count", "learn"):
        if effect.get("mark") not in marks:
            errors.append(f"{project_id}/{action_id}: {kind} names unknown mark")
        if kind == "harm":
            p = effect.get("p")
            if not isinstance(p, (int, float)) or isinstance(p, bool) or not 0 <= p <= 1:
                errors.append(f"{project_id}/{action_id}: harm p must be in 0..1")
    elif kind == "unharm":
        if effect.get("mark") not in marks:
            errors.append(f"{project_id}/{action_id}: unharm names unknown mark")
        if _as_int(effect.get("n")) is None or effect["n"] < 0:
            errors.append(f"{project_id}/{action_id}: unharm n must be an integer")
    elif kind == "find":
        if effect.get("cause") not in causes:
            errors.append(f"{project_id}/{action_id}: find names unknown cause")
        if effect.get("after_mark") not in marks:
            errors.append(f"{project_id}/{action_id}: find names unknown mark")
        if _as_int(effect.get("after_n")) is None:
            errors.append(f"{project_id}/{action_id}: find after_n must be an integer")
        p = effect.get("p")
        if not isinstance(p, (int, float)) or isinstance(p, bool) or not 0 <= p <= 1:
            errors.append(f"{project_id}/{action_id}: find p must be in 0..1")
    elif kind == "reveal":
        if effect.get("cause") not in causes:
            errors.append(f"{project_id}/{action_id}: reveal names unknown cause")
        if effect.get("when_fixed") not in causes:
            errors.append(
                f"{project_id}/{action_id}: reveal when_fixed names unknown cause")
    elif kind == "observe":
        strip = effect.get("strip")
        if not isinstance(strip, str) or not strip:
            errors.append(f"{project_id}/{action_id}: observe needs a strip")
    return errors


def _validate_observe(project_id: str, observe: Any, causes: set[str],
                      marks: set[str]) -> list[str]:
    if not isinstance(observe, dict):
        return [f"{project_id}: observe must be an object"]
    errors: list[str] = []
    for strip, rule in observe.items():
        if not isinstance(rule, dict):
            errors.append(f"{project_id}: observe.{strip} must be an object")
            continue
        lines = rule.get("lines")
        if not isinstance(lines, list) or not lines:
            errors.append(f"{project_id}: observe.{strip}.lines must be a list")
            continue
        for line in lines:
            if not isinstance(line, dict):
                errors.append(f"{project_id}: observe.{strip} line must be an object")
                continue
            when = line.get("when") or {}
            if not isinstance(when, dict):
                errors.append(f"{project_id}: observe when must be an object")
            else:
                for cause, fixed in when.items():
                    if cause not in causes or not _is_bool(fixed):
                        errors.append(
                            f"{project_id}: observe when names bad cause {cause!r}")
            if "text" in line:
                if not isinstance(line["text"], str) or not line["text"].strip():
                    errors.append(f"{project_id}: observe text must be a string")
            elif "range" in line:
                value = line["range"]
                if (not isinstance(value, list) or len(value) != 2
                        or any(_as_int(item) is None for item in value)
                        or value[0] > value[1] or value[0] < 0):
                    errors.append(f"{project_id}: observe range must be [lo, hi]")
            else:
                errors.append(f"{project_id}: observe line needs text or range")
        add = rule.get("add") or {}
        if not isinstance(add, dict):
            errors.append(f"{project_id}: observe.add must be an object")
        else:
            for mark, value in add.items():
                if mark not in marks:
                    errors.append(f"{project_id}: observe.add names unknown mark")
                if (not isinstance(value, list) or len(value) != 2
                        or any(_as_int(item) is None for item in value)
                        or value[0] > value[1]):
                    errors.append(f"{project_id}: observe.add range must be [lo, hi]")
        line_format = rule.get("line")
        if line_format is not None:
            if not isinstance(line_format, str) or "{n}" not in line_format:
                errors.append(f"{project_id}: observe.line must hold '{{n}}'")
    return errors


def validate_project(project_id: str, spec: Any) -> list[str]:
    """Return every structural error in one project entry."""
    if not isinstance(spec, dict):
        return [f"{project_id}: expected an object"]
    errors: list[str] = []
    for key in _REQUIRED_PROJECT_KEYS:
        if key not in spec:
            errors.append(f"{project_id}: missing field {key!r}")
    if errors:
        return errors
    for key in ("title", "file"):
        if not isinstance(spec[key], str) or not spec[key]:
            errors.append(f"{project_id}: {key} must be a non-empty string")
    if not isinstance(spec["situation"], str):
        errors.append(f"{project_id}: situation must be a string")
    if not isinstance(spec["offer_line"], str) or not spec["offer_line"]:
        errors.append(f"{project_id}: offer_line must be a non-empty string")
    if spec["deadline"] is not None and not isinstance(spec["deadline"], str):
        errors.append(f"{project_id}: deadline must be a string or null")
    if spec["paid_zl"] is not None and _as_int(spec["paid_zl"]) is None:
        errors.append(f"{project_id}: paid_zl must be an integer or null")
    causes = spec["causes"]
    if not isinstance(causes, list):
        errors.append(f"{project_id}: causes must be a list")
        causes = []
    cause_ids: set[str] = set()
    for cause in causes:
        if not isinstance(cause, dict) or set(cause) != {"id", "hidden"}:
            errors.append(f"{project_id}: a cause is {{id, hidden}}")
            continue
        if not isinstance(cause["id"], str) or not cause["id"]:
            errors.append(f"{project_id}: a cause id is empty")
        elif cause["id"] in cause_ids:
            errors.append(f"{project_id}: duplicate cause {cause['id']!r}")
        else:
            cause_ids.add(cause["id"])
        if not _is_bool(cause["hidden"]):
            errors.append(f"{project_id}: cause hidden must be a boolean")
    marks = spec["marks"]
    if not isinstance(marks, dict):
        errors.append(f"{project_id}: marks must be an object")
        marks = {}
    mark_names: set[str] = set()
    for name, value in marks.items():
        if not isinstance(name, str) or not name:
            errors.append(f"{project_id}: a mark name is empty")
        elif _as_int(value) is None or value < 0:
            errors.append(f"{project_id}: mark {name!r} must start at >= 0")
        else:
            mark_names.add(name)
    actions = spec["actions"]
    if not isinstance(actions, list):
        errors.append(f"{project_id}: actions must be a list")
        actions = []
    action_ids: set[str] = set()
    for action in actions:
        if not isinstance(action, dict):
            errors.append(f"{project_id}: an action must be an object")
            continue
        missing = [key for key in _REQUIRED_ACTION_KEYS if key not in action]
        if missing:
            errors.append(
                f"{project_id}: action missing {', '.join(missing)}")
            continue
        action_id = action["id"]
        if not isinstance(action_id, str) or not action_id:
            errors.append(f"{project_id}: an action id is empty")
            continue
        if action_id in action_ids:
            errors.append(f"{project_id}: duplicate action {action_id!r}")
        action_ids.add(action_id)
        if not isinstance(action["label"], str) or not action["label"]:
            errors.append(f"{project_id}/{action_id}: label must be a string")
        if not isinstance(action["result"], str) or not isinstance(
                action["unmet"], str):
            errors.append(f"{project_id}/{action_id}: result/unmet must be strings")
        if _as_int(action["minutes"]) is None or action["minutes"] < 0:
            errors.append(f"{project_id}/{action_id}: minutes must be an integer")
        alternatives = action["needs"]
        if not isinstance(alternatives, list) or not all(
                isinstance(alternative, list) and all(
                    isinstance(predicate, str) and predicate.strip()
                    for predicate in alternative)
                for alternative in alternatives):
            errors.append(
                f"{project_id}/{action_id}: needs must be a list of alternatives")
        effects = action["effects"]
        if not isinstance(effects, list):
            errors.append(f"{project_id}/{action_id}: effects must be a list")
        else:
            for effect in effects:
                errors.extend(_validate_effect(
                    project_id, action_id, effect, cause_ids, mark_names))
        for alternative in alternatives if isinstance(alternatives, list) else []:
            for predicate in alternative:
                try:
                    parsed = needs.parse(predicate)
                except needs.NeedsError as exc:
                    errors.append(f"{project_id}/{action_id}: {exc}")
                    continue
                if parsed.op == "mark" and parsed.args["name"] not in mark_names:
                    errors.append(
                        f"{project_id}/{action_id}: mark {parsed.args['name']!r} "
                        "is not declared")
    errors.extend(_validate_observe(project_id, spec["observe"], cause_ids,
                                    mark_names))
    # A cause mentioned by a fix must exist (checked above); a mark used by an
    # effect must be declared (checked above).
    return errors


def load_projects(path: str | Path) -> dict[str, dict[str, Any]]:
    """Load and validate ``projects.json``; raise ProjectsError on any error."""
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise ProjectsError(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ProjectsError(f"{path}: expected an object of projects")
    errors: list[str] = []
    projects: dict[str, dict[str, Any]] = {}
    for project_id, spec in data.items():
        if not isinstance(project_id, str) or not project_id:
            errors.append("a project id is empty")
            continue
        errors.extend(validate_project(project_id, spec))
        projects[project_id] = spec
    if errors:
        raise ProjectsError("; ".join(errors))
    return projects


# ---------------------------------------------------------------------------
# The day-0 ProjectRecord (a copy for reading only).
# ---------------------------------------------------------------------------

def action_record(action: Mapping[str, Any]) -> dict[str, Any]:
    """The snapshot's Action: effects filled from the fix and harm kinds."""
    probabilities: dict[str, dict[str, float]] = {}
    for effect in action.get("effects") or []:
        kind = effect.get("kind")
        if kind not in ("fix", "harm"):
            continue
        cause = effect.get("cause")
        if not isinstance(cause, str) or not cause:
            # The harm kind counts a mark, not a cause of the machine.
            continue
        slot = probabilities.setdefault(cause, {"fix": 0.0, "harm": 0.0})
        p = float(effect.get("p", 0.0))
        if kind == "harm":
            slot["harm"] = p
        else:
            p_by_alt = effect.get("p_by_alt")
            slot["fix"] = float(p_by_alt[0] if p_by_alt else p)
    return schema.new(
        "Action",
        id=str(action["id"]),
        label=str(action["label"]),
        needs=[" & ".join(alternative) for alternative in action["needs"]],
        minutes=int(action["minutes"]),
        effects={
            cause: schema.new("EffectProbability", fix=value["fix"],
                              harm=value["harm"])
            for cause, value in probabilities.items()
        },
        result=str(action["result"]),
    )


def observe_text(spec: Mapping[str, Any]) -> str:
    return ", ".join(spec.get("observe") or {})


def initial_record(project_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
    """The ProjectRecord of day 0."""
    return schema.new(
        "ProjectRecord",
        id=project_id,
        title=str(spec["title"]),
        file=str(spec["file"]),
        status="open",
        causes=[
            schema.new("Cause", id=str(cause["id"]), fixed=False)
            for cause in spec.get("causes") or []
        ],
        actions=[action_record(action) for action in spec.get("actions") or []],
        observe=observe_text(spec),
        tries=[],
        deadline=spec.get("deadline"),
        marks={str(name): int(value) for name, value in
               (spec.get("marks") or {}).items()},
    )


# ---------------------------------------------------------------------------
# Needs.
# ---------------------------------------------------------------------------

def alternatives_met(action: Mapping[str, Any], state: Mapping[str, Any],
                     world: Any, project_id: str, day: int,
                     draws: Any = None) -> int | None:
    """The index of the first alternative that holds, or None (unmet)."""
    alternatives = action.get("needs") or []
    if not alternatives:
        return 0
    context = needs.NeedsContext(state=state, day=day, world=world,
                                 draws=draws, project_id=project_id)
    for index, alternative in enumerate(alternatives):
        if all(needs.holds(needs.parse(predicate), context)
               for predicate in alternative):
            return index
    return None


# ---------------------------------------------------------------------------
# The draws and effects.
# ---------------------------------------------------------------------------

def draw_key(project_id: str, day: int, step: int, action_id: str,
             suffix: str) -> str:
    return f"proj:{project_id}:{day}:{step}:{action_id}{suffix}"


def _draw(draws: Any, key: str, used_for: str, step: int) -> float:
    return draws.life(key, used_for, beat="free", step=step)


def _cause_index(record: Mapping[str, Any], cause: str) -> int | None:
    for index, item in enumerate(record.get("causes") or []):
        if item.get("id") == cause:
            return index
    return None


def _mark_value(state: Mapping[str, Any], project_id: str, mark: str) -> int:
    record = state["projects"][project_id]
    value = (record.get("marks") or {}).get(mark, 0)
    return int(value) if isinstance(value, int) else 0


def _fix_p(effect: Mapping[str, Any], alternative: int | None,
           state: Mapping[str, Any], project_id: str, day: int) -> float:
    p = float(effect.get("p", 0.0))
    p_by_alt = effect.get("p_by_alt")
    if p_by_alt and alternative is not None and alternative < len(p_by_alt):
        p = float(p_by_alt[alternative])
    p_if_mark = effect.get("p_if_mark")
    if isinstance(p_if_mark, dict):
        value = _mark_value(state, project_id, str(p_if_mark.get("mark", "")))
        before = bool(p_if_mark.get("before_today"))
        if value > 0 and (not before or value < day):
            p = float(p_if_mark.get("p", p))
    return p


def _observe_line(project_id: str, spec: Mapping[str, Any],
                  state: Mapping[str, Any], strip: str, action_id: str,
                  step: int, day: int, draws: Any) -> str:
    rule = (spec.get("observe") or {}).get(strip)
    if not isinstance(rule, dict):
        return ""
    record = state["projects"][project_id]
    fixed = {
        str(cause["id"]): bool(cause.get("fixed"))
        for cause in record.get("causes") or []
    }
    for line in rule.get("lines") or []:
        when = line.get("when") or {}
        if all(fixed.get(cause) is wanted for cause, wanted in when.items()):
            if "text" in line:
                return str(line["text"])
            low, high = (int(value) for value in line["range"])
            u = _draw(draws,
                      draw_key(project_id, day, step, action_id, ":observe"),
                      "project observe", step)
            value = low + int(u * (high - low + 1))
            value = min(high, value)
            for mark, add_range in (rule.get("add") or {}).items():
                if _mark_value(state, project_id, str(mark)) > 0:
                    add_low, add_high = (int(item) for item in add_range)
                    extra = _draw(
                        draws,
                        draw_key(project_id, day, step, action_id,
                                 f":observe:{mark}"),
                        "project observe add", step)
                    value += add_low + int(extra * (add_high - add_low + 1))
                    value = min(value, high + add_high)
            return str(rule.get("line", "{n}")).replace("{n}", str(value))
    return ""


def apply_action(state: dict[str, Any], world: Any, draws: Any,
                 recorder: StateRecorder, project_id: str, action: Mapping[str, Any],
                 alternative: int | None, day: int, step: int,
                 *, beat: str = "free") -> str:
    """Apply one action's effects; return the answer line.

    ``alternative`` is the index of the first needs alternative that held, or
    None.  An unmet action returns its ``unmet`` line and has no effect.
    """
    if alternative is None and action.get("needs"):
        return str(action.get("unmet", ""))
    record = state["projects"][project_id]
    observed: list[str] = []
    for effect in action.get("effects") or []:
        kind = effect.get("kind")
        if kind == "fix":
            cause = str(effect["cause"])
            index = _cause_index(record, cause)
            if index is None or record["causes"][index].get("fixed"):
                continue
            p = _fix_p(effect, alternative, state, project_id, day)
            u = _draw(draws,
                      draw_key(project_id, day, step, str(action["id"]),
                               f":fix:{cause}"),
                      "project fix", step)
            if u < p:
                recorder.set(f"/projects/{project_id}/causes/{index}/fixed",
                             True, CAUSE)
        elif kind == "harm":
            mark = str(effect["mark"])
            u = _draw(draws,
                      draw_key(project_id, day, step, str(action["id"]),
                               f":harm:{mark}"),
                      "project harm", step)
            if u < float(effect.get("p", 0.0)):
                recorder.set(f"/projects/{project_id}/marks/{mark}",
                             _mark_value(state, project_id, mark) + 1, CAUSE)
        elif kind == "unharm":
            mark = str(effect["mark"])
            current = _mark_value(state, project_id, mark)
            changed = max(0, current - int(effect.get("n", 0)))
            if changed != current:
                recorder.set(f"/projects/{project_id}/marks/{mark}", changed,
                             CAUSE)
        elif kind == "count":
            mark = str(effect["mark"])
            recorder.set(f"/projects/{project_id}/marks/{mark}",
                         _mark_value(state, project_id, mark) + 1, CAUSE)
        elif kind == "find":
            mark = str(effect.get("after_mark"))
            if _mark_value(state, project_id, mark) >= int(effect.get("after_n", 0)):
                cause = str(effect["cause"])
                u = _draw(draws,
                          draw_key(project_id, day, step, str(action["id"]),
                                   f":find:{cause}"),
                          "project find", step)
                if u < float(effect.get("p", 0.0)):
                    recorder.set(
                        f"/projects/{project_id}/marks/found_{cause}", 1, CAUSE)
        elif kind == "learn":
            mark = str(effect["mark"])
            value = day if mark in DAY_MARKS else 1
            recorder.set(f"/projects/{project_id}/marks/{mark}", value, CAUSE)
        elif kind == "reveal":
            cause = str(effect["cause"])
            when_fixed = str(effect.get("when_fixed"))
            index = _cause_index(record, when_fixed)
            if index is not None and record["causes"][index].get("fixed"):
                recorder.set(f"/projects/{project_id}/marks/found_{cause}", 1,
                             CAUSE)
        elif kind == "observe":
            line = _observe_line(project_id, world.projects[project_id], state,
                                 str(effect.get("strip")), str(action["id"]),
                                 step, day, draws)
            if line:
                observed.append(line)
    if observed:
        return " ".join(observed)
    return str(action.get("result", ""))


def is_solved(record: Mapping[str, Any]) -> bool:
    causes = record.get("causes") or []
    return bool(causes) and all(bool(cause.get("fixed")) for cause in causes)


def solve(state: dict[str, Any], recorder: StateRecorder, project_id: str,
          spec: Mapping[str, Any]) -> list[str]:
    """Set a solved status and pay once; return the answer lines."""
    record = state["projects"][project_id]
    if record.get("status") != "open" or not is_solved(record):
        return []
    recorder.set(f"/projects/{project_id}/status", "solved", STATUS_CAUSE)
    lines = ["Returned working."]
    paid = spec.get("paid_zl")
    if paid:
        recorder.add("/person/money/tin", int(paid), PAID_CAUSE, lo=0)
    return lines


def append_try(recorder: StateRecorder, project_id: str, day: int,
               action_id: str, result: str) -> None:
    recorder.append(
        f"/projects/{project_id}/tries",
        schema.new("ProjectTry", day=day, action_id=action_id, result=result),
        CAUSE,
    )


__all__ = [
    "CAUSE",
    "DEFAULT_ANSWER",
    "EFFECT_KINDS",
    "PAID_CAUSE",
    "STATUS_CAUSE",
    "ProjectsError",
    "action_record",
    "alternatives_met",
    "append_try",
    "apply_action",
    "draw_key",
    "initial_record",
    "is_solved",
    "load_projects",
    "observe_text",
    "solve",
    "validate_project",
]
