"""Raised and lowered text, header cells as printed, overline accents and inline math, on a generated
one-page PDF (marks_sample.py). Each rule has a control that it must leave alone.

Run: python -m unittest discover -s skills/season-rules-breakdown/tests
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

from manualpdf import audit, cli  # noqa: E402
from manualpdf.mdparse import inline_tag_problem, unescape_md  # noqa: E402
from manualpdf.source import OVERLINE, Source  # noqa: E402
from marks_sample import EXPECTED, marks_pdf  # noqa: E402

TMP = PDF = OUT = MD = RECORD = None


def setUpModule():
    global TMP, PDF, OUT, MD, RECORD
    TMP = tempfile.mkdtemp(prefix="manualpdf-marks-")
    PDF = os.path.join(TMP, "marks.pdf")
    with open(PDF, "wb") as fh:
        fh.write(marks_pdf())
    OUT = os.path.join(TMP, "out")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        assert cli.run_conversion(PDF, OUT) == 0
    with open(os.path.join(OUT, "manual.md"), encoding="utf-8") as fh:
        MD = fh.read()
    with open(os.path.join(OUT, "conversion.json"), encoding="utf-8") as fh:
        RECORD = json.load(fh)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class RaisedAndLowered(unittest.TestCase):
    def test_superscripts_and_subscript(self):
        """Catches a regression where superscripts and subscript no longer holds."""
        self.assertIn("\n" + EXPECTED["sup"] + "\n", MD)

    def test_control_small_on_baseline_and_full_size_raised(self):
        """Control: catches a check that fails to detect small on baseline and full size raised."""
        self.assertIn("\n" + EXPECTED["control"] + "\n", MD)

    def test_in_a_table_cell(self):
        """Catches a regression where in a table cell no longer holds."""
        self.assertIn("<td>4 mm<sup>2</sup></td>", MD)

    def test_audit_reads_tags_as_markup(self):
        """Catches a regression where audit reads tags as markup no longer holds."""
        self.assertTrue(RECORD["audit"]["mechanical_checks_passed"], RECORD["audit"])
        self.assertEqual(unescape_md("4 mm<sup>2</sup> and \\<sup>"), "4 mm2 and <sup>")

    def test_control_malformed_tags_fail_the_audit(self):
        """Control: catches a check that fails to detect malformed tags fail the audit."""
        self.assertIsNone(inline_tag_problem(EXPECTED["sup"]))
        self.assertIsNotNone(inline_tag_problem("4 mm<sup>2"))
        self.assertIsNotNone(inline_tag_problem("4 mm<sup></sup>"))
        broken = os.path.join(TMP, "broken")
        shutil.copytree(OUT, broken)
        path = os.path.join(broken, "manual.md")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(MD.replace("mm<sup>2</sup> or", "mm<sup>2 or", 1))
        with contextlib.redirect_stdout(io.StringIO()):
            report = audit.run(broken, PDF, render=False)
        self.assertTrue(any("<sup>" in f for f in report.checks["format"]), report.checks["format"])
        self.assertFalse(report.ok(mechanical_only=True))


class HeaderCells(unittest.TestCase):
    def test_header_band_and_weight_not_tags(self):
        """AUTO/TELEOP (tagged TD, printed bold in the header band) are th; BEACON (tagged TH, regular) is td;
        PARK (tagged TD, bold row label) is th."""
        self.assertIn(EXPECTED["table"], MD)
        grid = RECORD["tables"][0]["grid"]
        self.assertEqual([[c["th"] for c in row] for row in grid],
                         [[True, True], [True, True], [False, False, False], [True, False, False]])

    def test_header_fill(self):
        """Regular-weight text on the first row's fill is a header (the first row, a full-width break row);
        a cell with another fill (End) and plain cells are data cells."""
        self.assertIn(EXPECTED["fills"], MD)

    def test_control_banding_fill(self):
        """A light fill under the first row with dark, regular text (row banding) is not a header fill;
        Word's TH tags on that row do not count either."""
        self.assertIn(EXPECTED["bands"], MD)


class DarkHeaderFill(unittest.TestCase):
    """A dark first-row fill is a header fill even when the PDF gives its text a dark ink colour (it
    renders reversed out); a light fill under dark text stays banding (the control)."""

    @staticmethod
    def first_row(fill, ink):
        from types import SimpleNamespace as NS
        glyph = NS(color=ink)
        cell = NS(continuation=False, ink=lambda: [glyph])
        return [NS(cells=[cell])], {id(cell): fill}

    def test_dark_fill_with_dark_ink(self):
        """Catches a regression where dark fill with dark ink no longer holds."""
        from manualpdf.tables import _header_fill
        rows, fills = self.first_row((0.0, 0.502, 0.663), (0.0,))
        self.assertEqual(_header_fill(rows, fills), (0.0, 0.502, 0.663))

    def test_control_light_fill_with_dark_ink(self):
        """Control: catches a check that fails to detect light fill with dark ink."""
        from manualpdf.tables import _header_fill
        rows, fills = self.first_row((0.85, 0.9, 0.95), (0.0,))
        self.assertIsNone(_header_fill(rows, fills))


class Math(unittest.TestCase):
    def test_overline_drawn_as_rule(self):
        """Catches a regression where overline drawn as rule no longer holds."""
        self.assertIn("\n" + EXPECTED["overline"] + "\n", MD)

    def test_control_fraction_bar_is_not_an_overline(self):
        """Control: catches a check that fails to detect fraction bar is not an overline."""
        src = Source(PDF)
        try:
            accents = [g for g in src.page(1).glyphs if g.text == OVERLINE]
        finally:
            src.close()
        self.assertEqual(len(accents), 1)
        (eq,) = [f for f in RECORD["figures"] if f["kind"] == "equation"]
        self.assertNotIn(OVERLINE, eq["label_glyphs"])
        self.assertEqual(sorted(eq["label_glyphs"]), ["1", "x"])

    def test_inline_math_stays_text(self):
        """Catches a regression where inline math stays text no longer holds."""
        self.assertIn("\n" + EXPECTED["inline"] + "\n", MD)
        self.assertEqual(len(RECORD["figures"]), 1)   # only the display fraction


if __name__ == "__main__":
    unittest.main()
