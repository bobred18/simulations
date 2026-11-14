"""The baseline arm: matched sparks from the seed and two real stimuli.

The count is the number of life sparks in the cycle (S included, E2 excluded).
Each call gets the identity card, the voice slot and seed memories until the
rendered request reaches the mean character length of the cycle's harvest
requests, and two stimuli drawn from deck cards and shelf excerpts.  The call
is then filtered and lensed by the same stages as the life's sparks.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.ideas import sources
from sim.ideas import store
from sim.model.port import ModelPort
from sim.world.world import Draws, World

NOTE_RE = re.compile(r"(?ms)^\s*NOTE:\s*(.+?)^RESTATEMENT:\s*(.+?)\s*$")


def baseline_count(sparks: Sequence[Mapping[str, Any]]) -> int:
    """Life sparks in the cycle: both origins, every fork but E2."""
    count = 0
    for spark in sparks:
        if str(spark.get("origin")) not in ("in_life", "harvested"):
            continue
        if str(spark.get("fork")) == "E2":
            continue
        count += 1
    return count


def harvest_request_mean(run_root: str | Path, cycle: int) -> float:
    """Mean character length of this cycle's harvest.scan/collide requests."""
    values: list[int] = []
    directory = store.cycle_dir(run_root, cycle) / "harvest"
    if directory.is_dir():
        for path in sorted(directory.glob("*.jsonl")):
            unit = store.read_unit(path)
            if not unit:
                continue
            values.extend(int(value) for value in
                          (unit["meta"].get("request_chars") or []))
    if not values:
        return 0.0
    return sum(values) / len(values)


def baseline_pool(world: World) -> list[dict[str, str]]:
    """Deck card texts and shelf excerpts, in id order."""
    pool: list[dict[str, str]] = []
    for card in getattr(world, "deck", []) or []:
        text = str(card.get("text", "")).strip()
        if text:
            pool.append({"id": str(card.get("id", "")), "text": text})
    for item in getattr(world, "shelf", []) or []:
        text = str(item.get("excerpt", "")).strip()
        if text:
            pool.append({"id": str(item.get("id", "")), "text": text})
    pool.sort(key=lambda row: row["id"])
    return pool


def pick_baseline_stimuli(world: World, draws: Any, cycle: int,
                          number: int) -> list[dict[str, str]]:
    """Two distinct stimuli from the deck and the shelf, by world draws."""
    pool = baseline_pool(world)
    if not pool:
        return []
    first_u = draws.world(f"baseline:{int(cycle)}:{int(number)}:a",
                          "baseline stimulus a", beat="baseline", step=number)
    first = pool[min(int(first_u * len(pool)), len(pool) - 1)]
    remaining = [row for row in pool if row["id"] != first["id"]]
    if not remaining:
        return [first]
    second_u = draws.world(f"baseline:{int(cycle)}:{int(number)}:b",
                           "baseline stimulus b", beat="baseline", step=number)
    second = remaining[min(int(second_u * len(remaining)), len(remaining) - 1)]
    return [first, second]


def _render(world: World, padding: str, stimulus_a: str,
            stimulus_b: str) -> list[dict[str, str]]:
    return world.render_prompt("baseline.spark", {
        "identity": world.identity_slot_text(),
        "padding": padding,
        "stimulus_a": stimulus_a,
        "stimulus_b": stimulus_b,
    })


def padding_for(world: World, target_chars: float, stimulus_a: str,
                stimulus_b: str) -> dict[str, Any]:
    """Voice slot, then whole seed memories, stopping before the one too long."""
    padding = world.voice_slot_text()
    used = 0
    if target_chars and float(target_chars) > 0:
        for memory in getattr(world, "seed_memories", []) or []:
            text = str(memory.get("text", "")).strip()
            if not text:
                continue
            candidate = padding + "\n\n" + text
            chars = sources.harvest_request_chars(
                _render(world, candidate, stimulus_a, stimulus_b))
            if chars > float(target_chars):
                break
            padding = candidate
            used += 1
    chars = sources.harvest_request_chars(
        _render(world, padding, stimulus_a, stimulus_b))
    return {
        "padding": padding,
        "chars": chars,
        "target": float(target_chars),
        "memories_used": used,
    }


def _cut_words(text: str, limit: int) -> str:
    words = str(text or "").split()
    if limit <= 0 or len(words) <= limit:
        return " ".join(words)
    return " ".join(words[:limit])


def parse_baseline(answer: str) -> dict[str, Any]:
    match = NOTE_RE.search(str(answer or ""))
    if not match:
        return {"ok": False, "note": "", "restatement": "",
                "detail": "missing NOTE or RESTATEMENT"}
    note = " ".join(match.group(1).split())
    restatement = " ".join(match.group(2).split())
    return {
        "ok": bool(note and restatement),
        "note": note,
        "restatement": restatement,
        "detail": "" if note and restatement else "empty NOTE or RESTATEMENT",
    }


def _spark(number: int, cycle: int, parsed: Mapping[str, Any],
           stimuli: Sequence[Mapping[str, str]],
           max_words: int, log: Any) -> dict[str, Any]:
    note = str(parsed.get("note", ""))
    restatement = str(parsed.get("restatement", ""))
    if len(note.split()) > 60:
        note = _cut_words(note, 60)
        store.note(log, 0, f"base-c{cycle:02d}-b{number:02d}", 0, {
            "what": "baseline_note_cut", "limit": 60,
        })
    if len(restatement.split()) > int(max_words):
        restatement = _cut_words(restatement, int(max_words))
        store.note(log, 0, f"base-c{cycle:02d}-b{number:02d}", 0, {
            "what": "restatement_cut", "limit": int(max_words),
        })
    stimulus_ids = [row["id"] for row in stimuli]
    return {
        "id": f"base-c{int(cycle):02d}-b{int(number):02d}",
        "fork": "base",
        "week": 0,
        "origin": "baseline",
        "quotes": [note],
        "restatement": restatement,
        "sources": list(stimulus_ids),
        "source_refs": [],
        "stimuli": list(stimulus_ids),
        "days": [],
        "status": "new",
    }


def run_baseline(run_root: str | Path, cycle: int, port: ModelPort,
                 count: int, world: World | None = None,
                 config: Mapping[str, Any] | None = None,
                 log: Any = None) -> list[dict[str, Any]]:
    """Generate up to ``count`` baseline sparks; an existing unit is read."""
    path = store.baseline_path(run_root, cycle)
    unit = store.read_unit(path)
    if unit is not None:
        return list(unit["rows"])
    world = world or World.load(run_root)
    config = config or world.config
    if log is None:
        log = store.open_log(run_root, cycle)
    port = store.bind_port(port, log)
    ideas = (config.get("ideas") or {})
    max_words = int(ideas.get("restatement_max_words", 40))
    target = harvest_request_mean(run_root, cycle)
    draws = Draws(world.root_seed, "", log=log, day=0)
    rows: list[dict[str, Any]] = []
    request_chars: list[int] = []
    failed: list[int] = []
    for number in range(1, int(count) + 1):
        picked = pick_baseline_stimuli(world, draws, cycle, number)
        text_a = picked[0]["text"] if picked else ""
        text_b = picked[1]["text"] if len(picked) > 1 else ""
        padding = padding_for(world, target, text_a, text_b)["padding"]
        messages = _render(world, padding, text_a, text_b)
        request_chars.append(sources.harvest_request_chars(messages))
        caller = store.make_caller(port, log, 0, f"base-c{cycle:02d}-b{number:02d}")
        result = caller.ask("baseline.spark", messages,
                            lambda text: parse_baseline(text))
        if not result.get("ok"):
            failed.append(number)
            store.note(log, 0, caller.beat, 0, {
                "what": "baseline_dropped", "reason": "parse",
                "detail": str(result.get("detail", "")),
            })
            continue
        rows.append(_spark(number, cycle, result, picked, max_words, log))
    meta = {
        "cycle": int(cycle),
        "count": int(count),
        "made": len(rows),
        "failed": failed,
        "mean_request_chars": target,
        "request_chars": request_chars,
    }
    store.write_unit(path, meta, rows)
    return rows


__all__ = [
    "baseline_count",
    "baseline_pool",
    "harvest_request_mean",
    "padding_for",
    "parse_baseline",
    "pick_baseline_stimuli",
    "run_baseline",
]
