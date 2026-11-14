"""The run's cost meter and budget cap (contracts 11, I17).

Costs are summed as integer nano-dollars (1e-9 USD). Canonical JSON rounds
floats to 4 places, and one DeepSeek Flash call costs about 0.0002 USD, so a
float rounded to 4 places would lose a large share of every call. Integers
keep the log, the meter and run.json exactly equal.
"""

from __future__ import annotations

NANO = 1_000_000_000


def to_nusd(cost_usd: float) -> int:
    """USD as a float -> integer nano-dollars."""
    cost = float(cost_usd)
    if cost < 0 or cost != cost:
        raise ValueError("cost must be a non-negative number")
    return int(round(cost * NANO))


def to_usd(nusd: int) -> float:
    """Integer nano-dollars -> USD rounded to 4 places, for reading only."""
    return round(int(nusd) / NANO, 4)


class BudgetExceeded(RuntimeError):
    """The current spend has reached the run's budget cap."""

    def __init__(self, spent_nusd: int, cap_nusd: int):
        self.spent_nusd = spent_nusd
        self.cap_nusd = cap_nusd
        super().__init__(
            f"budget cap reached: spent {spent_nusd / NANO:.6f} USD "
            f"of {cap_nusd / NANO:.6f} USD"
        )


class CostMeter:
    """Accumulates call costs and refuses a new call once the cap is reached."""

    def __init__(self, cap_usd: float, spent_nusd: int = 0):
        cap = float(cap_usd)
        if cap < 0:
            raise ValueError("cap_usd must be non-negative")
        self.cap_nusd = None if cap == float("inf") else to_nusd(cap)
        self.spent_nusd = int(spent_nusd)
        self.calls = 0

    @property
    def spent_usd(self) -> float:
        return self.spent_nusd / NANO

    def check(self) -> None:
        if self.cap_nusd is not None and self.spent_nusd >= self.cap_nusd:
            raise BudgetExceeded(self.spent_nusd, self.cap_nusd)

    def add(self, cost_nusd: int) -> None:
        cost = int(cost_nusd)
        if cost < 0:
            raise ValueError("cost_nusd must be non-negative")
        self.spent_nusd += cost
        self.calls += 1


__all__ = ["NANO", "BudgetExceeded", "CostMeter", "to_nusd", "to_usd"]
