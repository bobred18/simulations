"""Measures for contracts 8: probes, voice, canaries, distances, divergence."""

from __future__ import annotations

from typing import Any, Mapping


def settings(config: Mapping[str, Any]) -> Mapping[str, Any]:
    """The run config's ``measure`` section; it holds every count and limit."""
    section = (config or {}).get("measure")
    if not isinstance(section, Mapping):
        raise ValueError("config has no measure section")
    return section


__all__ = [
    "settings",
]
