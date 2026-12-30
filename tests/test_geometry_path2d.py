"""Unit tests and negative controls for pure-stdlib frc_design_kernel.geometry."""
import subprocess
import sys
from types import SimpleNamespace
import unittest

from frc_design_kernel.geometry import (
    Obstacle2D,
    distance_to_polygon,
    distance_to_segment,
    find_circuit_2d,
    find_path_2d,
    obstacle_map_from_field,
    obstacle_map_from_polygons,
    overlapping_rule_zone_ids,
    point_in_polygon,
    polygon_aabb,
    polyline_length_3d,
)
from frc_design_kernel.geometry.packing import pack_bay_centers_pure


def _rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class GeometryPath2DTests(unittest.TestCase):
    def test_point_in_polygon_and_boundary_distances(self):
        """Catches broken ray casting or segment/polygon distance math."""
        sq = _rect(0.0, 0.0, 4.0, 2.0)
        self.assertTrue(point_in_polygon((2.0, 1.0), sq))
        self.assertFalse(point_in_polygon((5.0, 1.0), sq))
        self.assertFalse(point_in_polygon((1.0, 1.0), [(0.0, 0.0), (1.0, 1.0)]))
        self.assertEqual(polygon_aabb(sq), (0.0, 4.0, 0.0, 2.0))
        self.assertAlmostEqual(distance_to_segment(1.0, 3.0, 0.0, 0.0, 4.0, 0.0), 3.0)
        self.assertAlmostEqual(distance_to_polygon(2.0, 1.0, sq), 0.0)
        self.assertAlmostEqual(distance_to_polygon(6.0, 1.0, sq), 2.0)
        self.assertAlmostEqual(polyline_length_3d([[0, 0, 0], [3, 4, 0], [3, 4, 12]]), 17.0)

    def test_obstacle_avoidance_and_closed_circuit_return(self):
        """Catches paths that pass through obstacles or fail to close a circuit back to waypoint 0."""
        obs_map = obstacle_map_from_polygons(
            [_rect(-6.0, -3.5, 6.0, 3.5)],
            obstacles=[{"poly": _rect(-0.6, -1.2, 0.6, 1.2), "z_min_m": 0.0, "z_max_m": 1.2, "tag": "pillar"}],
            step_m=0.20,
        )
        path = find_path_2d((-3.0, 0.0), (3.0, 0.0), obs_map, clearance_r=0.40)
        self.assertGreater(len(path), 3)
        for px, py, _pz in path:
            self.assertFalse(point_in_polygon((px, py), _rect(-0.6, -1.2, 0.6, 1.2)))
            self.assertGreaterEqual(distance_to_polygon(px, py, _rect(-0.6, -1.2, 0.6, 1.2)), 0.35)

        loop = find_circuit_2d([(-3.0, 0.0), (3.0, 0.0), (3.0, 2.0)], obs_map, closed=True, clearance_r=0.40)
        self.assertGreater(len(loop), 5)
        self.assertAlmostEqual(loop[0][0], -3.0, places=2)
        self.assertAlmostEqual(loop[0][1], 0.0, places=2)
        self.assertAlmostEqual(loop[-1][0], loop[0][0], places=2)
        self.assertAlmostEqual(loop[-1][1], loop[0][1], places=2)

    def test_control_blocked_wall_returns_empty_path(self):
        """Control: catches a pathfinder that ignores impassable barriers and returns a bogus route."""
        obs_map = obstacle_map_from_polygons(
            [_rect(-5.0, -2.0, 5.0, 2.0)],
            obstacles=[Obstacle2D(poly=tuple(_rect(-0.5, -2.0, 0.5, 2.0)), z_min_m=0.0, z_max_m=2.0, tag="wall")],
            step_m=0.20,
        )
        self.assertEqual(find_path_2d((-3.0, 0.0), (3.0, 0.0), obs_map, clearance_r=0.35), [])
        self.assertEqual(find_circuit_2d([(-3.0, 0.0), (3.0, 0.0)], obs_map, closed=True, clearance_r=0.35), [])

    def test_ramps_and_overhangs_queries(self):
        """Catches ramp elevation interpolation or overhead obstacle detection regressions."""
        field = SimpleNamespace(items=[
            SimpleNamespace(of="zone.field-space", pieces=[SimpleNamespace(plan=_rect(-6.0, -3.5, 6.0, 3.5), band=(0.0, 0.0))]),
            SimpleNamespace(of="thing.low-ramp", traversable=True, pieces=[SimpleNamespace(plan=_rect(-1.0, -1.0, 1.0, 1.0), band=(0.0, 0.14), traversable=True)]),
            SimpleNamespace(of="thing.arch-bar", traversable=False, pieces=[SimpleNamespace(plan=_rect(2.0, -1.0, 2.6, 1.0), band=(0.75, 0.90), traversable=False)]),
        ])
        omap = obstacle_map_from_field(field, step_m=0.20)
        self.assertFalse(omap.is_free(0.0, 0.0, allow_ramps=False))
        self.assertTrue(omap.is_free(0.0, 0.0, allow_ramps=True))
        self.assertAlmostEqual(omap.elevation_at(0.0, 0.0), 0.14, places=2)
        self.assertEqual(omap.ramps_crossed([[0.0, 0.0, 0.14]]), [("low-ramp", "Low Ramp")])
        self.assertEqual(omap.overhangs_under([[2.3, 0.0, 0.0]], min_height_m=0.50), [(0.75, "arch-bar", "Arch Bar")])

    def test_overlapping_rule_zone_ids_distinguishes_shared_and_distinct(self):
        """Catches overlapping_rule_zone_ids failing to skip shared whole-field zones or falsely skipping distinct sides."""
        shape = SimpleNamespace(name="SHAPE")
        blue = SimpleNamespace(name="BLUE")
        red = SimpleNamespace(name="RED")
        field = SimpleNamespace(items=[
            SimpleNamespace(kind=shape, of="zone.whole-field", alliance=blue, pieces=[SimpleNamespace(plan=_rect(-8, -4, 8, 4))]),
            SimpleNamespace(kind=shape, of="zone.whole-field", alliance=red, pieces=[SimpleNamespace(plan=_rect(-8, -4, 8, 4))]),
            SimpleNamespace(kind=shape, of="zone.side-bay", alliance=blue, pieces=[SimpleNamespace(plan=_rect(-8, -4, -4, 4))]),
            SimpleNamespace(kind=shape, of="zone.side-bay", alliance=red, pieces=[SimpleNamespace(plan=_rect(4, -4, 8, 4))]),
        ])
        self.assertEqual(overlapping_rule_zone_ids(field), {"zone.whole-field"})

    def test_pack_bay_centers_pure_matches_sphere_bay(self):
        """Catches regressions in pure-stdlib bay packing extracted from measure.cargo_probe."""
        cargo = {"pieceShape": "sphere", "pieceNarrowMm": 100.0, "pieceVolumeMm3": 523598.8}
        pts = pack_bay_centers_pure([[0.0, 0.0, 0.0, 220.0, 220.0, 120.0]], cargo)
        self.assertGreaterEqual(len(pts), 4)

    def test_no_cadquery_ocp_import_for_polygon_pathfinding(self):
        """Catches accidental runtime coupling from frc_design_kernel.geometry to cadquery-ocp or game_model."""
        code = (
            "import sys; "
            "from frc_design_kernel.geometry import obstacle_map_from_polygons, find_path_2d, overlapping_rule_zone_ids; "
            "m = obstacle_map_from_polygons([[(-4,-2),(4,-2),(4,2),(-4,2)]], [{'poly':[(-0.5,-0.5),(0.5,-0.5),(0.5,0.5),(-0.5,0.5)]}]); "
            "p = find_path_2d((-2.5,0),(2.5,0),m); assert len(p) > 2; "
            "assert not any(k.startswith(('OCP', 'cadquery', 'game_model', 'mujoco')) for k in sys.modules), "
            "[k for k in sys.modules if k.startswith(('OCP', 'cadquery', 'game_model', 'mujoco'))]"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)


if __name__ == "__main__":
    unittest.main()
