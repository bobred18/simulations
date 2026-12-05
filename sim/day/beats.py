"""The seven beats of a day (contracts 4.2 to 4.6)."""

from __future__ import annotations

import re
from datetime import date as date_type, timedelta
from typing import Any, Mapping, Sequence

from sim.core import schema
from sim.core.ops import StateRecorder
from sim.day import effects, parse, referee, slots
from sim.room import answers as room_answers
from sim.room import habituation as habituation_module
from sim.room import lookup as lookup_module
from sim.room import room_settings
from sim.world import index as index_module
from sim.world import projects as projects_module
from sim.world import secrets as secrets_module
from sim.world import select, triggers
from sim.world.world import Draws

RENDER_REASK = "Describe it again with no word for a feeling."


def feeling_hits(text: str, feelings: set[str]) -> list[str]:
    """Whole words of ``feelings.txt`` in ``text`` (I14's scan shape)."""
    hits: list[str] = []
    lowered = str(text or "")
    for word in feelings:
        if re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", lowered,
                     re.IGNORECASE):
            hits.append(word)
    return sorted(hits)

CLOCKS = {
    "wake": "06:40",
    "event": "16:40",
    "social": "17:30",
    "free": "18:10",
    "letter": "20:30",
    "journal": "21:30",
}

SKIP_CALL_CONSTRAINTS = frozenset({"ill", "no_lessons"})


def _clock_add(clock: str, minutes: int) -> str:
    hour, minute = (int(part) for part in clock.split(":", 1))
    total = hour * 60 + minute + minutes
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


class DayRun:
    """One day's mutable working state and the port/log it writes through."""

    def __init__(self, state: Any, world: Any, plan: Mapping[str, Any],
                 log: Any, port: Any, day: int, fork_id: str,
                 valence_start: float, cache: Any = None):
        self.state = state
        self.world = world
        self.plan = plan
        self.log = log
        self.port = port
        self.day = day
        self.fork_id = fork_id
        self.config = world.config
        self.valence_start = float(valence_start)
        self.cache = cache
        # The lookup's text is shown in the next free step's ``read`` slot and
        # then cleared.  Both fields are day-local, never state (B5b).
        self.lookup_read = ""
        self.last_lookup: Any = None
        self.looper_offer: dict[str, Any] | None = None
        self.net_down: bool | None = None
        self.outputs: list[dict[str, Any]] = []
        self.texts: list[dict[str, Any]] = []
        self.shown: set[str] = set()
        self.withdrew = False
        self.went_out = False
        self.draws = Draws(world.root_seed, world.salt(fork_id), log, day)
        self.applied_cards: set[str] = set()
        self.applied_options: set[str] = set()
        self.social_done: set[str] = set()
        self.social_queue: list[str] = []
        self.next_social: dict[str, Any] | None = None
        self.current_social_cards: list[dict[str, Any]] = []
        self.current_social_person: str | None = None
        self.current_gates: dict[str, str] = {}
        self.social_scene = 0
        self.card_call_seq = 0

    # -- helpers ---------------------------------------------------------
    def rec(self, beat: str, step: int = 0) -> StateRecorder:
        return StateRecorder(self.state, self.log, day=self.day, beat=beat, step=step)

    def note(self, beat: str, step: int, payload: dict[str, Any]) -> None:
        self.log.write(self.day, beat, step, "note", payload)

    def append_file(self, name: str, text: str, cause: str, beat: str,
                    step: int = 0) -> None:
        if not text:
            return
        rec = self.rec(beat, step)
        current = self.state["person"]["files"].get(name, "")
        joined = (current.rstrip() + "\n" + text).strip() if current else text
        rec.set(f"/person/files/{name}", joined, cause)

    def current_slots(self) -> dict[str, str]:
        return slots.base_slots(self.world)

    def person_call(self, purpose: str, beat: str, step: int,
                    extra: Mapping[str, Any], parser: Any,
                    offers: Sequence[str] | None = None,
                    fallback: Any = None) -> parse.ParseResult:
        values = self.current_slots()
        values.update(extra)
        messages = self.world.render_prompt(purpose, values)
        return parse.call_with_reask(
            self.port, self.log,
            fork_id=self.fork_id, day=self.day, beat=beat, step=step,
            purpose=purpose, messages=messages, parser=parser,
            offers=offers, fallback=fallback,
        )

    def output(self, clock: str, beat: str, text: str, *, record: bool = True,
               ref: Any = None, kind: str = "beat", label: str | None = None,
               card_id: Any = None, had_effect: bool = False,
               routine_no_card: bool = False, words: str | None = None,
               pupils: Any = None) -> None:
        text = (text or "").strip()
        if not text:
            return
        entry: dict[str, Any] = {"time": clock, "beat": beat, "text": text}
        if words:
            entry["words"] = words
        self.outputs.append(entry)
        if record:
            self.record_text(clock, beat, text, ref=ref, kind=kind,
                             label=label, card_id=card_id,
                             had_effect=had_effect,
                             routine_no_card=routine_no_card, pupils=pupils)

    def record_text(self, clock: str, beat: str, text: str, *, ref: Any = None,
                    kind: str = "beat", label: str | None = None,
                    card_id: Any = None, had_effect: bool = False,
                    routine_no_card: bool = False, who: str | None = None,
                    speaker: str | None = None, pupils: Any = None) -> None:
        text = (text or "").strip()
        if not text:
            return
        if label is None:
            label = f"{clock}, at home, her words"
        entry = {
            "tid": f"t{len(self.texts) + 1}",
            "kind": kind,
            "ref": str(ref) if ref is not None else "",
            "label": label,
            "beat": beat,
            "card_id": card_id,
            "had_effect": bool(had_effect),
            "routine_no_card": bool(routine_no_card),
            "text": text,
        }
        if who is not None:
            entry["who"] = who
        if speaker is not None:
            entry["speaker"] = speaker
        if pupils:
            # The block's lessons, so the night counts a lesson with a main
            # person as contact (others.contact_text; session 8 review).
            entry["pupils"] = [dict(item) for item in pupils]
        self.texts.append(entry)

    def _people_slot(self) -> str:
        return ""

    def _places_slot(self, names: Sequence[Any] | None = None,
                     limit: int = 2) -> str:
        return slots.places(self.world, names or [], limit=limit)

    def _recall(self, beat: str, step: int = 0,
                situation: Mapping[str, Any] | None = None) -> str:
        picks = slots.recall_for_beat(
            self.state, beat, self.day, self.plan, self.world,
            situation=situation, draws=self.draws, shown=self.shown,
            step=step, withdrew=self.withdrew,
        )
        if picks:
            from sim.night.recall import apply_recall

            apply_recall(self.state, picks, self.day, self.log, beat, step,
                         self.config)
        return slots.render_recall(picks, self.day, self.plan)

    # -- cards placed by plan_day ---------------------------------------
    @staticmethod
    def _cards_text(cards: Sequence[Mapping[str, Any]]) -> str:
        return "\n\n".join(str(card.get("text", "")) for card in cards if card)

    def _cards_for_block(self, block: Mapping[str, Any]) -> list[dict[str, Any]]:
        return slots.block_cards(self.world, block)

    def _bump_use(self, card: Mapping[str, Any], beat: str, step: int) -> None:
        card_id = str(card["id"])
        use = self.state["deck_use"].get(card_id, {})
        self.rec(beat, step).set(f"/deck_use/{card_id}", {
            "uses": int(use.get("uses", 0)) + 1,
            "last_day": self.day,
        }, f"card:{card_id}")

    def _queue_social(self, actions: Sequence[Mapping[str, Any]]) -> None:
        for action in actions:
            body = action.get("social_now") if isinstance(action, dict) else None
            if not isinstance(body, dict):
                continue
            who = body.get("who")
            if not isinstance(who, str) or who not in self.world.people:
                continue
            if who in self.social_done or who in self.social_queue:
                continue
            self.social_queue.append(who)

    def _apply_followups(self, card: Mapping[str, Any], beat: str,
                         step: int) -> None:
        for followup in card.get("followups") or []:
            target = followup.get("card_id")
            after_days = int(followup.get("after_days", 0))
            p = float(followup.get("p", 1.0))
            if not target:
                continue
            u = self.draws.life(
                f"followup:{card['id']}:{target}", "followup", beat=beat, step=step)
            if u < p:
                self.rec(beat, step).append("/scheduled", {
                    "card_id": target,
                    "day": self.day + after_days,
                }, f"card:{card['id']}")

    def _apply_card_level(self, card: Mapping[str, Any], beat: str, step: int,
                          *, queue_social: bool = True) -> None:
        card_id = str(card["id"])
        if card_id in self.applied_cards:
            return
        actions = effects.apply_card(
            self.state, card, rec=self.rec(beat, step), config=self.config,
            drawer=self.draws, beat=beat, step=step, world=self.world)
        self.applied_cards.add(card_id)
        self._deliver_letter(card_id, beat, step)
        self._bump_use(card, beat, step)
        self._apply_followups(card, beat, step)
        if queue_social:
            self._queue_social(actions)

    def _deliver_letter(self, card_id: str, beat: str, step: int) -> None:
        """A delivery card shown with its letter file appends the record."""
        mapping = (self.config.get("letters") or {}).get("cards") or {}
        letter_id = mapping.get(card_id)
        if not letter_id:
            return
        if any(str(item.get("id")) == letter_id
               for item in self.state.get("letters", [])):
            return
        text = self.world.letter_text(letter_id)
        if not text:
            self.note(beat, step, {"what": "letter_missing", "id": letter_id})
            return
        record = schema.new(
            "LetterRecord",
            **{"id": letter_id, "from": "jakub",
               "delivered_day": self.day, "read_day": None,
               "reply_day": None, "reply_text": ""},
        )
        self.rec(beat, step).append("/letters", record, f"card:{card_id}")

    def _apply_card_option(self, card: Mapping[str, Any], beat: str, step: int,
                           her_text: str, *, queue_social: bool = True) -> None:
        card_id = str(card["id"])
        if card_id in self.applied_options or not card.get("options"):
            return
        options = referee.event_options(card)
        default_id = referee.event_default(card) or options[0][0]
        self.card_call_seq += 1
        chosen = referee.call_single(
            self.port, self.log, self.world,
            fork_id=self.fork_id, day=self.day, beat=beat, step=step,
            purpose="referee.event",
            slots={
                "situation": str(card.get("text", "")),
                "her_text": her_text or "",
                "options": referee.option_lines(options),
            },
            options=options, default_id=default_id,
            call_step=2000 + self.card_call_seq,
        )
        actions = effects.apply_option(
            self.state, card, chosen, rec=self.rec(beat, step),
            config=self.config, drawer=self.draws, beat=beat, step=step,
            world=self.world)
        self.applied_options.add(card_id)
        if queue_social:
            self._queue_social(actions)

    def _apply_planned_cards(self, cards: Sequence[Mapping[str, Any]], beat: str,
                             step: int, her_text: str,
                             *, queue_social: bool = True) -> None:
        for card in cards:
            self._apply_card_level(card, beat, step, queue_social=queue_social)
            self._apply_card_option(card, beat, step, her_text,
                                    queue_social=queue_social)

    # -- 1. wake ---------------------------------------------------------
    def wake(self) -> None:
        today = slots.today(self.state, self.plan, self.world, CLOCKS["wake"],
                            shift=True)
        wake_cards = [self.world.deck_by_id[card_id]
                      for card_id in self.plan.get("wake_cards", [])
                      if card_id in self.world.deck_by_id]
        if wake_cards:
            today = (today + "\n\n" + self._cards_text(wake_cards)).strip()
        extra = {
            "preoccupations": slots.preoccupations(self.state, self.day, self.world),
            "today": today,
            "calendar": slots.calendar(self.state, self.plan, self.world, self.day),
            "consequences": slots.consequences(self.state, self.day),
            "dream": slots.dream(self.state),
            "recall": self._recall("wake"),
        }
        result = self.person_call("person.wake", "wake", 0, extra, parse.parse_wake)
        fields = result.fields
        if fields.get("notes"):
            self.append_file("morning_notes", fields["notes"], "formula:file_write",
                             "wake", 0)
        self.output(CLOCKS["wake"], "wake", fields.get("prose", ""),
                    ref=result.call_id,
                    label=f"{CLOCKS['wake']}, at home, her words")
        self._apply_planned_cards(wake_cards, "wake", 0,
                                  fields.get("prose", ""))

    # -- 2. routine ------------------------------------------------------
    def routine(self) -> None:
        for block_index, block in enumerate(self.plan.get("routine", [])):
            self._routine_block(block_index, block)

    @staticmethod
    def _card_adds_pupil(card: Mapping[str, Any]) -> bool:
        return any(
            isinstance(effect, dict) and isinstance(effect.get("pupil"), dict)
            and effect["pupil"].get("add")
            for effect in card.get("effects", [])
        )

    def _apply_exams(self, block: Mapping[str, Any], beat: str, step: int) -> None:
        for record in block.get("exams", []):
            pupil_id = record["pupil_id"]
            pupil = self.state["pupils"].get(pupil_id)
            if pupil is None:
                continue
            index = next(
                (position for position, exam in enumerate(pupil.get("exams", []))
                 if exam.get("date") == record["date"]
                 and exam.get("result") is None), None)
            if index is None:
                continue
            rec = self.rec(beat, step)
            rec.set(f"/pupils/{pupil_id}/exams/{index}/result",
                    record["result"], "dated:exam")
            if record["result"] == "pass":
                rec.set(f"/pupils/{pupil_id}/status", "passed", "dated:exam")
            else:
                try:
                    date = (date_type.fromisoformat(record["date"])
                            + timedelta(days=21))
                except ValueError:
                    continue
                rec.append(f"/pupils/{pupil_id}/exams", schema.new(
                    "PupilExam", date=date.isoformat(), time=record["time"],
                    result=None), "dated:exam")

    def _routine_block(self, block_index: int, block: Mapping[str, Any]) -> None:
        clock = str(block.get("time", "07:00"))
        cards = self._cards_for_block(block)
        # An arrival needs the pupil in state before the pupils slot is built.
        for card in cards:
            if self._card_adds_pupil(card):
                self._apply_card_level(card, "routine", block_index)
        for entry in block.get("pupils", []):
            card_id = entry.get("arrival_card")
            if card_id and card_id in self.world.deck_by_id:
                self._apply_card_level(
                    self.world.deck_by_id[card_id], "routine", block_index)
        self._apply_exams(block, "routine", block_index)
        situation = {
            "people": [entry["id"] for entry in block.get("pupils", [])],
            "places": [block["place"]] if block.get("place") else [],
            "text": "",
        }
        today = slots.today(self.state, self.plan, self.world, clock)
        hour_card_ids = {
            str(card["id"]) for group in
            slots.hour_cards(self.world, block).values() for card in group}
        event_cards = [card for card in cards
                       if str(card["id"]) not in hour_card_ids]
        if block.get("car") == "i20":
            today += "\nYou drive the i20."
        if self.plan.get("patryk_line") and block_index == 0:
            today += "\n" + self.plan["patryk_line"]
        for record in block.get("cancellations", []):
            today += "\n" + record["line"]
        extra = {
            "today": today,
            "consequences": slots.consequences(self.state, self.day),
            "places": self._places_slot(situation["places"], 2),
            "pupils": slots.pupils(self.state, self.world, block, self.day,
                                   plan=self.plan, draws=self.draws),
            "people": self._people_slot(),
            "event": self._cards_text(event_cards),
            "recall": self._recall("routine", block_index, situation),
            "earlier_today": slots.earlier_today(self.outputs),
        }
        result = self.person_call("person.routine", "routine", block_index, extra,
                                  parse.parse_routine)
        fields = result.fields
        rec = self.rec("routine", block_index)
        if fields.get("notes"):
            self.append_file("morning_notes", fields["notes"],
                             "formula:file_write", "routine", block_index)
        for name, text in (fields.get("writes") or {}).items():
            self.append_file(name, text, "formula:file_write", "routine", block_index)
        for report in fields.get("bad_writes") or []:
            self.note("routine", block_index, {"bad_write_marker": report})
        taught = [
            entry["id"] for entry in block.get("pupils", [])
            if entry["id"] in self.state["pupils"]
            and self.state["pupils"][entry["id"]].get("status") == "active"
        ]
        # contracts 4.2: referee.verdict only after a pupil's FIRST lesson.
        first_lesson = {
            pupil_id for pupil_id in taught
            if int(self.state["pupils"][pupil_id].get("hours", 0)) == 0
        }
        for pupil_id in taught:
            rec.add(f"/pupils/{pupil_id}/hours", 1, "dated:lesson")
            rec.add("/person/body/hours_driven", 1, "dated:lesson")
        verdicts = {
            item["pupil_id"] for item in self.state["person"]["pupil_notebook"]
        }
        for index, pupil_id in enumerate(taught):
            if pupil_id in verdicts or pupil_id not in first_lesson:
                continue
            verdict = referee.call_verdict(
                self.port, self.log, self.world,
                fork_id=self.fork_id, day=self.day, beat="routine",
                step=block_index, pupil_name=self.world.pupil_name(pupil_id),
                her_text=fields.get("prose", ""),
                call_step=1000 + block_index * 10 + index,
            )
            if verdict != "none":
                record = schema.new(
                    "Verdict",
                    pupil_id=pupil_id,
                    day=self.day,
                    verdict=verdict,
                    exams=[],
                )
                self.rec("routine", block_index).append(
                    "/person/pupil_notebook", record, "formula:verdict")
                verdicts.add(pupil_id)
        self.output(clock, "routine", fields.get("prose", ""),
                    ref=result.call_id,
                    label=f"{clock}, {block.get('place') or 'at home'}, her words",
                    routine_no_card=True,
                    words=("the day" if slots.day_off(self.plan) else None),
                    pupils=[{"id": str(entry.get("id")),
                             "time": str(entry.get("time") or "")}
                            for entry in block.get("pupils", [])
                            if entry.get("id")])
        self._apply_planned_cards(cards, "routine", block_index,
                                  fields.get("prose", ""))

    # -- 3. event --------------------------------------------------------
    def event(self) -> None:
        card_id = self.plan.get("event")
        if not card_id:
            return
        card = self.world.deck_by_id.get(card_id)
        if card is None:
            return
        event_text = slots.event(card)
        situation = {
            "people": list(card.get("people") or []),
            "places": list(card.get("places") or []),
            "text": event_text,
        }
        extra = {
            "today": slots.today(self.state, self.plan, self.world, CLOCKS["event"]),
            "consequences": slots.consequences(self.state, self.day),
            "event": event_text,
            "people": slots.people(self.state, self.world, card.get("people"),
                                   plan=self.plan, day=self.day),
            "places": self._places_slot(situation["places"], 2),
            "recall": self._recall("event", 0, situation),
            "earlier_today": slots.earlier_today(self.outputs),
        }
        result = self.person_call("person.event", "event", 0, extra,
                                  parse.parse_event)
        prose = result.fields.get("prose", "")
        self._apply_card_level(card, "event", 0)
        self._apply_card_option(card, "event", 0, prose)
        place = (card.get("places") or ["out"])[0]
        self.output(CLOCKS["event"], "event", prose,
                    ref=result.call_id,
                    label=f"{CLOCKS['event']}, {place}, her words",
                    card_id=card_id,
                    had_effect=bool(card.get("effects") or card.get("options")))

    # -- 4. social -------------------------------------------------------
    def maybe_withdraw(self) -> None:
        social = self.plan.get("social")
        if not social or not self.plan.get("event"):
            return
        moved = self.valence_start - float(self.state["person"]["mood"]["valence"])
        if moved < 0.15:
            return
        if select.withdrawal(self.state, self.day, self.draws, self.config):
            self.withdrew = True

    def social(self) -> None:
        social = None
        if self.social_queue:
            who = self.social_queue.pop(0)
            if who not in self.social_done:
                person = self.world.people.get(who, {})
                social = {
                    "who": who,
                    "opener": "they speak first",
                    "where": select.person_where(person, "now") or "the street",
                    "when": "now",
                    "cards": [],
                    "source": "social_now",
                }
        if social is None:
            social = self.plan.get("social")
        if not social or self.withdrew:
            return
        other_id = social["who"]
        if other_id in self.social_done:
            return
        person = self.world.people.get(other_id)
        if person is None:
            return
        cards = [self.world.deck_by_id[card_id]
                 for card_id in social.get("cards", [])
                 if card_id in self.world.deck_by_id]
        self.current_social_cards = cards
        self.current_social_person = other_id
        self.current_gates = secrets_module.gate_for(
            self.state, self.world, self.draws, self.day, other_id,
            beat="social", step=0)
        she_opens = social.get("opener") == "she speaks first"
        base_step = self.social_scene * 10
        self.social_scene += 1
        turns: list[dict[str, str]] = []
        order = ["her", "them"] if she_opens else ["them", "her"]
        referee_done = False
        texts_start = len(self.texts)
        recall_text = self._recall(
            "social", base_step,
            {"people": [other_id],
             "places": [social["where"]] if social.get("where") else [],
             "text": self._cards_text(cards)})
        for exchange in range(4):
            for speaker in order:
                if speaker == "them":
                    step = base_step + exchange * 2 + 1
                    result = self._other_call(other_id, person, social, turns,
                                              step, she_opens)
                else:
                    step = base_step + exchange * 2
                    result = self._her_social_call(other_id, social, turns, step,
                                                   she_opens, recall_text)
                if result.fields.get("text"):
                    turns.append({
                        "speaker": speaker,
                        "text": result.fields["text"],
                    })
                    if speaker == "them":
                        self.record_text(
                            CLOCKS["social"], "social", result.fields["text"],
                            ref=result.call_id, kind="said",
                            label=f"{self.world.person_name(other_id)}'s words",
                            who=other_id, speaker="them")
                    else:
                        self.record_text(
                            CLOCKS["social"], "social", result.fields["text"],
                            ref=result.call_id, kind="beat",
                            label=(f"{CLOCKS['social']}, "
                                   f"{social.get('where', 'the street')}, "
                                   "her words"),
                            who=other_id, speaker="her")
                if result.fields.get("cut"):
                    self.note("social", step, {"cut_speaker_label": True})
                if result.fields.get("ended"):
                    referee_done = True
                    break
            if referee_done:
                break
        applied = self._social_referee(other_id, social, turns, she_opens,
                                       base_step)
        for entry in self.texts[texts_start:]:
            entry["outcomes"] = list(applied)
            if applied:
                entry["had_effect"] = True
        her_text = "\n".join(
            turn["text"] for turn in turns if turn["speaker"] == "her"
        )
        self._apply_planned_cards(cards, "social", base_step, her_text,
                                  queue_social=False)
        self._after_scene(other_id, person, turns, len(turns) // 2, applied)
        self.social_done.add(other_id)
        self.current_social_cards = []
        self.current_social_person = None
        self.current_gates = {}
        self.output(CLOCKS["social"], "social", her_text, record=False)

    def _after_scene(self, other_id: str, person: Mapping[str, Any],
                     turns: Sequence[Mapping[str, Any]], exchanges: int,
                     applied: Sequence[str]) -> None:
        """Contact, the scene trigger, and the triggers of the outcomes."""
        rec = self.rec("social", 0)
        in_person = str((person.get("availability") or {}).get("pattern")) != "phone_only"
        triggers.fire_scene(self.state, self.world, rec, self.log, self.day,
                            other_id, in_person=in_person,
                            exchanges=exchanges, without=applied,
                            draws=self.draws)
        if turns:
            rec.set(f"/others/{other_id}/last_contact_day", self.day,
                    "formula:contact")
            relationship = self.state["person"]["relationships"].get(other_id)
            if isinstance(relationship, dict):
                if "last_contact_day" in relationship:
                    rec.set(f"/person/relationships/{other_id}/last_contact_day",
                            self.day, "formula:contact")
                if "last_contact_kind" in relationship:
                    rec.set(f"/person/relationships/{other_id}/last_contact_kind",
                            "in_person" if in_person else "call",
                            "formula:contact")

    def _scene(self, social: Mapping[str, Any], she_opens: bool,
               perspective: str) -> str:
        base = f"[{social.get('where', 'the street')}, {social.get('when', 'the evening')}."
        if perspective == "her":
            if she_opens:
                return base + " You speak first.]"
            return base + "]"
        if she_opens:
            return base + " Dorota speaks first.]"
        return base + " You speak first.]"

    def _other_slots(self, other_id: str, person: Mapping[str, Any],
                     social: Mapping[str, Any], turns: list[dict[str, str]],
                     she_opens: bool) -> dict[str, str]:
        scene = self._scene(social, she_opens, "them")
        return {
            # The real other template is ``{o_life}{o_talk}``: the two slots
            # carry their own paragraph break.
            "o_life": slots.fit_items([(1.0, person.get("life", ""))], 300) + "\n\n",
            "o_talk": slots.fit_items([(1.0, person.get("talk", ""))], 200),
            "o_state": slots.other_state(self.state, self.world, other_id,
                                         self.day, gates=self.current_gates),
            "o_memory": slots.other_memory(self.state, self.world, other_id,
                                           self.day, self.plan),
            "scene": slots.fit_items([(1.0, scene)], slots.BUDGET["scene"]),
            "conversation": slots.conversation(
                turns, "", perspective="other", world=self.world,
                other_id=other_id),
        }

    def _other_call(self, other_id: str, person: Mapping[str, Any],
                    social: Mapping[str, Any], turns: list[dict[str, str]],
                    step: int, she_opens: bool) -> parse.ParseResult:
        purpose = f"other.{other_id}"
        extra = self._other_slots(other_id, person, social, turns, she_opens)
        values = self.current_slots()
        values.update(extra)
        messages = self.world.render_prompt(purpose, values)
        leak_line = self.world.line("reask", "leak")
        texts = {str(secret["id"]): str(secret.get("text", ""))
                 for secret in person.get("secrets", [])}

        def after(text: str, _result: parse.ParseResult, attempt: int) -> str | None:
            hits = secrets_module.tell_hits(text, person, self.current_gates)
            if not hits:
                return None
            if attempt == 0:
                secret_id, _tell = hits[0]
                return leak_line.format(secret_text=texts.get(secret_id, ""))
            for secret_id, tell in hits:
                self.note("social", step, {
                    "what": "leak",
                    "who": other_id,
                    "secret": secret_id,
                    "tell": tell,
                })
            return None

        return parse.call_with_reask(
            self.port, self.log,
            fork_id=self.fork_id, day=self.day, beat="social", step=step,
            purpose=purpose, messages=messages, parser=parse.parse_other,
            after=after,
        )

    def _her_social_call(self, other_id: str, social: Mapping[str, Any],
                         turns: list[dict[str, str]], step: int,
                         she_opens: bool, recall_text: str) -> parse.ParseResult:
        conversation = slots.conversation(
            turns, self._scene(social, she_opens, "her"), perspective="her",
            world=self.world, other_id=other_id)
        extra = {
            "today": slots.today(self.state, self.plan, self.world, CLOCKS["social"]),
            "people": slots.people(self.state, self.world, [other_id],
                                   plan=self.plan, day=self.day),
            "places": self._places_slot(
                [social["where"]] if social.get("where") else [], 1),
            "event": self._cards_text(self.current_social_cards),
            "recall": recall_text,
            "earlier_today": slots.earlier_today(self.outputs),
            "conversation": conversation,
        }
        return self.person_call("person.social", "social", step, extra,
                                parse.parse_social)

    def _social_referee(self, other_id: str, social: Mapping[str, Any],
                        turns: list[dict[str, str]], she_opens: bool,
                        step: int = 0) -> list[str]:
        if not turns:
            return []
        options = referee.social_options(self.state, self.world, other_id, self.config)
        conversation = slots.conversation(
            turns, self._scene(social, she_opens, "her"), perspective="her",
            world=self.world, other_id=other_id)
        chosen = referee.call_social(
            self.port, self.log, self.world,
            fork_id=self.fork_id, day=self.day, beat="social", step=step,
            slots={"conversation": conversation,
                   "options": referee.option_lines(options)},
            options=options,
        )
        rec = self.rec("social", step)
        applied: list[str] = []
        for outcome in chosen:
            if outcome == "nothing":
                continue
            if effects.apply_social_outcome(
                    self.state, outcome, other_id, rec=rec, config=self.config,
                    day=self.day):
                applied.append(outcome)
        triggers.fire_outcomes(self.state, self.world, rec, self.log, self.day,
                               other_id, chosen, draws=self.draws)
        triggers.fire_secret_told(self.state, self.world, rec, self.log,
                                  self.day, draws=self.draws)
        return applied

    # -- 5. free time ----------------------------------------------------
    def free_time(self) -> None:
        steps = int(self.plan.get("free_time", {}).get("steps", 0))
        free_config = self.config.get("free_time") or {}
        energy_cost = float(free_config.get("energy_cost", 0.08))
        stop_below = float(free_config.get("stop_below", 0.15))
        answer_text = ""
        previous_action = None
        for step in range(1, steps + 1):
            energy = float(self.state["person"]["mood"]["energy"])
            if energy < stop_below:
                break
            offers = self._offers(step)
            keys = [offer["key"] for offer in offers]
            room_text = slots.room(offers)
            clock = _clock_add(CLOCKS["free"], 30 * (step - 1))
            project_id = None
            if previous_action and previous_action.startswith("project:"):
                project_id = previous_action.split(":", 1)[1]
            # The lookup's text is shown once, on the step after the computer.
            read_text = self.lookup_read
            self.lookup_read = ""
            if step == 1:
                situation = {
                    "people": [],
                    "places": [],
                    "text": "\n".join(
                        str(item.get("text", ""))
                        for item in self.state["person"].get("preoccupations", [])
                    ) + "\n" + room_text,
                }
            elif project_id:
                situation = {
                    "people": [],
                    "places": [],
                    "text": f"{project_id}\n"
                            f"{slots.files(self.state, project_id)}",
                }
            else:
                situation = None
            extra = {
                "preoccupations": slots.preoccupations(self.state, self.day, self.world),
                "today": slots.today(self.state, self.plan, self.world, clock,
                                     shift=True, at_home=True),
                "room": room_text,
                "answer": slots.answer(answer_text),
                "read": slots.read(read_text),
                "files": slots.files(self.state, project_id),
                "event": "",
                "recall": self._recall("free", step, situation),
                "earlier_today": slots.earlier_today(self.outputs, form="free"),
            }
            free_cards: list[dict[str, Any]] = []
            if step == 1:
                for card_id in self.plan.get("free_time", {}).get("cards", []):
                    card = self.world.deck_by_id.get(card_id)
                    if card is not None:
                        free_cards.append(card)
                extra["event"] = self._cards_text(free_cards)
            fallback = self._free_fallback(offers, step)
            result = self.person_call(
                "person.free", "free", step, extra,
                parse.parser_for("person.free", keys), offers=keys,
                fallback=fallback,
            )
            fields = result.fields
            action = fields.get("action")
            prose = fields.get("prose", "")
            lookup_want = fields.get("lookup") or ""
            note_text = fields.get("notes") or (prose if action == "notes" else "")
            if note_text:
                self.append_file("morning_notes", note_text,
                                 "formula:file_write", "free", step)
            for name, text in (fields.get("writes") or {}).items():
                self.append_file(name, text, "formula:file_write", "free", step)
            if lookup_want:
                self.note("free", step, {"lookup_wanted": lookup_want})
            before_outputs = len(self.outputs)
            self.output(clock, "free", prose, ref=result.call_id,
                        label=f"{clock}, at home, her words")
            if step == 1:
                self._apply_planned_cards(free_cards, "free", step, prose)
            rec = self.rec("free", step)
            rec.add("/person/mood/energy", -energy_cost, "formula:energy_per_step",
                    lo=0.0, hi=1.0)
            level = habituation_module.update(
                rec, self.state, action, prose, self.day, step, self.config)
            self.last_lookup = None
            answer_text = self._step_answer(action, step, prose, lookup_want,
                                            level)
            self._record_free_step(before_outputs, clock, action, prose,
                                   lookup_want, note_text, answer_text)
            previous_action = action
            self._buy_step(step, prose)
            if action == "bed":
                break

    def _plain_name(self, action: str | None) -> str:
        """What she turned to, in plain words (prompts.md B.1, form 2)."""
        action = str(action or "")
        if action.startswith("project:"):
            project_id = action.split(":", 1)[1]
            if project_id == "overlock":
                return "the overlock"
            spec = self.world.projects.get(project_id) or {}
            return str(spec.get("title") or spec.get("name") or project_id)
        if action.startswith("go:"):
            place_id = action.split(":", 1)[1]
            entry = (getattr(self.world, "index", {}) or {}).get(place_id) or {}
            return str(entry.get("name") or place_id)
        names = {"notes": "the pad", "radio": "the radio", "shelf": "the shelf",
                 "phone": "the phone", "window": "the window",
                 "computer": "the computer", "tv": "the television",
                 "bed": "bed"}
        return names.get(action, action)

    def _record_free_step(self, before: int, clock: str, action: str | None,
                          prose: str, lookup: str, note: str,
                          answer: str) -> None:
        """Keep each free step's data for ``earlier_today`` (forms 2 and 3)."""
        del self.outputs[before:]
        entry: dict[str, Any] = {
            "time": clock, "beat": "free", "text": (prose or "").strip(),
            "step": True, "key": str(action or ""),
            "name": self._plain_name(action), "answer": answer or "",
            "lookup": lookup or "", "note": note or "",
        }
        outcome = self.last_lookup
        if outcome is not None:
            record = outcome.record or {}
            if (record.get("mode") not in ("down", "none", None)
                    and record.get("title")):
                entry["title"] = str(record["title"])
            else:
                entry["answer"] = outcome.read
        self.outputs.append(entry)

    def _step_answer(self, action: str | None, step: int, prose: str,
                     lookup: str = "", level: str = "full") -> str:
        """The world's answer for the next free-time step."""
        if action and action.startswith("project:"):
            return self._project_step(action.split(":", 1)[1], step, prose)
        if action and action.startswith("go:"):
            answer = self._go_step(action.split(":", 1)[1], step)
            if answer:
                # After the step that goes out she is home again: the next
                # step's offers are the room's (contracts 4.5).
                self.went_out = True
            return answer
        return self._room_step(action, step, prose, lookup, level)

    # -- 5a. the room's own answers (B5b) --------------------------------
    def _room_step(self, action: str | None, step: int, prose: str,
                   lookup: str, level: str) -> str:
        if action == "computer":
            outcome = self._lookup_step(step, prose, lookup)
            self.lookup_read = outcome.read
            self.last_lookup = outcome
            return ""
        if action == "radio":
            return room_answers.radio_answer(
                self.world, self.draws, self.day, step, level, self.config)
        if action == "shelf":
            return room_answers.shelf_answer(
                self.state, self.world, self.draws, self.day, step, level,
                self.config)
        if action == "window":
            variation = self._variation_text("home", step)
            return room_answers.window_answer(
                self.plan, variation, level, self.config)
        if action == "tv":
            return room_answers.tv_line(self.plan)
        return room_answer(action, self.state, self.plan, self.world)

    def _lookup_step(self, step: int, prose: str,
                     lookup: str) -> lookup_module.LookupOutcome:
        cache = self._web_cache()
        room = room_settings(self.config)
        if self.net_down is None:
            u = self.draws.world(f"net_down:{self.day}", "connection down",
                                 beat="free", step=step)
            self.net_down = u < float(room["connection_down_p"])
        want = lookup or prose
        outcome = lookup_module.run_lookup(
            state=self.state, world=self.world, cache=cache, port=self.port,
            log=self.log, recorder=self.rec("free", step), draws=self.draws,
            fork_id=self.fork_id, day=self.day, beat="free", step=step,
            want=want, down=bool(self.net_down),
            offer_open=self.looper_offer is not None,
        )
        if outcome.offer is not None:
            self.looper_offer = outcome.offer
        return outcome

    def _web_cache(self) -> Any:
        if self.cache is not None:
            return self.cache
        from sim.room.cache import WebCache
        from sim.room.fetch import NoNetwork
        from sim.room.search import ShelfFetcher, ShelfSearch

        self.cache = WebCache(
            self.world.run_dir,
            ShelfSearch(self.world.shelf, self.config),
            ShelfFetcher(self.world.shelf, self.config),
            live=True, config=self.config)
        return self.cache

    def _buy_step(self, step: int, prose: str) -> None:
        """A later free step with a looper offer open asks the referee (P13)."""
        offer = self.looper_offer
        if not offer or step <= int(offer.get("step", 0)):
            return
        tin = (self.state.get("person") or {}).get("money", {}).get("tin", 0)
        if float(tin) < int(offer["price"]):
            # Not enough in the tin: no referee call, nothing bought (Opus,
            # B5b review; apply_buy would otherwise clamp the tin at 0).
            return
        options = [
            ("looper", "the lower looper for the Textima"),
            ("no", "she does not buy it"),
        ]
        chosen = referee.call_single(
            self.port, self.log, self.world,
            fork_id=self.fork_id, day=self.day, beat="free", step=step,
            purpose="referee.buy",
            slots={
                "situation": str(offer.get("text", "")),
                "her_text": prose,
                "options": referee.option_lines(options),
            },
            options=options, default_id="no", call_step=6000 + step,
        )
        if chosen != "looper":
            return
        due_day = lookup_module.looper_due_day(
            self.draws, self.day, step, self.config)
        lookup_module.apply_buy(
            self.state, self.rec("free", step),
            price=int(offer["price"]), due_day=due_day)
        self.looper_offer = None
        self.note("free", step, {
            "what": "looper_bought",
            "price": int(offer["price"]),
            "due_day": due_day,
        })

    def _project_step(self, project_id: str, step: int, prose: str) -> str:
        spec = self.world.projects.get(project_id)
        record = self.state.get("projects", {}).get(project_id)
        if not isinstance(spec, dict) or not isinstance(record, dict):
            return ""
        if record.get("status") != "open":
            return ""
        actions = spec.get("actions") or []
        if not actions:
            # The notebook hours: her text goes to the file, no referee call.
            return ""
        options = [(str(action["id"]), str(action["label"]))
                   for action in actions]
        chosen = referee.call_project(
            self.port, self.log, self.world,
            fork_id=self.fork_id, day=self.day, beat="free", step=step,
            situation=str(spec.get("situation", "")), her_text=prose,
            options=options, call_step=1000 + step,
        )
        by_id = {str(action["id"]): action for action in actions}
        recorder = self.rec("free", step)
        lines: list[str] = []
        for action_id in chosen:
            action = by_id.get(action_id)
            if action is None:
                continue
            alternative = projects_module.alternatives_met(
                action, self.state, self.world, project_id, self.day,
                draws=self.draws)
            if alternative is None:
                result = str(action.get("unmet", ""))
            else:
                result = projects_module.apply_action(
                    self.state, self.world, self.draws, recorder, project_id,
                    action, alternative, self.day, step)
            projects_module.append_try(recorder, project_id, self.day,
                                       action_id, result)
            if result:
                lines.append(result)
            if projects_module.is_solved(record):
                lines.extend(projects_module.solve(
                    self.state, recorder, project_id, spec))
                break
        if not lines:
            return projects_module.DEFAULT_ANSWER
        return " ".join(lines)

    def _variation_text(self, place_id: str, step: int) -> str:
        for card_id in self.plan.get("variations", []):
            card = self.world.deck_by_id.get(card_id)
            if card is None:
                continue
            if place_id in (card.get("places") or []):
                self._bump_use(card, "free", step)
                return str(card.get("text", ""))
        return ""

    def _go_step(self, place_id: str, step: int) -> str:
        entry = (self.world.index or {}).get(place_id)
        if not isinstance(entry, dict):
            return ""
        variation = self._variation_text(place_id, step)
        clock = _clock_add(CLOCKS["free"], 30 * (step - 1))
        weather_line = str((self.plan.get("weather") or {}).get("line", ""))
        messages = self.world.render_prompt("world.render", {
            "place_card": str(entry.get("card", "")),
            "variation_card": variation,
            "weather": weather_line,
            "time": clock,
        })
        call_step = 1000 + step
        call_id = f"{self.fork_id}/{self.day:02d}/free/{call_step}/0"
        answer = self.port.complete(call_id, "world.render", messages)
        hits = feeling_hits(answer, self.world.feelings)
        if hits:
            try:
                reask = self.world.line("reask", "render")
            except (KeyError, TypeError):
                reask = RENDER_REASK
            retry_messages = list(messages) + [
                {"role": "user", "content": reask or RENDER_REASK},
            ]
            retry_id = f"{self.fork_id}/{self.day:02d}/free/{call_step}/1"
            answer = self.port.complete(retry_id, "world.render", retry_messages)
            if feeling_hits(answer, self.world.feelings):
                self.note("free", step, {
                    "what": "render_fallback",
                    "place": place_id,
                })
                answer = str(entry.get("card", ""))
        return answer

    def _offers(self, step: int) -> list[dict[str, str]]:
        suppressed = set(self.plan.get("suppressed_offers", []))
        offers: list[dict[str, str]] = [
            {"key": "notes", "line": "the pad on the kitchen table, a pen on it"},
            {"key": "radio", "line": "the set on the shelf above the bench"},
            {"key": "shelf", "line": "the shelf of manuals and paperbacks"},
            {"key": "phone", "line": "the phone on the window sill"},
            {"key": "window", "line": "the street from the window"},
        ]
        if "phone" in suppressed:
            offers = [offer for offer in offers if offer["key"] != "phone"]
        room = room_settings(self.config)
        used_today = sum(
            1 for record in self.state.get("lookups", [])
            if int(record.get("day", -1)) == self.day
        )
        if used_today < int(room["lookups_per_day"]):
            offers.append({"key": "computer",
                           "line": "the computer on the desk by the window"})
        for project_id in sorted(self.state.get("projects", {})):
            if "project" in suppressed:
                break
            project = self.state["projects"][project_id]
            if project.get("status") != "open":
                continue
            spec = self.world.projects.get(project_id) or {}
            line = spec.get("offer_line") or (
                f"{project.get('title', project_id)} on the bench")
            offers.append({"key": f"project:{project_id}", "line": str(line)})
        if room_answers.tv_available(self.plan):
            offers.append({"key": "tv", "line": "the television, the ski jumping on"})
        # Going out (contracts 4.5): the places open at this step's clock, at
        # most four, by id order; outdoor places only in dry weather.
        clock = _clock_add(CLOCKS["free"], 30 * (step - 1))
        entries = [] if self.went_out else index_module.go_offers(
            self.world.index, self.plan.get("weekday", ""), clock,
            self.plan.get("weather") or {}, limit=4)
        for entry in entries:
            offers.append({
                "key": f"go:{entry['id']}",
                "line": index_module.go_line(entry),
            })
        offers.append({"key": "bed", "line": "it is late enough"})
        if self.withdrew:
            self._first_overlock(offers)
            return offers
        industriousness = float(
            self.state["person"]["dials"].get("industriousness", 72)
        ) / 100.0
        u = self.draws.life(f"overlock_first:{self.day}:{step}",
                            "overlock first", beat="free", step=step)
        if u < industriousness:
            self._first_overlock(offers)
        return offers

    @staticmethod
    def _first_overlock(offers: list[dict[str, str]]) -> None:
        for index, offer in enumerate(offers):
            if offer["key"] == "project:overlock":
                offers.insert(0, offers.pop(index))
                return

    def _free_fallback(self, offers: list[dict[str, str]], step: int) -> Any:
        option_lines = [(offer["key"], offer["line"]) for offer in offers]
        keys = [key for key, _line in option_lines]

        def fallback(her_text: str) -> parse.ParseResult:
            chosen = referee.call_single(
                self.port, self.log, self.world,
                fork_id=self.fork_id, day=self.day, beat="free", step=step,
                purpose="referee.free",
                slots={
                    "her_text": her_text or "",
                    "options": referee.option_lines(option_lines),
                },
                options=option_lines,
                default_id="window" if "window" in keys else keys[0],
                call_step=1000 + step,
            )
            split = parse.split_blocks(her_text or "", lookup=True, action=True)
            return parse.ParseResult(True, {
                "prose": split["prose"],
                "notes": split["notes"],
                "writes": split["writes"],
                "lookup": split["lookup"],
                "action": chosen,
                "fallback": "referee.free",
            })

        return fallback

    # -- 6. letter -------------------------------------------------------
    def _open_letter(self) -> Mapping[str, Any] | None:
        """The unanswered letter still inside its seven evening offers."""
        for item in self.state.get("letters", []):
            if item.get("delivered_day") is None or item.get("reply_day") is not None:
                continue
            if self.day - int(item["delivered_day"]) < 7:
                return item
        return None

    def letter(self) -> None:
        record = self._open_letter()
        if record is None:
            return
        unread = record.get("read_day") is None
        if unread:
            index = self.state["letters"].index(record)
            self.rec("letter", 0).set(f"/letters/{index}/read_day", self.day,
                                      "dated:letter_read")
        letter_text = self.world.letter_text(record.get("id", ""))
        if unread and letter_text:
            self.record_text(
                CLOCKS["letter"], "letter", letter_text,
                ref=record.get("id", ""), kind="letter",
                label=slots.when_words(int(record["delivered_day"]), self.day,
                                       self.plan["date"])
                + ", a letter from Kuba")
        extra = {
            "calendar": slots.calendar(self.state, self.plan, self.world, self.day),
            "letter": slots.letter(self.state, self.world, self.plan, self.day),
            "recall": self._recall("letter", 0, {
                "people": ["jakub"],
                "places": [],
                "text": letter_text,
            }),
            "earlier_today": slots.earlier_today(self.outputs),
        }
        result = self.person_call("person.letter", "letter", 0, extra,
                                  parse.parse_letter)
        fields = result.fields
        if fields.get("reply"):
            index = self.state["letters"].index(record)
            rec = self.rec("letter", 0)
            rec.set(f"/letters/{index}/reply_text", fields["reply"],
                    "dated:letter_reply")
            rec.set(f"/letters/{index}/reply_day", self.day, "dated:letter_reply")
            self.output(CLOCKS["letter"], "letter", fields["reply"],
                        ref=result.call_id,
                        label=f"{CLOCKS['letter']}, at home, her words")

    # -- 7. journal ------------------------------------------------------
    def journal(self) -> None:
        extra = {
            "today": slots.today(self.state, self.plan, self.world,
                                 CLOCKS["journal"], journal=True),
            "recall": self._recall("journal"),
            "earlier_today": slots.earlier_today(self.outputs, form="journal"),
        }
        result = self.person_call("person.journal", "journal", 0, extra,
                                  parse.parse_journal)
        self.output(CLOCKS["journal"], "journal",
                    result.fields.get("text", ""),
                    ref=result.call_id,
                    label=f"{CLOCKS['journal']}, at home, her words")


def room_answer(action: str | None, state: Any, plan: Mapping[str, Any],
                world: Any) -> str:
    """The plain answer for phone, window, notes and bed (B.4).

    The other room answers are built by :class:`DayRun`, which has the draws,
    the feeds and the habituation level: radio, shelf, tv and computer (B5b).
    """
    if action == "phone":
        return "Nothing on the phone. No missed calls."
    if action == "window":
        weather = plan.get("weather", {}).get("line", "")
        return f"From the window: {weather} {room_answers.STREET_LINE}"
    if action in ("notes", "bed"):
        return ""
    return ""


def run_beats(state: Any, world: Any, plan: Mapping[str, Any], log: Any,
              port: Any, day: int, fork_id: str,
              valence_start: float, cache: Any = None) -> Any:
    run = DayRun(state, world, plan, log, port, day, fork_id, valence_start,
                 cache=cache)
    run.wake()
    run.routine()
    run.event()
    run.maybe_withdraw()
    run.social()
    run.free_time()
    while run.social_queue and not run.withdrew:
        run.social()
    run.letter()
    run.journal()
    return run


__all__ = ["CLOCKS", "DayRun", "room_answer", "run_beats"]
