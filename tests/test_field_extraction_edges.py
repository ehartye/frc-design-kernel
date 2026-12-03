"""The field-geometry command's edges: heading range, parts claimed within a moving structure, split front faces, the
CAD kernel version it reports, and the list of a CAD file's parts that a map is written from."""
import json
import math
import tempfile
import unittest
from importlib import metadata
from pathlib import Path
from unittest import mock

from frc_design_kernel import DesignError
from frc_design_kernel.kernel import shapes
from frc_design_kernel.kernel.transform import moved, settled
from frc_design_kernel.measure import field_geometry
from frc_design_kernel.motion import matrix
from tests import field_yard
from tests.test_field_geometry import pose, run, sha256, stand_in, write_map

LIST_HEADER = "part\txmin\tymin\tzmin\txmax\tymax\tzmax\tempty"


def setUpModule():
    global FOLDER, STEP
    FOLDER = tempfile.TemporaryDirectory()
    STEP = Path(FOLDER.name) / "yard.step"
    field_yard.write_yard(STEP)


def tearDownModule():
    FOLDER.cleanup()


def extract_with(change, name):
    """(exit code, stdout, stderr, record or None) for the yard's map after change(map data)."""
    data = field_yard.yard_map(sha256(STEP))
    change(data)
    out = Path(FOLDER.name) / f"{name}.json"
    code, stdout, err = run("--cad", STEP, "--map", write_map(FOLDER.name, f"{name}-map.json", data), "--out", out)
    return code, stdout, err, json.loads(out.read_text(encoding="utf-8")) if out.is_file() else None


def plate(turn_deg):
    """A plate whose big front face looks along +x, turned turn_deg about the vertical through the origin."""
    return settled(moved(shapes.box((-5, -150, -100), (5, 150, 100)), matrix.rotation((0, 0, 0), (0, 0, 1), turn_deg)))


class Headings(unittest.TestCase):
    def test_a_heading_straight_along_minus_x_is_180_whatever_the_sign_of_its_zero(self):
        """Catches the same facing written as -180 or as 180 depending on the sign of a floating-point zero in its normal,
        so two copies that face one way read as facing two ways (H1-10). Every heading is in (-180, 180]."""
        for normal in ([-1.0, 0.0, 0.0], [-1.0, -0.0, 0.0], [-1.0, -1e-17, 0.0], [-1.0, 1e-17, 0.0]):
            self.assertEqual(field_geometry.heading_of(normal), 180.0, normal)

    def test_a_face_turned_either_way_round_to_minus_x_gives_180(self):
        """Catches the same, from real faces: a plate turned +180 and one turned -180 face the same way and give the same
        heading."""
        for turn in (180, -180):
            self.assertEqual(pose({"p": stand_in(plate(turn))}, [-1, 0, 0])["heading"], 180.0, turn)

    def test_control_headings_inside_the_range_keep_their_sign(self):
        """Control: the range is (-180, 180], not [0, 360): a face looking along -y is -90, and faces just either side of
        -x are -179 and 179, so the check above is about -180 alone."""
        self.assertEqual(field_geometry.heading_of([0.0, -1.0, 0.0]), -90.0)
        self.assertEqual(pose({"p": stand_in(plate(-179))}, [-1, 0, 0])["heading"], -179.0)
        self.assertEqual(pose({"p": stand_in(plate(179))}, [-1, 0, 0])["heading"], 179.0)


class ConfigurationClaims(unittest.TestCase):
    def test_a_part_in_two_pieces_of_a_later_configuration_is_refused(self):
        """Catches one part counted twice within one configuration of a moving structure, which doubles a collision
        piece, when an earlier configuration already took the part (H1-13)."""
        def change(data):
            data["items"][4]["shape"]["configurations"]["raised"] = {
                "pieces": [{"parts": ["*/Gate down"]}, {"parts": ["*/Gate down", "*/Gate up"]}]}
        code, _, err, record = extract_with(change, "twice-raised")
        self.assertEqual((code, record), (1, None))
        self.assertIn("Yard/Gate down", err)

    def test_control_a_part_reused_across_configurations_is_accepted(self):
        """Control: one part in one piece of each configuration is how a moving structure keeps a part that does not move,
        and is accepted."""
        def change(data):
            data["items"][4]["shape"]["configurations"]["raised"] = {"pieces": [{"parts": ["*/Gate down"]}, {"parts": ["*/Gate up"]}]}
        code, _, err, record = extract_with(change, "kept-raised")
        self.assertEqual((code, err), (0, ""))
        gate = next(i for i in record["items"] if i["of"] == "GATE")
        self.assertEqual(gate["configurations"]["raised"]["source"]["cadParts"], ["Yard/Gate down", "Yard/Gate up"])


class SplitFrontFaces(unittest.TestCase):
    def test_a_front_face_split_into_unequal_faces_in_one_plane_is_refused(self):
        """Catches a pose taken from the larger piece of a front face split in one plane, whose centre is not the whole
        face's (H1-17): it is refused, with a hint, as equal pieces already are."""
        parts = {"a": stand_in(shapes.box((0, 0, 0), (1000, 20, 500))), "b": stand_in(shapes.box((1200, 0, 0), (2000, 20, 500)))}
        with self.assertRaises(DesignError) as caught:
            pose(parts, [0, -1, 0])
        self.assertIn("one plane", str(caught.exception))
        self.assertTrue(caught.exception.fix)

    def test_control_unequal_parallel_faces_in_different_planes_still_give_the_larger(self):
        """Control: the same plates with one set back 100 mm are not one split face; the larger still gives the pose."""
        parts = {"a": stand_in(shapes.box((0, 0, 0), (1000, 20, 500))), "b": stand_in(shapes.box((1200, 100, 0), (2000, 120, 500)))}
        self.assertTrue(math.dist(pose(parts, [0, -1, 0])["at"], [0.5, 0.0, 0.25]) < 1e-6)

    def test_a_split_front_face_whose_smaller_piece_is_under_half_the_largest_is_refused(self):
        """Catches a small piece of a split front face (40 % of the largest face) dropping out of the faces big enough to
        give a pose before the split is looked for, so the larger piece's centre is taken silently (H2-6)."""
        parts = {"a": stand_in(shapes.box((0, 0, 0), (1000, 20, 500))), "b": stand_in(shapes.box((1200, 0, 0), (1600, 20, 500)))}
        with self.assertRaises(DesignError) as caught:
            pose(parts, [0, -1, 0])
        self.assertIn("one plane", str(caught.exception))

    def test_control_a_small_plate_set_back_does_not_split_the_front_face(self):
        """Control: the same 40 % plate set back 100 mm is in another plane, so the larger plate still gives the pose."""
        parts = {"a": stand_in(shapes.box((0, 0, 0), (1000, 20, 500))), "b": stand_in(shapes.box((1200, 100, 0), (1600, 120, 500)))}
        self.assertTrue(math.dist(pose(parts, [0, -1, 0])["at"], [0.5, 0.0, 0.25]) < 1e-6)


class KernelVersion(unittest.TestCase):
    def test_the_extraction_says_which_cad_kernel_it_ran_with_and_the_record_does_not(self):
        """Catches an extraction that does not say which CAD kernel version made it, so the map's author cannot note it, or
        one that writes it into the record, which would then change with every kernel upgrade (H1-15)."""
        code, stdout, _, record = extract_with(lambda data: None, "kernel")
        self.assertEqual(code, 0)
        ocp = metadata.version("cadquery-ocp")
        self.assertIn(f"cadquery-ocp {ocp}", stdout)
        self.assertNotIn(ocp, json.dumps(record))


def listed(*extra):
    code, stdout, err = run("--cad", STEP, "--list-parts", *extra)
    return code, stdout, err


class ListParts(unittest.TestCase):
    def test_every_part_is_listed_with_a_rough_box_in_the_files_own_frame(self):
        """Catches a part list that leaves a part out, names it differently from the names a map's patterns match, gives
        its box in another frame or unit, or hides an empty part (H1-19)."""
        code, stdout, err = listed()
        self.assertEqual(code, 0, err)
        lines = stdout.splitlines()
        comments = [line for line in lines if line.startswith("#")]
        rows = [line.split("\t") for line in lines if not line.startswith("#")]
        self.assertEqual("\t".join(rows[0]), LIST_HEADER)
        self.assertTrue(any(sha256(STEP) in line for line in comments), comments)
        self.assertTrue(any(f"cadquery-ocp {metadata.version('cadquery-ocp')}" in line for line in comments), comments)
        named = {row[0]: row for row in rows[1:]}
        wanted = set(field_geometry.read_parts(STEP, matrix.IDENTITY))
        self.assertEqual(set(named), wanted)
        self.assertEqual(len(rows) - 1, len(wanted))
        self.assertTrue(all(len(row) == 8 for row in rows), rows)
        box = [float(v) for v in named["Yard/Rail"][1:7]]          # field x -3..3 m, y -2..-1.95 m, z 0..0.5 m, in CAD X, Y, Z
        for found, want in zip(box, [1000, 10, -3500, 7000, 510, -3450]):
            self.assertAlmostEqual(found, want, delta=1.0)
        self.assertEqual(named["Yard/Rail"][7], "")
        self.assertEqual(named["Yard/Lamp"][1:7], [""] * 6)
        self.assertIn("no solid", named["Yard/Lamp"][7])

    def test_the_list_works_out_no_volume(self):
        """Catches a part list that measures every part's solids, which takes minutes on a whole field."""
        with mock.patch.object(field_geometry.props, "volume", side_effect=AssertionError("a volume was worked out")):
            code, _, err = listed()
        self.assertEqual((code, err.count("Error")), (0, 0), err)

    def test_control_an_extraction_does_work_out_volumes(self):
        """Control: the same patch stops an extraction, which measures the parts its items name, so the test above would
        catch a list that did the same."""
        with mock.patch.object(field_geometry.props, "volume", side_effect=AssertionError("a volume was worked out")):
            with self.assertRaises(AssertionError):
                extract_with(lambda data: None, "volumes")

    def test_a_list_with_a_map_or_an_out_file_is_refused_and_an_extraction_needs_both(self):
        """Catches --list-parts silently ignoring a map or out file the user gave, and an extraction run with neither."""
        for extra in (("--map", "cad.json"), ("--out", "x.json")):
            code, _, err = listed(*extra)
            self.assertEqual(code, 1, extra)
            self.assertIn("--list-parts", err)
        code, _, err = run("--cad", STEP)
        self.assertEqual(code, 1)
        self.assertIn("--map", err)


if __name__ == "__main__":
    unittest.main()
