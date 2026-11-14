"""Shared test helpers; no network, no real run directories."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import run, schema


def make_run_dir(base: Path, run_id: str = "t", budget: float = 1.0) -> Path:
    root = base / run_id
    run.ensure_run_layout(root, forks=("S",))
    record = schema.new(
        "Run",
        run_id=run_id,
        root_seed="5eed0001",
        day1=run.DAY1,
        days=run.DAYS,
        versions=schema.new(
            "Versions",
            harness_version="test",
            prompts_hash="p",
            world_hash="w",
            config_hash="c",
        ),
        budget_usd=budget,
        cost_usd=0.0,
        forks=["S"],
        status="new",
        world_missing=[],
        measure_version="",
    )
    run.write_run(root, record)
    run.write_fork(
        run.fork_dir(root, "S"),
        schema.new("Fork", fork_id="S", parent=None, at_day=0, diet="S",
                   salt="", twin_of=None, status="new"),
    )
    return root


def all_log_entries(run_dir: Path) -> list[dict[str, Any]]:
    from sim.core.log import read_log

    entries: list[dict[str, Any]] = []
    for path in sorted(run_dir.glob("forks/*/day-*.log.jsonl")):
        entries.extend(read_log(path))
    return entries
