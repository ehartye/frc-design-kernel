"""Unit tests for Word PDF export quirks in table grids, tag trees, and page numbering.

Every check includes a negative control showing invalid input is still refused.
"""
import os
import sys
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

from manualpdf import furniture, glyphs, misnest, tablecells, tablecheck, tablegrid, textflow  # noqa: E402
from manualpdf.errors import ConversionError  # noqa: E402
from manualpdf.source import Glyph  # noqa: E402
from manualpdf.structure import MC, Node, mc_index  # noqa: E402


def _glyph(text, x0, top, x1, bottom, page=1, i=0, mcid=None):
    return SimpleNamespace(text=text, x0=x0, ix0=x0, x1=x1, ix1=x1, top=top, bottom=bottom,
                           page=page, i=i, mcid=mcid, owner=None)


def _node(kind, page=1, parent=None):
    n = Node(kind, kind, page)
    n.parent = parent
    if parent is not None:
        parent.kids.append(n)
    return n


class TableAndTreeQuirks(unittest.TestCase):
    def test_empty_non_cell_child_in_table_row_is_skipped(self):
        """Catches false failures on border-only <P> children of <TR> while refusing printed text outside cells."""
        doc = _node("Document", 1)
        tbl = _node("Table", 1, doc)
        tr = _node("TR", 1, tbl)
        empty_p = _node("P", 1, tr)
        empty_p.kids.append(MC(1, 0))
        td = _node("TD", 1, tr)
        td.kids.append(MC(1, 1))
        ctx = SimpleNamespace(
            glyphs_by_mc={(1, 0): [], (1, 1): [_glyph("ok", 10, 10, 25, 20, mcid=1)]},
            figure_by_mc={}, emitted=set(),
        )
        rows = tablecells.read_rows([tbl], ctx)
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0].cells), 1)
        # control: a non-cell child with printed text must still fail
        bad_ctx = SimpleNamespace(
            glyphs_by_mc={(1, 0): [_glyph("X", 5, 10, 10, 20, mcid=0)], (1, 1): []},
            figure_by_mc={}, emitted=set(),
        )
        with self.assertRaises(ConversionError):
            tablecells.read_rows([tbl], bad_ctx)

    def test_misnest_detaches_next_page_list_item_when_foreign_text_follows_table(self):
        """Catches misnested next-page list items that sit at the top of the next page after foreign content."""
        root = _node("Document", 1)
        tbl = _node("Table", 1, root)
        tr = _node("TR", 1, tbl)
        td = _node("TD", 1, tr)
        lst = _node("L", 1, td)
        li1 = _node("LI", 1, lst)
        li1.kids.append(MC(1, 1))
        li2 = _node("LI", 2, lst)
        li2.kids.append(MC(2, 1))
        after = _node("P", 1, root)
        after.kids.append(MC(1, 2))
        g1 = _glyph("a", 72, 150, 80, 160, page=1, i=1, mcid=1)
        g_foreign = _glyph("F", 72, 220, 80, 230, page=1, i=2, mcid=2)
        g2 = _glyph("b", 72, 74, 80, 84, page=2, i=1, mcid=1)
        pages = [SimpleNamespace(number=1, glyphs=[g1, g_foreign]), SimpleNamespace(number=2, glyphs=[g2])]
        gbm = {(1, 1): [g1], (1, 2): [g_foreign], (2, 1): [g2]}
        found = misnest.detach(root, gbm, {}, mc_index(root), pages)
        self.assertEqual(len(found), 1)
        self.assertIs(found[0][0], li2)
        # control: without foreign text below the table, a real next-page continuation stays attached
        root2 = _node("Document", 1)
        tbl2 = _node("Table", 1, root2)
        tr2 = _node("TR", 1, tbl2)
        td2 = _node("TD", 1, tr2)
        lst2 = _node("L", 1, td2)
        li1b = _node("LI", 1, lst2)
        li1b.kids.append(MC(1, 1))
        li2b = _node("LI", 2, lst2)
        li2b.kids.append(MC(2, 1))
        pages2 = [SimpleNamespace(number=1, glyphs=[g1]), SimpleNamespace(number=2, glyphs=[g2])]
        self.assertEqual(misnest.detach(root2, {(1, 1): [g1], (2, 1): [g2]}, {}, mc_index(root2), pages2), [])

    def test_rotated_glyph_ink_extent_ignores_empty_descent_overhang(self):
        """Catches rotated 90-degree header glyphs falsely overhanging a drawn column border."""
        cw = Glyph(1, 0, {"text": "S", "x0": 140.0, "x1": 150.0, "top": 290.0, "bottom": 296.0,
                          "size": 6.0, "matrix": (0.0, -1.0, 1.0, 0.0, 142.1, 500.0)}, 792.0)
        self.assertEqual((cw.ix0, cw.ix1), (142.1, 150.0))
        ccw = Glyph(1, 1, {"text": "S", "x0": 140.0, "x1": 150.0, "top": 290.0, "bottom": 296.0,
                           "size": 6.0, "matrix": (0.0, 1.0, -1.0, 0.0, 147.9, 500.0)}, 792.0)
        self.assertEqual((ccw.ix0, ccw.ix1), (140.0, 147.9))
        # control: upright text keeps its full x0..x1 advance width
        upright = Glyph(1, 2, {"text": "S", "x0": 140.0, "x1": 146.0, "top": 290.0, "bottom": 300.0,
                               "size": 10.0, "matrix": (1.0, 0.0, 0.0, 1.0, 140.0, 492.0)}, 792.0)
        self.assertEqual((upright.ix0, upright.ix1), (140.0, 146.0))

    def test_rule_snap_accepts_small_header_divider_offset_and_rejects_interior_rule(self):
        """Catches false merged-cell rule crossings from a 1.6 pt header divider offset while catching interior rules."""
        t = {
            "id": "t1",
            "regions": {"1": [70.0, 170.0, 370.0, 220.0]},
            "grid": [[{"row": 0, "col": 0, "rowspan": 1, "colspan": 2, "boxes": {"1": [287.7, 171.0, 367.0, 205.0]}}]],
        }
        near_border = SimpleNamespace(kind="rect", tag="Artifact", x0=289.0, x1=289.5, top=171.0, bottom=205.0,
                                      width=0.5, height=34.0, filled=True, fill=(1.0,))
        source_ok = SimpleNamespace(page=lambda p: SimpleNamespace(number=1, shapes=[near_border], glyphs=[]))
        self.assertEqual(tablecheck.check_rules(t, source_ok), [])
        # control: a vertical rule genuinely inside the merged cell must fail
        interior = SimpleNamespace(kind="rect", tag="Artifact", x0=320.0, x1=320.5, top=171.0, bottom=205.0,
                                   width=0.5, height=34.0, filled=True, fill=(0.0,))
        source_bad = SimpleNamespace(page=lambda p: SimpleNamespace(number=1, shapes=[interior], glyphs=[]))
        self.assertTrue(tablecheck.check_rules(t, source_bad))

    def test_implicit_row_rejects_half_bordered_span_and_picks_descent_overhung_hrule(self):
        """Catches ambiguous spans across half-ruled top borders and missed horizontal rules 0.8 pt above descent."""
        def cell(text, x0, top, x1, bottom):
            g = _glyph(text, x0, top, x1, bottom)
            return SimpleNamespace(continuation=False, rowspan=1, col=None, colspan=1, origin=None, figures=[],
                                   glyphs=[g], ink=lambda: [g], pages=lambda: [1],
                                   extent=lambda p=None: (x0, top, x1, bottom), texts=lambda: text)

        bounds = [70.0, 190.0, 270.0, 430.0]
        r0 = SimpleNamespace(cells=[cell("L0", 75, 100, 110, 110), cell("M0", 220, 100, 240, 110),
                                    cell("R0", 320, 100, 380, 110)], bands={1: [100, 110]}, ranges={}, pages=lambda: [1])
        r1 = SimpleNamespace(cells=[cell("L1", 75, 120, 110, 130), cell("R1", 320, 120, 380, 130)],
                             bands={1: [120, 130]}, ranges={}, pages=lambda: [1])
        # horizontal rules separate col 0 and col 2, leaving col 1 open (vertically merged)
        hr0 = SimpleNamespace(x0=70.0, x1=190.0, top=114.8, bottom=115.2)
        hr2 = SimpleNamespace(x0=270.0, x1=430.0, top=114.8, bottom=115.2)
        edges = {1: ([], [115.0], [], [hr0, hr2])}
        ev = tablegrid.Evidence([r0, r1], bounds, edges)
        above = {0: SimpleNamespace(col=0, colspan=1), 1: SimpleNamespace(col=1, colspan=1),
                 2: SimpleNamespace(col=2, colspan=1)}
        placed = tablegrid.place_row(1, r1, above, ev, 5.0, implicit=True)
        self.assertEqual([(w if isinstance(w, str) else w.texts(), s, n) for w, s, n in placed],
                         [("L1", 0, 1), ("implicit", 1, 1), ("R1", 2, 1)])
        # row_ranges picks an hrule sitting 0.8 pt above the previous row's font-descent bottom
        ra = SimpleNamespace(cells=[cell("A", 75, 245.3, 120, 255.24)], ranges={})
        rb = SimpleNamespace(cells=[cell("B", 75, 265.0, 120, 275.0)], ranges={})
        tablegrid.row_ranges([ra, rb], {1: [242.0, 254.4, 277.0]})
        self.assertAlmostEqual(ra.ranges[1][1], 254.4, places=1)
        # control: overlapping rows still fail
        rc = SimpleNamespace(cells=[cell("C", 75, 250.0, 120, 260.0)], ranges={})
        with self.assertRaises(ConversionError):
            tablegrid.row_ranges([ra, rc], {1: []})

    def test_footer_offset_run_allows_unnumbered_dividers_and_section_total(self):
        """Catches false page-number failures on offset body runs with unnumbered divider pages and section totals."""
        pages = [
            {"page": 1, "printed_number": None, "printed_value": None},
            {"page": 2, "printed_number": None, "printed_value": None},
            {"page": 3, "printed_number": "1 of 4", "printed_value": 1},
            {"page": 4, "printed_number": None, "printed_value": None},
            {"page": 5, "printed_number": "3 of 4", "printed_value": 3},
            {"page": 6, "printed_number": "4 of 4", "printed_value": 4},
        ]
        notes, fails = furniture.check_numbers(pages, 6)
        self.assertEqual(fails, [])
        self.assertTrue(any("offset of 2" in n for n in notes), notes)
        # control: wrong section total must still fail
        bad = [dict(p) for p in pages]
        bad[5]["printed_number"] = "4 of 5"
        _, bad_fails = furniture.check_numbers(bad, 6)
        self.assertTrue(bad_fails)

    def test_symbol_minus_private_use_glyph_maps_to_minus_sign(self):
        """Catches conversion abort on Symbol font private-use minus glyph while refusing unknown code points."""
        text, problem = glyphs.glyph_text("\uf02d", "ABCDEE+SymbolMT")
        self.assertEqual((text, problem), ("−", None))
        # control: an unmapped private-use glyph in Symbol font must still fail
        _, bad_problem = glyphs.glyph_text("\uf0ff", "ABCDEE+SymbolMT")
        self.assertIsNotNone(bad_problem)

    def test_footer_band_captures_artifacts_in_bottom_twelve_percent(self):
        """Catches missed running footer artifacts sitting between 10% and 12% from the bottom page edge."""
        page = SimpleNamespace(height=792.0)
        self.assertEqual(furniture.in_band(page, 700.0, 710.0), "footer")
        # control: text just above the 12% bottom band remains body content
        self.assertIsNone(furniture.in_band(page, 685.0, 695.0))

    def test_rotated_glyph_marks_not_upright_and_skips_sup_sub(self):
        """Catches spurious sup/sub tags on 90-degree rotated header text when pdfplumber leaves upright=True."""
        cw = Glyph(1, 0, {"text": "A", "x0": 10.0, "x1": 20.0, "top": 100.0, "bottom": 108.0,
                          "size": 8.0, "upright": True, "matrix": (0.0, -1.0, 1.0, 0.0, 12.0, 692.0)}, 792.0)
        cw2 = Glyph(1, 1, {"text": "b", "x0": 10.0, "x1": 20.0, "top": 108.0, "bottom": 113.0,
                           "size": 5.0, "upright": True, "matrix": (0.0, -1.0, 1.0, 0.0, 12.0, 684.0)}, 792.0)
        self.assertFalse(cw.upright)
        self.assertFalse(cw2.upright)
        self.assertEqual(textflow.vertical_positions([cw, cw2]), [textflow.LEVEL, textflow.LEVEL])
        # control: upright text with a genuine smaller raised glyph still produces SUP
        up1 = Glyph(1, 2, {"text": "x", "x0": 10.0, "x1": 16.0, "top": 100.0, "bottom": 110.0,
                           "size": 10.0, "upright": True, "matrix": (1.0, 0.0, 0.0, 1.0, 10.0, 682.0)}, 792.0)
        up2 = Glyph(1, 3, {"text": "2", "x0": 16.0, "x1": 20.0, "top": 96.0, "bottom": 102.0,
                           "size": 6.0, "upright": True, "matrix": (1.0, 0.0, 0.0, 1.0, 16.0, 686.0)}, 792.0)
        self.assertTrue(up1.upright)
        self.assertEqual(textflow.vertical_positions([up1, up2]), [textflow.LEVEL, textflow.SUP])


if __name__ == "__main__":
    unittest.main()
