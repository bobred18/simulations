"""The ``judge.near`` calibration fixture and command (contracts 8.4).

The fixture holds thirty labelled pairs: ten paraphrases, ten near pairs and
ten hard-negative far pairs.  Every item gets the judge twice, the second time
with the pitch list reversed and the numbers kept.  Agreement is with the
label; the flip share is the share of items whose verdict changes under the
reversal.  Pass: at least 80% agreement and at most 10% flips.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.core import config as config_module
from sim.core import fsutil
from sim.core.log import LogWriter
from sim.ideas import filter as filter_module
from sim.ideas import store
from sim.model.port import ModelPort
from sim.world.world import World

LABELS = ("paraphrase", "near", "far")
EXPECTED_NEAR = {"paraphrase": True, "near": True, "far": False}
DEFAULT_MIN_AGREEMENT = 0.8
DEFAULT_MAX_FLIP = 0.1


def fixture_path() -> Path:
    return config_module.repo_root() / "calibration" / "near_pairs.json"


def load_fixture(path: str | Path | None = None) -> list[dict[str, Any]]:
    resolved = Path(path) if path is not None else fixture_path()
    with resolved.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError(f"{resolved}: expected a list of items")
    return [dict(item) for item in data]


def validate_fixture(items: Sequence[Mapping[str, Any]]) -> list[str]:
    errors: list[str] = []
    if len(items) != 30:
        errors.append(f"expected 30 items, got {len(items)}")
    counts = {label: 0 for label in LABELS}
    ids: set[str] = set()
    for index, item in enumerate(items):
        item_id = str(item.get("id", ""))
        if not item_id:
            errors.append(f"item {index}: missing id")
        elif item_id in ids:
            errors.append(f"item {index}: duplicate id {item_id!r}")
        ids.add(item_id)
        label = str(item.get("label", ""))
        if label not in counts:
            errors.append(f"item {item_id or index}: bad label {label!r}")
        else:
            counts[label] += 1
        spark = item.get("spark")
        if not isinstance(spark, Mapping) or not str(spark.get("restatement", "")).strip() \
                or not str(spark.get("quote", "")).strip():
            errors.append(f"item {item_id or index}: spark needs restatement and quote")
        pitches = item.get("pitches")
        if not isinstance(pitches, list) or len(pitches) != 8:
            errors.append(f"item {item_id or index}: expected 8 pitches")
        partner = item.get("partner")
        if not isinstance(partner, int) or isinstance(partner, bool) \
                or not 0 <= partner <= 7:
            errors.append(f"item {item_id or index}: bad partner index {partner!r}")
    for label, count in counts.items():
        if count != 10:
            errors.append(f"expected 10 {label} items, got {count}")
    return errors


def _spark_text(item: Mapping[str, Any]) -> str:
    spark = item.get("spark") or {}
    return "\n\n".join(part for part in (
        str(spark.get("restatement", "")).strip(),
        str(spark.get("quote", "")).strip(),
    ) if part)


def _pitch_text(pitches: Sequence[Any], reverse: bool) -> str:
    numbers = list(range(1, len(pitches) + 1))
    if reverse:
        numbers = list(reversed(numbers))
    return "\n".join(f"{number}. {pitches[number - 1]}" for number in numbers)


def _partner_verdict(scores: Mapping[Any, Mapping[str, Any]],
                     partner_number: int) -> dict[str, Any]:
    value = {partner_number: scores.get(partner_number)
             or scores.get(str(partner_number))
             or {"p": 0, "s": 0}}
    return filter_module.near_verdict(value)


def summarize_calibration(items: Sequence[Mapping[str, Any]],
                          config: Mapping[str, Any] | None = None
                          ) -> dict[str, Any]:
    """Agreement and flip share from the per-item results."""
    ideas = (config or {}).get("ideas") or {}
    calibration = ideas.get("calibration") or {}
    min_agreement = float(calibration.get("min_agreement",
                                           DEFAULT_MIN_AGREEMENT))
    max_flip = float(calibration.get("max_flip", DEFAULT_MAX_FLIP))
    total = len(items)
    agreements = sum(1 for item in items if item.get("agree"))
    flips = sum(1 for item in items
                if bool(item.get("forward_near")) != bool(item.get("reversed_near")))
    agreement = (agreements / total) if total else 0.0
    flip_share = (flips / total) if total else 0.0
    pass_agreement = agreement >= min_agreement
    pass_flip = flip_share <= max_flip
    return {
        "items": total,
        "agreements": agreements,
        "agreement": round(agreement, 4),
        "flips": flips,
        "flip_share": round(flip_share, 4),
        "min_agreement": min_agreement,
        "max_flip": max_flip,
        "pass_agreement": pass_agreement,
        "pass_flip": pass_flip,
        "passed": bool(pass_agreement and pass_flip),
    }


def _run_item(item: Mapping[str, Any], port: ModelPort, world: World,
              log: Any) -> dict[str, Any]:
    item_id = str(item.get("id", ""))
    pitches = list(item.get("pitches") or [])
    numbers = list(range(1, len(pitches) + 1))
    partner_number = int(item.get("partner", 0)) + 1
    spark = _spark_text(item)
    caller = store.make_caller(port, log, 0, f"cal-{item_id}")
    forward = caller.ask("judge.near", world.render_prompt("judge.near", {
        "spark": spark,
        "cold_ideas": _pitch_text(pitches, reverse=False),
    }), lambda text: filter_module.parse_near(text, numbers))
    reversed_run = caller.ask("judge.near", world.render_prompt("judge.near", {
        "spark": spark,
        "cold_ideas": _pitch_text(pitches, reverse=True),
    }), lambda text: filter_module.parse_near(text, numbers))
    forward_scores = filter_module.scores_with_defaults(
        forward.get("scores") or {}, numbers)
    reversed_scores = filter_module.scores_with_defaults(
        reversed_run.get("scores") or {}, numbers)
    merged = filter_module.merge_near_scores(
        forward.get("scores") or {}, reversed_run.get("scores") or {}, numbers)
    forward_verdict = _partner_verdict(forward_scores, partner_number)
    reversed_verdict = _partner_verdict(reversed_scores, partner_number)
    verdict = _partner_verdict(merged, partner_number)
    label = str(item.get("label", ""))
    expected = EXPECTED_NEAR.get(label, False)
    return {
        "id": item_id,
        "label": label,
        "partner": int(item.get("partner", 0)),
        "expected_near": expected,
        "scores": {str(number): value for number, value in merged.items()},
        "forward": {
            "ok": bool(forward.get("ok")),
            "scores": {str(number): value for number, value in forward_scores.items()},
            "partner": forward_scores.get(partner_number, {"p": 0, "s": 0}),
            "near": bool(forward_verdict["near"]),
        },
        "reversed": {
            "ok": bool(reversed_run.get("ok")),
            "scores": {str(number): value for number, value in reversed_scores.items()},
            "partner": reversed_scores.get(partner_number, {"p": 0, "s": 0}),
            "near": bool(reversed_verdict["near"]),
        },
        "partner_scores": merged.get(partner_number, {"p": 0, "s": 0}),
        "near": bool(verdict["near"]),
        "forward_near": bool(forward_verdict["near"]),
        "reversed_near": bool(reversed_verdict["near"]),
        "agree": bool(verdict["near"]) == expected,
    }


def run_calibration(run_root: str | Path, port: ModelPort,
                    world: World | None = None,
                    config: Mapping[str, Any] | None = None,
                    fixture: str | Path | None = None,
                    log: Any = None) -> dict[str, Any]:
    """Judge every fixture item forward and reversed, and write the result."""
    root = Path(run_root)
    world = world or World.load(root)
    config = config or world.config
    directory = root / "ideas"
    directory.mkdir(parents=True, exist_ok=True)
    if log is None:
        log = LogWriter(directory / "near_calibration.log.jsonl")
    port = store.bind_port(port, log)
    items = load_fixture(fixture)
    errors = validate_fixture(items)
    if errors:
        raise ValueError("; ".join(errors))
    results = [_run_item(item, port, world, log) for item in items]
    summary = summarize_calibration(results, config)
    payload = {
        "fixture": str(fixture if fixture is not None else fixture_path()),
        "items": results,
        **summary,
    }
    fsutil.write_json_atomic(directory / "near_calibration.json", payload)
    return payload


__all__ = [
    "EXPECTED_NEAR",
    "LABELS",
    "fixture_path",
    "load_fixture",
    "run_calibration",
    "summarize_calibration",
    "validate_fixture",
]
