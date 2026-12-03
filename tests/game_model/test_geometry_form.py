"""The record's form, tightened: headings in (-180, 180] (H1-10), a zone with no top written as null (H1-16), and
outlines that cross themselves refused, the boundary's too (H1-18). Invented record."""

import json
import math
import tempfile
import unittest
from pathlib import Path

from game_model.explain import explain_type
from game_model.geometry import GeometryError, convex, half_turn, read_geometry
from game_model.geometry_checks import check_geometry
from game_model.vocab import Blank
from tests.game_model import geometry_yard as yard
from tests.game_model.test_geometry_names import geometry_answer

PENTAGRAM = [[math.cos(math.radians(90 + 144 * k)), math.sin(math.radians(90 + 144 * k))] for k in range(5)]


def refused(extracted: dict | None = None, authored: dict | None = None) -> str:
    with tempfile.TemporaryDirectory() as d:
        try:
            read_geometry(yard.write_field(Path(d), extracted, authored))
        except GeometryError as e:
            return str(e)
    return ""


class Headings(unittest.TestCase):
    def test_an_authored_heading_outside_the_range_is_refused(self):
        """Catches one direction written two ways (270 and -90, 180 and -180) in authored items and landmarks:
        a heading outside (-180, 180] is refused, naming the place. Control: 180 and -90 are read."""
        au = yard.authored()
        au["items"].append({"of": "thing.marker", "alliance": "none", "copy": 9, "kind": "pose",
                            "source": {"cited": ["src.x102"]}, "at": [0.0, 0.0, 0.5], "heading": 270.0, "pitch": 0.0})
        self.assertRegex(refused(None, au), r"authored.json items\[\d+\].heading")
        self.assertRegex(refused(None, yard.changed(yard.authored(), "landmarks.0.heading", -180.0)),
                         r"landmarks\[0\].heading")
        au["items"][-1]["heading"] = -90.0
        self.assertEqual(refused(None, au), "")  # control
        self.assertEqual(refused(None, yard.changed(yard.authored(), "landmarks.0.heading", 180.0)), "")

    def test_a_half_turn_stays_in_the_range(self):
        """Catches the control writing headings outside the range: 0 turns to 180 and 180 to 0, never -180 or 360.
        Control: the meanings state the range."""
        with tempfile.TemporaryDirectory() as d:
            turned = half_turn(read_geometry(yard.write_field(Path(d))))
        self.assertEqual({i.heading for i in turned.items if not isinstance(i.heading, Blank)}, {0.0, 180.0})
        self.assertIn("(-180, 180]", explain_type("GeometryItem"))  # control
        self.assertIn("(-180, 180]", explain_type("Landmark"))


class UnboundedTop(unittest.TestCase):
    def test_a_zone_with_no_top_is_written_null(self):
        """Catches an unbounded zone given a made-up top (10 m) because the form has no word for none: a band's top
        may be null, read as no top, answered as null, and its height is listed as not compared. Control: a null
        bottom is refused."""
        au = yard.changed(yard.authored(), "items.1.pieces.0.band", [0.0, None])
        dock = next(e for e in geometry_answer(None, au)["items"]
                    if e["of"].get("term") == "dock zone" and e["alliance"] == "BLUE")
        self.assertEqual(dock["pieces"][0]["band"], [0.0, None])
        json.dumps(geometry_answer(None, au), allow_nan=False)  # no Infinity in the document
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(check_geometry(yard.season(), read_geometry(yard.write_field(Path(d), None, au)))
                             ["problems"], [])
        self.assertRegex(refused(None, yard.changed(yard.authored(), "items.1.pieces.0.band", [None, 1.0])),
                         r"items\[1\].pieces\[0\].band")  # control

    def test_the_opening_meaning_covers_a_plane_crossed(self):
        """Catches a kind whose meaning leaves out a plane a person's reach or a robot crosses (a zone's edge a rule
        tests), so an author would not use it there. Control: the other kinds do not say it."""
        self.assertIn("reach", explain_type("GeometryKind.OPENING"))
        self.assertNotIn("reach", explain_type("GeometryKind.SHAPE"))  # control


class Outlines(unittest.TestCase):
    def test_a_self_crossing_outline_is_not_convex(self):
        """Catches a star (every corner turning the same way, but twice round) taken as convex. Control: a regular
        pentagon is convex."""
        self.assertFalse(convex(tuple(tuple(c) for c in PENTAGRAM)))
        pentagon = [[math.cos(math.radians(90 + 72 * k)), math.sin(math.radians(90 + 72 * k))] for k in range(5)]
        self.assertTrue(convex(tuple(tuple(c) for c in pentagon)))  # control

    def test_a_boundary_that_crosses_itself_is_refused(self):
        """Catches a boundary drawn as a bow tie (two sides crossing) read as the field: refused, naming the
        boundary. Control: a boundary with a notch (not convex, but simple) is read."""
        bow = [[-8.0, -4.0], [8.0, 4.0], [8.0, -4.0], [-8.0, 4.0]]
        self.assertRegex(refused(None, yard.changed(yard.authored(), "boundary", bow)), "boundary")
        notch = [[-8.0, -4.0], [8.0, -4.0], [8.0, 4.0], [0.0, 3.0], [-8.0, 4.0]]
        self.assertEqual(refused(None, yard.changed(yard.authored(), "boundary", notch)), "")  # control

    def test_a_star_piece_is_refused(self):
        """Catches a self-crossing piece read as one convex piece. Control: the invented pieces read."""
        self.assertRegex(refused(yard.changed(yard.extracted(), "items.0.pieces.0.plan", PENTAGRAM)), "convex")
        self.assertEqual(refused(), "")  # control


if __name__ == "__main__":
    unittest.main()
