"""The reader of the converted manual behind `quotes`, `todo --manual` and the statement check: pages from the
page markers, words with the markup removed, on an invented manual in the converter's format."""

import json
import tempfile
import unittest
from pathlib import Path

from game_model.cli import Stop, run
from game_model.manualtext import page_text, plain, read_manual, rule_numbers_in, rule_texts, tables

MD = "\n".join([
    "<!-- page 1 -->",
    "",
    "# 3 Robot Rules",
    "",
    "## 3.1 Size",
    "",
    "**X201 \\*Stay small.** A robot may be at most 1<sup>1</sup>/<sub>5</sub> m tall, measured",
    "<!-- page 2 -->",
    "as in X205. Violation: MINOR.",
    "",
    "> **Box**",
    ">",
    "> The note: parts are",
    "<!-- page 3 -->",
    "> weighed ~~apart~~ together.",
    "",
    "<!-- page 4 -->",
    "",
    "**X202 \\*Stay light.** A robot may weigh at most 50 kg &amp; no more:",
    "",
    "A. the battery is left out,",
    "",
    "Table 3-1 Parts",
    "",
    "<table>",
    "<tr><th>Part</th><th>Most</th></tr>",
    "<tr><td>bumper pad</td><td>2 in.</td></tr>",
    "</table>",
    "",
    "![Figure 3-1 A pad](figures/p4-1.png)",
    "",
    "> **Image description:** A pad drawn from the side, 2 in. thick.",
    "",
    "## 3.2 Power",
    "",
    "**X203 \\*One battery.** Only one battery per robot.",
    "",
    "<!-- page 5 -->",
    "",
    "# 4 Glossary",
    "",
    "crate: a cube the robots score (see X203).",
])


class Reader(unittest.TestCase):
    def test_rules_pages_and_markup(self):
        """Catches a regression where rules pages and markup no longer holds."""
        rules = rule_texts(MD)
        self.assertEqual(sorted(rules), ["X201", "X202", "X203"])
        self.assertEqual(rules["X201"]["text"], "X201 *Stay small. A robot may be at most 11/5 m tall, measured as in "
                                                "X205. Violation: MINOR. The note: parts are weighed together.")
        self.assertEqual((rules["X201"]["page"], rules["X202"]["page"], rules["X203"]["page"]), (1, 4, 4))
        self.assertIn("50 kg & no more: A. the battery is left out, Table 3-1 Parts Part Most bumper pad 2 in.",
                      rules["X202"]["text"])  # items, the caption and the table's cells in order
        self.assertNotIn("drawn from the side", rules["X202"]["text"])  # control: a description is not the manual's
        self.assertNotIn("Power", rules["X202"]["text"])  # control: a heading ends the rule
        self.assertNotIn("Glossary", rules["X203"]["text"])
        self.assertNotIn("apart", rules["X201"]["text"])  # struck-out words are deleted text

    def test_page_text_and_rule_numbers(self):
        """Catches a regression where page text and rule numbers no longer holds."""
        pages = dict((words[:9], page) for page, words in page_text(MD))
        self.assertEqual(pages["The note:"], 2)  # a box paragraph split by a page marker: the page it starts on
        self.assertNotIn("weighed t", pages)  # control: its second part is not a block of its own
        self.assertEqual(pages["crate: a "], 5)
        self.assertEqual(rule_numbers_in(MD), ["X201", "X202", "X203"])  # 'see X203' in a glossary line is no rule
        self.assertEqual(plain("**a** \\* b <sup>2</sup>"), "a * b 2")
        short_md = "<!-- page 1 -->\n\n**X9. Short.** One.\n\n**X12-A. Hyphen.** Two.\n\n**X9999. Too long.** No."
        self.assertEqual(rule_numbers_in(short_md), ["X9", "X12-A"])  # 1-2 digits and -A supported; 4 digits ignored

    def test_heading_rule_key_and_control(self):
        """Catches missed numbered rule headings while refusing plain section titles and unnumbered mentions."""
        heading_md = "\n".join([
            "<!-- page 1 -->",
            "",
            "## 3.2 Match Rules",
            "",
            "### 3.2.5.2 **X19**",
            "",
            "Robots must stay inside the lane.",
            "",
            "### 3.2.5.3 X20",
            "",
            "Teams may not touch the bar (see X99).",
            "",
            "### 3.2.5.4 Not a rule",
            "",
            "Plain prose referencing X88.",
        ])
        self.assertEqual(rule_numbers_in(heading_md), ["X19", "X20"])
        rules = rule_texts(heading_md)
        self.assertEqual(rules["X19"]["text"], "3.2.5.2 X19 Robots must stay inside the lane.")
        self.assertEqual(rules["X20"]["text"], "3.2.5.3 X20 Teams may not touch the bar (see X99).")
        self.assertNotIn("X99", rules)  # control: inline reference is not a rule
        self.assertNotIn("X88", rules)  # control: prose mention is not a rule
        self.assertNotIn("Not a rule", rules["X20"]["text"])  # control: next heading ends rule text

    def test_only_the_converted_manual(self):
        """Catches a regression where only the converted manual no longer holds."""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "manual.md").write_text(MD, encoding="utf-8")
            (Path(d) / "manual.txt").write_text("X201 *Stay small.", encoding="utf-8")
            self.assertEqual(read_manual(d), MD)  # the folder means its manual.md
            with self.assertRaises(ValueError):
                read_manual(Path(d) / "manual.txt")  # control: a text dump is refused
            with self.assertRaises(Stop):
                run(["quotes", str(Path(d) / "manual.txt")])

    def test_quotes_command_writes_utf8(self):
        """Catches a regression where quotes command writes utf8 no longer holds."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "manual.md"
            p.write_text(MD.replace("one battery", "one battery ≤ 12 V"), encoding="utf-8")
            out = json.loads(run(["quotes", str(p)]))
            self.assertEqual(out["X203"], {"page": 4, "text": "X203 *One battery. Only one battery ≤ 12 V per robot."})
            run(["quotes", str(p), "--out", str(Path(d) / "q.json")])
            self.assertIn("≤", json.loads((Path(d) / "q.json").read_text(encoding="utf-8"))["X203"]["text"])


TABLE = "\n".join([
    "<!-- page 7 -->", "", "Table 3-2 Wire sizes", "", "<table>",
    "<tr><th>Size</th><th>Use</th><th>Kinds</th></tr>",
    '<tr><td rowspan="2">12 AWG</td><td>main circuit</td><td>motor M1<br>motor M2</td></tr>',
    "<!-- page 8 -->",
    "<tr><td>pump circuit</td><td>pump P1</td></tr>",
    '<tr><td colspan="2">any other use</td><td>none</td></tr>',
    "</table>", "", "<!-- page 9 -->", "", "# 4 Glossary", "", "<table>",
    "<tr><th>crate</th><td>a cube</td></tr>", "<!-- page 10 -->", "<tr><th>perch</th><td>a bar</td></tr>", "</table>"])


class Tables(unittest.TestCase):
    def test_rows_pages_entries_and_merged_cells(self):
        """Catches a regression where rows pages entries and merged cells no longer holds."""
        wires, glossary = tables(TABLE)
        self.assertEqual((wires["caption"], wires["page"]), ("Table 3-2 Wire sizes", 7))
        rows = wires["rows"]
        self.assertEqual([r["page"] for r in rows], [7, 7, 8, 8])  # a page marker inside the table moves the row
        self.assertEqual(rows[1]["cells"][2]["entries"], ["motor M1", "motor M2"])  # one entry per <br>
        self.assertEqual(rows[2]["values"], ["12 AWG", "pump circuit", "pump P1"])  # the merged size filled down
        self.assertEqual(rows[3]["values"], ["any other use", "any other use", "none"])  # across, too
        self.assertEqual(rows[2]["quote"], "pump circuit pump P1")  # control: a merged cell is quoted once
        text = " ".join(w for _, w in page_text(TABLE))
        for r in rows:
            self.assertIn(r["quote"], text)  # every row's quote is in the text the statement check reads
        self.assertIn("motor M1 motor M2", text)  # <br> between entries reads as a space, never glued
        self.assertEqual((glossary["caption"], [r["page"] for r in glossary["rows"]]), ("4 Glossary", [9, 10]))

    def test_table_command(self):
        """Catches a regression where table command no longer holds."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "manual.md"
            p.write_text("<!-- page 1 -->\n" + TABLE, encoding="utf-8")
            self.assertIn("Table 3-2 Wire sizes", run(["table", str(p)]))
            self.assertEqual(json.loads(run(["table", str(p), "Glossary"]))["rows"][1]["values"], ["perch", "a bar"])
            with self.assertRaises(Stop):
                run(["table", str(p), "Table 9-9"])  # control: no such table


if __name__ == "__main__":
    unittest.main()
