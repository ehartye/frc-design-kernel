"""A state's own conditions: the four kinds a rule has, and the time it is itself (Observed.when)."""

import unittest

from game_model import *
from game_model.score import LogError, score
from game_model.typecheck import FieldError

from .helpers import happened, log, without_gaps

BLUE, RED = Alliance.BLUE, Alliance.RED


def seen(nature, involves=(), conditions=(), when=()):
    return Observed(nature=nature, judged_by=Judge.OFFICIALS, involves=tuple(involves), conditions=tuple(conditions),
                    when=tuple(when))


def touch(part, things, touching=True):
    return Touches(robot=Tested.ACTOR, part=part, things=tuple(things), excludes=(), via=(), within=(),
                   touching=touching)


class StateConditions(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()
        self.src = (self.s.get("src.x142"),)
        self.crate, self.robot = self.s.get("piece.crate"), self.s.get("thing.robot")
        self.still, self.pin = self.s.get("ach.crate-still-at-start"), self.s.get("ach.pin")

    def state(self, actor, test, ident="ach.t"):
        return Achievement(id=ident, label="t", sources=self.src, actor=actor, test=test)

    def test_piece_state_names_another_state_of_the_same_piece(self):
        """Catches a regression where piece state names another state of the same piece no longer holds."""
        not_still = InState(robot=Tested.ACTOR, state=self.still, holds=False)
        self.state(Actor.PIECE, seen(Nature.STATE, (self.crate,), (not_still,)))  # control: the same kind
        other = Piece(id="piece.ball", label="ball", sources=self.src, shape=Shape.BALL, firmness=Firmness.RIGID,
                      belongs=Belonging.SHARED)
        with self.assertRaisesRegex(FieldError, "same piece"):
            self.state(Actor.PIECE, seen(Nature.STATE, (other,), (not_still,)))
        with self.assertRaisesRegex(FieldError, "is a piece state"):
            self.state(Actor.ROBOT, seen(Nature.STATE, (), (InState(robot=Tested.ACTOR, state=self.still,
                                                                    holds=True),)))
        with self.assertRaisesRegex(FieldError, "piece state"):  # nor in a rule's conditions
            Tier(when=(), applies_if=(not_still,), stated="", combine=Combine.REPLACE,
                 effects=(Sanction(penalty=self.s.get("pen.minor"), times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),))

    def test_measured_count_in_a_state(self):
        """Catches a regression where measured count in a state no longer holds."""
        loaded = self.s.get("ach.loaded")
        self.assertIsInstance(loaded.test.conditions[0], Measured)  # the example's robot state
        two_on_perch = Measured(subject=self.s.get("ach.on-perch"), measure=Measure.COUNT, basis=Basis.MEASURED,
                                per=(Per.EACH_ALLIANCE,), least=Count(2), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED)
        self.state(Actor.ALLIANCE, seen(Nature.STATE, (), (two_on_perch,)))  # an alliance counts its robots' states
        with self.assertRaisesRegex(FieldError, "alliance or element states only"):  # control: not by InState
            self.state(Actor.ALLIANCE, seen(Nature.STATE, (), (InState(robot=Tested.ACTOR, state=self.pin,
                                                                       holds=True),)))

    def test_touching_an_element_state(self):
        """Catches a regression where touching an element state no longer holds."""
        high, perch = self.s.get("ach.perch-set-high"), self.s.get("thing.perch")
        on_high = self.s.get("ach.on-high-perch")
        self.assertIs(on_high.test.conditions[0].things[0].of, high)  # control: the example's form
        with self.assertRaisesRegex(FieldError, "exists once per owner"):  # whose perch: a Copy
            touch(self.robot, (high,))
        with self.assertRaisesRegex(FieldError, "states of an element it touches"):  # one way only
            self.state(Actor.ROBOT, seen(Nature.STATE, (), (
                touch(self.robot, (Copy(of=perch, side=Side.OWN),)),
                InState(robot=Tested.ACTOR, state=Copy(of=high, side=Side.OWN), holds=True))))
        self.state(Actor.ROBOT, seen(Nature.STATE, (), (  # control: an element it does not touch
            touch(self.robot, (Copy(of=self.s.get("thing.bin"), side=Side.OWN),)),
            InState(robot=Tested.ACTOR, state=Copy(of=high, side=Side.OWN), holds=True))))

    def test_example_scores_the_setting_once(self):
        """Catches a regression where example scores the setting once no longer holds."""
        blue = [happened("ach.on-perch", "period.main", robot=1), happened("ach.on-high-perch", "period.main", robot=1)]
        self.assertEqual(score(self.s, log(blue, [])).alliances[BLUE].match_points, Points(10))


class WhenItCounts(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()

    def credit(self, blue, red):
        r = score(self.s, log(blue, red))
        return r.alliances[BLUE].other_credit, r.alliances[RED].other_credit

    def test_both_alliances_in_the_window(self):
        """Catches a regression where both alliances in the window no longer holds."""
        call = lambda period: happened("ach.call-pressed", period)
        self.assertEqual(self.credit([call("period.call-window")], [call("period.call-window")]),
                         (OtherCredit(1), OtherCredit(1)))
        self.assertEqual(self.credit([call("period.call-window")], []), (OtherCredit(0), OtherCredit(0)))  # control
        for wrong in ("period.main", "period.closing", None):  # outside, or not inside the window
            with self.assertRaisesRegex(LogError, "Observed.when"):
                score(self.s, log([call(wrong)], []))

    def test_credit_period_of_its_own_award(self):
        """An achievement with points may be listed under its award's credit period, if that shares time."""
        s, main = self.s, self.s.get("period.main")
        ach = Achievement(id="ach.t", label="t", sources=(s.get("src.x143"),), actor=Actor.ALLIANCE,
                          test=seen(Nature.EVENT, (Copy(of=s.get("thing.call-button"), side=Side.OWN),),
                                    when=(s.get("period.call-window"),)))
        aw = Award(id="award.t", label="t", sources=ach.sources, achievement=ach, value=Points(1), during=(main,),
                   assessed=CountedUntil(until=Instant(120)), levels=(MatchLevel.QUALIFICATION,))
        s2 = Season(list(s) + [ach, aw])
        self.assertEqual(score(s2, log([happened("ach.t", "period.main", 2)], [])).alliances[BLUE].match_points,
                         Points(2))
        with self.assertRaisesRegex(LogError, "Observed.when"):  # control: not its credit period, no shared time
            score(s2, log([happened("ach.t", "period.opening")], []))


if __name__ == "__main__":
    unittest.main()
