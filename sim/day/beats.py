"""The seven beats of a day (contracts 4.2 to 4.6)."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from sim.core import schema
from sim.core.ops import StateRecorder
from sim.day import effects, parse, referee, slots
from sim.world import select
from sim.world.world import Draws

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
                 valence_start: float):
        self.state = state
        self.world = world
        self.plan = plan
        self.log = log
        self.port = port
        self.day = day
        self.fork_id = fork_id
        self.config = world.config
        self.valence_start = float(valence_start)
        self.outputs: list[dict[str, Any]] = []
        self.texts: list[dict[str, Any]] = []
        self.shown: set[str] = set()
        self.withdrew = False
        self.draws = Draws(world.root_seed, world.salt(fork_id), log, day)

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
               routine_no_card: bool = False) -> None:
        text = (text or "").strip()
        if not text:
            return
        self.outputs.append({"time": clock, "beat": beat, "text": text})
        if record:
            self.record_text(clock, beat, text, ref=ref, kind=kind,
                             label=label, card_id=card_id,
                             had_effect=had_effect,
                             routine_no_card=routine_no_card)

    def record_text(self, clock: str, beat: str, text: str, *, ref: Any = None,
                    kind: str = "beat", label: str | None = None,
                    card_id: Any = None, had_effect: bool = False,
                    routine_no_card: bool = False) -> None:
        text = (text or "").strip()
        if not text:
            return
        if label is None:
            label = f"{clock}, at home, her words"
        self.texts.append({
            "tid": f"t{len(self.texts) + 1}",
            "kind": kind,
            "ref": str(ref) if ref is not None else "",
            "label": label,
            "beat": beat,
            "card_id": card_id,
            "had_effect": bool(had_effect),
            "routine_no_card": bool(routine_no_card),
            "text": text,
        })

    def _people_slot(self) -> str:
        return ""

    def _places_slot(self) -> str:
        return ""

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

    # -- 1. wake ---------------------------------------------------------
    def wake(self) -> None:
        today = slots.today(self.state, self.plan, self.world, CLOCKS["wake"])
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

    # -- 2. routine ------------------------------------------------------
    def routine(self) -> None:
        for block_index, block in enumerate(self.plan.get("routine", [])):
            self._routine_block(block_index, block)

    def _routine_block(self, block_index: int, block: Mapping[str, Any]) -> None:
        clock = str(block.get("time", "07:00"))
        situation = {
            "people": [entry["id"] for entry in block.get("pupils", [])],
            "places": [block["place"]] if block.get("place") else [],
            "text": "",
        }
        extra = {
            "today": slots.today(self.state, self.plan, self.world, clock),
            "consequences": slots.consequences(self.state, self.day),
            "places": self._places_slot(),
            "pupils": slots.pupils(self.state, self.world, block, self.day),
            "people": self._people_slot(),
            "event": "",
            "recall": self._recall("routine", block_index, situation),
            "earlier_today": slots.earlier_today(self.outputs),
        }
        result = self.person_call("person.routine", "routine", block_index, extra,
                                  parse.parse_routine)
        fields = result.fields
        rec = self.rec("routine", block_index)
        for name, text in (fields.get("writes") or {}).items():
            self.append_file(name, text, "formula:file_write", "routine", block_index)
        for report in fields.get("bad_writes") or []:
            self.note("routine", block_index, {"bad_write_marker": report})
        taught = [
            entry["id"] for entry in block.get("pupils", [])
            if entry["id"] in self.state["pupils"]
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
                    routine_no_card=True)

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
            "places": self._places_slot(),
            "recall": self._recall("event", 0, situation),
            "earlier_today": slots.earlier_today(self.outputs),
        }
        result = self.person_call("person.event", "event", 0, extra,
                                  parse.parse_event)
        prose = result.fields.get("prose", "")
        chosen = None
        if card.get("options"):
            options = referee.event_options(card)
            default_id = referee.event_default(card)
            chosen = referee.call_single(
                self.port, self.log, self.world,
                fork_id=self.fork_id, day=self.day, beat="event", step=0,
                purpose="referee.event",
                slots={
                    "situation": event_text,
                    "her_text": prose,
                    "options": referee.option_lines(options),
                },
                options=options, default_id=default_id or options[0][0],
            )
        rec = self.rec("event", 0)
        effects.apply_card(self.state, card, rec=rec, config=self.config,
                           drawer=self.draws, beat="event", step=0)
        if chosen:
            effects.apply_option(self.state, card, chosen, rec=rec,
                                 config=self.config, drawer=self.draws,
                                 beat="event", step=0)
        use = self.state["deck_use"].get(card_id, {})
        rec.set(f"/deck_use/{card_id}", {
            "uses": int(use.get("uses", 0)) + 1,
            "last_day": self.day,
        }, card_id)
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
        social = self.plan.get("social")
        if not social or self.withdrew:
            return
        other_id = social["who"]
        person = self.world.people.get(other_id)
        if person is None:
            return
        she_opens = social.get("opener") == "she speaks first"
        turns: list[dict[str, str]] = []
        order = ["her", "them"] if she_opens else ["them", "her"]
        referee_done = False
        texts_start = len(self.texts)
        recall_text = self._recall(
            "social", 0,
            {"people": [other_id],
             "places": [social["where"]] if social.get("where") else [],
             "text": ""})
        for exchange in range(4):
            for speaker in order:
                if speaker == "them":
                    step = exchange * 2 + 1
                    result = self._other_call(other_id, person, social, turns,
                                              step, she_opens)
                else:
                    step = exchange * 2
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
                            label=f"{self.world.person_name(other_id)}'s words")
                    else:
                        self.record_text(
                            CLOCKS["social"], "social", result.fields["text"],
                            ref=result.call_id, kind="beat",
                            label=(f"{CLOCKS['social']}, "
                                   f"{social.get('where', 'the street')}, "
                                   "her words"))
                if result.fields.get("cut"):
                    self.note("social", step, {"cut_speaker_label": True})
                if result.fields.get("ended"):
                    referee_done = True
                    break
            if referee_done:
                break
        applied = self._social_referee(other_id, social, turns, she_opens)
        if applied:
            for entry in self.texts[texts_start:]:
                entry["had_effect"] = True
        her_text = "\n".join(
            turn["text"] for turn in turns if turn["speaker"] == "her"
        )
        self.output(CLOCKS["social"], "social", her_text, record=False)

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
        other_state = self.state["others"].get(other_id, {})
        state_lines: list[str] = []
        if other_state.get("today"):
            state_lines.append(str(other_state["today"]))
        mood = float(other_state.get("mood", 0.0))
        if mood < -0.3:
            state_lines.append(
                "Today you say less than usual and you let nothing pass."
            )
        elif mood > 0.3:
            state_lines.append("Today you have time and you talk easily.")
        for want in person.get("wants", []):
            status = other_state.get("wants", {}).get(want["id"])
            if status == "open":
                state_lines.append(f"You have not raised this yet: {want.get('text', want['id'])}.")
        memory = sorted(other_state.get("memory", []),
                        key=lambda item: float(item.get("strength", 0.0)),
                        reverse=True)[:4]
        memory_lines = [str(item.get("text", "")) for item in memory if item.get("text")]
        scene = self._scene(social, she_opens, "them")
        return {
            "o_life": slots.fit_items([(1.0, person.get("life", ""))], 300),
            "o_talk": slots.fit_items([(1.0, person.get("talk", ""))], 200),
            "o_state": slots.fit_items(
                [(10.0 - index, line) for index, line in enumerate(state_lines)], 150),
            "o_memory": slots.fit_items(
                [(10.0 - index, line) for index, line in enumerate(memory_lines)], 150),
            "scene": slots.fit_items([(1.0, scene)], 60),
            "conversation": slots.conversation(
                turns, "", perspective="other", world=self.world,
                other_id=other_id),
        }

    def _other_call(self, other_id: str, person: Mapping[str, Any],
                    social: Mapping[str, Any], turns: list[dict[str, str]],
                    step: int, she_opens: bool) -> parse.ParseResult:
        purpose = f"other.{other_id}"
        extra = self._other_slots(other_id, person, social, turns, she_opens)
        return self.person_call(purpose, "social", step, extra, parse.parse_other)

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
            "places": self._places_slot(),
            "event": "",
            "recall": recall_text,
            "earlier_today": slots.earlier_today(self.outputs),
            "conversation": conversation,
        }
        return self.person_call("person.social", "social", step, extra,
                                parse.parse_social)

    def _social_referee(self, other_id: str, social: Mapping[str, Any],
                        turns: list[dict[str, str]], she_opens: bool) -> list[str]:
        if not turns:
            return []
        options = referee.social_options(self.state, self.world, other_id, self.config)
        conversation = slots.conversation(
            turns, self._scene(social, she_opens, "her"), perspective="her",
            world=self.world, other_id=other_id)
        chosen = referee.call_social(
            self.port, self.log, self.world,
            fork_id=self.fork_id, day=self.day, beat="social", step=0,
            slots={"conversation": conversation,
                   "options": referee.option_lines(options)},
            options=options,
        )
        rec = self.rec("social", 0)
        applied: list[str] = []
        for outcome in chosen:
            if outcome == "nothing":
                continue
            if effects.apply_social_outcome(
                    self.state, outcome, other_id, rec=rec, config=self.config,
                    day=self.day):
                applied.append(outcome)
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
                "today": slots.today(self.state, self.plan, self.world, clock),
                "room": room_text,
                "answer": slots.answer(answer_text),
                "read": "",
                "files": slots.files(self.state, project_id),
                "event": "",
                "recall": self._recall("free", step, situation),
                "earlier_today": slots.earlier_today(self.outputs),
            }
            fallback = self._free_fallback(offers, step)
            result = self.person_call(
                "person.free", "free", step, extra,
                parse.parser_for("person.free", keys), offers=keys,
                fallback=fallback,
            )
            fields = result.fields
            action = fields.get("action")
            note_text = fields.get("notes") or (
                fields.get("prose", "") if action == "notes" else ""
            )
            if note_text:
                self.append_file("morning_notes", note_text,
                                 "formula:file_write", "free", step)
            for name, text in (fields.get("writes") or {}).items():
                self.append_file(name, text, "formula:file_write", "free", step)
            if fields.get("lookup"):
                self.note("free", step, {"lookup_wanted": fields["lookup"]})
            self.output(clock, "free", fields.get("prose", ""),
                        ref=result.call_id,
                        label=f"{clock}, at home, her words")
            rec = self.rec("free", step)
            rec.add("/person/mood/energy", -energy_cost, "formula:energy_per_step",
                    lo=0.0, hi=1.0)
            answer_text = room_answer(action, self.state, self.plan, self.world)
            previous_action = action
            if action == "bed":
                break

    def _offers(self, step: int) -> list[dict[str, str]]:
        offers: list[dict[str, str]] = [
            {"key": "notes", "line": "the pad on the kitchen table, a pen on it"},
            {"key": "radio", "line": "the set on the shelf above the bench"},
            {"key": "shelf", "line": "the shelf of manuals and paperbacks"},
            {"key": "phone", "line": "the phone on the window sill"},
            {"key": "window", "line": "the street from the window"},
        ]
        for project_id in sorted(self.state.get("projects", {})):
            project = self.state["projects"][project_id]
            if project.get("status") != "open":
                continue
            if project_id == "overlock":
                line = "the overlock on the bench, the cover off"
            else:
                line = f"{project.get('title', project_id)} on the bench"
            offers.append({"key": f"project:{project_id}", "line": line})
        items = [
            str(item).lower().replace("-", " ")
            for item in self.plan.get("weather", {}).get("items", [])
        ]
        if any("ski jumping" in item for item in items):
            offers.append({"key": "tv", "line": "the television, the ski jumping on"})
        # `computer` is omitted until B5.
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
            return parse.ParseResult(True, {
                "prose": her_text or "",
                "notes": "",
                "writes": {},
                "lookup": "",
                "action": chosen,
                "fallback": "referee.free",
            })

        return fallback

    # -- 6. letter -------------------------------------------------------
    def letter(self) -> None:
        if not self.plan.get("letter", {}).get("reply_offered"):
            return
        record = None
        for item in self.state.get("letters", []):
            if item.get("delivered_day") is not None and item.get("reply_day") is None:
                record = item
                break
        if record is None:
            return
        if record.get("read_day") is None:
            index = self.state["letters"].index(record)
            self.rec("letter", 0).set(f"/letters/{index}/read_day", self.day,
                                      "dated:letter_read")
        letter_text = self.world.letter_text(record.get("id", ""))
        if int(record.get("delivered_day", -1)) == self.day and letter_text:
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
            "earlier_today": slots.earlier_today(self.outputs, journal=True),
        }
        result = self.person_call("person.journal", "journal", 0, extra,
                                  parse.parse_journal)
        self.output(CLOCKS["journal"], "journal",
                    result.fields.get("text", ""),
                    ref=result.call_id,
                    label=f"{CLOCKS['journal']}, at home, her words")


def room_answer(action: str | None, state: Any, plan: Mapping[str, Any],
                world: Any) -> str:
    """The world's answer for the next step (B.4); B5 fills the rest."""
    if action == "phone":
        return "Nothing on the phone. No missed calls."
    if action == "window":
        weather = plan.get("weather", {}).get("line", "")
        return f"From the window: {weather} The street is empty."
    if action in ("notes", "bed"):
        return ""
    # B5: radio, shelf, project, go, tv and computer answers.
    return ""


def run_beats(state: Any, world: Any, plan: Mapping[str, Any], log: Any,
              port: Any, day: int, fork_id: str,
              valence_start: float) -> Any:
    run = DayRun(state, world, plan, log, port, day, fork_id, valence_start)
    run.wake()
    run.routine()
    run.event()
    run.maybe_withdraw()
    run.social()
    run.free_time()
    run.letter()
    run.journal()
    return run


__all__ = ["CLOCKS", "DayRun", "room_answer", "run_beats"]
