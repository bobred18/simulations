"""The I12 and I13 scans over a fork's recorded model requests (contracts 10).

I12: no tell of an unrevealed secret and no phrase from ``world/forbidden.txt``
reaches a person request.  A tell is excused only on a day when that secret's
snapshot says it was revealed (``revealed_day <= day``) or when the same
fork-day log holds the harness's ``leak`` note for it.

I13: no dial name sits next to its value, and no line names two dials.  The
scan reads every request, of any purpose, from the full request blob rather
than from the response text in the log.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from sim.core import blobs, run
from sim.core.log import read_log

Hit = dict[str, Any]

_LOG_NAME_RE = re.compile(r"^day-(\d+)\.log\.jsonl$")
_STATE_NAME_RE = re.compile(r"^day-(\d+)\.state\.json$")


# ---------------------------------------------------------------------------
# Small readers; a scan of a damaged run must not crash on a missing snapshot.
# ---------------------------------------------------------------------------

def _read_json(path: Path) -> Any | None:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def _load_people(run_dir: Path) -> dict[str, dict[str, Any]]:
    """The run's frozen people files, keyed by person id (``world.people``)."""
    people: dict[str, dict[str, Any]] = {}
    people_dir = run_dir / "world" / "people"
    if not people_dir.is_dir():
        return people
    for path in sorted(people_dir.glob("*.json")):
        data = _read_json(path)
        if not isinstance(data, dict):
            continue
        person_id = data.get("id")
        if not isinstance(person_id, str) or not person_id:
            person_id = path.stem
        people[person_id] = data
    return people


def _forbidden_terms(run_dir: Path) -> list[str]:
    """The non-comment lines of ``world/forbidden.txt``; missing means empty."""
    path = run_dir / "world" / "forbidden.txt"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    terms: list[str] = []
    for line in text.splitlines():
        term = line.strip()
        if term and not term.startswith("#"):
            terms.append(term)
    return terms


def _read_snapshot(run_dir: Path, fork_id: str, day: int) -> dict[str, Any] | None:
    data = _read_json(run.snapshot_path(run.fork_dir(run_dir, fork_id), day))
    return data if isinstance(data, dict) else None


def _snapshot_days(fork_dir: Path) -> list[int]:
    days: list[int] = []
    for path in fork_dir.glob("day-*.state.json"):
        match = _STATE_NAME_RE.match(path.name)
        if match:
            days.append(int(match.group(1)))
    return sorted(days)


def _log_paths(fork_dir: Path) -> list[Path]:
    paths: list[tuple[int, Path]] = []
    for path in fork_dir.glob("day-*.log.jsonl"):
        match = _LOG_NAME_RE.match(path.name)
        if match:
            paths.append((int(match.group(1)), path))
    return [path for _day, path in sorted(paths)]


# ---------------------------------------------------------------------------
# I12 helpers.
# ---------------------------------------------------------------------------

def _person_dials(state: Any) -> dict[str, Any] | None:
    if not isinstance(state, dict):
        return None
    person = state.get("person")
    if not isinstance(person, dict):
        return None
    dials = person.get("dials")
    return dials if isinstance(dials, dict) else None


def _dial_names(run_dir: Path, fork_id: str,
                people: dict[str, dict[str, Any]]) -> list[str]:
    """Day-0 dial names plus every other's dial keys, as sorted unique names."""
    names: set[str] = set()
    fork_dir = run.fork_dir(run_dir, fork_id)
    dials = _person_dials(_read_snapshot(run_dir, fork_id, 0))
    if dials is None:
        # A child fork has no day-0 snapshot; its dials are static, so the
        # oldest snapshot present names the same ten dials.
        for day in _snapshot_days(fork_dir):
            dials = _person_dials(_read_snapshot(run_dir, fork_id, day))
            if dials is not None:
                break
    if dials:
        names.update(str(name) for name in dials if isinstance(name, str))
    for person in people.values():
        person_dials = person.get("dials")
        if isinstance(person_dials, dict):
            names.update(str(name) for name in person_dials
                         if isinstance(name, str))
    return sorted(name for name in names if name)


def _secret_revealed(snapshot: Any, owner: str, secret_id: str, day: int) -> bool:
    """True when the day's snapshot records ``revealed_day <= day``."""
    if not isinstance(snapshot, dict):
        return False
    others = snapshot.get("others")
    if not isinstance(others, dict):
        return False
    other = others.get(owner)
    if not isinstance(other, dict):
        return False
    secrets = other.get("secrets")
    if not isinstance(secrets, dict):
        return False
    record = secrets.get(secret_id)
    if not isinstance(record, dict):
        return False
    revealed = record.get("revealed_day")
    if isinstance(revealed, bool) or not isinstance(revealed, (int, float)):
        return False
    return revealed <= day


def _leak_allowed(entries: Iterable[dict[str, Any]], owner: str,
                  secret_id: str, tell: str) -> bool:
    """The same fork-day log excuses a tell after a matching ``leak`` note."""
    tell_lower = tell.lower()
    for entry in entries:
        if entry.get("kind") != "note":
            continue
        payload = entry.get("payload")
        if not isinstance(payload, dict):
            continue
        if payload.get("what") != "leak":
            continue
        if payload.get("who") != owner or payload.get("secret") != secret_id:
            continue
        logged = payload.get("tell")
        if not isinstance(logged, str) or not logged.strip():
            continue
        logged_lower = logged.strip().lower()
        if logged_lower in tell_lower or tell_lower in logged_lower:
            return True
    return False


# ---------------------------------------------------------------------------
# Request text and matchers.
# ---------------------------------------------------------------------------

def _request_text(request: Any) -> str:
    """All message contents of a request, joined with newlines."""
    if not isinstance(request, dict):
        return ""
    messages = request.get("messages")
    if not isinstance(messages, list):
        return ""
    parts: list[str] = []
    for message in messages:
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if isinstance(content, str):
            parts.append(content)
    return "\n".join(parts)


def _whole_term_pattern(term: str) -> re.Pattern[str]:
    """A whole word or whole phrase; internal spacing stays literal."""
    return re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)",
                      re.IGNORECASE | re.UNICODE)


def _dial_patterns(names: list[str]) -> tuple[re.Pattern[str] | None,
                                              list[tuple[str, re.Pattern[str]]]]:
    if not names:
        return None, []
    alternatives = "|".join(
        re.escape(name) for name in sorted(names, key=len, reverse=True)
    )
    number_pattern = re.compile(
        r"(?<!\w)(?P<name>" + alternatives + r")[^\w\n]{0,3}\d+",
        re.IGNORECASE | re.UNICODE,
    )
    word_patterns = [(name, _whole_term_pattern(name)) for name in names]
    return number_pattern, word_patterns


# ---------------------------------------------------------------------------
# The scan.
# ---------------------------------------------------------------------------

def scan_run(run_dir: str | Path, fork_id: str) -> list[Hit]:
    """Return every I12 and I13 hit in one fork's recorded requests.

    Hits carry ``invariant``, ``day``, ``call_id``, ``purpose``, ``term`` and
    ``detail``; they are sorted by ``(invariant, day, call_id, term)``.
    """
    root = Path(run_dir)
    people = _load_people(root)
    forbidden = _forbidden_terms(root)
    forbidden_patterns = [(term, _whole_term_pattern(term))
                          for term in forbidden]
    dial_names = _dial_names(root, fork_id, people)
    number_pattern, dial_word_patterns = _dial_patterns(dial_names)
    canonical = {name.lower(): name for name in dial_names}
    fork_dir = run.fork_dir(root, fork_id)
    snapshot_cache: dict[int, dict[str, Any] | None] = {}

    def snapshot(day: int) -> dict[str, Any] | None:
        if day not in snapshot_cache:
            snapshot_cache[day] = _read_snapshot(root, fork_id, day)
        return snapshot_cache[day]

    hits: list[Hit] = []

    def add(invariant: str, day: int, call_id: str, purpose: str,
            term: str, detail: str) -> None:
        hits.append({
            "invariant": invariant,
            "day": day,
            "call_id": call_id,
            "purpose": purpose,
            "term": term,
            "detail": detail,
        })

    for log_path in _log_paths(fork_dir):
        entries = read_log(log_path)
        notes = [entry for entry in entries if entry.get("kind") == "note"]
        for entry in entries:
            if entry.get("kind") != "model_call":
                continue
            day = entry.get("day")
            if not isinstance(day, int) or isinstance(day, bool):
                continue
            payload = entry.get("payload")
            if not isinstance(payload, dict):
                continue
            call_id = payload.get("call_id")
            if not isinstance(call_id, str):
                call_id = ""
            purpose = payload.get("purpose")
            if not isinstance(purpose, str):
                purpose = ""
            request_blob = payload.get("request_blob")
            if not isinstance(request_blob, str):
                continue
            text = _request_text(blobs.get(root, request_blob))

            if purpose.startswith("person."):
                for owner in sorted(people):
                    person = people[owner]
                    secrets = person.get("secrets")
                    if not isinstance(secrets, list):
                        continue
                    for secret in secrets:
                        if not isinstance(secret, dict):
                            continue
                        secret_id = secret.get("id")
                        if not isinstance(secret_id, str) or not secret_id:
                            continue
                        tells = secret.get("tells")
                        if not isinstance(tells, list):
                            continue
                        for tell in tells:
                            if not isinstance(tell, str) or not tell:
                                continue
                            # Whole words/phrases: "her instructor" must not
                            # fire on "the other instructor" in the identity
                            # card.  The live tell scan of 7.8 is looser.
                            if not _whole_term_pattern(tell).search(text):
                                continue
                            if _secret_revealed(snapshot(day), owner,
                                                secret_id, day):
                                continue
                            if _leak_allowed(notes, owner, secret_id, tell):
                                continue
                            add("I12", day, call_id, purpose, tell,
                                f"secret {owner}/{secret_id}")

                for term, pattern in forbidden_patterns:
                    if pattern.search(text):
                        add("I12", day, call_id, purpose, term,
                            "world/forbidden.txt")

            for line in text.splitlines():
                if number_pattern is not None:
                    for match in number_pattern.finditer(line):
                        raw = match.group("name")
                        name = canonical.get(raw.lower(), raw.lower())
                        add("I13", day, call_id, purpose, name,
                            line.strip())
                if len(dial_word_patterns) >= 2:
                    found = {
                        canonical.get(name.lower(), name.lower())
                        for name, pattern in dial_word_patterns
                        if pattern.search(line)
                    }
                    if len(found) >= 2:
                        term = ", ".join(sorted(found))
                        add("I13", day, call_id, purpose, term,
                            line.strip())

    unique: dict[tuple[str, int, str, str], Hit] = {}
    for hit in hits:
        key = (hit["invariant"], hit["day"], hit["call_id"], hit["term"])
        unique.setdefault(key, hit)
    return sorted(
        unique.values(),
        key=lambda hit: (hit["invariant"], hit["day"], hit["call_id"],
                         hit["term"], hit["purpose"], hit["detail"]),
    )


__all__ = ["Hit", "scan_run"]
