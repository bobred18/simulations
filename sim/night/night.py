"""The night: nine steps in order (contracts 5).

The person never sees any of it.  Every change is a logged op; every call uses
the call ids of section 2.3 under beat ``night`` and the step number of
contracts 5.
"""

from __future__ import annotations

from datetime import date as date_type
from typing import Any, Mapping, Sequence

from sim.core.ops import StateRecorder
from sim.night import body, decay, dream, fragments, others
from sim.world import secrets, triggers


def _mood(state: Any, day: int, world: Any, log: Any) -> None:
    config = world.config
    recorder = StateRecorder(state, log, day=day, beat="night", step=2)
    mood = state["person"]["mood"]
    valence = float(mood.get("valence", 0.0))
    baseline = float(mood.get("baseline", -0.15))
    pull = float(decay.config_value(config, "valence_baseline_pull", 0.25))
    recorder.set_if_changed("/person/mood/valence",
                            round(decay.mood_valence(valence, baseline, pull), 4),
                            "formula:mood_night")

    volatility_half_life = decay.volatility_half_life(state, config)
    grudge_half_life = decay.grudge_half_life(state, config)
    tomorrow = date_type.fromisoformat(world.date(day))
    tomorrow = decay.tomorrow(tomorrow)
    index = 0
    while index < len(state["person"]["mood"].get("lingering", [])):
        lingering = state["person"]["mood"]["lingering"][index]
        clock = str(lingering.get("clock", "volatility"))
        if clock == "project":
            index += 1
            continue
        if clock == "monthly":
            value = decay.monthly_strength(config, tomorrow)
        elif clock == "grudge":
            value = decay.decayed(float(lingering.get("strength", 0.0)),
                                  grudge_half_life)
        else:
            value = decay.decayed(float(lingering.get("strength", 0.0)),
                                  volatility_half_life)
        if value < 0.05:
            recorder.remove("/person/mood/lingering", lingering,
                            "formula:mood_night")
            continue
        recorder.set_if_changed(
            f"/person/mood/lingering/{index}/strength", round(value, 4),
            "formula:mood_night")
        index += 1


def _relationships(state: Any, day: int, world: Any, log: Any) -> None:
    config = world.config
    recorder = StateRecorder(state, log, day=day, beat="night", step=3)
    grudge_half_life = decay.grudge_half_life(state, config)
    drift = config.get("closeness_drift") or {}
    per_day = float(drift.get("per_day", -0.002))
    after = int(drift.get("after_days_without_contact", 14))
    for person_id, relationship in state["person"]["relationships"].items():
        base = f"/person/relationships/{person_id}"
        tension = decay.decayed(float(relationship.get("tension", 0.0)),
                                grudge_half_life)
        # Values that decay below 0.0005 snap to zero instead of rounding back
        # to a tiny constant for ever (core review n1).
        if tension < 0.0005:
            tension = 0.0
        recorder.set_if_changed(f"{base}/tension", round(tension, 4),
                                "formula:decay_tension")
        hidden_half = decay.hidden_half_life(
            state, config, relationship.get("hidden_halflife"))
        hidden = decay.decayed(float(relationship.get("hidden_tension", 0.0)),
                               hidden_half)
        if hidden < 0.0005:
            hidden = 0.0
        recorder.set_if_changed(f"{base}/hidden_tension", round(hidden, 4),
                                "formula:decay_tension")
        last_contact = int(relationship.get("last_contact_day", 0))
        if day - last_contact > after:
            recorder.add_if_changed(f"{base}/closeness", per_day,
                                    "formula:closeness_drift", lo=0.0, hi=1.0)


def _decay(state: Any, day: int, world: Any, log: Any) -> None:
    config = world.config
    recorder = StateRecorder(state, log, day=day, beat="night", step=4)
    minimum = decay.retrieve_min(config)
    for index, fragment in enumerate(state["person"].get("memory", [])):
        value = decay.strength(day, int(fragment.get("last_recalled", 0)),
                               float(fragment.get("stability", 0.0)))
        recorder.set_if_changed(f"/person/memory/{index}/strength",
                                round(value, 4), "formula:decay_memory")
        recorder.set_if_changed(f"/person/memory/{index}/retrievable",
                                value >= minimum, "formula:decay_memory")


def _ticks(state: Any, day: int, world: Any, log: Any) -> None:
    config = world.config
    recorder = StateRecorder(state, log, day=day, beat="night", step=8)
    for consequence in list(state.get("consequences", [])):
        end_day = consequence.get("end_day")
        expired = end_day is not None and int(end_day) <= day
        flag = consequence.get("until_flag")
        if flag is not None:
            current = state["person"]["flags"].get(flag)
            if "start_flag_value" in consequence:
                expired = expired or current != consequence.get("start_flag_value")
            else:
                expired = expired or bool(current)
        if expired:
            recorder.remove("/consequences", consequence,
                            "formula:consequence_tick")
    loss = float(decay.night_section(config).get("skill_loss_per_day", 0.002))
    for skill_id, skill in state["person"].get("skills", {}).items():
        if int(skill.get("last_day", 0)) < day:
            recorder.add_if_changed(f"/person/skills/{skill_id}/level", -loss,
                                    "formula:skill_practice", lo=0.0, hi=1.0)


def run_night(state: Any, day: int, world: Any, port: Any, log: Any,
              fork_id: str, day_texts: Sequence[Mapping[str, Any]],
              valence_start: float) -> Any:
    """Run the nine steps of contracts 5; return the state."""
    config = world.config
    from sim.world.world import Draws

    draws = Draws(world.root_seed, world.salt(fork_id), log, day)

    fragments.run_fragmenter(state, day, world, port, log, fork_id,
                             day_texts, valence_start)
    _mood(state, day, world, log)
    _relationships(state, day, world, log)
    _decay(state, day, world, log)

    fragments_today = [
        fragment for fragment in state["person"].get("memory", [])
        if int(fragment.get("day", 0)) == day
        and (fragment.get("source") or {}).get("kind") != "dream"
    ]
    body_values = body.compute_body(state, day, world, draws, config,
                                    fragments_today)
    dream.run_dream(state, day, world, port, log, fork_id, draws,
                    body_values["sleep_hours"], config)

    # Step 6: the others.  Readiness grows, dated and project triggers fire,
    # then each selected person is advanced.
    rec6 = StateRecorder(state, log, day=day, beat="night", step=6)
    secrets.grow_readiness(state, day, world, rec6)
    triggers.fire_agenda(state, world, rec6, log, day, draws)
    triggers.fire_project(state, world, rec6, log, day, draws)
    others.advance_others(state, day, world, port, log, fork_id, day_texts)
    rec6_after = StateRecorder(state, log, day=day, beat="night", step=6)
    triggers.fire_secret_told(state, world, rec6_after, log, day, draws)
    body.apply_body(state, day, log, body_values)
    _ticks(state, day, world, log)
    return state


__all__ = ["run_night"]
