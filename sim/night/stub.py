"""The B2 stand-in for the night: it changes nothing but the dream.

B3 replaces this module with the fragmenter, decay, recall, mood, dream, body
and the others' advance.
"""

from __future__ import annotations

from typing import Any

from sim.core.ops import StateRecorder


def night_stub(state: Any, day: int, log: Any = None) -> Any:
    """Set next_morning.dream to null and change nothing else."""
    rec = StateRecorder(state, log, day=day, beat="night", step=0)
    dream = (state.get("next_morning") or {}).get("dream")
    if dream is not None:
        rec.set("/next_morning/dream", None, "formula:night_stub")
    return state


__all__ = ["night_stub"]
