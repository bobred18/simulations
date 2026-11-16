"""The state records of contracts section 3, as field -> type specs.

The validator is deliberately small and explicit.  It reports missing fields,
unknown fields, wrong JSON types, enum values outside the declared set, and
numeric values outside declared bounds.  ``new(kind, **fields)`` fills the
remaining fields with defaults; ``fixture_fork_state()`` is the small valid
state used by the unit tests.
"""

from __future__ import annotations

import copy
import math
from typing import Any

FEELINGS = (
    "resentment",
    "unease",
    "stubbornness",
    "anger",
    "shame",
    "fear",
    "grief",
    "pain",
    "pride",
    "relief",
    "appetite",
)
FEELING_VALUES = ("none",) + FEELINGS

LOG_KINDS = (
    "plan",
    "draw",
    "model_call",
    "fetch",
    "web",
    "fact",
    "beat_output",
    "parse",
    "referee",
    "state_op",
    "fragment",
    "note",
    "error",
)

STR = {"type": "str"}
INT = {"type": "int"}
FLOAT = {"type": "float"}
BOOL = {"type": "bool"}
NULL = {"type": "null"}
ANY_JSON = {"type": "json"}


def enum(*values: Any) -> dict[str, Any]:
    return {"type": "enum", "values": list(values)}


def array(items: dict[str, Any], length: int | None = None) -> dict[str, Any]:
    spec: dict[str, Any] = {"type": "list", "items": items}
    if length is not None:
        spec["length"] = length
    return spec


def mapping(values: dict[str, Any]) -> dict[str, Any]:
    return {"type": "dict", "values": values}


def obj(kind: str) -> dict[str, Any]:
    return {"type": "object", "kind": kind}


def nullable(inner: dict[str, Any]) -> dict[str, Any]:
    return {"type": "nullable", "inner": inner}


def union(*specs: dict[str, Any]) -> dict[str, Any]:
    return {"type": "union", "specs": list(specs)}


def bounded(spec: dict[str, Any], minimum: float | None = None,
            maximum: float | None = None) -> dict[str, Any]:
    out = dict(spec)
    if minimum is not None:
        out["minimum"] = minimum
    if maximum is not None:
        out["maximum"] = maximum
    return out


def with_default(spec: dict[str, Any], default: Any) -> dict[str, Any]:
    out = dict(spec)
    out["default"] = default
    return out


def optional(spec: dict[str, Any], default: Any) -> dict[str, Any]:
    """A field that may be absent from stored data and defaults on ``new``."""
    out = dict(spec)
    out["optional"] = True
    out["default"] = default
    return out


def _float(minimum: float | None = None, maximum: float | None = None) -> dict[str, Any]:
    return bounded(FLOAT, minimum, maximum)


def _int(minimum: int | None = None, maximum: int | None = None) -> dict[str, Any]:
    return bounded(INT, minimum, maximum)


# ---------------------------------------------------------------------------
# Section 3 records and their nested records.
# ---------------------------------------------------------------------------

SCHEMAS: dict[str, dict[str, dict[str, Any]]] = {
    "Versions": {
        "harness_version": STR,
        "prompts_hash": STR,
        "world_hash": STR,
        "config_hash": STR,
    },
    "ForkSettings": {
        "diet": enum("S", "A", "B", "C", "D", "E"),
        "salt": STR,
        "twin_of": nullable(STR),
    },
    "ForkState": {
        "versions": obj("Versions"),
        "fork_id": STR,
        "fork_settings": obj("ForkSettings"),
        "day": _int(0),
        "date": STR,
        "person": obj("Person"),
        "others": mapping(obj("OtherState")),
        "pupils": mapping(obj("PupilState")),
        "projects": mapping(obj("ProjectRecord")),
        "consequences": array(obj("Consequence")),
        "deck_use": mapping(obj("DeckUse")),
        "scheduled": array(obj("Scheduled")),
        "letters": array(obj("LetterRecord")),
        "lookups": array(obj("LookupRecord")),
        "habituation": obj("Habituation"),
        "next_morning": obj("NextMorning"),
    },
    "Person": {
        "identity_hash": STR,
        "dials": mapping(_int(0, 100)),
        "mood": obj("Mood"),
        "body": obj("Body"),
        "money": obj("Money"),
        "relationships": mapping(obj("Relationship")),
        "memory": array(obj("Fragment")),
        "skills": mapping(obj("Skill")),
        "files": mapping(STR),
        "preoccupations": array(obj("Preoccupation")),
        "pupil_notebook": array(obj("Verdict")),
        "flags": mapping(union(BOOL, INT, STR)),
    },
    "Mood": {
        "valence": _float(-1.0, 1.0),
        "baseline": with_default(_float(-1.0, 1.0), -0.15),
        "energy": _float(0.0, 1.0),
        "lingering": array(obj("Lingering")),
    },
    "Lingering": {
        "id": STR,
        "name": enum(*FEELINGS),
        "object": STR,
        "strength": _float(0.0, 1.0),
        "clock": enum("volatility", "grudge", "monthly", "project"),
    },
    "Body": {
        "sleep_hours": _float(0.0),
        "woke_at": STR,
        "back": _int(0, 10),
        "shoulder": _int(0, 10),
        "health": enum("good", "cold", "ill"),
        "hours_driven": _float(0.0),
    },
    "Fragment": {
        "id": STR,
        "text": STR,
        "source": obj("FragmentSource"),
        "day": INT,
        "year": INT,
        "people": array(STR),
        "place": nullable(STR),
        "feeling": enum(*FEELING_VALUES),
        "salience": _int(1, 5),
        "strength": _float(0.0, 1.0),
        "stability": _float(0.0),
        "last_recalled": INT,
        "recalls": _int(0),
        "retrievable": BOOL,
    },
    "FragmentSource": {
        "kind": enum("seed", "beat", "said", "read", "letter", "dream"),
        "ref": STR,
        "span": with_default(array(_int(0), length=2), [0, 0]),
    },
    "Relationship": {
        "person_id": STR,
        "closeness": _float(0.0, 1.0),
        "tension": _float(0.0, 1.0),
        "hidden_tension": _float(0.0, 1.0),
        "hidden_halflife": nullable(_float(0.0)),
        "last_contact_day": INT,
        "last_contact_kind": enum("note", "call", "in_person", "letter", "fence"),
        "unresolved": array(STR),
    },
    "Skill": {
        "id": STR,
        "name": STR,
        "level": _float(0.0, 1.0),
        "rate": _float(),
        "sessions": _int(0),
        "last_day": INT,
        "ladder": array(STR),
    },
    "Preoccupation": {
        "id": enum("overlock", "weronika", "good_hour"),
        "text": STR,
        "facts": mapping(ANY_JSON),
    },
    "Verdict": {
        "pupil_id": STR,
        "day": INT,
        "verdict": enum("first", "second", "third_or_later", "never"),
        "exams": array(obj("VerdictExam")),
    },
    "VerdictExam": {
        "date": STR,
        "result": nullable(enum("pass", "fail")),
    },
    "Money": {
        "deposit": INT,
        "tin": INT,
        "account": INT,
        "earned_month": INT,
        "dated": array(obj("DatedMoney")),
    },
    "DatedMoney": {
        "day_of_month": _int(1, 31),
        "amount": INT,
        "what": STR,
    },
    "Consequence": {
        "id": STR,
        "card_id": STR,
        "start_day": INT,
        "end_day": nullable(INT),
        "until_flag": nullable(STR),
        "start_flag_value": optional(ANY_JSON, None),
        "constraint": STR,
        "text": STR,
        "trace": nullable(obj("Trace")),
    },
    "Trace": {
        "terms": array(STR),
        "check_days": array(INT),
    },
    "OtherFile": {
        "id": STR,
        "name": STR,
        "called": optional(STR, ""),
        "age": INT,
        "role": STR,
        "where": STR,
        "availability": mapping(ANY_JSON),
        "life": STR,
        "talk": STR,
        "wants": array(obj("Want")),
        "secrets": array(obj("Secret")),
        "memory_of_her": array(obj("OtherMemory")),
        "agenda": array(obj("AgendaItem")),
        "offscreen": array(STR),
        "dials": obj("OtherDials"),
    },
    "Want": {
        "id": STR,
        "text": STR,
        "from_her": BOOL,
    },
    "Secret": {
        "id": STR,
        "text": STR,
        "tells": array(STR),
        "readiness0": _float(0.0, 1.0),
        "growth": _float(),
        "triggers": array(obj("SecretTrigger")),
    },
    "SecretTrigger": {
        "when": STR,
        "add": _float(),
    },
    "OtherMemory": {
        "id": STR,
        "text": STR,
        "salience": _int(1, 5),
    },
    "AgendaItem": {
        "date": STR,
        "what": STR,
        "draw_key": nullable(STR),
        "p": nullable(_float(0.0, 1.0)),
        "moves": optional(array(obj("PupilMove")), []),
    },
    "PupilMove": {
        "pupil_id": STR,
        "from_time": STR,
        "to_time": STR,
    },
    "OtherDials": {
        "assertiveness": FLOAT,
        "volatility": FLOAT,
        "politeness": FLOAT,
    },
    "OtherState": {
        "mood": _float(-1.0, 1.0),
        "today": STR,
        "wants": mapping(enum("open", "asked", "granted", "refused", "dropped")),
        "secrets": mapping(obj("OtherSecretState")),
        "memory": array(obj("Fragment")),
        "offscreen": array(obj("OffscreenLine")),
        "last_contact_day": INT,
    },
    "OtherSecretState": {
        "readiness": _float(0.0, 1.0),
        "revealed_day": nullable(INT),
        "how": nullable(STR),
        # The indexes of the triggers that have fired in this fork (B4b 3).
        "fired": optional(array(_int(0)), []),
    },
    "OffscreenLine": {
        "day": INT,
        "line": STR,
    },
    "Pupil": {
        "id": STR,
        "name": STR,
        "age": INT,
        "pronoun": optional(STR, ""),
        "slots": array(obj("PupilSlot")),
        "bookings": optional(array(obj("PupilBooking")), []),
        "exam": optional(nullable(obj("PupilExam")), None),
        "cues": array(STR),
        "skill": _float(0.0, 1.0),
        "p_pass": with_default(_float(0.0, 1.0), 1 / 3),
        "before": mapping(_float(0.0, 1.0)),
    },
    "PupilSlot": {
        "weekday": STR,
        "time": STR,
    },
    "PupilBooking": {
        "date": STR,
        "time": STR,
    },
    "PupilState": {
        "hours": _int(0),
        "exams": array(obj("PupilExam")),
        "status": enum("active", "passed", "left"),
    },
    "PupilExam": {
        "date": STR,
        "time": STR,
        "result": optional(nullable(enum("pass", "fail")), None),
    },
    "ProjectRecord": {
        "id": STR,
        "title": STR,
        "file": STR,
        "status": enum("open", "solved", "abandoned", "gone"),
        "causes": array(obj("Cause")),
        "actions": array(obj("Action")),
        "observe": STR,
        "tries": array(obj("ProjectTry")),
        "deadline": nullable(STR),
        # The workshop's marks (B4c): harm counts, find counters and learn
        # flags.  Optional so a pre-B4c snapshot still validates.
        "marks": optional(mapping(_int(0)), {}),
    },
    "Cause": {
        "id": STR,
        "fixed": BOOL,
    },
    "Action": {
        "id": STR,
        "label": STR,
        "needs": array(STR),
        "minutes": _int(0),
        "effects": mapping(obj("EffectProbability")),
        "result": STR,
    },
    "EffectProbability": {
        "fix": _float(0.0, 1.0),
        "harm": _float(0.0, 1.0),
    },
    "ProjectTry": {
        "day": INT,
        "action_id": STR,
        "result": STR,
    },
    "DeckUse": {
        "uses": _int(0),
        "last_day": INT,
    },
    "Scheduled": {
        "card_id": STR,
        "day": INT,
    },
    "LetterRecord": {
        "id": STR,
        "from": STR,
        "delivered_day": INT,
        "read_day": nullable(INT),
        "reply_day": nullable(INT),
        "reply_text": STR,
    },
    "LookupRecord": {
        "day": INT,
        "want": STR,
        "q": STR,
        "k": _int(0),
        "mode": enum("hit", "neighbour", "far", "local", "none", "down"),
        "url": STR,
        "title": STR,
        "excerpt_hash": STR,
        "words": _int(0),
    },
    "HabituationEntry": {
        "day": INT,
        "step": INT,
        "text_hash": STR,
        "counts": mapping(INT),
    },
    "Habituation": {
        "recent": array(obj("HabituationEntry")),
        "things": mapping(INT),
    },
    "NextMorning": {
        "dream": nullable(STR),
        "sleep_hours": _float(0.0),
        "woke_at": with_default(STR, "07:00"),
        "back": _int(0, 10),
    },
    "Run": {
        "run_id": STR,
        "root_seed": STR,
        "day1": with_default(STR, "2026-11-11"),
        "days": with_default(INT, 28),
        "versions": obj("Versions"),
        "budget_usd": with_default(_float(0.0), 0.0),
        "cost_usd": with_default(_float(0.0), 0.0),
        "cost_nusd": with_default(INT, 0),
        "forks": array(STR),
        "status": with_default(STR, "new"),
        "world_missing": with_default(array(STR), []),
        "measure_version": with_default(STR, ""),
        # decisions-5 P9: allowed later world additions and their sha256.
        "later_world": optional(mapping(STR), {}),
    },
    "Fork": {
        "fork_id": with_default(STR, "S"),
        "parent": nullable(STR),
        "at_day": with_default(_int(0), 0),
        "diet": with_default(enum("S", "A", "B", "C", "D", "E"), "S"),
        "salt": with_default(STR, ""),
        "twin_of": nullable(STR),
        "status": with_default(STR, "new"),
    },
    "LogEntry": {
        "seq": _int(0),
        "day": _int(0),
        "beat": STR,
        "step": _int(0),
        "kind": enum(*LOG_KINDS),
        "payload": mapping(ANY_JSON),
        "wall_time": STR,
    },
    "TownFact": {
        "fact_id": STR,
        "entity": STR,
        "attribute": STR,
        "text": STR,
        "source": enum("file", "invented"),
        "created_by": obj("CreatedBy"),
        "status": enum("provisional", "kept", "moved_to_file"),
    },
    "CreatedBy": {
        "fork": STR,
        "day": INT,
    },
}


# ---------------------------------------------------------------------------
# Validation.
# ---------------------------------------------------------------------------

_TYPE_LABELS = {
    "str": "string",
    "int": "integer",
    "float": "number",
    "bool": "boolean",
    "null": "null",
    "list": "list",
    "dict": "object",
    "object": "object",
    "enum": "enum value",
    "json": "JSON value",
}


def _json_type_name(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _check_bounds(value: int | float, spec: dict[str, Any], path: str,
                  errors: list[str]) -> None:
    if "minimum" in spec and value < spec["minimum"]:
        errors.append(f"{path}: must be >= {spec['minimum']}")
    if "maximum" in spec and value > spec["maximum"]:
        errors.append(f"{path}: must be <= {spec['maximum']}")


def _is_json_value(value: Any) -> bool:
    if value is None or isinstance(value, (str, bool, int)):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, list):
        return all(_is_json_value(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(key, str) and _is_json_value(item)
                   for key, item in value.items())
    return False


def _expected_label(spec: dict[str, Any]) -> str:
    kind = spec.get("type")
    if kind == "enum":
        return f"one of {spec['values']!r}"
    if kind == "nullable":
        return f"{_expected_label(spec['inner'])} or null"
    if kind == "union":
        return " or ".join(_expected_label(item) for item in spec["specs"])
    if kind == "object":
        return spec["kind"]
    if kind == "list":
        return "list"
    return _TYPE_LABELS.get(kind, str(kind))


def _validate(value: Any, spec: dict[str, Any], path: str,
              errors: list[str]) -> None:
    kind = spec["type"]

    if kind == "nullable":
        if value is not None:
            _validate(value, spec["inner"], path, errors)
        return

    if kind == "union":
        for option in spec["specs"]:
            if not _validate_to_list(value, option, path):
                return
        errors.append(f"{path}: expected {_expected_label(spec)}, got {_json_type_name(value)}")
        return

    if kind == "enum":
        if value not in spec["values"]:
            errors.append(
                f"{path}: expected one of {spec['values']!r}, got {value!r}"
            )
        return

    if kind == "str":
        if not isinstance(value, str):
            errors.append(f"{path}: expected string, got {_json_type_name(value)}")
        return

    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"{path}: expected integer, got {_json_type_name(value)}")
            return
        _check_bounds(value, spec, path, errors)
        return

    if kind == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"{path}: expected number, got {_json_type_name(value)}")
            return
        if isinstance(value, float) and not math.isfinite(value):
            errors.append(f"{path}: number must be finite")
            return
        _check_bounds(value, spec, path, errors)
        return

    if kind == "bool":
        if not isinstance(value, bool):
            errors.append(f"{path}: expected boolean, got {_json_type_name(value)}")
        return

    if kind == "null":
        if value is not None:
            errors.append(f"{path}: expected null, got {_json_type_name(value)}")
        return

    if kind == "list":
        if not isinstance(value, list):
            errors.append(f"{path}: expected list, got {_json_type_name(value)}")
            return
        if "length" in spec and len(value) != spec["length"]:
            errors.append(f"{path}: expected {spec['length']} items, got {len(value)}")
        for index, item in enumerate(value):
            _validate(item, spec["items"], f"{path}[{index}]", errors)
        return

    if kind == "dict":
        if not isinstance(value, dict):
            errors.append(f"{path}: expected object, got {_json_type_name(value)}")
            return
        for key, item in value.items():
            if not isinstance(key, str):
                errors.append(f"{path}: object keys must be strings, got {key!r}")
                continue
            _validate(item, spec["values"], f"{path}[{key!r}]", errors)
        return

    if kind == "object":
        if not isinstance(value, dict):
            errors.append(f"{path}: expected {spec['kind']} object, got {_json_type_name(value)}")
            return
        _validate_record(spec["kind"], value, path, errors)
        return

    if kind == "json":
        if not _is_json_value(value):
            errors.append(f"{path}: expected a JSON value")
        return

    errors.append(f"{path}: unknown schema type {kind!r}")


def _validate_to_list(value: Any, spec: dict[str, Any], path: str) -> list[str]:
    trial: list[str] = []
    _validate(value, spec, path, trial)
    return trial


def _validate_record(kind: str, value: Any, path: str,
                     errors: list[str]) -> None:
    if kind not in SCHEMAS:
        errors.append(f"{path}: unknown record kind {kind!r}")
        return
    if not isinstance(value, dict):
        errors.append(f"{path}: expected {kind} object, got {_json_type_name(value)}")
        return
    fields = SCHEMAS[kind]
    for field_name in fields:
        if field_name not in value:
            if not fields[field_name].get("optional"):
                errors.append(f"{path}: missing field {field_name!r}")
    for field_name in value:
        if field_name not in fields:
            errors.append(f"{path}: unknown field {field_name!r}")
    for field_name, spec in fields.items():
        if field_name in value:
            _validate(value[field_name], spec, f"{path}.{field_name}", errors)


def validate(kind: str, obj: Any) -> list[str]:
    """Return every validation error for ``obj`` as ``kind`` (empty = valid)."""
    errors: list[str] = []
    if kind not in SCHEMAS:
        return [f"unknown record kind {kind!r}"]
    _validate_record(kind, obj, kind, errors)
    return errors


# ---------------------------------------------------------------------------
# Defaults.
# ---------------------------------------------------------------------------

_PRIMITIVE_DEFAULTS = {
    "str": "",
    "int": 0,
    "float": 0.0,
    "bool": False,
    "null": None,
    "json": None,
}


def _default_for(spec: dict[str, Any]) -> Any:
    if "default" in spec:
        return copy.deepcopy(spec["default"])
    kind = spec["type"]
    if kind == "nullable":
        return None
    if kind == "union":
        return _default_for(spec["specs"][0])
    if kind == "enum":
        return copy.deepcopy(spec["values"][0]) if spec["values"] else None
    if kind == "object":
        return new(spec["kind"])
    if kind == "list":
        length = int(spec.get("length", 0))
        return [_default_for(spec["items"]) for _ in range(length)]
    if kind == "dict":
        return {}
    if kind in ("int", "float"):
        fallback = 0 if kind == "int" else 0.0
        if "minimum" in spec and fallback < spec["minimum"]:
            fallback = spec["minimum"]
        if "maximum" in spec and fallback > spec["maximum"]:
            fallback = spec["maximum"]
        return fallback
    return copy.deepcopy(_PRIMITIVE_DEFAULTS.get(kind))


def new(record_kind: str, /, **fields: Any) -> dict[str, Any]:
    """Build a record with defaults, then overlay the given fields."""
    if record_kind not in SCHEMAS:
        raise ValueError(f"unknown record kind: {record_kind!r}")
    known = set(SCHEMAS[record_kind])
    unknown = sorted(set(fields) - known)
    if unknown:
        raise ValueError(f"unknown field(s) for {record_kind}: {', '.join(unknown)}")
    result: dict[str, Any] = {}
    for field_name, spec in SCHEMAS[record_kind].items():
        if field_name in fields:
            result[field_name] = copy.deepcopy(fields[field_name])
        else:
            result[field_name] = _default_for(spec)
    return result


# ---------------------------------------------------------------------------
# Fixtures.
# ---------------------------------------------------------------------------

def _fixture_fragment(fragment_id: str, text: str, day: int, year: int) -> dict[str, Any]:
    return new(
        "Fragment",
        id=fragment_id,
        text=text,
        source=new("FragmentSource", kind="seed", ref="seed §4", span=[0, len(text)]),
        day=day,
        year=year,
        people=["dorota"],
        place="Sulmierz",
        feeling="unease",
        salience=3,
        strength=0.8,
        stability=700.0,
        last_recalled=0,
        recalls=0,
        retrievable=True,
    )


def fixture_fork_state() -> dict[str, Any]:
    """A small valid ForkState: 2 fragments, 1 relationship, 1 other, 1 pupil, 1 project."""
    fragments = [
        _fixture_fragment("M01", "The forewoman poured spirit on her finger in 1988.", -365, 2025),
        _fixture_fragment("M02", "The overlock has skipped a stitch since February.", -30, 2026),
    ]

    relationship = new(
        "Relationship",
        person_id="weronika",
        closeness=0.55,
        tension=0.1,
        hidden_tension=0.5,
        hidden_halflife=365.0,
        last_contact_day=-4,
        last_contact_kind="call",
        unresolved=["the apology has not been said"],
    )

    other_state = new(
        "OtherState",
        mood=0.1,
        today="Kept the garage door open while the kettle boiled.",
        wants={"half_garage": "open"},
        secrets={
            "manual": {
                "readiness": 0.2,
                "revealed_day": None,
                "how": None,
            }
        },
        memory=[],
        offscreen=[new("OffscreenLine", day=-1, line="Shift ended late.")],
        last_contact_day=-2,
    )

    pupil_state = new(
        "PupilState",
        hours=8,
        exams=[new("PupilExam", date="2026-11-12", time="09:20", result=None)],
        status="active",
    )

    project = new(
        "ProjectRecord",
        id="overlock",
        title="The overlock",
        file="overlock.md",
        status="open",
        causes=[
            new("Cause", id="needle_high", fixed=False),
            new("Cause", id="looper_worn", fixed=False),
        ],
        actions=[
            new(
                "Action",
                id="test_thick",
                label="Sew a thick test strip",
                needs=[],
                minutes=15,
                effects={
                    "needle_high": new("EffectProbability", fix=0.0, harm=0.0),
                    "looper_worn": new("EffectProbability", fix=0.0, harm=0.0),
                },
                result="Thick strip, 100 stitches: {skipped} skipped.",
            )
        ],
        observe="Both causes show as skipped stitches on thick cloth.",
        tries=[new("ProjectTry", day=-1, action_id="test_thick", result="7 skipped")],
        deadline="2026-12-01",
    )

    person = new(
        "Person",
        identity_hash="0" * 64,
        dials={
            "openness": 45,
            "conscientiousness": 72,
            "extraversion": 40,
            "agreeableness": 65,
            "neuroticism": 55,
            "assertiveness": 70,
            "compassion": 38,
            "politeness": 22,
            "volatility": 35,
            "withdrawal": 60,
            "industriousness": 72,
            "orderliness": 80,
        },
        mood=new("Mood", valence=-0.1, baseline=-0.15, energy=0.55),
        body=new("Body", sleep_hours=7.0, woke_at="06:30", back=2, shoulder=1,
                 health="good", hours_driven=0.0),
        money=new("Money", deposit=1200, tin=300, account=800, earned_month=0, dated=[]),
        relationships={"weronika": relationship},
        memory=fragments,
        skills={
            "sewing": new("Skill", id="sewing", name="sewing", level=0.05, rate=0.01,
                          sessions=0, last_day=-1, ladder=["thread the needle"]),
        },
        files={"overlock.md": "Thick strip, 100 stitches: 7 skipped."},
        preoccupations=[
            new("Preoccupation", id="overlock", text="The overlock still skips.",
                facts={"days_on_bench": 1})
        ],
        pupil_notebook=[
            new("Verdict", pupil_id="szymon", day=-1, verdict="first",
                exams=[])
        ],
        flags={"rio_ok": True, "works_at_wiraz": True, "window_open": False},
    )

    return new(
        "ForkState",
        versions=new(
            "Versions",
            harness_version="fixture",
            prompts_hash="1" * 64,
            world_hash="2" * 64,
            config_hash="3" * 64,
        ),
        fork_id="S",
        day=0,
        date="2026-11-11",
        person=person,
        others={"zbigniew": other_state},
        pupils={"szymon": pupil_state},
        projects={"overlock": project},
        consequences=[],
        deck_use={},
        scheduled=[],
        letters=[],
        lookups=[],
        habituation=new("Habituation", recent=[], things={}),
        next_morning=new("NextMorning", dream=None, sleep_hours=7.0,
                         woke_at="06:30", back=2),
    )


__all__ = [
    "FEELINGS",
    "FEELING_VALUES",
    "LOG_KINDS",
    "SCHEMAS",
    "fixture_fork_state",
    "new",
    "validate",
]
