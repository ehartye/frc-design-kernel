"""Tests for the manual converter and its audit, on a small tagged PDF written by the tests themselves.

Every audit check has a control: a copy of a correct conversion that is broken on purpose, which the
audit must reject. Run: python -m unittest discover -s skills/season-rules-breakdown/tests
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

from manualpdf import audit, cli, describe, preflight, tablecheck  # noqa: E402
from manualpdf.descriptions import png_sha256  # noqa: E402
from manualpdf.glyphs import glyph_text  # noqa: E402
from manualpdf.markdown import heading_level  # noqa: E402
from manualpdf.mdparse import unescape_md  # noqa: E402
from manualpdf.textflow import md_escape  # noqa: E402
from sample import sample_pdf  # noqa: E402

TMP = None
PDF = None
BASE = None


def quiet(fn, *args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = fn(*args)
    return code, out.getvalue() + err.getvalue()


def setUpModule():
    global TMP, PDF, BASE
    TMP = tempfile.mkdtemp(prefix="manualpdf-test-")
    PDF = os.path.join(TMP, "sample.pdf")
    with open(PDF, "wb") as fh:
        fh.write(sample_pdf())
    BASE = os.path.join(TMP, "base")
    code, text = quiet(cli.run_conversion, PDF, BASE)
    assert code == 0, text


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def copy(name):
    dst = os.path.join(TMP, name)
    shutil.copytree(BASE, dst)
    return dst


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


DESCRIPTION = "A line drawing of a robot arm made of two arcs. The label Arm marks the upper arc."


def describe_figure(out, text=DESCRIPTION):
    """What the agent does for the figure: --describe, then write the description into figures.json."""
    assert quiet(describe.describe_main, out)[0] == 0
    path = os.path.join(out, "figures.json")
    data = json.loads(read(path))
    data["p2-1"]["description"] = text
    write(path, json.dumps(data))


def finish_agent_steps(out):
    """What the agent does: describe every figure, embed, verify every table."""
    describe_figure(out)
    assert quiet(describe.embed_main, out)[0] == 0
    path = os.path.join(out, "audit", "tables.md")
    write(path, re.sub(r"verified:\s*$", "verified: yes", read(path), flags=re.M))


def run_audit(out):
    with contextlib.redirect_stdout(io.StringIO()):
        return audit.run(out, PDF)


class ConversionOutput(unittest.TestCase):
    def setUp(self):
        self.md = read(os.path.join(BASE, "manual.md"))
        self.record = json.loads(read(os.path.join(BASE, "conversion.json")))

    def test_page_markers_and_heading(self):
        """Catches a regression where page markers and heading no longer holds."""
        self.assertEqual(re.findall(r"(?m)^<!-- page (\d+) -->$", self.md), ["1", "2"])
        self.assertIn("\n# 1 Introduction\n", self.md)

    def test_characters_and_strike(self):
        """Catches a regression where characters and strike no longer holds."""
        self.assertIn("Size limit is 40½ in. and the ~~old~~ rule applies.", self.md)
        self.assertEqual(self.record["struck_out"], [{"page": 1, "text": "old"}])

    def test_box(self):
        """Catches a regression where box no longer holds."""
        self.assertIn("> **Box**\n>\n> Note: this boxed comment explains the rule.", self.md)

    def test_table_spans_and_continuation(self):
        # header cells as printed: the two rows repeated on page 2 are the header band (AUTO/TELEOP are
        # regular weight but repeated); BEACON/PARK are regular weight (tagged TH by the PDF)
        # the page 2 marker stands inside the table, before the first row that begins on page 2
        """Catches a regression where table spans and continuation no longer holds."""
        self.assertIn('Table 1-1 Sample points\n\n<table>\n'
                      '<tr><th rowspan="2">Award</th><th colspan="2">Points</th></tr>\n'
                      '<tr><th>AUTO</th><th>TELEOP</th></tr>\n<tr><td>BEACON</td><td>2</td><td>3</td></tr>\n'
                      '<!-- page 2 -->\n<tr><td>PARK</td><td>1</td><td>4</td></tr>\n</table>', self.md)
        t = self.record["tables"][0]
        self.assertEqual((t["pages"], t["tag_tables_joined"], len(t["repeated_header_rows"])), ([1, 2], 2, 2))
        self.assertEqual(t["caption"], "Table 1-1 Sample points")
        self.assertEqual(self.md.count("<table>"), 1)

    def test_figure(self):
        """Catches a regression where figure no longer holds."""
        self.assertIn("![Figure 1-1 Robot arm](figures/p2-1.png)\n\n> **Image description:** PENDING", self.md)
        f = self.record["figures"][0]
        self.assertEqual((f["kind"], f["labels"]), ("drawing", ["Arm"]))
        self.assertGreater(os.path.getsize(os.path.join(BASE, "figures", "p2-1.png")), 0)
        self.assertNotIn("Arm\n", self.md)

    def test_furniture_and_page_numbers(self):
        """Catches a regression where furniture and page numbers no longer holds."""
        p1 = self.record["pages"][0]
        self.assertEqual(p1["header_lines"], ["Sample Game Manual"])
        self.assertEqual(p1["printed_number"], "1 of 2")
        self.assertNotIn("Sample Game Manual", self.md)

    def test_deterministic(self):
        """Catches a regression where deterministic no longer holds."""
        other = os.path.join(TMP, "again")
        self.assertEqual(quiet(cli.run_conversion, PDF, other)[0], 0)
        for name in ("manual.md", "conversion.json", os.path.join("figures", "p2-1.png"),
                     os.path.join("audit", "tables", "t1-p1.png"), os.path.join("audit", "tables.md")):
            with open(os.path.join(BASE, name), "rb") as a, open(os.path.join(other, name), "rb") as b:
                self.assertEqual(a.read(), b.read(), name)


class Refusals(unittest.TestCase):
    def test_untagged_pdf_is_refused(self):
        """Catches a regression where untagged pdf is refused no longer holds."""
        path = os.path.join(TMP, "untagged.pdf")
        with open(path, "wb") as fh:
            fh.write(sample_pdf(tagged=False))
        out = os.path.join(TMP, "untagged")
        code, text = quiet(cli.run_conversion, path, out)
        self.assertEqual(code, 1)
        self.assertIn("tag tree", text)
        self.assertFalse(os.path.exists(os.path.join(out, "manual.md")))

    def test_character_that_lands_nowhere_is_refused(self):
        """Catches a regression where character that lands nowhere is refused no longer holds."""
        path = os.path.join(TMP, "stray.pdf")
        with open(path, "wb") as fh:
            fh.write(sample_pdf(stray_text=True))
        out = os.path.join(TMP, "stray")
        os.makedirs(out)
        write(os.path.join(out, "manual.md"), "stale")
        code, text = quiet(cli.run_conversion, path, out)
        self.assertEqual(code, 1)
        self.assertIn("page 2: unplaced characters", text)
        self.assertFalse(os.path.exists(os.path.join(out, "manual.md")))


class AuditControls(unittest.TestCase):
    def test_complete_conversion_passes(self):
        """Catches a regression where complete conversion passes no longer holds."""
        out = copy("complete")
        finish_agent_steps(out)
        report = run_audit(out)
        self.assertTrue(report.ok(), audit.summary(report))
        self.assertEqual(quiet(cli.audit_main, [out, PDF])[0], 0)

    def test_fresh_conversion_is_pending(self):
        """Catches a regression where fresh conversion is pending no longer holds."""
        report = run_audit(copy("fresh"))
        self.assertTrue(report.ok(mechanical_only=True))
        self.assertFalse(report.ok())
        self.assertEqual(len(report.pending), 2)

    def test_missing_character(self):
        """Catches a regression where missing character no longer holds."""
        out = copy("missing")
        finish_agent_steps(out)
        md = os.path.join(out, "manual.md")
        write(md, read(md).replace(" rule applies.", "."))
        self.assertTrue(any(f.startswith("page 1:") for f in run_audit(out).checks["glyphs"]))

    def test_extra_character(self):
        """Catches a regression where extra character no longer holds."""
        out = copy("extra")
        md = os.path.join(out, "manual.md")
        write(md, read(md).replace("End of sample.", "End of the sample."))
        fails = run_audit(out).checks["glyphs"]
        self.assertTrue(any("page 2:" in f and "does not print" in f for f in fails), fails)

    def test_page_marker(self):
        """Catches a regression where page marker no longer holds."""
        out = copy("marker")
        md = os.path.join(out, "manual.md")
        write(md, read(md).replace("<!-- page 2 -->", ""))
        self.assertTrue(run_audit(out).checks["pages"])

    def test_footer_number(self):
        """Catches a regression where footer number no longer holds."""
        out = copy("footer")
        path = os.path.join(out, "conversion.json")
        record = json.loads(read(path))
        record["pages"][1]["printed_number"], record["pages"][1]["printed_value"] = "7 of 2", 7
        write(path, json.dumps(record))
        self.assertTrue(any("page 2" in f for f in run_audit(out).checks["pages"]))

    def test_table_cell_changed(self):
        """Catches a regression where table cell changed no longer holds."""
        out = copy("cell")
        md = os.path.join(out, "manual.md")
        write(md, read(md).replace("<td>3</td>", "<td>8</td>"))
        self.assertTrue(any("differs from conversion.json" in f for f in run_audit(out).checks["tables"]))

    def test_character_outside_its_cell(self):
        """Catches a regression where character outside its cell no longer holds."""
        out = copy("area")
        path = os.path.join(out, "conversion.json")
        record = json.loads(read(path))
        cell = record["tables"][0]["grid"][2][0]                     # "BEACON"
        cell["boxes"]["1"][3] = cell["boxes"]["1"][1] + 2             # box too short for its text
        write(path, json.dumps(record))
        self.assertTrue(any("lies in 0 cells" in f for f in run_audit(out).checks["tables"]))

    def test_merge_crossing_a_drawn_rule(self):
        """Catches a regression where merge crossing a drawn rule no longer holds."""
        out = copy("rule")
        path = os.path.join(out, "conversion.json")
        record = json.loads(read(path))
        t = record["tables"][0]
        taxi, two = t["grid"][2][0], t["grid"][2][1]
        taxi["colspan"], taxi["boxes"]["1"][2] = 2, two["boxes"]["1"][2]
        taxi["glyphs"]["1"] += two["glyphs"]["1"]
        del t["grid"][2][1]
        write(path, json.dumps(record))
        self.assertTrue(any("crossed by a drawn vertical rule" in f for f in run_audit(out).checks["tables"]))

    def test_grid_not_closed(self):
        """Catches a regression where grid not closed no longer holds."""
        out = copy("grid")
        path = os.path.join(out, "conversion.json")
        record = json.loads(read(path))
        del record["tables"][0]["grid"][3][2]                          # PARK row loses a cell
        write(path, json.dumps(record))
        self.assertTrue(any("covered 0 times" in f for f in run_audit(out).checks["tables"]))

    def test_continuation_not_joined(self):
        """Catches a regression where continuation not joined no longer holds."""
        tables = [{"id": "t1", "pages": [3], "cols": 2}, {"id": "t2", "pages": [4], "cols": 2}]
        order = [dict(tables[0], adjacent_next=True), dict(tables[1], adjacent_next=False)]
        self.assertTrue(tablecheck.check_joined(tables, order))

    def test_table_marked_wrong(self):
        """Catches a regression where table marked wrong no longer holds."""
        out = copy("wrong")
        finish_agent_steps(out)
        path = os.path.join(out, "audit", "tables.md")
        write(path, read(path).replace("verified: yes", "verified: no row 3 shows 8, the image shows 3"))
        fails = run_audit(out).checks["tables"]
        self.assertTrue(any("row 3 shows 8" in f for f in fails), fails)

    def test_figure_file_missing(self):
        """Catches a regression where figure file missing no longer holds."""
        out = copy("nofile")
        os.remove(os.path.join(out, "figures", "p2-1.png"))
        self.assertTrue(any("missing or empty" in f for f in run_audit(out).checks["figures"]))

    def test_image_of_no_figure(self):
        """Catches a regression where image of no figure no longer holds."""
        out = copy("strayimage")
        shutil.copyfile(os.path.join(out, "figures", "p2-1.png"), os.path.join(out, "figures", "p9-9.png"))
        self.assertTrue(any("p9-9.png is not a figure" in f for f in run_audit(out).checks["figures"]))
        self.assertEqual(quiet(cli.run_conversion, PDF, out)[0], 0)          # conversion removes it
        self.assertFalse(os.path.exists(os.path.join(out, "figures", "p9-9.png")))
        self.assertEqual(run_audit(out).checks["figures"], [])

    def test_figure_referenced_twice(self):
        """Catches a regression where figure referenced twice no longer holds."""
        out = copy("twice")
        md = os.path.join(out, "manual.md")
        write(md, read(md) + "\n![again](figures/p2-1.png)\n")
        self.assertTrue(any("referenced 2 times" in f for f in run_audit(out).checks["figures"]))

    def test_placeholder_description(self):
        """Catches a regression where placeholder description no longer holds."""
        out = copy("placeholder")
        md = os.path.join(out, "manual.md")
        write(md, read(md).replace("**Image description:** PENDING", "**Image description:** TODO"))
        self.assertTrue(any("placeholder" in f for f in run_audit(out).checks["figures"]))

    def test_preflight(self):
        """Catches a regression where preflight no longer holds."""
        saved = dict(preflight.REQUIRED)
        try:
            preflight.REQUIRED["pdfplumber"] = "0.0.1"
            problems = preflight.problems()
            self.assertTrue(any("pdfplumber" in p for p in problems))
            self.assertIn("pdfplumber==0.0.1", preflight.install_command())
            self.assertTrue(run_audit(copy("preflight")).checks["preflight"])
        finally:
            preflight.REQUIRED.clear()
            preflight.REQUIRED.update(saved)


class AgentSteps(unittest.TestCase):
    def test_describe_and_embed(self):
        """Catches a regression where describe and embed no longer holds."""
        out = copy("describe")
        code, text = quiet(describe.describe_main, out)
        self.assertEqual(code, 0)
        self.assertIn("p2-1", text)
        sha = png_sha256(os.path.join(out, "figures", "p2-1.png"))
        self.assertEqual(json.loads(read(os.path.join(out, "figures.json"))),
                         {"p2-1": {"image_sha256": sha, "description": ""}})
        describe_figure(out, "A drawing.")
        self.assertEqual(quiet(describe.embed_main, out)[0], 1)          # one sentence, label not named
        describe_figure(out, "A robot arm drawn as two arcs. It is labelled Arm.")
        self.assertEqual(quiet(describe.embed_main, out)[0], 0)
        self.assertIn("> **Image description:** A robot arm drawn as two arcs.", read(os.path.join(out, "manual.md")))

    def test_verification_survives_reaudit(self):
        """Catches a regression where verification survives reaudit no longer holds."""
        out = copy("keep")
        finish_agent_steps(out)
        run_audit(out)
        self.assertIn("verified: yes", read(os.path.join(out, "audit", "tables.md")))


class DescriptionBinding(unittest.TestCase):
    """figures.json binds each description to its PNG's sha256: it survives reconversion while the image
    is unchanged, and never outlives a changed image."""

    def notes(self, out):
        return json.loads(read(os.path.join(out, "figures.json")))

    def set_sha(self, out, sha):
        data = self.notes(out)
        data["p2-1"]["image_sha256"] = sha
        write(os.path.join(out, "figures.json"), json.dumps(data))

    def test_reconversion_keeps_description(self):
        """Catches a regression where reconversion keeps description no longer holds."""
        out = copy("reconvert")
        finish_agent_steps(out)
        self.assertEqual(quiet(cli.run_conversion, PDF, out)[0], 0)
        self.assertIn("> **Image description:** " + DESCRIPTION, read(os.path.join(out, "manual.md")))
        report = run_audit(out)
        self.assertTrue(report.ok(), audit.summary(report))

    def test_changed_image_is_pending_again(self):
        """Catches a regression where changed image is pending again no longer holds."""
        out = copy("changed")
        finish_agent_steps(out)
        self.set_sha(out, "0" * 64)                       # described for an earlier image
        self.assertEqual(quiet(cli.run_conversion, PDF, out)[0], 0)
        self.assertIn("> **Image description:** PENDING", read(os.path.join(out, "manual.md")))
        report = run_audit(out)
        self.assertFalse(report.checks["figures"])
        self.assertTrue(any("earlier image" in p for p in report.pending), report.pending)
        code, text = quiet(describe.describe_main, out)
        self.assertIn("p2-1", text)
        entry = self.notes(out)["p2-1"]
        self.assertEqual(entry["image_sha256"], png_sha256(os.path.join(out, "figures", "p2-1.png")))
        self.assertEqual((entry["description"], entry["previous_description"]), ("", DESCRIPTION))

    def test_audit_fails_description_bound_to_other_image(self):
        """Catches a regression where audit fails description bound to other image no longer holds."""
        out = copy("otherimage")
        finish_agent_steps(out)
        self.assertTrue(run_audit(out).ok())               # control: bound to its own image
        self.set_sha(out, "1" * 64)
        fails = run_audit(out).checks["figures"]
        self.assertTrue(any("written for a different image" in f for f in fails), fails)

    def test_unbound_description_is_not_used(self):
        """Catches a regression where unbound description is not used no longer holds."""
        out = copy("unbound")
        write(os.path.join(out, "figures.json"), json.dumps({"p2-1": DESCRIPTION}))
        self.assertEqual(quiet(describe.embed_main, out)[0], 1)
        md = os.path.join(out, "manual.md")
        self.assertIn("**Image description:** PENDING", read(md))
        write(md, read(md).replace("**Image description:** PENDING", "**Image description:** " + DESCRIPTION))
        fails = run_audit(out).checks["figures"]
        self.assertTrue(any("not bound to its image" in f for f in fails), fails)

    def test_hand_edited_description_fails(self):
        """Catches a regression where hand edited description fails no longer holds."""
        out = copy("handedit")
        finish_agent_steps(out)
        md = os.path.join(out, "manual.md")
        write(md, read(md).replace("marks the upper arc.", "marks the lower arc."))
        fails = run_audit(out).checks["figures"]
        self.assertTrue(any("differs from figures.json" in f for f in fails), fails)

    def test_replaced_image_fails(self):
        """Catches a regression where replaced image fails no longer holds."""
        out = copy("replaced")
        finish_agent_steps(out)
        shutil.copyfile(os.path.join(out, "audit", "tables", "t1-p1.png"), os.path.join(out, "figures", "p2-1.png"))
        fails = run_audit(out).checks["figures"]
        self.assertTrue(any("not the image the conversion rendered" in f for f in fails), fails)

    def test_invalid_figures_json_stops_conversion(self):
        """Catches a regression where invalid figures json stops conversion no longer holds."""
        out = copy("badnotes")
        write(os.path.join(out, "figures.json"), json.dumps({"p2-1": {"description": "no binding"}}))
        code, text = quiet(cli.run_conversion, PDF, out)
        self.assertEqual(code, 1)
        self.assertIn("image_sha256", text)
        self.assertFalse(os.path.exists(os.path.join(out, "manual.md")))


class Units(unittest.TestCase):
    def test_glyph_text(self):
        """Catches a regression where glyph text no longer holds."""
        self.assertEqual(glyph_text("", "ABCDEF+Wingdings-Regular"), ("▪", None))
        self.assertEqual(glyph_text("𝐴𝐴", "ABCDEF+CambriaMath"), ("𝐴", None))
        self.assertEqual(glyph_text("•", "ABCDEF+SymbolMT"), ("•", None))
        self.assertEqual(glyph_text("•", "ABCDEF+ArialMT"), ("•", None))
        self.assertIsNotNone(glyph_text("(cid:12)", "X+Roboto")[1])
        self.assertIsNotNone(glyph_text("", "X+Roboto")[1])

    def test_escape_round_trip(self):
        """Catches a regression where escape round trip no longer holds."""
        for text in ("*Approved actuators. (~13 mm) kt-6515_Short", "a <b> [c] & d &amp; ~~e", "#1 rule"):
            self.assertEqual(unescape_md(md_escape(text, at_start=True)), text)

    def test_heading_levels(self):
        """Catches a regression where heading levels no longer holds."""
        self.assertEqual([heading_level(t, "H2") for t in ("6 MATCH", "6.5 Rule", "10.6.6 Small", "Contents")],
                         [1, 2, 3, 2])

    def test_row_ranges_ignores_stray_space_in_empty_cell(self):
        """Catches false vertical-overlap errors when an empty cell carries a high paragraph-mark space."""
        from types import SimpleNamespace
        from manualpdf import tablegrid
        from manualpdf.errors import ConversionError

        def glyph(text, x0, top, x1, bottom, page=1):
            return SimpleNamespace(text=text, x0=x0, top=top, x1=x1, bottom=bottom, page=page)

        def cell(glyphs):
            return SimpleNamespace(
                continuation=False, rowspan=1, figures=[],
                ink=lambda: [g for g in glyphs if not g.text.isspace()],
                pages=lambda: sorted({g.page for g in glyphs}),
                extent=lambda p=None: (
                    min(g.x0 for g in (([x for x in glyphs if not x.text.isspace()] or glyphs))),
                    min(g.top for g in (([x for x in glyphs if not x.text.isspace()] or glyphs))),
                    max(g.x1 for g in (([x for x in glyphs if not x.text.isspace()] or glyphs))),
                    max(g.bottom for g in (([x for x in glyphs if not x.text.isspace()] or glyphs))),
                ),
            )

        r1 = SimpleNamespace(cells=[cell([glyph("A", 10, 100, 30, 110)])], ranges={})
        r2 = SimpleNamespace(cells=[cell([glyph("B", 10, 115, 30, 125)]), cell([glyph(" ", 50, 102, 55, 112)])], ranges={})
        tablegrid.row_ranges([r1, r2], {1: [98, 112.5, 127]})
        self.assertLess(r1.ranges[1][1], r2.ranges[1][1])
        r_bad = SimpleNamespace(cells=[cell([glyph("C", 10, 105, 30, 115)])], ranges={})
        with self.assertRaises(ConversionError):  # control: real ink overlap still fails
            tablegrid.row_ranges([r1, r_bad], {1: []})

    def test_footer_stale_total_note_vs_real_mismatch(self):
        """Catches false failures on a stale 'of N' footer total while keeping truncated/wrong footers failing."""
        from manualpdf import furniture
        stale = [{"page": i, "printed_number": f"{i} of 3", "printed_value": i} for i in range(1, 5)]
        notes, fails = furniture.check_numbers(stale, 4)
        self.assertEqual(fails, [])
        self.assertTrue(any("stale" in n for n in notes), notes)
        truncated = [{"page": i, "printed_number": f"{i} of 5", "printed_value": i} for i in range(1, 5)]
        _, t_fails = furniture.check_numbers(truncated, 4)  # control: total > page_count still fails
        self.assertTrue(t_fails)
        wrong = [{"page": 1, "printed_number": "1 of 2", "printed_value": 1},
                 {"page": 2, "printed_number": "7 of 2", "printed_value": 7}]
        _, w_fails = furniture.check_numbers(wrong, 2)  # control: wrong printed page still fails
        self.assertTrue(w_fails)

    def test_layout_tables_keeps_wider_centered_line_in_column(self):
        """Catches centered multi-column runs splitting into overlapping tables when a lower line is wider."""
        from types import SimpleNamespace
        from manualpdf import layouttables

        def blk(text, x0, top, x1, bottom):
            g = SimpleNamespace(text=text, x0=x0, top=top, x1=x1, bottom=bottom, page=1)
            return SimpleNamespace(kind="para", boxed=False, page=1, last_page=1, glyphs=[g])

        blocks = [
            blk("left1", 50, 100, 120, 110), blk("left2", 45, 120, 125, 130),
            blk("mid1", 200, 100, 260, 110), blk("mid2-much-wider", 180, 120, 280, 130),
            blk("right1", 340, 100, 410, 110), blk("right2", 335, 120, 415, 130),
        ]
        out = layouttables.replace(blocks)
        self.assertEqual(len(out), 1)
        self.assertEqual(len(out[0].record), 3)
        self.assertEqual([len(c) for c in out[0].record], [2, 2, 2])


if __name__ == "__main__":
    unittest.main()
