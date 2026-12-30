"""Paragraph boundaries at page breaks, on a generated four-page PDF (breaks_sample.py): one paragraph
continued over a page break is joined; the controls (a last line with room for the next word, a sentence
ending on a full last line) stay apart; two list items in one element are split.

Run: python -m unittest discover -s skills/season-rules-breakdown/tests
"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

from breaks_sample import breaks_pdf  # noqa: E402
from manualpdf import cli  # noqa: E402

TMP = OUT = MD = RECORD = LINES = None


def setUpModule():
    global TMP, OUT, MD, RECORD, LINES
    TMP = tempfile.mkdtemp(prefix="manualpdf-breaks-")
    pdf, LINES = breaks_pdf()
    path = os.path.join(TMP, "breaks.pdf")
    with open(path, "wb") as fh:
        fh.write(pdf)
    OUT = os.path.join(TMP, "out")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        assert cli.run_conversion(path, OUT) == 0
    with open(os.path.join(OUT, "manual.md"), encoding="utf-8") as fh:
        MD = fh.read()
    with open(os.path.join(OUT, "conversion.json"), encoding="utf-8") as fh:
        RECORD = json.load(fh)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def read_back(md):
    """The documented reading of a continued paragraph: drop a page marker line that has text directly
    above and below it, joining the parts with one space (none after a hyphen)."""
    def join(m):
        return m.group(1) + ("" if m.group(1).endswith("-") else " ")
    return re.sub(r"(?m)^([^\n<>]*\S)\n<!-- page \d+ -->\n(?=\S)", join, md)


def decision(page):
    return [r for r in RECORD["paragraph_breaks"] if r["page"] == page and r["where"] == "page break"]


class ContinuedParagraph(unittest.TestCase):
    def test_joined_with_marker_line_between_parts(self):
        """Catches a regression where joined with marker line between parts no longer holds."""
        a, cut = LINES["a"], LINES["cut_a"]
        self.assertIn(a[cut - 1].strip() + "\n<!-- page 2 -->\n" + a[cut].strip(), MD)
        (rec,) = decision(2)
        self.assertEqual((rec["joined"], rec["evidence"], rec["one_element"]), (True, "for", False))

    def test_reads_back_as_one_paragraph(self):
        """Catches a regression where reads back as one paragraph no longer holds."""
        paragraph = "".join(LINES["a"]).strip()
        self.assertIn("\n" + paragraph + "\n", read_back(MD))

    def test_control_room_on_last_line(self):
        """Control: catches a check that fails to detect room on last line."""
        self.assertIn(LINES["c"][-1].strip() + "\n\n<!-- page 3 -->\n\nand this paragraph", MD)
        (rec,) = decision(3)
        self.assertEqual((rec["joined"], rec["evidence"]), (False, "against"))
        self.assertIn("would have fitted", rec["reason"])

    def test_control_sentence_end_on_full_line(self):
        """Control: catches a check that fails to detect sentence end on full line."""
        self.assertIn(LINES["e"][-1].strip() + "\n\n<!-- page 4 -->\n\nInterconnecting", MD)
        (rec,) = decision(4)
        self.assertEqual((rec["joined"], rec["evidence"]), (False, "undecided"))
        self.assertIn("sentence ends", rec["reason"])

    def test_two_items_in_one_element_are_split(self):
        """Catches a regression where two items in one element are split no longer holds."""
        self.assertIn("A. the first item of the list\n\nB. the second item of the list", MD)
        split = [r for r in RECORD["paragraph_breaks"] if r["where"] == "same page"]
        self.assertEqual([(r["one_element"], r["joined"]) for r in split], [(True, False)])

    def test_audit_counts_each_part_on_its_page(self):
        """Catches a regression where audit counts each part on its page no longer holds."""
        report = RECORD["audit"]
        self.assertTrue(report["mechanical_checks_passed"], report)
        self.assertEqual(re.findall(r"(?m)^<!-- page (\d+) -->$", MD), ["1", "2", "3", "4"])


if __name__ == "__main__":
    unittest.main()
