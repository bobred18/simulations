"""The night's pure formulas (contracts 5, steps 2 to 4, and 11).

Nothing here writes state or calls a model.  ``night.py`` applies the numbers
as logged ops, so the formulas can be tested on their own.
"""

from __future__ import annotations

import math
from datetime import date as date_type, timedelta
from typing import Any, Mapping


def config_value(config: Mapping[str, Any], key: str, default: Any) -> Any:
    """Read a constant that may be a bare value or the ``{value: ...}`` shape."""
    value = config.get(key, default)
    if isinstance(value, Mapping) and "value" in value:
        return value["value"]
    return value


def night_section(config: Mapping[str, Any]) -> Mapping[str, Any]:
    section = config.get("night")
    return section if isinstance(section, Mapping) else {}


def section(config: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    value = night_section(config).get(name)
    return value if isinstance(value, Mapping) else {}


def _dial(state: Mapping[str, Any], name: str, fallback: float) -> float:
    dials = state["person"].get("dials") or {}
    try:
        return float(dials.get(name, fallback))
    except (TypeError, ValueError):
        return fallback


def volatility_half_life(state: Mapping[str, Any],
                         config: Mapping[str, Any]) -> float:
    """``2 + (100 - Volatility)/10`` days (contracts 11)."""
    volatility = _dial(state, "volatility", 35.0)
    return 2.0 + (100.0 - volatility) / 10.0


def grudge_half_life(state: Mapping[str, Any],
                     config: Mapping[str, Any]) -> float:
    """``7 * (60/7) ** ((70 - Compassion)/32)`` days (contracts 5, step 3)."""
    compassion = _dial(state, "compassion", 38.0)
    return 7.0 * (60.0 / 7.0) ** ((70.0 - compassion) / 32.0)


def hidden_half_life(state: Mapping[str, Any], config: Mapping[str, Any],
                     override: float | None = None) -> float:
    """``3 + Politeness/4`` days, or the record's override (contracts 3.5)."""
    if override is not None:
        return float(override)
    politeness = _dial(state, "politeness", 22.0)
    return 3.0 + politeness / 4.0


def nightly_factor(half_life: float) -> float:
    """The multiplier for one night on a clock of this half-life."""
    if half_life is None or half_life <= 0:
        return 1.0
    return 0.5 ** (1.0 / float(half_life))


def decayed(value: float, half_life: float) -> float:
    return float(value) * nightly_factor(half_life)


def mood_valence(valence: float, baseline: float, pull: float = 0.25) -> float:
    """``v += (baseline - v) * pull`` (contracts 5, step 2)."""
    return float(valence) + (float(baseline) - float(valence)) * float(pull)


def strength(day: int, last_recalled: int, stability: float) -> float:
    """``exp(-(day - last_recalled) / stability)`` (contracts 5, step 4)."""
    if stability is None or stability <= 0:
        return 0.0
    return math.exp(-(float(day) - float(last_recalled)) / float(stability))


def new_stability(salience: int, config: Mapping[str, Any]) -> float:
    spec = config.get("new_fragment_stability") or {}
    base = float(spec.get("base_days", 2))
    per = float(spec.get("per_salience_days", 3))
    return base + per * int(salience)


def seed_stability(salience: int, config: Mapping[str, Any]) -> float:
    spec = config.get("seed_memory_stability") or {}
    base = float(spec.get("base_days", 400))
    per = float(spec.get("per_salience_days", 100))
    return base + per * int(salience)


def retrieve_min(config: Mapping[str, Any]) -> float:
    return float(config.get("retrieve_min", 0.15))


def recall_stability(stability: float, config: Mapping[str, Any]) -> float:
    spec = config.get("recall_stability") or {}
    multiplier = float(spec.get("multiplier", 1.6))
    maximum = float(spec.get("maximum_days", 720))
    return min(maximum, float(stability) * multiplier)


def monthly_strength(config: Mapping[str, Any], day_date: date_type) -> float:
    """The monthly clock's value for a date (contracts 5, step 2)."""
    spec = section(config, "monthly")
    low = float(spec.get("low", 0.4))
    high = float(spec.get("high", 0.6))
    first = int(spec.get("from", 8))
    last = int(spec.get("to", 11))
    return high if first <= day_date.day <= last else low


def tomorrow(day_date: date_type) -> date_type:
    return day_date + timedelta(days=1)


__all__ = [
    "config_value",
    "decayed",
    "grudge_half_life",
    "hidden_half_life",
    "monthly_strength",
    "mood_valence",
    "new_stability",
    "night_section",
    "nightly_factor",
    "recall_stability",
    "retrieve_min",
    "section",
    "seed_stability",
    "strength",
    "tomorrow",
    "volatility_half_life",
]
