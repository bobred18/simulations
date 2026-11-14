"""Shared test helpers; no network, no real run directories."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from sim.core import calendar, config as config_module, run, schema
from sim.core.fsutil import write_json_atomic

REPO = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def default_config() -> dict[str, Any]:
    """The repo's full config/default.json, for callers that need ``web``."""
    return read_json(REPO / "config" / "default.json")


def web_config(**overrides: Any) -> dict[str, Any]:
    """A full run config with chosen ``web`` values laid over the defaults."""
    config = default_config()
    config["web"].update(overrides)
    return config


def make_run_dir(base: Path, run_id: str = "t", budget: float = 1.0,
                 seed: str = "5eed0001") -> Path:
    root = base / run_id
    run.ensure_run_layout(root, forks=("S",))
    record = schema.new(
        "Run",
        run_id=run_id,
        root_seed=seed,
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


def current_versions(root: Path) -> Any:
    """The four versions recomputed from the current code and the frozen world."""
    from sim.core import config as config_module

    return run.Versions(
        harness_version=run.harness_version(),
        prompts_hash=run.prompts_hash(root / "world"),
        world_hash=run.world_hash(root / "world"),
        config_hash=config_module.load_run_config(root)[1],
    )


def make_world_run(base: Path, run_id: str = "w", seed: str = "5eed0002",
                   deck: Path | None = FIXTURES / "deck_b2.jsonl",
                   people: Path | None = FIXTURES / "people",
                   budget: float = 1.0, later_letter: bool = True) -> Path:
    """A B2 fixture run: world_src data, a deck, one person, day-0 snapshot.

    Since P9, ordinary fork tests need the day-20 letter, so it is frozen and
    recorded by default; ``later_letter=False`` gives the paused-before-letter
    shape for the P9 tests.
    """
    root = make_run_dir(base, run_id=run_id, budget=budget, seed=seed)
    world_dir = root / "world"
    for name in ("timetable.json", "pupils.json", "feelings.txt", "noise.txt",
                 "seed_memories.json"):
        source = REPO / "world_src" / name
        if source.is_file():
            shutil.copyfile(source, world_dir / name)
    shutil.copyfile(REPO / "config" / "default.json", world_dir / "config.json")
    write_json_atomic(world_dir / "calendar.json", calendar.build_calendar(seed))
    if deck is not None:
        shutil.copyfile(deck, world_dir / "deck.jsonl")
    if people is not None:
        (world_dir / "people").mkdir(parents=True, exist_ok=True)
        for path in sorted(people.glob("*.json")):
            shutil.copyfile(path, world_dir / "people" / path.name)
    if later_letter:
        letters = world_dir / "letters"
        letters.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURES / "letters" / "day-20.md",
                        letters / "day-20.md")

    from sim.world import day0
    from sim.world.world import World

    # The stricter previous-day check recomputes the versions from these bytes
    # (core review M1), so the fixture record must carry the real ones.
    record = run.read_run(root)
    record["versions"] = current_versions(root)
    record["later_world"] = run.later_world_hashes(world_dir)
    run.write_run(root, record)

    world = World.load(root)
    state = day0.initial_state(world, record["versions"])
    errors = schema.validate("ForkState", state)
    if errors:
        raise AssertionError("; ".join(errors))
    run.write_snapshot(run.fork_dir(root, "S"), 0, state)
    return root


def make_b4c_run(base: Path, run_id: str = "b", seed: str = "5eed0008",
                 budget: float = 1.0) -> Path:
    """A B2 fixture run plus the B4c town index and project truth.

    The day-0 snapshot is rebuilt after the two files are copied, because the
    world hash and the projects' records depend on them.
    """
    root = make_world_run(base, run_id=run_id, seed=seed, budget=budget)
    world_dir = root / "world"
    for name in ("index.json", "projects.json", "ids.json"):
        shutil.copyfile(REPO / "world_src" / name, world_dir / name)

    from sim.world import day0
    from sim.world.world import World

    record = run.read_run(root)
    record["versions"] = current_versions(root)
    run.write_run(root, record)
    world = World.load(root)
    state = day0.initial_state(world, record["versions"])
    errors = schema.validate("ForkState", state)
    if errors:
        raise AssertionError("; ".join(errors))
    run.write_snapshot(run.fork_dir(root, "S"), 0, state)
    return root


def make_room_run(base: Path, run_id: str = "room", seed: str = "5eed0008",
                  budget: float = 1.0) -> Path:
    """A B4c run plus the B5b room feeds (``radio.jsonl``, ``shelf.jsonl``)."""
    root = make_b4c_run(base, run_id=run_id, seed=seed, budget=budget)
    world_dir = root / "world"
    for name in ("radio.jsonl", "shelf.jsonl"):
        shutil.copyfile(REPO / "world_src" / name, world_dir / name)

    from sim.world import day0
    from sim.world.world import World

    record = run.read_run(root)
    record["versions"] = current_versions(root)
    run.write_run(root, record)
    world = World.load(root)
    state = day0.initial_state(world, record["versions"])
    errors = schema.validate("ForkState", state)
    if errors:
        raise AssertionError("; ".join(errors))
    run.write_snapshot(run.fork_dir(root, "S"), 0, state)
    return root


def make_measure_run(base: Path, run_id: str = "m", seed: str = "5eed0009",
                     budget: float = 1.0) -> Path:
    """A room fixture run plus the real prompts and the BFAS item file."""
    root = make_room_run(base, run_id=run_id, seed=seed, budget=budget)
    world_dir = root / "world"
    for name in ("prompts.json", "ipip_bfas.json"):
        shutil.copyfile(REPO / "world_src" / name, world_dir / name)

    from sim.world import day0
    from sim.world.world import World

    record = run.read_run(root)
    record["versions"] = current_versions(root)
    run.write_run(root, record)
    world = World.load(root)
    state = day0.initial_state(world, record["versions"])
    errors = schema.validate("ForkState", state)
    if errors:
        raise AssertionError("; ".join(errors))
    run.write_snapshot(run.fork_dir(root, "S"), 0, state)
    return root


def run_fake_day(root: Path, day: int, registry: dict[str, Any] | None = None,
                 backend: Any = None, fork: str = "S"):
    """Run one fake day; return (state, backend)."""
    from sim.day.runner import run_day
    from sim.model.fake import FakeBackend
    from sim.model.fake_day import day_registry
    from sim.model.meter import CostMeter
    from sim.model.port import ModelPort
    from sim.world.world import World

    world = World.load(root)
    config, _ = config_module.load_run_config(root)
    if backend is None:
        backend = FakeBackend(config, registry or day_registry())
    port = ModelPort(config, backend, meter=CostMeter(float("inf")),
                     run_dir=root)
    state = run_day(root, fork, day, port, world)
    return state, backend


def log_entries(root: Path, day: int, fork_id: str = "S") -> list[dict[str, Any]]:
    from sim.core.log import read_log

    return read_log(run.day_log_path(run.fork_dir(root, fork_id), day))


def all_log_entries(run_dir: Path) -> list[dict[str, Any]]:
    from sim.core.log import read_log

    entries: list[dict[str, Any]] = []
    for path in sorted(run_dir.glob("forks/*/day-*.log.jsonl")):
        entries.extend(read_log(path))
    return entries


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)
