"""Shared key normalisation for life draws (contracts 2.2, 8.3, core review M2).

Fragment ids start with the fork id (``E-09-02`` vs ``E2-09-02``).  A draw key
that holds the id would then differ between twin forks even though the fragment
is the same, so twins would not share their common random numbers.  Keys use the
id without the fork prefix; seed ids such as ``M01`` are already prefix-free.
"""

from __future__ import annotations

from typing import Any, Mapping


def fragment_draw_id(fragment: Mapping[str, Any] | str) -> str:
    """Return ``E-09-02`` -> ``09-02``; ``M01`` stays ``M01``."""
    fragment_id = (
        str(fragment["id"]) if isinstance(fragment, Mapping) else str(fragment)
    )
    if "-" not in fragment_id:
        return fragment_id
    return fragment_id.split("-", 1)[1]


__all__ = ["fragment_draw_id"]
