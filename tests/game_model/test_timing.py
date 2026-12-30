"""States held once reached (ever_in), occurrences that end for good (ended_by), states that act on another robot
(InState through Copy, ThisState), and the dead-at-check check. Fixtures: the invented example game."""

import unittest

from game_model import *
from game_model.score import LogError, score
from game_model.typecheck import FieldError
from game_model.validate import validate

from .helpers import example, happened, log, plus, swap, without_gaps


def state(ident, conditions=(), involves=(), nature=Nature.STATE, **kw):
    return Achievement(id=ident, label=ident, sources=(example().get("src.x113"),), actor=Actor.ROBOT,
                       test=Observed(nature=nature, judged_by=Judge.OFFICIALS, involves=involves,
                                     conditions=conditions, **kw))


class Timing(unittest.TestCase):
    def setUp(self):
        self.s = example()
        self.pushed, self.pin = self.s.get("ach.pushed-on-perch"), self.s.get("ach.pin")
        self.closing, self.robot = self.s.get("period.closing"), self.s.get("thing.robot")
        self.touch = self.pushed.test.conditions

    def test_dead_at_check(self):
        """Catches a regression where dead at check no longer holds."""
        self.assertEqual(validate(self.s), [])  # control: ever_in, held to the perch check at 122 s
        dead = swap(self.s, "ach.pushed-on-perch", test=Observed(
            nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(), conditions=self.touch, when=(self.closing,)))
        found = validate(dead)
        self.assertEqual({p.check for p in found}, {"dead-at-check"})
        self.assertIn("ever_in", found[0].message)
        self.assertEqual(found[0].row, "ach.pushed-on-perch")

    def test_ever_in_is_a_state_with_conditions(self):
        """Catches a regression where ever in is a state with conditions no longer holds."""
        state("ach.t1", self.touch, ever_in=(self.closing,))  # control
        for kw in ({"when": (self.closing,)}, {"decided_at": Instant(100)}):
            with self.assertRaisesRegex(FieldError, "ever_in"):
                state("ach.t2", self.touch, ever_in=(self.closing,), **kw)
        with self.assertRaisesRegex(FieldError, "ever_in"):
            state("ach.t3", (), ever_in=(self.closing,))
        with self.assertRaisesRegex(FieldError, "ever_in"):
            state("ach.t4", self.touch, nature=Nature.EVENT, ever_in=(self.closing,))

    def test_ended_by_and_this_state_acting_on_it(self):
        """Catches a regression where ended by and this state acting on it no longer holds."""
        opp = Copy(of=self.robot, side=Side.OPPONENT)
        pinned = InState(robot=Tested.ACTOR, state=ThisState(side=Side.OPPONENT), holds=True)
        state("ach.t5", involves=(opp,), ended_by=(pinned,))  # control: the example's pin form
        with self.assertRaisesRegex(FieldError, "ended_by"):
            state("ach.t6", involves=(opp,), nature=Nature.EVENT, ended_by=(pinned,))
        with self.assertRaisesRegex(FieldError, "act on"):  # a state that acts on no robot
            state("ach.t7", self.touch, ended_by=(pinned,))
        with self.assertRaisesRegex(FieldError, "act on"):  # a pin acts on opponents, not partners
            state("ach.t8", involves=(opp,), ended_by=(InState(robot=Tested.ACTOR, state=ThisState(side=Side.OWN),
                                                               holds=True),))
        ram = self.s.get("req.no-ram")
        with self.assertRaisesRegex(FieldError, "ThisState"):  # never in a rule
            Requirement(**{**{f: getattr(ram, f) for f in Requirement.__dataclass_fields__},
                           "conditions": (InState(robot=Tested.OTHER_ROBOT, state=ThisState(side=Side.OPPONENT),
                                                  holds=True),)})

    def test_shared_piece_state_naming_that_robot_reads_from_the_other_side(self):
        """Catches a regression where shared piece state naming that robot reads from the other side no longer holds."""
        src = self.s.get("src.x142")
        ball = Piece(id="piece.ball", label="ball", sources=(src,), shape=Shape.BALL, firmness=Firmness.RIGID,
                     belongs=Belonging.SHARED)
        def piece_state(ident, involves):
            return Achievement(id=ident, label=ident, sources=(src,), actor=Actor.PIECE,
                               test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=involves))
        held = piece_state("ach.ball-held", (ball, self.robot))  # 'a ball that robot controls'
        Copy(of=held, side=Side.OPPONENT)  # 'a ball an opponent controls': the same definition, read from the other side
        loose = piece_state("ach.ball-loose", (ball,))
        with self.assertRaisesRegex(FieldError, "SHARED"):  # control: names no side and no 'that robot'
            Copy(of=loose, side=Side.OPPONENT)

    def test_score_lists_ever_in_under_its_window(self):
        """Catches a regression where score lists ever in under its window no longer holds."""
        s = without_gaps()
        score(s, log([happened("ach.pushed-on-perch", "period.closing", robot=2)], []))  # control
        with self.assertRaisesRegex(LogError, "ever_in"):
            score(s, log([happened("ach.pushed-on-perch", "period.opening", robot=2)], []))

    def test_score_reads_a_state_acting_on_it_from_the_other_side(self):
        """Catches a regression where score reads a state acting on it from the other side no longer holds."""
        main = self.s.get("period.main")
        held = state("ach.held-by-pin", conditions=(InState(robot=Tested.ACTOR, state=Copy(of=self.pin, side=Side.OPPONENT),
                                                            holds=True),))
        award = Award(id="award.held", label="held", sources=held.sources, achievement=held, value=Points(1),
                      during=(main,), assessed=CheckedAt(at=Instant(120), reached_by=Blank.NOT_APPLICABLE),
                      levels=(MatchLevel.QUALIFICATION,))
        s = plus(without_gaps(), held, award)
        red_pins = [happened("ach.pin", "period.main", robot=3)]
        result = score(s, log([happened("ach.held-by-pin", "period.main", robot=1)], red_pins))  # another robot pins
        self.assertEqual(result.alliances[Alliance.BLUE].match_points, Points(1))
        with self.assertRaisesRegex(LogError, "ach.pin"):  # no opponent robot pins it
            score(s, log([happened("ach.held-by-pin", "period.main", robot=1)], []))


if __name__ == "__main__":
    unittest.main()
