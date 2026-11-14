from __future__ import annotations

import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from sim.core import config as config_module
from sim.core import schema
from sim.world.plan import plan_day


def _card(card_id, kind, kind_name):
    return {
        "id": card_id, "kind": kind, "scale": "personal", "beat": "event",
        "title": card_id, "text": "A short card for the diet test.",
        "source": {"type": "authored", "ref": "test", "transposed": False,
                   "real_people": []},
        "date": None,
        "window": {"from_day": 1, "to_day": 28, "weekdays": [], "time": None},
        "needs": [], "people": [], "places": [], "options": None,
        "effects": [{"flag": {"name": f"seen_{card_id}", "value": True}}],
        "followups": [], "trace": None, "weight": 1.0, "cooldown_days": 0,
        "max_uses": 1000, "salience_bonus": 0, "tags": [],
        "kind_name": kind_name,
    }


class DietWorld:
    def __init__(self, config, diet):
        self.root_seed = "5eedd1e7"
        self.config = config
        self.run_dir = "."
        self._salt = ""
        self.diet = diet
        self.people = {}
        self.pupils = []
        self.arrival_pupils = []
        self.pupils_by_id = {}
        self.timetable = {}
        self.start = date(2026, 11, 11)
        self.deck = [
            _card("p_event_1", "P", "personal"),
            _card("p_event_2", "P", "personal"),
            _card("s_event_1", "S", "social"),
            _card("s_event_2", "S", "social"),
            _card("w_event_1", "W", "world"),
            _card("w_event_2", "W", "world"),
        ]
        self.deck_by_id = {card["id"]: card for card in self.deck}

    def salt(self, _fork_id):
        return self._salt

    def fork(self, _fork_id):
        return {"diet": self.diet, "salt": self._salt}

    def days(self):
        return 28

    def day(self, number):
        return {"day": number, "date": self.date(number), "items": [],
                "line": "Weather line."}

    def date(self, number):
        return (self.start + timedelta(days=number - 1)).isoformat()

    def weekday(self, _number):
        return "Saturday"

    def pupil_data(self, _pupil_id):
        return {}


class DietRateTests(unittest.TestCase):
    def test_event_rate_and_first_kind_shares(self) -> None:
        config, _hash = config_module.load_config(None)
        state = schema.fixture_fork_state()
        pairs = 10_000
        for diet in ("S", "A", "B", "C", "D", "E"):
            world = DietWorld(config, diet)
            events = 0
            kinds = {"personal": 0, "social": 0, "world": 0}
            for index in range(pairs):
                world._salt = f"diet-{diet}-{index}"
                day = index % 28 + 1
                plan = plan_day(state, day, world, write_plan=False)
                if plan.get("event_drawn"):
                    events += 1
                    kind = plan.get("event_kind")
                    if kind in kinds:
                        kinds[kind] += 1
            rate = events / pairs
            expected = config["P_EVENT"][diet]
            self.assertLessEqual(
                abs(rate - expected), 0.02,
                f"{diet}: event rate {rate:.4f}, expected {expected:.4f}")
            for kind, share in config["KIND_WEIGHTS"][diet].items():
                measured = kinds[kind] / max(1, events)
                self.assertLessEqual(
                    abs(measured - share), 0.02,
                    f"{diet}: {kind} {measured:.4f}, expected {share:.4f}")


if __name__ == "__main__":
    unittest.main()
