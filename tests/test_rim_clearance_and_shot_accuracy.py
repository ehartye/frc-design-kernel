"""Season-neutral tests for top-opening rim clearance, backboard clipping, and shot accuracy QC."""

from __future__ import annotations

from math import radians
import unittest
from xml.etree.ElementTree import Element

from frc_design_kernel.trials.ai_targets import _find_solvable_pose
from frc_design_kernel.trials.concept_geometry import PolygonObstacle
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    solve_ballistic_lead,
)
from frc_design_kernel.trials.concept_staging import _clip_segment_to_poly, append_hollow_opening_rim_xml
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.match_qc import evaluate_match_qc
from frc_design_kernel.trials.role_ai import load_role_policy
from frc_design_kernel.trials.spatial_oracle import check_ballistic_clearance


def _make_shooter_spec(
    *,
    elev_min_deg: float = 65.0,
    elev_max_deg: float = 65.0,
    success_fraction: float = 0.88,
) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="test-shooter",
        name="Test Shooter",
        frame_x_m=0.67,
        frame_y_m=0.67,
        bumper_m=0.08,
        stowed_height_m=0.50,
        max_height_m=0.50,
        max_reach_m=0.25,
        mass_kg=45.0,
        top_speed_mps=4.5,
        accel_mps2=4.5,
        rot_rad_s=4.8,
        capacity=12,
        transfer_s=0.15,
        inputs=(IntakePortSpec("in", "front", 0.55, 0.16, 0.7, 0.25),),
        outputs=(
            OutputPortSpec(
                id="out",
                face="front",
                kind="ranged",
                seconds_per_piece=0.15,
                requires_stop=True,
                success_fraction=success_fraction,
                release_height_m=0.45,
                launch_speed_min_mps=5.0,
                launch_speed_max_mps=10.5,
                elev_min_rad=radians(elev_min_deg),
                elev_max_rad=radians(elev_max_deg),
            ),
        ),
    )


class RimClearanceAndShotAccuracyTests(unittest.TestCase):
    def test_clip_segment_to_poly_trims_partial_backboard_edges(self) -> None:
        """Catches a regression where clip segment to poly trims partial backboard edges no longer holds."""
        clip_poly = ((2.77, -0.74), (3.66, -0.74), (3.66, 0.74), (2.77, 0.74))
        clipped = _clip_segment_to_poly((3.95, 0.53), (3.34, 0.53), clip_poly)
        self.assertIsNotNone(clipped)
        assert clipped is not None
        xs = sorted((clipped[0][0], clipped[1][0]))
        self.assertAlmostEqual(xs[0], 3.34, places=2)
        self.assertAlmostEqual(xs[1], 3.66, places=2)

        outline = (
            (4.26, 0.0, 1.83),
            (3.95, 0.53, 1.83),
            (3.34, 0.53, 1.83),
            (3.03, 0.0, 1.83),
            (3.34, -0.53, 1.83),
            (3.95, -0.53, 1.83),
        )
        world = Element("worldbody")
        append_hollow_opening_rim_xml(world, 1, 0, outline, 1.26, 3.06, wall_thick=0.055, clip_plan=clip_poly)
        geoms = list(world)
        self.assertEqual(len(geoms), 4)
        for g in geoms:
            pos = [float(v) for v in g.attrib["pos"].split()]
            size = [float(v) for v in g.attrib["size"].split()]
            self.assertLessEqual(pos[0] + size[0], 3.70)

    def test_solve_ballistic_lead_rejects_wall_brick_and_uses_full_elevation_band(self) -> None:
        """Catches a regression where solve ballistic lead rejects wall brick and uses full elevation band no longer holds."""
        fixed_65 = _make_shooter_spec(elev_min_deg=65.0, elev_max_deg=65.0).output
        target_xyz = (3.645, 0.0, 1.829)
        close_sol = solve_ballistic_lead(
            (4.75, 0.0, 0.45),
            target_xyz,
            fixed_65,
            opening_normal=(0.0, 0.0, -1.0),
            rim_outer_radius_m=0.667,
            rim_clearance_m=0.16,
        )
        self.assertIsNone(close_sol)

        clear_sol = solve_ballistic_lead(
            (5.90, 0.0, 0.45),
            target_xyz,
            fixed_65,
            opening_normal=(0.0, 0.0, -1.0),
            rim_outer_radius_m=0.667,
            rim_clearance_m=0.16,
        )
        self.assertIsNotNone(clear_sol)

        # Variable hood up to 74 deg can clear closer than a 65 deg cap allows.
        steep_hood = _make_shooter_spec(elev_min_deg=45.0, elev_max_deg=74.0).output
        steep_sol = solve_ballistic_lead(
            (5.30, 0.0, 0.45),
            target_xyz,
            steep_hood,
            opening_normal=(0.0, 0.0, -1.0),
            rim_outer_radius_m=0.667,
            rim_clearance_m=0.16,
        )
        self.assertIsNotNone(steep_sol)

    def test_find_solvable_pose_steps_back_from_rim_shadow(self) -> None:
        """Catches a regression where find solvable pose steps back from rim shadow no longer holds."""
        spec = _make_shooter_spec(elev_min_deg=65.0, elev_max_deg=65.0)
        pol = load_role_policy(
            {
                "format": 1,
                "label": "Test",
                "behaviors": [{"module": "score_target", "priority": 2.0}],
            },
            native_areas=("zone.home blue 1",),
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (5.5, 0.0), 3.14159)
        graph = CorridorGraph(
            points={"a": NavNode("a", 5.0, 0.0, "home"), "b": NavNode("b", 6.5, 0.0, "home")},
            edges=(NavEdge("a", "b", max_width_m=2.0),),
        )
        tgt = ScoringTargetSpec(
            alliance="BLUE",
            opening_key="thing.goal-opening blue 1",
            center_xyz=(3.645, 0.0, 1.829),
            shoot_xy=(4.99, 0.0),
            shoot_poses_xy=((4.99, 0.0),),
            opening_normal=(0.0, 0.0, -1.0),
            opening_radius_m=0.53,
            rim_outer_radius_m=0.667,
            rim_clearance_m=0.16,
        )
        scenario = ConceptMatchScenario(
            id="rim-stepback",
            title="Rim stepback test",
            scope="synthetic",
            robots=(entry,),
            stock=(),
            piece_radius_m=0.075,
            piece_mass_kg=0.215,
            graph=graph,
            scoring_targets={"BLUE": tgt},
            bounds_xy=(-8.0, 8.0, -4.0, 4.0),
        )
        pose_xy, ok_pose, _, r_s, _ = _find_solvable_pose(
            entry, scenario, (5.5, 0.0), spec.to_envelope(), {}, False, tgt, spec.output, (), {},
        )
        self.assertTrue(ok_pose)
        self.assertIsNotNone(r_s)
        self.assertGreaterEqual(pose_xy[0], 5.85)

    def test_match_qc_flags_unintended_low_accuracy_but_allows_intentional(self) -> None:
        """Catches a regression where match qc flags unintended low accuracy but allows intentional no longer holds."""
        pol = load_role_policy(
            {
                "format": 1,
                "label": "Test",
                "behaviors": [{"module": "score_target", "priority": 2.0}],
            },
            native_areas=("zone.home blue 1",),
        )
        graph = CorridorGraph(points={"a": NavNode("a", 0.0, 0.0, "home")}, edges=())

        high_bot = RobotEntry("B1", "BLUE", 1, _make_shooter_spec(success_fraction=0.88), pol, (0.0, 0.0), 0.0)
        sc_high = ConceptMatchScenario("qc-high", "QC high", "synthetic", (high_bot,), (), 0.075, 0.215, graph, {})
        verdict_fail = evaluate_match_qc(
            sc_high,
            {"shotCounts": {"B1": 100}, "placedCounts": {"B1": 0}, "openingPassages": {"B1": 20}},
            [],
            (),
            duration_s=60.0,
        )
        self.assertFalse(verdict_fail["passed"])
        self.assertIn("unintended_low_shot_accuracy", [f["code"] for f in verdict_fail["failures"]])

        low_bot = RobotEntry("B1", "BLUE", 1, _make_shooter_spec(success_fraction=0.35), pol, (0.0, 0.0), 0.0)
        sc_low = ConceptMatchScenario("qc-low", "QC low", "synthetic", (low_bot,), (), 0.075, 0.215, graph, {})
        verdict_pass = evaluate_match_qc(
            sc_low,
            {"shotCounts": {"B1": 40}, "placedCounts": {"B1": 0}, "openingPassages": {"B1": 12}},
            [],
            (),
            duration_s=60.0,
        )
        self.assertTrue(verdict_pass["passed"])

    def test_spatial_oracle_rejects_rim_shadow_and_side_wall_brick(self) -> None:
        """Catches ranged shots clipping goal side-walls or rim shadows that vacuum solve_ballistic_lead ignored."""
        spec = _make_shooter_spec(elev_min_deg=65.0, elev_max_deg=65.0)
        target_xyz = (3.645, 0.0, 1.829)
        side_wall = PolygonObstacle("thing.goal-wall blue 1", ((3.1, 0.52), (4.2, 0.52), (4.2, 0.72), (3.1, 0.72)), 0.0, 2.2)

        # Failing control 1: too close (rim shadow).
        close_res = check_ballistic_clearance(
            (4.75, 0.0, 0.45), target_xyz, spec.output,
            field_obstacles=(side_wall,), opening_normal=(0.0, 0.0, -1.0),
            rim_outer_radius_m=0.667, rim_clearance_m=0.16, robot_yaw_rad=3.14159,
        )
        self.assertFalse(close_res.feasible)
        self.assertIn(close_res.reason, ("no_arc", "aperture_angle"))

        # Failing control 2: shooting diagonally across the solid side wall hits obstacle_occluded.
        side_res = check_ballistic_clearance(
            (3.645, 2.20, 0.45), target_xyz, spec.output,
            field_obstacles=(side_wall,), opening_normal=(0.0, 0.0, -1.0),
            rim_outer_radius_m=0.667, rim_clearance_m=0.16, robot_yaw_rad=-1.5708,
        )
        self.assertFalse(side_res.feasible)
        self.assertEqual(side_res.reason, "obstacle_occluded")

        # Stepped-back clear approach along -X passes cleanly.
        clear_res = check_ballistic_clearance(
            (5.90, 0.0, 0.45), target_xyz, spec.output,
            field_obstacles=(side_wall,), opening_normal=(0.0, 0.0, -1.0),
            rim_outer_radius_m=0.667, rim_clearance_m=0.16, robot_yaw_rad=3.14159,
        )
        self.assertTrue(clear_res.feasible, clear_res)


if __name__ == "__main__":
    unittest.main()
