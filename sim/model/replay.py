"""Replay backend: read recorded responses, never touch the network or meter."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from sim.core.log import read_log
from sim.model.types import Generation


class ReplayMissing(LookupError):
    def __init__(self, call_id: str):
        self.call_id = call_id
        super().__init__(f"no recorded model call for {call_id!r}")


class ReplayMismatch(RuntimeError):
    def __init__(self, call_id: str, expected: str, recorded: str):
        self.call_id = call_id
        self.expected = expected
        self.recorded = recorded
        super().__init__(
            f"request hash mismatch for {call_id!r}: "
            f"rebuilt {expected}, recorded {recorded}"
        )


class ReplayBackend:
    mode = "replay"

    def __init__(self, source: str | Path | Iterable[dict[str, Any]]):
        if isinstance(source, (str, Path)):
            entries = read_log(source)
        else:
            entries = list(source)
        self.entries = [
            entry for entry in entries
            if entry.get("kind") == "model_call"
        ]
        self.by_call_id: dict[str, dict[str, Any]] = {}
        for entry in self.entries:
            call_id = entry.get("payload", {}).get("call_id")
            if isinstance(call_id, str):
                if call_id in self.by_call_id:
                    # Two attempts in one log cannot both be the recorded call
                    # (contracts 2.3); refuse instead of silently taking the
                    # first (core review B1).
                    raise ValueError(
                        f"duplicate model_call for call_id {call_id!r}"
                    )
                self.by_call_id[call_id] = entry

    @classmethod
    def from_log(cls, path: str | Path) -> "ReplayBackend":
        return cls(path)

    def consume_recorded(self, call_id: str) -> bool:
        """Mark a recorded call as used without rebuilding its request.

        For a call whose request read run-wide state that may have grown since
        (``world.fact`` reads the fact store, which other forks write).  Return
        False when the log holds no call with this id.
        """
        return call_id in self.by_call_id

    def complete(self, *, call_id: str, purpose: str, request: dict[str, Any],
                 request_hash: str, on_error: Any = None, **_: Any) -> Generation:
        entry = self.by_call_id.get(call_id)
        if entry is None:
            raise ReplayMissing(call_id)
        payload = entry["payload"]
        recorded_hash = payload.get("request_hash")
        if recorded_hash != request_hash:
            raise ReplayMismatch(call_id, request_hash, str(recorded_hash))
        usage = dict(payload.get("usage") or {})
        return Generation(
            text=payload.get("response_text", ""),
            usage={
                "in": int(usage.get("in", 0)),
                "out": int(usage.get("out", 0)),
                "cache_hit": int(usage.get("cache_hit", 0)),
            },
            cost_usd=0.0,
            reasoning_text=payload.get("reasoning_text"),
        )


__all__ = ["ReplayBackend", "ReplayMismatch", "ReplayMissing"]
