"""The coverage report: which numbered rules and other sources a season has entered (`todo`)."""

import unittest

from game_model import *
from game_model.coverage import report, rule_numbers_in, unfinished

from .helpers import example, plus, swap


class CoverageReport(unittest.TestCase):
    def test_statuses(self):
        """Catches a regression where statuses no longer holds."""
        s = example()
        status = {r.key: r.status for r in report(s)}
        self.assertEqual(status["X105"], "GAP")
        self.assertEqual(status["X110"], "ENTERED")  # control
        out = swap(s, "src.x105", coverage=Coverage.OUT_NOT_A_RULE)
        out = Season([r for r in out if r.id != "gap.perch-height-points"])
        self.assertEqual({r.key: r.status for r in report(out)}["X105"], "OUTSIDE")

    def test_rule_cited_only_by_a_helper_row_is_not_entered(self):
        """Catches a regression where rule cited only by a helper row is not entered no longer holds."""
        s = example()
        x = s.get("src.x110")
        later = Source(id="src.x198", label="rule X198", key="X198", kind=x.kind, document=x.document, page=1,
                       quote="Loaders may not touch the hatch.", coverage=Coverage.COVERED)
        hatch = Thing(id="thing.hatch", label="hatch", sources=(later,), kind=ThingKind.FIXED_STRUCTURE,
                      belongs=Belonging.SHARED, copies=Count(1), part_of=())
        held = Penalty(id="pen.held-x198", label="held", sources=(later,), points_to_opponent=Points(0),
                       effect=PenaltyEffect.MATCH_HELD)  # a penalty kind only names a cost
        statuses = report(plus(s, later, hatch, held))
        self.assertEqual({r.key: r.status for r in statuses}["X198"], "NAMED_ONLY")
        self.assertIn("X198", [r.key for r in unfinished(statuses)])
        self.assertEqual({r.key: r.status for r in statuses}["X110"], "ENTERED")  # control: a Limit cites it
        sized = Source(id="src.x197", label="rule X197", key="X197", kind=x.kind, document=x.document, page=1,
                       quote="Bumpers must sit in the band 2-5 in. above the floor.", coverage=Coverage.COVERED)
        band = Dimension(id="dim.x197", label="band", sources=(sized,), of=s.get("thing.bumpers"),
                         measure=Measure.HEIGHT, reference=Blank.NOT_APPLICABLE,
                         value=Band(nominal=Blank.NOT_STATED, least=Blank.NOT_STATED, most=Length(3, "in"),
                                    exactness=Exactness.EXACT))
        box = Source(id="src.x110-box", label="X110 box", key="X110 (box)", kind=SourceKind.NOTE, document=x.document,
                     page=1, quote="The battery's cable counts as battery.", coverage=Coverage.COVERED)
        cited = Thing(id="thing.cable", label="cable", sources=(box,), kind=ThingKind.ROBOT_PART,
                      belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(s.get("thing.battery"),))
        more = {r.key: r for r in report(plus(s, sized, band, box, cited))}
        self.assertEqual(more["X197"].status, "NAMED_ONLY")  # a size alone: its demand is not written
        self.assertFalse(more["X110 (box)"].numbered)  # a note is never counted as a numbered rule

    def test_numbered_rules_are_counted_apart(self):
        """Catches a regression where numbered rules are counted apart no longer holds."""
        from game_model.cli import run
        out = run(["todo", "example"])
        self.assertIn("Numbered rules: ENTERED 21, GAP 1", out)
        self.assertIn("Other sources (sections, tables, figures, glossary, notes): ENTERED 1", out)

    def test_manual_rules_without_source(self):
        """Catches a regression where manual rules without source no longer holds."""
        text = ("<!-- page 1 -->\n\nIntro\n\n**X101 First rule.** Words.\n\n**X999 \\*A rule nobody entered.** Words."
                "\n\nnot **X998** at a paragraph start\n\nX997 plain, not bold\n")
        self.assertEqual(rule_numbers_in(text), ["X101", "X999"])
        missing = [r.key for r in unfinished(report(example(), text))]
        self.assertEqual(missing, ["X999"])


if __name__ == "__main__":
    unittest.main()
