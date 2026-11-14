"""The others' advance at night: a B4 hook.

B3 leaves it empty.  B4 fills it with one ``others.advance`` call per person,
their ``today`` line, their mood step and their memory of her (contracts 5,
step 6).
"""

from __future__ import annotations

from typing import Any, Sequence


def advance_others(state: Any, day: int, world: Any, port: Any, log: Any,
                   fork_id: str, day_texts: Sequence[dict[str, Any]]) -> None:
    """B4: advance the six others.  B3: no state change, no call."""
    return None


__all__ = ["advance_others"]
