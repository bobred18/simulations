"""Canonical per-fork-day JSONL logs (contracts 3.13)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from sim.core import canon, schema


class LogValidationError(ValueError):
    """A log payload does not match the contract for its kind."""


_PAYLOAD_FIELDS = {
    "model_call": {
        "required": {
            "call_id", "purpose", "model", "params", "request_blob",
            "request_hash", "response_text", "usage", "cost_usd", "cost_nusd", "wall_ms",
        },
        "optional": {"reasoning_text"},
    },
    "draw": {
        "required": {"scope", "key", "u", "used_for"},
        "optional": {"forced"},
    },
    "state_op": {
        "required": {"op", "path", "before", "after", "cause"},
        "optional": set(),
    },
    "fetch": {
        "required": {"cache_key", "hit"},
        "optional": {"query", "url"},
    },
    "web": {
        "required": {"cache_key", "hit"},
        "optional": {"query", "url"},
    },
    "fact": {
        "required": {"entity", "attribute", "fact_id", "created"},
        "optional": set(),
    },
}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_payload(kind: str, payload: Any) -> list[str]:
    """Validate the payload for a log kind, where the contract fixes it."""
    if not isinstance(payload, dict):
        return [f"payload: expected object, got {type(payload).__name__}"]
    if kind not in _PAYLOAD_FIELDS:
        return []
    errors: list[str] = []
    spec = _PAYLOAD_FIELDS[kind]
    for field in sorted(spec["required"]):
        if field not in payload:
            errors.append(f"payload: missing field {field!r}")
    for field in sorted(payload):
        if field not in spec["required"] and field not in spec["optional"]:
            errors.append(f"payload: unknown field {field!r}")

    if kind == "model_call":
        for field in ("call_id", "purpose", "model", "request_blob", "request_hash",
                      "response_text"):
            if field in payload and not isinstance(payload[field], str):
                errors.append(f"payload.{field}: expected string")
        if "params" in payload and not isinstance(payload["params"], dict):
            errors.append("payload.params: expected object")
        usage = payload.get("usage")
        if usage is not None:
            if not isinstance(usage, dict):
                errors.append("payload.usage: expected object")
            else:
                for field in ("in", "out", "cache_hit"):
                    if field not in usage:
                        errors.append(f"payload.usage: missing field {field!r}")
                    elif not isinstance(usage[field], int) or isinstance(usage[field], bool) \
                            or usage[field] < 0:
                        errors.append(f"payload.usage.{field}: expected non-negative integer")
                for field in usage:
                    if field not in ("in", "out", "cache_hit"):
                        errors.append(f"payload.usage: unknown field {field!r}")
        if "cost_usd" in payload:
            if not _is_number(payload["cost_usd"]) or payload["cost_usd"] < 0:
                errors.append("payload.cost_usd: expected non-negative number")
        if "cost_nusd" in payload:
            value = payload["cost_nusd"]
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                errors.append("payload.cost_nusd: expected non-negative integer")
        if "wall_ms" in payload and not _is_number(payload["wall_ms"]):
            errors.append("payload.wall_ms: expected number")
        if "reasoning_text" in payload and not isinstance(payload["reasoning_text"], str):
            errors.append("payload.reasoning_text: expected string")

    elif kind == "draw":
        if "scope" in payload and not isinstance(payload["scope"], str):
            errors.append("payload.scope: expected string")
        if "key" in payload and not isinstance(payload["key"], str):
            errors.append("payload.key: expected string")
        if "used_for" in payload and not isinstance(payload["used_for"], str):
            errors.append("payload.used_for: expected string")
        if "u" in payload:
            # Draws are in [0, 1), but the log rounds floats to 4 decimals
            # (canon), so a draw in [0.99995, 1) reads back as 1.0.
            if not _is_number(payload["u"]) or not (0.0 <= payload["u"] <= 1.0):
                errors.append("payload.u: expected number in [0, 1]")
        if "forced" in payload and not isinstance(payload["forced"], str):
            errors.append("payload.forced: expected string")

    elif kind == "state_op":
        for field in ("op", "path", "cause"):
            if field in payload and not isinstance(payload[field], str):
                errors.append(f"payload.{field}: expected string")

    elif kind in {"fetch", "web"}:
        if "cache_key" in payload and not isinstance(payload["cache_key"], str):
            errors.append("payload.cache_key: expected string")
        if "hit" in payload and not isinstance(payload["hit"], bool):
            errors.append("payload.hit: expected boolean")
        if "query" not in payload and "url" not in payload:
            errors.append("payload: fetch needs a query or a url")
        for field in ("query", "url"):
            if field in payload and not isinstance(payload[field], str):
                errors.append(f"payload.{field}: expected string")

    elif kind == "fact":
        for field in ("entity", "attribute", "fact_id"):
            if field in payload and not isinstance(payload[field], str):
                errors.append(f"payload.{field}: expected string")

    return errors


def _utc_wall_time() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class LogWriter:
    """Append canonical LogEntry lines to one fork-day log."""

    def __init__(self, path: str | Path,
                 clock: Callable[[], str] | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock or _utc_wall_time
        self._seq = 0
        self._day: int | None = None
        if self.path.exists() and self.path.stat().st_size:
            existing = read_log(self.path)
            if existing:
                self._seq = existing[-1]["seq"] + 1
                self._day = existing[0]["day"]

    @property
    def next_seq(self) -> int:
        return self._seq

    def write(self, day: int, beat: str, step: int, kind: str,
              payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(day, int) or isinstance(day, bool) or day < 0:
            raise LogValidationError("day must be a non-negative integer")
        if not isinstance(step, int) or isinstance(step, bool) or step < 0:
            raise LogValidationError("step must be a non-negative integer")
        if not isinstance(beat, str):
            raise LogValidationError("beat must be a string")
        if self._day is not None and self._day != day:
            raise LogValidationError(
                f"this log is for day {self._day}, not day {day}"
            )
        payload_errors = validate_payload(kind, payload)
        if payload_errors:
            raise LogValidationError("; ".join(payload_errors))
        entry = {
            "seq": self._seq,
            "day": day,
            "beat": beat,
            "step": step,
            "kind": kind,
            "payload": payload,
            "wall_time": self._clock(),
        }
        errors = schema.validate("LogEntry", entry)
        if errors:
            raise LogValidationError("; ".join(errors))
        data = canon.dumps(entry)
        with self.path.open("ab") as handle:
            handle.write(data)
        self._day = day
        self._seq += 1
        return entry


def read_log(path: str | Path) -> list[dict[str, Any]]:
    """Read and validate a canonical JSONL log; missing file means empty."""
    path = Path(path)
    if not path.exists():
        return []
    entries: list[dict[str, Any]] = []
    with path.open("rb") as handle:
        for line_number, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            try:
                entry = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise LogValidationError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            errors = schema.validate("LogEntry", entry)
            if not errors:
                errors = validate_payload(entry.get("kind"), entry.get("payload"))
            if errors:
                detail = "; ".join(errors)
                raise LogValidationError(f"{path}:{line_number}: {detail}")
            entries.append(entry)
    return entries


__all__ = [
    "LogValidationError",
    "LogWriter",
    "read_log",
    "validate_payload",
]
