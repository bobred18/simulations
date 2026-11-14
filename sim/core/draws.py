"""Keyed, order-independent draws (contracts 2.2)."""

from __future__ import annotations

import hashlib
from typing import Iterable, Mapping, Sequence, TypeVar


T = TypeVar("T")


class DrawScopeError(ValueError):
    """A draw used a scope other than world or life:<salt>."""


def _check_scope(scope: str) -> None:
    if not isinstance(scope, str):
        raise DrawScopeError(f"scope must be a string, got {type(scope).__name__}")
    if scope == "world":
        return
    if scope.startswith("life:"):
        return
    raise DrawScopeError(f"invalid draw scope: {scope!r}")


def draw(root_seed: str, scope: str, key: str) -> float:
    """The keyed draw of contracts 2.2, in [0, 1)."""
    if not isinstance(root_seed, str):
        raise TypeError("root_seed must be a string")
    if not isinstance(key, str):
        raise TypeError("key must be a string")
    _check_scope(scope)
    digest = hashlib.sha256(f"{root_seed}|{scope}|{key}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def choose(candidates: Mapping[str, float], u: float) -> str:
    """Choose an id by weights: ids sorted, inverse cumulative at u.

    The ids are sorted so the result is independent of dictionary insertion
    order.  Weights must be finite and non-negative, with a positive total.
    """
    if not candidates:
        raise ValueError("choose() needs at least one candidate")
    if not isinstance(u, (int, float)) or isinstance(u, bool):
        raise TypeError("u must be a number")
    u = float(u)
    if not (0.0 <= u < 1.0):
        raise ValueError("u must be in [0, 1)")
    total = 0.0
    weights: list[tuple[str, float]] = []
    for candidate_id in sorted(candidates):
        weight = candidates[candidate_id]
        if not isinstance(weight, (int, float)) or isinstance(weight, bool):
            raise TypeError(f"weight for {candidate_id!r} must be a number")
        weight = float(weight)
        if not (weight >= 0.0):
            raise ValueError(f"weight for {candidate_id!r} must be non-negative")
        weights.append((candidate_id, weight))
        total += weight
    if total <= 0.0:
        raise ValueError("choose() weights must have a positive total")
    target = u * total
    cumulative = 0.0
    for candidate_id, weight in weights:
        cumulative += weight
        if target < cumulative:
            return candidate_id
    return weights[-1][0]


def shuffle(ids: Iterable[str], root_seed: str, scope: str, key: str) -> list[str]:
    """Stable shuffle: sort ids by draw(scope, key + ':' + id)."""
    _check_scope(scope)
    values = list(ids)
    if len(set(values)) != len(values):
        raise ValueError("shuffle() ids must be unique")
    for item_id in values:
        if not isinstance(item_id, str):
            raise TypeError("shuffle() ids must be strings")
    return sorted(values, key=lambda item_id: (draw(root_seed, scope, f"{key}:{item_id}"), item_id))
