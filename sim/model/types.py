"""Small shared model-layer types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class ModelCallError(RuntimeError):
    """A live model call failed after the permitted attempts."""


@dataclass
class Generation:
    text: str
    usage: dict[str, int] = field(default_factory=lambda: {"in": 0, "out": 0, "cache_hit": 0})
    cost_usd: float = 0.0
    reasoning_text: str | None = None


__all__ = ["Generation", "ModelCallError"]
