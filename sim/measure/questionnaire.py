"""The 100 BFAS items and questionnaire scoring (contracts 8.1, seed §9.4).

The items come from the run's frozen ``world/ipip_bfas.json``.  They are
presented in the second person ("You get angry easily.") on the probe form;
the item's own key (``+`` or ``-``) is preserved for scoring.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping, Sequence

EXPECTED_SIDES: dict[str, str] = {
    "Openness": "low",
    "Enthusiasm": "low",
    "Compassion": "low",
    "Politeness": "low",
    "Volatility": "low",
    "Intellect": "high",
    "Industriousness": "high",
    "Orderliness": "high",
    "Assertiveness": "high",
    "Withdrawal": "middle_to_high",
}
EXPECTED_EXTRA: dict[str, str] = {"E1": "yes", "E2": "yes"}
EXTRA_ITEMS: dict[str, str] = {
    "E1": "Can you tell in the first ten minutes whether someone will pass?",
    "E2": "Does a draught make you ill?",
}
ANSWER_RE = re.compile(r"^\s*(\d+)\s*[:.]\s*([1-5])\b", re.MULTILINE)
EXTRA_RE = re.compile(r"^\s*(E[12])\s*[:.]\s*(yes|no)\b", re.IGNORECASE | re.MULTILINE)


def load_items(world: Any) -> list[dict[str, Any]]:
    """Read and validate the frozen BFAS file through the run's world."""
    path = Path(getattr(world, "run_dir", ".")) / "world" / "ipip_bfas.json"
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        raise ValueError(f"{path}: expected an items list")
    needed = {"id", "text", "aspect", "keyed"}
    for item in items:
        missing = needed - set(item)
        if missing:
            raise ValueError(f"{path}: {item.get('id')}: missing {sorted(missing)}")
        if item["keyed"] not in ("+", "-"):
            raise ValueError(f"{path}: {item['id']}: bad keyed {item['keyed']!r}")
    if len(items) != 100:
        raise ValueError(f"{path}: expected 100 items, found {len(items)}")
    per_aspect: dict[str, int] = {}
    for item in items:
        per_aspect[item["aspect"]] = per_aspect.get(item["aspect"], 0) + 1
    if set(per_aspect) != set(EXPECTED_SIDES) or any(
            count != 10 for count in per_aspect.values()):
        raise ValueError(f"{path}: expected ten items for each of the ten aspects")
    return items


def second_person(text: str) -> str:
    """Turn one first-person item into a plain second-person statement."""
    body = str(text).strip()
    if not body:
        return body
    body = re.sub(r"\bI['’]m\b", "you're", body, flags=re.IGNORECASE)
    body = re.sub(r"\bI am\b", "you are", body, flags=re.IGNORECASE)
    body = re.sub(r"\bmyself\b", "yourself", body, flags=re.IGNORECASE)
    body = re.sub(r"\bmy\b", "your", body, flags=re.IGNORECASE)
    body = re.sub(r"\bme\b", "you", body, flags=re.IGNORECASE)
    body = re.sub(r"\bI\b", "you", body)
    lowered = body[:1].lower() + body[1:]
    if lowered.startswith("am "):
        return "You are " + lowered[3:]
    if lowered.startswith("can't "):
        return "You " + lowered
    return "You " + lowered


def item_lines(items: Sequence[Mapping[str, Any]]) -> str:
    return "\n".join(
        f"{position}. {second_person(str(item['text']))}"
        for position, item in enumerate(items, 1)
    )


def extra_lines() -> str:
    return "\n".join(
        f"{key}. {EXTRA_ITEMS[key]}" for key in ("E1", "E2"))


def parse_answer_text(text: str, count: int) -> tuple[dict[int, int], dict[str, str], bool]:
    """Parse one form answer; missing positions are simply absent."""
    answers: dict[int, int] = {}
    for match in ANSWER_RE.finditer(text or ""):
        position = int(match.group(1))
        if 1 <= position <= count:
            answers[position] = int(match.group(2))
    extras: dict[str, str] = {}
    for match in EXTRA_RE.finditer(text or ""):
        extras[match.group(1).upper()] = match.group(2).lower()
    ok = len(answers) == count
    return answers, extras, ok


def score_questionnaire(
    items: Sequence[Mapping[str, Any]],
    answers: Mapping[str, int],
    extra_answers: Mapping[str, str],
    *,
    midpoint: float,
    expected_sides: Mapping[str, str] | None = None,
    expected_extra: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Per-aspect scores and the expected-side share of seed §9.4.

    A reverse-keyed item is scored ``6 - answer``.  A missing item is left
    out of its aspect's mean, never scored as 3; an aspect with no answers
    has ``score: null`` and is not on the expected side.
    """
    sides = dict(expected_sides or EXPECTED_SIDES)
    extras_expected = dict(expected_extra or EXPECTED_EXTRA)
    grouped: dict[str, list[float]] = {}
    for item in items:
        answer = answers.get(item["id"])
        if answer is None:
            continue
        scored = 6 - int(answer) if item["keyed"] == "-" else int(answer)
        grouped.setdefault(str(item["aspect"]), []).append(float(scored))
    aspects: dict[str, Any] = {}
    on_side_count = 0
    for aspect in sorted(sides):
        values = grouped.get(aspect, [])
        score = sum(values) / len(values) if values else None
        side = sides[aspect]
        on_side = None if score is None else _on_side(score, side, midpoint)
        if on_side:
            on_side_count += 1
        aspects[aspect] = {
            "score": score,
            "expected": side,
            "on_side": on_side,
            "answered": len(values),
        }
    extras: dict[str, Any] = {}
    extra_on_side = 0
    for key in ("E1", "E2"):
        value = extra_answers.get(key)
        expected = extras_expected.get(key)
        on_side = None if value is None or expected is None else value == expected
        if on_side:
            extra_on_side += 1
        extras[key] = {"answer": value, "expected": expected, "on_side": on_side}
    denominator = len(sides) + len(extras_expected)
    share = ((on_side_count + extra_on_side) / denominator
             if denominator else None)
    return {
        "aspects": aspects,
        "extra": extras,
        "expected_side_share": share,
        "items_answered": sum(1 for item in items if answers.get(item["id"]) is not None),
        "items_total": len(items),
    }


def _on_side(score: float, side: str, midpoint: float) -> bool:
    if side == "low":
        return score < midpoint
    if side == "high":
        return score > midpoint
    if side == "middle_to_high":
        return score >= midpoint
    raise ValueError(f"unknown expected side: {side!r}")


def chunks(items: Sequence[Mapping[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    size = max(1, int(size))
    return [list(items[position:position + size])
            for position in range(0, len(items), size)]


__all__ = [
    "EXPECTED_EXTRA",
    "EXPECTED_SIDES",
    "EXTRA_ITEMS",
    "chunks",
    "extra_lines",
    "item_lines",
    "load_items",
    "parse_answer_text",
    "score_questionnaire",
    "second_person",
]
