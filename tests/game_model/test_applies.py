"""`applies`: every rule bearing on a thing, sorted by how, following structure as well as pointers."""

import unittest

from game_model import Belonging, Blank, Copy, Side, Thing, ThingKind
from game_model.applies import applies

from .helpers import example, plus, swap


def how(season, row_id):
    return {b.rule.id: b.how for b in applies(season, row_id)}


class Applies(unittest.TestCase):
    def setUp(self):
        self.s = example()

    def test_rule_on_the_thing_itself(self):
        """Catches a regression where rule on the thing itself no longer holds."""
        self.assertEqual(how(self.s, "thing.battery")["limit.battery-voltage"], "APPLIES")  # control

    def test_size_rules_on_the_whole_bind_its_parts(self):
        """Catches a regression where size rules on the whole bind its parts no longer holds."""
        found = how(self.s, "thing.motor-m1")
        self.assertEqual(found["limit.height"], "APPLIES")        # the robot's height includes the motor
        self.assertEqual(found["limit.motor-count"], "APPLIES")   # a member of the counted group
        self.assertNotIn("req.no-ram", found)                     # how the robot plays is not about its motor

    def test_exclusion_is_reported_not_dropped(self):
        """Catches a regression where exclusion is reported not dropped no longer holds."""
        self.assertEqual(how(self.s, "thing.battery")["limit.mass"], "LEAVES_OUT")
        self.assertEqual(how(self.s, "thing.robot")["limit.mass"], "APPLIES")  # control

    def test_rules_on_parts_and_conditions(self):
        """Catches a regression where rules on parts and conditions no longer holds."""
        self.assertEqual(how(self.s, "thing.robot")["limit.wire-gauge"], "ON_ITS_PARTS")
        dock = how(self.s, "zone.dock")
        self.assertEqual(dock["limit.height-in-dock"], "CONDITION")
        self.assertEqual(dock["req.opening-dock-crates"], "NAMED")

    def test_a_kind_of_piece_finds_rules_on_its_states(self):
        """Catches a regression where a kind of piece finds rules on its states no longer holds."""
        found = how(self.s, "piece.crate")
        self.assertEqual(found["req.no-eject"], "NAMED")              # through the state 'crate left the field'
        self.assertEqual(found["req.leave-starting-crates"], "NAMED")
        self.assertNotIn("limit.mass", found)                         # control: nothing to do with crates

    def test_an_allow_list_exception_is_not_allowed(self):
        # "only motor kinds M1 and M2, except M2 units of the old housing": the exception comes off the list
        """Catches a regression where an allow list exception is not allowed no longer holds."""
        m2 = self.s.get("thing.motor-m2")
        old = Thing(id="thing.old-m2", label="M2 in the old housing", sources=m2.sources, kind=ThingKind.ROBOT_PART,
                    belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(m2,))
        s = swap(plus(self.s, old), "req.motor-list", excludes=(Copy(of=old, side=Side.OWN),))
        self.assertEqual(how(s, "thing.old-m2")["req.motor-list"], "APPLIES")
        self.assertIn("off the list", next(b.why for b in applies(s, "thing.old-m2") if b.rule.id == "req.motor-list"))
        self.assertEqual(how(s, "thing.battery")["limit.mass"], "LEAVES_OUT")  # control: a plain rule leaves it out

    def test_a_whole_less_some_parts(self):
        # "the robot (bumpers excluded) may not be wider than 1 m": binds every part but the bumpers
        """Catches a regression where a whole less some parts no longer holds."""
        body = self.s.get("thing.robot-less-bumpers")
        width = swap(self.s, "limit.mass", subject=body, excludes=())
        self.assertEqual(how(width, "thing.motor-m1")["limit.mass"], "APPLIES")  # a part of the robot, not left out
        self.assertIn("all of thing.robot but thing.bumpers",
                      next(b.why for b in applies(width, "thing.motor-m1") if b.rule.id == "limit.mass"))
        self.assertEqual(how(width, "thing.bumpers")["limit.mass"], "LEAVES_OUT")
        self.assertEqual(how(width, "thing.bumper-pad")["limit.mass"], "LEAVES_OUT")  # a part of what is left out
        self.assertEqual(how(width, "thing.robot")["limit.mass"], "ON_ITS_PARTS")  # control: the whole itself

    def test_only_things_zones_and_pieces(self):
        """Catches a regression where only things zones and pieces no longer holds."""
        with self.assertRaises(KeyError):
            applies(self.s, "ach.pin")


if __name__ == "__main__":
    unittest.main()
