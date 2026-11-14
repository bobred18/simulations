"""Forks (contracts 2.5 and 3.11): a byte copy of a parent's snapshot.

The child shares the run's wide stores but gets its own fork directory.  Its
log starts at day ``at_day + 1``; nothing here writes to the parent.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from sim.core import run, schema

FORK_IDS = frozenset({"S", "A", "B", "C", "D", "E", "E2"})
DIETS = frozenset({"S", "A", "B", "C", "D", "E"})


def fork(run_dir: str | Path, parent: str, at_day: int, child: str,
         diet: str, salt: str = "", twin_of: str | None = None) -> dict[str, Any]:
    """Create ``child`` from the parent's day-``at_day`` snapshot."""
    root = Path(run_dir)
    if child not in FORK_IDS:
        raise ValueError(f"not a fork id: {child!r}")
    if diet not in DIETS:
        raise ValueError(f"not a diet: {diet!r}")
    if not isinstance(at_day, int) or isinstance(at_day, bool) or at_day < 0:
        raise ValueError(f"bad at_day: {at_day!r}")
    if not isinstance(parent, str) or not parent:
        raise ValueError("parent must be a fork id")
    # P9: the shared week pauses for the second letter; a fork starts only
    # after it has been frozen into world/ and recorded in run.json.
    run.check_later_world(root)
    letter = root / "world" / "letters" / "day-20.md"
    if not letter.is_file():
        raise FileNotFoundError(
            f"the day-20 letter is missing: {letter}; run "
            f"'py -3.11 -m sim add-letter --run {root} --file <letter>' first"
        )
    child_dir = run.fork_dir(root, child)
    if child_dir.exists():
        raise FileExistsError(f"fork already exists: {child_dir}")
    parent_dir = run.fork_dir(root, parent)
    snapshot = run.snapshot_path(parent_dir, at_day)
    if not snapshot.is_file():
        raise FileNotFoundError(
            f"parent {parent} has no day-{at_day} snapshot: {snapshot}")
    hash_path = run.snapshot_hash_path(parent_dir, at_day)
    if not hash_path.is_file():
        raise FileNotFoundError(
            f"parent {parent} has no day-{at_day} hash file: {hash_path}")

    child_dir.mkdir(parents=True, exist_ok=False)
    target_snapshot = run.snapshot_path(child_dir, at_day)
    target_hash = run.snapshot_hash_path(child_dir, at_day)
    shutil.copyfile(snapshot, target_snapshot)
    shutil.copyfile(hash_path, target_hash)

    record = schema.new(
        "Fork",
        fork_id=child,
        parent=parent,
        at_day=at_day,
        diet=diet,
        salt=str(salt or ""),
        twin_of=twin_of,
        status="ready",
    )
    errors = schema.validate("Fork", record)
    if errors:
        raise ValueError("invalid Fork record: " + "; ".join(errors))
    run.write_fork(child_dir, record)

    def add_to_run(run_record: dict[str, Any]) -> None:
        run_record["forks"] = sorted(
            set(run_record.get("forks", [])) | {child})

    run.update_run(root, add_to_run)
    return record


__all__ = ["DIETS", "FORK_IDS", "fork"]
