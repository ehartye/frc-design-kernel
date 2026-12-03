"""field.geometry entries that can be told apart (H1-5), the CAD file they came from (H1-6), and geometry that does not
fit its season answered as not stated, so `check` and the rest of the answers still run (H1-12). Invented season."""

import json
import tempfile
import unittest
from pathlib import Path

from game_model import Season
from game_model.answers import answers
from game_model.cli import run
from game_model.geometry import read_geometry
from game_model.geometry_checks import check_geometry
from game_model.snapshots import read_snapshot
from tests.game_model import geometry_yard as yard


def geometry_answer(extracted: dict | None = None, authored: dict | None = None) -> dict:
    with tempfile.TemporaryDirectory() as d:
        return answers(read_snapshot(yard.write_season(Path(d), extracted=extracted, authored=authored)))["field"][
            "geometry"]


def without(*ids: str) -> Season:
    """The invented season less some rows (none that others point at)."""
    return Season([r for r in yard.season() if r.id not in ids])


class EntriesAreToldApart(unittest.TestCase):
    def test_unnamed_parts_are_told_apart_by_their_stated_sizes(self):
        """Catches two unnamed parts of one whole (the bin's mouth and its hatch: both OPENINGs, part of the bin,
        each alliance's copy 1) answered alike: each entry carries the sizes the season states for its row, so the
        hatch says its width and the mouth says none. Control: the bin's entry carries none either."""
        openings = [e for e in geometry_answer()["items"]
                    if e["kind"] == "OPENING" and e["alliance"] == "BLUE" and "part_of" in e["of"]]
        self.assertEqual(len(openings), 2)
        self.assertEqual(sorted(len(e["stated"]) for e in openings), [0, 2])
        hatch = next(e for e in openings if e["stated"])
        self.assertEqual(sorted(s["measure"] for s in hatch["stated"]), ["BOTTOM_ABOVE", "WIDTH"])
        self.assertEqual(hatch["stated"][0]["value"]["nominal"]["q"], "Length")
        self.assertNotEqual(openings[0]["of"] | {"x": openings[0]["stated"]},
                            openings[1]["of"] | {"x": openings[1]["stated"]})
        bin_ = next(e for e in geometry_answer()["items"] if e["of"].get("term") == "bin" and e["alliance"] == "BLUE")
        self.assertEqual(bin_["stated"][0]["measure"], "HEIGHT")
        self.assertNotIn("of", bin_["stated"][0])  # the row is the entry's own: not named again

    def test_geometry_refuses_entries_whose_names_coincide(self):
        """Catches a season whose geometry answers two rows alike (same reference, alliance, copy, kind and stated
        sizes): with the hatch's sizes left out of the season, `geometry` fails, naming both rows. Control: with
        them, it passes."""
        with tempfile.TemporaryDirectory() as d:
            geometry = read_geometry(yard.write_field(Path(d)))
        found = [str(p) for p in check_geometry(without("dim.hatch-width", "dim.hatch-bottom"), geometry)["problems"]]
        names = [p for p in found if "thing.bin-hatch" in p and "thing.bin-mouth" in p]
        self.assertTrue(names and all(p.startswith("[keys]") for p in names), found)
        self.assertEqual(check_geometry(yard.season(), geometry)["problems"], [])  # control


class CadIdentity(unittest.TestCase):
    def test_the_answer_names_the_cad_file(self):
        """Catches geometry answered with no word of the CAD file it was drawn from (F10): field.geometry.cad is the
        extraction's url, file and sha256. Control: another file's hash gives another answer."""
        cad = yard.extracted()["cad"]
        self.assertEqual(geometry_answer()["cad"], {k: cad[k] for k in ("url", "file", "sha256")})
        other = yard.changed(yard.extracted(), "cad.sha256", "1" * 64)
        self.assertEqual(geometry_answer(other)["cad"]["sha256"], "1" * 64)  # control


class GeometryThatDoesNotFit(unittest.TestCase):
    def test_an_unknown_row_answers_not_stated_and_check_still_runs(self):
        """Catches one bad item breaking `check` and the whole answers document: an item naming no row of the season
        answers field.geometry as not stated, with a reason that names `geometry`, while the other families are
        answered and `check` runs its row checks. Control: `geometry` itself still refuses it."""
        bad = yard.changed(yard.extracted(), "items.0.of", "zone.no-such-zone")
        with tempfile.TemporaryDirectory() as d:
            snap = yard.write_season(Path(d), extracted=bad)
            doc = answers(read_snapshot(snap))
            self.assertIn("`geometry`", doc["field"]["geometry"]["not_stated"])
            self.assertIn("zone.no-such-zone", doc["field"]["geometry"]["not_stated"])
            self.assertTrue(doc["field"]["zones"])
            self.assertIn("rows loaded", run(["check", str(snap)]))
            self.assertEqual(run(["geometry", str(snap)]).status, 3)  # control

    def test_a_malformed_record_answers_not_stated(self):
        """Catches a record that cannot be read breaking the answers: field.geometry is not stated, naming
        `geometry` and the file. Control: the well-formed record is answered."""
        bad = yard.changed(yard.extracted(), "schema", "other@1")
        said = geometry_answer(bad)["not_stated"]
        self.assertIn("`geometry`", said)
        self.assertIn("extracted.json", said)
        self.assertIn("items", geometry_answer())  # control

    def test_the_report_holds_the_answer_only_when_it_fits(self):
        """Catches a report that answers geometry naming rows the season lacks: `geometry --json` holds null for
        the answer then. Control: the clean record's report holds it."""
        with tempfile.TemporaryDirectory() as d:
            snap = yard.write_season(Path(d), extracted=yard.changed(yard.extracted(), "items.0.of", "thing.nothing"))
            self.assertIsNone(json.loads(run(["geometry", str(snap), "--json"]))["geometry"])
            yard.write_field(snap.parent / "field")
            self.assertIn("items", json.loads(run(["geometry", str(snap), "--json"]))["geometry"])  # control


if __name__ == "__main__":
    unittest.main()
