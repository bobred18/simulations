"""Event and outcome effects as logged state ops (7.1, 7.8, 4.6).

Size words map through ``config.effect_sizes``; valence and energy are scaled
by ``0.5 + Volatility/100`` (0.85 for her); bounds clamp at the point of the
op so replaying the logged ops reproduces the state (I6).
"""

from __future__ import annotations

import copy
from typing import Any, Mapping, Sequence

from sim.core import schema

VALENCE_BOUNDS = (-1.0, 1.0)
UNIT_BOUNDS = (0.0, 1.0)


def valence_scale(state: Mapping[str, Any]) -> float:
    dials = state["person"].get("dials", {})
    volatility = dials.get("volatility")
    if volatility is None:
        return 0.85
    return 0.5 + float(volatility) / 100.0


def size_value(spec: Any, config: Mapping[str, Any], scale: float = 1.0) -> float:
    if isinstance(spec, (int, float)) and not isinstance(spec, bool):
        return float(spec) * scale
    if not isinstance(spec, str) or not spec:
        raise ValueError(f"bad effect size: {spec!r}")
    sign = 1.0
    text = spec.strip()
    if text[0] == "+":
        text = text[1:]
    elif text[0] == "-":
        sign = -1.0
        text = text[1:]
    sizes = config.get("effect_sizes", {})
    if text not in sizes:
        raise ValueError(f"unknown effect size: {spec!r}")
    return sign * float(sizes[text]) * scale


def _add(rec: Any, path: str, delta: float, cause: str,
         bounds: tuple[float, float] | None = None) -> None:
    lo, hi = bounds if bounds else (None, None)
    rec.add(path, delta, cause, lo=lo, hi=hi)


def apply_effects(state: Any, effects: Sequence[Mapping[str, Any]], *,
                  cause: str, rec: Any, config: Mapping[str, Any],
                  drawer: Any = None, draw_beat: str = "event",
                  draw_step: int = 0, world: Any = None) -> list[dict[str, Any]]:
    scale = valence_scale(state)
    day = int(state.get("day", 0))
    actions: list[dict[str, Any]] = []
    for effect in effects or []:
        if not isinstance(effect, dict):
            raise ValueError(f"effect must be an object: {effect!r}")
        if "mood" in effect:
            mood = effect["mood"] or {}
            for field_name in ("valence", "energy"):
                if field_name in mood:
                    delta = size_value(mood[field_name], config, scale)
                    bounds = VALENCE_BOUNDS if field_name == "valence" else UNIT_BOUNDS
                    _add(rec, f"/person/mood/{field_name}", delta, cause, bounds)
        elif "lingering" in effect:
            _lingering(state, effect["lingering"] or {}, cause, rec, config)
        elif "rel" in effect:
            _relationship(state, effect["rel"] or {}, cause, rec, config, day)
        elif "money" in effect:
            money = effect["money"] or {}
            where = money.get("where", "tin")
            amount = int(money.get("zl", 0))
            _add(rec, f"/person/money/{where}", amount, cause, (0, None))
        elif "consequence" in effect:
            _consequence(state, effect["consequence"] or {}, cause, rec, day)
        elif "flag" in effect:
            flag = effect["flag"] or {}
            rec.set(f"/person/flags/{flag['name']}", copy.deepcopy(flag.get("value")), cause)
        elif "skill" in effect:
            _skill(state, effect["skill"] or {}, cause, rec, day, config)
        elif "pupil" in effect:
            _pupil(state, effect["pupil"] or {}, cause, rec, day, world)
        elif "project" in effect:
            project = effect["project"] or {}
            rec.set(f"/projects/{project['id']}/status", project.get("status", "open"), cause)
        elif "schedule" in effect:
            _schedule(state, effect["schedule"] or {}, cause, rec, day, drawer,
                      draw_beat, draw_step)
        elif "other" in effect:
            _other(state, effect["other"] or {}, cause, rec, config, day)
        elif "social" in effect:
            # The day's beat opens the scene; the effect returns the target so a
            # caller that owns a plan can put it in front of her (P7).
            body = copy.deepcopy(effect["social"] or {})
            if body.get("now") and body.get("who"):
                actions.append({"social_now": body})
        else:
            raise ValueError(f"unknown effect form: {sorted(effect)}")
    return actions


def _lingering(state: Any, form: Mapping[str, Any], cause: str, rec: Any,
               config: Mapping[str, Any]) -> None:
    name = form["name"]
    obj = form["object"]
    delta = size_value(form.get("size", "M"), config)
    clock = form.get("clock", "volatility")
    for index, item in enumerate(state["person"]["mood"]["lingering"]):
        if item.get("name") == name and item.get("object") == obj:
            _add(rec, f"/person/mood/lingering/{index}/strength", delta, cause, UNIT_BOUNDS)
            return
    if delta <= 0:
        return
    record = schema.new(
        "Lingering",
        id=f"{name}_{obj}",
        name=name,
        object=obj,
        strength=max(0.0, min(1.0, delta)),
        clock=clock,
    )
    rec.append("/person/mood/lingering", record, cause)


def _relationship(state: Any, form: Mapping[str, Any], cause: str, rec: Any,
                  config: Mapping[str, Any], day: int) -> None:
    who = form["who"]
    if who not in state["person"]["relationships"]:
        rec.set(
            f"/person/relationships/{who}",
            schema.new(
                "Relationship",
                person_id=who,
                closeness=0.3,
                tension=0.1,
                hidden_tension=0.0,
                hidden_halflife=None,
                last_contact_day=day,
                last_contact_kind="in_person",
                unresolved=[],
            ),
            cause,
        )
    for field_name, key in (("closeness", "closeness"), ("tension", "tension"),
                            ("hidden_tension", "hidden")):
        if key in form:
            delta = size_value(form[key], config)
            _add(rec, f"/person/relationships/{who}/{field_name}", delta, cause, UNIT_BOUNDS)
    if form.get("unresolved_add"):
        rec.append(f"/person/relationships/{who}/unresolved",
                   form["unresolved_add"], cause)
    if form.get("unresolved_remove"):
        rec.remove(f"/person/relationships/{who}/unresolved",
                   form["unresolved_remove"], cause)


def _consequence(state: Any, form: Mapping[str, Any], cause: str, rec: Any,
                 day: int) -> None:
    constraint = form["constraint"]
    days = form.get("days")
    end_day = day + int(days) if days is not None else None
    until_flag = form.get("until_flag")
    if cause.startswith("card:"):
        card_id = cause[5:]
    elif cause.startswith("option:"):
        card_id = cause.split(":", 2)[1]
    else:
        card_id = cause
    record = schema.new(
        "Consequence",
        id=f"{cause}:{constraint}",
        card_id=card_id,
        start_day=day,
        end_day=end_day,
        until_flag=until_flag,
        start_flag_value=(state["person"]["flags"].get(until_flag)
                          if until_flag else None),
        constraint=constraint,
        text=form.get("text", ""),
        trace=copy.deepcopy(form.get("trace")),
    )
    existing = next(
        (item for item in state["consequences"] if item.get("id") == record["id"]),
        None,
    )
    if existing is not None:
        index = state["consequences"].index(existing)
        rec.set(f"/consequences/{index}", record, cause)
    else:
        rec.append("/consequences", record, cause)


def _skill(state: Any, form: Mapping[str, Any], cause: str, rec: Any,
           day: int, config: Mapping[str, Any]) -> None:
    skill_id = form["id"]
    if form.get("practice", 0) <= 0:
        return
    if skill_id not in state["person"]["skills"]:
        rec.set(
            f"/person/skills/{skill_id}",
            schema.new(
                "Skill",
                id=skill_id,
                name=skill_id,
                level=0.0,
                rate=0.01,
                sessions=0,
                last_day=day,
                ladder=[],
            ),
            cause,
        )
    skill = state["person"]["skills"][skill_id]
    level = float(skill["level"]) + float(skill["rate"]) * (1.0 - float(skill["level"]))
    rec.set(f"/person/skills/{skill_id}/level", round(level, 4), cause)
    rec.add(f"/person/skills/{skill_id}/sessions", 1, cause)
    rec.set(f"/person/skills/{skill_id}/last_day", day, cause)


def _pupil(state: Any, form: Mapping[str, Any], cause: str, rec: Any,
           day: int, world: Any = None) -> None:
    if "add" in form:
        pupil_id = form["add"]
        if pupil_id not in state["pupils"]:
            exams = []
            data = getattr(world, "pupil_data", lambda _id: {})(pupil_id)
            exam = data.get("exam") if isinstance(data, dict) else None
            if isinstance(exam, dict) and exam.get("date") and exam.get("time"):
                exams = [schema.new("PupilExam", date=exam["date"],
                                    time=exam["time"], result=None)]
            rec.set(
                f"/pupils/{pupil_id}",
                schema.new("PupilState", hours=0, exams=exams, status="active"),
                cause,
            )
        return
    pupil_id = form["id"]
    rec.set(f"/pupils/{pupil_id}/status", form.get("status", "active"), cause)


def _schedule(state: Any, form: Mapping[str, Any], cause: str, rec: Any,
              day: int, drawer: Any, beat: str, step: int) -> None:
    after = int(form.get("after_days", 0))
    p = form.get("p")
    keep = True
    if p is not None:
        if drawer is None:
            keep = False
        else:
            u = drawer.life(f"schedule:{form['card']}:{day}", "schedule",
                            beat=beat, step=step)
            keep = u < float(p)
    if keep:
        rec.append("/scheduled", {"card_id": form["card"], "day": day + after}, cause)


def _other(state: Any, form: Mapping[str, Any], cause: str, rec: Any,
           config: Mapping[str, Any], day: int) -> None:
    who = form["who"]
    if who not in state["others"]:
        rec.set(
            f"/others/{who}",
            schema.new(
                "OtherState",
                mood=0.0,
                today="",
                wants={},
                secrets={},
                memory=[],
                offscreen=[],
                last_contact_day=day,
            ),
            cause,
        )
    if "want" in form:
        rec.set(f"/others/{who}/wants/{form['want']}", form.get("status", "open"), cause)
    if "secret" in form:
        secret_id = form["secret"]
        if secret_id not in state["others"][who]["secrets"]:
            rec.set(
                f"/others/{who}/secrets/{secret_id}",
                schema.new("OtherSecretState", readiness=0.0, revealed_day=None, how=None),
                cause,
            )
        if "readiness" in form:
            delta = size_value(form["readiness"], config)
            _add(rec, f"/others/{who}/secrets/{secret_id}/readiness", delta, cause,
                 UNIT_BOUNDS)
        if form.get("revealed"):
            rec.set(f"/others/{who}/secrets/{secret_id}/revealed_day", day, cause)
            rec.set(f"/others/{who}/secrets/{secret_id}/how", cause, cause)


def apply_card(state: Any, card: Mapping[str, Any], *, rec: Any,
               config: Mapping[str, Any], drawer: Any = None,
               beat: str = "event", step: int = 0,
               world: Any = None) -> list[dict[str, Any]]:
    actions = apply_effects(state, card.get("effects") or [], cause=f"card:{card['id']}",
                            rec=rec, config=config, drawer=drawer, draw_beat=beat,
                            draw_step=step, world=world)
    if world is not None and getattr(world, "trigger_index", None) is not None:
        from sim.world import triggers

        triggers.fire_card(state, world, rec, rec.log, rec.day, str(card["id"]),
                           drawer)
        triggers.fire_secret_told(state, world, rec, rec.log, rec.day, drawer)
    return actions


def apply_option(state: Any, card: Mapping[str, Any], option_id: str, *, rec: Any,
                 config: Mapping[str, Any], drawer: Any = None,
                 beat: str = "event", step: int = 0,
                 world: Any = None) -> list[dict[str, Any]]:
    option = next(
        (item for item in card.get("options") or [] if item.get("id") == option_id),
        None,
    )
    if option is None:
        return []
    actions = apply_effects(state, option.get("effects") or [],
                            cause=f"option:{card['id']}:{option_id}", rec=rec,
                            config=config, drawer=drawer, draw_beat=beat,
                            draw_step=step, world=world)
    if world is not None and getattr(world, "trigger_index", None) is not None:
        from sim.world import triggers

        triggers.fire_option(state, world, rec, rec.log, rec.day, str(card["id"]),
                             str(option_id), drawer)
        triggers.fire_secret_told(state, world, rec, rec.log, rec.day, drawer)
    return actions


def apply_social_outcome(state: Any, outcome_id: str, other_id: str, *,
                         rec: Any, config: Mapping[str, Any], day: int) -> bool:
    table = config.get("social_outcomes", {})
    template_key = outcome_id
    argument = ""
    if outcome_id not in table and ":" in outcome_id:
        prefix, argument = outcome_id.split(":", 1)
        template_key = next(
            (key for key in table if key.split(":", 1)[0] == prefix),
            "",
        )
    if not template_key or template_key not in table:
        return False
    body = table[template_key]
    cause = f"option:social:{outcome_id}"

    for field_name in ("tension", "closeness", "hidden_tension"):
        if field_name in body:
            _add(rec, f"/person/relationships/{other_id}/{field_name}",
                 float(body[field_name]), cause, UNIT_BOUNDS)
    if "want_status" in body and argument:
        rec.set(f"/others/{other_id}/wants/{argument}", body["want_status"], cause)
    if body.get("secret_revealed") and argument:
        rec.set(f"/others/{other_id}/secrets/{argument}/revealed_day", day, cause)
        rec.set(f"/others/{other_id}/secrets/{argument}/how", "told", cause)
    if body.get("unresolved_added") and argument:
        rec.append(f"/person/relationships/{other_id}/unresolved",
                   f"the {argument} came out", cause)
    return True


__all__ = [
    "apply_card",
    "apply_effects",
    "apply_option",
    "apply_social_outcome",
    "size_value",
    "valence_scale",
]
