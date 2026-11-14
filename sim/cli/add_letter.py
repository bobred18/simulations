"""Freeze the day-20 letter into a paused run (decisions-5 P9)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import canon, run

LATER_LETTER = "letters/day-20.md"


def add_letter(run_dir: str | Path, source_file: str | Path) -> Path:
    """Copy the second letter in once and record its sha256 in run.json."""
    root = Path(run_dir)
    source = Path(source_file)
    target = root / "world" / LATER_LETTER
    if target.exists():
        raise FileExistsError(f"the day-20 letter is already frozen: {target}")
    if not source.is_file():
        raise FileNotFoundError(f"no such letter file: {source}")
    run.read_run(root)  # fail before a file is left in a non-run directory
    data = source.read_bytes()
    digest = canon.sha256_hex(data)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("xb") as handle:
            handle.write(data)
    except FileExistsError:
        raise FileExistsError(
            f"the day-20 letter is already frozen: {target}") from None
    try:
        def apply(run_record: dict[str, Any]) -> None:
            later = dict(run_record.get("later_world") or {})
            later[LATER_LETTER] = digest
            run_record["later_world"] = later
            missing = [
                item for item in (run_record.get("world_missing") or [])
                if item != LATER_LETTER
            ]
            run_record["world_missing"] = missing
            if run_record.get("status") == "paused_for_letter":
                run_record["status"] = "ready"

        run.update_run(root, apply)
    except BaseException:
        try:
            target.unlink()
        except FileNotFoundError:
            pass
        raise
    run.check_later_world(root)
    return target


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--file", required=True, help="the day-20 letter")


def command(args: Any) -> int:
    try:
        target = add_letter(args.run, args.file)
    except (OSError, ValueError) as exc:
        print(f"add-letter: {exc}")
        return 2
    print(f"added the day-20 letter -> {target}")
    return 0


__all__ = ["LATER_LETTER", "add_arguments", "add_letter", "command"]
