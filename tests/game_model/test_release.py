"""Releases, change lists and the coverage report."""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from game_model import *
from game_model.coverage import report, rule_numbers_in, unfinished
from game_model.release import ReleaseError, changes_since, make_release, read_release

from .helpers import example, plus, swap

DAY = date(2000, 2, 1)


def release(season, number, folder, listed=(), **kw):
    args = dict(name="example", number=number, author="tooling agent", approved_by="requester", issued=DAY,
                listed=list(listed), folder=folder)
    args.update(kw)
    return make_release(season, **args)


class Releases(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.dir.name)
        self.s = example()
        self.first = release(self.s, 1, self.folder)

    def tearDown(self):
        self.dir.cleanup()

    def test_first_release_reads_back(self):
        meta, season = read_release(self.first)
        self.assertEqual(meta.name, "example@1")
        self.assertEqual(len(season), len(self.s))
        self.assertEqual(season.release.approved_by, "requester")

    def test_never_overwritten(self):
        with self.assertRaisesRegex(ReleaseError, "never overwritten"):
            release(self.s, 1, self.folder)

    def test_needs_approver(self):
        with self.assertRaisesRegex(ReleaseError, "approver"):
            release(self.s, 1, self.folder / "other", approved_by=" ")

    def test_listed_change_is_recorded(self):
        new = swap(self.s, "pen.minor", points_to_opponent=Points(4))
        listed = [{"row": "pen.minor", "field": "points_to_opponent", "kind": "CHANGED", "sources": ["src.x108"]}]
        path = release(new, 2, self.folder, listed)
        meta, season = read_release(path)
        self.assertEqual(season.get("pen.minor").points_to_opponent, Points(4))
        self.assertEqual(meta.changes[0].row, "pen.minor")
        self.assertEqual(read_release(self.first)[1].get("pen.minor").points_to_opponent, Points(3))
        (_, _, was, now), = changes_since(path, 1)
        self.assertEqual((was, now), ("3 match points", "4 match points"))

    def test_list_is_the_record_and_is_not_compared(self):
        new = swap(self.s, "pen.minor", points_to_opponent=Points(4))
        path = release(new, 2, self.folder)  # the author listed nothing: the tool does not go looking
        self.assertEqual(read_release(path)[0].changes, ())

    def test_list_items_must_name_real_rows_and_fields(self):
        bad = ([{"row": "pen.nothing", "field": "points_to_opponent", "kind": "CHANGED", "sources": ["src.x108"]}],
               [{"row": "pen.major", "field": "colour", "kind": "CHANGED", "sources": ["src.x108"]}],
               [{"row": "pen.major", "field": None, "kind": "WITHDRAWN", "sources": ["src.x108"]}],
               [{"row": "pen.major", "field": None, "kind": "ADDED", "sources": ["src.x108"]}],
               [{"row": "pen.major", "field": "points_to_opponent", "kind": "CHANGED", "sources": ["src.none"]}])
        for listed in bad:
            with self.assertRaises(ReleaseError, msg=listed):
                release(self.s, 2, self.folder, listed)

    def test_withdrawn_id_is_never_reused(self):
        ids = ("cap.perch", "limit.pin-wait")
        gone = Season([r for r in self.s if r.id not in ids])
        listed = [{"row": i, "field": None, "kind": "WITHDRAWN", "sources": ["src.x110"]} for i in ids]
        release(gone, 2, self.folder, listed)
        with self.assertRaisesRegex(ReleaseError, "never reused"):
            release(self.s, 3, self.folder, [{"row": i, "field": None, "kind": "ADDED", "sources": ["src.x110"]}
                                             for i in ids])

    def test_changes_since_include_skipped_releases(self):
        two = swap(self.s, "pen.minor", points_to_opponent=Points(4))
        release(two, 2, self.folder, [{"row": "pen.minor", "field": "points_to_opponent", "kind": "CHANGED",
                                       "sources": ["src.x108"]}])
        three = swap(two, "pen.major", points_to_opponent=Points(8))
        path = release(three, 3, self.folder, [{"row": "pen.major", "field": "points_to_opponent",
                                                "kind": "CHANGED", "sources": ["src.x108"]}])
        self.assertEqual([c.row for _, c, _, _ in changes_since(path, 1)], ["pen.minor", "pen.major"])

    def test_edited_release_is_refused(self):
        body = json.loads(self.first.read_text(encoding="utf-8"))
        body["rows"][0]["label"] = "edited"
        self.first.write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaisesRegex(ReleaseError, "changed after"):
            read_release(self.first)

    def test_unfinished_source_blocks_release(self):
        x = self.s.get("src.x110")
        lonely = Source(id="src.x199", label="rule X199", key="X199", kind=x.kind, document=x.document, page=1,
                        quote="An uncited rule.", coverage=Coverage.COVERED)
        with self.assertRaisesRegex(ReleaseError, "X199: NOT_ENTERED"):
            release(plus(self.s, lonely), 1, self.folder / "b")


class CoverageReport(unittest.TestCase):
    def test_statuses(self):
        s = example()
        status = {r.key: r.status for r in report(s)}
        self.assertEqual(status["X105"], "GAP")
        self.assertEqual(status["X110"], "ENTERED")  # control
        out = swap(s, "src.x105", coverage=Coverage.OUT_NOT_A_RULE)
        out = Season([r for r in out if r.id != "gap.perch-height-points"])
        self.assertEqual({r.key: r.status for r in report(out)}["X105"], "OUTSIDE")

    def test_rule_cited_only_by_a_helper_row_is_not_entered(self):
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
        from game_model.cli import run
        out = run(["todo", "example"])
        self.assertIn("Numbered rules: ENTERED 21, GAP 1", out)
        self.assertIn("Other sources (sections, tables, figures, glossary, notes): ENTERED 1", out)

    def test_manual_rules_without_source(self):
        text = ("<!-- page 1 -->\n\nIntro\n\n**X101 First rule.** Words.\n\n**X999 \\*A rule nobody entered.** Words."
                "\n\nnot **X998** at a paragraph start\n\nX997 plain, not bold\n")
        self.assertEqual(rule_numbers_in(text), ["X101", "X999"])
        missing = [r.key for r in unfinished(report(example(), text))]
        self.assertEqual(missing, ["X999"])


if __name__ == "__main__":
    unittest.main()
