"""Breaks inside table cells (<br> between printed entries, a space at a wrap) and page markers inside a
table continued over pages, on a generated two-page PDF (cells_sample.py). Each rule has a control.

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

from manualpdf import audit, cli, tablecheck  # noqa: E402
from manualpdf.mdparse import cell_text_from_record, markers_in_table, parse, parse_table  # noqa: E402
from pdfmaker import width  # noqa: E402
from cells_sample import COLS, EXPECTED_ENTRIES, EXPECTED_NOTES, PAD, WIDE, cells_pdf  # noqa: E402

TMP = PDF = OUT = MD = RECORD = None


def setUpModule():
    global TMP, PDF, OUT, MD, RECORD
    TMP = tempfile.mkdtemp(prefix="manualpdf-cells-")
    PDF = os.path.join(TMP, "cells.pdf")
    with open(PDF, "wb") as fh:
        fh.write(cells_pdf())
    OUT = os.path.join(TMP, "out")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        assert cli.run_conversion(PDF, OUT) == 0
    with open(os.path.join(OUT, "manual.md"), encoding="utf-8") as fh:
        MD = fh.read()
    with open(os.path.join(OUT, "conversion.json"), encoding="utf-8") as fh:
        RECORD = json.load(fh)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def breaks(table, row, col):
    return [(b["kind"], b["br"]) for b in RECORD["tables"][table]["cell_breaks"] if (b["row"], b["col"]) == (row, col)]


def audit_of(md_text):
    out = os.path.join(TMP, f"copy{len(os.listdir(TMP))}")
    shutil.copytree(OUT, out)
    with open(os.path.join(out, "manual.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(md_text)
    with contextlib.redirect_stdout(io.StringIO()):
        return audit.run(out, PDF, render=False)


class Premises(unittest.TestCase):
    """The fixture's geometry is what the cases say it is."""

    def test_widths(self):
        """Catches a regression where widths no longer holds."""
        sp, ok = width(" "), width("Ok")
        self.assertGreater(width("3:15") + sp + width("2:50"), width("2:50"))       # own lines: no room
        self.assertLessEqual(width("3:15") + sp + width("2:50"), width("4:40 (first half)"))   # column: room
        relay_x0, relay_x1 = COLS[2] + PAD, COLS[3]
        self.assertGreater(relay_x0 + width("Allowed (10A fuse") + sp + width("only)"), relay_x1)   # wrap
        widest = relay_x0 + max(width("Allowed (10A fuse"), width("(sensor-mounted)"))
        need = relay_x0 + ok + sp + width("(sensor-mounted)")
        self.assertTrue(widest < need <= relay_x1)                                                 # undecided
        self.assertGreater(ok / 2 + sp + width("(several)"), width(WIDE) / 2)    # centred: right end fails
        self.assertLessEqual(ok + sp + width("(several)"), width(WIDE))           # centred: width fits


class CellBreaks(unittest.TestCase):
    def test_entries_table(self):
        """Catches a regression where entries table no longer holds."""
        self.assertIn(EXPECTED_ENTRIES, MD)

    def test_two_paragraphs_are_two_entries(self):
        """Catches a regression where two paragraphs are two entries no longer holds."""
        self.assertEqual(breaks(0, 1, 0), [("paragraph", True)])

    def test_typed_line_break(self):
        """Catches a regression where typed line break no longer holds."""
        self.assertEqual(breaks(0, 1, 1), [("line", True)])

    def test_control_wrap_reads_as_space(self):
        """Control: catches a check that fails to detect wrap reads as space."""
        self.assertEqual(breaks(0, 1, 2), [])

    def test_undecided_is_joined_and_recorded(self):
        """Catches a regression where undecided is joined and recorded no longer holds."""
        self.assertEqual(breaks(0, 2, 2), [("undecided", False)])

    def test_centred_lines_use_widths(self):
        """Catches a regression where centred lines use widths no longer holds."""
        self.assertEqual(breaks(0, 1, 3), [("line", True)])

    def test_control_right_aligned_lines_do_not(self):
        """Control: catches a check that fails to detect right aligned lines do not."""
        self.assertEqual(breaks(0, 1, 4), [("undecided", False)])

    def test_page_break_inside_a_cell(self):
        """Notes: one paragraph continued over the page (a space); Parts: two entries (<br>)."""
        self.assertIn(EXPECTED_NOTES, MD)
        self.assertEqual(breaks(1, 1, 1), [("one paragraph", False)])
        self.assertEqual(breaks(1, 1, 2), [("paragraph", True)])
        self.assertEqual(RECORD["tables"][1]["pages"], [1, 2])
        self.assertEqual(len(RECORD["tables"][1]["split_rows_joined"]), 1)

    def test_br_reads_as_space(self):
        """Catches a regression where br reads as space no longer holds."""
        self.assertEqual(cell_text_from_record("Alpha Motor<br>Beta Motor"), "Alpha Motor Beta Motor")
        self.assertEqual(parse_table("<table>\n<tr><td>a<br>b</td></tr>\n</table>")[0][0]["text"], "a b")
        self.assertTrue(RECORD["audit"]["mechanical_checks_passed"], RECORD["audit"])


class MarkersInTables(unittest.TestCase):
    def test_marker_before_the_first_row_of_its_page(self):
        """Catches a regression where marker before the first row of its page no longer holds."""
        grid = RECORD["tables"][1]["grid"]
        self.assertEqual(markers_in_table(grid, 1), [(2, 2)])
        doc = parse(MD)
        self.assertEqual(doc.markers, [1, 2])
        self.assertEqual(doc.table_markers, [[], [(2, 2)]])
        self.assertNotIn("<!-- page", doc.tables[1][1])

    def test_pages_without_a_row_start_follow(self):
        """Catches a regression where pages without a row start follow no longer holds."""
        grid = [[{"pages": [4]}], [{"pages": [4, 5, 6]}], [{"pages": [7]}]]
        self.assertEqual(markers_in_table(grid, 4), [(5, 2), (6, 2), (7, 2)])
        self.assertEqual(markers_in_table(grid[:2], 4), [])

    def test_control_marker_before_the_table_fails(self):
        """The earlier layout (every marker of the table's pages before the table) is refused: the first
        row would read as printed on page 2."""
        moved = MD.replace("<!-- page 2 -->\n", "").replace("Table 3-2 Notes", "Table 3-2 Notes\n\n<!-- page 2 -->")
        fails = audit_of(moved).checks["tables"]
        self.assertIn("t2 row 1: begins on page 1 but is written in the section of page 2", fails)

    def test_control_marker_on_the_wrong_row_fails(self):
        """Control: catches a check that fails to detect marker on the wrong row fails."""
        moved = MD.replace("<!-- page 2 -->\n<tr><td>Echo", "<tr><td>Echo").replace(
            "<tr><td>Delta", "<!-- page 2 -->\n<tr><td>Delta")
        fails = audit_of(moved).checks["tables"]
        self.assertTrue(any("must stand before the first row" in f for f in fails), fails)

    def test_control_marker_not_between_rows_fails(self):
        """Control: catches a check that fails to detect marker not between rows fails."""
        moved = MD.replace("<!-- page 2 -->\n<tr><td>Echo", "<tr><td>Echo").replace(
            "PN-300</td></tr>\n</table>", "PN-300</td></tr>\n<!-- page 2 -->\n</table>")
        report = audit_of(moved)
        self.assertTrue(any("between two rows" in f for f in report.checks["format"]), report.checks["format"])

    def test_unchanged_copy_passes(self):
        """Catches a regression where unchanged copy passes no longer holds."""
        report = audit_of(MD)
        self.assertTrue(report.ok(mechanical_only=True), audit.summary(report))
        self.assertEqual(tablecheck.check_page_markers(RECORD["tables"][1], 1, [(2, 2)]), [])


if __name__ == "__main__":
    unittest.main()
