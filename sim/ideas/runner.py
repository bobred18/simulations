"""The cycle runner: harvest, filter, lens, baseline and the blind sheet.

Every stage is resumable: a unit file that exists is read and no model call is
made again.  ``run_cycle`` is what the ``ideas`` command calls; B7b's runner
can call the individual stage functions with its own ranges and ports.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.core import run
from sim.ideas import baseline as baseline_module
from sim.ideas import filter as filter_module
from sim.ideas import harvest as harvest_module
from sim.ideas import lens as lens_module
from sim.ideas import sheet as sheet_module
from sim.ideas import sources
from sim.ideas import store
from sim.model.port import ModelPort
from sim.world.world import World


def run_forks(run_root: str | Path) -> list[dict[str, Any]]:
    """Every fork record except the twin E2, S first."""
    root = Path(run_root) / "forks"
    records: list[dict[str, Any]] = []
    if not root.is_dir():
        return records
    for path in sorted(root.iterdir()):
        if not path.is_dir() or not (path / "fork.json").is_file():
            continue
        record = run.read_fork(path)
        if str(record.get("fork_id", path.name)) == "E2":
            continue
        records.append(record)
    records.sort(key=lambda record: (
        0 if str(record.get("fork_id", "")) == "S" else 1,
        str(record.get("fork_id", "")),
    ))
    return records


def week_ranges(first_day: int, last_day: int) -> list[tuple[int, int, int]]:
    """(week, first, last) chunks of seven days from ``first_day``."""
    ranges: list[tuple[int, int, int]] = []
    start = int(first_day)
    while start <= int(last_day):
        end = min(start + 6, int(last_day))
        week = (start - 1) // 7 + 1
        ranges.append((week, start, end))
        start = end + 1
    return ranges


def _apply_filter(spark: dict[str, Any], verdict: Mapping[str, Any]) -> None:
    spark["filter"] = str(verdict.get("filter", ""))
    spark["near"] = bool(verdict.get("near"))
    spark["min_d_lex"] = verdict.get("min_d_lex")
    spark["filter_status"] = str(verdict.get("status", "survived"))
    spark["status"] = str(verdict.get("status", "survived"))


def _apply_lens(spark: dict[str, Any], lens: Mapping[str, Any]) -> None:
    if lens.get("ok"):
        spark["status"] = "lensed"
        spark["title"] = str(lens.get("title", ""))
        spark["pitch"] = str(lens.get("pitch", ""))
        spark["loop"] = [str(line) for line in (lens.get("loop") or [])]
    else:
        spark["status"] = "survived"
        spark["lens_error"] = str(lens.get("detail", ""))


def _filter_and_lens(sparks: list[dict[str, Any]], run_root: Path, cycle: int,
                     port: ModelPort, world: World, config: Mapping[str, Any],
                     log: Any, *, baseline_only: bool = False) -> None:
    for spark in sparks:
        is_baseline = str(spark.get("origin")) == "baseline"
        if baseline_only != is_baseline:
            continue
        if str(spark.get("status")) == "new":
            verdict = filter_module.run_filter(
                run_root, cycle, spark, port, world=world, config=config,
                log=log)
            _apply_filter(spark, verdict)
            store.write_sparks(run_root, cycle, sparks)
        if str(spark.get("status")) == "survived":
            lens = lens_module.run_lens(
                run_root, cycle, spark, port, world=world, config=config,
                log=log)
            _apply_lens(spark, lens)
            store.write_sparks(run_root, cycle, sparks)


def _summary(sparks: Sequence[Mapping[str, Any]], run_root: Path,
             cycle: int) -> dict[str, Any]:
    statuses = {"new": 0, "shortest_path": 0, "survived": 0, "lensed": 0}
    by_origin: dict[str, dict[str, int]] = {}
    by_fork: dict[str, dict[str, int]] = {}
    for spark in sparks:
        status = str(spark.get("status", "new"))
        statuses[status] = statuses.get(status, 0) + 1
        origin = str(spark.get("origin", ""))
        fork = str(spark.get("fork", ""))
        by_origin.setdefault(origin, {}).setdefault(status, 0)
        by_origin[origin][status] += 1
        by_fork.setdefault(fork, {}).setdefault(status, 0)
        by_fork[fork][status] += 1
    life = [spark for spark in sparks
            if str(spark.get("origin")) in ("in_life", "harvested")
            and str(spark.get("fork")) != "E2"]
    baseline_rows = [spark for spark in sparks
                     if str(spark.get("origin")) == "baseline"]
    sheet = store.read_json(store.sheet_path(run_root, cycle)) \
        if store.sheet_path(run_root, cycle).is_file() else None
    return {
        "cycle": int(cycle),
        "sparks": len(sparks),
        "statuses": statuses,
        "by_origin": by_origin,
        "by_fork": by_fork,
        "baseline_count": len(life),
        "baseline_made": len(baseline_rows),
        "sheet_rows": len((sheet or {}).get("rows") or []),
        "sheet_shortfall": (sheet or {}).get("shortfall"),
    }


def run_cycle(run_root: str | Path, cycle: int, split: int, port: ModelPort,
              world: World | None = None,
              config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Run the whole idea pipeline for one cycle."""
    root = Path(run_root)
    world = world or World.load(root)
    config = config or world.config
    cycle = int(cycle)
    split = int(split)
    log = store.open_log(root, cycle)
    sparks = store.read_sparks(root, cycle)

    # 1. Harvest every fork but E2, in explicit day ranges.
    for record in run_forks(root):
        fork = str(record.get("fork_id", ""))
        days = sources.available_days(root, fork)
        if not days:
            continue
        last = days[-1]
        if fork == "S":
            first, end = 1, min(split, last)
        else:
            first, end = split + 1, last
        if first > end:
            continue
        for week, first_day, last_day in week_ranges(first, end):
            rows = harvest_module.run_harvest(
                root, cycle, fork, week, first_day, last_day, port,
                world=world, config=config, log=log)
            sparks = store.merge_sparks(sparks, rows)
            store.write_sparks(root, cycle, sparks)

    # 2. Filter and lens the life's sparks.
    _filter_and_lens(sparks, root, cycle, port, world, config, log)
    store.write_sparks(root, cycle, sparks)

    # 3. The baseline arm, matched to the life's spark count.
    count = baseline_module.baseline_count(sparks)
    baseline_rows = baseline_module.run_baseline(
        root, cycle, port, count, world=world, config=config, log=log)
    sparks = store.merge_sparks(sparks, baseline_rows)
    store.write_sparks(root, cycle, sparks)
    _filter_and_lens(sparks, root, cycle, port, world, config, log,
                     baseline_only=True)
    store.write_sparks(root, cycle, sparks)

    # 4. The blind sheet, key and rating table.
    sheet_module.run_sheet(root, cycle, sparks, world, config, log=log)
    return _summary(sparks, root, cycle)


__all__ = ["run_cycle", "run_forks", "week_ranges"]
