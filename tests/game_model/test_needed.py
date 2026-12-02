"""What the answers need from a season: part roles, measures of roles, the new fields, one form per fact, and
the manual's own names (terms). Each check is shown failing on an invented season and passing on its control."""

import tempfile
import unittest
from datetime import date
from fractions import Fraction
from pathlib import Path

from game_model import *
from game_model.needed import FIELD_NEEDS, NEEDS, answering, not_stated, plays
from game_model.cli import Stop, run
from game_model.typecheck import FieldError
from game_model.validate import CHECKS, validate

from .helpers import example, plus, season_file, swap


def problems(season, check):
    return [p for p in validate(season) if p.check == check]


def without(season, *ids):
    return Season([r for r in season if r.id not in ids])


def snapshot(season, folder):
    """Write the season's snapshot (refused unless the season is clean), through a season file of its rows."""
    return run(["snapshot", str(season_file(season, folder)), "--out", str(Path(folder) / "out.json")])


def need(role, measure=Blank.NOT_APPLICABLE, stage=Blank.NOT_APPLICABLE):
    return next(n for n in NEEDS if (n.role, n.measure, n.stage) == (role, measure, stage))


def limit(s, ident, subject, measure, most, when, reference=Blank.NOT_APPLICABLE):
    return Limit(id=ident, label=ident, sources=(s.get("src.x108"),), subject=subject, measure=measure,
                 basis=Basis.MEASURED, per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=most, edges=Edges.ALLOWED,
                 or_meets=(), reference=reference, excludes=(), when=when, conditions=(), judged_by=Judge.INSPECTORS,
                 allowance=(), consequences=())


def part(s, ident, roles=(), kind=ThingKind.ROBOT_PART, term=Blank.NOT_STATED):
    return Thing(id=ident, label=ident, sources=(s.get("src.x108"),), kind=kind, belongs=Belonging.EACH_ROBOT,
                 copies=Count(1), part_of=(s.get("thing.robot"),), roles=roles, term=term)


class NeededFacts(unittest.TestCase):
    def setUp(self):
        self.s = example()

    def test_checks_are_listed(self):
        """Catches a new check that `checks` and the snapshot refusal would not name."""
        for name in ("needed", "term", "one-form"):
            self.assertIn(name, CHECKS)
        self.assertNotIn("needs", CHECKS)  # control: the listing is not of every word

    def test_missing_role_is_reported_and_refused(self):
        """Catches a forgotten part role (criterion 4): no Thing plays the perimeter and no NotStated row says the
        rules name none, so the season is reported by `check` and refused by `snapshot`. Control: the example, which
        says so in a NotStated row, passes both."""
        said = [n.id for n in self.s.of_type(NotStated) if n.role is PartRole.PERIMETER
                and n.measure is Blank.NOT_APPLICABLE]
        self.assertEqual(len(said), 1)
        self.assertEqual(problems(self.s, "needed"), [])  # control
        gone = without(self.s, *said)
        self.assertTrue(any("PERIMETER" in p.message for p in problems(gone, "needed")), validate(gone))
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(Stop, r"\[needed\]"):
                snapshot(gone, d)
            self.assertIn("wrote", snapshot(self.s, d))  # control

    def test_a_role_played_then_needs_its_measures(self):
        """Catches a selector that is satisfied by the role alone: once a part plays the perimeter, its starting
        perimeter (a PERIMETER Limit at MATCH_START) is needed too, and a Limit at INSPECTION is not the starting
        form. Control: a Limit at MATCH_START answers it."""
        said = [n.id for n in self.s.of_type(NotStated) if n.role is PartRole.PERIMETER]
        outline = part(self.s, "thing.outline", roles=(PartRole.PERIMETER,))
        s = plus(without(self.s, *said), outline)
        start = need(PartRole.PERIMETER, Measure.PERIMETER, Stage.MATCH_START)
        self.assertTrue(any(start.what in p.message for p in problems(s, "needed")))
        built = limit(self.s, "limit.outline-built", outline, Measure.PERIMETER, Length(3), (Stage.INSPECTION,))
        self.assertTrue(any(start.what in p.message for p in problems(plus(s, built), "needed")))
        at_start = limit(self.s, "limit.outline", outline, Measure.PERIMETER, Length(3), (Stage.MATCH_START,))
        self.assertEqual(answering(plus(s, at_start), start), [at_start])  # control
        self.assertFalse(any(start.what in p.message for p in problems(plus(s, at_start), "needed")))

    def test_a_role_not_stated_covers_its_measures(self):
        """Catches a NotStated role that still demands every measure of that role: the example says it has no
        perimeter, so its starting perimeter and the extension measured from it are not stated either."""
        for n in NEEDS:
            if PartRole.PERIMETER in (n.role, n.reference):
                self.assertIsNotNone(not_stated(self.s, n), n.what)
        mass = need(PartRole.ROBOT, Measure.MASS, Stage.INSPECTION)
        self.assertIsNone(not_stated(self.s, mass))  # control: stated, so not covered by a NotStated row
        self.assertEqual([x.id for x in answering(self.s, mass)], ["limit.mass"])

    def test_play_matches_periods_and_the_whole_robot_less_parts(self):
        """Catches a selector that reads stage or subject from words: the height in play is a HEIGHT Limit of the
        robot whose `when` meets the match (periods count), and the robot less its bumpers (leaves_out) plays the
        robot; a battery's height does not."""
        play = need(PartRole.ROBOT, Measure.HEIGHT, Stage.WHOLE_MATCH)
        self.assertEqual({x.id for x in answering(self.s, play)}, {"limit.height", "limit.height-in-dock"})
        body = self.s.get("thing.robot-less-bumpers")
        self.assertTrue(plays(body, PartRole.ROBOT))
        self.assertFalse(plays(self.s.get("thing.battery"), PartRole.ROBOT))  # control
        start = need(PartRole.ROBOT, Measure.HEIGHT, Stage.MATCH_START)
        said = [n.id for n in self.s.of_type(NotStated) if (n.role, n.measure) == (PartRole.ROBOT, Measure.HEIGHT)]
        tall = limit(self.s, "limit.start-height", body, Measure.HEIGHT, Length(1), (Stage.MATCH_START,))
        self.assertEqual(answering(plus(without(self.s, *said), tall), start), [tall])

    def test_parts_left_out_of_the_robot_mass_have_roles(self):
        """Catches a part that a robot mass limit leaves out without a role (Decision 3: the roles cover what mass
        limits leave out), so the answers could not name it. Control: the battery, which plays BATTERY."""
        tag = part(self.s, "thing.tag")
        mass = self.s.get("limit.mass")
        s = swap(plus(self.s, tag), "limit.mass", excludes=(mass.excludes[0], tag))
        self.assertTrue(any("thing.tag" in p.message for p in problems(s, "needed")))
        tagged = part(self.s, "thing.tag", roles=(PartRole.LOCATION_TAG,))
        s = swap(plus(self.s, tagged), "limit.mass", excludes=(mass.excludes[0], tagged))
        self.assertEqual(problems(s, "needed"), [])  # control

    def test_new_fields_left_not_entered_are_reported(self):
        """Catches the new fields left at their default (Blank.NOT_ENTERED): the manual's location and digest, the
        evidence cutoff, an award's crediting event and the terms the answers name things by. Control: the example
        fills them, and Blank.NOT_STATED is an explicit answer."""
        doc, game = self.s.of_type(Document)[0], self.s.of_type(Game)[0]
        cases = ((doc.id, "location", "Document.location"), (doc.id, "sha256", "Document.sha256"),
                 (game.id, "evidence_cutoff", "Game.evidence_cutoff"),
                 ("award.bin-main", "credit_event", "Award.credit_event"), ("award.bin-main", "term", "Award.term"),
                 ("piece.crate", "term", "Piece.term"), ("zone.dock", "term", "Zone.term"),
                 ("thing.bin", "term", "Thing.term"), ("thing.bumpers", "term", "Thing.term"))
        for row, name, words in cases:
            found = problems(swap(self.s, row, **{name: Blank.NOT_ENTERED}), "needed")
            self.assertTrue(any(words in p.row and row in p.message for p in found), (row, name, found))
            self.assertEqual(problems(swap(self.s, row, **{name: Blank.NOT_STATED}), "needed"), [], (row, name))
        quiet = swap(self.s, "thing.wire", term=Blank.NOT_ENTERED)  # a part no answer names: not needed
        self.assertEqual(problems(quiet, "needed"), [])
        threshold = swap(self.s, "award.full-bin", credit_event=Blank.NOT_ENTERED)  # no credit periods: not needed
        self.assertEqual(problems(threshold, "needed"), [])
        self.assertTrue(FIELD_NEEDS)

    def test_not_stated_rows_say_something_true(self):
        """Catches a NotStated row for a fact the season does state, or for a selector nothing needs: either would
        hide a real answer or carry a meaningless one. Control: the example's NotStated rows."""
        x = self.s.get("src.x110")
        mass = NotStated(id="notstated.mass", label="no mass", role=PartRole.ROBOT, measure=Measure.MASS,
                         stage=Stage.INSPECTION, reason="said by mistake", sources=(x,))
        self.assertTrue(any("notstated.mass" == p.row for p in problems(plus(self.s, mass), "needed")))
        odd = NotStated(id="notstated.odd", label="odd", role=PartRole.BATTERY, measure=Measure.WIDTH,
                        stage=Stage.INSPECTION, reason="nothing asks for this")
        self.assertTrue(any("notstated.odd" == p.row for p in problems(plus(self.s, odd), "needed")))
        self.assertEqual(problems(self.s, "needed"), [])  # control


class Terms(unittest.TestCase):
    def setUp(self):
        self.s = example()

    def test_two_rows_of_one_type_with_one_term(self):
        """Catches two rows of one type with the same manual term (criterion 4), the identity that holds across
        authors, compared without case or spacing. Awards of one term differ by their credit periods, so the
        opening and main awards of one table row are not a repeat. Control: distinct terms."""
        self.assertEqual(problems(self.s, "term"), [])  # control
        dup = swap(self.s, "award.on-perch", term=self.s.get("award.left-start").term.lower() + " ")
        self.assertEqual(problems(dup, "term"), [])  # different credit periods: not one identity
        same = swap(self.s, "award.on-high-perch", term=self.s.get("award.on-perch").term)
        self.assertEqual([p.check for p in problems(same, "term")], ["term"])
        things = swap(self.s, "thing.perch", term=self.s.get("thing.bin").term)
        self.assertEqual(len(problems(things, "term")), 1)
        self.assertEqual(self.s.get("award.bin-opening").term, self.s.get("award.bin-main").term)

    def test_term_is_one_line(self):
        """Catches a term that is a paragraph rather than the manual's printed name."""
        for bad in ("two\nlines", " ", "x" * 101):
            with self.assertRaises(FieldError, msg=bad):
                part(self.s, "thing.x", term=bad)
        self.assertEqual(part(self.s, "thing.y", term="FRAME").term, "FRAME")  # control


class OneForm(unittest.TestCase):
    def setUp(self):
        self.s = without(example(), "dim.field-depth")  # the example's own field depth; each test adds one

    def size(self, measure):
        return Dimension(id="dim.field-long", label="field", sources=(self.s.get("src.x102"),),
                         of=self.s.get("thing.field"), measure=measure, reference=Blank.NOT_APPLICABLE,
                         value=Band(nominal=Length(16), least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                    exactness=Exactness.NOMINAL))

    def test_field_length_uses_depth(self):
        """Catches the field's long size written as LENGTH (criterion 5); Measure.DEPTH is the field's long
        direction. Control: the same size as DEPTH."""
        # the LENGTH is the wrong form, and leaves the needed depth unstated
        self.assertEqual([p.check for p in validate(plus(self.s, self.size(Measure.LENGTH)))], ["needed", "one-form"])
        self.assertEqual(validate(plus(self.s, self.size(Measure.DEPTH))), [])  # control

    def test_robot_height_is_height(self):
        """Catches the robot's height written as TOP_ABOVE the flat floor (a second encoding of HEIGHT). Control:
        TOP_ABOVE of a part, which is a position, not the robot's size."""
        robot, bumpers = self.s.get("thing.robot"), self.s.get("thing.bumpers")
        top = limit(self.s, "limit.top", robot, Measure.TOP_ABOVE, Length(1), (Stage.WHOLE_MATCH,), Datum.FLAT_FLOOR)
        self.assertIn("one-form", {p.check for p in validate(plus(self.s, top))})
        ok = limit(self.s, "limit.top", bumpers, Measure.TOP_ABOVE, Length(Fraction(1, 5)), (Stage.WHOLE_MATCH,),
                   Datum.FLAT_FLOOR)
        self.assertNotIn("one-form", {p.check for p in validate(plus(self.s, ok))})

    def test_a_role_is_played_once(self):
        """Catches two Things playing one part role, which would make every selector of that role ambiguous.
        Control: the example's one bumpers."""
        second = part(self.s, "thing.more-bumpers", roles=(PartRole.BUMPERS,))
        self.assertIn("one-form", {p.check for p in validate(plus(self.s, second))})
        self.assertNotIn("one-form", {p.check for p in validate(self.s)})  # control

    def test_starting_configuration_is_match_start(self):
        """Catches a starting size written at INSPECTION with the starting configuration as a state condition (a
        second form of Stage.MATCH_START): the answers would find no starting size, or find it from another rule's
        copy. Controls: the same Limit at MATCH_START, and a size at INSPECTION with no state (any configuration)."""
        shape = Achievement(id="ach.starting-shape", label="in its starting shape", sources=(self.s.get("src.x108"),),
                            actor=Actor.ROBOT, test=Observed(nature=Nature.STATE, judged_by=Judge.INSPECTORS))
        robot = self.s.get("thing.robot")

        def height(when, conditions):
            lim = limit(self.s, "limit.starting-height", robot, Measure.HEIGHT, Length(1), when)
            return Limit(**{**{f: getattr(lim, f) for f in lim.__dataclass_fields__}, "conditions": conditions})

        in_shape = (InState(robot=Tested.ACTOR, state=shape, holds=True),)
        late = plus(self.s, shape, height((Stage.INSPECTION,), in_shape))
        self.assertIn(("one-form", "limit.starting-height"), {(p.check, p.row) for p in validate(late)})
        start = plus(without(self.s, "notstated.starting-height"), shape, height((Stage.MATCH_START,), in_shape))
        self.assertNotIn("one-form", {p.check for p in validate(start)})  # control: the starting stage
        build = plus(self.s, shape, height((Stage.INSPECTION,), ()))
        self.assertNotIn("one-form", {p.check for p in validate(build)})  # control: any configuration

    def test_the_robot_role_is_its_kind(self):
        """Catches the whole-robot role written on a row: the Thing of kind ROBOT plays it, so it is never listed
        (two ways to say one fact). Control: the robot plays it without listing it."""
        with self.assertRaises(FieldError):
            part(self.s, "thing.x", roles=(PartRole.ROBOT,))
        self.assertTrue(plays(self.s.get("thing.robot"), PartRole.ROBOT))
        with self.assertRaises(FieldError):
            Thing(id="thing.wall", label="wall", sources=(self.s.get("src.x102"),), kind=ThingKind.FIXED_STRUCTURE,
                  belongs=Belonging.SHARED, copies=Count(1), part_of=(), roles=(PartRole.BUMPERS,))


if __name__ == "__main__":
    unittest.main()
