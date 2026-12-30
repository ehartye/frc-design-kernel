"""A state that begins on one condition and runs on others (begun_by), points per counted item past a number
(Award.each_beyond, Happened.counted), the angle between neighbouring copies (ANGULAR_SPACING), and field things
never part of a robot. Fixtures: the invented example game."""

import unittest
from fractions import Fraction

from game_model import *
from game_model.comply import Claim, check_robot
from game_model.score import Happened, LogError, score
from game_model.typecheck import FieldError

from .helpers import NA, example, log, plus, without_gaps


def state(ident, actor=Actor.ROBOT, **kw):
    return Achievement(id=ident, label=ident, sources=(example().get("src.x113"),), actor=actor,
                       test=Observed(nature=kw.pop("nature", Nature.STATE), judged_by=Judge.OFFICIALS, **kw))


class BegunBy(unittest.TestCase):
    def setUp(self):
        self.s = example()
        self.pin, robot = self.s.get("ach.pin"), self.s.get("thing.robot")
        self.opp = (Copy(of=robot, side=Side.OPPONENT),)
        self.contact = self.pin.test.begun_by
        self.apart = InState(robot=Tested.ACTOR, state=self.s.get("ach.pin-apart"), holds=False)

    def test_the_example_pin_begins_by_contact_and_runs_without_it(self):
        """Catches a regression where the example pin begins by contact and runs without it no longer holds."""
        self.assertEqual(self.pin.test.conditions[0].holds, False)  # the pauses hold False; no contact there
        self.assertFalse(any(isinstance(c, Touches) for c in self.pin.test.conditions))
        state("ach.t1", involves=self.opp, begun_by=self.contact, conditions=(self.apart,))  # control

    def test_begun_by_only_on_a_state_that_can_begin_again(self):
        """Catches a regression where begun by only on a state that can begin again no longer holds."""
        with self.assertRaisesRegex(FieldError, "begun_by"):
            state("ach.t2", involves=self.opp, begun_by=self.contact, nature=Nature.EVENT)
        with self.assertRaisesRegex(FieldError, "decided once"):
            state("ach.t3", involves=self.opp, begun_by=self.contact, decided_at=Instant(0))
        with self.assertRaisesRegex(FieldError, "begun_by"):  # ever_in holds to the end; never with a start or end
            state("ach.t4", involves=self.opp, conditions=(self.apart,), begun_by=self.contact,
                  ever_in=(self.s.get("period.main"),))
        with self.assertRaisesRegex(FieldError, "ever_in"):
            state("ach.t5", involves=self.opp, conditions=(self.apart,), ever_in=(self.s.get("period.main"),),
                  ended_by=self.pin.test.ended_by)

    def test_begun_by_is_checked_like_conditions(self):
        """Catches a regression where begun by is checked like conditions no longer holds."""
        robot = self.s.get("thing.robot")
        bare = Touches(robot=Tested.ACTOR, part=robot, things=(robot,), excludes=(), via=(), within=(), touching=True)
        with self.assertRaisesRegex(FieldError, "field begun_by: .*named bare"):
            state("ach.t6", involves=self.opp, begun_by=(bare,))
        with self.assertRaisesRegex(FieldError, "only in a state between two robots"):  # control: no pair here
            state("ach.t7", involves=(), begun_by=self.contact)


class EachBeyond(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()
        on_perch, main = self.s.get("ach.on-perch"), self.s.get("period.main")
        count = Measured(subject=on_perch, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ALLIANCE,),
                         least=Count(2), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED)
        self.crowd = state("ach.crowded-perch", Actor.ALLIANCE, involves=(), conditions=(count,))
        self.award = Award(id="award.crowded-perch", label="2 per robot past the first", sources=self.crowd.sources,
                           achievement=self.crowd, value=Points(2), during=(main,), levels=(MatchLevel.QUALIFICATION,),
                           assessed=CheckedAt(at=Instant(122), reached_by=NA), each_beyond=Count(1))
        self.season = plus(self.s, self.crowd, self.award)

    def points(self, **line):
        h = Happened(achievement="ach.crowded-perch", period="period.main", robot=NA, count=1, **line)
        return score(self.season, log([h], [])).alliances[Alliance.BLUE].match_points

    def test_pays_once_per_counted_item_past_the_number(self):
        """Catches a regression where pays once per counted item past the number no longer holds."""
        self.assertEqual(self.points(counted=3), Points(4))
        self.assertEqual(self.points(counted=2), Points(2))  # control: two robots, once

    def test_the_log_must_say_how_many_were_counted(self):
        """Catches a regression where the log must say how many were counted no longer holds."""
        with self.assertRaisesRegex(LogError, "counted"):
            self.points()
        with self.assertRaisesRegex(LogError, "allows"):  # one robot: the state does not hold
            self.points(counted=1)
        plain = plus(self.s, self.crowd)
        with self.assertRaisesRegex(LogError, "only for a state"):  # no award pays per item
            score(plain, log([Happened(achievement="ach.crowded-perch", period="period.main", robot=NA, count=1,
                                       counted=3)], []))

    def test_each_beyond_needs_one_count_in_the_state(self):
        """Catches a regression where each beyond needs one count in the state no longer holds."""
        left = self.s.get("ach.left-start")
        with self.assertRaisesRegex(FieldError, "each_beyond"):
            Award(**{**{f: getattr(self.award, f) for f in Award.__dataclass_fields__}, "achievement": left})
        Award(**{**{f: getattr(self.award, f) for f in Award.__dataclass_fields__}, "achievement": left,
                 "each_beyond": NA})  # control: once per occurrence


class AngularSpacing(unittest.TestCase):
    def setUp(self):
        self.s = example()
        robot, src = self.s.get("thing.robot"), self.s.get("src.x110")
        self.number = Thing(id="thing.robot-number", label="robot number", sources=(src,), kind=ThingKind.ROBOT_PART,
                            belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_STATED, part_of=(robot,))
        self.limit = Limit(id="limit.number-apart", label="numbers about a quarter turn apart", sources=(src,),
                           subject=self.number, measure=Measure.ANGULAR_SPACING, basis=Basis.MEASURED,
                           per=(Per.EACH_ROBOT,), least=Angle(90), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED,
                           or_meets=(), reference=Blank.NOT_APPLICABLE, excludes=(), when=(Stage.INSPECTION,),
                           conditions=(), judged_by=Judge.INSPECTORS, allowance=(), consequences=())

    def test_the_nearest_copies_are_checked(self):
        """Catches a regression where the nearest copies are checked no longer holds."""
        s = plus(self.s, self.number, self.limit)
        claim = lambda deg: Claim(subject="thing.robot-number", measure=Measure.ANGULAR_SPACING,
                                  basis=Basis.MEASURED, value=Angle(deg), when=(), per=("EACH_ROBOT",))
        status = lambda deg: {f.rule: f for f in check_robot(s, [claim(deg)])}["limit.number-apart"].status
        self.assertEqual(status(90), "PASS")  # 3 sides of a box: the nearest are 90 apart
        self.assertEqual(status(Fraction(15)), "FAIL")  # control: side by side on one face

    def test_an_angle_not_a_length(self):
        """Catches a regression where an angle not a length no longer holds."""
        from dataclasses import replace
        with self.assertRaisesRegex(FieldError, "takes Angle"):
            replace(self.limit, least=Length(1))


class FieldThingsOffRobots(unittest.TestCase):
    def test_a_marking_on_a_robot_is_a_robot_part(self):
        """Catches a regression where a marking on a robot is a robot part no longer holds."""
        s = example()
        bumpers, field_ = s.get("thing.bumpers"), s.get("thing.field")
        def mark(kind, whole):
            return Thing(id="thing.mark", label="mark", sources=(s.get("src.x102"),), kind=kind,
                         belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=(whole,))
        with self.assertRaisesRegex(FieldError, "ROBOT_PART"):
            mark(ThingKind.MARKING, bumpers)
        mark(ThingKind.ROBOT_PART, bumpers)  # control
        mark(ThingKind.MARKING, field_)  # control: tape on the field


if __name__ == "__main__":
    unittest.main()
