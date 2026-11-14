"""Extract the hand-written world data (B4a, choices 1 and 2).

The two design files are the source of truth.  ``build-src`` fills the
``cards-people.md`` defaults into its 38 cards, writes the six ``OtherFile``
records of ``people.md`` section 3, and writes both datasets with LF endings.
It is deterministic: a second run gives the same bytes.

The only hand-authored addition is Teresa's agenda ``moves`` row, whose shape
is fixed by people.md section 3.6: Damian's 11:00 lesson moves to 15:00 on
26 November.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
CARDS_MD = REPO / "design" / "cards-people.md"
PEOPLE_MD = REPO / "design" / "people.md"
OUT_CARDS = REPO / "world_src" / "cards_people.jsonl"
OUT_PEOPLE = REPO / "world_src" / "people"

_FENCE_RE = re.compile(r"```json\n(.*?)\n```", re.DOTALL)


def _fenced_json(text: str) -> list[Any]:
    values: list[Any] = []
    for match in _FENCE_RE.finditer(text):
        values.append(json.loads(match.group(1)))
    return values


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode("utf-8")


def _pretty_bytes(value: Any) -> bytes:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)
    return (text + "\n").encode("utf-8")


def cards_from_design(text: str | None = None) -> list[dict[str, Any]]:
    """The 38 cards in file order, with the header defaults filled in."""
    text = CARDS_MD.read_text(encoding="utf-8") if text is None else text
    values = _fenced_json(text)
    defaults: dict[str, Any] = {}
    cards: list[dict[str, Any]] = []
    for value in values:
        if isinstance(value, dict) and "scale" in value and "window" in value:
            defaults = value
        elif isinstance(value, list):
            cards.extend(item for item in value if isinstance(item, dict))
    if not defaults:
        raise ValueError("cards-people.md: no defaults block")
    merged: list[dict[str, Any]] = []
    for card in cards:
        record = copy.deepcopy(defaults)
        record.update(copy.deepcopy(card))
        record.setdefault("tags", [])
        merged.append(record)
    if len(merged) != 38:
        raise ValueError(f"cards-people.md: expected 38 cards, found {len(merged)}")
    return merged


def cards_bytes(text: str | None = None) -> bytes:
    return b"".join(_json_bytes(card) for card in cards_from_design(text))


def _people_section(text: str) -> str:
    start = text.index("## 3. The six files")
    end = text.index("## 4. Secret timing")
    return text[start:end]


def people_from_design(text: str | None = None) -> dict[str, dict[str, Any]]:
    """The six OtherFile records, keyed by id, with Teresa's moves row."""
    text = PEOPLE_MD.read_text(encoding="utf-8") if text is None else text
    people: dict[str, dict[str, Any]] = {}
    for value in _fenced_json(_people_section(text)):
        if not isinstance(value, dict) or "id" not in value:
            continue
        person = copy.deepcopy(value)
        people[person["id"]] = person
    if len(people) != 6:
        raise ValueError(f"people.md section 3: expected 6 files, found {len(people)}")
    teresa = people.get("teresa")
    if teresa is not None:
        for item in teresa.get("agenda", []):
            if item.get("date") == "2026-11-26":
                item["moves"] = [{
                    "pupil_id": "damian",
                    "from_time": "11:00",
                    "to_time": "15:00",
                }]
    return people


def people_bytes(people: dict[str, dict[str, Any]] | None = None) -> dict[str, bytes]:
    people = people_from_design() if people is None else people
    return {person_id: _pretty_bytes(person)
            for person_id, person in sorted(people.items())}


def write_all() -> tuple[int, int]:
    cards = cards_from_design()
    people = people_from_design()
    OUT_CARDS.parent.mkdir(parents=True, exist_ok=True)
    OUT_CARDS.write_bytes(b"".join(_json_bytes(card) for card in cards))
    OUT_PEOPLE.mkdir(parents=True, exist_ok=True)
    for person_id, payload in people_bytes(people).items():
        (OUT_PEOPLE / f"{person_id}.json").write_bytes(payload)
    return len(cards), len(people)


def add_arguments(parser: Any) -> None:
    parser.add_argument("--write", action="store_true",
                        help="accepted for symmetry; build-src always writes")


def command(args: Any) -> int:
    cards, people = write_all()
    print(f"build-src: wrote {cards} cards and {people} people files")
    return 0


__all__ = [
    "add_arguments",
    "cards_bytes",
    "cards_from_design",
    "command",
    "people_bytes",
    "people_from_design",
    "write_all",
]
