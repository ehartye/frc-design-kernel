"""The size check, beyond the defaults: a comparison that names the items and pieces it measures (a size of one tier
of a structure, or of one copy), zones and openings compared against their outlines, a whole against the union of its
parts' items, and every Dimension the check leaves out listed with its reason. All on the invented season."""

import tempfile
import unittest
from pathlib import Path

from game_model.geometry import read_geometry
from game_model.geometry_checks import check_geometry
from game_model.sizes import Dimension
from game_model.answer_places import field_side
from tests.game_model import geometry_yard as yard


def report(extracted: dict | None = None, authored: dict | None = None, season=None) -> dict:
    with tempfile.TemporaryDirectory() as d:
        geometry = read_geometry(yard.write_field(Path(d), extracted, authored))
    return check_geometry(season or yard.season(), geometry)


def size_problems(extracted: dict | None = None, authored: dict | None = None) -> str:
    return " ".join(str(p) for p in report(extracted, authored)["checks"]["sizes"]["problems"])


def compared(dimension: str) -> list[dict]:
    return [c for c in report()["checks"]["sizes"]["compared"] if c["dimension"] == dimension]


class NamedItemsAndPieces(unittest.TestCase):
    """H1-2: a comparison names the items and pieces it measures, and carries the drawings' tolerance."""

    def test_a_comparison_measures_only_the_pieces_it_names(self):
        """Catches a size measured on a whole item where the drawings give it for one piece (a tread, not the base
        under it): the step's 0.8 m width is measured on its tread (piece 1) and passes. Control: without `pieces`
        the base's 1.0 m is measured, 200 mm off, and fails."""
        self.assertEqual([(c["drawn"], c["status"]) for c in compared("dim.step-width")], [(0.8, "within")])
        au = yard.authored()
        del au["comparisons"][1]["pieces"]
        self.assertIn("dim.step-width", size_problems(None, au))  # control

    def test_a_comparison_measures_only_the_items_it_names(self):
        """Catches a size compared on copies the drawings do not give it for: only the named blue step is measured.
        Control: without `items` the red step, drawn 50 mm wider, is measured too and fails."""
        self.assertEqual([c["item"] for c in compared("dim.step-width")], ["thing.step blue 1"])
        au = yard.authored()
        del au["comparisons"][1]["items"]
        self.assertIn("thing.step red 1", size_problems(None, au))  # control

    def test_a_named_item_or_piece_that_is_not_there_fails(self):
        """Catches a comparison naming an item or a piece the record does not have (measuring nothing, so passing
        unseen): a [keys] problem for the item, a [sizes] problem for the piece. Control: the invented ones exist."""
        au = yard.authored()
        au["comparisons"][1]["items"] = [{"of": "thing.step", "alliance": "blue", "copy": 2}]
        self.assertTrue(any(str(p).startswith("[keys]") and "thing.step blue 2" in str(p)
                            for p in report(None, au)["problems"]))
        au = yard.authored()
        au["comparisons"][1]["pieces"] = [5]
        self.assertIn("piece 5", size_problems(None, au))
        self.assertEqual(report()["problems"], [])  # control

    def test_the_drawings_tolerance_is_used(self):
        """Catches the comparison's tolerance ignored (Decision 6): the bin height is compared within the stated
        10 mm, and the report says so. Control: the step's comparison states none, so 25.4 mm."""
        self.assertEqual({c["tolerance"] for c in compared("dim.bin-height")}, {0.01})
        self.assertEqual({c["tolerance"] for c in compared("dim.step-width")}, {0.0254})  # control


class ZonesOpeningsAndWholes(unittest.TestCase):
    """H1-9: zones and openings are compared against their outlines, a whole against its parts' items."""

    def test_a_zone_is_compared_against_its_outline(self):
        """Catches a zone's stated size never compared (a zone drawn the wrong size passes): the dock's 1 m width
        is compared on both copies. Control: the blue dock drawn 1.1 m wide fails."""
        self.assertEqual(sorted(c["item"] for c in compared("dim.dock-width")), ["zone.dock blue 1", "zone.dock red 1"])
        wide = yard.changed(yard.authored(), "items.1.pieces.0.plan", yard.box(5.0, 8.0, -4.0, -2.9))
        self.assertIn("dim.dock-width", size_problems(None, wide))  # control

    def test_an_opening_is_compared_against_its_outline(self):
        """Catches an opening's stated width or height above the carpet never compared: the hatch's 0.3 m width
        (across its vertical plane) and 0.2 m bottom are compared. Control: a hatch 50 mm wider fails."""
        self.assertEqual({c["drawn"] for c in compared("dim.hatch-width")}, {0.3})
        self.assertEqual({c["drawn"] for c in compared("dim.hatch-bottom")}, {0.2})
        au = yard.authored()
        hatch = next(i for i in au["items"] if i["of"] == "thing.bin-hatch" and i["alliance"] == "blue")
        hatch["outline"][1][1] = hatch["outline"][2][1] = 2.2
        self.assertIn("dim.hatch-width", size_problems(None, au))  # control

    def test_a_whole_is_compared_against_its_parts_items(self):
        """Catches a whole with no item of its own whose size is never compared: the lane's 1 m width is the union
        of its two lines' items, per alliance. Control: one line moved 50 mm out fails."""
        self.assertEqual(sorted((c["item"], c["drawn"]) for c in compared("dim.lane-width")),
                         [("thing.lane blue 1 (its parts)", 1.0), ("thing.lane red 1 (its parts)", 1.0)])
        au = yard.authored()
        line = next(i for i in au["items"] if i["of"] == "thing.lane-line" and i["alliance"] == "blue")
        line["pieces"][0]["plan"] = yard.box(0.5, 1.5, -3.05, -3.0)
        self.assertIn("dim.lane-width", size_problems(None, au))  # control

    def test_every_dimension_left_out_is_listed_with_its_reason(self):
        """Catches a size the check skips silently: every Dimension of a field thing or zone is either compared or
        listed under skipped with a reason (a DIAMETER, a reference with no items). Control: a Dimension added to
        the season shows up in one of the two."""
        sizes = report()["checks"]["sizes"]
        skipped = {s["dimension"]: s["reason"] for s in sizes["skipped"]}
        self.assertIn("DIAMETER", skipped["dim.marker-diameter"])
        self.assertIn("no item", skipped["dim.bin-to-perch"])
        seen = skipped.keys() | {c["dimension"] for c in sizes["compared"]}
        season = yard.season()
        field = {d.id for d in season.of_type(Dimension) if field_side(d.of)}
        self.assertEqual(field - seen, set())
        self.assertIn("dim.marker-diameter", field)  # control: the listing covers a size the check cannot compare


if __name__ == "__main__":
    unittest.main()
