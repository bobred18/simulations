"""The referee: a closed list of plain options and an id in answer (4.4, I5).

Any answer that is not an id in the list applies the default option.  The
referee never sees effects or numbers; it sees labels only.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from sim.day import parse

SOCIAL_FIXED = (
    ("matter_settled", "something that stood between them is closed in this talk"),
    ("friction_aloud", "one says a hard thing to the other's face and does not take it back"),
    ("friction_swallowed", "one plainly holds something back"),
    ("apology_her", "she says she is sorry in so many words"),
    ("apology_them", "the other person says so in so many words"),
    ("nothing", "none of the others"),
)


def option_lines(options: Iterable[tuple[str, str]]) -> str:
    return "\n".join(f"{option_id}: {label}" for option_id, label in options)


def event_options(card: Mapping[str, Any]) -> list[tuple[str, str]]:
    return [
        (option["id"], option.get("label", option["id"]))
        for option in card.get("options") or []
    ]


def event_default(card: Mapping[str, Any]) -> str | None:
    options = card.get("options") or []
    for option in options:
        if option.get("default"):
            return option["id"]
    return options[0]["id"] if options else None


def secret_label(person: Mapping[str, Any], secret: Mapping[str, Any]) -> str:
    """What counts as telling a secret, from the person's file (prompts C).

    The referee never sees the secret's text, so a bare id ("the manual
    comes out") gave it nothing to match: in run c1 Rysiek said the manual
    was in a box in his cellar, with eleven loopers, and the referee did not
    tick ``secret_told:manual`` (T32).  The label now quotes the secret's
    tells, the phrases that give it away, and allows the same thing said in
    other words.
    """
    who = str(person.get("called") or person.get("name") or person.get("id", ""))
    topic = str(secret.get("id", "")).replace("_", " ")
    tells = [str(tell) for tell in secret.get("tells") or [] if str(tell)]
    label = f'{who} gives away the secret "{topic}"'
    if tells:
        quoted = ", ".join(f'"{tell}"' for tell in tells)
        label += (f": the talk holds words like {quoted}, "
                  "or says the same thing in other words")
    return label


def social_options(state: Mapping[str, Any], world: Any, other_id: str,
                   config: Mapping[str, Any]) -> list[tuple[str, str]]:
    options: list[tuple[str, str]] = list(SOCIAL_FIXED)
    person = world.people.get(other_id)
    if person is None:
        return options
    for want in person.get("wants", []):
        text = want.get("text", want["id"])
        options.append((f"asked:{want['id']}", f"she asks: {text}"))
        options.append((f"granted:{want['id']}", f"she agrees: {text}"))
        options.append((f"refused:{want['id']}", f"she refuses: {text}"))
    revealed = ((state.get("others") or {}).get(other_id) or {}).get("secrets", {})
    for secret in person.get("secrets", []):
        secret_state = (revealed or {}).get(secret["id"]) or {}
        if secret_state.get("revealed_day") is not None:
            continue
        options.append((f"secret_told:{secret['id']}",
                        secret_label(person, secret)))
    seen = {option_id for option_id, _label in options}
    for record in getattr(world, "trigger_index", []) or []:
        if record.get("who") != other_id:
            continue
        for alternative in record.get("alternatives", []):
            if alternative.get("kind") != "asked_about":
                continue
            option_id = str(alternative["id"])
            if option_id in seen:
                continue
            seen.add(option_id)
            options.append((option_id, str(alternative["label"])))
    return options


def _messages(world: Any, purpose: str, slots: Mapping[str, Any]) -> list[dict[str, str]]:
    spec = world.prompt_spec(purpose)
    return world.render_prompt(purpose, slots)


def _log(log: Any, day: int, beat: str, step: int, purpose: str,
         option_ids: Sequence[str], answer: str, chosen: Any,
         defaulted: bool) -> None:
    log.write(day, beat, step, "referee", {
        "purpose": purpose,
        "options": list(option_ids),
        "answer": answer,
        "chosen": chosen,
        "defaulted": defaulted,
    })


def call_single(port: Any, log: Any, world: Any, *, fork_id: str, day: int,
                beat: str, step: int, purpose: str, slots: Mapping[str, Any],
                options: Sequence[tuple[str, str]], default_id: str,
                call_step: int | None = None) -> str:
    """A one-id referee call; the default applies unless the answer is known."""
    option_ids = [option_id for option_id, _label in options]
    messages = _messages(world, purpose, dict(slots))
    call_id = _referee_call_id(fork_id, day, beat, step, call_step)
    answer = port.complete(call_id, purpose, messages, {"temperature": 0})
    chosen = parse.choose_single(answer, option_ids, default_id)
    defaulted = not _named(answer, option_ids)
    _log(log, day, beat, step, purpose, option_ids, answer, chosen, defaulted)
    return chosen


def call_social(port: Any, log: Any, world: Any, *, fork_id: str, day: int,
                beat: str, step: int, slots: Mapping[str, Any],
                options: Sequence[tuple[str, str]],
                call_step: int | None = None) -> list[str]:
    option_ids = [option_id for option_id, _label in options]
    messages = _messages(world, "referee.social", dict(slots))
    call_id = _referee_call_id(fork_id, day, beat, step, call_step)
    answer = port.complete(call_id, "referee.social", messages, {"temperature": 0})
    chosen = parse.parse_referee_social(answer, option_ids)
    matched = parse.REFEREE_SOCIAL_RE.match(answer or "")
    defaulted = not matched or not any(
        part.strip() in option_ids for part in (answer or "").split(",")
    )
    _log(log, day, beat, step, "referee.social", option_ids, answer, chosen, defaulted)
    return chosen


def call_project(port: Any, log: Any, world: Any, *, fork_id: str, day: int,
                 beat: str, step: int, situation: str, her_text: str,
                 options: Sequence[tuple[str, str]],
                 call_step: int | None = None) -> list[str]:
    """Up to two action ids for a project session (contracts 4.4, 7.11)."""
    option_ids = [option_id for option_id, _label in options]
    slots = {
        "situation": situation,
        "her_text": her_text,
        "options": option_lines(options),
    }
    messages = _messages(world, "referee.project", slots)
    call_id = _referee_call_id(fork_id, day, beat, step, call_step)
    answer = port.complete(call_id, "referee.project", messages,
                           {"temperature": 0})
    chosen = parse.parse_referee_project(answer, option_ids)
    _log(log, day, beat, step, "referee.project", option_ids, answer, chosen,
         not chosen)
    return chosen


def call_verdict(port: Any, log: Any, world: Any, *, fork_id: str, day: int,
                 beat: str, step: int, pupil_name: str, her_text: str,
                 call_step: int | None = None) -> str:
    options = [
        ("first", "passes the first time"),
        ("second", "passes the second time"),
        ("third_or_later", "passes the third time or later"),
        ("never", "never passes"),
        ("none", "she gives no verdict"),
    ]
    slots = {"situation": pupil_name, "her_text": her_text}
    messages = _messages(world, "referee.verdict", slots)
    call_id = _referee_call_id(fork_id, day, beat, step, call_step)
    answer = port.complete(call_id, "referee.verdict", messages, {"temperature": 0})
    chosen = parse.parse_referee_verdict(answer)
    defaulted = parse.REFEREE_VERDICT_RE.match(answer or "") is None
    _log(log, day, beat, step, "referee.verdict",
         [option_id for option_id, _label in options], answer, chosen, defaulted)
    return chosen


def _referee_call_id(fork_id: str, day: int, beat: str, step: int,
                     call_step: int | None) -> str:
    """Harness calls live in a reserved step range, attempt 0."""
    effective = 1000 + step if call_step is None else int(call_step)
    return f"{fork_id}/{day:02d}/{beat}/{effective}/0"


def _named(answer: str, option_ids: Sequence[str]) -> bool:
    match = parse.REFEREE_EVENT_RE.match(answer if isinstance(answer, str) else "")
    return bool(match and match.group(1) in set(option_ids))


__all__ = [
    "SOCIAL_FIXED",
    "secret_label",
    "call_project",
    "call_single",
    "call_social",
    "call_verdict",
    "event_default",
    "event_options",
    "option_lines",
    "social_options",
]
