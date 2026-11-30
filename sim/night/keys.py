"""Shared key normalisation for life draws (contracts 2.2, 8.3, core review M2).

Fragment ids start with the fork id (``E-09-02`` vs ``E2-09-02``).  A draw key
that holds the id would then differ between twin forks even though the fragment
is the same, so twins would not share their common random numbers.  Keys use the
id without the fork prefix; seed ids such as ``M01`` are already prefix-free.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping


def fragment_draw_id(fragment: Mapping[str, Any] | str) -> str:
    """Return ``E-09-02`` -> ``09-02``; ``M01`` stays ``M01``."""
    fragment_id = (
        str(fragment["id"]) if isinstance(fragment, Mapping) else str(fragment)
    )
    if "-" not in fragment_id:
        return fragment_id
    return fragment_id.split("-", 1)[1]


def draw_id_map(fragments: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Map each fragment's draw id to the fragment (T34).

    ``choose`` sorts its candidates by id.  With the full ids, a fork's own
    fragments sort before or after the inherited ones depending on the fork's
    name (children A and E of C: ``A-11-01 < C-08-01 < E-11-01``), so two
    same-diet forks in the same state would pick differently from the same u.
    Inherited fragments keep days <= the fork day and the child's start after
    it, so draw ids stay unique; a clash means a broken state and raises.
    """
    mapped: dict[str, Any] = {}
    for fragment in fragments:
        draw_id = fragment_draw_id(fragment)
        if draw_id in mapped:
            raise ValueError(
                f"fragments {mapped[draw_id]['id']!r} and {fragment['id']!r} "
                f"share the draw id {draw_id!r}")
        mapped[draw_id] = fragment
    return mapped


__all__ = ["draw_id_map", "fragment_draw_id"]
