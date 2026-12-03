"""The field-geometry command: a CAD file and its map turned into field items, checked against an invented yard."""
import contextlib
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from frc_design_kernel import DesignError, version
from frc_design_kernel.cli import main
from frc_design_kernel.kernel import footprint, shapes
from frc_design_kernel.measure import field_geometry, field_map
from frc_design_kernel.motion import matrix
from tests import field_yard

ROOT = Path(__file__).resolve().parent.parent
TOLERANCE_M = 0.0005        # criterion: pieces, bands, points and poses within half a millimetre
TOLERANCE_DEG = 0.05


def run(*args):
    """(exit code, stdout, stderr) of the command line, run in this process; a usage error's exit is returned, not raised."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(["field-geometry", *map(str, args)])
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue(), err.getvalue()


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_map(folder, name, data):
    path = Path(folder) / name
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path


def same_outline(found, wanted):
    """True when two outlines have the same corners in the same turning order, from any starting corner, within tolerance."""
    if len(found) != len(wanted):
        return False
    for start in range(len(found)):
        turned = found[start:] + found[:start]
        if all(math.dist(a, b) <= TOLERANCE_M for a, b in zip(turned, wanted)):
            return True
    return False


def piece_differences(where, found, wanted):
    if len(found) != len(wanted):
        return [f"{where}: {len(found)} pieces, not {len(wanted)}"]
    out, left = [], list(found)
    for piece in wanted:
        match = next((p for p in left if same_outline(p["plan"], piece["plan"]) and p.get("rough", False) == piece.get("rough", False)
                      and all(abs(a - b) <= TOLERANCE_M for a, b in zip(p["band"], piece["band"]))), None)
        if match is None:
            out.append(f"{where}: no piece {piece}")
        else:
            left.remove(match)
    return out


def differences(record, expected):
    """Every way the record's items differ from the expected items, as plain lines; [] when they agree."""
    items = {(i["of"], i["alliance"], i["copy"]): i for i in record["items"]}
    out = [f"{key}: missing" for key in expected if key not in items] + [f"{key}: not expected" for key in items if key not in expected]
    for key, want in expected.items():
        got = items.get(key)
        if got is None:
            continue
        if got["kind"] != want["kind"]:
            out.append(f"{key}: a {got['kind']}, not a {want['kind']}")
        elif "configurations" in want:
            if set(got.get("configurations", {})) != set(want["configurations"]):
                out.append(f"{key}: configurations {sorted(got.get('configurations', {}))}")
            else:
                for name, pieces in want["configurations"].items():
                    out += piece_differences(f"{key} {name}", got["configurations"][name]["pieces"], pieces)
        elif want["kind"] == "shape":
            out += piece_differences(str(key), got["pieces"], want["pieces"])
        else:
            if math.dist(got["at"], want["at"]) > TOLERANCE_M:
                out.append(f"{key}: at {got['at']}, not {want['at']}")
            for angle in ("heading", "pitch"):
                if angle in want and abs((got[angle] - want[angle] + 180) % 360 - 180) > TOLERANCE_DEG:
                    out.append(f"{key}: {angle} {got[angle]}, not {want[angle]}")
    return out


def setUpModule():
    global FOLDER, STEP, MAP, OUT, CODE, STDOUT, STDERR, RECORD
    FOLDER = tempfile.TemporaryDirectory()
    STEP = Path(FOLDER.name) / "yard.step"
    field_yard.write_yard(STEP)
    MAP = write_map(FOLDER.name, "cad.json", field_yard.yard_map(sha256(STEP)))
    OUT = Path(FOLDER.name) / "geometry.json"
    CODE, STDOUT, STDERR = run("--cad", STEP, "--map", MAP, "--out", OUT)
    RECORD = json.loads(OUT.read_text(encoding="utf-8")) if OUT.is_file() else None


def tearDownModule():
    FOLDER.cleanup()


class Extraction(unittest.TestCase):
    def test_the_yard_gives_the_expected_items_within_half_a_millimetre(self):
        """Catches a wrong transform, a piece lost or merged, a band from the wrong heights, an arm not cut from the space
        under it, a point or pose in the wrong place or facing the wrong way, or a configuration dropped (criterion 1)."""
        self.assertEqual((CODE, STDERR), (0, ""))
        self.assertEqual(differences(RECORD, field_yard.EXPECTED), [])

    def test_a_half_turn_about_the_centre_fails_the_comparison_for_every_item(self):
        """Control: the map's transform followed by a half turn about the field's centre, which swaps the ends and which the
        map accepts because it mirrors nothing, gives items the comparison refuses, every one of them, so the check above
        can fail wherever an item stands."""
        swapped = write_map(FOLDER.name, "swapped.json",
                            field_yard.yard_map(sha256(STEP), field_yard.SWAPPED_AXES, field_yard.SWAPPED_OFFSET_MM))
        out = Path(FOLDER.name) / "swapped-geometry.json"
        code, _, err = run("--cad", STEP, "--map", swapped, "--out", out)
        self.assertEqual((code, err), (0, ""))
        found = differences(json.loads(out.read_text(encoding="utf-8")), field_yard.EXPECTED)
        for key in field_yard.EXPECTED:
            self.assertTrue(any(line.startswith(str(key)) for line in found), (key, found))

    def test_the_control_transform_is_a_half_turn_about_the_field_centre(self):
        """Catches a control that is not the half turn criterion 1 asks for: one turned about another point or axis, or
        hand-typed numbers that drift from the yard's transform. The map reads it back as the yard's transform followed by
        a half turn about the vertical through the field's centre, which keeps the centre where it is."""
        turned = field_map.matrix({"axes": field_yard.SWAPPED_AXES, "offsetMm": field_yard.SWAPPED_OFFSET_MM})
        wanted = matrix.compose(field_yard.HALF_TURN, field_map.matrix({"axes": field_yard.AXES, "offsetMm": field_yard.OFFSET_MM}))
        self.assertTrue(all(abs(a - b) < 1e-9 for a, b in zip(turned, wanted)), (turned, wanted))
        self.assertTrue(all(abs(v) < 1e-9 for v in matrix.apply(field_yard.HALF_TURN, (0, 0, 0))))
        self.assertTrue(all(abs(a - b) < 1e-9 for a, b in zip(matrix.apply(field_yard.HALF_TURN, (1, 2, 3)), (-1, -2, 3))))

    def test_the_record_says_where_its_numbers_came_from(self):
        """Catches a record that does not carry the CAD reference, the transform and the units it was made with, or an item
        with no CAD part names as its source."""
        self.assertEqual(RECORD["schema"], "frc-design-kernel/field-geometry@1")
        self.assertEqual(RECORD["cad"], field_yard.yard_map(sha256(STEP))["cad"])
        self.assertEqual(RECORD["transform"], {"axes": field_yard.AXES, "offsetMm": field_yard.OFFSET_MM})
        self.assertEqual(RECORD["units"], {"length": "m", "angle": "deg"})
        for item in RECORD["items"]:
            sources = [c["source"] for c in item["configurations"].values()] if "configurations" in item else [item["source"]]
            for source in sources:
                self.assertTrue(source["cadParts"], item["of"])
        rail = next(i for i in RECORD["items"] if i["of"] == "RAIL")
        self.assertEqual(rail["source"]["cadParts"], ["Yard/Rail"])

    def test_copies_that_share_a_name_are_told_apart_by_where_they_stand(self):
        """Catches the two bins, one sub-assembly placed twice, both landing in one item or in neither."""
        bins = {i["alliance"]: i["source"]["cadParts"] for i in RECORD["items"] if i["of"] == "BIN"}
        self.assertEqual(len(bins["blue"]), 1)
        self.assertEqual(len(bins["red"]), 1)
        self.assertNotEqual(bins["blue"], bins["red"])
        self.assertTrue(all(name.startswith("Yard/Bin/Bin body [") for name in bins["blue"] + bins["red"]))

    def test_an_empty_part_is_listed_as_skipped_with_its_reason(self):
        """Catches a part the CAD kernel reads as holding no solid being dropped silently, or an item whose every part is
        empty being written with no pieces instead of being listed for authoring (Decision 8)."""
        self.assertEqual([row["part"] for row in RECORD["skipped"]["parts"]], ["Yard/Lamp"])
        self.assertIn("no solid", RECORD["skipped"]["parts"][0]["reason"])
        self.assertEqual([(row["of"], row["alliance"], row["copy"]) for row in RECORD["skipped"]["items"]], [("LAMP", "blue", 1)])
        self.assertIn("author", RECORD["skipped"]["items"][0]["reason"])
        self.assertNotIn("LAMP", [i["of"] for i in RECORD["items"]])

    def test_a_configuration_whose_parts_are_all_empty_is_listed_as_skipped(self):
        """Catches a configuration dropped silently from a moving structure because its only part is empty. The main
        run's GATE, whose two configurations both have solids, is the control: nothing of it is skipped."""
        data = field_yard.yard_map(sha256(STEP))
        data["items"][4]["shape"]["configurations"]["dark"] = {"parts": ["*/Lamp"]}
        out = Path(FOLDER.name) / "dark.json"
        self.assertEqual(run("--cad", STEP, "--map", write_map(FOLDER.name, "dark-map.json", data), "--out", out)[0], 0)
        record = json.loads(out.read_text(encoding="utf-8"))
        gate = next(i for i in record["items"] if i["of"] == "GATE")
        self.assertEqual(sorted(gate["configurations"]), ["lowered", "raised"])
        self.assertIn({"of": "GATE", "alliance": "none", "copy": 1, "configuration": "dark",
                       "reason": "every part it names was read as empty, so it must be authored instead"}, record["skipped"]["items"])
        self.assertNotIn("GATE", [row["of"] for row in RECORD["skipped"]["items"]])

    def test_parts_no_item_names_are_counted(self):
        """Catches parts left out of every item going unnoticed: the yard's crate is named by no item."""
        self.assertEqual(RECORD["unmappedParts"], 1)

    def test_the_run_says_how_far_it_is_and_what_it_wrote(self):
        """Catches a run that is silent while it works, or does not say where it wrote."""
        self.assertIn(f"1 of {len(field_yard.yard_map('0' * 64)['items'])}", STDOUT)
        self.assertIn(str(OUT), STDOUT)


class Determinism(unittest.TestCase):
    def test_two_runs_give_byte_identical_records(self):
        """Catches output that changes from run to run: unordered items or pieces, a time, or rounding noise (criterion 2).
        The runs are two separate processes, so nothing held in memory can make them agree."""
        outs = []
        for n in (1, 2):
            out = Path(FOLDER.name) / f"again-{n}.json"
            done = subprocess.run([sys.executable, "-m", "frc_design_kernel", "field-geometry", "--cad", str(STEP), "--map", str(MAP),
                                   "--out", str(out)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, 0, done.stderr)
            outs.append(out.read_bytes())
        self.assertEqual(outs[0], outs[1])
        self.assertEqual(outs[0], OUT.read_bytes())

    def test_a_different_map_gives_different_bytes(self):
        """Control: the byte comparison can fail; a map with one changed note gives a different record."""
        data = field_yard.yard_map(sha256(STEP))
        data["items"][0]["note"] = "a changed note"
        out = Path(FOLDER.name) / "noted.json"
        self.assertEqual(run("--cad", STEP, "--map", write_map(FOLDER.name, "noted-map.json", data), "--out", out)[0], 0)
        self.assertNotEqual(out.read_bytes(), OUT.read_bytes())


STAMP_KEYS = {"generator", "commit", "version", "library", "date", "time", "made", "created", "when"}
COMMIT = re.compile(r"[0-9a-f]{7,40}")
DATE = re.compile(r".*\d{4}-\d{2}-\d{2}.*|.*\d{2}:\d{2}.*")


def stamps(value, where="record"):
    """Every key or text in a record that could hold a kernel commit, a library version or a time: [] when none does.
    The CAD file's own SHA-256 (64 digits) and the texts the map gave are not stamps."""
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key.lower() in STAMP_KEYS:
                found.append(f"{where}.{key}")
            found += stamps(item, f"{where}.{key}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            found += stamps(item, f"{where}[{i}]")
    elif isinstance(value, str) and (COMMIT.fullmatch(value) or DATE.fullmatch(value)):
        found.append(f"{where} = {value}")
    return found


IDENTITIES = ((("1.0.0", "a" * 40), 1.7e9), (("2.0.0", "b" * 40), 1.9e9))      # (version, commit), clock in seconds


def as_made_by(identity, clock):
    """Run as if a different kernel commit, at a different time, were making the record."""
    stack = contextlib.ExitStack()
    stack.enter_context(mock.patch.object(version, "_installed", return_value=identity))
    stack.enter_context(mock.patch("time.time", return_value=clock))
    stack.enter_context(mock.patch("time.time_ns", return_value=int(clock * 1e9)))
    return stack


class Stable(unittest.TestCase):
    """Criterion 2: the record changes only when the map or the CAD file changes (Decision 3)."""

    def test_two_kernel_commits_at_two_times_give_the_same_bytes(self):
        """Catches a record holding the kernel's commit, its version or the time it was made, any of which changes the
        committed record on every kernel commit or run although the map and the CAD file did not change."""
        outs = []
        for n, (identity, clock) in enumerate(IDENTITIES):
            out = Path(FOLDER.name) / f"made-{n}.json"
            with as_made_by(identity, clock):
                self.assertEqual(run("--cad", STEP, "--map", MAP, "--out", out)[0], 0)
            outs.append(out.read_bytes())
        self.assertEqual(outs[0], outs[1])
        self.assertEqual(outs[0], OUT.read_bytes())

    def test_the_record_holds_no_commit_version_or_time(self):
        """Catches a stamp in the record (a key such as generator, commit, version or date, or a text that looks like a
        commit or a date) that the two commits above happen not to change, such as the library's name or a date field."""
        self.assertEqual(stamps(RECORD), [])
        self.assertEqual(RECORD["map"], MAP.name)
        self.assertEqual(RECORD["cad"]["sha256"], sha256(STEP))

    def test_the_same_map_from_another_folder_gives_the_same_bytes(self):
        """Catches a record that holds where the map or the record was on the machine that made it."""
        folder = Path(FOLDER.name) / "elsewhere"
        folder.mkdir(exist_ok=True)
        moved_map = folder / MAP.name
        moved_map.write_bytes(MAP.read_bytes())
        out = folder / "geometry.json"
        self.assertEqual(run("--cad", STEP, "--map", moved_map, "--out", out)[0], 0)
        self.assertEqual(out.read_bytes(), OUT.read_bytes())

    def test_control_the_stamp_check_and_the_two_commits_can_fail(self):
        """Control: the two commits above report different versions and commits, so a record holding either would differ
        between them; and the stamp check finds a generator block, a commit and a date."""
        made = []
        for identity, clock in IDENTITIES:
            with as_made_by(identity, clock):
                made.append(version.generator())
        self.assertNotEqual(made[0], made[1])
        self.assertTrue(stamps({**RECORD, "generator": made[0]}))
        self.assertTrue(stamps({**RECORD, "note": "a" * 40}))
        self.assertTrue(stamps({**RECORD, "note": "2026-12-02T10:00:00"}))


class HashCheck(unittest.TestCase):
    def test_a_step_file_whose_hash_differs_is_refused_naming_both(self):
        """Catches a map applied to a CAD file it was not written for (criterion 3). The main run, with the right hash,
        is the control that a matching file is accepted."""
        wrong = "0" * 64
        out = Path(FOLDER.name) / "refused.json"
        code, _, err = run("--cad", STEP, "--map", write_map(FOLDER.name, "wrong-hash.json", field_yard.yard_map(wrong)), "--out", out)
        self.assertEqual(code, 1)
        self.assertIn(wrong, err)
        self.assertIn(sha256(STEP), err)
        self.assertFalse(out.exists())


class Units(unittest.TestCase):
    def test_a_file_written_in_inches_gives_the_same_items(self):
        """Catches a transform applied to the file's own unit instead of the millimetres every STEP file is read in: an
        inch file would land 25.4 times too small. The map's units are information only."""
        step = Path(FOLDER.name) / "yard-inches.step"
        field_yard.write_yard(step, "IN")
        out = Path(FOLDER.name) / "inches.json"
        code, _, err = run("--cad", step, "--map", write_map(FOLDER.name, "inches.json.map", field_yard.yard_map(sha256(step))), "--out", out)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(differences(json.loads(out.read_text(encoding="utf-8")), field_yard.EXPECTED), [])


class MapRefusals(unittest.TestCase):
    """Each refusal names what is wrong; the main run, which passes every one of these checks, is their control."""

    def refused(self, change, name):
        data = field_yard.yard_map(sha256(STEP))
        change(data)
        out = Path(FOLDER.name) / f"{name}.json"
        code, _, err = run("--cad", STEP, "--map", write_map(FOLDER.name, f"{name}-map.json", data), "--out", out)
        self.assertEqual(code, 1, err)
        self.assertFalse(out.exists())
        return err

    def test_a_mirroring_transform_is_refused(self):
        """Catches a transform that mirrors the field: no CAD file needs one, and it would swap left and right."""
        err = self.refused(lambda d: d["transform"].update(axes=["+X", "+Z", "+Y"]), "mirror")
        self.assertIn("mirror", err)

    def test_an_axis_used_twice_is_refused(self):
        """Catches a transform that flattens the field by taking two field axes from one CAD axis."""
        self.assertIn("axes", self.refused(lambda d: d["transform"].update(axes=["-X", "+X", "+Y"]), "flat"))

    def test_a_pattern_that_matches_no_part_is_refused(self):
        """Catches a misspelt part name silently giving an item with fewer parts than it should have."""
        err = self.refused(lambda d: d["items"][0]["shape"].update(parts=["*/Rial"]), "typo")
        self.assertIn("*/Rial", err)
        self.assertIn("Yard/Rail", err)

    def test_a_selection_that_keeps_no_part_is_refused(self):
        """Catches a region that leaves an item with nothing in it."""
        self.assertIn("within", self.refused(lambda d: d["items"][1]["shape"].update(within={"x": [20, 30]}), "nowhere"))

    def test_a_region_that_leaves_out_every_solid_part_is_refused_even_beside_an_empty_one(self):
        """Catches a wrong region reported as an empty item: the patterns match a part with a solid and an empty part,
        and the region keeps neither, so the item would wrongly read as one to author. The main run's LAMP item, whose
        only part is empty and which has no region, is the control that an all-empty item is still skipped."""
        def change(d):
            d["items"][-1]["shape"] = {"parts": ["*/Lamp", "*/Crate"], "within": {"x": [20, 30]}}
        self.assertIn("within", self.refused(change, "region-beside-empty"))

    def test_a_missing_cad_file_is_refused_with_a_message(self):
        """Catches a missing CAD file ending in a traceback instead of an error line."""
        out = Path(FOLDER.name) / "no-cad.json"
        code, _, err = run("--cad", Path(FOLDER.name) / "absent.step", "--map", MAP, "--out", out)
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("Error: ") and "absent.step" in err, err)

    def test_a_part_in_two_shape_items_is_refused(self):
        """Catches one solid counted as two structures, which would double a collision piece."""
        err = self.refused(lambda d: d["items"].append({"of": "EXTRA", "alliance": "none", "copy": 1, "shape": {"parts": ["*/Rail"]}}),
                           "twice")
        self.assertIn("Yard/Rail", err)

    def test_an_item_key_used_twice_is_refused(self):
        """Catches two items for the same thing, alliance and copy, which a reader could not tell apart."""
        err = self.refused(lambda d: d["items"].append({"of": "RAIL", "alliance": "none", "copy": 1, "point": {"parts": ["*/Crate"]}}),
                           "key")
        self.assertIn("RAIL", err)

    def test_an_unknown_alliance_is_refused(self):
        """Catches an alliance outside blue, red and none."""
        self.assertIn("alliance", self.refused(lambda d: d["items"][0].update(alliance="green"), "green"))

    def test_the_out_file_may_not_be_the_map(self):
        """Catches the record being written over the map it was made from."""
        code, _, err = run("--cad", STEP, "--map", MAP, "--out", MAP)
        self.assertEqual(code, 1)
        self.assertIn("map", err)
        self.assertEqual(json.loads(MAP.read_text(encoding="utf-8"))["schema"], "frc-design-kernel/field-cad-map@1")


def item_of(record, of, alliance, copy):
    return next(i for i in record["items"] if (i["of"], i["alliance"], i["copy"]) == (of, alliance, copy))


class RoughPieces(unittest.TestCase):
    def test_a_piece_the_convex_split_cannot_make_convex_is_marked_rough(self):
        """Catches a rough piece from split convex written without its mark, so a reader takes a hull for an exact
        convex piece, or with an outline or band that no longer holds the solid. The hut's grooved top cannot be cut
        convex; its outline is still its box."""
        hut = item_of(RECORD, "HUT", "none", 1)
        self.assertEqual([p.get("rough") for p in hut["pieces"]], [True])
        self.assertEqual(piece_differences("HUT", hut["pieces"], field_yard.EXPECTED[("HUT", "none", 1)]["pieces"]), [])

    def test_control_exact_convex_pieces_carry_no_rough_mark_and_the_mark_is_compared(self):
        """Control: the red bin, split convex at its own flat faces, gives pieces with no mark, and the comparison fails
        when the hut's mark is dropped or a mark is added to the bin."""
        self.assertTrue(all("rough" not in p for p in item_of(RECORD, "BIN", "red", 1)["pieces"]))
        unmarked = json.loads(json.dumps(RECORD))
        del item_of(unmarked, "HUT", "none", 1)["pieces"][0]["rough"]
        item_of(unmarked, "BIN", "red", 1)["pieces"][0]["rough"] = True
        found = differences(unmarked, field_yard.EXPECTED)
        self.assertTrue(any(line.startswith("('HUT'") for line in found), found)
        self.assertTrue(any(line.startswith("('BIN', 'red'") for line in found), found)


class Points(unittest.TestCase):
    def test_a_point_is_taken_at_the_centre_by_default_and_at_the_bottom_when_asked(self):
        """Catches a point's at being ignored or read wrongly: the default not the box's middle, or bottom taken as the
        middle or the top. The ball's centre and bottom are 100 mm apart."""
        self.assertEqual(differences({"items": [item_of(RECORD, "BALL", "blue", n) for n in (1, 2)]},
                                     {k: v for k, v in field_yard.EXPECTED.items() if k[0] == "BALL"}), [])

    def test_control_a_point_at_the_wrong_height_fails_the_comparison(self):
        """Control: with centre and bottom swapped, the comparison fails for both points."""
        swapped = json.loads(json.dumps(RECORD))
        centre, bottom = item_of(swapped, "BALL", "blue", 1), item_of(swapped, "BALL", "blue", 2)
        centre["at"], bottom["at"] = bottom["at"], centre["at"]
        found = differences(swapped, field_yard.EXPECTED)
        self.assertEqual(sorted(line.split(":")[0] for line in found), ["('BALL', 'blue', 1)", "('BALL', 'blue', 2)"], found)


def stand_in(*solids):
    """A part already in the field frame, as pose_of asks it for its solids."""
    return SimpleNamespace(solids=lambda: list(solids))


def pose(parts, facing, names=None):
    size = math.sqrt(sum(v * v for v in facing))
    return field_geometry.pose_of({"facing": [v / size for v in facing]}, parts, names or sorted(parts), "pose")


class Poses(unittest.TestCase):
    def refused(self, item):
        data = field_yard.yard_map(sha256(STEP))
        data["items"].insert(0, item)
        out = Path(FOLDER.name) / f"{item['of']}.json"
        code, _, err = run("--cad", STEP, "--map", write_map(FOLDER.name, f"{item['of']}-map.json", data), "--out", out)
        return code, err, json.loads(out.read_text(encoding="utf-8")) if out.is_file() else None

    def test_a_pose_on_a_part_with_no_flat_face_is_refused(self):
        """Catches a pose taken from a part with no flat face (the ball) being written with a made-up facing, or ending in
        a traceback, instead of a refusal that says why."""
        code, err, record = self.refused({"of": "ORB", "alliance": "none", "copy": 1, "pose": {"parts": ["*/Ball"], "facing": [1, 0, 0]}})
        self.assertEqual((code, record), (1, None))
        self.assertTrue(err.startswith("Error: ") and "no flat face" in err, err)

    def test_a_facing_that_lies_equally_between_two_faces_is_refused(self):
        """Catches a pose whose facing is as near one face as another (the crate's +x and +y faces, both 45 degrees from
        the facing) being given whichever face the CAD kernel lists first, so its heading hangs on the file's order."""
        code, err, record = self.refused({"of": "BOX", "alliance": "none", "copy": 1, "pose": {"parts": ["*/Crate"], "facing": [1, 1, 0]}})
        self.assertEqual((code, record), (1, None))
        self.assertIn("equally", err)

    def test_control_a_facing_nearer_one_face_gives_that_face(self):
        """Control for both refusals above: the crate, which has flat faces, with a facing nearer its +x face, gives the
        middle of that face, looking along +x."""
        code, err, record = self.refused({"of": "BOX", "alliance": "none", "copy": 1, "pose": {"parts": ["*/Crate"], "facing": [1, 0.9, 0]}})
        self.assertEqual((code, err), (0, ""))
        box = item_of(record, "BOX", "none", 1)
        self.assertTrue(math.dist(box["at"], [0.2, 0.1, 0.1]) <= TOLERANCE_M, box)
        self.assertEqual((box["heading"], box["pitch"]), (0.0, 0.0))

    def test_of_two_faces_looking_the_same_way_the_larger_gives_the_pose_whatever_their_order(self):
        """Catches a tie between parallel faces looking along the facing being settled by the order the parts or faces
        are listed in, not by size: the larger plate's face wins with the parts named in either order."""
        parts = {"a": stand_in(shapes.box((0, 0, 0), (1000, 20, 500))), "b": stand_in(shapes.box((2000, 100, 0), (2800, 120, 500)))}
        for names in (["a", "b"], ["b", "a"]):
            found = pose(parts, [0, -1, 0], names)
            self.assertTrue(math.dist(found["at"], [0.5, 0.0, 0.25]) < 1e-6, (names, found))
            self.assertEqual(found["heading"], -90.0)

    def test_two_faces_of_one_size_looking_the_same_way_are_refused(self):
        """Catches two equal front faces (two plates of one size, side by side) being settled by the order they are
        listed in. The test above, with unequal plates, is its control."""
        parts = {"a": stand_in(shapes.box((0, 0, 0), (1000, 20, 500))), "b": stand_in(shapes.box((2000, 100, 0), (3000, 120, 500)))}
        with self.assertRaises(DesignError) as caught:
            pose(parts, [0, -1, 0])
        self.assertIn("same size", str(caught.exception))


class LevelCuts(unittest.TestCase):
    def test_a_cut_that_loses_material_is_not_used(self):
        """Catches a level cut that drops part of a solid (the splitter can, on an imported part) giving pieces that no
        longer hold it: the cut is refused, and the caller keeps the solid whole."""
        from unittest import mock
        from frc_design_kernel.kernel import shapes
        block = shapes.box((0, 0, 0), (100, 100, 100))
        real = footprint.cut
        with mock.patch.object(footprint, "cut", lambda shape, normal, at: real(shape, normal, at)[:1]):
            self.assertIsNone(footprint.sliced(block, [50]))

    def test_a_good_cut_gives_both_levels(self):
        """Control: an ordinary cut keeps all the material, in two pieces."""
        from frc_design_kernel.kernel import shapes
        self.assertEqual(len(footprint.sliced(shapes.box((0, 0, 0), (100, 100, 100)), [50])), 2)


class Outline(unittest.TestCase):
    """The plan outline is reduced to few corners without cutting inside the shape."""

    CIRCLE = [[100 * math.cos(2 * math.pi * i / 200), 100 * math.sin(2 * math.pi * i / 200)] for i in range(200)]

    def test_a_dense_round_outline_is_reduced_and_still_holds_the_shape(self):
        """Catches an outline left with hundreds of corners, one cut inside the shape it stands for, or one grown more than
        the tolerance. No outline round a 100 mm circle stays within 1 mm of it with fewer than 23 corners."""
        found = footprint.widened(footprint.convex_outline(self.CIRCLE), 1.0)
        self.assertLess(len(found), 40)
        for point in self.CIRCLE:       # every original corner is inside or on the reduced outline
            for a, b in zip(found, found[1:] + found[:1]):
                self.assertGreaterEqual((b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0]), -1e-6)
        self.assertLessEqual(max(math.hypot(*p) for p in found), 100 + 1.0 + 1e-9)

    def test_no_tolerance_keeps_every_corner(self):
        """Control: the reduction is set by the tolerance; with none, every corner stays."""
        self.assertEqual(len(footprint.widened(footprint.convex_outline(self.CIRCLE), 0.0)), 200)

    def test_the_outline_runs_counter_clockwise_from_its_lowest_corner_with_no_straight_corners(self):
        """Catches an outline that turns either way, starts anywhere, or keeps a corner in the middle of a straight side."""
        square = [[1, 1], [0, 0], [1, 0], [0.5, 0], [0, 1], [0.5, 0.5]]
        self.assertEqual(footprint.convex_outline(square), [[0, 0], [1, 0], [1, 1], [0, 1]])


if __name__ == "__main__":
    unittest.main()
