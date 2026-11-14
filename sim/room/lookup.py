"""The room's lookup: librarian, LOCAL facts, the web cache and the looper.

Contracts 7.10 and decisions-5 P11 and P13.  The function is called when her
free-time action is ``computer``.  It is the only place that calls the
``librarian.query`` and ``librarian.local`` purposes, the run-wide web cache
and (through :func:`sim.world.facts.town_fact`) the town fact store.

Every draw is made through the caller's :class:`Draws`; every state change is
a logged op.  No network module is imported here: the cache owns the fetcher.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Mapping

from sim.core import schema
from sim.core.ops import StateRecorder
from sim.day import parse
from sim.room import room_settings
from sim.room.fetch import FetchRefused
from sim.room.habituation import content_counts, sim_hab
from sim.room.web import resolve
from sim.world.facts import FactContext, town_fact

LOOKUP_CAUSE = "formula:lookup"

WEB_READ = (
    'You typed it in with two fingers. The page that came up is headed '
    '"{title}". You read this much of it:\n\n"{excerpt}"\n\nThe page goes on.'
)
LOCAL_READ = (
    "You typed it in with two fingers. The town's page about {name} says:"
    '\n\n"{fact}"'
)
LOOPER_OFFER = (
    "On a second page, a sale listing: a seller in Łódź offers a lower "
    "looper for the Textima three-thread overlock: {price} zł, sent by post "
    "in three to six days."
)


@dataclass
class LookupOutcome:
    """The read text and the record a computer step produces."""

    read: str = ""
    record: dict[str, Any] | None = None
    offer: dict[str, Any] | None = None
    fetches: list[dict[str, Any]] = field(default_factory=list)


def register_text(index: Mapping[str, Mapping[str, Any]]) -> str:
    """One register line per index entry: ``id: name (alias, alias)`` (P11)."""
    lines: list[str] = []
    for entry_id in sorted(index):
        entry = index[entry_id]
        name = str(entry.get("name", entry_id))
        aliases = [str(alias) for alias in entry.get("aliases") or []]
        suffix = f" ({', '.join(aliases)})" if aliases else ""
        lines.append(f"{entry_id}: {name}{suffix}")
    return "\n".join(lines)


def _call(port: Any, fork_id: str, day: int, beat: str, call_step: int,
          purpose: str, messages: list[dict[str, str]]) -> str:
    call_id = f"{fork_id}/{day:02d}/{beat}/{call_step}/0"
    return port.complete(call_id, purpose, messages)


def _hash(text: str) -> str:
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()


def _same(records: list[Mapping[str, Any]], q: str) -> int:
    return sum(1 for record in records if str(record.get("q", "")) == q)


def _looper_possible(state: Mapping[str, Any]) -> bool:
    project = (state.get("projects") or {}).get("overlock") or {}
    if project.get("status") != "open":
        return False
    flags = (state.get("person") or {}).get("flags") or {}
    return not flags.get("looper_due_day") and not flags.get("looper_bought")


def _looper_wanted(want: str, q: str) -> bool:
    return "looper" in f"{want} {q}".lower()


def _record(day: int, want: str, q: str, k: int, mode: str, url: str,
            title: str, excerpt: str) -> dict[str, Any]:
    return schema.new(
        "LookupRecord",
        day=int(day),
        want=str(want),
        q=str(q),
        k=int(k),
        mode=mode,
        url=str(url),
        title=str(title),
        excerpt_hash=_hash(excerpt) if excerpt else "",
        words=len(str(excerpt).split()) if excerpt else 0,
    )


def looper_price(draws: Any, day: int, step: int,
                 config: Mapping[str, Any] | None = None) -> int:
    """60 to 90 zł from the life draw ``looper_price:{day}`` (P13)."""
    room = room_settings(config)
    low, high = (int(value) for value in room["looper_price_zl"])
    u = draws.life(f"looper_price:{day}", "looper price", beat="free",
                   step=step)
    return low + int(u * (high - low + 1))


def looper_due_day(draws: Any, day: int, step: int,
                   config: Mapping[str, Any] | None = None) -> int:
    """day + 3 to 6 from the life draw ``looper_post:{day}`` (P13)."""
    room = room_settings(config)
    low, high = (int(value) for value in room["looper_post_days"])
    u = draws.life(f"looper_post:{day}", "looper post", beat="free",
                   step=step)
    return int(day) + low + int(u * (high - low + 1))


def run_lookup(
    *,
    state: Mapping[str, Any],
    world: Any,
    cache: Any,
    port: Any,
    log: Any,
    recorder: StateRecorder,
    draws: Any,
    fork_id: str,
    day: int,
    beat: str = "free",
    step: int = 1,
    want: str = "",
    down: bool = False,
    offer_open: bool = False,
) -> LookupOutcome:
    """Run one lookup and append its LookupRecord (contracts 7.10, P11, P13).

    ``down`` is the day's connection-down draw, made once by the caller.
    ``offer_open`` says a looper offer from an earlier step is still open.
    """
    room = room_settings(world.config)
    history = list(state.get("lookups") or [])
    want = str(want or "").strip()
    outcome = LookupOutcome()

    if down:
        q = ""
        k = _same(history, q)
        outcome.read = world.line("nothing", "computer_down")
        outcome.record = _record(day, want, q, k, "down", "", "", "")
        recorder.append("/lookups", outcome.record, LOOKUP_CAUSE)
        return outcome

    query_answer = _call(
        port, fork_id, day, beat, 3000 + step, "librarian.query",
        world.render_prompt("librarian.query", {"want": want}),
    )
    query = parse.parse_librarian_query(query_answer)

    if query == "LOCAL":
        q = "local"
        k = _same(history, q)
        local_answer = _call(
            port, fork_id, day, beat, 4000 + step, "librarian.local",
            world.render_prompt("librarian.local", {
                "her_text": want,
                "options": register_text(getattr(world, "index", {}) or {}),
            }),
        )
        match = parse.parse_librarian_local(
            local_answer, (getattr(world, "index", {}) or {}).keys())
        if match is None:
            outcome.read = world.line("nothing", "computer_no_result")
            outcome.record = _record(day, want, q, k, "none", "", "", "")
            recorder.append("/lookups", outcome.record, LOOKUP_CAUSE)
            return outcome
        entity, attribute = match
        context = FactContext(
            run_dir=world.run_dir, world=world, port=port, log=log,
            fork_id=fork_id, day=day, beat=beat, step=step,
            call_step=5000 + step,
        )
        row = town_fact(context, entity, attribute, want)
        entry = (getattr(world, "index", {}) or {}).get(entity) or {}
        name = str(entry.get("name", entity))
        fact_text = str(row.get("text", ""))
        outcome.read = LOCAL_READ.format(name=name, fact=fact_text)
        outcome.record = _record(day, want, q, k, "local", "", name, fact_text)
        recorder.append("/lookups", outcome.record, LOOKUP_CAUSE)
        return outcome

    q = query
    if not q:
        q = " ".join(want.lower().split()[:8])
    k = _same(history, q)
    prior = [str(record.get("q", "")) for record in history
             if str(record.get("q", "")) not in ("", "local")]
    threshold = float(room["lookup_habit_threshold"])
    habituated = sim_hab(
        q, [{"counts": content_counts(text)} for text in prior[-5:]]) >= threshold

    weights: dict[str, float] | None = None
    max_words = int((world.config["web"])["passage_max_words"])
    if habituated:
        neighbour = float(room["lookup_neighbour_weight"])
        far = float(room["lookup_far_weight"])
        weights = {
            "hit": max(0.0, 1.0 - neighbour - far),
            "neighbour": neighbour,
            "far": far,
        }
        max_words = int(room["lookup_short_words"])

    u_mode = draws.world(f"lib:{q}:{k}", "lookup mode", beat=beat, step=step)
    u_pick = draws.world(f"lib:{q}:{k}:pick", "lookup pick", beat=beat,
                         step=step)
    try:
        result = resolve(cache, q, u_mode, u_pick, weights=weights,
                         max_words=max_words)
    except FetchRefused:
        # A search the live adapter refused; the cache stored the refusal.
        outcome.read = world.line("nothing", "computer_down")
        outcome.record = _record(day, want, q, k, "down", "", "", "")
        recorder.append("/lookups", outcome.record, LOOKUP_CAUSE)
        return outcome

    outcome.fetches = list(result.fetches)
    for entry in outcome.fetches:
        log.write(day, beat, step, "web", entry)

    if result.mode == "none":
        outcome.read = world.line("nothing", "computer_no_result")
        outcome.record = _record(day, want, q, k, "none", "", "", "")
        recorder.append("/lookups", outcome.record, LOOKUP_CAUSE)
        return outcome

    outcome.read = WEB_READ.format(title=result.title, excerpt=result.excerpt)
    outcome.record = _record(day, want, q, k, result.mode, result.url,
                             result.title, result.excerpt)

    if (result.excerpt and not offer_open and _looper_wanted(want, q)
            and _looper_possible(state)):
        price = looper_price(draws, day, step, world.config)
        paragraph = LOOPER_OFFER.format(price=price)
        outcome.read = outcome.read + "\n\n" + paragraph
        outcome.offer = {"price": price, "text": paragraph, "step": int(step)}

    recorder.append("/lookups", outcome.record, LOOKUP_CAUSE)
    return outcome


def apply_buy(state: Mapping[str, Any], recorder: StateRecorder, *,
              price: int, due_day: int) -> None:
    """Take the price from the tin and set the delivery day (P13)."""
    recorder.add("/person/money/tin", -int(price), "formula:buy", lo=0)
    recorder.set("/person/flags/looper_due_day", int(due_day), "formula:buy")


__all__ = [
    "LOCAL_READ",
    "LOOKUP_CAUSE",
    "LOOPER_OFFER",
    "WEB_READ",
    "LookupOutcome",
    "apply_buy",
    "looper_due_day",
    "looper_price",
    "register_text",
    "run_lookup",
]
