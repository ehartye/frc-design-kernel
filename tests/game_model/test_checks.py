"""Cross-row checks: the clean example is the control; each planted defect trips exactly its check."""

import tempfile
import unittest
from pathlib import Path

from game_model import *
from game_model.season import SeasonError
from game_model.serial import season_from_json, season_to_json
from game_model.validate import CHECKS, NOTES, notes, validate

from .helpers import example, plus, swap


def checks(season):
    return {p.check for p in validate(season)}


class CrossRowChecks(unittest.TestCase):
    def setUp(self):
        self.s = example()

    def assertOnly(self, season, check):
        self.assertIn(check, CHECKS)
        self.assertEqual(checks(season), {check})

    def test_control_clean_season(self):
        """Control: catches a check that fails to detect clean season."""
        self.assertEqual(validate(self.s), [])

    def test_one_game(self):
        """Catches a regression where one game no longer holds."""
        self.assertOnly(Season([r for r in self.s if not isinstance(r, Game)]), "one-game")

    def test_phases_overlap_and_end(self):
        """Catches a regression where phases overlap and end no longer holds."""
        self.assertOnly(swap(self.s, "period.main", start=Instant(15)), "phases")
        self.assertOnly(swap(self.s, "game", match_end=Instant(150)), "phases")

    def test_control_of_windows(self):
        """Control: catches a check that fails to detect of windows."""
        self.assertOnly(swap(self.s, "period.closing", control=Control.DRIVER_OPERATED), "control")

    def test_grace_moment_before_period(self):
        """Catches a regression where grace moment before period no longer holds."""
        ok = CheckedAt(at=Instant(122), reached_by=Instant(121))
        self.assertEqual(validate(swap(self.s, "award.on-perch", assessed=ok)), [])  # control
        early = CheckedAt(at=Instant(122), reached_by=Instant(10))
        self.assertOnly(swap(self.s, "award.on-perch", assessed=early), "assessment")

    def test_assessment_before_period(self):
        """Catches a regression where assessment before period no longer holds."""
        self.assertOnly(swap(self.s, "award.on-perch", assessed=CheckedAt(at=Instant(10), reached_by=Blank.NOT_APPLICABLE)), "assessment")

    def test_loops_cannot_be_read(self):
        """Catches a regression where loops cannot be read no longer holds."""
        with self.assertRaisesRegex(SeasonError, "loop"):
            swap(self.s, "ach.early-start", test=CountAtLeast(counts=(self.s.get("ach.full-bin"),),
                                                               at_least=Count(1), instead=(), whose=Whose.OWN))

    def test_duplicate(self):
        """Catches a regression where duplicate no longer holds."""
        dim = self.s.get("dim.crate-side")
        twin = Dimension(id="dim.crate-side-again", label="crate", sources=dim.sources, of=dim.of,
                         measure=dim.measure, value=dim.value, reference=dim.reference)
        self.assertOnly(plus(self.s, twin), "duplicate")

    def test_duplicate_through_a_group_of_one(self):
        """Catches a regression where duplicate through a group of one no longer holds."""
        lim, ctl = self.s.get("limit.controller-firmware"), self.s.get("thing.controller")
        fields_ = {f: getattr(lim, f) for f in Limit.__dataclass_fields__}

        def group(*members):
            return Thing(id="thing.ctl-group", label="controllers", sources=lim.sources, kind=ThingKind.GROUPING,
                         belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(), members=members)
        twin = Limit(**{**fields_, "id": "limit.firmware-again", "subject": group(ctl)})
        self.assertOnly(plus(self.s, twin), "duplicate")
        other = Limit(**{**fields_, "id": "limit.firmware-again", "subject": group(ctl, self.s.get("thing.robot"))})
        self.assertNotIn("duplicate", checks(plus(self.s, other)))  # control: a group of two is another subject

    def test_out_of_scope_source_cited(self):
        """Catches a regression where out of scope source cited no longer holds."""
        self.assertOnly(swap(self.s, "src.x110", coverage=Coverage.OUT_EVENT), "out-of-scope")

    def test_source_key_twice(self):
        """Catches a regression where source key twice no longer holds."""
        x = self.s.get("src.x110")
        again = Source(id="src.again", label="again", key=x.key, kind=x.kind, document=x.document, page=2,
                       quote="other words", coverage=Coverage.COVERED)
        self.assertEqual(checks(plus(self.s, again)), {"source-key"})

    def test_location_copies(self):
        """Catches a regression where location copies no longer holds."""
        perch = self.s.get("thing.perch")
        ok = Location(id="loc.perch", label="perch", sources=perch.sources, of=perch, alliance=Alliance.RED, copy=1,
                      x=Length(1), y=Length(0), z=Blank.NOT_ENTERED, heading=Blank.NOT_APPLICABLE)
        self.assertEqual(validate(plus(self.s, ok)), [])  # control
        bad = Location(id="loc.perch", label="perch", sources=perch.sources, of=perch, alliance=Blank.NOT_APPLICABLE,
                       copy=2, x=Length(1), y=Length(0), z=Blank.NOT_ENTERED, heading=Blank.NOT_APPLICABLE)
        self.assertOnly(plus(self.s, bad), "copies")

    def test_cap_scope(self):
        """Catches a regression where cap scope no longer holds."""
        self.assertOnly(swap(self.s, "cap.bin", per=CapScope.EACH_ROBOT), "cap-scope")

    def test_penalty_points(self):
        """Catches a regression where penalty points no longer holds."""
        self.assertOnly(swap(self.s, "pen.minor", points_to_opponent=Points(0)), "penalty")

    def test_dispute_sources(self):
        """Catches a regression where dispute sources no longer holds."""
        mass = self.s.get("limit.mass")
        a, b = self.s.get("src.x110"), self.s.get("src.x108")
        ok = Dispute(id="dispute.mass", label="mass", sources=(a, b), about=mass, field_name="most", followed=a,
                     overruled=b, overruled_says="55 kg", treatment=Treatment.LATER_ISSUE)
        self.assertEqual(validate(plus(self.s, ok)), [])  # control
        bad = Dispute(id="dispute.mass", label="mass", sources=(a,), about=mass, field_name="most", followed=a,
                      overruled=b, overruled_says="55 kg", treatment=Treatment.LATER_ISSUE)
        self.assertOnly(plus(self.s, bad), "dispute")

    def like(self, row_id, **changes):
        row = self.s.get(row_id)
        return type(row)(**{**{f: getattr(row, f) for f in row.__dataclass_fields__}, **changes})

    def test_overlapping_limits_both_apply(self):
        # control: a stricter limit inside a zone, on top of a general one (each charged on its own) is fine
        """Catches a regression where overlapping limits both apply no longer holds."""
        reach = self.like("limit.height", id="limit.reach-anywhere", measure=Measure.EXTENSION, most=Length(1),
                          reference=Copy(of=self.s.get("thing.bumpers"), side=Side.OWN), conditions=())
        none_in_dock = self.like("limit.height", id="limit.reach-in-dock", measure=Measure.EXTENSION, most=Length(0),
                                 reference=Copy(of=self.s.get("thing.bumpers"), side=Side.OWN))
        self.assertEqual(validate(plus(self.s, reach, none_in_dock)), [])

    def test_limit_conflict(self):
        """Catches a regression where limit conflict no longer holds."""
        floor = self.like("limit.height", id="limit.height-floor", least=Length(2), most=Unbounded.UNBOUNDED)
        self.assertOnly(plus(self.s, floor), "limit-conflict")

    def test_limit_shadowed(self):
        # "1.2 m unless in the dock, then 1.6 m" written without the complement condition on the 1.2 m row
        """Catches a regression where limit shadowed no longer holds."""
        no_complement = swap(self.s, "limit.height", conditions=())
        self.assertOnly(no_complement, "limit-shadowed")

    def test_limits_at_different_kinds_of_event_never_pair(self):
        """Catches a regression where limits at different kinds of event never pair no longer holds."""
        light = swap(self.s, "limit.mass", events=(self.s.get("event.other"),))
        mass = light.get("limit.mass")
        heavy = Limit(**{**{f: getattr(mass, f) for f in Limit.__dataclass_fields__}, "id": "limit.mass-champs",
                         "most": Mass(60), "events": (light.get("event.championship"),)})
        self.assertEqual(validate(plus(light, heavy)), [])
        self.assertOnly(plus(self.s, self.like("limit.mass", id="limit.mass-champs", most=Mass(60),
                                                events=(self.s.get("event.championship"),))),
                        "limit-shadowed")  # control: the 50 kg rule holds at every event

    def test_second_threshold_on_one_amount_is_no_problem(self):
        # control: "pin over 5 s: minor; a note: a pin over 20 s also earns a card" is two Limits, both charged
        """Catches a regression where second threshold on one amount is no problem no longer holds."""
        card = self.s.get("pen.card")
        long_pin = self.like("limit.pin-time", id="limit.long-pin", most=Duration(20), consequences=(
            Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE,
                 effects=(Sanction(penalty=card, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),)),))
        self.assertEqual(validate(plus(self.s, long_pin)), [])
        # the same further threshold costing the same as the first, but only in the closing window: a slip
        narrower = self.like("limit.pin-time", id="limit.long-pin", most=Duration(20),
                             when=(self.s.get("period.closing"),))
        self.assertOnly(plus(self.s, narrower), "limit-shadowed")

    def test_supply_share(self):
        """Catches a regression where supply share no longer holds."""
        self.assertOnly(swap(self.s, "supply.dock", least=Count(13), most=Count(13)), "supply-share")
        self.assertOnly(swap(self.s, "supply.preload", whose=Belonging.SHARED), "supply-share")
        # "1 of either kind": a share of a group, drawn from a kind's total, when the group lists that kind
        crate, robot = self.s.get("piece.crate"), self.s.get("thing.robot")
        either = Thing(id="thing.either-kind", label="either kind", sources=crate.sources, kind=ThingKind.GROUPING,
                       belongs=Belonging.EACH_ALLIANCE, copies=Blank.NOT_APPLICABLE, part_of=(), members=(crate,))
        other = Thing(**{**{f: getattr(either, f) for f in either.__dataclass_fields__},
                         "id": "thing.other-group", "members": (robot,)})
        for group, found in ((either, []), (other, ["supply-share"])):
            s = swap(plus(self.s, group), "supply.preload", piece=group)
            self.assertEqual([p.check for p in validate(s)], found)

    def test_tier_combine(self):
        """Catches a regression where tier combine no longer holds."""
        minor, major = self.s.get("pen.minor"), self.s.get("pen.major")
        warn = Penalty(id="pen.warning", label="verbal warning", sources=minor.sources, points_to_opponent=Points(0),
                       effect=PenaltyEffect.WARNING)
        card = self.s.get("pen.card")
        cancel = Cancel(achievements=(self.s.get("ach.on-perch"),), whom=Whom.VIOLATING_ROBOT, which=CancelScope.WHOLE_MATCH)

        def rule(*tiers):
            return swap(plus(self.s, warn), "req.no-ram", consequences=tuple(
                Tier(when=(), applies_if=() if i == 0 else (Trigger.REPEATED,), stated="", combine=c,
                     effects=tuple(Sanction(penalty=e, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT)
                                   if isinstance(e, Penalty) else e for e in effects))
                for i, (c, effects) in enumerate(tiers)))
        R, A = Combine.REPLACE, Combine.ADD
        # controls: the manuals' own readings
        self.assertEqual(validate(rule((R, [minor]), (R, [major]))), [])          # FOUL. If REPEATED, TECH FOUL
        self.assertEqual(validate(rule((R, [minor]), (A, [card]))), [])           # FOUL. If egregious, YELLOW CARD
        self.assertEqual(validate(rule((R, [warn]), (R, [card]))), [])            # warning. If subsequent, card
        self.assertEqual(validate(rule((R, [minor]), (A, [cancel]))), [])
        # 'FOUL, plus TECH FOUL if REPEATED' ('a FOUL and a TECH FOUL are assessed'), 'MINOR FOUL, and for every
        # 3 seconds ... a MAJOR FOUL', 'Verbal warning, plus YELLOW CARD if subsequent': the word adds, so ADD
        self.assertEqual(validate(rule((R, [minor]), (A, [major]))), [])
        self.assertEqual(validate(rule((R, [warn]), (A, [card]))), [])
        self.assertOnly(rule((R, [minor]), (R, [cancel])), "tier-combine")        # a Cancel would drop the FOUL
        self.assertOnly(rule((R, [minor, cancel])), "tier-combine")               # mixed in one tier
        # a CostOnRules's tiers are read among themselves, by the same words
        placed = self.s.get("cost.robot-rules-when-placed")
        twice = Tier(when=(), applies_if=(Trigger.REPEATED,), stated="", combine=A,
                     effects=(Sanction(penalty=card, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),))
        self.assertEqual(validate(swap(self.s, placed.id, consequences=placed.consequences + (twice,))), [])
        self.assertOnly(swap(self.s, placed.id, consequences=placed.consequences + (
            Tier(when=(), applies_if=(), stated="", combine=R, effects=(cancel,)),)), "tier-combine")

    def test_same_copy(self):
        """Catches a regression where same copy no longer holds."""
        wire = self.s.get("limit.wire-gauge")  # control: the clean season ties the breaker to the wire's circuit
        loose = swap(self.s, wire.id, per=(Per.EACH_ITEM,))
        self.assertOnly(loose, "same-copy")
        robot_wide = Measured(subject=self.s.get("thing.breaker"), measure=Measure.CURRENT,
                              basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,), least=Current(20),
                              most=Unbounded.UNBOUNDED, edges=Edges.BREAKS)
        self.assertEqual(validate(swap(self.s, wire.id, per=(Per.EACH_ITEM,), conditions=(robot_wide,))), [])

    def test_repeated_threshold(self):
        """Catches a regression where repeated threshold no longer holds."""
        shelves = [self.s.get(f"ach.crate-on-shelf-{k}") for k in (1, 2, 3)]
        src = self.s.get("src.x144")

        def per_shelf(k, at_least=4):
            return Achievement(id=f"ach.shelf-{k}-full", label="shelf full", sources=(src,), actor=Actor.ALLIANCE,
                               test=CountAtLeast(counts=(shelves[k - 1],), at_least=Count(at_least), whose=Whose.OWN))

        def bonus(*parts):
            return Achievement(id="ach.bonus-x", label="bonus", sources=(src,), actor=Actor.ALLIANCE,
                               test=CountAtLeast(counts=parts, at_least=Count(len(parts)), whose=Whose.OWN))
        a, b, c = per_shelf(1), per_shelf(2), per_shelf(3)
        self.assertOnly(plus(self.s, a, b, c, bonus(a, b, c)), "repeated-threshold")
        d = per_shelf(2, 5)  # control: different numbers are different thresholds
        self.assertEqual(validate(plus(self.s, a, d, bonus(a, d))), [])

    def test_repeated_height(self):
        """Catches a regression where repeated height no longer holds."""
        dock = self.s.get("zone.dock")
        tall = replace(dock, id="zone.tall-dock", top=Length(2), term=Blank.NOT_STATED)  # a term is one row's

        def height(metres):
            return Dimension(id="dim.tall-dock-height", label="2 m tall", sources=dock.sources, of=tall,
                             measure=Measure.HEIGHT, reference=Blank.NOT_APPLICABLE, value=Band(
                                 nominal=Length(metres), least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                 exactness=Exactness.EXACT))
        self.assertOnly(plus(self.s, tall, height(2)), "repeated-height")
        self.assertEqual(validate(plus(self.s, tall)), [])  # control: the top alone

    def test_every_check_has_a_test(self):
        """Catches a regression where every check has a test no longer holds."""
        tested = {"limit-conflict", "limit-shadowed", "supply-share", "one-game", "phases", "control", "assessment",
                  "duplicate", "out-of-scope", "source-key", "copies", "cap-scope", "penalty", "dispute",
                  "tier-combine", "same-copy", "repeated-threshold", "repeated-height",
                  "empty-within",  # empty-within: test_sides.SharedPieceStates.test_empty_within
                  "allow-list-kind",  # allow-list-kind: test_kinds.AllowListKinds.test_check_asks_for_the_kind
                  "dead-at-check",  # dead-at-check: test_timing.Timing.test_dead_at_check
                  "pair-reference",  # pair-reference: test_pairs.Pairs.test_pair_reference_check
                  "needed", "term", "one-form"}  # test_needed: NeededFacts, Terms, OneForm
        self.assertEqual(tested, set(CHECKS))
        self.assertEqual({"empty-holder", "unkept"}, set(NOTES))  # notes: Notes.test_empty_holder, test_unkept


SMALL = '''from datetime import date
from game_model import *
BOOK = Document(id="doc.b", label="book", kind=DocKind.MANUAL, version="1", issued=date(2000, 1, 1))
def src(i):
    return Source(id=i, label=i, key=i, kind=SourceKind.SECTION, document=BOOK, page=1, quote="q",
                  coverage=Coverage.COVERED)
A = src("src.a")
{second} = src("src.b")
'''


class Notes(unittest.TestCase):
    def test_empty_holder(self):
        """Catches a regression where empty holder no longer holds."""
        self.assertEqual(notes(example()), [])  # control: each wire is part_of its circuit
        loose = swap(example(), "thing.wire", part_of=(example().get("thing.robot"),))
        self.assertEqual({(p.check, p.row) for p in notes(loose)}, {("empty-holder", "limit.wire-gauge")})
        self.assertEqual(validate(loose), [])  # a note, never a problem

    def test_unkept(self):
        """Catches a regression where unkept no longer holds."""
        with tempfile.TemporaryDirectory() as d:
            for second, found in (("A", ["src.a"]), ("B", [])):  # 'A' bound again drops src.a; 'B' is the control
                path = Path(d) / f"s_{second}.py"
                path.write_text(SMALL.format(second=second), encoding="utf-8")
                self.assertEqual([p.row for p in notes(load_season_file(path)) if p.check == "unkept"], found)


class Loading(unittest.TestCase):
    def test_broken_reference(self):
        """Catches a regression where broken reference no longer holds."""
        rows = season_to_json(example())
        season_from_json(rows)  # control
        bad = [r for r in rows if r["id"] != "thing.robot"]
        with self.assertRaisesRegex(SeasonError, "broken reference"):
            season_from_json(bad)

    def test_unknown_type(self):
        """Catches a regression where unknown type no longer holds."""
        rows = season_to_json(example()) + [{"type": "Hold", "id": "hold.x"}]
        with self.assertRaisesRegex(SeasonError, "does not know"):
            season_from_json(rows)

    def test_two_rows_one_id(self):
        """Catches a regression where two rows one id no longer holds."""
        s = example()
        src = s.get("src.x110")
        clash = Source(id="src.x110", label="other", key="Z1", kind=src.kind, document=src.document, page=1,
                       quote="q", coverage=Coverage.COVERED)
        with self.assertRaises(SeasonError):
            Season(list(s) + [clash])

    def test_amounts_in_json_are_plain_numbers_and_exact(self):
        """Catches a regression where amounts in json are plain numbers and exact no longer holds."""
        rows = season_to_json(example())
        side = next(r for r in rows if r["id"] == "dim.crate-side")["value"]["most"]
        self.assertIsInstance(side["si"], float)  # ready for arithmetic in any language
        self.assertAlmostEqual(side["si"], 0.305)
        self.assertEqual((side["num"], side["den"]), (61, 200))
        self.assertEqual(season_from_json(rows).get("dim.crate-side").value.most, Length(305, "mm"))  # control
        side["num"] = "61"
        with self.assertRaisesRegex(SeasonError, "whole numbers"):
            season_from_json(rows)

    def test_text_for_a_number_in_a_release(self):
        """Catches a regression where text for a number in a release no longer holds."""
        rows = season_to_json(example())
        for r in rows:
            if r["id"] == "pen.minor":
                r["points_to_opponent"] = "3"
        with self.assertRaises(TypeError):
            season_from_json(rows)


if __name__ == "__main__":
    unittest.main()
