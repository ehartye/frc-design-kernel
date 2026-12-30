"""States between two robots: the other robot in their definition (Tested.OTHER_ROBOT), sizes taken from it, the
pair-reference check, and 'from the robot' in a state's own size. Fixtures: the invented example game."""

import unittest

from game_model import *
from game_model.typecheck import FieldError
from game_model.validate import validate

from .helpers import example, plus


class Pairs(unittest.TestCase):
    def setUp(self):
        self.s = example()
        self.src, self.robot = self.s.get("src.x113"), self.s.get("thing.robot")
        self.opp = Copy(of=self.robot, side=Side.OPPONENT)

    def state(self, ident, conditions=(), involves=(), actor=Actor.ROBOT, **kw):
        return Achievement(id=ident, label=ident, sources=(self.src,), actor=actor,
                           test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=involves,
                                         conditions=conditions, **kw))

    def size(self, ident, of, reference, measure=Measure.DISTANCE):
        return Dimension(id=ident, label=ident, sources=(self.src,), of=of, measure=measure, reference=reference,
                         value=Band(nominal=Length(2, "m"), least=Length(2, "m"), most=Blank.NOT_APPLICABLE,
                                    exactness=Exactness.EXACT))

    def test_other_robot_in_a_state_between_two_robots(self):
        """Catches a regression where other robot in a state between two robots no longer holds."""
        moved = self.state("ach.moved")
        self.size("dim.moved", moved, Blank.NOT_APPLICABLE, Measure.TRAVEL)
        either = (InState(robot=Tested.ACTOR, state=moved, holds=False),
                  InState(robot=Tested.OTHER_ROBOT, state=moved, holds=False))
        self.state("ach.pin-2", either, involves=(self.opp,))  # control: 'either robot has moved'
        with self.assertRaisesRegex(FieldError, "OTHER_ROBOT, the one it acts on"):  # it acts on no robot
            self.state("ach.pin-3", either)

    def test_size_from_the_other_robot(self):
        """Catches a regression where size from the other robot no longer holds."""
        apart = self.state("ach.apart", involves=(self.opp,))
        self.size("dim.apart", apart, Tested.OTHER_ROBOT)  # control: '2 m apart from each other'
        alone = self.state("ach.alone")
        with self.assertRaisesRegex(FieldError, "OTHER_ROBOT"):
            self.size("dim.alone", alone, Tested.OTHER_ROBOT)
        with self.assertRaisesRegex(FieldError, "OTHER_ROBOT"):  # ACTOR is no reference
            self.size("dim.apart-2", apart, Tested.ACTOR)

    def test_pair_reference_check(self):
        """Catches a regression where pair reference check no longer holds."""
        apart = self.state("ach.apart", involves=(self.opp,))
        good = self.size("dim.apart", apart, Tested.OTHER_ROBOT)
        self.assertEqual(validate(plus(self.s, apart, good)), [])  # control
        nearest = self.size("dim.apart", apart, self.opp)
        found = validate(plus(self.s, apart, nearest))
        self.assertEqual({p.check for p in found}, {"pair-reference"})
        self.assertIn("Tested.OTHER_ROBOT", found[0].message)
        pinned = self.size("dim.apart", apart, Copy(of=self.s.get("ach.pin"), side=Side.OPPONENT))  # any pinned one
        self.assertEqual({p.check for p in validate(plus(self.s, apart, pinned))}, {"pair-reference"})

    def test_from_the_robot_in_a_state_size(self):
        """Catches a regression where from the robot in a state size no longer holds."""
        launch = Achievement(id="ach.launch", label="launch", sources=(self.src,), actor=Actor.ROBOT,
                             test=Observed(nature=Nature.EVENT, judged_by=Judge.OFFICIALS,
                                           involves=(Copy(of=self.s.get("piece.crate"), side=Side.ANY),)))
        self.size("dim.launch", launch, self.robot)  # control: 'comes to rest 2 m from the robot': the one in it
        with self.assertRaisesRegex(FieldError, "say whose"):  # a field thing's size names whose robot
            self.size("dim.bin", self.s.get("thing.bin"), self.robot)

    def test_ended_by_messages_name_ended_by(self):
        """Catches a regression where ended by messages name ended by no longer holds."""
        with self.assertRaisesRegex(FieldError, "field ended_by"):
            self.state("ach.t", involves=(), ended_by=(InState(robot=Tested.ACTOR, state=ThisState(side=Side.OPPONENT),
                                                               holds=True),))


if __name__ == "__main__":
    unittest.main()
