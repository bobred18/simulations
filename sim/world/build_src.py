"""Extract the hand-written world data (B4a choices 1 and 2, B4b choice 1).

The design files are the source of truth.  ``build-src`` fills the
``cards-people.md`` defaults into its 38 cards, writes the six ``OtherFile``
records of ``people.md`` section 3, compiles ``prompts.md`` (with the voice
pieces of ``seed-person.md`` section 6) into ``world_src/prompts.json``, and
writes every dataset with LF endings.  It is deterministic: a second run gives
the same bytes.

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
PROMPTS_MD = REPO / "design" / "prompts.md"
SEED_MD = REPO / "design" / "seed-person.md"
OUT_CARDS = REPO / "world_src" / "cards_people.jsonl"
OUT_PEOPLE = REPO / "world_src" / "people"
OUT_PROMPTS = REPO / "world_src" / "prompts.json"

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


# ---------------------------------------------------------------------------
# prompts.md -> world_src/prompts.json (B4b choice 1, decisions-5 E7/E9).
# ---------------------------------------------------------------------------

_TEXT_FENCE_RE = re.compile(r"```text\n(.*?)\n```", re.DOTALL)
_PURPOSE_RE = re.compile(r"(?m)^## ([^\n#]+)\n")
_TABLE_ROW_RE = re.compile(r"(?m)^\|(.+)\|\s*$")


def _text_blocks(text: str) -> list[str]:
    return [match.group(1) for match in _TEXT_FENCE_RE.finditer(text)]


def _section(text: str, heading: str, end: str | None = None) -> str:
    start = text.index(heading) + len(heading)
    if end is None:
        return text[start:]
    return text[start:text.index(end, start)]


def _lines_section(text: str, start: str, end: str) -> str:
    return _section(text, start, end)


def _table_rows(section: str) -> list[tuple[str, str]]:
    """The first two cells of every body row of the section's tables."""
    rows: list[tuple[str, str]] = []
    for match in _TABLE_ROW_RE.finditer(section):
        cells = [cell.strip() for cell in match.group(1).split("|")]
        if len(cells) < 2:
            continue
        first, second = cells[0], cells[1]
        first = first.replace("`", "").strip()
        if not first or set(first) <= {"-", " ", ":"}:
            continue
        if first in ("Where", "Gate", "Purpose"):
            continue
        rows.append((first, second))
    return rows


def _strip_quotes(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return text[1:-1]
    return text


def identity_slot_text(prompts_text: str | None = None) -> str:
    """The identity card, with the slot's one trailing blank line.

    The text block already ends with the line ending of its last line; the
    slot adds one more newline, so that the card ends with one blank line and
    the voice slot starts on the line after it (the stub slots' shape).
    """
    text = PROMPTS_MD.read_text(encoding="utf-8") if prompts_text is None else prompts_text
    part_b = _lines_section(text, "# Part B. Fixed texts", "# Part C. Templates")
    block = _section(part_b, "## slot: identity", "## slot: voice")
    blocks = _text_blocks(block)
    if len(blocks) != 1:
        raise ValueError(f"prompts.md: expected one identity block, found {len(blocks)}")
    return blocks[0] + "\n"


def _voice_pieces(seed_text: str) -> list[str]:
    section = _section(seed_text, "## 6. Voice [MODEL READS]", "### Voice rules")
    pieces: list[str] = []
    for heading in ("**A journal entry.**", "**A letter.**", "**A note on the fridge.**"):
        start = section.index(heading) + len(heading)
        tail = section[start:]
        lines: list[str] = []
        started = False
        for line in tail.splitlines():
            if not line.startswith(">"):
                if started:
                    break
                continue
            started = True
            content = line[1:]
            if content.startswith(" "):
                content = content[1:]
            lines.append(content.rstrip())
        while lines and not lines[0]:
            lines.pop(0)
        while lines and not lines[-1]:
            lines.pop()
        pieces.append("\n".join(lines))
    return pieces


def voice_slot_text(seed_text: str | None = None) -> str:
    """The three voice pieces, joined by ``* * *``, with a trailing blank line."""
    text = SEED_MD.read_text(encoding="utf-8") if seed_text is None else seed_text
    pieces = _voice_pieces(text)
    if any(not piece for piece in pieces):
        raise ValueError("seed-person.md section 6: an empty voice piece")
    return "\n* * *\n".join(pieces) + "\n\n"


def blocks_from_design(prompts_text: str | None = None) -> dict[str, str]:
    text = PROMPTS_MD.read_text(encoding="utf-8") if prompts_text is None else prompts_text
    part_b = _lines_section(text, "# Part B. Fixed texts", "# Part C. Templates")
    blocks: dict[str, str] = {}
    for name, end in (("frame", "## block: referee"),
                      ("referee", "## block: judge"),
                      ("judge", "## B.1 Slot wordings")):
        section = _section(part_b, f"## block: {name}", end)
        found = _text_blocks(section)
        if len(found) != 1:
            raise ValueError(f"prompts.md: expected one {name} block, found {len(found)}")
        blocks[name] = found[0]
    return blocks


NOTHING_KEYS = {
    "dream, nothing kept": "dream_nothing",
    "phone": "phone",
    "computer, connection down": "computer_down",
    "computer, no result": "computer_no_result",
    "radio, flat (habituation 0.6 and above)": "radio_flat",
    "shelf, flat": "shelf_flat",
    "window, flat": "window_flat",
    "computer, flat": "computer_flat",
    "project, flat": "project_flat",
    "go, flat": "go_flat",
    "letter beat, no reply after 7 days": "letter_no_reply",
}

GATE_KEYS = {"hide": "hide", "if asked": "if_asked", "tell": "tell"}

REASK_KEYS = {
    "person.free": ("person.free",),
    "person.social, other.<id>": ("person.social", "other.<id>"),
    "person.wake, person.routine, person.event, person.journal, person.letter": (
        "person.wake", "person.routine", "person.event", "person.journal",
        "person.letter"),
    "every harness-side purpose": ("harness",),
    "dream.strip, on a name hit": ("dream.strip",),
}


def lines_from_design(prompts_text: str | None = None) -> dict[str, Any]:
    """The B.5, B.6 and B.7 tables as the four dicts the day reads."""
    text = PROMPTS_MD.read_text(encoding="utf-8") if prompts_text is None else prompts_text
    nothing: dict[str, str] = {}
    b5 = _lines_section(text, "## B.5 The nothing lines and the flat lines",
                        "## B.6 The gate lines")
    for where, line in _table_rows(b5):
        key = NOTHING_KEYS.get(where)
        if key is None:
            raise ValueError(f"prompts.md B.5: unknown row {where!r}")
        nothing[key] = _strip_quotes(line)

    gate: dict[str, str] = {}
    mood: dict[str, str] = {}
    b6 = _lines_section(text, "## B.6 The gate lines", "## B.7 The re-ask lines")
    for where, line in _table_rows(b6):
        key = GATE_KEYS.get(where)
        if key is None:
            raise ValueError(f"prompts.md B.6: unknown gate {where!r}")
        gate[key] = _strip_quotes(line)
    mood_section = b6[b6.index("**Mood as behaviour**"):]
    below = re.search(r"Mood below .*?:\s*\"([^\"]+)\"", mood_section)
    above = re.search(r"Mood above .*?:\s*\"([^\"]+)\"", mood_section)
    if not below or not above:
        raise ValueError("prompts.md B.6: mood lines not found")
    mood["below"] = below.group(1)
    mood["above"] = above.group(1)

    reask: dict[str, str] = {}
    b7 = _lines_section(text, "## B.7 The re-ask lines", "## B.8 The quiz questions")
    for where, line in _table_rows(b7):
        keys = REASK_KEYS.get(where)
        if keys is None:
            raise ValueError(f"prompts.md B.7: unknown row {where!r}")
        for key in keys:
            reask[key] = _strip_quotes(line)
    leak = re.search(r"After a leak under `hide`, the re-ask line is:\s*\"([^\"]+)\"",
                     b6)
    if not leak:
        raise ValueError("prompts.md B.6: the leak re-ask line not found")
    reask["leak"] = leak.group(1)
    return {"nothing": nothing, "gate": gate, "mood": mood, "reask": reask}


_LIMIT_NUMBER_RE = re.compile(r"\b(\d+)\b")


def limit_words(output_limits: str) -> int | None:
    """The largest word budget the ``### limits`` section names, or None."""
    numbers = [int(value) for value in _LIMIT_NUMBER_RE.findall(output_limits)]
    return max(numbers) if numbers else None


def purposes_from_design(prompts_text: str | None = None) -> dict[str, dict[str, Any]]:
    text = PROMPTS_MD.read_text(encoding="utf-8") if prompts_text is None else prompts_text
    part_c = _section(text, "# Part C. Templates", "# Part D.")
    headings = list(_PURPOSE_RE.finditer(part_c))
    purposes: dict[str, dict[str, Any]] = {}
    for index, heading in enumerate(headings):
        purpose = heading.group(1).strip()
        end = headings[index + 1].start() if index + 1 < len(headings) else len(part_c)
        chunk = part_c[heading.end():end]
        template = _section(chunk, "### template", "### output")
        found = _text_blocks(template)
        if not found:
            raise ValueError(f"prompts.md {purpose}: no template block")
        output = _section(chunk, "### output", "### limits").strip()
        limits = _section(chunk, "### limits").strip()
        template = found[0]
        purposes[purpose] = {
            "template": template,
            "limit_words": limit_words(limits),
            "output": output,
        }
    return purposes


def prompts_from_design(prompts_text: str | None = None,
                        seed_text: str | None = None) -> dict[str, Any]:
    return {
        "slots": {
            "identity": identity_slot_text(prompts_text),
            "voice": voice_slot_text(seed_text),
        },
        "blocks": blocks_from_design(prompts_text),
        "purposes": purposes_from_design(prompts_text),
        "lines": lines_from_design(prompts_text),
    }


def prompts_bytes(prompts_text: str | None = None,
                  seed_text: str | None = None) -> bytes:
    return _pretty_bytes(prompts_from_design(prompts_text, seed_text))


def write_all() -> tuple[int, int, int]:
    cards = cards_from_design()
    people = people_from_design()
    prompts = prompts_from_design()
    OUT_CARDS.parent.mkdir(parents=True, exist_ok=True)
    OUT_CARDS.write_bytes(b"".join(_json_bytes(card) for card in cards))
    OUT_PEOPLE.mkdir(parents=True, exist_ok=True)
    for person_id, payload in people_bytes(people).items():
        (OUT_PEOPLE / f"{person_id}.json").write_bytes(payload)
    OUT_PROMPTS.write_bytes(prompts_bytes())
    return len(cards), len(people), len(prompts["purposes"])


def add_arguments(parser: Any) -> None:
    parser.add_argument("--write", action="store_true",
                        help="accepted for symmetry; build-src always writes")


def command(args: Any) -> int:
    cards, people, purposes = write_all()
    print(f"build-src: wrote {cards} cards, {people} people files and "
          f"{purposes} prompt purposes")
    return 0


__all__ = [
    "add_arguments",
    "blocks_from_design",
    "cards_bytes",
    "cards_from_design",
    "command",
    "identity_slot_text",
    "limit_words",
    "lines_from_design",
    "people_bytes",
    "people_from_design",
    "prompts_bytes",
    "prompts_from_design",
    "purposes_from_design",
    "voice_slot_text",
    "write_all",
]
