"""The B7b cycle: shared week, pause, forks, parallel days, measures, ideas.

Every step is resumable by what is already on disk.  The parent owns the shared
week, the cold store, the pause for the second letter, the fork records and the
final report.  The six forks' later days are child processes, at most ``jobs``
at once, and each child's output is kept under ``report/cycle-NN/logs/``.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.core import config as config_module
from sim.core import fsutil, run
from sim.core.forks import fork as create_fork
from sim.measure import cold as cold_module
from sim.measure.probe import run_probe
from sim.model.meter import BudgetExceeded
from sim.world.world import World

from sim.cycle import days as days_module
from sim.cycle.model import build_backend, build_port

CYCLE_FORKS: tuple[tuple[str, str, str | None], ...] = (
    ("A", "A", None),
    ("B", "B", None),
    ("C", "C", None),
    ("D", "D", None),
    ("E", "E", None),
    ("E2", "E", "E"),
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _status(root: Path, value: str) -> None:
    def apply(record: dict[str, Any]) -> None:
        record["status"] = value

    run.update_run(root, apply)


def _probe_if_missing(root: Path, fork: str, day: int, port: Any,
                      emit: Any) -> bool:
    if days_module.probe_exists(root, fork, day):
        emit(f"{fork}: probe day {day:02d} already exists; skipped")
        return False
    run_probe(root, fork, day, port)
    emit(f"{fork}: probed day {day:02d}")
    return True


def _check_forks(root: Path, split: int) -> None:
    for child, diet, twin in CYCLE_FORKS:
        path = run.fork_dir(root, child)
        if not path.exists():
            create_fork(root, "S", split, child, diet, "", twin)
            continue
        record = run.read_fork(path)
        expected = {
            "parent": "S", "at_day": split, "diet": diet,
            "salt": "", "twin_of": twin,
        }
        wrong = [
            field for field, value in expected.items()
            if record.get(field) != value
        ]
        if wrong:
            raise ValueError(
                f"existing fork {child} differs in {', '.join(wrong)} from "
                "the cycle's split")


def _child_command(root: Path, child: str, split: int, end: int,
                   fake: bool, priced_fake: bool) -> list[str]:
    command = [
        sys.executable, "-m", "sim", "run-days",
        "--run", str(root),
        "--fork", child,
        "--from", str(split + 1),
        "--to", str(end),
    ]
    if fake:
        command.append("--fake")
    if priced_fake:
        command.append("--priced-fake")
    return command


def _run_parallel(root: Path, cycle: int, split: int, end: int, jobs: int,
                  fake: bool, priced_fake: bool, emit: Any
                  ) -> tuple[bool, list[str], list[str], float]:
    """Run the six forks; return (budget, errors, unfinished, seconds)."""
    started = time.perf_counter()
    log_dir = root / "report" / f"cycle-{int(cycle):02d}" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    pending = [child for child, _diet, _twin in CYCLE_FORKS]
    running: dict[str, tuple[subprocess.Popen[bytes], Any, Path]] = {}
    budget_stopped = False
    halted = False
    errors: list[str] = []
    unfinished: list[str] = []
    try:
        while pending or running:
            while pending and not halted and len(running) < max(1, int(jobs)):
                child = pending.pop(0)
                log_path = log_dir / f"{child}.txt"
                handle = log_path.open("w", encoding="utf-8", newline="")
                command = _child_command(root, child, split, end, fake,
                                         priced_fake)
                emit(f"fork {child}: starting {' '.join(command[3:])}")
                try:
                    process = subprocess.Popen(
                        command,
                        cwd=REPO_ROOT,
                        stdout=handle,
                        stderr=subprocess.STDOUT,
                    )
                except BaseException:
                    handle.close()
                    raise
                running[child] = (process, handle, log_path)
            if not running:
                break
            for child, (process, handle, log_path) in list(running.items()):
                code = process.poll()
                if code is None:
                    continue
                handle.close()
                del running[child]
                if code == 0:
                    emit(f"fork {child}: done -> {log_path}")
                elif code == 3:
                    budget_stopped = True
                    halted = True
                    emit(f"fork {child}: budget stop (exit 3) -> {log_path}")
                else:
                    halted = True
                    errors.append(f"fork {child}: exit {code} -> {log_path}")
                    emit(errors[-1])
            if running:
                time.sleep(0.05)
    finally:
        for child, (process, handle, _path) in list(running.items()):
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
            handle.close()
        unfinished = pending
    return budget_stopped, errors, unfinished, time.perf_counter() - started


def _run_measure(root: Path, world: World, config: Mapping[str, Any],
                 port: Any) -> None:
    """Write the four measure files, reusing the measure command's sections."""
    from sim.cli import measure as measure_cli

    measure_dir = root / "measure"
    measure_dir.mkdir(parents=True, exist_ok=True)
    voice = measure_cli._voice_section(root, world, dict(config))
    canaries = measure_cli._canaries_section(root, world, dict(config))
    divergence = measure_cli._divergence_section(root, world, dict(config), port)
    integrity = measure_cli._integrity_section(root, world, dict(config))
    fsutil.write_json_atomic(measure_dir / "voice.json", voice)
    fsutil.write_json_atomic(measure_dir / "canaries.json", canaries)
    fsutil.write_json_atomic(measure_dir / "divergence.json", divergence)
    fsutil.write_json_atomic(measure_dir / "integrity.json", integrity)


def _finish(root: Path, cycle: int, split: int, end: int, status: str,
            emit: Any) -> Path:
    _status(root, status)
    from sim.cycle.report import write_report

    path = write_report(root, cycle, split, end, status)
    emit(f"cycle {cycle}: {status}; report -> {path}")
    return path


def execute_cycle(run_root: str | Path, cycle: int, split: int, end: int,
                  port: Any, world: World, config: Mapping[str, Any], *,
                  jobs: int = 6, fake: bool = False,
                  priced_fake: bool = False, emit: Any = print) -> dict[str, Any]:
    """Run one cycle and return ``{exit, status, report}``."""
    root = Path(run_root).resolve()
    cycle = int(cycle)
    split = int(split)
    end = int(end)
    try:
        run.check_later_world(root)
    except (OSError, ValueError) as exc:
        emit(f"cycle: later world check failed: {exc}")
        return {"exit": 1, "status": "error", "report": None}

    # 1. S's shared week.
    try:
        days_module.run_sequence(root, "S", 1, split, port, world, emit=emit)
        # 2. The cold store is made once, in the parent, before parallelism.
        cold_module.ensure_cold_store(root, port, world, config)
        # 3. S at day 0 and at the split.
        _probe_if_missing(root, "S", 0, port, emit)
        _probe_if_missing(root, "S", split, port, emit)
    except BudgetExceeded as exc:
        emit(f"cycle: budget stopped the shared week: {exc}")
        report = _finish(root, cycle, split, end, "stopped_budget", emit)
        return {"exit": 3, "status": "stopped_budget", "report": report}

    # 4. The P9 pause.
    letter = root / "world" / "letters" / "day-20.md"
    if not letter.is_file():
        _status(root, "paused_for_letter")
        emit("cycle: paused_for_letter; the day-20 letter is missing")
        emit(f"cycle: run 'py -3.11 -m sim add-letter --run {run_root} "
             f"--file <letter>' and call cycle again")
        return {"exit": 4, "status": "paused_for_letter", "report": None}
    try:
        run.check_later_world(root)
    except (OSError, ValueError) as exc:
        emit(f"cycle: later world check failed: {exc}")
        return {"exit": 1, "status": "error", "report": None}

    # 5. The forks, all from S at the split.
    try:
        _check_forks(root, split)
        _status(root, "running")
    except (OSError, ValueError, FileExistsError) as exc:
        emit(f"cycle: fork setup failed: {exc}")
        report = _finish(root, cycle, split, end, "error", emit)
        return {"exit": 1, "status": "error", "report": report}

    # 6. The six later lives, as parallel child processes.
    budget_stopped, errors, unfinished, parallel_seconds = _run_parallel(
        root, cycle, split, end, jobs, fake, priced_fake, emit)
    emit(f"cycle: fork step took {parallel_seconds:.2f}s with jobs={jobs}")
    if budget_stopped:
        if unfinished:
            emit("cycle: not started after the budget stop: "
                 + ", ".join(unfinished))
        report = _finish(root, cycle, split, end, "stopped_budget", emit)
        return {"exit": 3, "status": "stopped_budget", "report": report}
    if errors:
        report = _finish(root, cycle, split, end, "error", emit)
        return {"exit": 1, "status": "error", "report": report}

    # 8. Measures and ideas, in the parent, with the same global meter.
    try:
        _run_measure(root, world, config, port)
        from sim.ideas.runner import run_cycle as run_ideas

        run_ideas(root, cycle, split, port, world=world, config=config)
    except BudgetExceeded as exc:
        emit(f"cycle: budget stopped the measures/ideas: {exc}")
        report = _finish(root, cycle, split, end, "stopped_budget", emit)
        return {"exit": 3, "status": "stopped_budget", "report": report}
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        emit(f"cycle: measures/ideas failed: {type(exc).__name__}: {exc}")
        report = _finish(root, cycle, split, end, "error", emit)
        return {"exit": 1, "status": "error", "report": report}

    # 9. Done, then the report.
    report = _finish(root, cycle, split, end, "done", emit)
    return {"exit": 0, "status": "done", "report": report}


def cycle_from_cli(args: Any) -> int:
    """The common CLI body; separated so tests can drive it without argparse."""
    run_dir = Path(args.run)
    try:
        world = World.load(run_dir)
        record = run.read_run(run_dir)
    except (OSError, ValueError, KeyError) as exc:
        print(f"cycle: {exc}")
        return 2
    if args.cycle < 1:
        print("cycle: cycle must be 1 or more")
        return 2
    days = int(record.get("days", run.DAYS))
    if args.split < 1 or args.end > days or args.end <= args.split:
        print(f"cycle: need 1 <= split < end <= {days}")
        return 2
    config, _ = config_module.load_run_config(run_dir)
    cycle_config = config.get("cycle") or {}
    jobs = args.jobs if args.jobs is not None else int(cycle_config.get("jobs", 6))
    if jobs < 1:
        print("cycle: jobs must be 1 or more")
        return 2
    backend = build_backend(config, bool(args.fake),
                            bool(getattr(args, "priced_fake", False)))
    port = build_port(run_dir, record, config, backend)
    try:
        result = execute_cycle(
            run_dir, args.cycle, args.split, args.end, port, world, config,
            jobs=jobs, fake=bool(args.fake),
            priced_fake=bool(getattr(args, "priced_fake", False)),
        )
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"cycle: {type(exc).__name__}: {exc}")
        return 1
    return int(result["exit"])


__all__ = [
    "CYCLE_FORKS",
    "cycle_from_cli",
    "execute_cycle",
]
