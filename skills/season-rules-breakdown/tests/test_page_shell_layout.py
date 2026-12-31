"""Unit tests for page-shell-only layout conversion and stitched multi-section footer numbering.

Every check includes a negative control showing invalid input is still refused.
"""
import os
import sys
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

from manualpdf import furniture, pagelayout, structure  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
