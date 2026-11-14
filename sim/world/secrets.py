"""The secret gate and the nightly readiness growth (contracts 7.8, B4b 3).

Per social scene, an unrevealed secret's gate is ``readiness + (2u - 1) *
jitter`` with a life draw keyed ``gate:{day}:{beat}:{who}:{secret}``.  Below
``hide_below`` is hide, below ``if_asked_up_to`` is if-asked, else tell.

The night adds ``growth`` to every unrevealed secret.  The day-0 state starts
at ``readiness0 + growth``, so the readiness a day-``d`` scene reads is
``readiness0 + growth * d`` when no trigger has fired (people.md section 4).
"""

from __future__ import annotations

from typing import Any, Mapping

GATE_LINES = ("hide", "if_asked", "tell")


def gate_for(state: Any, world: Any, draws: Any, day: int, who: str, *,
             beat: str = "social", step: int = 0) -> dict[str, str]:
    """The gate of every unrevealed secret of ``who`` for one scene."""
    person = (getattr(world, "people", {}) or {}).get(who)
    other = (state.get("others") or {}).get(who)
    if not person or not isinstance(other, dict):
        return {}
    spec = world.config.get("secret_gate") or {}
    hide_below = float(spec.get("hide_below", 0.4))
    if_asked_up_to = float(spec.get("if_asked_up_to", 0.75))
    jitter = float(spec.get("draw_jitter", 0.1))
    gates: dict[str, str] = {}
    for secret in person.get("secrets", []) or []:
        secret_id = str(secret["id"])
        secret_state = (other.get("secrets") or {}).get(secret_id)
        if not isinstance(secret_state, dict):
            continue
        if secret_state.get("revealed_day") is not None:
            continue
        readiness = float(secret_state.get("readiness", 0.0))
        u = draws.life(f"gate:{day}:{beat}:{who}:{secret_id}", "secret gate",
                       beat=beat, step=step)
        value = readiness + (2.0 * u - 1.0) * jitter
        if value < hide_below:
            gates[secret_id] = "hide"
        elif value < if_asked_up_to:
            gates[secret_id] = "if_asked"
        else:
            gates[secret_id] = "tell"
    return gates


def grow_readiness(state: Any, day: int, world: Any, rec: Any) -> None:
    """Night step 6a: every unrevealed secret grows by its daily rate."""
    for person_id in sorted((getattr(world, "people", {}) or {})):
        person = world.people[person_id]
        other = (state.get("others") or {}).get(person_id)
        if not isinstance(other, dict):
            continue
        for secret in person.get("secrets", []) or []:
            secret_id = str(secret["id"])
            secret_state = (other.get("secrets") or {}).get(secret_id)
            if not isinstance(secret_state, dict):
                continue
            if secret_state.get("revealed_day") is not None:
                continue
            growth = float(secret.get("growth", 0.0))
            if growth:
                rec.add_if_changed(
                    f"/others/{person_id}/secrets/{secret_id}/readiness",
                    growth, "formula:secret_growth", lo=0.0, hi=1.0)


def tell_hits(text: str, person: Mapping[str, Any],
              gates: Mapping[str, str]) -> list[tuple[str, str]]:
    """``(secret_id, tell)`` for every tell of a hide-gated secret in ``text``."""
    lowered = str(text or "").lower()
    hits: list[tuple[str, str]] = []
    for secret in person.get("secrets", []) or []:
        secret_id = str(secret["id"])
        if gates.get(secret_id) != "hide":
            continue
        for tell in secret.get("tells", []) or []:
            if tell and str(tell).lower() in lowered:
                hits.append((secret_id, str(tell)))
    return hits


__all__ = ["GATE_LINES", "gate_for", "grow_readiness", "tell_hits"]
