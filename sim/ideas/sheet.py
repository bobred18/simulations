"""The blind sheet and its key (contracts 9.4).

About twenty lensed ideas: half from the lives, round-robin over the diets that
have lensed sparks, and half from the baseline.  Every pick is a world draw
among that group, not the best one.  The sheet holds n, title, pitch and loop
only; the key and the rating table are separate files.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.core import draws as draws_module
from sim.core import fsutil
from sim.ideas import store
from sim.world.world import Draws, World


def _diet(world: World, fork: str) -> str:
    if fork == "base":
        return "baseline"
    try:
        return str(world.fork(fork).get("diet", "S"))
    except (OSError, ValueError):
        return "S"


def _lensed_groups(sparks: Sequence[Mapping[str, Any]], world: World
                   ) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    baseline: list[dict[str, Any]] = []
    for spark in sparks:
        if str(spark.get("status")) != "lensed":
            continue
        if str(spark.get("origin")) == "baseline":
            baseline.append(dict(spark))
            continue
        diet = _diet(world, str(spark.get("fork", "")))
        groups.setdefault(diet, []).append(dict(spark))
    for diet in groups:
        groups[diet].sort(key=lambda spark: str(spark.get("id", "")))
    baseline.sort(key=lambda spark: str(spark.get("id", "")))
    return groups, baseline


def _pick(pool: list[dict[str, Any]], u: float) -> dict[str, Any]:
    if not pool:
        raise ValueError("cannot pick from an empty sheet pool")
    index = min(int(float(u) * len(pool)), len(pool) - 1)
    return pool.pop(index)


def build_sheet(sparks: Sequence[Mapping[str, Any]], world: World,
                config: Mapping[str, Any], cycle: int, root_seed: str,
                draws: Any = None) -> dict[str, Any]:
    """Build the ordered rows and the shortfall note; no file is written."""
    ideas = (config or {}).get("ideas") or {}
    size = int(ideas.get("blind_sheet_size", 20))
    life_target = size // 2
    base_target = size - life_target
    if draws is None:
        draws = Draws(str(root_seed), "", log=None, day=0)
    groups, baseline = _lensed_groups(sparks, world)
    diets = sorted(groups)
    life_picks: list[dict[str, Any]] = []
    remaining = {diet: list(rows) for diet, rows in groups.items()}
    while len(life_picks) < life_target and any(remaining[diet] for diet in diets):
        for diet in diets:
            if len(life_picks) >= life_target:
                break
            pool = remaining[diet]
            if not pool:
                continue
            index = len(life_picks)
            u = draws.world(f"sheet:life:{int(cycle)}:{index}",
                            "sheet life pick", beat="sheet", step=index)
            life_picks.append(_pick(pool, u))
    base_picks: list[dict[str, Any]] = []
    pool = list(baseline)
    while len(base_picks) < base_target and pool:
        index = len(base_picks)
        u = draws.world(f"sheet:base:{int(cycle)}:{index}",
                        "sheet baseline pick", beat="sheet", step=index)
        base_picks.append(_pick(pool, u))
    chosen = [*life_picks, *base_picks]
    order = draws_module.shuffle(
        [str(spark.get("id", "")) for spark in chosen],
        str(root_seed), "world", f"sheet:cycle:{int(cycle)}:order")
    by_id = {str(spark.get("id", "")): spark for spark in chosen}
    rows: list[dict[str, Any]] = []
    for n, spark_id in enumerate(order, 1):
        spark = by_id[spark_id]
        rows.append({
            "n": n,
            "spark_id": spark_id,
            "origin": str(spark.get("origin", "")),
            "fork": str(spark.get("fork", "")),
            "diet": _diet(world, str(spark.get("fork", ""))),
            "title": str(spark.get("title", "")),
            "pitch": str(spark.get("pitch", "")),
            "loop": [str(line) for line in (spark.get("loop") or [])],
        })
    shortfall = {
        "wanted": {"life": life_target, "baseline": base_target},
        "got": {"life": len(life_picks), "baseline": len(base_picks)},
        "note": "",
    }
    if len(life_picks) < life_target or len(base_picks) < base_target:
        shortfall["note"] = (
            f"short: life {len(life_picks)} of {life_target}, "
            f"baseline {len(base_picks)} of {base_target}")
    return {"rows": rows, "shortfall": shortfall}


def render_sheet(rows: Sequence[Mapping[str, Any]]) -> str:
    """The blind markdown: n, title, pitch and loop only."""
    lines: list[str] = ["# Blind sheet", ""]
    for row in rows:
        lines.append(f"## {int(row['n'])}")
        lines.append("")
        lines.append(f"**{row.get('title', '')}**")
        lines.append("")
        lines.append(str(row.get("pitch", "")))
        lines.append("")
        for index, line in enumerate(row.get("loop") or [], 1):
            lines.append(f"{index}. {line}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_sheet_files(run_root: str | Path, cycle: int,
                      rows: Sequence[Mapping[str, Any]],
                      shortfall: Mapping[str, Any]) -> dict[str, Path]:
    directory = store.report_dir(run_root, cycle)
    directory.mkdir(parents=True, exist_ok=True)
    sheet = directory / "blind_sheet.md"
    key = directory / "blind_key.json"
    ratings = directory / "ratings.csv"
    with open(sheet, "w", encoding="utf-8", newline="") as handle:
        handle.write(render_sheet(rows))
    key_rows: dict[str, Any] = {}
    for row in rows:
        key_rows[str(int(row["n"]))] = {
            "spark_id": str(row.get("spark_id", "")),
            "origin": str(row.get("origin", "")),
            "fork": str(row.get("fork", "")),
            "diet": str(row.get("diet", "")),
        }
    key_rows["_shortfall"] = dict(shortfall)
    fsutil.write_json_atomic(key, key_rows)
    with open(ratings, "w", encoding="utf-8", newline="") as handle:
        handle.write("n,steal,note\n")
        for row in rows:
            handle.write(f"{int(row['n'])},,\n")
    return {"sheet": sheet, "key": key, "ratings": ratings}


def run_sheet(run_root: str | Path, cycle: int,
              sparks: Sequence[Mapping[str, Any]], world: World,
              config: Mapping[str, Any],
              log: Any = None) -> dict[str, Any]:
    """Build, write and store the cycle's sheet unit (no model call)."""
    draws = Draws(world.root_seed, "", log=log, day=0)
    sheet = build_sheet(sparks, world, config, cycle, world.root_seed, draws)
    paths = write_sheet_files(run_root, cycle, sheet["rows"],
                              sheet["shortfall"])
    store.write_json(store.sheet_path(run_root, cycle), {
        "cycle": int(cycle),
        **sheet,
        "paths": {name: str(path) for name, path in paths.items()},
    })
    return sheet


__all__ = ["build_sheet", "render_sheet", "run_sheet", "write_sheet_files"]
