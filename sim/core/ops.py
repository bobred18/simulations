"""Logged state operations (contracts 3.13, 4.6).

Every change to a ForkState goes through one of these ops.  A logged op has
exactly the payload fields of contracts 3.13: ``op``, ``path``, ``before``,
``after`` and ``cause``.  Applying the logged ops of a day in order to the
previous snapshot therefore reproduces the day snapshot (I6).
"""

from __future__ import annotations

import copy
from typing import Any

OP_KINDS = ("set", "add", "append", "remove")

# Closed cause vocabulary (contracts 4.6, I5; core review m5).  A new cause is
# a deliberate edit here, never a free string at a call site.
DATED_CAUSES = frozenset({
    "consequence",
    "day_start",
    "exam",
    "fork_start",
    "lesson",
    "letter_read",
    "letter_reply",
    "money",
    "scheduled",
})
FORMULA_CAUSES = frozenset({
    "body_night",
    "buy",
    "closeness_drift",
    "consequence_tick",
    "contact",
    "decay_memory",
    "decay_tension",
    "dream",
    "energy_per_step",
    "file_write",
    "fragmenter",
    "habituation",
    "lookup",
    "mood_night",
    "others_advance",
    "post_arrival",
    "project_action",
    "project_paid",
    "project_status",
    "recall",
    "secret_growth",
    "secret_trigger",
    "skill_practice",
    "verdict",
})
INIT_CAUSES: frozenset[str] = frozenset()


class OpError(ValueError):
    """An operation cannot be applied to this state."""


def validate_cause(cause: Any) -> str:
    """Validate one op cause against the closed vocabulary."""
    if not isinstance(cause, str) or not cause:
        raise OpError(f"op cause must be a non-empty string, got {cause!r}")
    if cause.startswith("card:"):
        card_id = cause[5:]
        if not card_id or ":" in card_id:
            raise OpError(f"bad card cause: {cause!r}")
        return cause
    if cause.startswith("option:"):
        parts = cause.split(":", 2)
        if len(parts) != 3 or not parts[1] or not parts[2]:
            raise OpError(f"bad option cause: {cause!r}")
        return cause
    if cause.startswith("dated:"):
        name = cause[6:]
        if name not in DATED_CAUSES:
            raise OpError(f"unknown dated cause: {cause!r}")
        return cause
    if cause.startswith("formula:"):
        name = cause[8:]
        if name not in FORMULA_CAUSES:
            raise OpError(f"unknown formula cause: {cause!r}")
        return cause
    if cause.startswith("init:"):
        name = cause[5:]
        if name not in INIT_CAUSES:
            raise OpError(f"unknown init cause: {cause!r}")
        return cause
    raise OpError(
        f"cause must be card:<id>, option:<card>:<option>, dated:<name>, "
        f"formula:<name> or init:<name>, got {cause!r}")


def _round_floats(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, list):
        return [_round_floats(item) for item in value]
    if isinstance(value, dict):
        return {key: _round_floats(item) for key, item in value.items()}
    return value


def _parts(path: str) -> list[str]:
    if not isinstance(path, str) or not path.startswith("/"):
        raise OpError(f"op path must start with '/', got {path!r}")
    raw = path.split("/")[1:]
    parts: list[str] = []
    for item in raw:
        if item == "":
            raise OpError(f"op path has an empty segment: {path!r}")
        parts.append(item.replace("~1", "/").replace("~0", "~"))
    return parts


def _container(state: Any, parts: list[str]) -> tuple[Any, str]:
    node = state
    for part in parts[:-1]:
        try:
            if isinstance(node, list):
                node = node[int(part)]
            else:
                node = node[part]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise OpError(f"op path does not exist: /{'/'.join(parts)}") from exc
    return node, parts[-1]


def read_path(state: Any, path: str) -> Any:
    """Read a JSON-pointer-like path; a missing final key reads as None."""
    parts = _parts(path)
    node, last = _container(state, parts)
    if isinstance(node, dict):
        return node.get(last)
    if isinstance(node, list):
        try:
            return node[int(last)]
        except (ValueError, IndexError) as exc:
            raise OpError(f"op path does not exist: {path}") from exc
    raise OpError(f"op path does not exist: {path}")


def write_path(state: Any, path: str, value: Any) -> None:
    parts = _parts(path)
    node, last = _container(state, parts)
    if isinstance(node, dict):
        node[last] = value
        return
    if isinstance(node, list):
        try:
            node[int(last)] = value
            return
        except (ValueError, IndexError) as exc:
            raise OpError(f"op path does not exist: {path}") from exc
    raise OpError(f"op path does not exist: {path}")


def _clamp(value: Any, lo: Any, hi: Any) -> Any:
    if lo is not None and value < lo:
        value = lo
    if hi is not None and value > hi:
        value = hi
    return value


def make_op(state: Any, kind: str, path: str, cause: str, *,
            value: Any = None, delta: Any = None, item: Any = None,
            lo: Any = None, hi: Any = None) -> dict[str, Any]:
    """Build a complete, logged-shape op without applying it."""
    if kind not in OP_KINDS:
        raise OpError(f"unknown op kind: {kind!r}")
    validate_cause(cause)
    before = copy.deepcopy(read_path(state, path))
    if kind == "set":
        after = copy.deepcopy(value)
    elif kind == "add":
        if not isinstance(before, (int, float)) or isinstance(before, bool):
            raise OpError(f"add needs a number at {path}, got {before!r}")
        after = before + delta
        after = _clamp(after, lo, hi)
    elif kind == "append":
        if before is None:
            before = []
        if not isinstance(before, list):
            raise OpError(f"append needs a list at {path}, got {type(before).__name__}")
        after = copy.deepcopy(before) + [copy.deepcopy(item)]
    else:  # remove
        if not isinstance(before, list):
            raise OpError(f"remove needs a list at {path}, got {type(before).__name__}")
        after = [copy.deepcopy(entry) for entry in before if entry != item]
    return {
        "op": kind,
        "path": path,
        "before": _round_floats(before),
        "after": _round_floats(copy.deepcopy(after)),
        "cause": cause,
    }


def apply_op(state: Any, op: dict[str, Any]) -> Any:
    """Apply one op to ``state`` in place and return ``state``.

    A logged op carries its computed ``after`` value, which is authoritative:
    this is what makes replay of the logged ops exact.  For direct callers an
    op may instead carry ``delta`` (add) or ``item`` (append/remove), with
    optional bounds.
    """
    if not isinstance(op, dict):
        raise OpError("op must be an object")
    kind = op.get("op")
    path = op.get("path")
    if kind not in OP_KINDS:
        raise OpError(f"unknown op kind: {kind!r}")
    if not isinstance(path, str):
        raise OpError("op.path must be a string")

    if kind == "set":
        if "after" not in op:
            raise OpError("set op needs an after value")
        write_path(state, path, copy.deepcopy(op["after"]))
        return state

    if kind == "add":
        if "after" in op:
            write_path(state, path, copy.deepcopy(op["after"]))
            return state
        if "delta" not in op:
            raise OpError("add op needs an after value or a delta")
        current = read_path(state, path)
        if not isinstance(current, (int, float)) or isinstance(current, bool):
            raise OpError(f"add needs a number at {path}, got {current!r}")
        write_path(state, path, _clamp(current + op["delta"], op.get("lo"), op.get("hi")))
        return state

    if kind == "append":
        if "after" in op:
            write_path(state, path, copy.deepcopy(op["after"]))
            return state
        current = read_path(state, path) or []
        if not isinstance(current, list):
            raise OpError(f"append needs a list at {path}")
        write_path(state, path, current + [copy.deepcopy(op.get("item"))])
        return state

    if "after" in op:
        write_path(state, path, copy.deepcopy(op["after"]))
        return state
    current = read_path(state, path)
    if not isinstance(current, list):
        raise OpError(f"remove needs a list at {path}")
    write_path(state, path, [entry for entry in current if entry != op.get("item")])
    return state


def apply_ops(state: Any, ops: list[dict[str, Any]]) -> Any:
    for op in ops:
        apply_op(state, op)
    return state


class StateRecorder:
    """Apply and log ops with one writer, one day and one beat/step cursor."""

    def __init__(self, state: Any, log: Any = None, day: int = 0,
                 beat: str = "", step: int = 0):
        self.state = state
        self.log = log
        self.day = day
        self.beat = beat
        self.step = step

    def _emit(self, op: dict[str, Any]) -> dict[str, Any]:
        apply_op(self.state, op)
        if self.log is not None:
            self.log.write(self.day, self.beat, self.step, "state_op", op)
        return op

    def set(self, path: str, value: Any, cause: str) -> dict[str, Any]:
        return self._emit(make_op(self.state, "set", path, cause, value=value))

    def add(self, path: str, delta: Any, cause: str, *,
            lo: Any = None, hi: Any = None) -> dict[str, Any]:
        return self._emit(
            make_op(self.state, "add", path, cause, delta=delta, lo=lo, hi=hi)
        )

    def append(self, path: str, item: Any, cause: str) -> dict[str, Any]:
        return self._emit(make_op(self.state, "append", path, cause, item=item))

    def remove(self, path: str, item: Any, cause: str) -> dict[str, Any]:
        return self._emit(make_op(self.state, "remove", path, cause, item=item))

    # -- helpers used by the night: skip an op when nothing rounded changes --
    def set_if_changed(self, path: str, value: Any, cause: str) -> dict[str, Any] | None:
        before = read_path(self.state, path)
        if _same_written(before, value):
            return None
        return self.set(path, value, cause)

    def add_if_changed(self, path: str, delta: Any, cause: str, *,
                       lo: Any = None, hi: Any = None) -> dict[str, Any] | None:
        before = read_path(self.state, path)
        after = before + delta
        after = _clamp(after, lo, hi)
        if _same_written(before, after):
            return None
        return self.add(path, delta, cause, lo=lo, hi=hi)


def _same_written(before: Any, after: Any) -> bool:
    """True when the two values write the same canonical floats."""
    if isinstance(before, float) or isinstance(after, float):
        try:
            return round(float(before), 4) == round(float(after), 4)
        except (TypeError, ValueError):
            return False
    return before == after


__all__ = [
    "DATED_CAUSES",
    "FORMULA_CAUSES",
    "INIT_CAUSES",
    "OP_KINDS",
    "OpError",
    "StateRecorder",
    "apply_op",
    "apply_ops",
    "make_op",
    "read_path",
    "validate_cause",
    "write_path",
]
