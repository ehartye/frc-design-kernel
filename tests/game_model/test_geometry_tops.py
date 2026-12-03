"""Round 2: tops a season leaves open (H2-5), comparisons that must each measure something (H2-4), notes kept when an
authored setting joins an extracted item (H2-8), short reasons for a size measured from a Copy (H2-9), and the source
meanings (H2-10). Invented season."""

import tempfile
import unittest
from pathlib import Path

from game_model import Copy, Length, Measure, Side
from game_model.explain import explain_type
from game_model.geometry import read_geometry
from game_model.geometry_checks import check_geometry
from tests.game_model import geometry_yard as yard
from tests.game_model.helpers import plus, swap
from tests.game_model.test_geometry_names import geometry_answer


def found(extracted: dict | None = None, authored: dict | None = None, season=None) -> list[str]:
    with tempfile.TemporaryDirectory() as d:
        geometry = read_geometry(yard.write_field(Path(d), extracted, authored))
    return [str(p) for p in check_geometry(season or yard.season(), geometry)["problems"]]


def item(doc: dict, of: str, alliance: str = "blue") -> dict:
    return next(i for i in doc["items"] if i["of"] == of and i["alliance"] == alliance)


class OpenTops(unittest.TestCase):
    """H2-5: a top the season leaves UNBOUNDED or NOT_STATED is null, never a stand-in number."""

    def test_an_unbounded_zone_drawn_with_a_top_fails(self):
        """Catches a stand-in number for a top the season says has none: the dock (UNBOUNDED) drawn up to 10 m is a
        [keys] problem naming it. Control: written null, it passes."""
        au = yard.authored()
        item(au, "zone.dock")["pieces"][0]["band"] = [0.0, 10.0]
        self.assertTrue(any(p.startswith("[keys]") and "zone.dock" in p and "UNBOUNDED" in p for p in found(None, au)))
        self.assertEqual(found(), [])  # control

    def test_a_null_top_is_allowed_where_the_season_states_none(self):
        """Catches a null top refused where the season leaves the top NOT_STATED (the start zone), so a stand-in
        would be needed. Control: a number there (a top the drawings give) is allowed too."""
        self.assertIsNone(item(yard.authored(), "zone.start")["pieces"][0]["band"][1])
        self.assertEqual(found(), [])
        au = yard.authored()
        item(au, "zone.start")["pieces"][0]["band"] = [0.0, 2.0]
        self.assertEqual(found(None, au), [])  # control

    def test_a_null_top_where_the_season_states_one_or_on_a_structure_fails(self):
        """Catches a null top on a zone whose top the season states (it must be drawn), or on a structure (which
        always has a top): each a [keys] problem. Control: the invented record passes."""
        stated = swap(yard.season(), "zone.start", top=Length(2))
        self.assertTrue(any("zone.start" in p and p.startswith("[keys]") for p in found(season=stated)))
        ex = yard.changed(yard.extracted(), "items.0.pieces.0.band", [0.0, None])
        self.assertTrue(any("thing.bin" in p and p.startswith("[keys]") for p in found(ex)))
        self.assertEqual(found(), [])  # control

    def test_an_unbounded_plane_runs_up_without_end(self):
        """Catches an unbounded plane cut off at a stand-in height: an OPENING's corner may have z null, and the gate
        plane (UNBOUNDED) is answered with null upper corners. Control: the plane cut at 2 m fails, and a FEATURE's
        opening with a null corner fails too."""
        plane = next(e for e in geometry_answer()["items"]
                     if e["of"].get("term") == "gate plane" and e["alliance"] == "BLUE")
        self.assertEqual([c[2] for c in plane["outline"]], [0.0, 0.0, None, None])
        au = yard.authored()
        for c in item(au, "zone.gate-plane")["outline"][2:]:
            c[2] = 2.0
        self.assertTrue(any("zone.gate-plane" in p for p in found(None, au)))  # control
        au = yard.authored()
        item(au, "thing.bin-hatch")["outline"][2][2] = None
        self.assertTrue(any("thing.bin-hatch" in p for p in found(None, au)))

    def test_the_meanings_say_how_open_tops_are_written(self):
        """Catches meanings that leave an author to invent a stand-in: PlanPiece.band says an UNBOUNDED or
        NOT_STATED top is null, and OPENING says how an unbounded plane is written. Control: SHAPE says neither."""
        self.assertIn("NOT_STATED", explain_type("PlanPiece.band"))
        self.assertIn("UNBOUNDED", explain_type("PlanPiece.band"))
        self.assertIn("null", explain_type("GeometryKind.OPENING"))
        self.assertNotIn("null", explain_type("GeometryKind.SHAPE"))  # control


class Comparisons(unittest.TestCase):
    """H2-4: one comparison per Dimension, and each one measures something."""

    def test_two_comparisons_for_one_dimension_fail(self):
        """Catches a second comparison silently replacing the first (a 5 m tolerance slipped in): a [sizes]
        problem naming the Dimension. Control: one comparison passes."""
        au = yard.authored()
        au["comparisons"].append({"dimension": "dim.bin-height", "tolerance": 5.0, "cited": ["src.x102"]})
        self.assertTrue(any(p.startswith("[sizes] dim.bin-height") and "two comparisons" in p for p in found(None, au)))
        self.assertEqual(found(), [])  # control

    def test_a_comparison_that_measures_nothing_fails(self):
        """Catches a comparison on a Dimension the check skips (a DIAMETER) or never compares (a piece's size): a
        [sizes] problem naming it. Control: the invented comparisons each measure something."""
        for dim in ("dim.marker-diameter", "dim.crate-side"):
            with self.subTest(dimension=dim):
                au = yard.authored()
                au["comparisons"].append({"dimension": dim, "cited": ["src.x102"]})
                self.assertTrue(any(p.startswith(f"[sizes] {dim}") and "compares nothing" in p
                                    for p in found(None, au)))
        self.assertEqual(found(), [])  # control


class JoinedSettings(unittest.TestCase):
    """H2-8: an authored setting joined onto an extracted item keeps every note."""

    def test_both_notes_and_the_settings_note_reach_the_answers(self):
        """Catches the authored note lost when its setting joins the extracted item: the item's trace keeps the
        extracted note, and the joined setting carries the authored one. Control: the extracted setting has none."""
        ex, au = yard.extracted(), yard.authored()
        gate = next(i for i in ex["items"] if i["of"] == "thing.gate" and i["alliance"] == "blue")
        opened = gate["configurations"].pop("open")
        au["items"].append({"of": "thing.gate", "alliance": "blue", "copy": 1, "kind": "shape",
                            "note": "turned by hand; the hinge is approximate",
                            "configurations": {"open": {**opened, "source": {"cited": ["src.x102"]}}}})
        entry = next(e for e in geometry_answer(ex, au)["items"]
                     if e["of"].get("term") == "gate" and e["alliance"] == "BLUE")
        self.assertEqual(entry["trace"]["note"], "two settings")
        self.assertEqual(entry["configurations"]["open"]["trace"]["note"], "turned by hand; the hinge is approximate")
        self.assertNotIn("trace", entry["configurations"]["closed"])  # control


class Wording(unittest.TestCase):
    def test_a_reason_names_a_copy_by_its_row_and_side(self):
        """Catches a skipped size's reason printing a Copy's whole object: a TOP_ABOVE measured from the step names
        'thing.step' and its side, in a short line. Control: a TOP_ABOVE from the carpet is compared, not skipped."""
        season = yard.season()
        above = yard._size("dim.marker-over-step", season.get("thing.marker"), Measure.TOP_ABOVE, "0.5",
                           Copy(of=season.get("thing.step"), side=Side.ANY))
        with tempfile.TemporaryDirectory() as d:
            geometry = read_geometry(yard.write_field(Path(d)))
        report = check_geometry(plus(season, above), geometry)["checks"]["sizes"]
        reason = next(s["reason"] for s in report["skipped"] if s["dimension"] == "dim.marker-over-step")
        self.assertIn("thing.step (ANY)", reason)
        self.assertLess(len(reason), 120)
        self.assertIn("dim.perch-top", {c["dimension"] for c in report["compared"]})  # control

    def test_the_source_meanings_allow_both(self):
        """Catches a meaning that says an item's source is CAD parts or cited sources, never both, which a joined
        moving structure contradicts. Control: the field meanings still say what each list holds."""
        self.assertIn("both for a moving structure with an authored setting", explain_type("ItemSource"))
        self.assertIn("both for a moving structure with an authored setting", explain_type("GeometryItem.source"))
        self.assertIn("CAD", explain_type("ItemSource.cad_parts"))  # control


if __name__ == "__main__":
    unittest.main()
