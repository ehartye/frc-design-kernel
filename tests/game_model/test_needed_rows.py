"""The needed facts the answers families read beyond part roles: the manual and its edition, the field's size,
each piece's size and total, where robots start, and a term on each achievement an award pays. Each is shown
reported by `check` on an invented season that leaves it out, with the example as the control."""

import unittest
from fractions import Fraction

from game_model import *
from game_model.validate import validate

from .helpers import example, plus, swap


def needed(season):
    return [p for p in validate(season) if p.check == "needed"]


def without(season, *ids):
    """The season less these rows (rows pointing at them must be gone too, or listed)."""
    return Season([r for r in season if r.id not in ids])


def field_size(s, measure, nominal=Length(16)):
    return Dimension(id=f"dim.field-{measure.name.lower()}-x", label="field size", sources=(s.get("src.x102"),),
                     of=s.get("thing.field"), measure=measure, reference=Blank.NOT_APPLICABLE,
                     value=Band(nominal=nominal, least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                exactness=Exactness.NOMINAL))


class RowNeeds(unittest.TestCase):
    def setUp(self):
        self.s = example()

    def test_control_example_states_every_needed_fact(self):
        """Catches an example that does not itself pass the needed check (every test below starts from it)."""
        self.assertEqual(needed(self.s), [])

    def test_field_size_is_needed(self):
        """Catches a season with no field depth or width: the field family would answer nothing for the field's
        size. Control: the example states both; a size whose band is NOT_STATED is the explicit 'not stated'."""
        for ident, words in (("dim.field-depth", "field's depth"), ("dim.field-width", "field's width")):
            found = needed(without(self.s, ident))
            self.assertTrue(any(words in p.message for p in found), (ident, found))
        depth = self.s.get("dim.field-depth")
        blank = swap(self.s, depth.id, value=Band(nominal=Blank.NOT_STATED, least=Blank.NOT_STATED,
                                                   most=Blank.NOT_STATED, exactness=Exactness.NOMINAL))
        self.assertEqual(needed(blank), [])

    def test_field_length_measure_does_not_count_as_depth(self):
        """Catches a field size written with LENGTH being taken for the depth (one form: DEPTH)."""
        s = plus(without(self.s, "dim.field-depth"), field_size(self.s, Measure.LENGTH))
        self.assertTrue(any("field's depth" in p.message for p in needed(s)))
        s = plus(without(self.s, "dim.field-depth"), field_size(self.s, Measure.DEPTH))
        self.assertEqual(needed(s), [])  # control

    def test_piece_size_is_needed(self):
        """Catches a kind of piece with no stated size: the supply family would answer nothing for it. Control: a
        size of a part of the piece (a FEATURE part_of it) states it too."""
        found = needed(without(self.s, "dim.crate-side"))
        self.assertTrue(any("piece.crate" in p.message and "size" in p.message for p in found), found)
        crate = self.s.get("piece.crate")
        face = Thing(id="thing.crate-face", label="crate face", sources=(self.s.get("src.x103"),),
                     kind=ThingKind.FEATURE, belongs=Belonging.SHARED, copies=Blank.NOT_APPLICABLE, part_of=(crate,),
                     term=Blank.NOT_STATED)
        side = replace(self.s.get("dim.crate-side"), id="dim.crate-face", of=face)
        self.assertEqual(needed(plus(without(self.s, "dim.crate-side"), face, side)), [])

    def test_piece_total_is_needed(self):
        """Catches a kind of piece with no total (a Supply drawn from nothing): how many exist would be missing.
        Control: the example's total."""
        shares = ("supply.preload", "supply.dock")
        found = needed(without(self.s, "supply.crates", *shares))
        self.assertTrue(any("piece.crate" in p.message and "total" in p.message for p in found), found)
        self.assertEqual(needed(without(self.s, *shares)), [])

    def test_starting_rule_is_needed(self):
        """Catches a season with no rule placing a robot at the start of the match. Control: the example's."""
        found = needed(without(self.s, "req.start-position"))
        self.assertTrue(any("where a robot starts" in p.message for p in found), found)

    def test_manual_and_edition_are_needed(self):
        """Catches a season with no MANUAL document, or a manual whose edition (version) is empty. Control: a
        version that says the manual prints none ('not printed') is an answer."""
        found = needed(swap(self.s, "doc.book", kind=DocKind.TEAM_UPDATE))
        self.assertTrue(any("a manual" in p.message for p in found), found)
        found = needed(swap(self.s, "doc.book", version=""))
        self.assertTrue(any("doc.book" in p.message and "edition" in p.message for p in found), found)
        self.assertEqual(needed(swap(self.s, "doc.book", version="not printed")), [])

    def test_paid_achievements_need_a_term(self):
        """Catches an achievement an award pays left without a term: logs written for comparison name achievements
        by term, so a paid one needs it (or Blank.NOT_STATED). Control: a state no award pays and no answer names
        (the pin) needs none."""
        found = needed(swap(self.s, "ach.crate-in-bin", term=Blank.NOT_ENTERED))
        self.assertTrue(any(p.row == "Achievement.term" and "ach.crate-in-bin" in p.message for p in found), found)
        self.assertEqual(needed(swap(self.s, "ach.crate-in-bin", term=Blank.NOT_STATED)), [])
        self.assertEqual(needed(swap(self.s, "ach.pin", term=Blank.NOT_ENTERED)), [])


def missing_entries(doc, path=""):
    """Every "missing" entry in an answers document, outside traces, with where it is."""
    if isinstance(doc, dict):
        found = [(path, doc["missing"])] if "missing" in doc else []
        return found + [m for k, v in doc.items() if k != "trace" for m in missing_entries(v, f"{path}.{k}")]
    if isinstance(doc, list):
        return [m for i, v in enumerate(doc) for m in missing_entries(v, f"{path}[{i}]")]
    return []


class AnswersNamed(unittest.TestCase):
    def test_a_clean_season_answers_nothing_missing(self):
        """Catches an answers document that says "missing" for a season `check` passes: every row the answers
        name carries a term (printed, or Blank.NOT_STATED), and every needed fact is stated or NotStated. Control:
        a row the answers name only inside another answer (the threshold an alternative waits on), left without a
        term, is reported by `check` and shows as missing."""
        from game_model.answers import answers
        s = example()
        self.assertEqual(needed(s), [])
        self.assertEqual(missing_entries(answers(s)), [])
        bare = swap(s, "ach.early-start", term=Blank.NOT_ENTERED)
        found = needed(bare)
        self.assertTrue(any("ach.early-start" in p.message and "term" in p.message for p in found), found)
        self.assertTrue(missing_entries(answers(bare)))
        self.assertEqual(needed(swap(s, "ach.early-start", term=Blank.NOT_STATED)), [])

    def test_rows_the_answers_never_name_need_no_term(self):
        """Catches the term need reaching rows no answer names (a wire, a state only a rule uses): a season author
        is asked only for what the answers show. Control: the bin, which the answers name, is reported."""
        self.assertEqual(needed(swap(example(), "thing.wire", term=Blank.NOT_ENTERED)), [])
        self.assertEqual(needed(swap(example(), "ach.pin", term=Blank.NOT_ENTERED)), [])
        self.assertTrue(needed(swap(example(), "thing.bin", term=Blank.NOT_ENTERED)))


class Listed(unittest.TestCase):
    def test_explain_lists_the_row_needs(self):
        """Catches a needed fact `check` asks for that `explain Need` does not show the season's author."""
        from game_model.cli import run
        text = run(["explain", "Need"])
        for words in ("field's depth", "field's width", "where a robot starts", "Achievement.term"):
            self.assertIn(words, text)
        self.assertNotIn("field's height", text)  # control: only what is needed


if __name__ == "__main__":
    unittest.main()
