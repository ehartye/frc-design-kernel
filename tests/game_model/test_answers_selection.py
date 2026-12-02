"""What the answers select, as the reconciliation of the real seasons against their manuals found it must: every
mass limit on the robot or its parts, starting rules that place the robot on the field (not in a zone each robot
carries with it), and a part with a role of its own that never stands in for the whole robot."""

import unittest
from dataclasses import replace

from game_model import *
from game_model.answers import answers
from game_model import forms
from game_model.needed import lacking, plays, reading

from .helpers import example, plus
from .test_answers import without


def limit(ident, subject, most, when=(Stage.INSPECTION,), least=Unbounded.UNBOUNDED, basis=Basis.MEASURED,
          excludes=()):
    s = example()
    return Limit(id=ident, label=ident, sources=(s.get("src.x110"),), subject=subject, measure=Measure.MASS,
                 basis=basis, per=(Per.EACH_ITEM,), least=least, most=most, edges=Edges.ALLOWED, or_meets=(),
                 reference=Blank.NOT_APPLICABLE, excludes=excludes, when=when, conditions=(),
                 judged_by=Judge.INSPECTORS, allowance=(), consequences=())


def thing(ident, kind, part_of=(), members=(), roles=(), leaves_out=(), term=Blank.NOT_STATED):
    s = example()
    return Thing(id=ident, label=ident, term=term, sources=(s.get("src.x110"),), kind=kind,
                 belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=part_of, members=members, roles=roles,
                 leaves_out=leaves_out)


class MassLimits(unittest.TestCase):
    def test_every_mass_limit_on_the_robot_side(self):
        """Catches mass limits left out of the answers because their subject plays no part role: a limit on a
        robot part with no role (a battery's stated weight), and on a group of the robot and its spare mechanisms
        (everything brought to inspection), are listed with the robot's own. Control: a mass limit on a field
        thing is not a robot mass limit."""
        s = example()
        robot = s.get("thing.robot")
        cell = thing("thing.cell", ThingKind.ROBOT_PART, part_of=(robot,))
        spare = thing("thing.spare", ThingKind.ROBOT_PART, part_of=(robot,))
        brought = thing("thing.brought", ThingKind.GROUPING, members=(robot, spare))
        perch = s.get("thing.perch")
        season = plus(s, cell, spare, brought,
                      limit("limit.cell-mass", cell, Mass(6), when=(Stage.ALWAYS,), least=Mass(5),
                            basis=Basis.STATED_BY_MAKER),
                      limit("limit.brought-mass", brought, Mass(70)),
                      limit("limit.perch-mass", perch, Mass(200)))
        mass = answers(season)["limits"]["mass"]
        rows = sorted(e["trace"]["rows"][0] for e in mass)  # the limit itself; rules costing it follow it
        self.assertEqual(rows, ["limit.brought-mass", "limit.cell-mass", "limit.mass"])


class StartingRules(unittest.TestCase):
    def test_a_zone_each_robot_carries_is_not_where_it_starts(self):
        """Catches a rule on the robot's own outline at the start (its frame within the bumper zone, a zone each
        robot carries with it) answered as where a robot starts, or counted by `check` as the starting rule.
        Control: the example's rule placing the robot in its start zone is answered, and a season with only the
        carried-zone rule is reported as lacking where a robot starts."""
        s = example()
        robot = s.get("thing.robot")
        carried = Zone(id="zone.carried", label="band around the robot", term=Blank.NOT_STATED,
                       sources=(s.get("src.x108"),), form=ZoneForm.VOLUME, belongs=Belonging.EACH_ROBOT,
                       copies=Count(1), top=Blank.NOT_STATED, tape=Blank.NOT_APPLICABLE, part_of=())
        within = Requirement(id="req.within-band", label="robot within its band", sources=(s.get("src.x108"),),
                             actor=robot, must=Must.MUST, involves=(), excludes=(),
                             demands=(InZone(robot=Tested.ACTOR, part=robot, test=ZoneTest.ENTIRELY_IN,
                                             zones=(Copy(of=carried, side=Side.OWN),)),),
                             when=(Stage.MATCH_START,), conditions=(), judged_by=Judge.INSPECTORS, allowance=(),
                             consequences=())
        season = plus(s, carried, within)
        starting = [r for e in answers(season)["field"]["starting"] for r in e["trace"]["rows"]]
        self.assertEqual(starting, ["req.start-position"])  # control: the start zone rule stays
        only_carried = without(season, "req.start-position")
        self.assertIn("where a robot starts", " ".join(m for _, m in lacking(only_carried)))
        self.assertNotIn("where a robot starts", " ".join(m for _, m in lacking(season)))  # control


class RolesOfTheirOwn(unittest.TestCase):
    def test_a_part_with_its_own_role_never_plays_the_robot(self):
        """Catches a part that plays a role of its own (a frame perimeter that leaves out minor protrusions)
        answered as the whole robot because it leaves something out. Control: a part with no role of its own that
        leaves out the bumpers still plays the robot."""
        s = example()
        robot = s.get("thing.robot")
        nub = thing("thing.nub", ThingKind.ROBOT_PART, part_of=(robot,))
        outline = thing("thing.outline", ThingKind.ROBOT_PART, part_of=(robot,), roles=(PartRole.PERIMETER,),
                        leaves_out=(nub,), term="outline")
        season = without(plus(s, nub, outline), *(r.id for r in s.of_type(NotStated)
                                                   if r.role is PartRole.PERIMETER))
        self.assertTrue(plays(outline, PartRole.PERIMETER))
        self.assertFalse(plays(outline, PartRole.ROBOT))
        robot_role = next(e for e in answers(season)["limits"]["roles"] if e["role"] == "ROBOT")
        self.assertNotIn("thing.outline", robot_role["trace"]["rows"])
        self.assertTrue(plays(s.get("thing.robot-less-bumpers"), PartRole.ROBOT))  # control

    def test_a_part_picked_out_by_place_never_plays_the_robot(self):
        """Catches a part picked out by where it is ('its parts outside its frame, except its bumpers': part of the
        robot, leaving out the bumpers, placed by an EXTENSION Dimension) answered as the robot less its bumpers,
        so the robot's role lists a part of it. Control: the same Thing with no Dimension placing it is the whole
        less the bumpers and plays the robot."""
        s = example()
        robot, bumpers = s.get("thing.robot"), s.get("thing.bumpers")
        outside = thing("thing.outside", ThingKind.ROBOT_PART, part_of=(robot,), leaves_out=(bumpers,))
        place = Dimension(id="dim.outside", label="beyond the robot's outline", sources=(s.get("src.x110"),),
                          of=outside, measure=Measure.EXTENSION, reference=Copy(of=robot, side=Side.OWN),
                          value=Band(nominal=Blank.NOT_STATED, least=Length(0), most=Blank.NOT_STATED,
                                     exactness=Exactness.EXACT))

        def robot_rows(season):
            return next(e for e in answers(season)["limits"]["roles"] if e["role"] == "ROBOT")["trace"]["rows"]
        self.assertNotIn("thing.outside", robot_rows(plus(s, outside, place)))
        self.assertIn("thing.robot-less-bumpers", robot_rows(plus(s, outside, place)))
        self.assertIn("thing.outside", robot_rows(plus(s, outside)))  # control

    def test_the_rest_of_a_part_picked_out_by_place_never_plays_the_robot(self):
        """Catches the complement of a part picked out by place ('its bumpers and parts inside its frame': the robot
        less its parts outside the frame) answered as the robot: it is picked out by the same place. Control: with no
        Dimension placing the outside parts, the robot less them plays the robot."""
        s = example()
        robot, bumpers = s.get("thing.robot"), s.get("thing.bumpers")
        outside = thing("thing.outside", ThingKind.ROBOT_PART, part_of=(robot,), leaves_out=(bumpers,))
        inside = thing("thing.inside", ThingKind.ROBOT_PART, part_of=(robot,), leaves_out=(outside,))
        place = Dimension(id="dim.outside", label="beyond the robot's outline", sources=(s.get("src.x110"),),
                          of=outside, measure=Measure.EXTENSION, reference=Copy(of=robot, side=Side.OWN),
                          value=Band(nominal=Blank.NOT_STATED, least=Length(0), most=Blank.NOT_STATED,
                                     exactness=Exactness.EXACT))

        def robot_rows(season):
            return next(e for e in answers(season)["limits"]["roles"] if e["role"] == "ROBOT")["trace"]["rows"]
        self.assertNotIn("thing.inside", robot_rows(plus(s, outside, inside, place)))
        self.assertIn("thing.inside", robot_rows(plus(s, outside, inside)))  # control


    def test_the_checks_judge_a_part_picked_out_by_place_as_the_answers_do(self):
        """Catches a check that calls `plays` outside `reading(season)` (F16), so it takes a part picked out by
        place ('its parts outside its frame, except its bumpers') for the robot less its bumpers while the answers
        do not: a TOP_ABOVE-from-the-floor limit on that part is not the robot's height to the one-form check, and
        a mass limit on it asks no role of the parts it leaves out, the same whether the check runs inside
        `reading(season)` or not. Control: with no Dimension placing the part, both checks take it for the robot
        less its bumpers."""
        s = example()
        robot, bumpers = s.get("thing.robot"), s.get("thing.bumpers")
        outside = thing("thing.outside", ThingKind.ROBOT_PART, part_of=(robot,), leaves_out=(bumpers,))
        loose = thing("thing.loose", ThingKind.ROBOT_PART, part_of=(robot,))
        place = Dimension(id="dim.outside", label="beyond the robot's outline", sources=(s.get("src.x110"),),
                          of=outside, measure=Measure.EXTENSION, reference=Copy(of=robot, side=Side.OWN),
                          value=Band(nominal=Blank.NOT_STATED, least=Length(0), most=Blank.NOT_STATED,
                                     exactness=Exactness.EXACT))
        top = replace(s.get("limit.height"), id="limit.outside-top", subject=outside, measure=Measure.TOP_ABOVE,
                      reference=Datum.FLAT_FLOOR)
        mass = limit("limit.outside-mass", outside, Mass(5), excludes=(loose,))

        def flagged(season):
            return sorted((p.check, p.row) for p in forms.one_form(season) + forms.needed(season)
                          if p.row in ("limit.outside-top", "limit.outside-mass"))
        placed_season = plus(s, outside, loose, place, top, mass)
        self.assertEqual(flagged(placed_season), [])
        with reading(placed_season):
            self.assertEqual(flagged(placed_season), [])
        self.assertEqual(flagged(plus(s, outside, loose, top, mass)),
                         [("needed", "limit.outside-mass"), ("one-form", "limit.outside-top")])  # control


class SizesInAState(unittest.TestCase):
    def test_a_size_of_a_field_elements_state_is_among_its_sizes(self):
        """Catches a size the manual states for a field element in one of its settings (a perch's top when set high,
        written as a Dimension of the element's state) left out of the field answers, because it is not a size of
        the thing itself. Control: the size is listed under that element only, not under another field thing."""
        s = example()
        high = s.get("ach.perch-set-high")
        top = Dimension(id="dim.perch-high-top", label="perch top when set high", sources=(s.get("src.x110"),),
                        of=high, measure=Measure.TOP_ABOVE, reference=Datum.FIELD_CARPET,
                        value=Band(nominal=Length(1), least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                   exactness=Exactness.NOMINAL))
        things = answers(plus(s, top))["field"]["things"]

        def sized(term):
            return [r for e in things if e["term"] == term for x in e["sizes"] for r in x["trace"]["rows"]]
        perch, bin_ = s.get("thing.perch").term, s.get("thing.bin").term
        self.assertIn("dim.perch-high-top", sized(perch))
        self.assertNotIn("dim.perch-high-top", sized(bin_))  # control
        self.assertNotIn("dim.perch-high-top", [r for e in answers(s)["field"]["things"] for x in e["sizes"]
                                                for r in x["trace"]["rows"]])  # control: only when stated


class ForbiddenRoutes(unittest.TestCase):
    def test_a_route_a_rule_forbids_is_not_a_way_pieces_move(self):
        """Catches a way the rules forbid ('may not hand crates to an opponent robot': a Route a MUST_NOT
        Requirement names) answered among the routes pieces may take, as if it were open. Control: the same route
        with no rule forbidding it, and one an allow-list names, are listed."""
        s = example()
        crate, driver, field_ = s.get("piece.crate"), s.get("thing.driver"), s.get("thing.field")
        route = Route(id="route.hand-in", label="hand in", sources=crate.sources, pieces=(crate,),
                      from_place=Copy(of=s.get("zone.station"), side=Side.OWN), to_place=field_, through=(),
                      moved_by=driver, during=(s.get("period.main"),), takes=Blank.NOT_STATED)

        def rule(ident, must):
            return Requirement(id=ident, label=ident, sources=crate.sources, actor=driver, must=must, involves=(route,),
                               excludes=(), demands=(), when=(Stage.WHOLE_MATCH,), conditions=(),
                               judged_by=Judge.OFFICIALS, allowance=(), consequences=())

        def routes(season):
            return [r for e in answers(season)["supply"]["routes"] for r in e["trace"]["rows"]]
        self.assertNotIn("route.hand-in", routes(plus(s, route, rule("req.no-hand-in", Must.MUST_NOT))))
        self.assertIn("route.hand-in", routes(plus(s, route)))  # control
        self.assertIn("route.hand-in", routes(plus(s, route, rule("req.only-hand-in", Must.ONLY_THESE))))  # control


if __name__ == "__main__":
    unittest.main()
