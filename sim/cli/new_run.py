"""Create a frozen run directory and its 28-day calendar."""

from __future__ import annotations

import math
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sim.core import calendar, config as config_module, run, schema
from sim.core.fsutil import write_json_atomic
from sim.world import day0
from sim.world import facts
from sim.world.world import World

_SEED_RE = re.compile(r"^[0-9a-fA-F]+$")
_RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

MISSING_DAY_06_WARNING = (
    "new-run: warning: world/letters/day-06.md is missing"
)


def default_run_id(seed: str) -> str:
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"r{day}-{seed[:6]}"


def _copy_world_src(repo_root: Path, world_dir: Path) -> None:
    source = repo_root / "world_src"
    if not source.is_dir():
        return
    for path in sorted(source.rglob("*"), key=lambda item: item.as_posix()):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        destination = world_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Bytes in, bytes out; never text-mode newline conversion.
        shutil.copyfile(path, destination)


def _copy_letters(world_dir: Path, letters_dir: str | Path | None) -> None:
    """Overlay a letters directory on the copied world's ``letters/``.

    Only ``*.md`` files are copied, by stem, so a supplied file replaces a
    ``world_src/letters/`` file of the same stem and nothing else is removed.
    """
    if letters_dir is None:
        return
    source = Path(letters_dir)
    if not source.is_dir():
        return
    target = world_dir / "letters"
    for path in sorted(source.glob("*.md")):
        if not path.is_file():
            continue
        target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target / f"{path.stem}.md")


def create_run(runs_dir: str | Path, seed: str, budget_usd: float,
               run_id: str | None = None,
               repo_root: Path | None = None,
               letters_dir: str | Path | None = None) -> Path:
    """Create one run.  Raises FileExistsError before writing if it exists."""
    if not isinstance(seed, str) or not _SEED_RE.fullmatch(seed):
        raise ValueError("seed must be a non-empty hexadecimal string")
    budget = float(budget_usd)
    if not math.isfinite(budget) or budget < 0:
        raise ValueError("budget must be a finite non-negative number")
    if run_id is None:
        run_id = default_run_id(seed)
    if not _RUN_ID_RE.fullmatch(run_id):
        raise ValueError(
            "run_id must start with a letter or digit and contain only "
            "letters, digits, dot, underscore or hyphen"
        )

    root = Path(runs_dir)
    target = root / run_id
    if target.exists():
        raise FileExistsError(f"run directory already exists: {target}")
    root.mkdir(parents=True, exist_ok=True)
    target.mkdir(exist_ok=False)

    run.ensure_run_layout(target, forks=("S",))
    world_dir = target / "world"
    repo = Path(repo_root) if repo_root is not None else config_module.repo_root()
    _copy_world_src(repo, world_dir)
    _copy_letters(world_dir, letters_dir)
    if not (world_dir / "letters" / "day-06.md").is_file():
        print(MISSING_DAY_06_WARNING)
    # P9: a day-20 letter supplied at creation is an allowed later addition,
    # recorded now because it must be identifiable after the first fork.
    later_world = run.later_world_hashes(world_dir)

    config_path = repo / "config" / "default.json"
    config_bytes = config_path.read_bytes()
    (world_dir / "config.json").write_bytes(config_bytes)
    config, config_sha = config_module.load_config(config_path)

    calendar_obj = calendar.build_calendar(seed)
    write_json_atomic(world_dir / "calendar.json", calendar_obj)

    versions = run.Versions(
        harness_version=run.harness_version(repo),
        prompts_hash=run.prompts_hash(world_dir),
        world_hash=run.world_hash(world_dir),
        config_hash=config_sha,
    )
    missing = run.world_missing(world_dir)
    run_record: dict[str, Any] = schema.new(
        "Run",
        run_id=run_id,
        root_seed=seed,
        day1=run.DAY1,
        days=run.DAYS,
        versions=versions,
        budget_usd=budget,
        cost_usd=0.0,
        forks=["S"],
        status="new",
        world_missing=missing,
        measure_version="",
        later_world=later_world,
    )
    errors = schema.validate("Run", run_record)
    if errors:
        raise ValueError("invalid Run record: " + "; ".join(errors))
    fork_record = schema.new(
        "Fork",
        fork_id="S",
        parent=None,
        at_day=0,
        diet="S",
        salt="",
        twin_of=None,
        status="new",
    )
    errors = schema.validate("Fork", fork_record)
    if errors:
        raise ValueError("invalid Fork record: " + "; ".join(errors))

    run.write_fork(run.fork_dir(target, "S"), fork_record)
    run.write_run(target, run_record)

    # The run-wide town-fact store (contracts 1, 7.6): created here so every
    # fork of the run sees one file; an old run gets it on first use.
    facts.create_store(facts.store_path(target))

    world = World.load(target)
    state = day0.initial_state(world, versions)
    errors = schema.validate("ForkState", state)
    if errors:
        raise ValueError("invalid day-0 state: " + "; ".join(errors))
    run.write_snapshot(run.fork_dir(target, "S"), 0, state)
    return target


def add_arguments(parser: Any) -> None:
    parser.add_argument("--runs-dir", default="runs", help="directory holding runs")
    parser.add_argument("--seed", required=True, help="hexadecimal root seed")
    parser.add_argument("--budget", required=True, type=float, help="budget cap in USD")
    parser.add_argument("--run-id", default=None, help="run directory name")
    parser.add_argument(
        "--letters-dir", default=None,
        help="directory of *.md letters to freeze into world/letters/",
    )


def command(args: Any) -> int:
    try:
        target = create_run(args.runs_dir, args.seed, args.budget, args.run_id,
                           letters_dir=args.letters_dir)
    except (ValueError, FileExistsError) as exc:
        print(f"new-run: {exc}")
        return 2
    print(f"created {target}")
    return 0


__all__ = ["add_arguments", "command", "create_run", "default_run_id"]
