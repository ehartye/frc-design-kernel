"""Unit tests for page-shell-only layout conversion and stitched multi-section footer numbering.

Every check includes a negative control showing invalid input is still refused.
"""
import os
import sys
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

from manualpdf import furniture, layoutsplit, pagelayout, structure  # noqa: E402
from manualpdf.structure import Node  # noqa: E402


def _node(kind, parent=None):
    n = Node(kind, kind, 1)
    n.parent = parent
    if parent is not None:
        parent.kids.append(n)
    return n


class PageShellDetection(unittest.TestCase):
    def test_shell_only_tree_detected_and_semantic_tree_rejected(self):
        """Catches false routing of semantic Word-tagged PDFs onto layout mode or missing shell-only PDFs."""
        root = _node("StructTreeRoot")
        doc = _node("Document", root)
        _node("Part", doc)
        _node("Sect", doc)
        self.assertTrue(structure.is_page_shell_only(root))
        # control: adding a single semantic block tag keeps the PDF on the tag-tree path
        _node("P", doc)
        self.assertFalse(structure.is_page_shell_only(root))


class StitchedFooterNumbers(unittest.TestCase):
    def test_printed_number_recognizes_page_slash_total(self):
        """Catches missed footer numbers written in 'page X / Y' format."""
        self.assertEqual(furniture.printed_number([(750, "page 3 / 14", [])]), ("3 / 14", 3))
        # control: unrelated text still returns no page number
        self.assertEqual(furniture.printed_number([(750, "All rights reserved.", [])]), (None, None))

    def test_stitched_sections_with_totals_pass_and_bad_totals_fail(self):
        """Catches false failures on stitched multi-section manuals while refusing wrong totals or skips."""
        pages = [
            {"page": 1, "printed_number": "1 / 3", "printed_value": 1},
            {"page": 2, "printed_number": "2 / 3", "printed_value": 2},
            {"page": 3, "printed_number": "3 / 3", "printed_value": 3},
            {"page": 4, "printed_number": "1 / 2", "printed_value": 1},
            {"page": 5, "printed_number": "2 / 2", "printed_value": 2},
        ]
        notes, fails = furniture.check_numbers(pages, 5)
        self.assertEqual(fails, [])
        self.assertEqual(len(notes), 2)
        self.assertTrue(any("stitched section" in n for n in notes), notes)
        # control: wrong section total must fail
        bad_total = [dict(p) for p in pages]
        bad_total[2]["printed_number"] = "3 / 4"
        _, fails_total = furniture.check_numbers(bad_total, 5)
        self.assertTrue(fails_total)
        # control: skipped page inside a stitched section must fail
        bad_skip = [dict(p) for p in pages]
        bad_skip[1]["printed_number"], bad_skip[1]["printed_value"] = "3 / 3", 3
        _, fails_skip = furniture.check_numbers(bad_skip, 5)
        self.assertTrue(fails_skip)

    def test_stitched_sections_without_totals_allow_unnumbered_cover(self):
        """Catches false failures on stitched manuals whose footers reset to page 1 without a total."""
        pages = [
            {"page": 1, "printed_number": None, "printed_value": None},
            {"page": 2, "printed_number": "1", "printed_value": 1},
            {"page": 3, "printed_number": "2", "printed_value": 2},
            {"page": 4, "printed_number": "1", "printed_value": 1},
            {"page": 5, "printed_number": "2", "printed_value": 2},
        ]
        notes, fails = furniture.check_numbers(pages, 5)
        self.assertEqual(fails, [])
        self.assertEqual(len(notes), 2)
        # control: a lone stray reset to 1 (length 1) must fail
        stray = [dict(p) for p in pages]
        stray[4]["printed_number"], stray[4]["printed_value"] = "1", 1
        _, fails_stray = furniture.check_numbers(stray, 5)
        self.assertTrue(fails_stray)


class FurnitureAndRulePrefix(unittest.TestCase):
    def test_header_furniture_guard_keeps_rule_and_section_headings(self):
        """Catches repeating section or rule headings in the top margin band being stripped as headers."""
        counts = {"header": {"#.#.# x#": 10, "#.# section": 10, "sample manual": 10},
                  "footer": {"#.#.# x#": 10}}
        self.assertFalse(pagelayout._is_furniture_line("header", "4.2.1 X8", "#.#.# x#", counts, 3, 14.0, 10.0))
        self.assertFalse(pagelayout._is_furniture_line("footer", "4.6.2 X20", "#.#.# x#", counts, 3, 14.0, 10.0))
        self.assertFalse(pagelayout._is_furniture_line("header", "4.2 Safety", "#.# section", counts, 3, 14.0, 10.0))
        # control: genuine repeated running header text is still removed
        self.assertTrue(pagelayout._is_furniture_line("header", "Sample Manual", "sample manual", counts, 3, 9.0, 10.0))

    def test_bold_prefix_len_detects_medium_rule_key_over_light_body(self):
        """Catches missed bold formatting on rule keys set in Medium weight over Light body text."""
        def g(ch, font):
            return SimpleNamespace(text=ch, font=font)

        gs = [g("G", "ABC+Sans-Medium"), g("1", "ABC+Sans-Medium"), g(" ", "ABC+Sans-Light"), g("R", "ABC+Sans-Light")]
        self.assertEqual(pagelayout._bold_prefix_len(gs), 2)
        # control: already-bold keys return 0 (left to textflow)
        bold_gs = [g("G", "ABC+Sans-Bold"), g("1", "ABC+Sans-Bold"), g(" ", "ABC+Sans-Light"), g("R", "ABC+Sans-Light")]
        self.assertEqual(pagelayout._bold_prefix_len(bold_gs), 0)
        # control: uniform light text returns 0
        light_gs = [g("G", "ABC+Sans-Light"), g("1", "ABC+Sans-Light"), g(" ", "ABC+Sans-Light"), g("R", "ABC+Sans-Light")]
        self.assertEqual(pagelayout._bold_prefix_len(light_gs), 0)


class LayoutColumnSplits(unittest.TestCase):
    @staticmethod
    def _glyph(ch, x0, x1, top=10.0, bottom=20.0, size=10.0):
        return SimpleNamespace(text=ch, x0=x0, x1=x1, top=top, bottom=bottom,
                               cx=(x0 + x1) / 2, cy=(top + bottom) / 2, size=size, owner=None)

    @staticmethod
    def _span_cell(row, col, rowspan, colspan, x_edges, y0=0.0, y1=30.0):
        return {
            "row": row, "col": col, "rowspan": rowspan, "colspan": colspan,
            "boxes": {"1": [x_edges[col], y0, x_edges[col + colspan], y1]},
            "pages": [1], "text": "", "glyphs": {}, "figures": [], "_gs": [],
        }

    def test_unruled_banded_row_splits_and_partial_merge_stays_merged(self):
        """Catches unruled alternating rows merging separate columns, and verifies genuine spanning text stays merged."""
        x_edges = [0.0, 100.0, 200.0, 300.0]
        # unruled 3-column row with wide gaps across both interior edges
        row_split = self._span_cell(1, 0, 1, 3, x_edges, 0.0, 25.0)
        # unruled 3-column row where text crosses edge 100.0 but leaves a wide gap at 200.0 (colspan=2 + colspan=1)
        row_partial = self._span_cell(2, 0, 1, 3, x_edges, 30.0, 55.0)
        glyphs = [
            self._glyph("A", 10.0, 20.0, 8.0, 18.0),
            self._glyph("B", 110.0, 120.0, 8.0, 18.0),
            self._glyph("C", 220.0, 230.0, 8.0, 18.0),
            self._glyph("L", 10.0, 95.0, 38.0, 48.0),
            self._glyph("M", 96.0, 140.0, 38.0, 48.0),
            self._glyph("R", 220.0, 235.0, 38.0, 48.0),
        ]
        page = SimpleNamespace(glyphs=glyphs)
        out = layoutsplit.split_unruled_cells([row_split, row_partial], x_edges, page)
        self.assertEqual([(c["row"], c["col"], c["colspan"]) for c in out],
                         [(1, 0, 1), (1, 1, 1), (1, 2, 1), (2, 0, 2), (2, 2, 1)])

    def test_controls_preserve_crossing_one_sided_word_space_and_rowspan_merges(self):
        """Controls: crossing glyphs, one-sided text, narrow word spaces, and multi-row merges are not split wrongly."""
        x_edges = [0.0, 100.0, 200.0]
        crossing = self._span_cell(0, 0, 1, 2, x_edges, 0.0, 25.0)
        one_sided = self._span_cell(1, 0, 1, 2, x_edges, 30.0, 55.0)
        word_space = self._span_cell(2, 0, 1, 2, x_edges, 60.0, 85.0)
        rowspan_merged = self._span_cell(3, 0, 2, 2, x_edges, 90.0, 145.0)
        rowspan_split = self._span_cell(5, 0, 2, 2, x_edges, 150.0, 205.0)
        glyphs = [
            # crosses x=100.0
            self._glyph("X", 92.0, 108.0, 8.0, 18.0),
            # only on left side of x=100.0
            self._glyph("L", 10.0, 30.0, 38.0, 48.0),
            self._glyph("O", 32.0, 50.0, 38.0, 48.0),
            # narrow word space (3 pt total for 10 pt font) centered over x=100.0
            self._glyph("a", 90.0, 98.5, 68.0, 78.0),
            self._glyph("b", 101.5, 110.0, 68.0, 78.0),
            # rowspan=2 cell where row 3 has clean gap but row 4 crosses x=100.0 -> must stay merged
            self._glyph("P", 10.0, 20.0, 98.0, 108.0),
            self._glyph("Q", 120.0, 130.0, 98.0, 108.0),
            self._glyph("Z", 95.0, 105.0, 125.0, 135.0),
            # rowspan=2 cell with clean gap on both rows -> splits while preserving rowspan=2
            self._glyph("U", 10.0, 20.0, 158.0, 168.0),
            self._glyph("V", 120.0, 130.0, 182.0, 192.0),
        ]
        page = SimpleNamespace(glyphs=glyphs)
        out = layoutsplit.split_unruled_cells(
            [crossing, one_sided, word_space, rowspan_merged, rowspan_split], x_edges, page
        )
        self.assertEqual([(c["row"], c["col"], c["rowspan"], c["colspan"]) for c in out], [
            (0, 0, 1, 2),
            (1, 0, 1, 2),
            (2, 0, 1, 2),
            (3, 0, 2, 2),
            (5, 0, 2, 1),
            (5, 1, 2, 1),
        ])


if __name__ == "__main__":
    unittest.main()
