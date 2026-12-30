"""Joins of facts: AnyOf ('A, or B' of different kinds inside a list that must all hold), AllOf ('A and B' inside
a tier's alternatives); the one end a GRACE follows; weight borne from above (HANGING) and by the obeying robot.
Every case is from the invented example game (X119 surge, X142 crates); each test has a control."""

import unittest
from dataclasses import replace

from game_model import *
from game_model.comply import cost
from game_model.typecheck import FieldError

from .helpers import example, plus

A, O = Tested.ACTOR, Tested.OTHER_ROBOT


def touches(part, things, support=Support.CONTACT, robot=A, touching=True):
    return Touches(robot=robot, part=part, things=tuple(things), excludes=(), via=(), within=(), touching=touching,
                   support=support)


class AnyOfCases(unittest.TestCase):
    """'A crate is placed if it is not touching a robot of that alliance, and A. touching the floor of the dock,
    or B. resting on a stacked crate' (contact in one case, support in the other)."""

    def setUp(self):
        s = example()
        self.crate, self.floor, self.stacked = s.get("piece.crate"), s.get("thing.floor"), s.get("ach.crate-stacked")
        self.robot = s.get("thing.robot")
        self.src = s.get("ach.crate-stacked").sources

    def placed(self, *conditions):
        return Achievement(id="ach.crate-placed", label="crate placed", sources=self.src, actor=Actor.PIECE,
                           test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(self.crate,),
                                         conditions=conditions))

    def test_cases_of_different_kinds_are_one_state(self):
        """Catches a regression where cases of different kinds are one state no longer holds."""
        either = AnyOf(cases=(touches(self.crate, (self.floor,)),
                              touches(self.crate, (Copy(of=self.stacked, side=Side.ANY),), Support.SOME)))
        row = self.placed(touches(self.crate, (Copy(of=self.robot, side=Side.OWN),), touching=False), either)
        s = plus(example(), row)
        self.assertIs(s.get("ach.crate-placed").test.conditions[1], either)
        self.assertEqual(len(row.test.defining), 3)  # checks see each case
        with self.assertRaisesRegex(FieldError, "at least two cases"):  # control: one case is the condition itself
            AnyOf(cases=(touches(self.crate, (self.floor,)),))

    def test_each_case_is_checked_like_a_condition(self):
        """Catches a regression where each case is checked like a condition no longer holds."""
        bare = AnyOf(cases=(touches(self.crate, (self.floor,)), touches(self.crate, (self.robot,))))
        self.placed(bare)  # in a piece state the robot bare is 'that robot'
        with self.assertRaisesRegex(FieldError, "named bare"):  # control: in a robot's state it must say whose
            Achievement(id="ach.r", label="r", sources=self.src, actor=Actor.ROBOT, test=Observed(
                nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                conditions=(AnyOf(cases=(touches(self.robot, (self.floor,)), touches(self.robot, (self.robot,)))),)))

    def test_a_rule_with_either_condition_states_its_bound_once(self):
        """Catches a regression where a rule with either condition states its bound once no longer holds."""
        s = example()
        mass = s.get("limit.mass")
        dock, start = s.get("zone.dock"), s.get("zone.start")
        where = AnyOf(cases=tuple(InZone(robot=A, part=self.robot, test=ZoneTest.PARTLY_IN, zones=(Copy(of=z, side=Side.OWN),))
                                  for z in (dock, start)))
        row = replace(mass, id="limit.mass-either", conditions=(where,))
        self.assertIn("any of (", __import__("game_model.comply", fromlist=["x"]).condition_text(row.conditions))
        with self.assertRaisesRegex(FieldError, "groups"):  # control: a count in groups is never a case
            replace(mass, id="limit.x", conditions=(AnyOf(cases=(
                Measured(subject=s.get("ach.crate-stacked"), measure=Measure.COUNT, basis=Basis.MEASURED,
                         per=(Per.EACH_ROBOT,), least=Count(2), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED,
                         groups=Groups.SETS), where.cases[0])),))


class AllOfInTiers(unittest.TestCase):
    """'Minor. If repeated, major. If repeated and it gains an advantage, major and a card'."""

    def setUp(self):
        s = example()
        rule = s.get("limit.loaded-times")
        minor, major, card = (s.get(i) for i in ("pen.minor", "pen.major", "pen.dq-card"))
        give = lambda p: Sanction(penalty=p, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT)
        both = AllOf(parts=(Trigger.REPEATED, Trigger.GAINS_ADVANTAGE))
        tiers = (Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE, effects=(give(minor),)),
                 Tier(when=(), applies_if=(Trigger.REPEATED,), stated="", combine=Combine.REPLACE, effects=(give(major),)),
                 Tier(when=(), applies_if=(both,), stated="", combine=Combine.REPLACE, effects=(give(major), give(card))))
        self.s = plus(s, replace(rule, id="limit.loaded-escalating", consequences=tiers))
        self.rule = self.s.get("limit.loaded-escalating")

    def tiers(self, *triggers):
        return cost(self.s, self.rule, set(triggers)).tiers

    def test_both_facts_together(self):
        """Catches a regression where both facts together no longer holds."""
        self.assertEqual(self.tiers(Trigger.REPEATED, Trigger.GAINS_ADVANTAGE), [2])
        self.assertEqual(self.tiers(Trigger.REPEATED), [1])  # control: one fact alone
        self.assertEqual(self.tiers(Trigger.GAINS_ADVANTAGE), [0])  # control: the other alone

    def test_an_all_of_needs_two_parts_and_words_when_it_has_words(self):
        """Catches a regression where an all of needs two parts and words when it has words no longer holds."""
        with self.assertRaisesRegex(FieldError, "at least two different parts"):
            AllOf(parts=(Trigger.REPEATED,))
        with self.assertRaisesRegex(FieldError, "give `stated`"):  # control: words inside an AllOf need `stated`
            Tier(when=(), applies_if=(AllOf(parts=(Trigger.REPEATED, Trigger.OTHER_STATED)),), stated="",
                 combine=Combine.ADD, effects=self.rule.consequences[0].effects)


class GraceEnd(unittest.TestCase):
    """X119: the surge lasts 8 s or until 3 crates. A grace 'on the end of the 8 s' follows the timed end only."""

    def test_a_grace_names_the_end_it_follows(self):
        """Catches a regression where a grace names the end it follows no longer holds."""
        s = example()
        grace, timed, counted = s.get("dim.surge-grace"), s.get("dim.surge-time"), s.get("dim.surge-crates")
        for end in (timed, counted):
            row = replace(grace, id="dim.surge-grace-end", reference=end)
            back = plus(s, row)
            self.assertIs(back.get("dim.surge-grace-end").reference, end)
        with self.assertRaisesRegex(FieldError, "the end a GRACE follows"):  # control: not this state's end
            replace(grace, id="dim.x", reference=s.get("dim.crate-side"))
        with self.assertRaisesRegex(FieldError, "the end a GRACE follows"):  # control: only a GRACE has an end
            replace(timed, id="dim.y", reference=counted)

    def test_a_release_keeps_it(self):
        """Catches a regression where a release keeps it no longer holds."""
        from game_model.serial import season_from_json, season_to_json
        s = example()
        row = replace(s.get("dim.surge-grace"), id="dim.surge-grace-end", reference=s.get("dim.surge-time"))
        back = season_from_json(season_to_json(plus(s, row)))
        self.assertEqual(back.get("dim.surge-grace-end").reference.id, "dim.surge-time")


class WhoseWeight(unittest.TestCase):
    def test_hanging_is_support_from_above(self):
        """Catches a regression where hanging is support from above no longer holds."""
        s = example()
        robot, field = s.get("thing.robot"), s.get("thing.field")
        self.assertIs(touches(robot, (field,), Support.HANGING).support, Support.HANGING)
        with self.assertRaisesRegex(FieldError, "what bears the weight"):  # control: support names its bearer
            touches(robot, (), Support.HANGING)

    def test_the_obeying_robot_holds_up_another(self):
        """Catches a regression where the obeying robot holds up another no longer holds."""
        s = example()
        robot = s.get("thing.robot")
        held = touches(robot, (A,), Support.ALL, robot=O)
        rule = replace(s.get("req.perch-protection"), id="req.no-carrying", involves=(Copy(of=robot, side=Side.OWN),),
                       demands=(held,), conditions=(), consequences=())
        self.assertEqual(rule.demands[0].things, (A,))
        with self.assertRaisesRegex(FieldError, "ACTOR only when the other robot"):  # control: the actor itself
            touches(robot, (A,), Support.ALL, robot=A)


if __name__ == "__main__":
    unittest.main()
