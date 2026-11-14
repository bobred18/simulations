"""The banality filter: ``cold.ideas`` and ``judge.near`` (contracts 8.4, 9.2).

For each spark with stimuli: three cold-idea calls, then two judge calls, the
second with the cold list reversed and every pitch's number kept.  Per pitch
the higher P and the higher S win; near means any P2, or P at least 1 with S2.
The lowest lexical distance is logged beside the verdict for audit.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.ideas import sources
from sim.ideas import store
from sim.measure import distance as distance_module
from sim.model.port import ModelPort
from sim.world.world import World

COLD_LINE_RE = re.compile(r"^\s*(\d+)[.)]\s+(.+)$", re.MULTILINE)
NEAR_LINE_RE = re.compile(r"^\s*(\d+)\s*:\s*P([012])\s+S([012])\s*$", re.MULTILINE)

DEFAULT_OUTPUT_SCORES = {"p": 0, "s": 0}


def parse_cold_ideas(text: str) -> dict[str, Any]:
    """The numbered lines of one ``cold.ideas`` answer, in order."""
    ideas = [match.group(2).strip() for match in COLD_LINE_RE.finditer(str(text or ""))]
    ideas = [idea for idea in ideas if idea]
    return {
        "ok": bool(ideas),
        "ideas": ideas,
        "count": len(ideas),
        "detail": "" if ideas else "no numbered idea line",
    }


def parse_near(text: str, numbers: Sequence[int] | None = None) -> dict[str, Any]:
    """Parse ``N: Pn Sm`` lines; missing expected numbers make ``ok`` false."""
    expected = {int(number) for number in (numbers or [])}
    scores: dict[int, dict[str, int]] = {}
    for match in NEAR_LINE_RE.finditer(str(text or "")):
        number = int(match.group(1))
        if expected and number not in expected:
            continue
        scores[number] = {"p": int(match.group(2)), "s": int(match.group(3))}
    wanted = expected or set(scores)
    ok = bool(scores) and wanted.issubset(scores)
    return {
        "ok": ok,
        "scores": scores,
        "detail": "" if ok else "missing judge line(s)",
    }


def scores_with_defaults(scores: Mapping[Any, Mapping[str, Any]],
                         numbers: Sequence[int]) -> dict[int, dict[str, int]]:
    out: dict[int, dict[str, int]] = {}
    for number in numbers:
        value = scores.get(number) or scores.get(str(number))
        if isinstance(value, Mapping):
            out[int(number)] = {
                "p": int(value.get("p", 0)), "s": int(value.get("s", 0)),
            }
        else:
            out[int(number)] = dict(DEFAULT_OUTPUT_SCORES)
    return out


def merge_near_scores(first: Mapping[Any, Mapping[str, Any]],
                      second: Mapping[Any, Mapping[str, Any]],
                      numbers: Sequence[int]) -> dict[int, dict[str, int]]:
    """Per pitch the higher P and the higher S over the two runs."""
    left = scores_with_defaults(first, numbers)
    right = scores_with_defaults(second, numbers)
    return {
        int(number): {
            "p": max(left[int(number)]["p"], right[int(number)]["p"]),
            "s": max(left[int(number)]["s"], right[int(number)]["s"]),
        }
        for number in numbers
    }


def near_verdict(scores: Mapping[Any, Mapping[str, Any]]) -> dict[str, Any]:
    """Near = any P2, or P of 1 or more with S2 (contracts 8.4)."""
    hits: list[dict[str, int]] = []
    for number in sorted((int(key) for key in scores)):
        value = scores.get(number) or scores.get(str(number)) or {}
        p = int(value.get("p", 0))
        s = int(value.get("s", 0))
        if p == 2 or (p >= 1 and s == 2):
            hits.append({"n": number, "p": p, "s": s})
    return {
        "near": bool(hits),
        "hits": hits,
        "detail": "near" if hits else "not near",
    }


def _spark_text(spark: Mapping[str, Any]) -> str:
    quotes = [str(quote) for quote in (spark.get("quotes") or []) if str(quote)]
    parts = [str(spark.get("restatement", "")).strip(), *quotes]
    return "\n\n".join(part for part in parts if part)


def _pitches(ideas: Sequence[str], reverse: bool = False) -> str:
    numbers = list(range(1, len(ideas) + 1))
    if reverse:
        numbers = list(reversed(numbers))
    return "\n".join(f"{number}. {ideas[number - 1]}" for number in numbers)


def _cold_verdict(spark: Mapping[str, Any], ideas: Sequence[str],
                  forward: Mapping[str, Any],
                  reversed_run: Mapping[str, Any],
                  min_d_lex: float | None) -> dict[str, Any]:
    numbers = list(range(1, len(ideas) + 1))
    merged = merge_near_scores(forward.get("scores") or {},
                               reversed_run.get("scores") or {}, numbers)
    verdict = near_verdict(merged)
    near = bool(verdict["near"])
    return {
        "spark_id": str(spark.get("id", "")),
        "filter": "cold_ideas",
        "ok": bool(ideas),
        "cold_ideas": list(ideas),
        "scores": {str(number): value for number, value in merged.items()},
        "forward": {
            "ok": bool(forward.get("ok")),
            "scores": {str(number): value
                       for number, value in (forward.get("scores") or {}).items()},
        },
        "reversed": {
            "ok": bool(reversed_run.get("ok")),
            "scores": {str(number): value
                       for number, value in (reversed_run.get("scores") or {}).items()},
        },
        "near": near,
        "hits": verdict["hits"],
        "min_d_lex": min_d_lex,
        "status": "shortest_path" if near else "survived",
    }


def run_filter(run_root: str | Path, cycle: int, spark: Mapping[str, Any],
               port: ModelPort, world: World | None = None,
               config: Mapping[str, Any] | None = None,
               log: Any = None,
               state: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Filter one spark; an existing ``filter/<id>.json`` is read, not redone."""
    path = store.filter_path(run_root, cycle, str(spark.get("id", "")))
    if path.is_file():
        return store.read_json(path)
    world = world or World.load(run_root)
    config = config or world.config
    if log is None:
        log = store.open_log(run_root, cycle)
    port = store.bind_port(port, log)
    spark_id = str(spark.get("id", ""))
    stimuli = [str(stimulus) for stimulus in (spark.get("stimuli") or [])]
    if not stimuli:
        verdict = {
            "spark_id": spark_id,
            "filter": "no_stimuli",
            "ok": True,
            "cold_ideas": [],
            "scores": {},
            "forward": {"ok": True, "scores": {}},
            "reversed": {"ok": True, "scores": {}},
            "near": False,
            "hits": [],
            "min_d_lex": None,
            "status": "survived",
        }
        store.write_json(path, verdict)
        return verdict
    if state is None and spark.get("fork") not in (None, "base"):
        state = sources.latest_state(run_root, str(spark.get("fork")))
    material = sources.stimuli_text(run_root, world, stimuli, state)
    if not material.strip():
        store.note(log, 0, f"cold-{spark_id}", 0, {
            "what": "stimuli_text_missing", "stimuli": stimuli,
        })
    cold_calls = int(((config.get("ideas") or {}).get("cold_calls", 3)))
    per_call = int(((config.get("ideas") or {}).get("ideas_per_call", 10)))
    cold = store.make_caller(port, log, 0, f"cold-{spark_id}")
    ideas: list[str] = []
    ideas_by_call: list[list[str]] = []
    messages = world.render_prompt("cold.ideas", {"stimuli": material})
    for call_index in range(cold_calls):
        result = cold.ask("cold.ideas", messages,
                          lambda text: parse_cold_ideas(text))
        call_ideas = list(result.get("ideas") or [])[:per_call]
        ideas_by_call.append(call_ideas)
        ideas.extend(call_ideas)
        if not result.get("ok") or len(result.get("ideas") or []) != per_call:
            store.note(log, 0, cold.beat, call_index, {
                "what": "cold_ideas_short", "call": call_index,
                "count": len(call_ideas), "ok": bool(result.get("ok")),
            })
    store.note(log, 0, cold.beat, cold_calls, {
        "what": "cold_ideas_total", "count": len(ideas),
    })
    if not ideas:
        verdict = _cold_verdict(spark, [], {"ok": False, "scores": {}},
                                {"ok": False, "scores": {}}, None)
        verdict["filter"] = "no_cold_ideas"
        verdict["status"] = "survived"
        store.write_json(path, verdict)
        return verdict
    numbers = list(range(1, len(ideas) + 1))
    near = store.make_caller(port, log, 0, f"near-{spark_id}")
    spark_text = _spark_text(spark)
    forward_messages = world.render_prompt("judge.near", {
        "spark": spark_text,
        "cold_ideas": _pitches(ideas, reverse=False),
    })
    forward = near.ask("judge.near", forward_messages,
                       lambda text: parse_near(text, numbers))
    reversed_messages = world.render_prompt("judge.near", {
        "spark": spark_text,
        "cold_ideas": _pitches(ideas, reverse=True),
    })
    reversed_run = near.ask("judge.near", reversed_messages,
                            lambda text: parse_near(text, numbers))
    if not forward.get("ok"):
        store.note(log, 0, near.beat, 0, {
            "what": "judge_near_missing_lines", "run": "forward",
        })
    if not reversed_run.get("ok"):
        store.note(log, 0, near.beat, 1, {
            "what": "judge_near_missing_lines", "run": "reversed",
        })
    merged = merge_near_scores(forward.get("scores") or {},
                               reversed_run.get("scores") or {}, numbers)
    restatement = str(spark.get("restatement", ""))
    corpus = [*ideas, restatement]
    min_d_lex: float | None = None
    for idea in ideas:
        value = distance_module.d_lex(restatement, idea, corpus,
                                      getattr(world, "index", None))
        min_d_lex = value if min_d_lex is None else min(min_d_lex, value)
    verdict = _cold_verdict(spark, ideas, forward, reversed_run, min_d_lex)
    verdict["scores"] = {str(number): value for number, value in merged.items()}
    store.write_json(path, verdict)
    return verdict


__all__ = [
    "merge_near_scores",
    "near_verdict",
    "parse_cold_ideas",
    "parse_near",
    "run_filter",
    "scores_with_defaults",
]
