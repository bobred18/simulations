from __future__ import annotations

import copy
import unittest

from sim.core import schema
from sim.core.ops import StateRecorder, apply_op, apply_ops, make_op
from sim.day import effects
from sim.day.runner import MemoryLogWriter
from sim.world.world import Draws


class OpsTests(unittest.TestCase):
    def test_set_add_append_remove_and_apply_ops(self) -> None:
        state = schema.fixture_fork_state()
        op = make_op(state, "set", "/person/mood/valence", "card:x", value=0.2)
        self.assertEqual(op["before"], -0.1)
        self.assertEqual(op["after"], 0.2)
        apply_op(state, op)
        self.assertEqual(state["person"]["mood"]["valence"], 0.2)
        add = make_op(state, "add", "/person/mood/valence", "card:x",
                      delta=2.0, lo=-1.0, hi=1.0)
        self.assertEqual(add["after"], 1.0)
        apply_ops(state, [add])
        self.assertEqual(state["person"]["mood"]["valence"], 1.0)
        append = make_op(state, "append", "/scheduled", "card:x",
                        item={"card_id": "x", "day": 2})
        apply_op(state, append)
        self.assertEqual(state["scheduled"][-1], {"card_id": "x", "day": 2})
        remove = make_op(state, "remove", "/scheduled", "card:x",
                         item={"card_id": "x", "day": 2})
        apply_op(state, remove)
        self.assertNotIn({"card_id": "x", "day": 2}, state["scheduled"])

    def test_recorder_logs_the_five_contract_fields(self) -> None:
        state = schema.fixture_fork_state()
        log = MemoryLogWriter()
        rec = StateRecorder(state, log, day=2, beat="wake", step=0)
        rec.add("/person/mood/energy", -0.1, "formula:file_write", lo=0.0, hi=1.0)
        entry = log.entries[-1]
        self.assertEqual(entry["kind"], "state_op")
        self.assertEqual(set(entry["payload"]), {"op", "path", "before", "after", "cause"})
        self.assertEqual(entry["payload"]["cause"], "formula:file_write")
        self.assertAlmostEqual(state["person"]["mood"]["energy"], 0.45)

    def test_recorder_apply_ops_round_trip(self) -> None:
        state = schema.fixture_fork_state()
        log = MemoryLogWriter()
        rec = StateRecorder(state, log, day=1, beat="event", step=0)
        rec.add("/person/money/tin", 50, "card:x")
        rec.append("/scheduled", {"card_id": "a", "day": 3}, "card:x")
        ops = [entry["payload"] for entry in log.entries]
        rebuilt = apply_ops(copy.deepcopy(state), [])
        self.assertEqual(rebuilt, state)
        fresh = schema.fixture_fork_state()
        apply_ops(fresh, ops)
        self.assertEqual(fresh, state)


class EffectFormTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = schema.fixture_fork_state()
        self.state["day"] = 3
        self.log = MemoryLogWriter()
        self.rec = StateRecorder(self.state, self.log, day=3, beat="event", step=0)
        self.drawer = Draws("seed", "", None, 3)

    def apply(self, form_list):
        return effects.apply_effects(
            self.state, form_list, cause="card:test", rec=self.rec,
            config={"effect_sizes": {"S": 0.05, "M": 0.15, "L": 0.35}},
            drawer=self.drawer, draw_beat="event", draw_step=0)

    def test_every_effect_form(self) -> None:
        self.apply([
            {"mood": {"valence": "-M", "energy": "-S"}},
            {"lingering": {"name": "anger", "object": "patryk", "size": "M",
                           "clock": "volatility"}},
            {"rel": {"who": "weronika", "closeness": "+S", "tension": "-M",
                     "hidden": "+S", "unresolved_add": "a new line",
                     "unresolved_remove": "the apology has not been said"}},
            {"money": {"where": "tin", "zl": -40}},
            {"consequence": {"constraint": "no_rio", "days": 3,
                             "text": "The Rio is at the workshop."}},
            {"flag": {"name": "rio_ok", "value": False}},
            {"skill": {"id": "sewing", "practice": 1}},
            {"pupil": {"add": "newpupil"}},
            {"pupil": {"id": "szymon", "status": "left"}},
            {"project": {"id": "overlock", "status": "gone"}},
            {"schedule": {"card": "s_fence", "after_days": 5, "p": 1.0}},
            {"other": {"who": "zbigniew", "want": "coffee", "status": "asked"}},
            {"other": {"who": "zbigniew", "secret": "manual", "readiness": "+M"}},
        ])
        person = self.state["person"]
        self.assertAlmostEqual(person["mood"]["valence"], -0.1 - 0.15 * 0.85)
        self.assertAlmostEqual(person["mood"]["energy"], 0.55 - 0.05 * 0.85)
        self.assertIn("anger_patryk", [item["id"] for item in person["mood"]["lingering"]])
        relationship = person["relationships"]["weronika"]
        self.assertAlmostEqual(relationship["closeness"], 0.6)
        self.assertAlmostEqual(relationship["tension"], 0.0)
        self.assertAlmostEqual(relationship["hidden_tension"], 0.55)
        self.assertEqual(relationship["unresolved"], ["a new line"])
        self.assertEqual(person["money"]["tin"], 260)
        self.assertEqual(self.state["consequences"][0]["constraint"], "no_rio")
        self.assertEqual(self.state["consequences"][0]["start_day"], 3)
        self.assertEqual(self.state["consequences"][0]["end_day"], 6)
        self.assertFalse(person["flags"]["rio_ok"])
        self.assertAlmostEqual(person["skills"]["sewing"]["level"], 0.0595)
        self.assertEqual(person["skills"]["sewing"]["sessions"], 1)
        self.assertEqual(self.state["pupils"]["newpupil"]["status"], "active")
        self.assertEqual(self.state["pupils"]["szymon"]["status"], "left")
        self.assertEqual(self.state["projects"]["overlock"]["status"], "gone")
        self.assertEqual(self.state["scheduled"], [{"card_id": "s_fence", "day": 8}])
        self.assertEqual(self.state["others"]["zbigniew"]["wants"]["coffee"], "asked")
        self.assertAlmostEqual(
            self.state["others"]["zbigniew"]["secrets"]["manual"]["readiness"], 0.35)
        self.assertGreaterEqual(len(self.log.entries), 15)

    def test_bounds_clamp_and_volatility_scale(self) -> None:
        self.assertEqual(effects.valence_scale(self.state), 0.85)
        self.state["person"]["mood"]["valence"] = 0.95
        self.state["person"]["mood"]["energy"] = 0.98
        self.state["person"]["relationships"]["weronika"]["tension"] = 0.95
        self.state["person"]["mood"]["lingering"] = [
            schema.new("Lingering", id="unease_weronika", name="unease",
                       object="weronika", strength=0.4, clock="monthly")
        ]
        self.apply([
            {"mood": {"valence": "+L", "energy": "+L"}},
            {"rel": {"who": "weronika", "tension": "+M"}},
            {"lingering": {"name": "unease", "object": "weronika",
                           "size": "L", "clock": "monthly"}},
        ])
        self.assertEqual(self.state["person"]["mood"]["valence"], 1.0)
        self.assertEqual(self.state["person"]["mood"]["energy"], 1.0)
        self.assertEqual(
            self.state["person"]["relationships"]["weronika"]["tension"], 1.0)
        strengths = [
            item["strength"] for item in self.state["person"]["mood"]["lingering"]
            if item["object"] == "weronika"
        ]
        self.assertEqual(strengths, [0.75])

    def test_decisions_five_forms(self) -> None:
        actions = self.apply([
            {"other": {"who": "rysiek", "secret": "manual", "revealed": True}},
            {"social": {"who": "alina", "now": True}},
        ])
        secret = self.state["others"]["rysiek"]["secrets"]["manual"]
        self.assertEqual(secret["revealed_day"], 3)
        self.assertEqual(secret["how"], "card:test")
        self.assertEqual(actions[-1], {"social_now": {"who": "alina", "now": True}})
        notes = [entry["payload"] for entry in self.log.entries
                 if entry["kind"] == "note"]
        self.assertFalse(any("social_deferred" in note for note in notes))

    def test_card_and_option_and_social_outcomes(self) -> None:
        card = {
            "id": "s_fence",
            "effects": [{"flag": {"name": "saw_fence", "value": True}}],
            "options": [{"id": "answer", "default": True,
                         "effects": [{"rel": {"who": "weronika", "tension": "-S"}}]}],
        }
        effects.apply_card(self.state, card, rec=self.rec,
                           config={"effect_sizes": {"S": 0.05}}, drawer=self.drawer)
        effects.apply_option(self.state, card, "answer", rec=self.rec,
                             config={"effect_sizes": {"S": 0.05}}, drawer=self.drawer)
        self.assertTrue(self.state["person"]["flags"]["saw_fence"])
        self.assertEqual(self.state["person"]["relationships"]["weronika"]["tension"], 0.05)
        config = {"social_outcomes": {
            "matter_settled": {"tension": -0.05, "closeness": 0.03},
            "asked:<want>": {"want_status": "asked"},
            "secret_told:<id>": {"secret_revealed": True, "unresolved_added": True},
            "nothing": {},
        }}
        self.state["person"]["relationships"]["zbigniew"] = schema.new(
            "Relationship", person_id="zbigniew", closeness=0.35, tension=0.7,
            hidden_tension=0.0, hidden_halflife=None, last_contact_day=0,
            last_contact_kind="in_person", unresolved=["the i20"])
        self.assertTrue(effects.apply_social_outcome(
            self.state, "matter_settled", "weronika", rec=self.rec,
            config=config, day=3))
        self.assertTrue(effects.apply_social_outcome(
            self.state, "asked:coffee", "zbigniew", rec=self.rec,
            config=config, day=3))
        self.assertEqual(self.state["others"]["zbigniew"]["wants"]["coffee"], "asked")
        self.assertTrue(effects.apply_social_outcome(
            self.state, "secret_told:manual", "zbigniew", rec=self.rec,
            config=config, day=3))
        self.assertEqual(
            self.state["others"]["zbigniew"]["secrets"]["manual"]["revealed_day"], 3)
        self.assertFalse(effects.apply_social_outcome(
            self.state, "not_in_the_table", "zbigniew", rec=self.rec,
            config=config, day=3))


if __name__ == "__main__":
    unittest.main()
