"""A season's field geometry (seasons/YEAR/field/: extracted.json and authored.json) read together, checked against the
season (keys, coverage, stated Locations, identity), its sizes against the stated Dimensions and its orientation against
an asymmetric reference; and the `geometry` command. All on an invented season and record (geometry_yard)."""

import json
import tempfile
import unittest
from pathlib import Path

from game_model.cli import Stop, run
from game_model.geometry import (NO_GEOMETRY, NOMINAL_REASON, GeometryError, half_turn, read_geometry,
                                 season_geometry)
from game_model.geometry_checks import check_geometry
from game_model.geometry_types import GeometryKind
from game_model.snapshots import read_snapshot
from game_model.vocab import Alliance, Blank
from tests.game_model import geometry_yard as yard


def problems(extracted: dict | None = None, authored: dict | None = None) -> list[str]:
    """The problems check_geometry finds in a record written from these documents, for the invented season."""
    with tempfile.TemporaryDirectory() as d:
        geometry = read_geometry(yard.write_field(Path(d), extracted, authored))
    return [str(p) for p in check_geometry(yard.season(), geometry)["problems"]]


def refused(extracted: dict | None = None, authored: dict | None = None) -> str:
    """The reader's refusal of a record written from these documents ("" when it reads)."""
    with tempfile.TemporaryDirectory() as d:
        try:
            read_geometry(yard.write_field(Path(d), extracted, authored))
        except GeometryError as e:
            return str(e)
    return ""


def checks(found: list[str]) -> set[str]:
    """The names of the checks that found these problems ("[keys] ...": keys)."""
    return {p[1:p.index("]")] for p in found}


class Reading(unittest.TestCase):
    """The two files are read together as one geometry, in the field frame, keyed by row id, alliance and copy."""

    def test_both_files_read_as_one_geometry(self):
        """Catches an item of either file lost, an authored item standing in for a skipped one not merged, or a
        coordinate read from the wrong key: the invented record reads every item of both files once, with its kind,
        key and numbers. Control: a record with one item fewer reads one item fewer."""
        with tempfile.TemporaryDirectory() as d:
            geometry = read_geometry(yard.write_field(Path(d)))
        keys = [(i.of, i.alliance, i.copy) for i in geometry.items]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len(keys), len(yard.extracted()["items"]) + len(yard.authored()["items"]))
        vault = geometry.item("thing.vault", Alliance.BLUE, 1)
        self.assertEqual(vault.source.cited, ("src.x119",))
        marker = geometry.item("thing.marker", Blank.NOT_APPLICABLE, 2)
        self.assertEqual((marker.kind, marker.at, marker.heading), (GeometryKind.POSE, (7.9, -2.0, 0.5), 180.0))
        gate = geometry.item("thing.gate", Alliance.RED, 1)
        self.assertEqual([c.name for c in gate.configurations], ["closed", "open"])
        mouth = geometry.item("thing.bin-mouth", Alliance.BLUE, 1)
        self.assertEqual((mouth.kind, mouth.through), (GeometryKind.OPENING, (0.0, 0.0, -1.0)))
        self.assertEqual(geometry.boundary[1], (8.0, -4.0))
        self.assertEqual((geometry.year, geometry.manuals), (2000, tuple(yard.authored()["identity"]["manuals"])))
        fewer = yard.extracted()
        fewer["items"].pop()
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(len(read_geometry(yard.write_field(Path(d), fewer)).items), len(keys) - 1)  # control

    def test_no_field_files_is_no_geometry(self):
        """Catches a season with no field folder, or an empty one, read as an error or as an empty record: there is
        no geometry (None). Control: a folder with only one of the two files is refused, naming the missing one."""
        self.assertIsNone(read_geometry(None))
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(read_geometry(Path(d)))
            self.assertIsNone(read_geometry(Path(d) / "absent"))
            (Path(d) / "authored.json").write_text(json.dumps(yard.authored()), encoding="utf-8")
            with self.assertRaisesRegex(GeometryError, "extracted.json"):
                read_geometry(Path(d))  # control

    def test_a_season_finds_its_field_folder(self):
        """Catches a season file or snapshot that does not find the field folder beside it (YEAR/field next to
        YEAR/snapshot.json): its geometry reads. Control: the same snapshot with no field folder has none."""
        with tempfile.TemporaryDirectory() as d:
            snap = yard.write_season(Path(d))
            self.assertIsNotNone(season_geometry(read_snapshot(snap)))
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(season_geometry(read_snapshot(yard.write_season(Path(d), with_field=False))))  # control

    def test_a_malformed_record_is_refused_naming_where(self):
        """Catches a record read although it is malformed (a misspelt key, another schema, a concave piece, a band
        upside down, a pose with no heading, an opening whose direction lies in its plane, two items with one key):
        each is refused, naming the file and the place. Control: the invented record reads."""
        self.assertEqual(refused(), "")  # control
        ex, au = yard.extracted(), yard.authored()
        cases = {
            "unknown key": (yard.changed(ex, "items.0.colour", "red"), None, r"extracted.json items\[0\].*colour"),
            "schema": (yard.changed(ex, "schema", "other@1"), None, "extracted.json.*schema"),
            "authored schema": (None, yard.changed(au, "schema", "other@1"), "authored.json.*schema"),
            "concave": (yard.changed(ex, "items.0.pieces.0.plan", [[0, 0], [2, 0], [1, 0.2], [1, 2]]), None,
                        r"items\[0\].*convex"),
            "band": (yard.changed(ex, "items.0.pieces.0.band", [1.0, 0.5]), None, r"items\[0\].*band"),
            "pose": (yard.changed(ex, "items.9.heading", None), None, r"items\[9\].*heading"),
            "opening": (None, yard.changed(au, "items.7.through", [1.0, 0.0, 0.0]), r"items\[7\].*through"),
            "units": (yard.changed(ex, "units", {"length": "mm", "angle": "deg"}), None, "units"),
            "two items, one key": (None, yard.changed(au, "items.1.of", "zone.start"),
                                   r"zone.start red 1.*twice|zone.start blue 1.*twice"),
        }
        self.assertEqual(ex["items"][9]["kind"], "pose")
        self.assertEqual(au["items"][7]["kind"], "opening")
        for name, (e, a, pattern) in cases.items():
            with self.subTest(case=name):
                self.assertRegex(refused(e, a), pattern)

    def test_half_turn_turns_every_coordinate(self):
        """Catches a half turn that misses a coordinate (a configuration, a heading, an opening's direction, the
        boundary) or moves the reference: every position goes to (-x, -y), headings turn 180 degrees, the
        landmarks stay. Control: turned twice, the record is the same again."""
        with tempfile.TemporaryDirectory() as d:
            geometry = read_geometry(yard.write_field(Path(d)))
        turned = half_turn(geometry)
        marker = turned.item("thing.marker", Blank.NOT_APPLICABLE, 1)
        self.assertEqual((marker.at, marker.heading), ((-7.9, -1.0, 0.5), 0.0))
        gate = turned.item("thing.gate", Alliance.BLUE, 1)
        self.assertEqual(gate.configurations[0].pieces[0].plan[0], (-7.0, 1.0))
        self.assertEqual(turned.item("thing.bin-mouth", Alliance.BLUE, 1).outline[0], (-5.5, -1.4, 0.9))
        self.assertEqual(turned.landmarks, geometry.landmarks)
        self.assertEqual(half_turn(turned), geometry)  # control


class Validation(unittest.TestCase):
    """Criterion 4: the keys name rows the season has; every structure and zone has an item or a reason; stated
    Locations agree; the identity is the season's."""

    def test_the_invented_record_is_clean(self):
        """Catches a check that fails a correct record: the invented record has no problem, and the report says what
        each check looked at. Control: the controls below each find their problem in a copy of this record."""
        with tempfile.TemporaryDirectory() as d:
            report = check_geometry(yard.season(), read_geometry(yard.write_field(Path(d))))
        self.assertEqual([str(p) for p in report["problems"]], [])
        self.assertEqual(report["checks"]["locations"]["compared"], 4)
        self.assertEqual(report["checks"]["coverage"]["with_reason"], 8)
        self.assertTrue(report["checks"]["orientation"]["half_turn_fails"])

    def test_an_unknown_id_fails(self):
        """Catches an item, reason, landmark, citation or size entry keyed to a row the season does not have, or to a
        row of the wrong type: each is a [keys] problem naming the id. Control: the clean record has none."""
        au = yard.authored()
        cases = {"item": (yard.changed(yard.extracted(), "items.0.of", "thing.nothing"), None, "thing.nothing"),
                 "reason": (None, yard.changed(au, "reasons.0.of", "thing.nothing"), "thing.nothing"),
                 "cited": (None, yard.changed(au, "items.1.source.cited", ["src.none"]), "src.none"),
                 "dimension": (None, yard.changed(au, "nominal_differences.0.dimension", "src.x102"), "src.x102"),
                 "landmark": (None, yard.changed(au, "landmarks.0.cited", ["thing.bin"]), "thing.bin"),
                 "robot part": (yard.changed(yard.extracted(), "items.0.of", "thing.battery"), None, "thing.battery")}
        for name, (e, a, ident) in cases.items():
            with self.subTest(case=name):
                found = problems(e, a)
                self.assertIn("keys", checks(found), found)
                self.assertTrue(any(ident in p for p in found if p.startswith("[keys]")), found)
        self.assertEqual(problems(), [])  # control

    def test_an_alliance_that_does_not_fit_the_row_fails(self):
        """Catches an item of a shared row given to one alliance, or an alliance's row given to none: a [keys]
        problem. Control: the clean record's alliances fit."""
        found = problems(yard.changed(yard.extracted(), "items.0.alliance", "none"))
        self.assertIn("keys", checks(found))
        self.assertIn("keys", checks(problems(yard.changed(yard.extracted(), "items.9.alliance", "blue"))))
        self.assertEqual(problems(), [])  # control

    def test_a_configuration_named_by_a_row_id_fails(self):
        """Catches a configuration named by a row id, which the answers would then print: a [keys] problem.
        Control: the clean record's configurations are named in words."""
        ex = yard.extracted()
        gate = next(i for i in ex["items"] if i["of"] == "thing.gate")
        gate["configurations"]["ach.on-perch"] = gate["configurations"].pop("open")
        self.assertIn("keys", checks(problems(ex)))
        self.assertEqual(problems(), [])  # control

    def test_a_structure_or_zone_with_neither_item_nor_reason_fails(self):
        """Catches a fixed or moving structure or a zone left out of the geometry with no word: a [coverage]
        problem naming it; and one with both an item and a reason. Control: given a reason, it passes."""
        au = yard.authored()
        au["reasons"] = [r for r in au["reasons"] if r["of"] != "thing.floor"]
        found = problems(None, au)
        self.assertEqual(checks(found), {"coverage"})
        self.assertIn("thing.floor", found[0])
        au["items"] = [i for i in au["items"] if i["of"] != "zone.start"]
        self.assertIn("zone.start", " ".join(problems(None, au)))
        both = yard.authored()
        both["reasons"].append({"of": "thing.gate", "reason": "no reason"})
        self.assertIn("thing.gate", " ".join(problems(None, both)))
        self.assertEqual(problems(), [])  # control

    def test_a_skipped_item_must_be_authored(self):
        """Catches an item the extraction read as empty that nobody authored (Decision 8): a [skipped] problem.
        Control: the invented record authors it."""
        au = yard.authored()
        au["items"] = [i for i in au["items"] if i["of"] != "thing.vault"]
        found = problems(None, au)
        self.assertIn("skipped", checks(found), found)
        self.assertTrue(any("thing.vault" in p for p in found))
        self.assertEqual(problems(), [])  # control

    def test_a_stated_location_that_disagrees_fails(self):
        """Catches an item 50 mm from where a Location row states it, a heading 5 degrees off, or a stated Location
        with no item: each a [locations] problem. Control: within 25.4 mm and 2 degrees passes."""
        moved = yard.changed(yard.extracted(), "items.9.at", [7.95, 1.0, 0.5])
        self.assertIn("locations", checks(problems(moved)))
        turned = yard.changed(yard.extracted(), "items.9.heading", 175.0)
        self.assertIn("locations", checks(problems(turned)))
        gone = yard.extracted()
        gone["items"].pop(9)
        self.assertIn("locations", checks(problems(gone)))
        near = yard.changed(yard.changed(yard.extracted(), "items.9.at", [7.92, 1.0, 0.5]), "items.9.heading", 181.5)
        self.assertNotIn("locations", checks(problems(near)))  # control

    def test_another_seasons_identity_fails(self):
        """Catches a record written for another season (another year, or another manual): an [identity] problem.
        Control: the season's own identity passes."""
        au = yard.authored()
        self.assertIn("identity", checks(problems(None, yard.changed(au, "identity.year", 2001))))
        self.assertIn("identity", checks(problems(None, yard.changed(au, "identity.manuals", ["1" * 64]))))
        self.assertEqual(problems(), [])  # control


class Orientation(unittest.TestCase):
    """Criterion 5: the geometry matches its asymmetric reference within 25.4 mm and 2 degrees; turned half way
    round, it does not."""

    def test_the_half_turn_fails(self):
        """Catches a transform that swaps the alliances passing: the record turned half way round about the field
        centre fails the [orientation] check. Control: the record as written passes it."""
        with tempfile.TemporaryDirectory() as d:
            geometry = read_geometry(yard.write_field(Path(d)))
        self.assertNotIn("orientation", checks([str(p) for p in check_geometry(yard.season(), geometry)["problems"]]))
        turned = [str(p) for p in check_geometry(yard.season(), half_turn(geometry))["problems"]]
        self.assertIn("orientation", checks(turned))  # the control is the line above

    def test_a_landmark_off_by_more_than_the_tolerance_fails(self):
        """Catches a reference that is not compared: a landmark stated 30 mm, or 3 degrees (across 180), from its item
        fails.
        Control: 20 mm and 1.5 degrees pass."""
        au = yard.authored()
        self.assertIn("orientation", checks(problems(None, yard.changed(au, "landmarks.0.at", [7.93, 1.0, 0.5]))))
        self.assertIn("orientation", checks(problems(None, yard.changed(au, "landmarks.0.heading", -177.0))))
        near = yard.changed(yard.changed(au, "landmarks.0.at", [7.92, 1.0, 0.5]), "landmarks.0.heading", -178.5)
        self.assertNotIn("orientation", checks(problems(None, near)))  # control

    def test_a_reference_that_a_half_turn_cannot_fail_is_refused(self):
        """Catches a reference that cannot catch swapped alliances (no landmark, or one at the field centre facing
        nowhere): an [orientation] problem saying so. Control: the invented markers can catch it."""
        au = yard.authored()
        self.assertIn("orientation", checks(problems(None, yard.changed(au, "landmarks", []))))
        ex = yard.changed(yard.extracted(), "items.9.at", [0.0, 0.0, 0.5])
        centre = [{"of": "thing.marker", "alliance": "none", "copy": 1, "at": [0.0, 0.0, 0.5], "cited": ["src.x102"]}]
        found = problems(ex, yard.changed(au, "landmarks", centre))
        self.assertTrue(any(p.startswith("[orientation]") and "half turn" in p for p in found), found)
        self.assertEqual(problems(), [])  # control


class Sizes(unittest.TestCase):
    """Criterion 6: each compared size is within tolerance of the stated Dimension or listed in
    nominal_differences with both values."""

    def test_an_unlisted_50_mm_difference_fails(self):
        """Catches a drawn size 50 mm from the manual's that nobody listed: a [sizes] problem naming the Dimension
        and both values. Control: listed with both values, it passes (the invented perch top is such a case)."""
        au = yard.authored()
        au["nominal_differences"] = []
        found = problems(None, au)
        self.assertEqual(checks(found), {"sizes"})
        self.assertTrue(all("dim.perch-top" in p and "0.55" in p and "0.5" in p for p in found), found)
        self.assertEqual(problems(), [])  # control

    def test_each_kind_of_size_is_compared(self):
        """Catches a measure left uncompared: a width (along y), a height (bottom to top) and a top height each off
        by 50 mm fail, and the field's depth and width are compared with the boundary. Control: the invented record
        passes."""
        ex = yard.extracted()
        wide = yard.changed(ex, "items.0.pieces.0.plan", yard.box(5.5, 6.5, 1.4, 2.65))
        self.assertIn("dim.bin-width", " ".join(problems(wide)))
        tall = yard.changed(ex, "items.1.pieces.0.band", [0.0, 0.95])
        self.assertIn("dim.bin-height", " ".join(problems(tall)))
        field = yard.changed(yard.authored(), "boundary", yard.box(-8.05, 8.0, -4.0, 4.0))
        self.assertIn("dim.field-depth", " ".join(problems(None, field)))
        self.assertEqual(problems(), [])  # control

    def test_a_listed_difference_must_match_the_record(self):
        """Catches a nominal_differences entry that no longer says what the record holds (a drawn value 20 mm off,
        another nominal value, another reason) or lists a size that is within tolerance: each a [sizes] problem.
        Control: the invented entry matches."""
        au = yard.authored()
        for path, value in (("nominal_differences.0.drawn", 0.57), ("nominal_differences.0.nominal", 0.45),
                            ("nominal_differences.0.reason", "the drawing looks better")):
            with self.subTest(path=path):
                self.assertIn("sizes", checks(problems(None, yard.changed(au, path, value))))
        stale = yard.changed(au, "nominal_differences.0.dimension", "dim.bin-width")
        self.assertIn("sizes", checks(problems(None, stale)))
        self.assertEqual(NOMINAL_REASON, yard.NOMINAL)
        self.assertEqual(problems(), [])  # control

    def test_a_stated_tolerance_replaces_the_default(self):
        """Catches the drawings' stated tolerance ignored: the bin's height has a 10 mm tolerance, so 20 mm off
        fails although the default 25.4 mm would pass it. Control: 5 mm off passes."""
        ex = yard.extracted()
        self.assertIn("dim.bin-height", " ".join(problems(yard.changed(ex, "items.0.pieces.0.band", [0.0, 0.92]))))
        self.assertEqual(problems(yard.changed(ex, "items.0.pieces.0.band", [0.0, 0.905])), [])  # control


class Command(unittest.TestCase):
    """`python -m game_model geometry SEASON [--json]`."""

    def test_a_clean_season_passes_and_answers_its_geometry(self):
        """Catches a command that does not run the checks or answer the geometry: on the invented season (a snapshot
        with its field folder beside it) the report passes, names every check and holds the geometry's answer.
        Control: an unknown id makes it fail, with status 3 and the problem on its output."""
        with tempfile.TemporaryDirectory() as d:
            snap = yard.write_season(Path(d))
            report = json.loads(run(["geometry", str(snap), "--json"]))
            self.assertTrue(report["passed"], report["problems"])
            self.assertEqual(set(report["checks"]), {"keys", "coverage", "locations", "identity", "skipped", "sizes",
                                                     "orientation"})
            self.assertEqual(report["geometry"]["boundary"][0], [-8.0, -4.0])
            self.assertIn("passed", run(["geometry", str(snap)]))
        with tempfile.TemporaryDirectory() as d:
            snap = yard.write_season(Path(d), extracted=yard.changed(yard.extracted(), "items.0.of", "thing.nothing"))
            out = run(["geometry", str(snap), "--json"])
            self.assertEqual(out.status, 3)  # control
            self.assertIn("thing.nothing", " ".join(json.loads(out)["problems"]))

    def test_a_season_with_no_field_files_exits_2(self):
        """Catches a season with no geometry yet reported as passing or as broken: the command ends with status 2
        and says there is no field geometry for this season yet. Control: with --field naming the invented folder,
        the same season passes."""
        with tempfile.TemporaryDirectory() as d:
            snap = yard.write_season(Path(d), with_field=False)
            out = run(["geometry", str(snap), "--json"])
            self.assertEqual((out.status, out.why), (2, NO_GEOMETRY))
            field = yard.write_field(Path(d) / "elsewhere")
            self.assertTrue(json.loads(run(["geometry", str(snap), "--field", str(field), "--json"]))["passed"])

    def test_an_unreadable_record_stops(self):
        """Catches a malformed record reported as problems or as no geometry: the command stops, naming the file.
        Control: the well-formed record runs."""
        with tempfile.TemporaryDirectory() as d:
            snap = yard.write_season(Path(d), extracted=yard.changed(yard.extracted(), "schema", "other@1"))
            with self.assertRaisesRegex(Stop, "extracted.json"):
                run(["geometry", str(snap)])
            yard.write_field(snap.parent / "field")
            self.assertIn("passed", run(["geometry", str(snap)]))  # control


if __name__ == "__main__":
    unittest.main()
