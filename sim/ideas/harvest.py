"""The harvester: ``harvest.scan`` and ``harvest.collide`` (contracts 9.1).

A scan has no quota: a week with no spark writes a unit file with no rows, and
the pipeline goes on.  Every quote is checked as a substring of a cited text;
a quote that fails is dropped and logged, and a spark with no quote left is
dropped and logged.  A restatement over the configured limit is cut and
logged.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.core import draws as draws_module
from sim.ideas import sources
from sim.ideas import store
from sim.night.keys import draw_id_map
from sim.model.port import ModelPort
from sim.world.world import Draws, World

NOTHING_RE = re.compile(r"^\s*NOTHING\s*$", re.IGNORECASE)
STRUCTURE_RE = re.compile(r"(?mi)^\s*STRUCTURE:\s*(.+?)\s*$")
NONE_RE = re.compile(r"^\s*NONE\s*$", re.IGNORECASE)


def _word_count(text: str) -> int:
    return len(str(text).split())


def cut_words(text: str, max_words: int) -> str:
    words = str(text or "").split()
    if max_words <= 0 or len(words) <= max_words:
        return " ".join(words)
    return " ".join(words[:max_words])


def _scan_ids(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, list):
        return [str(item) for item in value if str(item)]
    return []


def parse_scan(answer: str, texts: Mapping[str, Mapping[str, Any]],
               *, max_words: int = 40, log: Any = None, day: int = 0,
               beat: str = "scan") -> dict[str, Any]:
    """Parse ``harvest.scan`` output, checking quotes against cited sources.

    Returns ``{"ok", "sparks", "drops", "detail"}``.  ``sparks`` are drafts:
    ``src``, ``quotes``, ``restatement``.  A line that is not a JSON object is
    dropped and logged; a parse with no valid object line is ``ok`` false so
    the caller can re-ask once.
    """
    sparks: list[dict[str, Any]] = []
    drops: list[str] = []
    saw_valid = False
    valid_lines = 0
    for line in str(answer or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if NONE_RE.match(stripped):
            return {"ok": True, "sparks": [], "drops": drops, "detail": ""}
        try:
            item = json.loads(stripped)
        except json.JSONDecodeError:
            drops.append("bad_json")
            store.note(log, day, beat, 0, {
                "what": "spark_dropped", "reason": "bad_json", "line": stripped,
            })
            continue
        if not isinstance(item, Mapping):
            drops.append("bad_json")
            store.note(log, day, beat, 0, {
                "what": "spark_dropped", "reason": "bad_json", "line": stripped,
            })
            continue
        saw_valid = True
        valid_lines += 1
        src = _scan_ids(item.get("src"))
        quotes_in = item.get("quotes")
        quotes = [quotes_in] if isinstance(quotes_in, str) else (
            [str(quote) for quote in quotes_in if isinstance(quote, str)]
            if isinstance(quotes_in, list) else [])
        kept: list[str] = []
        for quote in quotes:
            if not quote:
                continue
            matched = False
            for source_id in src:
                source = texts.get(source_id)
                if source is not None and quote in str(source.get("text", "")):
                    matched = True
                    break
            if matched:
                kept.append(quote)
            else:
                drops.append("not_verbatim")
                store.note(log, day, beat, 0, {
                    "what": "quote_dropped", "reason": "not_verbatim",
                    "src": src, "quote": quote,
                })
        if not kept:
            drops.append("no_quote_left")
            store.note(log, day, beat, 0, {
                "what": "spark_dropped", "reason": "no_quote_left", "src": src,
            })
            continue
        restatement = str(item.get("restatement") or "").strip()
        if _word_count(restatement) > int(max_words):
            restatement = cut_words(restatement, int(max_words))
            store.note(log, day, beat, 0, {
                "what": "restatement_cut", "limit": int(max_words),
                "src": src,
            })
        sparks.append({"src": src, "quotes": kept,
                       "restatement": restatement})
    ok = saw_valid or valid_lines > 0
    return {
        "ok": ok,
        "sparks": sparks,
        "drops": drops,
        "detail": "" if ok else "no JSON object line",
    }


def validate_sparks(answer: str, texts: Mapping[str, Mapping[str, Any]],
                    *, max_words: int = 40, log: Any = None, day: int = 0,
                    beat: str = "scan") -> dict[str, Any]:
    """The public validator used by the tests; the same as :func:`parse_scan`."""
    return parse_scan(answer, texts, max_words=max_words, log=log, day=day,
                      beat=beat)


def parse_collision(answer: str) -> dict[str, Any]:
    text = str(answer or "")
    if NOTHING_RE.search(text):
        return {"ok": True, "nothing": True, "structure": "", "detail": ""}
    match = STRUCTURE_RE.search(text)
    if match:
        return {"ok": True, "nothing": False, "structure": match.group(1).strip(),
                "detail": ""}
    return {"ok": False, "nothing": False, "structure": "",
            "detail": "missing NOTHING or STRUCTURE line"}


def _fragment_id(fragment: Mapping[str, Any]) -> str:
    return str(fragment.get("id", ""))


def _salience(fragment: Mapping[str, Any]) -> float:
    try:
        return max(1.0, float(fragment.get("salience", 1)))
    except (TypeError, ValueError):
        return 1.0


def _pair_qualifies(first: Mapping[str, Any], second: Mapping[str, Any],
                    first_day: int, last_day: int, min_days: int) -> bool:
    day_a = int(first.get("day", -10**9))
    day_b = int(second.get("day", -10**9))
    in_week_a = int(first_day) <= day_a <= int(last_day)
    in_week_b = int(first_day) <= day_b <= int(last_day)
    if not (in_week_a or in_week_b):
        return False
    if abs(day_a - day_b) < int(min_days):
        return False
    people_a = {str(person) for person in (first.get("people") or [])}
    people_b = {str(person) for person in (second.get("people") or [])}
    if people_a & people_b:
        return False
    place_a = first.get("place")
    place_b = second.get("place")
    if place_a and place_b and str(place_a) == str(place_b):
        return False
    feeling_a = str(first.get("feeling", "none") or "none")
    feeling_b = str(second.get("feeling", "none") or "none")
    if feeling_a != "none" and feeling_a == feeling_b:
        return False
    return True


def collision_pairs(candidates: Sequence[Mapping[str, Any]], week: int,
                    first_day: int, last_day: int, config: Mapping[str, Any],
                    draws: Any) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Weighted pair picks without replacement, keyed by the week's draws.

    Candidates are sorted by id, and the pair set is rebuilt from that order,
    so listing the same candidates in another order gives the same picks.  The
    id is the draw id (no fork prefix; T34), so two same-diet forks in the same
    state pick the same pairs whatever their names (contracts 2.2).
    """
    ideas = (config or {}).get("ideas") or {}
    limit = int(ideas.get("collisions_per_week", 10))
    min_days = int(ideas.get("min_days_apart", 2))
    unique = {_fragment_id(fragment): dict(fragment)
              for fragment in candidates if _fragment_id(fragment)}
    ordered = sorted(draw_id_map(unique.values()).items())
    pool: dict[str, float] = {}
    pairs: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for left in range(len(ordered)):
        for right in range(left + 1, len(ordered)):
            first = ordered[left][1]
            second = ordered[right][1]
            if not _pair_qualifies(first, second, first_day, last_day, min_days):
                continue
            key = f"{ordered[left][0]}|{ordered[right][0]}"
            pairs[key] = (first, second)
            pool[key] = _salience(first) * _salience(second)
    picked: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for index in range(min(limit, len(pool))):
        u = draws.life(f"harvest:{int(week)}:pair:{index}",
                       "collision pair", beat="collide", step=index)
        chosen = draws_module.choose(pool, u)
        picked.append(pairs[chosen])
        del pool[chosen]
    return picked


def _scan_sparks(parsed: Mapping[str, Any], fork: str, week: int,
                 texts: Mapping[str, Mapping[str, Any]],
                 run_root: str | Path, world: World, state: Any,
                 config: Mapping[str, Any]) -> list[dict[str, Any]]:
    sparks: list[dict[str, Any]] = []
    for index, draft in enumerate(parsed.get("sparks") or [], 1):
        src = [source_id for source_id in draft.get("src") or []
               if source_id in texts]
        if not src:
            continue
        days = sorted({int(texts[source_id]["day"]) for source_id in src})
        stimuli: list[str] = []
        refs: list[str] = []
        for source_id in src:
            row = texts[source_id]
            for stimulus in sources.stimuli_for_text(
                    run_root, fork, row, world, state, config):
                if stimulus not in stimuli:
                    stimuli.append(stimulus)
            ref = str(row.get("ref", ""))
            if ref and ref not in refs:
                refs.append(ref)
        sparks.append({
            "id": f"{fork}-w{week:02d}-l{index:02d}",
            "fork": fork,
            "week": int(week),
            "origin": "in_life",
            "quotes": list(draft.get("quotes") or []),
            "restatement": str(draft.get("restatement", "")),
            "sources": src,
            "source_refs": refs,
            "stimuli": stimuli,
            "days": days,
            "status": "new",
        })
    return sparks


def _collision_sparks(picked: Sequence[tuple[Mapping[str, Any], Mapping[str, Any]]],
                      fork: str, week: int, run_root: str | Path, world: World,
                      state: Any, config: Mapping[str, Any], caller: Any,
                      log: Any) -> tuple[list[dict[str, Any]], list[int]]:
    sparks: list[dict[str, Any]] = []
    chars: list[int] = []
    for index, (first, second) in enumerate(picked, 1):
        messages = world.render_prompt("harvest.collide", {
            "fragment_a": str(first.get("text", "")),
            "fragment_b": str(second.get("text", "")),
        })
        chars.append(sources.harvest_request_chars(messages))
        result = caller.ask("harvest.collide", messages, parse_collision)
        if not result.get("ok"):
            store.note(log, 0, caller.beat, index, {
                "what": "collision_dropped", "reason": "parse",
                "ids": [_fragment_id(first), _fragment_id(second)],
            })
            continue
        if result.get("nothing"):
            continue
        structure = cut_words(str(result.get("structure", "")), 40)
        stimuli: list[str] = []
        for fragment in (first, second):
            for stimulus in sources.fragment_stimuli(
                    run_root, fork, fragment, world, state, config):
                if stimulus not in stimuli:
                    stimuli.append(stimulus)
        spark_id = f"{fork}-w{week:02d}-h{index:02d}"
        sparks.append({
            "id": spark_id,
            "fork": fork,
            "week": int(week),
            "origin": "harvested",
            "quotes": [str(first.get("text", "")), str(second.get("text", ""))],
            "restatement": structure,
            "sources": [_fragment_id(first), _fragment_id(second)],
            "source_refs": [
                str((first.get("source") or {}).get("ref", "")),
                str((second.get("source") or {}).get("ref", "")),
            ],
            "stimuli": stimuli,
            "days": sorted({int(first.get("day", 0)), int(second.get("day", 0))}),
            "status": "new",
        })
    return sparks, chars


def run_harvest(run_root: str | Path, cycle: int, fork: str, week: int,
                first_day: int, last_day: int, port: ModelPort,
                world: World | None = None,
                config: Mapping[str, Any] | None = None,
                log: Any = None) -> list[dict[str, Any]]:
    """Harvest one fork-week; an existing unit is read and never redone."""
    path = store.harvest_path(run_root, cycle, fork, week)
    unit = store.read_unit(path)
    if unit is not None:
        return list(unit["rows"])
    world = world or World.load(run_root)
    config = config or world.config
    if log is None:
        log = store.open_log(run_root, cycle)
    port = store.bind_port(port, log)
    state = sources.latest_state(run_root, fork, last_day)
    rows = sources.week_texts(run_root, fork, first_day, last_day, world)
    texts = sources.texts_by_id(rows)
    scan_chars: list[int] = []
    collide_chars: list[int] = []
    scan = store.make_caller(port, log, 0, f"scan-{fork}-w{week}")
    scan_messages = world.render_prompt("harvest.scan", {
        "week_texts": sources.format_week_texts(rows),
    })
    scan_chars.append(sources.harvest_request_chars(scan_messages))
    parsed = scan.ask("harvest.scan", scan_messages, lambda text: parse_scan(
        text, texts,
        max_words=int(((config.get("ideas") or {}).get("restatement_max_words", 40))),
        log=log, day=0, beat=scan.beat))
    sparks: list[dict[str, Any]] = []
    if parsed.get("ok"):
        sparks.extend(_scan_sparks(parsed, fork, week, texts, run_root, world,
                                   state, config))
    else:
        store.note(log, 0, scan.beat, 0, {
            "what": "scan_dropped", "reason": "parse",
        })
    draws = Draws(world.root_seed, world.salt(fork), log=log, day=0)
    candidates = [fragment for fragment in
                  ((state or {}).get("person", {}) or {}).get("memory", [])
                  if fragment.get("retrievable")]
    picked = collision_pairs(candidates, week, first_day, last_day, config,
                             draws)
    collide = store.make_caller(port, log, 0, f"collide-{fork}-w{week}")
    collision_rows, collide_chars = _collision_sparks(
        picked, fork, week, run_root, world, state, config, collide, log)
    sparks.extend(collision_rows)
    meta = {
        "fork": fork,
        "week": int(week),
        "first_day": int(first_day),
        "last_day": int(last_day),
        "texts": len(rows),
        "request_chars": scan_chars + collide_chars,
        "scan_request_chars": scan_chars,
        "collide_request_chars": collide_chars,
        "pairs": len(picked),
        "sparks": len(sparks),
    }
    store.write_unit(path, meta, sparks)
    return sparks


__all__ = [
    "collision_pairs",
    "cut_words",
    "parse_collision",
    "parse_scan",
    "run_harvest",
    "validate_sparks",
]
