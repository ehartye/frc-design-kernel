"""Whose view a state is read from, 'that robot itself', allowed numbers by kind, and loading. Each with a control.
Fixtures are from the invented example game, plus a shared ball invented here."""

import unittest

from game_model import *
from game_model.applies import applies
from game_model.comply import Claim, check_robot
from game_model.season import rows_in_module
from game_model.typecheck import FieldError
from game_model.validate import validate

from .helpers import example, plus


def own(row):
    return Copy(of=row, side=Side.OWN)


def opp(row):
    return Copy(of=row, side=Side.OPPONENT)


def touches(part, things, excludes=(), within=(), touching=True, who=Tested.ACTOR):
    return Touches(robot=who, part=part, things=tuple(things), excludes=tuple(excludes), via=(), within=tuple(within),
                   touching=touching)


def state(ident, actor, involves, conditions=()):
    s = example()
    return Achievement(id=ident, label=ident, sources=(s.get("src.x142"),), actor=actor,
                       test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=tuple(involves),
                                     conditions=tuple(conditions)))


def rule(ident, demands, actor=None):
    s = example()
    return Requirement(id=ident, label=ident, sources=(s.get("src.x142"),), actor=actor or s.get("thing.robot"),
                       must=Must.MUST_NOT, involves=(), excludes=(), demands=tuple(demands), when=(Stage.WHOLE_MATCH,),
                       conditions=(), judged_by=Judge.OFFICIALS, allowance=(), consequences=())


class SharedPieceStates(unittest.TestCase):
    """A ball any alliance may score: 'scored in a bin' is inside the bin and not touching a robot of that alliance."""

    def setUp(self):
        s = self.s = example()
        src = s.get("src.x142")
        self.robot = s.get("thing.robot")
        self.ball = Piece(id="piece.ball", label="ball", sources=(src,), shape=Shape.BALL, firmness=Firmness.RIGID,
                          belongs=Belonging.SHARED, term=Blank.NOT_STATED)
        self.inside = Zone(id="zone.bin-inside", label="inside the bin", sources=(src,), form=ZoneForm.VOLUME,
                           belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Blank.NOT_STATED,
                           tape=Blank.NOT_STATED, part_of=(s.get("thing.bin"),), term=Blank.NOT_STATED)
        self.scored = state("ach.ball-scored", Actor.PIECE, (self.ball,), (
            InZone(robot=Tested.ACTOR, part=self.ball, test=ZoneTest.ENTIRELY_IN, zones=(own(self.inside),)),
            touches(self.ball, (own(self.robot),), touching=False)))
        self.on_floor = state("ach.ball-on-floor", Actor.PIECE, (self.ball,),
                              (touches(self.ball, (s.get("thing.floor"),)),))
        # the needed facts of a kind of piece: its size, its total and its mass (here not stated)
        self.s = plus(s, NotStated(id="notstated.ball-mass", label="ball weight", role=Blank.NOT_APPLICABLE,
                                   measure=Measure.MASS, stage=Blank.NOT_APPLICABLE, piece=self.ball,
                                   reason="no weight is given for the ball"),
                      Dimension(id="dim.ball-diameter", label="ball", sources=(src,), of=self.ball,
                                   measure=Measure.DIAMETER, reference=Blank.NOT_APPLICABLE,
                                   value=Band(nominal=Length(1), least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                              exactness=Exactness.NOMINAL)),
                      Supply(id="supply.balls", label="balls", sources=(src,), piece=self.ball, at=s.get("thing.field"),
                             whose=Belonging.SHARED, least=Count(4), most=Count(4), chosen=Choice.FIXED, share_of=()))

    def test_opponent_view_of_a_side_relative_state(self):
        """Catches a regression where opponent view of a side relative state no longer holds."""
        no_touch = rule("req.ball-hands-off", (touches(self.robot, (opp(self.scored),)),))
        self.assertEqual(validate(plus(self.s, no_touch)), [])
        Copy(of=self.scored, side=Side.ANY)  # either alliance's view also loads

    def test_side_free_shared_state_takes_no_copy(self):  # control: nothing to read from another side
        """Catches a regression where side free shared state takes no copy no longer holds."""
        with self.assertRaisesRegex(FieldError, "SHARED"):
            Copy(of=self.on_floor, side=Side.OPPONENT)

    def test_own_view_is_the_bare_state(self):
        """Catches a regression where own view is the bare state no longer holds."""
        with self.assertRaisesRegex(FieldError, "bare it is read from the one the row is about"):
            Copy(of=self.scored, side=Side.OWN)

    def test_state_built_on_a_side_relative_state_is_side_relative(self):
        """Catches a regression where state built on a side relative state is side relative no longer holds."""
        not_scored = state("ach.ball-not-scored", Actor.PIECE, (self.ball,),
                           (InState(robot=Tested.ACTOR, state=self.scored, holds=False),))
        descore = rule("req.no-descore", (Causes(change=opp(not_scored), within=(opp(self.inside),), prevents=False),))
        self.assertEqual(validate(plus(self.s, descore)), [])

    def test_empty_within(self):
        """Catches a regression where empty within no longer holds."""
        far = rule("req.far", (touches(self.robot, (self.scored,), within=(opp(self.inside),)),))
        self.assertEqual({p.check for p in validate(plus(self.s, far))}, {"empty-within"})
        right = rule("req.right", (touches(self.robot, (opp(self.scored),), within=(opp(self.inside),)),))
        free = rule("req.free", (touches(self.robot, (self.on_floor,), within=(opp(self.inside),)),))
        self.assertEqual(validate(plus(self.s, right, free)), [])  # controls


class ThatRobotItself(unittest.TestCase):
    def setUp(self):
        self.s = example()
        self.robot, self.crate = self.s.get("thing.robot"), self.s.get("piece.crate")

    def test_bare_robot_in_a_piece_state(self):  # the example's "controlled" state names that robot bare
        """Catches a regression where bare robot in a piece state no longer holds."""
        controlled = self.s.get("ach.crate-controlled")
        self.assertIs(controlled.test.conditions[0].things[0], self.robot)
        state("ach.crate-loose", Actor.PIECE, (self.crate,), (touches(self.crate, (), excludes=(self.robot,),
                                                                        touching=False),))

    def test_bare_robot_refused_outside_piece_states(self):
        """Catches a regression where bare robot refused outside piece states no longer holds."""
        with self.assertRaisesRegex(FieldError, "only for a piece state"):
            state("ach.bumped", Actor.ROBOT, (), (touches(self.robot, (self.robot,)),))
        with self.assertRaisesRegex(FieldError, "only for a piece state"):
            rule("req.no-bump", (touches(self.robot, (self.robot,)),))
        rule("req.no-bump", (touches(self.robot, (opp(self.robot),)),))  # control


class AllowedNumbersByKind(unittest.TestCase):
    """'Ports 2100-2110 for both kinds, 2200 for kind A only, 7000-7010 for both.'"""

    def setUp(self):
        s = self.s = example()
        src, robot = s.get("src.x114"), s.get("thing.robot")

        def part(ident):
            return Thing(id=ident, label=ident, sources=(src,), kind=ThingKind.ROBOT_PART,
                         belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(robot,))
        self.a, self.b = part("thing.port-a"), part("thing.port-b")
        self.ports = Thing(id="thing.ports", label="ports", sources=(src,), kind=ThingKind.GROUPING,
                           belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(),
                           members=(self.a, self.b))

    def limit(self, only=None):
        def way(lo, hi, only=()):
            return Bound(basis=Basis.SETTING, least=IdNumber(lo), most=IdNumber(hi), edges=Edges.ALLOWED, only=only)
        return Limit(id="limit.ports", label="ports", sources=(self.s.get("src.x114"),), subject=self.ports,
                     measure=Measure.ID_NUMBER, basis=Basis.SETTING, per=(Per.EACH_ITEM,), least=IdNumber(2100),
                     most=IdNumber(2110), edges=Edges.ALLOWED,
                     or_meets=(way(2200, 2200, only or (self.a,)), way(7000, 7010)),
                     reference=Blank.NOT_APPLICABLE, excludes=(), when=(Stage.INSPECTION,), conditions=(),
                     judged_by=Judge.INSPECTORS, allowance=(), consequences=())

    def verdict(self, *claims):
        season = plus(self.s, self.limit())
        made = [Claim(subject=who, measure=Measure.ID_NUMBER, basis=Basis.SETTING, value=IdNumber(n), when=())
                for who, n in claims]
        return next(f.status for f in check_robot(season, made) if f.rule == "limit.ports")

    def test_each_number_meets_its_own_way(self):
        """Catches a regression where each number meets its own way no longer holds."""
        self.assertEqual(self.verdict(("thing.port-a", 2200)), "PASS")
        self.assertEqual(self.verdict(("thing.port-a", 2105), ("thing.port-a", 7005)), "PASS")  # two ports, two ways
        self.assertEqual(self.verdict(("thing.port-b", 2200)), "FAIL")  # 2200 is for kind A only
        self.assertEqual(self.verdict(("thing.ports", 2200)), "FAIL")  # the group as a whole: ways for every kind
        self.assertEqual(self.verdict(("thing.port-b", 7001)), "PASS")  # control

    def test_only_names_members(self):
        """Catches a regression where only names members no longer holds."""
        with self.assertRaisesRegex(FieldError, "not members"):
            self.limit(only=(self.s.get("thing.battery"),))


class Loading(unittest.TestCase):
    def test_rows_in_nested_containers(self):
        """Catches a regression where rows in nested containers no longer holds."""
        s = example()
        a, b = s.get("thing.bin"), s.get("thing.perch")
        self.assertEqual(rows_in_module({"PARTS": {"x": (a, [b])}}), [a, b])
        self.assertEqual(rows_in_module({"__hidden__": (a,)}), [])  # control

    def test_applies_with_a_copy_in_an_element_state(self):
        """Catches a regression where applies with a copy in an element state no longer holds."""
        s = example()
        full = state("ach.bin-full", Actor.ELEMENT, (s.get("thing.bin"), Copy(of=s.get("piece.crate"), side=Side.ANY)))
        found = applies(plus(s, full), "thing.bin")
        self.assertIsInstance(found, list)


if __name__ == "__main__":
    unittest.main()
