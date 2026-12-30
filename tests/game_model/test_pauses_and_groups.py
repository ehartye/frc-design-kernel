"""Pauses a manual gives their own resumption and end (Pause), worked timelines through `timeline`, states counted
in groups (Measured.groups: SETS, RUNS), and allow-lists of routes for kinds of piece. Every expected answer is
worked by hand from the invented example's X113, X145 and X117; each test has a control."""

import unittest
from dataclasses import replace
from fractions import Fraction

from game_model import *
from game_model.measures import groups_made
from game_model.score import Happened, LogError, score
from game_model.timeline import Step, Timeline, fact_list, follow
from game_model.typecheck import FieldError
from game_model.validate import validate

from .helpers import NA, example, log, plus, without_gaps

A, O = Tested.ACTOR, Tested.OTHER_ROBOT


def case(*steps, end):
    """A worked case for the example pin: (at, facts, who moved)."""
    return Timeline(state="ach.pin", end=Instant(Fraction(str(end))), steps=tuple(
        Step(at=Instant(Fraction(str(at))), holds=tuple(h), moved=tuple(m)) for at, h, m in steps))


CONTACT, NOT_MOVED = ["begun_by.1"], ["conditions.1", "conditions.2"]
APART = ["pauses.1.on_any.1", *NOT_MOVED]


def counts(season, timeline):
    out = follow(season, timeline)
    return [line for line in out.splitlines() if line.startswith(("Occurrences", "limit.pin-time"))]


class PauseRows(unittest.TestCase):
    def setUp(self):
        self.s = example()
        self.pin = self.s.get("ach.pin")

    def test_the_example_pin_has_a_pause_its_pinner_resumes(self):
        """Catches a regression where the example pin has a pause its pinner resumes no longer holds."""
        p = self.pin.test.pauses[0]
        self.assertEqual((p.mover, p.resumed_by, p.ends_after), (A, (), Duration(4)))
        replace(self.pin.test, pauses=())  # control: a plain pin, its pauses only conditions

    def test_a_pause_needs_a_count_that_begins_and_something_to_start_it(self):
        """Catches a regression where a pause needs a count that begins and something to start it no longer holds."""
        with self.assertRaisesRegex(FieldError, "begun_by"):
            replace(self.pin.test, begun_by=())
        with self.assertRaisesRegex(FieldError, "on_any"):
            replace(self.pin.test.pauses[0], on_any=())

    def test_the_other_robot_moves_only_in_a_state_between_two_robots(self):
        """Catches a regression where the other robot moves only in a state between two robots no longer holds."""
        moved = self.s.get("ach.pin-moved")
        other = replace(self.pin.test.pauses[0], mover=O)
        replace(self.pin, test=replace(self.pin.test, pauses=(other,)))  # control: the pin acts on a robot
        lone = Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(),
                        begun_by=(InState(robot=A, state=moved, holds=True),),
                        pauses=(Pause(on_any=(InState(robot=A, state=moved, holds=False),), resumed_by=(), mover=O,
                                      ends_after=Unbounded.UNBOUNDED),))
        with self.assertRaisesRegex(FieldError, "mover OTHER_ROBOT"):
            replace(self.pin, id="ach.lone", test=lone)

    def test_no_time_between_dimension_beside_pauses(self):
        """Catches a regression where no time between dimension beside pauses no longer holds."""
        plain = replace(self.pin, test=replace(self.pin.test, pauses=()))
        dim = Dimension(id="dim.pin-gap", label="gap", sources=self.pin.sources, of=plain, measure=Measure.TIME_BETWEEN,
                        reference=NA, value=Band(nominal=Duration(3), least=Blank.NOT_STATED, most=Duration(3),
                                                 exactness=Exactness.EXACT))  # control: a plain pause
        with self.assertRaisesRegex(FieldError, "ends_after"):
            replace(dim, of=self.pin)


class Timelines(unittest.TestCase):
    """X113 by hand: the count begins at a pin and runs, contact or not; once 2 m apart it pauses until the pinning
    robot moves back within 2 m, and ends if apart more than 4 s; over 5 s is a minor."""

    def setUp(self):
        self.s = example()

    def test_the_pinned_robot_driving_back_does_not_resume_the_count(self):
        """Catches a regression where the pinned robot driving back does not resume the count no longer holds."""
        t = case((0, CONTACT + NOT_MOVED, [A]), (2, NOT_MOVED, [A]), (3, APART, [A]), (4, NOT_MOVED, [O]), end=6)
        self.assertEqual(counts(self.s, t), ["Occurrences: 1 counted 3.0 s", "limit.pin-time (DURATION, broken at "
                                             "more than 5.0 s): not broken"])
        back = case((0, CONTACT + NOT_MOVED, [A]), (2, NOT_MOVED, [A]), (3, APART, [A]), (4, NOT_MOVED, [A]), end=7)
        self.assertIn("broken at t=6.0", counts(self.s, back)[1])  # control: the pinner comes back: 3 + 3 s

    def test_a_pause_longer_than_its_end_ends_the_pin(self):
        """Catches a regression where a pause longer than its end ends the pin no longer holds."""
        t = case((0, CONTACT + NOT_MOVED, [A]), (3, APART, [A]), (8, CONTACT + NOT_MOVED, [A]), end=11)
        self.assertEqual(counts(self.s, t)[0], "Occurrences: 1 counted 3.0 s, 2 counted 3.0 s")
        short = case((0, CONTACT + NOT_MOVED, [A]), (3, APART, [A]), (6, CONTACT + NOT_MOVED, [A]), end=9)
        self.assertEqual(counts(self.s, short)[0], "Occurrences: 1 counted 6.0 s")  # control: back within 4 s

    def test_a_plain_pause_resumes_when_its_condition_holds_again(self):
        """Catches a regression where a plain pause resumes when its condition holds again no longer holds."""
        t = case((0, CONTACT + NOT_MOVED, [A]), (2, ["conditions.1"], [O]), (3, NOT_MOVED, [O]), end=6)
        self.assertEqual(counts(self.s, t)[0], "Occurrences: 1 counted 5.0 s")  # 2 + 3, either robot back
        self.assertIn("not broken", counts(self.s, t)[1])

    def test_a_re_pin_resumes_a_pause_and_hovering_does_not(self):
        """Catches a regression where a re pin resumes a pause and hovering does not no longer holds."""
        pin = self.s.get("ach.pin")
        contact = pin.test.begun_by[0]
        repin = replace(pin.test.pauses[0], resumed_by=(contact,), mover=NA, ends_after=Duration(3))
        s = plus(self.s, replace(pin, id="ach.repin", test=replace(pin.test, pauses=(repin,))))
        hover = replace(case((0, CONTACT + NOT_MOVED, [A]), (3, APART, [A]), (4, NOT_MOVED, [A]), end=9),
                        state="ach.repin")
        self.assertEqual(counts(s, hover)[0], "Occurrences: 1 counted 3.0 s")
        again = replace(case((0, CONTACT + NOT_MOVED, [A]), (3, APART, [A]), (4, CONTACT + NOT_MOVED, [A]), end=7),
                        state="ach.repin")
        self.assertEqual(counts(s, again)[0], "Occurrences: 1 counted 6.0 s")  # control: a re-pin within 3 s

    def test_the_pinner_pinned_ends_it_for_good(self):
        """Catches a regression where the pinner pinned ends it for good no longer holds."""
        t = case((0, CONTACT + NOT_MOVED, [A]), (2, ["ended_by.1"] + NOT_MOVED, [O]), (3, CONTACT + NOT_MOVED, [A]),
                 end=7)
        self.assertEqual(counts(self.s, t)[0], "Occurrences: 1 counted 2.0 s, 2 counted 4.0 s")

    def test_facts_are_named_and_checked(self):
        """Catches a regression where facts are named and checked no longer holds."""
        self.assertIn("pauses.1.on_any.1", fact_list(self.s, "ach.pin"))
        with self.assertRaisesRegex(ValueError, "not in ach.pin"):
            follow(self.s, case((0, ["begun_by.9"], [A]), end=1))
        with self.assertRaisesRegex(ValueError, "STATE that runs"):  # held to the end once it holds
            follow(self.s, replace(case((0, [], [A]), end=1), state="ach.pushed-on-perch"))


class Groups_(unittest.TestCase):
    """X145 by hand: slots 1-7 filled make 2 chains (8 points); 1, 2, 4, 5 none; 1-3 and 5-7 two."""

    def chain(self, copies, count):
        h = Happened(achievement="ach.chain", period="period.main", robot=NA, count=count, copies=tuple(copies))
        return score(without_gaps(), log([h], [])).alliances[Alliance.BLUE].match_points

    def test_runs_of_neighbours_are_worked_out_from_the_copies(self):
        """Catches a regression where runs of neighbours are worked out from the copies no longer holds."""
        self.assertEqual(self.chain(range(1, 8), 2), Points(8))
        self.assertEqual(self.chain((1, 2, 3, 5, 6, 7), 2), Points(8))
        self.assertEqual([groups_made(3, None, c) for c in ((1, 2, 4, 5), (1, 2, 3, 4, 5))], [0, 1])  # control
        self.assertEqual(groups_made(3, 7), 2)  # sets: 7 crates make 2

    def test_a_log_whose_count_its_copies_do_not_make_is_refused(self):
        """Catches a regression where a log whose count its copies do not make is refused no longer holds."""
        with self.assertRaisesRegex(LogError, "make 2 groups"):
            self.chain(range(1, 8), 3)
        with self.assertRaisesRegex(LogError, "copies"):
            score(without_gaps(), log([Happened(achievement="ach.chain", period="period.main", robot=NA, count=1)], []))
        with self.assertRaisesRegex(LogError, "only for a state counted in RUNS"):
            score(without_gaps(), log([Happened(achievement="ach.crate-in-bin", period="period.main", robot=NA,
                                                count=1, copies=(1,))], []))

    def test_groups_count_groups_of_a_size(self):
        """Catches a regression where groups count groups of a size no longer holds."""
        cond = example().get("ach.chain").test.conditions[0]
        with self.assertRaisesRegex(FieldError, "most Unbounded"):
            replace(cond, most=Count(9))
        replace(cond, groups=Groups.SETS)  # control
        replace(cond, groups=Groups.WHOLE, most=Count(9))  # control: an ordinary count

    def test_groups_only_in_a_state_definition(self):
        """Catches a regression where groups only in a state definition no longer holds."""
        s = example()
        grouped = s.get("ach.chain").test.conditions[0]
        with self.assertRaisesRegex(FieldError, "only in a state's own conditions"):
            replace(s.get("limit.mass"), conditions=(grouped,))
        replace(s.get("limit.mass"), conditions=(replace(grouped, groups=Groups.WHOLE),))  # control


class RouteLists(unittest.TestCase):
    def setUp(self):
        s = self.s = example()
        crate, driver, field_ = s.get("piece.crate"), s.get("thing.driver"), s.get("thing.field")
        station = s.get("zone.station")
        self.ball = Piece(id="piece.ball", label="ball", sources=crate.sources, shape=Shape.BALL,
                          firmness=Firmness.RIGID, belongs=Belonging.EACH_ALLIANCE)
        route = lambda i, p: Route(id=i, label=i, sources=crate.sources, pieces=(p,), from_place=Copy(of=station, side=Side.OWN),
                                   to_place=field_, through=(), moved_by=driver, during=(s.get("period.main"),),
                                   takes=Blank.NOT_STATED)
        self.routes = (route("route.crate", crate), route("route.ball", self.ball))
        self.lst = lambda i, r, among: Requirement(
            id=i, label=i, sources=crate.sources, actor=driver, must=Must.ONLY_THESE, among=among, involves=(r,),
            excludes=(), demands=(), when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS,
            allowance=(), consequences=())

    def test_two_route_lists_for_one_actor_name_their_kind_of_piece(self):
        """Catches a regression where two route lists for one actor name their kind of piece no longer holds."""
        crate = self.s.get("piece.crate")
        bare = plus(self.s, self.ball, *self.routes, self.lst("req.a", self.routes[0], ()),
                    self.lst("req.b", self.routes[1], ()))
        self.assertEqual({p.row for p in validate(bare) if p.check == "allow-list-kind"}, {"req.a", "req.b"})
        named = plus(self.s, self.ball, *self.routes, self.lst("req.a", self.routes[0], (crate,)),
                     self.lst("req.b", self.routes[1], (self.ball,)))
        self.assertEqual([p for p in validate(named) if p.check == "allow-list-kind"], [])  # control

    def test_a_kind_of_piece_ranges_over_routes_only(self):
        """Catches a regression where a kind of piece ranges over routes only no longer holds."""
        with self.assertRaisesRegex(FieldError, "only Routes"):
            self.lst("req.c", Copy(of=self.s.get("thing.motor"), side=Side.OWN), (self.s.get("piece.crate"),))


if __name__ == "__main__":
    unittest.main()
