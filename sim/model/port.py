"""ModelPort: purpose resolution, tool refusal, request blobs, logging, budget."""

from __future__ import annotations

import copy
import time
from pathlib import Path
from typing import Any

from sim.core import blobs, canon, run
from sim.core.log import LogWriter
from sim.model.meter import CostMeter, to_nusd, to_usd
from sim.model.types import Generation

FORBIDDEN_KEYS = frozenset({"tools", "tool_choice", "functions"})

# Costs are summed as integer nano-dollars (`cost_nusd`), so the log, the
# meter and run.json agree exactly; `cost_usd` is that number rounded, for reading.


class ToolsRefused(ValueError):
    """A person or other call tried to send tools/functions."""

    def __init__(self, keys: set[str]):
        self.keys = sorted(keys)
        super().__init__(f"refused tool-related key(s): {', '.join(self.keys)}")


def _forbidden_keys(value: Any, found: set[str] | None = None) -> set[str]:
    if found is None:
        found = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if key in FORBIDDEN_KEYS:
                found.add(key)
            _forbidden_keys(item, found)
    elif isinstance(value, list):
        for item in value:
            _forbidden_keys(item, found)
    return found


def _call_parts(call_id: str) -> tuple[str, int, str, int, str]:
    if not isinstance(call_id, str):
        raise ValueError("call_id must be a string")
    parts = call_id.split("/")
    if len(parts) != 5:
        raise ValueError(
            "call_id must look like fork/day:02d/beat/step/attempt, "
            f"got {call_id!r}"
        )
    fork_id, day_text, beat, step_text, attempt_text = parts
    try:
        day = int(day_text)
        step = int(step_text)
        int(attempt_text)
    except ValueError as exc:
        raise ValueError(f"call_id has non-integer day/step/attempt: {call_id!r}") from exc
    if not fork_id or not beat or day < 0 or step < 0:
        raise ValueError(f"invalid call_id: {call_id!r}")
    return fork_id, day, beat, step, attempt_text


class ModelPort:
    """One method, three interchangeable backends."""

    def __init__(self, config: dict[str, Any], backend: Any,
                 meter: CostMeter | None = None, log: Any = None,
                 run_dir: str | Path | None = None,
                 log_path: str | Path | None = None):
        self.config = config
        self.backend = backend
        self.meter = meter or CostMeter(float("inf"))
        self.run_dir = Path(run_dir) if run_dir is not None else None
        if log is not None and log_path is not None:
            raise ValueError("pass log or log_path, not both")
        self._fixed_writer: LogWriter | None = None
        self._fixed_path: Path | None = None
        if isinstance(log, LogWriter):
            self._fixed_writer = log
            self._fixed_path = log.path
        elif log is not None:
            self._fixed_path = Path(log)
        elif log_path is not None:
            self._fixed_path = Path(log_path)
        self._writers: dict[Path, LogWriter] = {}
        if self._fixed_writer is not None:
            self._writers[self._fixed_path] = self._fixed_writer

    # -- targets ----------------------------------------------------------
    def bind_writer(self, writer: LogWriter) -> None:
        """Share one LogWriter with the caller so seq numbers never collide."""
        self._fixed_writer = writer
        self._fixed_path = writer.path
        self._writers[writer.path] = writer

    def _log_path_for(self, fork_id: str, day: int) -> Path:
        if self._fixed_path is not None:
            return self._fixed_path
        if self.run_dir is None:
            raise ValueError("ModelPort needs run_dir, log_path or a LogWriter")
        return run.day_log_path(run.fork_dir(self.run_dir, fork_id), day)

    def _writer_for(self, fork_id: str, day: int) -> LogWriter:
        path = self._log_path_for(fork_id, day)
        writer = self._writers.get(path)
        if writer is None:
            writer = LogWriter(path)
            self._writers[path] = writer
        return writer

    def _log_error(self, fork_id: str, day: int, beat: str, step: int,
                   call_id: str, info: dict[str, Any]) -> None:
        payload = {"call_id": call_id}
        for key, value in info.items():
            if key not in payload:
                payload[key] = value
        writer = self._writer_for(fork_id, day)
        writer.write(day, beat, step, "error", payload)

    # -- request construction --------------------------------------------
    def _make_request(self, purpose: str, messages: Any,
                      params: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages must be a non-empty list")
        if any(not isinstance(message, dict) for message in messages):
            raise ValueError("every message must be an object")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            raise TypeError("params must be an object")
        forbidden = _forbidden_keys(params) | _forbidden_keys(messages)
        if forbidden:
            raise ToolsRefused(forbidden)

        purposes = self.config.get("purposes", {})
        purpose_config = (
            purposes.get(purpose)
            or purposes.get(purpose.split(".", 1)[0])
            or purposes.get("default")
        )
        if not purpose_config or "model" not in purpose_config:
            raise ValueError(f"no model purpose configured for {purpose!r}")
        merged = copy.deepcopy(purpose_config.get("params") or {})
        if not isinstance(merged, dict):
            raise ValueError(f"params for purpose {purpose!r} must be an object")
        merged.update(copy.deepcopy(params))
        forbidden = _forbidden_keys(merged)
        if forbidden:
            raise ToolsRefused(forbidden)
        request = {
            "model": purpose_config["model"],
            "params": merged,
            "messages": copy.deepcopy(messages),
        }
        return request, merged

    # -- the one public method -------------------------------------------
    def complete(self, call_id: str, purpose: str, messages: list[dict[str, Any]],
                 params: dict[str, Any] | None = None) -> str:
        fork_id, day, beat, step, _attempt = _call_parts(call_id)
        request, merged_params = self._make_request(purpose, messages, params)
        request_hash = canon.canonical_hash(request)

        if getattr(self.backend, "mode", "") == "replay":
            result = self.backend.complete(
                call_id=call_id,
                purpose=purpose,
                request=request,
                request_hash=request_hash,
            )
            return result.text

        if self.run_dir is None:
            raise ValueError("ModelPort needs run_dir to store request blobs")
        # Every process's spend counts: refresh from run.json before each call.
        # The tiny read window is the one call per process the cap allows.
        try:
            record = run.read_run(self.run_dir)
        except FileNotFoundError:
            record = None  # Standalone calls use the supplied meter.
        if record is not None:
            self.meter.spent_nusd = int(record.get("cost_nusd", 0))
        self.meter.check()
        writer = self._writer_for(fork_id, day)
        request_blob = blobs.put(self.run_dir, request)

        def on_error(info: dict[str, Any]) -> None:
            self._log_error(fork_id, day, beat, step, call_id, info)

        started = time.perf_counter()
        result = self.backend.complete(
            call_id=call_id,
            purpose=purpose,
            request=request,
            request_hash=request_hash,
            on_error=on_error,
        )
        wall_ms = max(0, int(round((time.perf_counter() - started) * 1000)))
        if not isinstance(result, Generation):
            raise TypeError("backend.complete() must return a Generation")

        cost_nusd = to_nusd(max(0.0, float(result.cost_usd)))
        usage = {
            "in": int(result.usage.get("in", 0)),
            "out": int(result.usage.get("out", 0)),
            "cache_hit": int(result.usage.get("cache_hit", 0)),
        }
        payload: dict[str, Any] = {
            "call_id": call_id,
            "purpose": purpose,
            "model": request["model"],
            "params": copy.deepcopy(merged_params),
            "request_blob": request_blob,
            "request_hash": request_hash,
            "response_text": result.text,
            "usage": usage,
            "cost_usd": to_usd(cost_nusd),
            "cost_nusd": cost_nusd,
            "wall_ms": wall_ms,
        }
        if result.reasoning_text:
            payload["reasoning_text"] = result.reasoning_text

        writer.write(day, beat, step, "model_call", payload)
        self.meter.add(cost_nusd)
        if record is not None:
            self._add_run_cost(cost_nusd)
        return result.text

    def _add_run_cost(self, cost_nusd: int) -> None:
        if self.run_dir is None:
            return
        cycle_config = self.config.get("cycle") or {}
        timeout = float(cycle_config.get("lock_timeout_seconds",
                                         run.LOCK_TIMEOUT_SECONDS))
        total = run.add_cost(self.run_dir, cost_nusd, timeout=timeout)
        # The returned total includes every process's concurrent additions.
        self.meter.spent_nusd = total


__all__ = [
    "FORBIDDEN_KEYS",
    "ModelPort",
    "ToolsRefused",
]
