"""Constraint -> plan change (contracts 4.1, 7.1, I7).

Every constraint string in the frozen deck and the hand-written cards has one
row here.  ``TEXT_ONLY`` constraints still reach her ``consequences`` slot and
the plan log, but change no block.
"""

from __future__ import annotations

NO_LESSONS = "no_lessons"
NO_RIO = "no_rio"
NO_CAR = "no_car"
NO_GARAGE = "no_garage"
NO_PHONE = "no_phone"
EXTRA_LESSONS = "extra_lessons"
TEXT_ONLY = "text_only"

CONSTRAINT_TABLE: dict[str, str] = {
    "ill": NO_LESSONS,
    "no_lessons": NO_LESSONS,
    "no_rio": NO_RIO,
    "no_car": NO_CAR,
    "no_garage": NO_GARAGE,
    "no_phone": NO_PHONE,
    "extra_lessons": EXTRA_LESSONS,
    "phone_broken": NO_PHONE,
    "back_bad": TEXT_ONLY,
    "yard_closed": TEXT_ONLY,
    "roadworks_poznanska": TEXT_ONLY,
    "overlock_claimed": TEXT_ONLY,
}

TEXT_ONLY_CONSTRAINTS = frozenset(
    name for name, action in CONSTRAINT_TABLE.items() if action == TEXT_ONLY
)

__all__ = [
    "CONSTRAINT_TABLE",
    "EXTRA_LESSONS",
    "NO_CAR",
    "NO_GARAGE",
    "NO_LESSONS",
    "NO_PHONE",
    "NO_RIO",
    "TEXT_ONLY",
    "TEXT_ONLY_CONSTRAINTS",
]
