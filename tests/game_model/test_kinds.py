"""Allow-lists over a kind of item, others in the state being defined, states decided at a moment, part states
with contact, 'that person' in a piece state, and a Limit's own bounds for some members. Each with a control.
Fixtures are from the invented example game, plus parts invented here."""

import unittest
from dataclasses import replace

from game_model import *
from game_model.applies import applies
from game_model.comply import Claim, check_robot
from game_model.serial import season_from_json, season_to_json
from game_model.typecheck import FieldError
from game_model.validate import validate

from .helpers import example, plus


def own(row):
    return Copy(of=row, side=Side.OWN)


def touches(part, things=(), excludes=(), touching=True, who=Tested.ACTOR):
    return Touches(robot=who, part=part, things=tuple(things), excludes=tuple(excludes), via=(), within=(),
                   touching=touching)


def state(ident, actor, involves=(), conditions=(), **more):
    return Achievement(id=ident, label=ident, sources=(example().get("src.x142"),), actor=actor,
                       test=Observed(nature=more.pop("nature", Nature.STATE), judged_by=Judge.OFFICIALS,
                                     involves=tuple(involves), conditions=tuple(conditions), **more))


def part(ident, whole=None, kind=ThingKind.ROBOT_PART):
    s = example()
    return Thing(id=ident, label=ident, sources=(s.get("src.x114"),), kind=kind, belongs=Belonging.EACH_ROBOT,
                 copies=Blank.NOT_APPLICABLE, part_of=(whole or s.get("thing.robot"),))


def allow_list(ident, items, among=(), must=Must.ONLY_THESE, actor=None):
    s = example()
    return Requirement(id=ident, label=ident, sources=(s.get("src.x114"),), actor=actor or s.get("thing.robot"),
                       must=must, among=tuple(among), involves=tuple(own(i) for i in items), excludes=(), demands=(),
                       when=(Stage.INSPECTION,), conditions=(), judged_by=Judge.INSPECTORS, allowance=(),
                       consequences=())


class AllowListKinds(unittest.TestCase):
    """'The only motors permitted: M1, M2' and 'the only controllers permitted: C1' on one robot."""

    def setUp(self):
        self.s = example()
        self.motor, self.kind_c = self.s.get("thing.motor"), part("thing.controller-kind")
        self.c1 = part("thing.controller-c1")
        self.lists = allow_list("req.controller-list", (self.c1,), among=(self.kind_c,))

    def bearing(self, season, row_id, rule_id):
        return [b.how for b in applies(season, row_id) if b.rule.id == rule_id]

    def test_each_list_binds_only_its_kind(self):
        """Catches a regression where each list binds only its kind no longer holds."""
        season = plus(self.s, self.kind_c, self.c1, self.lists)
        self.assertEqual(self.bearing(season, "thing.controller-c1", "req.motor-list"), [])
        self.assertEqual(self.bearing(season, "thing.motor-m1", "req.controller-list"), [])
        self.assertEqual(self.bearing(season, "thing.motor-m1", "req.motor-list"), ["APPLIES"])
        self.assertEqual(self.bearing(season, "thing.motor", "req.motor-list"), ["APPLIES"])  # the kind itself
        bare = allow_list("req.controller-list", (self.c1,))  # control: no kind, so it reaches every part
        self.assertEqual(self.bearing(plus(self.s, self.kind_c, self.c1, bare), "thing.motor-m1",
                                      "req.controller-list"), ["APPLIES"])

    def test_check_asks_for_the_kind(self):
        """Catches a regression where check asks for the kind no longer holds."""
        bare = allow_list("req.controller-list", (self.c1,))
        found = [p.row for p in validate(plus(self.s, self.kind_c, self.c1, bare)) if p.check == "allow-list-kind"]
        self.assertEqual(found, ["req.controller-list"])
        self.assertFalse([p for p in validate(plus(self.s, self.kind_c, self.c1, self.lists))
                          if p.check == "allow-list-kind"])  # control
        materials = allow_list("req.pad-materials", (self.c1,), actor=self.s.get("thing.bumper-pad"))
        self.assertFalse([p for p in validate(plus(self.s, self.kind_c, self.c1, materials))
                          if p.check == "allow-list-kind"])  # a part as actor: what it contains

    def test_among_only_on_allow_lists(self):
        """Catches a regression where among only on allow lists no longer holds."""
        with self.assertRaisesRegex(FieldError, "only an allow-list"):
            allow_list("req.x", (self.c1,), among=(self.kind_c,), must=Must.MUST)
        with self.assertRaisesRegex(FieldError, "the robot or the actor"):
            allow_list("req.x", (self.c1,), among=(self.s.get("thing.robot"),))


class OthersInThisState(unittest.TestCase):
    """'Touching only its perch, crates and other robots that are themselves on their perch'."""

    def test_example_state_says_it(self):
        """Catches a regression where example state says it no longer holds."""
        perch = example().get("ach.on-perch")
        self.assertIn(ThisState(side=Side.ANY), perch.test.conditions[1].excludes)
        again = season_from_json(season_to_json(example()))  # a release keeps it
        self.assertEqual(again.get("ach.on-perch"), perch)

    def test_only_in_a_state_of_its_own(self):
        """Catches a regression where only in a state of its own no longer holds."""
        s = example()
        robot, field = s.get("thing.robot"), s.get("thing.field")
        state("ach.t", Actor.ROBOT, conditions=(touches(robot, (), (field, ThisState(side=Side.OWN)), False),))
        with self.assertRaisesRegex(FieldError, "own definition"):
            Requirement(id="req.t", label="t", sources=(s.get("src.x142"),), actor=robot, must=Must.MUST_NOT,
                        involves=(), excludes=(), demands=(touches(robot, (ThisState(side=Side.ANY),)),),
                        when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                        consequences=())
        with self.assertRaisesRegex(FieldError, "side is"):
            ThisState(side=Side.SAME_COPY)


class DecidedAtAMoment(unittest.TestCase):
    """'A driver may not touch anything outside the station they started the match in.'"""

    def setUp(self):
        s = self.s = example()
        self.driver, self.station = s.get("thing.driver"), s.get("zone.station")
        self.inside = InZone(robot=Tested.ACTOR, part=self.driver, test=ZoneTest.ENTIRELY_IN, zones=(own(self.station),))

    def test_started_in(self):
        """Catches a regression where started in no longer holds."""
        started = state("ach.started-in-station", Actor.PERSON, conditions=(self.inside,), decided_at=Instant(0))
        self.assertEqual(started.test.decided_at, Instant(0))
        state("ach.in-station", Actor.PERSON, conditions=(self.inside,))  # control: tested whenever used
        # with no conditions, the judge's decision at that moment ('declared bypassed before the match')
        state("ach.declared", Actor.ROBOT, decided_at=Instant(0))
        for bad in ({"when": (self.s.get("period.opening"),)}, {"nature": Nature.EVENT}, {"decided_at": Instant(-1)}):
            with self.assertRaisesRegex(FieldError, "decided_at"):
                state("ach.t", Actor.PERSON, **{"conditions": (self.inside,), "decided_at": Instant(0), **bad})

    def test_place_in_involves_points_to_it(self):
        """Catches a regression where place in involves points to it no longer holds."""
        with self.assertRaisesRegex(FieldError, "decided_at"):
            state("ach.t", Actor.PERSON, involves=(own(self.station),))


class ContactOfPartsAndPeople(unittest.TestCase):
    def test_part_state_with_contact(self):
        """Catches a regression where part state with contact no longer holds."""
        s = example()
        console = Thing(id="thing.console", label="console", sources=(s.get("src.x116"),), kind=ThingKind.TEAM_EQUIPMENT,
                        belongs=Belonging.EACH_TEAM, copies=Count(1), part_of=())
        held = touches(console, (own(s.get("thing.driver")),))
        state("ach.console-held", Actor.PART, (console,), (held,))  # 'held by a driver of its team'
        with self.assertRaisesRegex(FieldError, "part state's on the part"):
            state("ach.t", Actor.PART, (console,), (touches(s.get("thing.robot"), (own(s.get("thing.driver")),)),))

    def test_a_part_state_names_its_own_robot_bare(self):
        """Catches a regression where a part state names its own robot bare no longer holds."""
        s = example()
        robot, arm = s.get("thing.robot"), part("thing.arm")
        # 'a part that came off its robot': not touching the robot it is part of, the robot bare
        state("ach.arm-off", Actor.PART, (arm,), (touches(arm, (robot,), touching=False),), nature=Nature.EVENT)
        with self.assertRaisesRegex(FieldError, "named bare"):  # control: a robot's own state still says whose
            state("ach.t", Actor.ROBOT, conditions=(touches(robot, (robot,)),))

    def test_a_pair_state_touches_the_robot_it_acts_on(self):
        """Catches a regression where a pair state touches the robot it acts on no longer holds."""
        s = example()
        pin, robot = s.get("ach.pin"), s.get("thing.robot")
        contact = touches(robot, (Tested.OTHER_ROBOT,))
        self.assertIn(Tested.OTHER_ROBOT, pin.test.begun_by[0].things)  # the example's pin types its contact
        back = season_from_json(season_to_json(s)).get("ach.pin")
        self.assertEqual(back.test.begun_by[0].things, (Tested.OTHER_ROBOT,))  # and a release keeps it
        with self.assertRaisesRegex(FieldError, "only in a state between two robots"):  # control: one robot's state
            state("ach.t", Actor.ROBOT, conditions=(contact,))
        with self.assertRaisesRegex(FieldError, "named in its conditions"):  # control: the opponent copy twice
            state("ach.t", Actor.ROBOT, (Copy(of=robot, side=Side.OPPONENT),),
                  (touches(robot, (Copy(of=robot, side=Side.OPPONENT),)),))
        with self.assertRaisesRegex(FieldError, "only inside a state between two robots"):  # control: in a rule
            replace(s.get("limit.pin-time"), conditions=(contact,))
        with self.assertRaisesRegex(FieldError, "ACTOR only when the other robot"):  # control: ACTOR touching itself
            touches(robot, (Tested.ACTOR,))

    def test_that_person_in_a_piece_state(self):
        """Catches a regression where that person in a piece state no longer holds."""
        s = example()
        crate, driver = s.get("piece.crate"), s.get("thing.driver")
        state("ach.crate-held", Actor.PIECE, (crate,), (touches(crate, (driver,)),))  # 'held by that driver'
        with self.assertRaisesRegex(FieldError, "named bare"):  # control: elsewhere a driver says whose
            state("ach.t", Actor.ROBOT, conditions=(touches(s.get("thing.robot"), (driver,)),))


class OwnBoundsForSomeMembers(unittest.TestCase):
    """'Kinds A and B 2100-2110; kind C 80' (no entry is for every kind)."""

    def test_own_bounds_only(self):
        """Catches a regression where own bounds only no longer holds."""
        s = example()
        a, b, c = (part(f"thing.port-{k}") for k in "abc")
        ports = Thing(id="thing.ports", label="ports", sources=(s.get("src.x114"),), kind=ThingKind.GROUPING,
                      belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(), members=(a, b, c))
        limit = Limit(id="limit.ports", label="ports", sources=(s.get("src.x114"),), subject=ports,
                      measure=Measure.ID_NUMBER, basis=Basis.SETTING, per=(Per.EACH_ITEM,), least=IdNumber(2100),
                      most=IdNumber(2110), edges=Edges.ALLOWED, only=(a, b),
                      or_meets=(Bound(basis=Basis.SETTING, least=IdNumber(80), most=IdNumber(80), edges=Edges.ALLOWED,
                                      only=(c,)),),
                      reference=Blank.NOT_APPLICABLE, excludes=(), when=(Stage.INSPECTION,), conditions=(),
                      judged_by=Judge.INSPECTORS, allowance=(), consequences=())
        season = plus(s, a, b, c, ports, limit)

        def verdict(who, n):
            claim = Claim(subject=who, measure=Measure.ID_NUMBER, basis=Basis.SETTING, value=IdNumber(n), when=())
            return next(f.status for f in check_robot(season, [claim]) if f.rule == "limit.ports")
        self.assertEqual(verdict("thing.port-c", 80), "PASS")
        self.assertEqual(verdict("thing.port-c", 2105), "FAIL")  # 2100-2110 is for A and B only
        self.assertEqual(verdict("thing.port-a", 2105), "PASS")  # control
        self.assertEqual(verdict("thing.port-a", 80), "FAIL")


class UnknownWord(unittest.TestCase):
    def test_names_the_words(self):
        """Catches a regression where names the words no longer holds."""
        with self.assertRaisesRegex(AttributeError, "RIGID, FLEXIBLE, INFLATED"):
            Firmness.FOAM
        self.assertIs(Firmness.FLEXIBLE, Firmness["FLEXIBLE"])  # control


if __name__ == "__main__":
    unittest.main()
