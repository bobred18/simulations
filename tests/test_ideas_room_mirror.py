"""sim/ideas/sources.py copies the room's radio and shelf picks (it may not
import sim.room).  These tests tie the copy to the room code, so a change in
one without the other fails here.
"""

from __future__ import annotations

import unittest

from sim.core import draws as draws_module
from sim.ideas import sources
from sim.room import answers


ITEMS = [{"id": f"i{n:02d}", "kind": kind}
         for n, kind in enumerate(["art", "nature", "history", "trades",
                                   "how_things_work", "motoring", "everyday"] * 3)]


class RoomMirrorTests(unittest.TestCase):
    def test_shelf_weights_match_room(self) -> None:
        for openness in (0, 17, 40, 63, 100):
            for intellect in (0, 25, 58, 100):
                state = {"person": {"dials": {"openness": openness,
                                              "intellect": intellect}}}
                self.assertEqual(sources._shelf_weights(state),
                                 answers.shelf_kind_weights(state))

    def test_kind_and_item_choice_match_room(self) -> None:
        state = {"person": {"dials": {"openness": 41, "intellect": 66}}}
        weights = answers.shelf_kind_weights(state)
        for step in range(200):
            u = (step * 0.618034) % 1.0
            self.assertEqual(sources._choose(weights, u),
                             draws_module.choose(weights, u))
            kind = draws_module.choose(weights, u)
            self.assertEqual(sources._shelf_item(type("W", (), {"shelf": ITEMS})(), kind, u),
                             answers.shelf_item(ITEMS, kind, u))
            self.assertEqual(sources._radio_item(type("W", (), {"radio": ITEMS})(), u),
                             answers.radio_item(ITEMS, u))


if __name__ == "__main__":
    unittest.main()
