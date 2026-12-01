"""The model additions of this version: each new field and row is checked when written, survives JSON, and is
explained by the tool."""

import unittest
from datetime import date

from game_model import *
from game_model.cli import run
from game_model.needed import FIELD_NEEDS, NEEDS
from game_model.serial import season_from_json, season_to_json
from game_model.typecheck import FieldError

from .helpers import example, plus, swap

DIGEST = "0" * 63 + "a"


class NewFields(unittest.TestCase):
    def setUp(self):
        self.s = example()

    def test_document_digest_is_sha256(self):
        """Catches a digest that is not a SHA-256 (64 lowercase hex digits), which no reader could compare.
        Control: a well-formed digest and Blank.NOT_STATED."""
        doc = self.s.of_type(Document)[0]
        for bad in ("abc", DIGEST.upper(), DIGEST + "0", " " * 64):
            with self.assertRaises(FieldError, msg=bad):
                swap(self.s, doc.id, sha256=bad)
        self.assertEqual(swap(self.s, doc.id, sha256=DIGEST).get(doc.id).sha256, DIGEST)
        swap(self.s, doc.id, sha256=Blank.NOT_STATED, location=Blank.NOT_STATED)

    def test_document_location_is_one_address(self):
        """Catches a location that is empty or holds spaces or lines (two places, or words instead of an address).
        Control: an address."""
        doc = self.s.of_type(Document)[0]
        for bad in ("", "see the web site", "a\nb"):
            with self.assertRaises(FieldError, msg=bad):
                swap(self.s, doc.id, location=bad)
        swap(self.s, doc.id, location="https://example.org/rule-book.pdf")

    def test_credit_event_only_for_credit_periods(self):
        """Catches a crediting event on a threshold or result, which has no credit periods to credit to. Control:
        Blank.NOT_APPLICABLE there, and a word on an award with periods."""
        with self.assertRaises(FieldError):
            swap(self.s, "award.full-bin", credit_event=CreditEvent.CHECKED)
        swap(self.s, "award.full-bin", credit_event=Blank.NOT_APPLICABLE)
        self.assertIs(swap(self.s, "award.bin-main", credit_event=CreditEvent.ENTERED).get("award.bin-main")
                      .credit_event, CreditEvent.ENTERED)

    def test_each_copy_cap_counts_items(self):
        """Catches a per-copy ceiling on points or on a per-item award: it is a count of occurrences in each copy.
        Control: a count ceiling per copy of a thing with copies."""
        s = self.s
        args = dict(id="cap.slot", label="one per slot", sources=(s.get("src.x145"),), over=(s.get("award.chain"),),
                    per=CapScope.EACH_ALLIANCE)
        with self.assertRaises(FieldError):
            Cap(**args, most=Points(4), each_copy_of=s.get("thing.rack-slot"))
        cap = Cap(**args, most=Count(1), each_copy_of=s.get("thing.rack-slot"))
        self.assertEqual(cap.each_copy_of.id, "thing.rack-slot")
        self.assertIs(Cap(**args, most=Count(1)).each_copy_of, Blank.NOT_APPLICABLE)  # the default

    def test_not_stated_form(self):
        """Catches a NotStated row whose selector is half written (a measure with no stage) or that gives no
        reason. Control: a role alone, and a measure of a role at a stage, each with a reason."""
        x = self.s.get("src.x110")
        with self.assertRaises(FieldError):
            NotStated(id="notstated.a", label="a", role=PartRole.BATTERY, measure=Measure.MASS,
                      stage=Blank.NOT_APPLICABLE, reason="none")
        with self.assertRaises(FieldError):
            NotStated(id="notstated.b", label="b", role=PartRole.BATTERY, measure=Blank.NOT_APPLICABLE,
                      stage=Blank.NOT_APPLICABLE, reason=" ")
        NotStated(id="notstated.c", label="c", role=PartRole.BATTERY, measure=Blank.NOT_APPLICABLE,
                  stage=Blank.NOT_APPLICABLE, reason="the rule book names no battery")
        NotStated(id="notstated.d", label="d", role=PartRole.BATTERY, measure=Measure.MASS, stage=Stage.INSPECTION,
                  reason="no mass is given", sources=(x,))

    def test_new_fields_survive_json(self):
        """Catches a new field that JSON drops or cannot read back: roles, terms, the document's location and
        digest, the cutoff, the crediting event, the per-copy ceiling and NotStated rows."""
        s = example()
        back = season_from_json(season_to_json(s))
        for row in s:
            self.assertEqual(back.get(row.id), row, row.id)
        self.assertTrue(back.of_type(NotStated))
        self.assertEqual(back.get("thing.bumpers").roles, (PartRole.BUMPERS,))
        self.assertIsInstance(back.of_type(Game)[0].evidence_cutoff, date)
        changed = swap(s, "thing.bumpers", roles=()).get("thing.bumpers")
        self.assertNotEqual(changed, s.get("thing.bumpers"))  # control: the comparison sees a field

    def test_new_defaults_keep_old_rows_loading(self):
        """Catches a new field without a blank default, which would stop every season written before it from
        loading. Control: a row written without the new fields gets Blank.NOT_ENTERED (or none) in each."""
        x = self.s.get("src.x110")
        doc = Document(id="doc.old", label="old", kind=DocKind.MANUAL, version="1", issued=Blank.NOT_STATED)
        self.assertEqual((doc.location, doc.sha256), (Blank.NOT_ENTERED, Blank.NOT_ENTERED))
        thing = Thing(id="thing.old", label="old", sources=(x,), kind=ThingKind.FIXED_STRUCTURE,
                      belongs=Belonging.SHARED, copies=Count(1), part_of=())
        self.assertEqual((thing.roles, thing.term), ((), Blank.NOT_ENTERED))


class Explained(unittest.TestCase):
    def test_explain_lists_what_the_answers_need(self):
        """Catches a needed-facts list the tool does not show: `explain Need` prints every selector and every
        needed field, so a season's author can see what `check` will ask for."""
        text = run(["explain", "Need"])
        for n in NEEDS:
            self.assertIn(n.what, text)
        for row_type, field_name, *_ in FIELD_NEEDS:
            self.assertIn(f"{row_type.__name__}.{field_name}", text)
        self.assertIn("No type", run(["explain", "Needs"]))  # control: an unknown name is still refused

    def test_explain_new_words_and_rows(self):
        """Catches a new word list or row type the tool cannot explain."""
        for name, word in (("PartRole", "BUMPERS"), ("CreditEvent", "SENSED"), ("NotStated", "reason"),
                           ("Cap.each_copy_of", "copy"), ("Happened.copy", "copy"), ("Thing.roles", "PartRole"),
                           ("Release.recut_from", "re-cut")):
            self.assertIn(word, run(["explain", name]), name)
        self.assertIn("No type", run(["explain", "PartRoles"]))  # control


if __name__ == "__main__":
    unittest.main()
