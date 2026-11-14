"""Beat-output parsing, the re-ask, and the referee fallbacks (contracts 4.3).

The regular expressions are the ones written in ``design/prompts.md`` Part C.
Every attempt is logged as a ``parse`` entry; the resolved fields are logged
once as a ``beat_output`` entry.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

NOTES_RE = re.compile(r"^NOTES:\s*$", re.MULTILINE)
WRITE_RE = re.compile(r"^WRITE ([a-z0-9][a-z0-9-]*\.md):\s*$", re.MULTILINE)
END_RE = re.compile(r"^END\s*$", re.MULTILINE)
BRACKET_RE = re.compile(r"^\(.*\)\s*$", re.MULTILINE)
SPEAKER_RE = re.compile(r"^\s*(You|Dorota|[A-ZŁŚŻ][a-ząćęłńóśźż]+):", re.MULTILINE)
ACTION_RE = re.compile(r"^ACTION:\s*(\S+)\s*$")
LOOKUP_RE = re.compile(r"^LOOK UP:\s*(.+)$")
NOT_TONIGHT_RE = re.compile(r"^\s*NOT TONIGHT\.?\s*$")
REFEREE_EVENT_RE = re.compile(r"^\s*([a-z0-9_]+)\s*$")
REFEREE_SOCIAL_RE = re.compile(
    r"^\s*([a-z_]+(?::[a-z0-9_.]+)?)(\s*,\s*[a-z_]+(?::[a-z0-9_.]+)?)*\s*$"
)
REFEREE_VERDICT_RE = re.compile(r"^\s*(first|second|third_or_later|never|none)\s*$")
REFEREE_PROJECT_RE = re.compile(
    r"^\s*([a-z0-9_]+)(?:\s*,\s*([a-z0-9_]+))?\s*$")
LIBRARIAN_LOCAL_RE = re.compile(
    r"^\s*([a-z0-9_]+)\s+"
    r"(hours|address|price|timetable|phone|owner|sells|distance|year)\s*$")
LIBRARIAN_LOCAL_ATTRIBUTES = (
    "hours", "address", "price", "timetable", "phone", "owner", "sells",
    "distance", "year",
)
LIBRARIAN_QUERY_WORDS = 8

REASK_FREE = "The last line must read ACTION: and then one of these words, copied exactly: {keys}"
REASK_SOCIAL = (
    "Give only the spoken lines, at most one line in round brackets, "
    "and END on its own line if it is over."
)
REASK_PROSE = "The page is empty. Write it."
REASK_HARNESS = "Answer in the format given and add nothing."


@dataclass
class ParseResult:
    ok: bool
    fields: dict[str, Any] = field(default_factory=dict)
    detail: str = ""
    call_id: str | None = None   # the call whose text this is (fragment refs)


def _fail(detail: str, fields: dict[str, Any]) -> ParseResult:
    return ParseResult(False, fields, detail)


def parse_wake(text: str) -> ParseResult:
    fields = {"prose": "", "notes": ""}
    if not isinstance(text, str) or not text.strip():
        return _fail("empty answer", fields)
    match = NOTES_RE.search(text)
    if match:
        fields["prose"] = text[: match.start()].strip()
        fields["notes"] = text[match.end():].strip()
    else:
        fields["prose"] = text.strip()
    if not fields["prose"] and not fields["notes"]:
        return _fail("empty answer", fields)
    return ParseResult(True, fields)


def _write_blocks(text: str) -> tuple[str, dict[str, str], list[str]]:
    bad = [
        line.strip()
        for line in text.splitlines()
        if line.lstrip().startswith("WRITE ") and not WRITE_RE.match(line)
    ]
    matches = list(WRITE_RE.finditer(text))
    if not matches:
        return text.strip(), {}, bad
    prose = text[: matches[0].start()].strip()
    writes: dict[str, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        name = match.group(1)
        body = text[match.end():end].strip()
        if name in writes:
            writes[name] = writes[name] + "\n" + body if body else writes[name]
        else:
            writes[name] = body
            if not body:
                writes[name] = ""
    return prose, writes, bad


def parse_routine(text: str) -> ParseResult:
    fields = {"prose": "", "writes": {}, "bad_writes": []}
    if not isinstance(text, str) or not text.strip():
        return _fail("empty answer", fields)
    prose, writes, bad = _write_blocks(text)
    fields.update(prose=prose, writes=writes, bad_writes=bad)
    if not prose and not writes and not bad:
        return _fail("empty answer", fields)
    return ParseResult(True, fields)


def parse_event(text: str) -> ParseResult:
    fields = {"prose": ""}
    if not isinstance(text, str) or not text.strip():
        return _fail("empty answer", fields)
    fields["prose"] = text.strip()
    return ParseResult(True, fields)


def parse_journal(text: str) -> ParseResult:
    fields = {"text": ""}
    if not isinstance(text, str) or not text.strip():
        return _fail("empty answer", fields)
    fields["text"] = text.strip()
    return ParseResult(True, fields)


def _social(text: str) -> ParseResult:
    fields = {"text": "", "ended": False, "cut": False}
    if not isinstance(text, str) or not text.strip():
        return _fail("empty answer", fields)
    lines = text.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    ended = False
    if lines and END_RE.match(lines[-1]):
        ended = True
        lines.pop()
    body = "\n".join(lines).strip()
    match = SPEAKER_RE.search(body)
    if match:
        fields["cut"] = True
        body = body[: match.start()].strip()
    fields["text"] = body
    fields["ended"] = ended
    if not body and not ended:
        return _fail("empty answer", fields)
    return ParseResult(True, fields)


def parse_social(text: str) -> ParseResult:
    return _social(text)


def parse_other(text: str) -> ParseResult:
    return _social(text)


def parse_letter(text: str) -> ParseResult:
    fields = {"reply": None, "not_tonight": False}
    if not isinstance(text, str) or not text.strip():
        return _fail("empty answer", fields)
    if NOT_TONIGHT_RE.match(text.strip()):
        fields["not_tonight"] = True
        return ParseResult(True, fields)
    fields["reply"] = text.strip()
    return ParseResult(True, fields)


def parse_free(text: str, offers: Sequence[str]) -> ParseResult:
    fields = {"prose": "", "notes": "", "writes": {}, "lookup": "", "action": None}
    if not isinstance(text, str) or not text.strip():
        return _fail("empty answer", fields)
    lines = text.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return _fail("empty answer", fields)
    action = None
    if ACTION_RE.match(lines[-1]):
        action = ACTION_RE.match(lines[-1]).group(1)
        lines = lines[:-1]
    elif any(ACTION_RE.match(line) for line in lines):
        return _fail("ACTION is not the last line", fields)
    marker_index = _first_marker(lines)
    body = "\n".join(lines[:marker_index] if marker_index is not None else lines).strip()
    notes = ""
    writes: dict[str, str] = {}
    lookup = ""
    index = marker_index
    while index is not None and index < len(lines):
        line = lines[index]
        notes_match = NOTES_RE.match(line)
        write_match = WRITE_RE.match(line)
        lookup_match = LOOKUP_RE.match(line)
        if notes_match or write_match or lookup_match:
            end = _next_marker(lines, index + 1)
            block = "\n".join(lines[index + 1:end]).strip()
            if notes_match:
                notes = block
            elif write_match:
                writes[write_match.group(1)] = block
            else:
                lookup = lookup_match.group(1).strip()
            index = end
        else:
            index += 1
    fields.update(prose=body, notes=notes, writes=writes, lookup=lookup, action=action)
    if action is None:
        return _fail("no ACTION line", fields)
    if action not in offers:
        return _fail(f"ACTION {action!r} is not one of the step's offers", fields)
    return ParseResult(True, fields)


def _first_marker(lines: list[str]) -> int | None:
    for index, line in enumerate(lines):
        if NOTES_RE.match(line) or WRITE_RE.match(line) or LOOKUP_RE.match(line):
            return index
    return None


def _next_marker(lines: list[str], start: int) -> int:
    for index in range(start, len(lines)):
        if NOTES_RE.match(lines[index]) or WRITE_RE.match(lines[index]) \
                or LOOKUP_RE.match(lines[index]) or ACTION_RE.match(lines[index]):
            return index
    return len(lines)


def choose_single(answer: str, option_ids: Sequence[str], default_id: str) -> str:
    """A referee id, or the default for numbers, prose, 'default' and unknowns."""
    match = REFEREE_EVENT_RE.match(answer if isinstance(answer, str) else "")
    if match and match.group(1) in set(option_ids):
        return match.group(1)
    return default_id


def parse_referee_social(answer: str, option_ids: Sequence[str]) -> list[str]:
    text = answer if isinstance(answer, str) else ""
    if not REFEREE_SOCIAL_RE.match(text):
        return ["nothing"]
    known = set(option_ids)
    chosen: list[str] = []
    for part in text.strip().split(","):
        candidate = part.strip()
        if candidate in known and candidate not in chosen:
            chosen.append(candidate)
    return chosen or ["nothing"]


def parse_referee_project(answer: str,
                          option_ids: Sequence[str]) -> list[str]:
    """At most two action ids, in the order written; unknown ids drop."""
    match = REFEREE_PROJECT_RE.match(answer if isinstance(answer, str) else "")
    if not match:
        return []
    known = set(option_ids)
    chosen: list[str] = []
    for candidate in (match.group(1), match.group(2)):
        if candidate and candidate in known and candidate not in chosen:
            chosen.append(candidate)
        if len(chosen) >= 2:
            break
    return chosen


def parse_referee_verdict(answer: str) -> str:
    match = REFEREE_VERDICT_RE.match(answer if isinstance(answer, str) else "")
    return match.group(1) if match else "none"


def parse_librarian_query(text: str) -> str:
    """``LOCAL`` or the lower-cased search line, cut to eight words (7.10).

    Anything empty gives ``""``.  A line longer than eight words keeps its
    first eight, as prompts.md says.
    """
    if not isinstance(text, str):
        return ""
    line = ""
    for candidate in text.splitlines():
        if candidate.strip():
            line = candidate.strip()
            break
    if not line:
        return ""
    cleaned = line.strip().strip('"\'').strip()
    if cleaned.upper() == "LOCAL":
        return "LOCAL"
    words = cleaned.lower().split()
    return " ".join(words[:LIBRARIAN_QUERY_WORDS])


def parse_librarian_local(text: str,
                          index_ids: Any = None) -> tuple[str, str] | None:
    """``<id> <attribute>`` from the closed register list, or ``None`` (P11)."""
    if not isinstance(text, str):
        return None
    line = ""
    for candidate in text.splitlines():
        if candidate.strip():
            line = candidate.strip()
            break
    match = LIBRARIAN_LOCAL_RE.match(line)
    if not match:
        return None
    entity, attribute = match.group(1), match.group(2)
    known = set(index_ids or ())
    if entity not in known:
        return None
    return entity, attribute


EMPTY_FIELDS: dict[str, dict[str, Any]] = {
    "person.wake": {"prose": "", "notes": ""},
    "person.routine": {"prose": "", "writes": {}, "bad_writes": []},
    "person.event": {"prose": ""},
    "person.social": {"text": "", "ended": False, "cut": False},
    "person.free": {"prose": "", "notes": "", "writes": {}, "lookup": "", "action": None},
    "person.letter": {"reply": None, "not_tonight": False},
    "person.journal": {"text": ""},
    "other.<id>": {"text": "", "ended": False, "cut": False},
}


def parser_for(purpose: str, offers: Sequence[str] | None = None) -> Callable[[str], ParseResult]:
    if purpose == "person.wake":
        return parse_wake
    if purpose == "person.routine":
        return parse_routine
    if purpose == "person.event":
        return parse_event
    if purpose == "person.social":
        return parse_social
    if purpose == "person.free":
        keys = list(offers or [])
        return lambda text: parse_free(text, keys)
    if purpose == "person.letter":
        return parse_letter
    if purpose == "person.journal":
        return parse_journal
    if purpose.startswith("other."):
        return parse_other
    raise ValueError(f"no parser for purpose {purpose!r}")


def empty_result(purpose: str) -> ParseResult:
    key = "other.<id>" if purpose.startswith("other.") else purpose
    return ParseResult(False, copy.deepcopy(EMPTY_FIELDS.get(key, {})), "fallback")


def reask_line(purpose: str, offers: Sequence[str] | None = None) -> str:
    if purpose == "person.free":
        keys = ", ".join(offers or [])
        return REASK_FREE.format(keys=keys)
    if purpose == "person.social" or purpose.startswith("other."):
        return REASK_SOCIAL
    if purpose.startswith("person."):
        return REASK_PROSE
    return REASK_HARNESS


def append_reask(messages: list[dict[str, str]], line: str) -> list[dict[str, str]]:
    out = copy.deepcopy(messages)
    for message in reversed(out):
        if message.get("role") == "user":
            message["content"] = str(message.get("content", "")) + "\n" + line
            return out
    out.append({"role": "user", "content": line})
    return out


def call_with_reask(port: Any, log: Any, *, fork_id: str, day: int, beat: str,
                    step: int, purpose: str, messages: list[dict[str, str]],
                    parser: Callable[[str], ParseResult],
                    offers: Sequence[str] | None = None,
                    fallback: Callable[[str], ParseResult] | None = None,
                    reask: str | None = None,
                    after: Callable[[str, ParseResult, int], str | None] | None = None
                    ) -> ParseResult:
    """Attempt 0, one re-ask, then the purpose's fallback.  All logged.

    ``reask`` overrides the B.7 line; ``after`` may return another line (the
    leak re-ask of an other call) and is called after every parse.  At most
    one re-ask happens.
    """
    attempts = 0
    text = ""
    for attempt in (0, 1):
        call_id = f"{fork_id}/{day:02d}/{beat}/{step}/{attempt}"
        text = port.complete(call_id, purpose, messages)
        attempts += 1
        result = parser(text)
        log.write(day, beat, step, "parse", {
            "call_id": call_id,
            "purpose": purpose,
            "attempt": attempt,
            "ok": result.ok,
            "detail": result.detail,
        })
        if result.ok:
            custom = after(text, result, attempt) if after is not None else None
            if custom is not None and attempt == 0:
                messages = append_reask(messages, custom)
                continue
            _log_output(log, day, beat, step, purpose, call_id, result, False)
            result.call_id = call_id
            return result
        if attempt == 0:
            messages = append_reask(
                messages, reask or reask_line(purpose, offers))
    if fallback is not None:
        result = fallback(text)
    else:
        result = empty_result(purpose)
    call_id = f"{fork_id}/{day:02d}/{beat}/{step}/{attempts - 1}"
    _log_output(log, day, beat, step, purpose, call_id, result, True)
    result.call_id = call_id
    return result


def _log_output(log: Any, day: int, beat: str, step: int, purpose: str,
                call_id: str, result: ParseResult,
                fallback: bool) -> dict[str, Any] | None:
    payload: dict[str, Any] = {
        "call_id": call_id,
        "purpose": purpose,
        "ok": result.ok,
        "fallback": fallback,
    }
    payload.update(copy.deepcopy(result.fields))
    return log.write(day, beat, step, "beat_output", payload)


__all__ = [
    "ACTION_RE",
    "BRACKET_RE",
    "EMPTY_FIELDS",
    "END_RE",
    "LIBRARIAN_LOCAL_ATTRIBUTES",
    "LIBRARIAN_LOCAL_RE",
    "LIBRARIAN_QUERY_WORDS",
    "LOOKUP_RE",
    "NOTES_RE",
    "NOT_TONIGHT_RE",
    "ParseResult",
    "REASK_FREE",
    "REASK_HARNESS",
    "REASK_PROSE",
    "REASK_SOCIAL",
    "REFEREE_EVENT_RE",
    "REFEREE_PROJECT_RE",
    "REFEREE_SOCIAL_RE",
    "REFEREE_VERDICT_RE",
    "SPEAKER_RE",
    "WRITE_RE",
    "append_reask",
    "call_with_reask",
    "choose_single",
    "empty_result",
    "parse_event",
    "parse_free",
    "parse_journal",
    "parse_letter",
    "parse_librarian_local",
    "parse_librarian_query",
    "parse_other",
    "parse_referee_project",
    "parse_referee_social",
    "parse_referee_verdict",
    "parse_routine",
    "parse_social",
    "parse_wake",
    "parser_for",
    "reask_line",
]
