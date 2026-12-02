"""What an award is about, as the reconciliation of the real seasons against their manuals found the answers must
write it: whose copy each place is (seen through a copy of a state, an opponent's state, or a count per alliance),
no place from a state that must not hold or a thing that must not be touched, where a count is taken, an opening as
a place, the pieces with their side, the thresholds a threshold counts, and the sizes a group of pieces gives each."""

import unittest
from dataclasses import replace

from game_model import *
from game_model.answers import answers

from .helpers import example, plus


def state(ident, *conditions, involves=(), actor=Actor.ROBOT, term=Blank.NOT_STATED):
    s = example()
    return Achievement(id=ident, label=ident, term=term, sources=(s.get("src.x105"),), actor=actor,
                       test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=involves,
                                     conditions=conditions))


def paid(a, term):
    s = example()
    return Award(id="award." + a.id[4:], label=term, term=term, sources=(s.get("src.x105"),), achievement=a,
                 value=Points(1), during=(s.get("period.main"),), levels=(MatchLevel.QUALIFICATION,),
                 credit_event=CreditEvent.CHECKED, assessed=CheckedAt(at=Instant(120), reached_by=Blank.NOT_APPLICABLE))


def touch(things, touching=True):
    return Touches(robot=Tested.ACTOR, part=example().get("thing.robot"), things=things, excludes=(), via=(),
                   within=(), touching=touching, support=Support.CONTACT)


def award(season, term):
    return next(a for a in answers(season)["scoring"]["awards"] if a["term"] == term)


def places(entry):
    return sorted(((t["term"] if isinstance(t["term"], str) else "?", t.get("side")) for t in entry["targets"]),
                  key=str)


class Sides(unittest.TestCase):
    def test_a_copy_of_a_state_gives_its_side_to_the_element_in_it(self):
        """Catches a place inside a state reached through a copy ('on a perch of its alliance set high': the robot
        touches own(perch set high), whose perch is bare by rule) answered with no side, as if any alliance's.
        Control: the perch award that names own(perch) directly keeps OWN."""
        s = example()
        on_high = next(a for a in answers(s)["scoring"]["awards"]
                       if "ach.on-high-perch" in a["trace"]["rows"])
        self.assertEqual(places(on_high), [("perch", "OWN")])
        self.assertEqual(places(award(s, "on perch")), [("perch", "OWN")])  # control

    def test_an_opponents_state_is_seen_from_the_opponent(self):
        """Catches the sides inside an opponent's state read from the scoring robot ('touching an opponent robot on
        its perch' names the opponent's perch, not this alliance's). Control: through the alliance's own state the
        perch stays OWN."""
        s = example()
        perched = s.get("ach.on-perch")
        against = state("ach.against-percher", touch((Copy(of=perched, side=Side.OPPONENT),)))
        beside = state("ach.beside-percher", touch((Copy(of=perched, side=Side.OWN),)))
        season = plus(s, against, paid(against, "against"), beside, paid(beside, "beside"))
        self.assertEqual(places(award(season, "against")), [("perch", "OPPONENT")])
        self.assertEqual(places(award(season, "beside")), [("perch", "OWN")])  # control


class StatesAndContactsRuledOut(unittest.TestCase):
    def test_a_state_that_must_not_hold_names_no_place(self):
        """Catches a state the robot must NOT be in ('parked: in its start zone and not on its perch') answered as a
        place the award is about. Control: the same state that must hold names its perch."""
        s = example()
        start = Copy(of=s.get("zone.start"), side=Side.OWN)
        zone = InZone(robot=Tested.ACTOR, part=s.get("thing.robot"), test=ZoneTest.PARTLY_IN, zones=(start,))
        parked = state("ach.parked", zone, InState(robot=Tested.ACTOR, state=s.get("ach.on-perch"), holds=False))
        up = state("ach.up", zone, InState(robot=Tested.ACTOR, state=s.get("ach.on-perch"), holds=True))
        season = plus(s, parked, paid(parked, "parked"), up, paid(up, "up"))
        self.assertEqual(places(award(season, "parked")), [("start zone", "OWN")])
        self.assertEqual(places(award(season, "up")), [("perch", "OWN"), ("start zone", "OWN")])  # control

    def test_a_thing_it_must_touch_none_of_is_not_a_target_even_through_a_state(self):
        """Catches a place a state it is built on names, which the award's own conditions forbid touching ('on the
        top bar: in the climbing state, touching none of the lower bars') answered as its target. Control: without
        the touch-none condition, the inherited place stays."""
        s = example()
        perch, bin_ = Copy(of=s.get("thing.perch"), side=Side.OWN), Copy(of=s.get("thing.bin"), side=Side.OWN)
        base = state("ach.base", touch((perch,)), touch((bin_,)))
        top = state("ach.top", InState(robot=Tested.ACTOR, state=base, holds=True), touch((bin_,), touching=False))
        any_ = state("ach.any", InState(robot=Tested.ACTOR, state=base, holds=True))
        season = plus(s, base, top, paid(top, "top"), any_, paid(any_, "any"))
        self.assertEqual(places(award(season, "top")), [("perch", "OWN")])
        self.assertEqual(places(award(season, "any")), [("bin", "OWN"), ("perch", "OWN")])  # control


class WhereACountIsTaken(unittest.TestCase):
    def test_a_count_per_alliance_and_per_holder_names_both_with_its_side(self):
        """Catches a count's place dropped ('3 slots holding a crate in a row of the rack': per (EACH_ALLIANCE,
        rack)) and its counted element answered with no side, though the count is the alliance's own. Control: the
        crate inside the counted slot state keeps the side it was written with (any alliance's)."""
        chain = award(example(), "chain")
        self.assertEqual(places(chain), [("rack", "OWN"), ("slot", "OWN")])
        self.assertEqual(chain["pieces"], [{"term": "crate", "side": "ANY"}])  # control: as written

    def test_a_count_per_the_element_a_state_is_about_takes_that_elements_side(self):
        """Catches the element a state is about written twice, once with no side, when the state counts per that
        element ('a slot holding 2 crates': per the slot), though the state was reached as the alliance's own.
        Control: the count per alliance still names the rack as its own."""
        s = example()
        slot, crate = s.get("thing.rack-slot"), s.get("ach.crate-controlled")
        full = state("ach.slot-full", Measured(subject=crate, measure=Measure.COUNT, basis=Basis.MEASURED,
                                               per=(slot,), least=Count(2), most=Unbounded.UNBOUNDED,
                                               edges=Edges.ALLOWED, groups=Groups.WHOLE),
                     involves=(slot,), actor=Actor.ELEMENT)
        rows = state("ach.full-rows", Measured(subject=full, measure=Measure.COUNT, basis=Basis.MEASURED,
                                               per=(Per.EACH_ALLIANCE, s.get("thing.rack")), least=Count(1),
                                               most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED, groups=Groups.WHOLE),
                     actor=Actor.ALLIANCE)
        got = places(award(plus(s, full, rows, paid(rows, "full rows")), "full rows"))
        self.assertEqual(got, [("rack", "OWN"), ("slot", "OWN")])


class PiecesAndOpenings(unittest.TestCase):
    def test_an_awards_pieces_keep_their_side(self):
        """Catches an award's piece written with no side when the achievement names a copy ('a crate of either
        color in its bin': any_copy), so a reader cannot tell whose pieces score. Control: the award's target keeps
        its side as before."""
        entry = next(a for a in answers(example())["scoring"]["awards"]
                     if a["term"] == "crate in bin" and a["periods"][0]["start"]["num"] == 0)
        self.assertEqual(entry["pieces"], [{"term": "crate", "side": "ANY"}])
        self.assertEqual(places(entry), [("bin", "OWN")])  # control

    def test_an_opening_of_a_field_thing_is_a_target(self):
        """Catches the opening an award is scored through (a FEATURE of a field thing) dropped from its targets.
        Control: a FEATURE of a robot part is not a field target."""
        s = example()
        mouth = Thing(id="thing.bin-mouth", label="bin mouth", term=Blank.NOT_STATED, sources=(s.get("src.x102"),),
                      kind=ThingKind.FEATURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1),
                      part_of=(s.get("thing.bin"),))
        lip = Thing(id="thing.bumper-lip", label="bumper lip", term=Blank.NOT_STATED, sources=(s.get("src.x102"),),
                    kind=ThingKind.FEATURE, belongs=Belonging.EACH_ROBOT, copies=Count(1),
                    part_of=(s.get("thing.bumpers"),))
        through = state("ach.through", touch((Copy(of=mouth, side=Side.OWN), Copy(of=lip, side=Side.OWN))))
        targets = award(plus(s, mouth, lip, through, paid(through, "through")), "through")["targets"]
        self.assertEqual([t.get("part_of") for t in targets], [[{"term": "bin", "roles": []}]])


class ThresholdsAndGroups(unittest.TestCase):
    def test_a_threshold_that_counts_thresholds_shows_theirs(self):
        """Catches a threshold over other thresholds ('3 full shelves', each shelf full at 4 crates) answered only
        by the counted thresholds' names, hiding the 4. Control: a threshold over plain states lists them as
        before, with no nested threshold."""
        s = example()
        counts = award(s, "stocked bin")["threshold"]["counts"]
        self.assertEqual([c["threshold"]["at_least"]["si"] for c in counts], [4.0])
        self.assertNotIn("threshold", award(s, "full bin")["threshold"]["counts"][0])  # control

    def test_the_same_counted_entry_is_listed_once(self):
        """Catches a threshold listing one counted thing twice (two states that answer alike, as an award paid in
        two periods), so a reader counts it twice. Control: two different counted states are both listed."""
        s = example()
        twin = state("ach.twin", actor=Actor.ALLIANCE, involves=(Copy(of=s.get("thing.bin"), side=Side.OWN),))
        twin2 = state("ach.twin2", actor=Actor.ALLIANCE, involves=(Copy(of=s.get("thing.bin"), side=Side.OWN),))
        other = state("ach.other", actor=Actor.ALLIANCE, involves=(Copy(of=s.get("thing.perch"), side=Side.OWN),),
                      term="other")
        both = Achievement(id="ach.both", label="both", term="both", sources=(s.get("src.x105"),),
                           actor=Actor.ALLIANCE, test=CountAtLeast(counts=(twin, twin2, other), at_least=Count(2),
                                                                   instead=(), whose=Whose.OWN))
        pay = replace(s.get("award.stocked-bin"), id="award.both", label="both", term="both", achievement=both)
        counts = award(plus(s, twin, twin2, other, both, pay), "both")["threshold"]["counts"]
        self.assertEqual(len(counts), 2)

    def test_a_size_of_a_group_of_pieces_is_each_ones(self):
        """Catches a size the manual gives a group of pieces ('game pieces are 2 in. thick': a Dimension of the
        group, which each member has) missing from each piece's sizes. Control: a group that does not hold the
        piece gives it nothing."""
        s = example()
        crate = s.get("piece.crate")
        group = Thing(id="thing.game-pieces", label="game pieces", term=Blank.NOT_STATED,
                      sources=(s.get("src.x103"),), kind=ThingKind.GROUPING, belongs=Belonging.SHARED,
                      copies=Blank.NOT_APPLICABLE, part_of=(), members=(crate,))
        other = Thing(id="thing.other-group", label="other", term=Blank.NOT_STATED, sources=(s.get("src.x103"),),
                      kind=ThingKind.GROUPING, belongs=Belonging.SHARED, copies=Blank.NOT_APPLICABLE,
                      part_of=(), members=(s.get("thing.bin"),))

        def thick(of, ident):
            return Dimension(id=ident, label=ident, sources=(s.get("src.x103"),), of=of, measure=Measure.THICKNESS,
                             reference=Blank.NOT_APPLICABLE, value=Band(nominal=Length(1), least=Blank.NOT_STATED,
                                                                       most=Blank.NOT_STATED,
                                                                       exactness=Exactness.NOMINAL))
        season = plus(s, group, other, thick(group, "dim.group-thick"), thick(other, "dim.other-thick"))
        sizes = [r for p in answers(season)["supply"]["pieces"] for x in p["sizes"] for r in x["trace"]["rows"]]
        self.assertIn("dim.group-thick", sizes)
        self.assertNotIn("dim.other-thick", sizes)  # control


class FeatureCopies(unittest.TestCase):
    def test_a_feature_is_named_with_how_many_there_are(self):
        """Catches a count the manual states for a feature ('each loading wall has 5 openings', a FEATURE with
        copies 5) answered nowhere: the answers name a FEATURE by what it is part of and how many there are.
        Control: a thing that is not a FEATURE is named by term and roles only."""
        s = example()
        slot = Thing(id="thing.bin-slot", label="bin slot", term=Blank.NOT_STATED, sources=(s.get("src.x102"),),
                     kind=ThingKind.FEATURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(5),
                     part_of=(s.get("thing.bin"),))
        wide = Dimension(id="dim.bin-slot-width", label="slot width", sources=(s.get("src.x102"),), of=slot,
                         measure=Measure.WIDTH, reference=Blank.NOT_APPLICABLE,
                         value=Band(nominal=Length(1), least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                    exactness=Exactness.NOMINAL))
        things = answers(plus(s, slot, wide))["field"]["things"]
        of = next(x["of"] for e in things for x in e["sizes"] if "dim.bin-slot-width" in x["trace"]["rows"])
        self.assertEqual(of["copies"]["si"], 5)
        self.assertNotIn("copies", next(e for e in answers(s)["scoring"]["awards"]
                                        if e["term"] == "on perch")["targets"][0])  # control


class PieceStatesInAnElementsState(unittest.TestCase):
    def test_an_elements_state_is_its_own_place_not_its_piece_states(self):
        """Catches a place widened by a general piece state ('a crate on any shelf') that an element's state pairs
        with its own element ('shelf 1 holding a crate': shelf 1 and that piece state), so a reward for one's own
        shelf lists every shelf of either alliance. Control: the piece state's crate is still among the pieces."""
        s = example()
        crate, shelf1 = s.get("piece.crate"), s.get("thing.shelf-1")
        shelves = Thing(id="thing.shelves", label="shelves", term="shelves", sources=(s.get("src.x144"),),
                        kind=ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE, copies=Blank.NOT_APPLICABLE,
                        part_of=(), members=tuple(s.get(f"thing.shelf-{k}") for k in (1, 2, 3)))
        on_any = state("ach.crate-on-any-shelf", Touches(robot=Tested.ACTOR, part=crate, things=(
            Copy(of=shelves, side=Side.ANY),), excludes=(), via=(), within=(), touching=True, support=Support.SOME),
                       involves=(crate,), actor=Actor.PIECE)
        held = state("ach.shelf-1-held", involves=(shelf1, Copy(of=on_any, side=Side.ANY)), actor=Actor.ELEMENT)
        mine = state("ach.mine-held", touch((Copy(of=held, side=Side.OWN),)))
        entry = award(plus(s, shelves, on_any, held, mine, paid(mine, "mine held")), "mine held")
        self.assertEqual(places(entry), [("shelf 1", "OWN")])
        self.assertEqual([p["term"] for p in entry["pieces"]], ["crate"])  # control


if __name__ == "__main__":
    unittest.main()
