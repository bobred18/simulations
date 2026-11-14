"""Consecutive fork days, probes and checkpoint days (contracts 2.5, 8.1).

The cycle's parallel children and the foreground ``run-days`` command share
these helpers.  A day whose snapshot exists is never run again; a probe whose
questionnaire and quiz exist is never asked again.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from sim.core import run
from sim.day.runner import run_day
from sim.measure.probe import run_probe


def checkpoints(split: int, end: int) -> list[int]:
    """D + 7k up to E, plus E itself."""
    split = int(split)
    end = int(end)
    days = [day for day in range(split + 1, end + 1) if (day - split) % 7 == 0]
    if split < end and end not in days:
        days.append(end)
    return sorted(set(days))


def fork_checkpoints(run_root: str | Path, fork: str, end: int) -> list[int]:
    record = run.read_fork(run.fork_dir(run_root, fork))
    return checkpoints(int(record.get("at_day", 0)), end)


def is_twin(run_root: str | Path, fork: str) -> bool:
    record = run.read_fork(run.fork_dir(run_root, fork))
    return bool(record.get("twin_of"))


def probe_exists(run_root: str | Path, fork: str, day: int) -> bool:
    directory = Path(run_root) / "probes" / fork / f"day-{day:02d}"
    return ((directory / "questionnaire.json").is_file()
            and (directory / "quiz.json").is_file())


def run_sequence(run_root: str | Path, fork: str, first: int, last: int,
                 port: Any, world: Any,
                 emit: Callable[[str], None] = print) -> list[int]:
    """Run missing consecutive days for one fork; return the days run.

    ``BudgetExceeded`` and every day error propagate to the caller, which can
    distinguish the cap from a fault.  The day before the fault keeps its
    snapshot because ``run_day`` writes only after a complete day.
    """
    root = Path(run_root)
    fork_path = run.fork_dir(root, fork)
    written: list[int] = []
    for day in range(int(first), int(last) + 1):
        snapshot = run.snapshot_path(fork_path, day)
        if snapshot.is_file():
            emit(f"{fork}: day {day:02d} already has a snapshot; skipped")
            continue
        run_day(root, fork, day, port, world)
        written.append(day)
        emit(f"{fork}: day {day:02d} -> {snapshot}")
    return written


def probe_checkpoints(run_root: str | Path, fork: str, end: int, port: Any,
                      emit: Callable[[str], None] = print) -> list[int]:
    """Probe the fork's existing checkpoint snapshots that lack a probe."""
    root = Path(run_root)
    if is_twin(root, fork):
        emit(f"{fork}: twin fork, no probes")
        return []
    checked: list[int] = []
    for day in fork_checkpoints(root, fork, end):
        if not run.snapshot_path(run.fork_dir(root, fork), day).is_file():
            emit(f"{fork}: checkpoint day {day:02d} has no snapshot; skipped")
            continue
        if probe_exists(root, fork, day):
            emit(f"{fork}: checkpoint day {day:02d} already probed; skipped")
            continue
        run_probe(root, fork, day, port)
        checked.append(day)
        emit(f"{fork}: probed checkpoint day {day:02d}")
    return checked


__all__ = [
    "checkpoints",
    "fork_checkpoints",
    "is_twin",
    "probe_checkpoints",
    "probe_exists",
    "run_sequence",
]
