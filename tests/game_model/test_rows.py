"""Numbers and single rows: each check has a control that passes."""

import unittest
from fractions import Fraction

from game_model import *
from game_model.typecheck import FieldError

from .helpers import example


class Quantities(unittest.TestCase):
    def test_exact_arithmetic_in_base_units(self):
        """Catches a regression where exact arithmetic in base units no longer holds."""
        h = Length(4, "ft") + Length(4, "in")
        self.assertEqual(h.si, Fraction(1651, 1250))
        self.assertEqual(h, Length(52, "in"))
        self.assertEqual(Length(1350, "mm") - h, Length(Fraction(146, 5), "mm"))
        self.assertEqual(Points(60) / Points(3), 20)

    def test_kinds_do_not_mix(self):
        """Catches a regression where kinds do not mix no longer holds."""
        self.assertEqual(Points(4) + Points(1), Points(5))  # control
        with self.assertRaises(TypeError):
            Points(4) + RankingPoints(1)
        with self.assertRaises(TypeError):
            Length(1) < Mass(1)

    def test_text_and_floats_are_refused(self):
        """Catches a regression where text and floats are refused no longer holds."""
        self.assertEqual(Length(1).si, 1)  # control
        for bad in ("5 in", 1.2, True):
            with self.assertRaises(TypeError):
                Length(bad)

    def test_unknown_unit_and_whole_numbers(self):
        """Catches a regression where unknown unit and whole numbers no longer holds."""
        self.assertEqual(Count(3).si, 3)  # control
        with self.assertRaises(ValueError):
            Length(1, "furlong")
        with self.assertRaises(ValueError):
            Count(Fraction(1, 2))

    def test_moments_do_not_add(self):
        """Catches a regression where moments do not add no longer holds."""
        self.assertEqual(Instant(15) - Instant(5), Duration(10))  # control
        self.assertEqual(Instant(15) + Duration(3), Instant(18))
        with self.assertRaises(TypeError):
            Instant(1) + Instant(2)


def own(row):
    return Copy(of=row, side=Side.OWN)


def opponent(row):
    return Copy(of=row, side=Side.OPPONENT)


def any_copy(row):
    return Copy(of=row, side=Side.ANY)


class SingleRows(unittest.TestCase):
    def setUp(self):
        self.s = example()
        self.robot = self.s.get("thing.robot")
        self.src = self.s.get("src.x108")

    def limit(self, **kw):
        base = dict(id="limit.t", label="t", sources=(self.src,), subject=self.robot, measure=Measure.HEIGHT,
                    basis=Basis.MEASURED, per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=Length(1), edges=Edges.ALLOWED, or_meets=(),
                    reference=Blank.NOT_APPLICABLE, excludes=(), when=(Stage.WHOLE_MATCH,), conditions=(),
                    judged_by=Judge.OFFICIALS, allowance=(), consequences=())
        base.update(kw)
        return Limit(**base)

    def test_wrong_field_type(self):
        """Catches a regression where wrong field type no longer holds."""
        self.limit()  # control
        with self.assertRaises(FieldError):
            self.limit(most=1)
        with self.assertRaises(FieldError):
            self.limit(when=[Stage.WHOLE_MATCH])

    def test_measure_takes_one_kind(self):
        """Catches a regression where measure takes one kind no longer holds."""
        with self.assertRaises(FieldError):
            self.limit(most=Mass(1))

    def test_reference_rules(self):
        """Catches a regression where reference rules no longer holds."""
        self.limit(measure=Measure.EXTENSION, reference=own(self.robot))  # control
        with self.assertRaises(FieldError):
            self.limit(measure=Measure.EXTENSION)
        with self.assertRaises(FieldError):
            self.limit(reference=Datum.FIELD_CARPET)

    def test_tolerance_is_an_amount_of_the_measure(self):
        """Catches a regression where tolerance is an amount of the measure no longer holds."""
        self.limit(tolerance=Length(1, "cm"))  # control
        with self.assertRaises(FieldError):
            self.limit(tolerance=Mass(1))
        with self.assertRaises(FieldError):
            self.limit(tolerance=Length(-1, "cm"))
        with self.assertRaises(FieldError):
            self.limit(measure=Measure.VERSION, most=Version(2), tolerance=Version(1))

    def test_excuses_join_qualities(self):
        """Catches a regression where excuses join qualities no longer holds."""
        both = Excuse(all_of=(Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL))  # control: 'momentary and inconsequential'
        self.limit(allowance=(both, Allowance.SAFETY))
        with self.assertRaises(FieldError):  # one quality alone is the word itself
            Excuse(all_of=(Allowance.SAFETY,))
        with self.assertRaises(FieldError):
            Excuse(all_of=(Allowance.SAFETY, Allowance.SAFETY))
        with self.assertRaises(FieldError):
            self.limit(allowance=("momentary",))

    def test_a_count_leaves_out_pieces_in_a_state(self):
        """Catches a regression where a count leaves out pieces in a state no longer holds."""
        crate, still, pin = self.s.get("piece.crate"), self.s.get("ach.crate-still-at-start"), self.s.get("ach.pin")
        count = dict(subject=Copy(of=self.s.get("ach.crate-controlled"), side=Side.ANY), measure=Measure.COUNT, most=Count(1),
                     per=(Per.EACH_ROBOT,))
        self.limit(**count, excludes=(Copy(of=still, side=Side.OWN),))  # control: those pieces are not counted
        with self.assertRaisesRegex(FieldError, "say whose"):
            self.limit(**count, excludes=(still,))
        with self.assertRaisesRegex(FieldError, "not piece or part states"):
            self.limit(**count, excludes=(Copy(of=pin, side=Side.OWN),))
        self.limit(measure=Measure.FREQUENCY, most=Frequency(5, "per s"))  # a flash rate
        self.assertEqual(Frequency(30, "per min"), Frequency(Fraction(1, 2)))
        with self.assertRaises(FieldError):
            self.limit(measure=Measure.FREQUENCY, most=Duration(Fraction(1, 5)))

    def test_counts_over_time_and_graces_after_a_state(self):
        """Catches a regression where counts over time and graces after a state no longer holds."""
        surge, surged = self.s.get("ach.surge"), self.s.get("ach.surged-crate")
        band = Band(nominal=Duration(2), least=Blank.NOT_STATED, most=Duration(2), exactness=Exactness.EXACT)
        Dimension(id="dim.t", label="t", sources=(self.src,), of=surge, measure=Measure.GRACE, value=band,
                  reference=Blank.NOT_APPLICABLE)  # control: a grace is part of the state's own definition
        with self.assertRaises(FieldError):
            Dimension(id="dim.t", label="t", sources=(self.src,), of=surge, measure=Measure.GRACE, value=band,
                      reference=own(surge))
        Dimension(id="dim.t", label="t", sources=(self.src,), of=surged, measure=Measure.OCCURRENCES,
                  value=Band(nominal=Count(3), least=Blank.NOT_STATED, most=Count(3), exactness=Exactness.EXACT),
                  reference=own(surge))  # counted within each surge
        with self.assertRaises(FieldError):  # the state is per alliance: say whose
            Dimension(id="dim.t", label="t", sources=(self.src,), of=surged, measure=Measure.OCCURRENCES,
                      value=Band(nominal=Count(3), least=Blank.NOT_STATED, most=Count(3), exactness=Exactness.EXACT),
                      reference=surge)
        self.limit(subject=surge, measure=Measure.OCCURRENCES, most=Count(2))  # over the Limit's times
        self.assertEqual(Density(3, "lb/ft3").si, Fraction(3 * 45359237, 10**8) / Length(1, "ft").si ** 3)

    def test_other_thresholds_name_what_makes_them_apply(self):
        """Catches a regression where other thresholds name what makes them apply no longer holds."""
        early, champs = self.s.get("ach.early-start"), self.s.get("event.championship")
        OtherThreshold(at_least=Count(1), if_reached=(early,), events=(champs,))  # control
        OtherThreshold(at_least=Blank.NOT_STATED, if_reached=(), events=(champs,))  # 'may differ there'
        with self.assertRaises(FieldError):
            OtherThreshold(at_least=Count(1), if_reached=(), events=())

    def test_own_states_are_conditions_not_involves(self):
        """Catches a regression where own states are conditions not involves no longer holds."""
        surge, crate, bin_ = self.s.get("ach.surge"), self.s.get("piece.crate"), self.s.get("thing.bin")
        ok = InState(robot=Tested.ACTOR, state=surge, holds=False)

        def ach(actor, involves=(), conditions=()):
            return Achievement(id="ach.t", label="t", sources=(self.src,), actor=actor, test=Observed(
                nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=involves, conditions=conditions))
        ach(Actor.ALLIANCE, (any_copy(crate), own(bin_)), (ok,))  # control: 'only while not surging'
        with self.assertRaises(FieldError):  # an alliance state in involves: a condition instead
            ach(Actor.ALLIANCE, (any_copy(crate), own(surge)))
        with self.assertRaises(FieldError):
            ach(Actor.ALLIANCE, conditions=(InState(robot=Tested.OTHER_ROBOT, state=surge, holds=True),))
        with self.assertRaises(FieldError):  # an alliance achievement depends on alliance states only
            ach(Actor.ALLIANCE, conditions=(InState(robot=Tested.ACTOR, state=self.s.get("ach.pin"), holds=True),))
        ach(Actor.ROBOT, conditions=(ok,))  # a robot may depend on its alliance's state
        start = self.s.get("zone.start")
        out = InZone(robot=Tested.ACTOR, part=self.robot, test=ZoneTest.NOT_IN, zones=(own(start),))
        ach(Actor.ROBOT, conditions=(out,))  # control: a robot's state says its place as a condition
        with self.assertRaisesRegex(FieldError, "are places"):
            ach(Actor.ROBOT, involves=(own(start),))
        with self.assertRaisesRegex(FieldError, "named in its conditions"):
            ach(Actor.ROBOT, involves=(own(bin_),), conditions=(Touches(
                robot=Tested.ACTOR, part=self.robot, things=(own(bin_),), excludes=(), via=(), within=(), touching=True),))
        with self.assertRaisesRegex(FieldError, "only a robot's, person's, part's or piece's state"):
            ach(Actor.ALLIANCE, conditions=(out,))

    def state(self, actor, involves=(), conditions=(), ident="ach.t"):
        return Achievement(id=ident, label="t", sources=(self.src,), actor=actor,
                           test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=involves,
                                         conditions=conditions))

    def test_part_states_are_held_copy_by_copy(self):
        """Catches a regression where part states are held copy by copy no longer holds."""
        wire, breaker, bin_ = self.s.get("thing.wire"), self.s.get("thing.breaker"), self.s.get("thing.bin")
        maker = self.s.get("ach.maker-wire-smallest-breaker")
        self.limit(subject=wire, measure=Measure.WIRE_GAUGE, most=WireGauge(12), excludes=(maker,))  # control
        with self.assertRaisesRegex(FieldError, "part state names"):
            self.state(Actor.PART, involves=(own(bin_),))  # a field element is not a part
        with self.assertRaisesRegex(FieldError, "element state names"):
            self.state(Actor.ELEMENT, involves=(breaker,))  # a robot part's state is a part state
        self.state(Actor.ELEMENT, involves=(bin_,))  # control
        pump = self.state(Actor.PART, involves=(breaker,), ident="ach.powers-pump")
        Measured(subject=pump, measure=Measure.COUNT, basis=Basis.MEASURED, per=(self.s.get("thing.circuit"),),
                 least=Count(1), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED)  # control: same-copy condition
        InState(robot=Tested.ACTOR, state=pump, holds=True)  # control: named bare, the tested one's own
        req = lambda excludes: Requirement(
            id="req.t", label="t", sources=(self.src,), actor=self.robot, must=Must.MUST_NOT, involves=(),
            excludes=excludes, demands=(), when=(Stage.INSPECTION,), conditions=(), judged_by=Judge.INSPECTORS,
            allowance=(), consequences=())
        req((own(pump), opponent(self.s.get("ach.crate-still-at-start"))))  # control: part and piece states
        with self.assertRaisesRegex(FieldError, "not piece or part states"):
            req((own(self.s.get("ach.pin")),))

    def test_a_piece_state_says_its_place_and_contact(self):
        """Catches a regression where a piece state says its place and contact no longer holds."""
        crate, start, dock = self.s.get("piece.crate"), self.s.get("zone.start"), self.s.get("zone.dock")
        apart = Touches(robot=Tested.ACTOR, part=crate, things=(own(self.robot),), excludes=(), via=(), within=(),
                        touching=False)
        self.state(Actor.PIECE, involves=(crate,), conditions=(apart,))  # control: 'not touching its robots'
        in_dock = InZone(robot=Tested.ACTOR, part=crate, test=ZoneTest.ENTIRELY_IN, zones=(opponent(dock),))
        self.state(Actor.PIECE, involves=(crate,), conditions=(in_dock,))  # control: a place
        with self.assertRaisesRegex(FieldError, "are places"):
            self.state(Actor.PIECE, involves=(crate, opponent(dock)))
        with self.assertRaisesRegex(FieldError, "tested on a kind it names"):
            self.state(Actor.PIECE, involves=(crate,), conditions=(
                InZone(robot=Tested.ACTOR, part=self.robot, test=ZoneTest.NOT_IN, zones=(own(start),)),))
        with self.assertRaisesRegex(FieldError, "kind of piece"):  # a rule tests robots, never a piece
            self.limit(conditions=(in_dock,))
        self.state(Actor.PIECE, involves=(crate, self.robot))  # control: 'controlled by the robot' itself, bare
        with self.assertRaisesRegex(FieldError, "exist once per owner"):
            self.state(Actor.PIECE, involves=(crate, self.s.get("thing.bin")))

    def test_a_state_at_any_moment_is_never_undone(self):
        """Catches a regression where a state at any moment is never undone no longer holds."""
        CheckedAt(at=Instant(20), reached_by=Blank.NOT_APPLICABLE, any_moment=True)  # control
        with self.assertRaisesRegex(FieldError, "never undone"):
            CheckedAt(at=Instant(20), reached_by=Instant(18), any_moment=True)

    def test_resistance_between_two_points(self):
        """Catches a regression where resistance between two points no longer holds."""
        battery, robot = self.s.get("thing.battery"), own(self.s.get("thing.bumpers"))
        self.limit(subject=battery, measure=Measure.RESISTANCE, least=Resistance(1000), most=Unbounded.UNBOUNDED,
                   reference=robot)  # 'between the battery and its own bumpers'
        self.limit(subject=battery, measure=Measure.RESISTANCE, least=Resistance(1000), most=Unbounded.UNBOUNDED)
        with self.assertRaisesRegex(FieldError, "is a size"):  # control: a mass has no reference
            self.limit(subject=battery, measure=Measure.MASS, most=Mass(5), reference=robot)

    def test_bad_id_and_missing_sources(self):
        """Catches a regression where bad id and missing sources no longer holds."""
        with self.assertRaises(FieldError):
            self.limit(id="Bad Id")
        with self.assertRaises(FieldError):
            self.limit(sources=())

    def test_band_order_and_kind(self):
        """Catches a regression where band order and kind no longer holds."""
        Band(nominal=Length(2), least=Length(1), most=Length(3), exactness=Exactness.NOMINAL)  # control
        with self.assertRaises(FieldError):
            Band(nominal=Length(2), least=Length(3), most=Blank.NOT_STATED, exactness=Exactness.NOMINAL)
        with self.assertRaises(FieldError):
            Band(nominal=Length(2), least=Mass(1), most=Blank.NOT_STATED, exactness=Exactness.NOMINAL)

    def test_event_is_counted_state_is_checked(self):
        """Catches a regression where event is counted state is checked no longer holds."""
        bin_open = self.s.get("award.bin-opening")
        with self.assertRaises(FieldError):
            Award(id="award.t", label="t", sources=bin_open.sources, achievement=bin_open.achievement,
                  value=Points(1), during=bin_open.during, assessed=CheckedAt(at=Instant(20), reached_by=Blank.NOT_APPLICABLE), levels=bin_open.levels)

    def test_tier_stated_words_exactly_with_other_stated(self):
        """Catches a regression where tier stated words exactly with other stated no longer holds."""
        minor = self.s.get("pen.minor")
        give = (Sanction(penalty=minor, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),)
        Tier(when=(), applies_if=(Trigger.OTHER_STATED,), stated="it blocks a shot", combine=Combine.ADD, effects=give)  # control
        with self.assertRaises(FieldError):
            Tier(when=(), applies_if=(Trigger.OTHER_STATED,), stated="", combine=Combine.ADD, effects=give)
        with self.assertRaises(FieldError):
            Tier(when=(), applies_if=(), stated="words with no OTHER_STATED", combine=Combine.REPLACE, effects=give)

    def test_tier_condition_is_about_the_violation(self):
        """Catches a regression where tier condition is about the violation no longer holds."""
        minor, robot, perch = self.s.get("pen.minor"), self.s.get("thing.robot"), self.s.get("thing.perch")
        give = (Sanction(penalty=minor, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),)
        on = lambda who, side: Touches(robot=who, part=robot, things=(Copy(of=perch, side=side),), excludes=(), via=(),
                                       within=(), touching=True)
        Tier(when=(), applies_if=(on(Tested.ACTOR, Side.OWN), on(Tested.OTHER_ROBOT, Side.OWN)), stated="",
             combine=Combine.ADD, effects=give)  # control: "if either robot touches its perch"
        with self.assertRaises(FieldError):  # a receiver is only for a Deem's at_violation
            Tier(when=(), applies_if=(on(Tested.RECEIVER, Side.OWN),), stated="", combine=Combine.ADD, effects=give)
        with self.assertRaises(FieldError):  # whose perch must be said
            Touches(robot=Tested.ACTOR, part=robot, things=(perch,), excludes=(), via=(), within=(), touching=True)

    def test_measured_condition_kind_and_edges(self):
        """Catches a regression where measured condition kind and edges no longer holds."""
        breaker = self.s.get("thing.breaker")
        over = Measured(subject=breaker, measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,),
                        least=Current(20), most=Unbounded.UNBOUNDED,
                        edges=Edges.BREAKS)
        self.assertTrue(over.holds(Current(30)))  # control
        self.assertFalse(over.holds(Current(20)))
        self.assertFalse(over.holds(Current(10)))
        with self.assertRaises(FieldError):
            Measured(subject=breaker, measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,),
                     least=Length(1), most=Unbounded.UNBOUNDED,
                     edges=Edges.ALLOWED)
        with self.assertRaises(FieldError):  # whose amount is always said
            Measured(subject=breaker, measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER, per=(),
                     least=Current(20), most=Unbounded.UNBOUNDED, edges=Edges.BREAKS)

    def test_state_condition_and_receiver(self):
        """Catches a regression where state condition and receiver no longer holds."""
        pin, perch, robot = self.s.get("ach.pin"), self.s.get("thing.perch"), self.robot
        self.limit(conditions=(InState(robot=Tested.OTHER_ROBOT, state=pin, holds=True),))  # control
        with self.assertRaises(FieldError):
            InState(robot=Tested.ACTOR, state=self.s.get("ach.full-bin"), holds=True)  # a threshold is no state
        on_perch = Touches(robot=Tested.RECEIVER, part=robot, things=(own(perch),), excludes=(), via=(), within=(),
                           touching=True)
        award = self.s.get("award.on-perch")
        Deem(award=award, whom=Whom.OPPONENT_ALLIANCE, among=Blank.NOT_APPLICABLE, at_violation=(on_perch,),
             regardless=False)  # control
        with self.assertRaises(FieldError):
            self.limit(conditions=(on_perch,))  # RECEIVER outside a Deem
        actor = Touches(robot=Tested.ACTOR, part=robot, things=(own(perch),), excludes=(), via=(), within=(),
                        touching=True)
        with self.assertRaises(FieldError):
            Deem(award=award, whom=Whom.OPPONENT_ALLIANCE, among=Blank.NOT_APPLICABLE, at_violation=(actor,),
                 regardless=False)

    def test_same_copy_needs_the_place_in_a_demand(self):
        """Catches a regression where same copy needs the place in a demand no longer holds."""
        dock, robot = self.s.get("zone.dock"), self.robot
        demand = InZone(robot=Tested.ACTOR, part=robot, test=ZoneTest.PARTLY_IN, zones=(Copy(of=dock, side=Side.ANY),))
        same = InZone(robot=Tested.OTHER_ROBOT, part=robot, test=ZoneTest.PARTLY_IN,
                      zones=(Copy(of=dock, side=Side.SAME_COPY),))
        start = self.s.get("zone.start")
        base = dict(id="req.t", label="t", sources=(self.src,), actor=robot, must=Must.MUST_NOT, involves=(), excludes=(),
                    when=(Stage.WHOLE_MATCH,), judged_by=Judge.OFFICIALS, allowance=(), consequences=())
        Requirement(demands=(demand,), conditions=(same,), **base)  # control
        other = InZone(robot=Tested.ACTOR, part=robot, test=ZoneTest.PARTLY_IN, zones=(Copy(of=start, side=Side.ANY),))
        with self.assertRaises(FieldError):
            Requirement(demands=(other,), conditions=(same,), **base)
        with self.assertRaises(FieldError):
            self.limit(conditions=(same,))

    def test_other_ways_take_the_measure_kind(self):
        """Catches a regression where other ways take the measure kind no longer holds."""
        way = Bound(basis=Basis.STATED_BY_MAKER, least=Length(2), most=Length(2), edges=Edges.ALLOWED)
        self.limit(or_meets=(way,))  # control
        with self.assertRaises(FieldError):
            self.limit(or_meets=(Bound(basis=Basis.MEASURED, least=Mass(1), most=Unbounded.UNBOUNDED,
                                       edges=Edges.ALLOWED),))
        with self.assertRaises(FieldError):
            self.limit(or_meets=(Bound(basis=Basis.MEASURED, least=Length(3), most=Length(2), edges=Edges.ALLOWED),))
        with self.assertRaises(FieldError):
            self.limit(per=())

    def test_contact_with_anything_but_and_through_pieces(self):
        """Catches a regression where contact with anything but and through pieces no longer holds."""
        crate, dock = self.s.get("piece.crate"), self.s.get("zone.dock")
        Touches(robot=Tested.ACTOR, part=self.robot, things=(), excludes=(own(dock),), via=(any_copy(crate),),
                within=(), touching=True)  # control: anything outside the dock, directly or through a crate
        with self.assertRaises(FieldError):
            Touches(robot=Tested.ACTOR, part=self.robot, things=(own(dock),), excludes=(), via=(), within=(),
                    touching=True)  # a zone is never touched: where contact happens is `within`
        inside = Touches(robot=Tested.ACTOR, part=self.robot, things=(any_copy(crate),), excludes=(), via=(),
                         within=(opponent(dock),), touching=True)  # control: crates touched inside the opposing dock
        self.assertEqual(inside.within[0].side, Side.OPPONENT)

    def test_whose_copy_is_said_at_each_reference(self):
        """Catches a regression where whose copy is said at each reference no longer holds."""
        dock, field, crate = self.s.get("zone.dock"), self.s.get("thing.field"), self.s.get("piece.crate")
        InZone(robot=Tested.ACTOR, part=self.robot, test=ZoneTest.PARTLY_IN, zones=(own(dock),))  # control
        with self.assertRaisesRegex(FieldError, "say whose"):
            InZone(robot=Tested.ACTOR, part=self.robot, test=ZoneTest.PARTLY_IN, zones=(dock,))
        with self.assertRaisesRegex(FieldError, "SHARED"):
            Copy(of=field, side=Side.ANY)  # one copy: named bare
        Copy(of=field, side=Side.SAME_COPY)  # control: SAME_COPY works for shared rows with several copies
        with self.assertRaisesRegex(FieldError, "say whose"):
            Touches(robot=Tested.ACTOR, part=self.robot, things=(crate,), excludes=(), via=(), within=(),
                    touching=True)
        with self.assertRaisesRegex(FieldError, "say whose"):
            self.limit(subject=crate, measure=Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,))
        self.limit(subject=any_copy(crate), measure=Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,))  # control
        dim = self.s.get("dim.bin-to-perch")
        with self.assertRaisesRegex(FieldError, "say whose"):
            Dimension(id="dim.t", label="t", sources=dim.sources, of=dim.of, measure=dim.measure, value=dim.value,
                      reference=dim.reference.of)
        Dimension(id="dim.t", label="t", sources=dim.sources, of=dim.of, measure=dim.measure, value=dim.value,
                  reference=opponent(dim.reference.of))  # control: the opposing alliance's copy

    def test_effects_are_demands_of_their_own(self):
        """Catches a regression where effects are demands of their own no longer holds."""
        left = self.s.get("ach.crate-left-field")
        Causes(change=opponent(left), within=(), prevents=False)  # control
        with self.assertRaises(FieldError):
            Causes(change=self.s.get("ach.full-bin"), within=(), prevents=False)  # a threshold is no state
        with self.assertRaisesRegex(FieldError, "say whose"):
            Causes(change=left, within=(), prevents=True)

    def test_a_state_may_be_demanded(self):
        """Catches a regression where a state may be demanded no longer holds."""
        pin = self.s.get("ach.pin")
        base = dict(id="req.t", label="t", sources=(self.src,), actor=self.robot, must=Must.MUST_NOT, involves=(),
                    excludes=(), when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS,
                    allowance=(), consequences=())
        Requirement(demands=(InState(robot=Tested.ACTOR, state=pin, holds=True),), **base)  # control
        with self.assertRaises(FieldError):
            Requirement(demands=(InState(robot=Tested.RECEIVER, state=pin, holds=True),), **base)

    def test_measured_condition_cannot_need_a_reference(self):
        """Catches a regression where measured condition cannot need a reference no longer holds."""
        with self.assertRaises(FieldError):
            Measured(subject=self.robot, measure=Measure.TOP_ABOVE, basis=Basis.MEASURED, per=(Per.EACH_ITEM,),
                     least=Length(1), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED)

    def test_cost_on_rules_and_routes(self):
        """Catches a regression where cost on rules and routes no longer holds."""
        card, mass = self.s.get("pen.card"), self.s.get("limit.mass")
        t = Tier(when=(), applies_if=(Trigger.LATER_OFFENSE,), stated="", combine=Combine.ADD,
                 effects=(Sanction(penalty=card, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),))
        CostOnRules(id="cost.t", label="t", sources=(self.src,), rules=(mass,), consequences=(t,))  # control
        with self.assertRaises(FieldError):
            CostOnRules(id="cost.t", label="t", sources=(self.src,), rules=(mass,), consequences=())
        with self.assertRaises(FieldError):
            CostOnRules(id="cost.t", label="t", sources=(self.src,), rules=(mass, mass), consequences=(t,))
        crate, left, pin = self.s.get("piece.crate"), self.s.get("ach.crate-left-field"), self.s.get("ach.pin")
        base = dict(id="route.t", label="t", sources=(self.src,), from_place=self.s.get("thing.field"),
                    to_place=self.s.get("thing.field"), through=(), moved_by=self.robot, during=(Stage.WHOLE_MATCH,),
                    takes=Band(nominal=Blank.NOT_STATED, least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                               exactness=Exactness.EXACT))
        Route(pieces=(crate, left), **base)  # control: a kind, and pieces in a state
        with self.assertRaises(FieldError):
            Route(pieces=(pin,), **base)  # a robot state is not pieces

    def test_grace_is_not_after_the_check(self):
        """Catches a regression where grace is not after the check no longer holds."""
        CheckedAt(at=Instant(150), reached_by=Instant(18))  # control
        with self.assertRaises(FieldError):
            CheckedAt(at=Instant(18), reached_by=Instant(150))

    def test_electrical_kinds(self):
        """Catches a regression where electrical kinds no longer holds."""
        self.assertEqual(Resistance(3, "kohm"), Resistance(3000))
        self.assertEqual(Capacitance(1, "uF").si, Fraction(1, 10**6))
        with self.assertRaises(TypeError):
            Resistance(1) + Capacitance(1)

    def test_wire_gauge_compares_but_does_not_add(self):
        """Catches a regression where wire gauge compares but does not add no longer holds."""
        self.assertLess(WireGauge(6), WireGauge(12))  # control: 6 AWG is the thicker wire, the smaller number
        with self.assertRaises(TypeError):
            WireGauge(6) + WireGauge(2)

    def test_version_compares_but_does_not_add(self):
        """Catches a regression where version compares but does not add no longer holds."""
        self.assertLess(Version(4, 9), Version(4, 10))  # control: compared number by number
        self.assertEqual(Version(7, 2), Version(7, 2, 0))
        self.assertEqual(Version.from_si(Version(4, 3, 1).si), Version(4, 3, 1))
        with self.assertRaises(TypeError):
            Version(4, 2) - Version(4, 1)
        with self.assertRaises(TypeError):
            Version("4.2")
        with self.assertRaises(ValueError):
            Version(4, 1000)

    def test_id_number_compares_but_does_not_add(self):
        """Catches a regression where id number compares but does not add no longer holds."""
        self.assertLess(IdNumber(1100), IdNumber(1110))  # control: a range of ports is a bound
        with self.assertRaises(TypeError):
            IdNumber(1100) + IdNumber(1)
        with self.assertRaises(TypeError):
            IdNumber(1110) - IdNumber(1100)
        with self.assertRaises(TypeError):
            IdNumber(5) < Count(6)

    def test_piece_states(self):
        """Catches a regression where piece states no longer holds."""
        crate, still = self.s.get("piece.crate"), self.s.get("ach.crate-still-at-start")
        seen = lambda involves: Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=involves)
        with self.assertRaisesRegex(FieldError, "kinds of piece"):
            Achievement(id="ach.t", label="t", sources=still.sources, actor=Actor.PIECE, test=seen(()))
        with self.assertRaisesRegex(FieldError, "is a piece state"):
            Achievement(id="ach.t", label="t", sources=still.sources, actor=Actor.ROBOT,
                        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(),
                                      conditions=(InState(robot=Tested.ACTOR, state=still, holds=True),)))
        pin = self.s.get("ach.pin")
        InState(robot=Tested.ACTOR, state=pin, holds=True)  # control: a robot state
        Touches(robot=Tested.ACTOR, part=self.robot, things=(own(pin),), excludes=(), via=(), within=(),
                touching=True)  # control: a partner robot that is pinning
        Touches(robot=Tested.ACTOR, part=self.robot, things=(), excludes=(), via=(own(pin),), within=(),
                touching=True)  # control: contact through a partner that is pinning counts as its own
        with self.assertRaisesRegex(FieldError, "cannot be touched"):
            Touches(robot=Tested.ACTOR, part=self.robot, things=(own(self.s.get("ach.surge")),), excludes=(),
                    via=(), within=(), touching=True)
        with self.assertRaisesRegex(FieldError, "earns nothing"):
            Award(id="award.t", label="t", sources=still.sources, achievement=still, value=Points(1),
                  during=(self.s.get("period.main"),), assessed=CheckedAt(at=Instant(120), reached_by=Blank.NOT_APPLICABLE),
                  levels=(MatchLevel.QUALIFICATION,))
        self.assertIs(still.test.involves[0], crate)
        # a kind is bare only in a piece state; a scoring event says whose crates
        Achievement(id="ach.t", label="t", sources=still.sources, actor=Actor.ALLIANCE,
                    test=seen((Copy(of=crate, side=Side.ANY),)))  # control
        with self.assertRaisesRegex(FieldError, "only in a piece state"):
            Achievement(id="ach.t", label="t", sources=still.sources, actor=Actor.ALLIANCE, test=seen((crate,)))

    def test_element_states(self):
        """A state of a field element names the element bare; whose copy is said where it is used."""
        field_, bin_ = self.s.get("thing.field"), self.s.get("thing.bin")
        seen = lambda involves: Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=involves)
        state = lambda ident, involves: Achievement(id=ident, label="t", sources=(self.src,), actor=Actor.ELEMENT,
                                                    test=seen(involves))
        damaged, full = state("ach.t1", (field_,)), state("ach.t2", (bin_,))  # control: bare, the element itself
        with self.assertRaisesRegex(FieldError, "names the field element"):
            state("ach.t3", ())
        with self.assertRaisesRegex(FieldError, "names the field element"):
            state("ach.t3", (self.robot,))  # a robot's state is a ROBOT state
        Causes(change=damaged, within=(), prevents=False)  # a SHARED element's state is bare
        Causes(change=Copy(of=full, side=Side.OPPONENT), within=(), prevents=False)
        with self.assertRaisesRegex(FieldError, "say whose"):
            Causes(change=full, within=(), prevents=False)
        InState(robot=Tested.ACTOR, state=Copy(of=full, side=Side.OWN), holds=True)  # 'while its bin is full'
        with self.assertRaisesRegex(FieldError, "say whose"):
            InState(robot=Tested.ACTOR, state=full, holds=True)
        with self.assertRaisesRegex(FieldError, "A Copy names an element state"):  # a pin acts on opponents only
            InState(robot=Tested.ACTOR, state=Copy(of=self.s.get("ach.pin"), side=Side.OWN), holds=True)
        # 'pinned by an opponent': robots of the other side in the pin state, acting on the tested one (control)
        InState(robot=Tested.ACTOR, state=Copy(of=self.s.get("ach.pin"), side=Side.OPPONENT), holds=True)
        with self.assertRaisesRegex(FieldError, "A Copy names an element state"):  # perching acts on no robot
            InState(robot=Tested.ACTOR, state=Copy(of=self.s.get("ach.on-perch"), side=Side.OPPONENT), holds=True)
        with self.assertRaisesRegex(FieldError, "earns nothing"):
            Award(id="award.t", label="t", sources=(self.src,), achievement=damaged, value=Points(1),
                  during=(self.s.get("period.main"),), assessed=CheckedAt(at=Instant(120), reached_by=Blank.NOT_APPLICABLE),
                  levels=(MatchLevel.QUALIFICATION,))

    def test_route_through_an_opening_says_whose(self):
        """Catches a regression where route through an opening says whose no longer holds."""
        crate, field_ = self.s.get("piece.crate"), self.s.get("thing.field")
        station, driver = self.s.get("zone.station"), self.s.get("thing.driver")
        hatch = Thing(id="thing.hatch", label="hatch", sources=(self.src,), kind=ThingKind.FIXED_STRUCTURE,
                      belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field_,))
        way = dict(id="route.t", label="t", sources=(self.src,), pieces=(crate,), from_place=Copy(of=station, side=Side.OWN),
                   to_place=field_, moved_by=driver, during=(Stage.WHOLE_MATCH,),
                   takes=Blank.NOT_STATED)  # no time given: a Blank, no exactness to invent
        Route(**way, through=(Copy(of=hatch, side=Side.OWN),))  # control
        with self.assertRaisesRegex(FieldError, "Duration band"):
            Route(**{**way, "takes": Band(nominal=Count(1), least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                          exactness=Exactness.NOMINAL)}, through=(Copy(of=hatch, side=Side.OWN),))
        with self.assertRaisesRegex(FieldError, "say whose"):
            Route(**way, through=(hatch,))

    def test_a_group_lists_its_members(self):
        """Catches a regression where a group lists its members no longer holds."""
        motors, m1 = self.s.get("thing.allowed-motors"), self.s.get("thing.motor-m1")
        self.assertEqual(motors.members, (m1, self.s.get("thing.motor-m2")))  # control: written after its members
        group = dict(id="thing.t", label="anything outside the station", sources=motors.sources,
                     kind=ThingKind.GROUPING, belongs=Belonging.SHARED, copies=Blank.NOT_APPLICABLE, part_of=())
        with self.assertRaisesRegex(FieldError, "at least one member"):
            Thing(**group)
        with self.assertRaisesRegex(FieldError, "only a GROUPING has members"):
            Thing(**{**group, "kind": ThingKind.ROBOT_PART, "members": (m1,)})
        with self.assertRaisesRegex(FieldError, "are groups"):  # membership is never part_of
            Thing(**{**group, "kind": ThingKind.ROBOT_PART, "part_of": (motors,)})
        with self.assertRaisesRegex(FieldError, "are groups"):
            Zone(id="zone.t", label="t", sources=motors.sources, form=ZoneForm.VOLUME, belongs=Belonging.SHARED,
                 copies=Count(1), top=Blank.NOT_STATED, tape=Blank.NOT_STATED, part_of=(motors,))

    def test_a_whole_less_some_parts(self):
        """Catches a regression where a whole less some parts no longer holds."""
        body, bumpers = self.s.get("thing.robot-less-bumpers"), self.s.get("thing.bumpers")
        self.assertEqual(body.leaves_out, (bumpers,))  # control: the example's robot less its bumpers
        less = dict(id="thing.t", label="robot less its pads", sources=body.sources, kind=ThingKind.ROBOT_PART,
                    belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=(self.robot,))
        Thing(**less, leaves_out=(self.s.get("thing.bumper-pad"),))  # control: a part through parts between
        with self.assertRaisesRegex(FieldError, "not parts of its whole"):
            Thing(**less, leaves_out=(self.s.get("thing.perch"),))
        with self.assertRaisesRegex(FieldError, "only a part of a whole"):
            Thing(**{**less, "part_of": ()}, leaves_out=(bumpers,))

    def test_supply_piece_is_a_piece_or_a_group(self):
        """Catches a regression where supply piece is a piece or a group no longer holds."""
        crates = self.s.get("supply.crates")
        with self.assertRaises(FieldError):
            Supply(id="supply.t", label="t", sources=crates.sources, piece=self.robot, at=crates.at,
                   whose=crates.whose, least=Count(1), most=Count(1), chosen=Choice.FIXED, share_of=())

    def test_document_date_may_be_blank_never_text(self):
        """Catches a regression where document date may be blank never text no longer holds."""
        Document(id="doc.t", label="t", kind=DocKind.MANUAL, version="V0-V10", issued=Blank.NOT_STATED)  # control
        with self.assertRaises(FieldError):
            Document(id="doc.t", label="t", kind=DocKind.MANUAL, version="V0", issued="2000-01-01")

    def test_period_end_after_start(self):
        """Catches a regression where period end after start no longer holds."""
        with self.assertRaises(FieldError):
            Period(id="period.t", label="t", sources=(self.src,), kind=PeriodKind.PHASE, start=Instant(5),
                   end=Instant(5), control=Control.AUTONOMOUS)


if __name__ == "__main__":
    unittest.main()
