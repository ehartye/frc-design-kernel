"""Round 2, H2-1 support: a whole is measured on its physical parts only (Things, never Zones that are part of it), and
a comparison may skip a Dimension with a stated reason. Invented season."""

import tempfile
import unittest
from pathlib import Path

from game_model import Belonging, Blank, Count, Thing, ThingKind, Unbounded, Zone, ZoneForm
from game_model.geometry import GeometryError, read_geometry
from game_model.geometry_checks import check_geometry
from tests.game_model import geometry_yard as yard
from tests.game_model.helpers import plus


def sizes(extracted: dict | None = None, authored: dict | None = None, season=None) -> dict:
    with tempfile.TemporaryDirectory() as d:
        geometry = read_geometry(yard.write_field(Path(d), extracted, authored))
    return check_geometry(season or yard.season(), geometry)


def with_lane_part(kind: str) -> tuple:
    """The invented season with one more part of the lane, a Zone or a Thing, and the record with an item for it
    far down the field (a zone a rule draws across the field, or a physical part)."""
    season = yard.season()
    src, lane = season.get("src.x102"), season.get("thing.lane")
    common = dict(id="zone.lane-run" if kind == "zone" else "thing.lane-run", label="lane run", term="lane run",
                  sources=(src,), belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(lane,))
    part = Zone(form=ZoneForm.VOLUME, top=Unbounded.UNBOUNDED, tape=Blank.NOT_STATED, **common) if kind == "zone" \
        else Thing(kind=ThingKind.MARKING, **common)
    au = yard.authored()
    for alliance, sign in (("blue", 1), ("red", -1)):
        plan = yard.box(*sorted((sign * 0.5, sign * 1.5)), *sorted((sign * -3.0, sign * 3.0)))
        au["items"].append({**yard._zone(common["id"], alliance, plan, None if kind == "zone" else 0.002)})
    return plus(season, part), au


class PhysicalPartsOnly(unittest.TestCase):
    def test_a_whole_is_measured_on_its_things_not_its_zones(self):
        """Catches a zone that is part of a whole (a space a rule draws across the field) taken into the whole's
        union, so its size fails by metres: the lane's 1 m width is still measured on its two lines. Control: the
        same part as a physical Thing is taken in, and the lane fails."""
        season, au = with_lane_part("zone")
        report = sizes(None, au, season)
        self.assertEqual(report["problems"], [])
        self.assertEqual({c["drawn"] for c in report["checks"]["sizes"]["compared"]
                          if c["dimension"] == "dim.lane-width"}, {1.0})
        season, au = with_lane_part("thing")
        self.assertTrue(any("dim.lane-width" in str(p) for p in sizes(None, au, season)["problems"]))  # control


class SkippedByAComparison(unittest.TestCase):
    def test_a_comparison_skips_a_dimension_with_its_reason(self):
        """Catches a Dimension the record cannot measure as drawn (measured from a face it does not hold) that an
        author can neither leave out nor explain: `skip` with a reason lists it under skipped, with that reason,
        and it is not compared or listed. Control: without the skip, the same Dimension is compared."""
        au = yard.authored()
        why = "the drawings measure it from a face the record does not hold"
        au["comparisons"].append({"dimension": "dim.bin-width", "skip": why})
        report = sizes(None, au)
        self.assertEqual(report["problems"], [])
        found = report["checks"]["sizes"]
        self.assertIn({"dimension": "dim.bin-width", "measure": "WIDTH", "reason": why, "by": "comparison"},
                      found["skipped"])
        self.assertNotIn("dim.bin-width", {c["dimension"] for c in found["compared"]})
        self.assertIn("dim.bin-width", {c["dimension"] for c in sizes()["checks"]["sizes"]["compared"]})  # control

    def test_a_skip_needs_a_reason_and_nothing_else(self):
        """Catches a skip with no reason (an unexplained hole in the check), or one that also gives a tolerance,
        items or pieces it would never use: each is refused, naming the place. Control: a skip with a reason
        reads."""
        for extra in ({"skip": ""}, {"skip": "  "}, {"skip": "why", "tolerance": 0.01},
                      {"skip": "why", "pieces": [0]}):
            with self.subTest(extra=extra):
                au = yard.authored()
                au["comparisons"].append({"dimension": "dim.bin-width", **extra})
                with self.assertRaisesRegex(GeometryError, r"comparisons\[2\]"):
                    sizes(None, au)
        au = yard.authored()
        au["comparisons"].append({"dimension": "dim.bin-width", "skip": "why"})
        self.assertEqual(sizes(None, au)["problems"], [])  # control
        au["comparisons"][-1]["dimension"] = "dim.crate-side"  # a piece's size: the check never compares it
        self.assertTrue(any(str(p).startswith("[sizes] dim.crate-side") for p in sizes(None, au)["problems"]))

    def test_a_listing_of_a_skipped_dimension_fails(self):
        """Catches a nominal difference kept for a Dimension a comparison skips (it lists a comparison that never
        runs): a [sizes] problem. Control: the invented listing of a compared Dimension passes."""
        au = yard.authored()
        au["comparisons"].append({"dimension": "dim.perch-top", "skip": "measured from a face the record lacks"})
        self.assertTrue(any(str(p).startswith("[sizes] dim.perch-top") for p in sizes(None, au)["problems"]))
        self.assertEqual(sizes()["problems"], [])  # control


if __name__ == "__main__":
    unittest.main()
