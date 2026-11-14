"""Deterministic fake model backend for B1 and every later fake run."""

from __future__ import annotations

import inspect
from typing import Any, Callable, Mapping

from sim.model.pricing import price_usage
from sim.model.types import Generation

FakeFunction = Callable[..., str]


def _words(messages: list[dict[str, Any]]) -> int:
    total = 0
    for message in messages:
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, str):
            total += len(content.split())
    return total


class FakeBackend:
    mode = "fake"

    def __init__(self, config: dict[str, Any] | None = None,
                 registry: Mapping[str, FakeFunction] | None = None,
                 priced: bool = False):
        self.config = config or {}
        self.registry = dict(registry or {})
        self.priced = bool(priced)
        self.call_count = 0

    def _cost(self, usage: dict[str, int]) -> float:
        if not self.priced:
            return 0.0
        purposes = self.config.get("purposes", {})
        default = purposes.get("default") or {}
        model_id = default.get("model")
        if not model_id:
            raise ValueError("priced FakeBackend needs config purposes.default.model")
        return price_usage(self.config, model_id, usage)

    def complete(self, *, call_id: str, purpose: str, request: dict[str, Any],
                 request_hash: str, on_error: Callable[[dict[str, Any]], None] | None = None,
                 **_: Any) -> Generation:
        messages = request["messages"]
        function = self.registry.get(purpose)
        if function is None and purpose.startswith("other."):
            function = self.registry.get("other.<id>")
        if function is None:
            text = f"FAKE:{purpose}:{request_hash[:8]}"
        else:
            parameters = inspect.signature(function).parameters
            if "call_id" in parameters:
                text = function(messages, call_id=call_id)
            else:
                text = function(messages)
            if not isinstance(text, str):
                raise TypeError(f"fake function for {purpose!r} did not return text")
        usage = {
            "in": _words(messages),
            "out": len(text.split()),
            "cache_hit": 0,
        }
        self.call_count += 1
        return Generation(text=text, usage=usage, cost_usd=self._cost(usage))


__all__ = ["FakeBackend", "FakeFunction"]
