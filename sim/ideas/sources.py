"""Reading the life for the harvester: week texts, fragments and stimuli.

Everything here is data: the fork's day logs, day plans and snapshots, the
run's web cache and its town-fact store.  No model is called and no web module
is imported.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.core import log as log_module
from sim.core import run

TEXT_KIND_ORDER = {
    "wake": 0,
    "free": 1,
    "letter": 2,
    "journal": 3,
    "dream": 4,
}

BEAT_ORDER = {
    "wake": 0,
    "routine": 1,
    "event": 2,
    "social": 3,
    "free": 4,
    "letter": 5,
    "journal": 6,
    "night": 7,
}

KIND_LABEL = {
    "wake": "morning notes",
    "free": "free time",
    "letter": "letter",
    "journal": "journal",
    "dream": "dream",
}

CALL_ID_RE = re.compile(r"^([^/]+)/(\d+)/([^/]+)/(\d+)/(\d+)$")

# ---------------------------------------------------------------------------
# Small passage helper, copied so this package imports no room module.
# ---------------------------------------------------------------------------

STOP_WORDS = frozenset(
    {
        "a", "about", "after", "again", "all", "also", "am", "an", "and",
        "any", "are", "as", "at", "be", "because", "been", "before", "being",
        "but", "by", "can", "could", "did", "do", "does", "for", "from",
        "had", "has", "have", "he", "her", "here", "him", "his", "how", "i",
        "if", "in", "into", "is", "it", "its", "just", "me", "more", "most",
        "my", "no", "not", "of", "on", "or", "our", "out", "over", "she",
        "so", "some", "than", "that", "the", "their", "them", "then",
        "there", "these", "they", "this", "those", "through", "to", "too",
        "under", "up", "us", "very", "was", "we", "were", "what", "when",
        "where", "which", "who", "why", "will", "with", "would", "you",
        "your",
    }
)
TOKEN_RE = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*", re.UNICODE)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.?!])\s+")
SENTENCE_END_RE = re.compile(r"[.?!][\"')\]]*$")
PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")
WHITESPACE_RE = re.compile(r"\s+")


def content_words(text: str) -> list[str]:
    words: list[str] = []
    for match in TOKEN_RE.findall(str(text).lower()):
        word = match.replace("\u2019", "'")
        if word.endswith("'s"):
            word = word[:-2]
        if word and word not in STOP_WORDS:
            words.append(word)
    return words


def _clean(value: str) -> str:
    return WHITESPACE_RE.sub(" ", value.replace("\u00a0", " ")).strip()


def _split_long(paragraph: str, target: int) -> list[str]:
    if len(paragraph.split()) <= 1.5 * target:
        return [paragraph]
    sentences = [piece.strip() for piece in SENTENCE_SPLIT_RE.split(paragraph)]
    sentences = [piece for piece in sentences if piece]
    if len(sentences) <= 1:
        return [paragraph]
    pieces: list[str] = []
    current: list[str] = []
    current_count = 0
    for sentence in sentences:
        count = len(sentence.split())
        if current and current_count + count > target:
            pieces.append(" ".join(current))
            current = []
            current_count = 0
        current.append(sentence)
        current_count += count
    if current:
        pieces.append(" ".join(current))
    return pieces


def passages(text: str, target: int = 250) -> list[str]:
    target = max(1, int(target))
    if not text or not text.strip():
        return []
    paragraphs = [
        _clean(piece)
        for piece in PARAGRAPH_SPLIT_RE.split(
            text.replace("\r\n", "\n").replace("\r", "\n"))
    ]
    paragraphs = [piece for piece in paragraphs if piece]
    pieces: list[str] = []
    for paragraph in paragraphs:
        pieces.extend(_split_long(paragraph, target))
    result: list[str] = []
    current: list[str] = []
    current_count = 0
    for piece in pieces:
        count = len(piece.split())
        over = current_count + count > target
        short = current_count < 0.6 * target and current_count + count <= 1.5 * target
        if current and over and not short:
            result.append(" ".join(current))
            current = []
            current_count = 0
        current.append(piece)
        current_count += count
    if current:
        result.append(" ".join(current))
    return result


def _cut_to_words(passage: str, max_words: int) -> str:
    words = passage.split()
    if len(words) <= max_words:
        return passage
    lower_bound = max(0, max_words - 40)
    cut = max_words
    for index in range(max_words - 1, lower_bound - 1, -1):
        if SENTENCE_END_RE.search(words[index]):
            cut = index + 1
            break
    return " ".join(words[:cut])


def best_passage(text: str, query: str, max_words: int = 400) -> str:
    if max_words <= 0:
        return ""
    candidates = passages(text, target=250)
    if not candidates:
        return ""
    query_words = set(content_words(query))
    best_index = 0
    best_score = -1
    for index, candidate in enumerate(candidates):
        score = len(query_words & set(content_words(candidate)))
        if score > best_score:
            best_index = index
            best_score = score
    return _cut_to_words(candidates[best_index], int(max_words))


# ---------------------------------------------------------------------------
# Habituation level, read from the logged state ops.
# ---------------------------------------------------------------------------

def _content_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for word in content_words(text):
        counts[word] = counts.get(word, 0) + 1
    return counts


def _cosine(first: Mapping[str, int], second: Mapping[str, int]) -> float:
    if not first or not second:
        return 0.0
    dot = sum(count * second.get(word, 0) for word, count in first.items())
    if not dot:
        return 0.0
    norm_first = math.sqrt(sum(count * count for count in first.values()))
    norm_second = math.sqrt(sum(count * count for count in second.values()))
    if not norm_first or not norm_second:
        return 0.0
    return max(0.0, min(1.0, abs(dot) / (norm_first * norm_second)))


def _sim_hab(text: str, recent: Sequence[Mapping[str, Any]]) -> float:
    counts = _content_counts(text)
    best = 0.0
    for entry in list(recent)[-5:]:
        stored = entry.get("counts") if isinstance(entry, Mapping) else None
        if isinstance(stored, Mapping):
            best = max(best, _cosine(counts, stored))
    return best


def _things_after(things: Mapping[str, Any] | None,
                  action: str | None) -> dict[str, int]:
    things = things if isinstance(things, Mapping) else {}
    names = ("radio", "shelf", "window", "tv", "computer")
    if action in names:
        return {
            name: (int(things.get(name, 0)) + 1 if name == action else 0)
            for name in names
        }
    return {name: 0 for name in names}


def _level_for(h: float, streak: int, config: Mapping[str, Any] | None) -> str:
    room = (config or {}).get("room") or {}
    full_below = float(room.get("habituation_full_below", 0.35))
    flat_at = float(room.get("habituation_flat_at", 0.6))
    effective = max(float(h), full_below) if int(streak) >= 3 else float(h)
    if effective < full_below:
        return "full"
    if effective < flat_at:
        return "half"
    return "flat"


# ---------------------------------------------------------------------------
# Files and plans.
# ---------------------------------------------------------------------------

def _read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_plan(run_root: str | Path, fork: str, day: int) -> dict[str, Any] | None:
    path = run.day_plan_path(run.fork_dir(run_root, fork), int(day))
    if not path.is_file():
        return None
    data = _read_json(path)
    return data if isinstance(data, dict) else None


def load_log(run_root: str | Path, fork: str, day: int) -> list[dict[str, Any]]:
    path = run.day_log_path(run.fork_dir(run_root, fork), int(day))
    if not path.is_file():
        return []
    return log_module.read_log(path)


def available_days(run_root: str | Path, fork: str) -> list[int]:
    directory = run.fork_dir(run_root, fork)
    days: list[int] = []
    if not directory.is_dir():
        return days
    for path in directory.glob("day-*.state.json"):
        stem = path.name[len("day-"):-len(".state.json")]
        try:
            days.append(int(stem))
        except ValueError:
            continue
    return sorted(days)


def latest_state(run_root: str | Path, fork: str,
                 last_day: int | None = None) -> dict[str, Any] | None:
    days = available_days(run_root, fork)
    if last_day is not None:
        days = [day for day in days if day <= int(last_day)]
    if not days:
        return None
    return run.read_snapshot(run.fork_dir(run_root, fork), days[-1])


def _call_position(ref: Any) -> tuple[str, int] | None:
    match = CALL_ID_RE.match(str(ref or ""))
    if not match:
        return None
    try:
        return match.group(3), int(match.group(4))
    except ValueError:
        return None


def _position(beat: str, step: int) -> tuple[int, int]:
    return BEAT_ORDER.get(str(beat), 99), int(step)


def _up_to(beat: str, step: int, through: tuple[str, int] | None) -> bool:
    if through is None:
        return True
    return _position(beat, step) <= _position(through[0], through[1])


# ---------------------------------------------------------------------------
# Week texts.
# ---------------------------------------------------------------------------

def week_texts(run_root: str | Path, fork: str, first_day: int, last_day: int,
               world: Any) -> list[dict[str, Any]]:
    """The week's wake notes, free-time outputs, letters, journals and dreams."""
    rows: list[dict[str, Any]] = []
    state = latest_state(run_root, fork, last_day)
    letters = list((state or {}).get("letters") or [])
    for day in range(int(first_day), int(last_day) + 1):
        entries = load_log(run_root, fork, day)
        dream_ref = ""
        for entry in entries:
            payload = entry.get("payload") or {}
            if entry.get("kind") == "model_call" and \
                    payload.get("purpose") == "dream.recombine":
                dream_ref = str(payload.get("call_id", ""))
            if entry.get("kind") == "beat_output" and \
                    payload.get("purpose") == "person.wake":
                notes = str(payload.get("notes") or "").strip()
                if notes:
                    rows.append({
                        "id": f"w{day:02d}", "day": day, "kind": "wake",
                        "ref": str(payload.get("call_id", "")),
                        "beat": "wake", "step": 0, "text": notes,
                    })
            if entry.get("kind") == "beat_output" and \
                    payload.get("purpose") == "person.free":
                prose = str(payload.get("prose") or "").strip()
                if prose:
                    step = int(entry.get("step", 0))
                    rows.append({
                        "id": f"f{day:02d}.{step}", "day": day, "kind": "free",
                        "ref": str(payload.get("call_id", "")),
                        "beat": "free", "step": step, "text": prose,
                    })
            if entry.get("kind") == "beat_output" and \
                    payload.get("purpose") == "person.letter":
                reply = str(payload.get("reply") or "").strip()
                if reply:
                    letter_id = ""
                    for record in letters:
                        if int(record.get("reply_day") or -1) == day and \
                                str(record.get("reply_text") or "").strip() == reply:
                            letter_id = str(record.get("id", ""))
                            break
                    rows.append({
                        "id": f"l{day:02d}", "day": day, "kind": "letter",
                        "ref": str(payload.get("call_id", "")),
                        "beat": "letter", "step": 0, "text": reply,
                        "letter": letter_id,
                    })
            if entry.get("kind") == "beat_output" and \
                    payload.get("purpose") == "person.journal":
                text = str(payload.get("text") or "").strip()
                if text:
                    rows.append({
                        "id": f"j{day:02d}", "day": day, "kind": "journal",
                        "ref": str(payload.get("call_id", "")),
                        "beat": "journal", "step": 0, "text": text,
                    })
        for entry in entries:
            payload = entry.get("payload") or {}
            if entry.get("kind") == "note" and payload.get("what") == "dream":
                full = str(payload.get("full") or "").strip()
                if full:
                    rows.append({
                        "id": f"d{day:02d}", "day": day, "kind": "dream",
                        "ref": dream_ref,
                        "beat": "night", "step": 0, "text": full,
                    })
    rows.sort(key=lambda row: (int(row["day"]), TEXT_KIND_ORDER.get(
        str(row["kind"]), 9), int(row.get("step", 0)), str(row["id"])))
    return rows


def texts_by_id(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(row["id"]): dict(row) for row in rows}


def format_week_texts(rows: Sequence[Mapping[str, Any]]) -> str:
    parts: list[str] = []
    for row in rows:
        label = KIND_LABEL.get(str(row.get("kind")), str(row.get("kind", "")))
        if row.get("kind") == "free":
            label = f"{label} {row.get('step', 0)}"
        parts.append(
            f"[{row['id']}] day {row['day']}, {label}:\n{row['text']}"
        )
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Stimuli.
# ---------------------------------------------------------------------------

def _add_stimulus(items: list[tuple[str, str, int]], seen: set[str],
                  stimulus_id: Any, beat: str, step: int) -> None:
    if not isinstance(stimulus_id, str) or not stimulus_id:
        return
    if stimulus_id in seen:
        return
    seen.add(stimulus_id)
    items.append((stimulus_id, str(beat), int(step)))


def _radio_item(world: Any, u: float) -> Mapping[str, Any] | None:
    ordered = sorted(
        getattr(world, "radio", []) or [],
        key=lambda item: str(item.get("id", "")))
    if not ordered:
        return None
    index = min(int(float(u) * len(ordered)), len(ordered) - 1)
    return ordered[index]


def _shelf_item(world: Any, kind: str, u: float) -> Mapping[str, Any] | None:
    ordered = sorted(
        (item for item in (getattr(world, "shelf", []) or [])
         if str(item.get("kind", "")) == kind),
        key=lambda item: str(item.get("id", "")))
    if not ordered:
        return None
    index = min(int(float(u) * len(ordered)), len(ordered) - 1)
    return ordered[index]


def _shelf_weights(state: Mapping[str, Any]) -> dict[str, float]:
    dials = (state.get("person") or {}).get("dials") or {}
    openness = float(dials.get("openness", 0)) / 100.0
    intellect = float(dials.get("intellect", 0)) / 100.0
    art_nature = 0.05 + 0.4 * openness
    idea_dense = 0.1 + 0.6 * intellect
    weights: dict[str, float] = {}
    for kind in ("art", "nature"):
        weights[kind] = art_nature / 2.0
    for kind in ("how_things_work", "history", "trades"):
        weights[kind] = idea_dense / 3.0
    rest = max(0.0, 1.0 - sum(weights.values()))
    weights["motoring"] = rest / 2.0
    weights["everyday"] = rest / 2.0
    return weights


def _choose(weights: Mapping[str, float], u: float) -> str:
    ordered = sorted(weights)
    total = sum(float(weights[key]) for key in ordered)
    if total <= 0:
        return ordered[0]
    target = float(u) * total
    cumulative = 0.0
    for key in ordered:
        cumulative += float(weights[key])
        if target < cumulative:
            return key
    return ordered[-1]


def _draw_values(entries: Sequence[Mapping[str, Any]]) -> dict[tuple[str, int, str], float]:
    values: dict[tuple[str, int, str], float] = {}
    for entry in entries:
        if entry.get("kind") != "draw":
            continue
        payload = entry.get("payload") or {}
        key = str(payload.get("key", ""))
        try:
            value = float(payload.get("u", 0.0))
        except (TypeError, ValueError):
            continue
        values[(str(entry.get("beat", "")), int(entry.get("step", 0)), key)] = value
    return values


def _habituation_level(entries: Sequence[Mapping[str, Any]], beat: str,
                       step: int, prose: str, action: str | None,
                       config: Mapping[str, Any] | None) -> str:
    recent_before: list[Mapping[str, Any]] = []
    things_before: Mapping[str, Any] = {}
    for entry in entries:
        if entry.get("kind") != "state_op":
            continue
        if str(entry.get("beat")) != beat or int(entry.get("step", 0)) != int(step):
            continue
        payload = entry.get("payload") or {}
        if payload.get("path") == "/habituation/recent":
            before = payload.get("before")
            if isinstance(before, list):
                recent_before = [item for item in before if isinstance(item, Mapping)]
        if payload.get("path") == "/habituation/things":
            before = payload.get("before")
            if isinstance(before, Mapping):
                things_before = before
    h = _sim_hab(prose, recent_before)
    updated = _things_after(things_before, action)
    streak = int(updated.get(str(action), 0)) if action else 0
    return _level_for(h, streak, config)


def _free_room_item(entries: Sequence[Mapping[str, Any]], world: Any,
                    state: Mapping[str, Any] | None, day: int, step: int,
                    action: str, config: Mapping[str, Any] | None) -> str:
    values = _draw_values(entries)
    prefix = f"radio:{day}:{step}"
    shelf_kind_key = f"shelf:{day}:{step}:kind"
    shelf_item_key = f"shelf:{day}:{step}:item"
    if action == "radio":
        for (beat, draw_step, key), u in values.items():
            if beat == "free" and draw_step == step and key == prefix:
                item = _radio_item(world, u)
                return str(item.get("id", "")) if item else ""
        return ""
    if action == "shelf":
        u_item = values.get(("free", step, shelf_item_key))
        u_kind = values.get(("free", step, shelf_kind_key))
        if u_item is None or u_kind is None:
            return ""
        prose = ""
        for entry in entries:
            if entry.get("kind") == "beat_output" and \
                    str(entry.get("beat")) == "free" and \
                    int(entry.get("step", 0)) == step:
                payload = entry.get("payload") or {}
                if payload.get("action") == "shelf":
                    prose = str(payload.get("prose") or "")
                    break
        level = _habituation_level(entries, "free", step, prose, action, config)
        if level == "flat":
            return ""
        if level == "half":
            kind = "everyday"
        else:
            kind = _choose(_shelf_weights(state or {}), u_kind)
        item = _shelf_item(world, kind, u_item)
        return str(item.get("id", "")) if item else ""
    return ""


def _lookup_stimulus_id(record: Mapping[str, Any]) -> str:
    q = str(record.get("q", ""))
    digest = hashlib.sha256(q.encode("utf-8")).hexdigest()[:8]
    return f"lookup:{int(record.get('day', 0))}:{int(record.get('k', 0))}:{digest}"


def _lookup_position(entries: Sequence[Mapping[str, Any]],
                     record: Mapping[str, Any]) -> tuple[str, int]:
    for entry in entries:
        if entry.get("kind") != "state_op":
            continue
        payload = entry.get("payload") or {}
        if payload.get("op") != "append" or payload.get("path") != "/lookups":
            continue
        after = payload.get("after")
        last = after[-1] if isinstance(after, list) and after else None
        if isinstance(last, Mapping) and \
                last.get("excerpt_hash") == record.get("excerpt_hash") and \
                int(last.get("day", -1)) == int(record.get("day", -2)):
            return str(entry.get("beat", "free")), int(entry.get("step", 0))
    return "free", 1


def day_stimuli(run_root: str | Path, fork: str, day: int, world: Any,
                state: Mapping[str, Any] | None = None,
                config: Mapping[str, Any] | None = None,
                through: tuple[str, int] | None = None) -> list[str]:
    """Ids of what reached her on ``day`` up to and including ``through``."""
    items: list[tuple[str, str, int]] = []
    seen: set[str] = set()
    plan = load_plan(run_root, fork, day)
    entries = load_log(run_root, fork, day)
    if plan is not None:
        for card_id in plan.get("wake_cards") or []:
            _add_stimulus(items, seen, card_id, "wake", 0)
        for index, block in enumerate(plan.get("routine") or []):
            if not isinstance(block, Mapping):
                continue
            for card_id in block.get("cards") or []:
                _add_stimulus(items, seen, card_id, "routine", index)
            for pupil in block.get("pupils") or []:
                if isinstance(pupil, Mapping):
                    _add_stimulus(items, seen, pupil.get("arrival_card"),
                                  "routine", index)
        _add_stimulus(items, seen, plan.get("event"), "event", 0)
        social = plan.get("social")
        if isinstance(social, Mapping):
            for card_id in social.get("cards") or []:
                _add_stimulus(items, seen, card_id, "social", 0)
        free_cards = (plan.get("free_time") or {}).get("cards") or []
        for card_id in free_cards:
            _add_stimulus(items, seen, card_id, "free", 1)
    for entry in entries:
        if entry.get("kind") == "state_op":
            payload = entry.get("payload") or {}
            cause = str(payload.get("cause", ""))
            if cause.startswith("card:"):
                _add_stimulus(items, seen, cause.split(":", 1)[1],
                              str(entry.get("beat", "")), int(entry.get("step", 0)))
    for entry in entries:
        if entry.get("kind") != "beat_output":
            continue
        payload = entry.get("payload") or {}
        if payload.get("purpose") != "person.free":
            continue
        action = payload.get("action")
        step = int(entry.get("step", 0))
        if action in ("radio", "shelf"):
            item_id = _free_room_item(entries, world, state, day, step,
                                      str(action), config)
            _add_stimulus(items, seen, item_id, "free", step)
    for record in list((state or {}).get("lookups") or []):
        if int(record.get("day", -1)) != int(day):
            continue
        beat, step = _lookup_position(entries, record)
        _add_stimulus(items, seen, _lookup_stimulus_id(record), beat, step)
    for index, record in enumerate(list((state or {}).get("letters") or [])):
        if int(record.get("read_day") or -1) != int(day):
            continue
        _add_stimulus(items, seen, record.get("id"), "letter", 0)
    return [stimulus_id for stimulus_id, beat, step in items
            if _up_to(beat, step, through)]


def stimuli_for_text(run_root: str | Path, fork: str, row: Mapping[str, Any],
                     world: Any, state: Mapping[str, Any] | None = None,
                     config: Mapping[str, Any] | None = None) -> list[str]:
    through = (str(row.get("beat", "")), int(row.get("step", 0)))
    stimuli = day_stimuli(run_root, fork, int(row["day"]), world, state,
                          config, through=through)
    if row.get("kind") == "letter" and row.get("letter"):
        letter = str(row["letter"])
        if letter not in stimuli:
            stimuli.append(letter)
    return stimuli


def fragment_stimuli(run_root: str | Path, fork: str, fragment: Mapping[str, Any],
                     world: Any, state: Mapping[str, Any] | None = None,
                     config: Mapping[str, Any] | None = None) -> list[str]:
    source = fragment.get("source") or {}
    kind = str(source.get("kind", ""))
    day = int(fragment.get("day", 0))
    if kind == "seed" or day < 0:
        return []
    ref = source.get("ref")
    position = _call_position(ref)
    if position is None:
        if kind == "dream":
            position = ("night", 0)
        elif kind == "letter":
            position = ("letter", 0)
        else:
            position = None
    stimuli = day_stimuli(run_root, fork, day, world, state, config,
                          through=position)
    if kind == "letter" and isinstance(ref, str) and ref and ref not in stimuli:
        stimuli.append(ref)
    if kind == "read" and isinstance(ref, str) and ref and ref not in stimuli:
        stimuli.append(ref)
    return stimuli


# ---------------------------------------------------------------------------
# Expanding a stimulus into the raw text the filter sees.
# ---------------------------------------------------------------------------

def _page_text(run_root: str | Path, url: str) -> str:
    key = hashlib.sha256(str(url).encode("utf-8")).hexdigest()[:20]
    path = Path(run_root) / "web" / "pages" / f"{key}.json"
    if not path.is_file():
        return ""
    try:
        data = _read_json(path)
    except (OSError, ValueError):
        return ""
    return str(data.get("text", "")) if isinstance(data, Mapping) else ""


def _fact_text(run_root: str | Path, excerpt_hash: str) -> str:
    path = Path(run_root) / "facts.sqlite"
    if not path.is_file() or not excerpt_hash:
        return ""
    try:
        connection = sqlite3.connect(
            f"file:{path.as_posix()}?mode=ro", uri=True, timeout=10.0)
        try:
            rows = connection.execute("SELECT text FROM facts").fetchall()
        finally:
            connection.close()
    except sqlite3.Error:
        return ""
    for (text,) in rows:
        if hashlib.sha256(str(text).encode("utf-8")).hexdigest() == str(excerpt_hash):
            return str(text)
    return ""


def _lookup_record(state: Mapping[str, Any] | None,
                   day: int, k: int, digest: str) -> Mapping[str, Any] | None:
    for record in list((state or {}).get("lookups") or []):
        if int(record.get("day", -1)) != int(day) or int(record.get("k", -1)) != int(k):
            continue
        q = str(record.get("q", ""))
        if hashlib.sha256(q.encode("utf-8")).hexdigest()[:8] == digest:
            return record
    return None


def lookup_text(run_root: str | Path, state: Mapping[str, Any] | None,
                day: int, k: int, digest: str) -> str:
    record = _lookup_record(state, day, k, digest)
    if record is None:
        return ""
    excerpt_hash = str(record.get("excerpt_hash", ""))
    if not excerpt_hash:
        return ""
    if str(record.get("mode")) == "local":
        return _fact_text(run_root, excerpt_hash)
    page = _page_text(run_root, str(record.get("url", "")))
    if not page:
        return ""
    q = str(record.get("q", ""))
    words = int(record.get("words", 0) or 0)
    candidates = [400, 120, words]
    for max_words in candidates:
        if max_words <= 0:
            continue
        excerpt = best_passage(page, q, int(max_words))
        if excerpt and hashlib.sha256(excerpt.encode("utf-8")).hexdigest() == excerpt_hash:
            return excerpt
    return ""


def _seed_memory(world: Any, stimulus_id: str) -> str:
    for memory in getattr(world, "seed_memories", []) or []:
        if str(memory.get("id", "")) == stimulus_id:
            return str(memory.get("text", ""))
    return ""


def stimulus_text(run_root: str | Path, world: Any, stimulus_id: str,
                  state: Mapping[str, Any] | None = None) -> str:
    """The raw text behind one stimulus id; empty when it cannot be traced."""
    stimulus_id = str(stimulus_id or "")
    if not stimulus_id:
        return ""
    if stimulus_id.startswith("lookup:"):
        parts = stimulus_id.split(":")
        if len(parts) == 4:
            try:
                return lookup_text(run_root, state, int(parts[1]), int(parts[2]),
                                   parts[3])
            except ValueError:
                return ""
        return ""
    if stimulus_id.startswith("card:"):
        stimulus_id = stimulus_id.split(":", 1)[1]
    card = (getattr(world, "deck_by_id", {}) or {}).get(stimulus_id)
    if card is not None:
        return str(card.get("text", ""))
    for item in getattr(world, "shelf", []) or []:
        if str(item.get("id", "")) == stimulus_id:
            return str(item.get("excerpt", ""))
    for item in getattr(world, "radio", []) or []:
        if str(item.get("id", "")) == stimulus_id:
            return str(item.get("text", ""))
    letter = world.letter_text(stimulus_id) if hasattr(world, "letter_text") else ""
    if letter:
        return str(letter)
    return _seed_memory(world, stimulus_id)


def stimuli_text(run_root: str | Path, world: Any,
                 stimuli: Sequence[str],
                 state: Mapping[str, Any] | None = None) -> str:
    texts: list[str] = []
    for stimulus_id in stimuli:
        text = stimulus_text(run_root, world, str(stimulus_id), state)
        if text.strip():
            texts.append(text.strip())
    return "\n\n".join(texts)


def harvest_request_chars(messages: Sequence[Mapping[str, Any]]) -> int:
    return sum(len(str(message.get("content", ""))) for message in messages)


__all__ = [
    "BEAT_ORDER",
    "KIND_LABEL",
    "TEXT_KIND_ORDER",
    "available_days",
    "best_passage",
    "content_words",
    "day_stimuli",
    "format_week_texts",
    "fragment_stimuli",
    "harvest_request_chars",
    "latest_state",
    "load_log",
    "load_plan",
    "lookup_text",
    "stimuli_for_text",
    "stimuli_text",
    "stimulus_text",
    "texts_by_id",
    "week_texts",
]
