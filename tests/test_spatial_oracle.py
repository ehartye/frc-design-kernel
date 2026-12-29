"""Season-neutral tests for 3D ballistic occlusion oracle, pose sampling, and target discovery."""

from __future__ import annotations

from math import hypot, pi, radians
import random
import unittest

from game_model.cli import load as load_season
from game_model.geometry_types import GeometryKind, ItemSource, PlanPiece
from game_model.vocab import Alliance, Blank

from frc_design_kernel.trials.concept_geometry import PolygonObstacle
from frc_design_kernel.trials.concept_spec import (
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    ScoringTargetSpec,
    heading_error,
)
from frc_design_kernel.trials.corridor_compiler import compile_field_graph
from frc_design_kernel.trials.corridor_cache import _pt_in_poly
from frc_design_kernel.trials.spatial_oracle import (
    _in_target_interior,
    _segment_prism_distance,
    _trajectory_obstacle_clearance,
    check_ballistic_clearance,
    compute_feasible_scoring_footprint,
    discover_scoring_targets_from_field,
    sample_feasible_launch_poses,
)


def _shooter_spec(
    *,
    face: str = "front",
    elev_min_deg: float = 55.0,
    elev_max_deg: float = 65.0,
    has_turret: bool = False,
    turret_deg: float = 0.0,
) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="synth-shooter",
        name="Synthetic Shooter",
        frame_x_m=0.68,
        frame_y_m=0.68,
        bumper_m=0.08,
        stowed_height_m=0.52,
        max_height_m=1.20,
        max_reach_m=0.30,
        mass_kg=45.0,
        top_speed_mps=4.5,
        accel_mps2=4.5,
        rot_rad_s=5.0,
        capacity=4,
        transfer_s=0.15,
        inputs=(IntakePortSpec("in", "front", 0.50, 0.15, 0.6, 0.3),),
        outputs=(
            OutputPortSpec(
                id="out",
                face=face,
                kind="ranged",
                seconds_per_piece=0.25,
                release_height_m=0.48,
                launch_speed_min_mps=4.5,
                launch_speed_max_mps=12.0,
                elev_min_rad=radians(elev_min_deg),
                elev_max_rad=radians(elev_max_deg),
                has_turret=has_turret,
                turret_min_rad=radians(-turret_deg),
                turret_max_rad=radians(turret_deg),
            ),
        ),
    )


class _FakeOpening:
    def __init__(self, of: str, alliance: Alliance, copy: int, outline, through):
        self.kind = GeometryKind.OPENING
        self.of = of
        self.alliance = alliance
        self.copy = copy
        self.outline = outline
        self.through = through
        self.pieces = ()
        self.configurations = ()
        self.source = ItemSource()


class _FakeShape:
    def __init__(self, of: str, alliance: Alliance, copy: int, plan, band):
        self.kind = GeometryKind.SHAPE
        self.of = of
        self.alliance = alliance
        self.copy = copy
        self.pieces = (PlanPiece(plan=plan, band=band),)
        self.configurations = ()
        self.source = ItemSource()


class _FakeField:
    def __init__(self, boundary, items):
        self.boundary = boundary
        self.items = tuple(items)

    def item(self, of, alliance, copy):
        return next((i for i in self.items if i.of == of and i.alliance == alliance and i.copy == copy), None)


class SpatialOracleTests(unittest.TestCase):
    def test_ballistic_clearance_rejects_backboard_and_truss_while_allowing_target_interior(self) -> None:
        """Catches arcs colliding with overhead trusses, backboards, or goal walls vs false target self-occlusion."""
        port = _shooter_spec(elev_min_deg=42.0, elev_max_deg=72.0).output
        target_xyz = (4.0, 0.0, 1.85)
        muzzle_xyz = (6.2, 0.0, 0.48)

        # Target's own solid hull covers (4.0, 0.0) up to 1.85 m, plus lower base below 1.25 m.
        target_hull = PolygonObstacle("thing.goal blue 1", ((3.4, -0.55), (4.6, -0.55), (4.6, 0.55), (3.4, 0.55)), 0.0, 1.85)
        # Clear overhead shot enters interior aperture from above -> ok.
        ok_res = check_ballistic_clearance(
            muzzle_xyz, target_xyz, port,
            field_obstacles=(target_hull,), target_thing_id="thing.goal blue 1",
            opening_normal=(0.0, 0.0, -1.0), rim_outer_radius_m=0.55,
            robot_yaw_rad=pi, dispersion_sigma_m=0.06,
        )
        self.assertTrue(ok_res.feasible, ok_res)
        self.assertEqual(ok_res.reason, "ok")

        # Failing control 1: solid backboard wall behind/beside target blocks the approach from behind.
        backboard = PolygonObstacle("thing.backboard blue 1", ((3.20, -0.7), (3.35, -0.7), (3.35, 0.7), (3.20, 0.7)), 1.4, 2.8)
        brick_res = check_ballistic_clearance(
            (1.8, 0.0, 0.48), target_xyz, port,
            field_obstacles=(target_hull, backboard), target_thing_id="thing.goal blue 1",
            opening_normal=(0.0, 0.0, -1.0), rim_outer_radius_m=0.55,
            robot_yaw_rad=0.0, dispersion_sigma_m=0.06,
        )
        self.assertFalse(brick_res.feasible)
        self.assertEqual(brick_res.reason, "obstacle_occluded")

        # Failing control 2: fixed-angle high arc hits mid-flight overhead crossbar; variable hood clears beneath it.
        crossbar = PolygonObstacle("thing.truss none 1", ((4.9, -2.0), (5.3, -2.0), (5.3, 2.0), (4.9, 2.0)), 2.25, 2.75)
        fixed_high = _shooter_spec(elev_min_deg=68.0, elev_max_deg=68.0).output
        hit_truss = check_ballistic_clearance(
            muzzle_xyz, target_xyz, fixed_high,
            field_obstacles=(crossbar,), opening_normal=(0.0, 0.0, -1.0),
            rim_outer_radius_m=0.55, robot_yaw_rad=pi, dispersion_sigma_m=0.06,
        )
        self.assertFalse(hit_truss.feasible)
        self.assertEqual(hit_truss.reason, "obstacle_occluded")

        # Variable hood (42..72 deg) finds a flatter trajectory passing underneath the crossbar.
        clear_truss = check_ballistic_clearance(
            muzzle_xyz, target_xyz, port,
            field_obstacles=(crossbar,), opening_normal=(0.0, 0.0, -1.0),
            rim_outer_radius_m=0.55, robot_yaw_rad=pi, dispersion_sigma_m=0.06,
        )
        self.assertTrue(clear_truss.feasible, clear_truss)

    def test_ballistic_clearance_checks_dispersion_yaw_and_launch_zones(self) -> None:
        """Catches narrow apertures clipping under dispersion, fixed-port yaw violations, and illegal launch zones."""
        port = _shooter_spec(elev_min_deg=55.0, elev_max_deg=65.0).output
        target_xyz = (4.0, 0.0, 1.80)
        muzzle_xyz = (6.2, 0.0, 0.48)

        # Control 1: narrow aperture (0.12 m half-extent) clips with piece_radius=0.075 + sigma=0.08 = 0.155 m.
        disp_fail = check_ballistic_clearance(
            muzzle_xyz, target_xyz, port,
            opening_normal=(0.0, 0.0, -1.0), aperture_half_extents_m=(0.12, 0.12, 0.25),
            robot_yaw_rad=pi, dispersion_sigma_m=0.08,
        )
        self.assertFalse(disp_fail.feasible)
        self.assertEqual(disp_fail.reason, "dispersion_clipped")

        # Control 2: fixed-port facing away (yaw=0.0 instead of pi) fails turret_limit.
        yaw_fail = check_ballistic_clearance(
            muzzle_xyz, target_xyz, port,
            opening_normal=(0.0, 0.0, -1.0), rim_outer_radius_m=0.55,
            robot_yaw_rad=0.0, dispersion_sigma_m=0.06,
        )
        self.assertFalse(yaw_fail.feasible)
        self.assertEqual(yaw_fail.reason, "turret_limit")

        # Control 3: muzzle outside allowed_launch_zones fails launch_zone_blocked.
        zone_fail = check_ballistic_clearance(
            muzzle_xyz, target_xyz, port,
            robot_yaw_rad=pi, allowed_launch_zones=(((0.0, -3.0), (4.5, -3.0), (4.5, 3.0), (0.0, 3.0)),),
        )
        self.assertFalse(zone_fail.feasible)
        self.assertEqual(zone_fail.reason, "launch_zone_blocked")

    def test_sample_poses_and_footprint_respect_port_face_yaw_and_fake_field(self) -> None:
        """Catches hardcoded yaw=0.0 pose checks and crashes on duck-typed partial FakeField fixtures."""
        boundary = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
        op = _FakeOpening(
            "thing.goal-opening", Alliance.BLUE, 1,
            ((3.6, -0.5, 1.80), (4.4, -0.5, 1.80), (4.4, 0.5, 1.80), (3.6, 0.5, 1.80)),
            (0.0, 0.0, -1.0),
        )
        pillar = _FakeShape("thing.pillar", Blank.NOT_APPLICABLE, 1, ((5.2, -0.4), (5.8, -0.4), (5.8, 0.4), (5.2, 0.4)), (0.0, 2.5))
        fake_field = _FakeField(boundary, (op, pillar))
        graph = compile_field_graph(fake_field)
        tgt = ScoringTargetSpec(
            alliance="BLUE", opening_key="thing.goal-opening blue 1",
            center_xyz=(4.0, 0.0, 1.80), shoot_xy=(6.0, 0.0),
            opening_normal=(0.0, 0.0, -1.0), opening_radius_m=0.45, rim_outer_radius_m=0.55,
        )
        back_bot = _shooter_spec(face="back", elev_min_deg=55.0, elev_max_deg=65.0)
        poses = sample_feasible_launch_poses(tgt, back_bot, fake_field, graph, max_poses=6)
        self.assertGreaterEqual(len(poses), 1)
        for px, py, pyaw in poses:
            # Back-facing shooter must orient its back toward target (front away from target).
            to_tgt = hypot(4.0 - px, 0.0 - py)
            self.assertGreater(to_tgt, 1.0)
            from math import atan2
            expected_yaw = heading_error(atan2(0.0 - py, 4.0 - px) - pi, 0.0)
            self.assertLess(abs(heading_error(pyaw, expected_yaw)), 0.05)

        rings = compute_feasible_scoring_footprint(tgt, back_bot, fake_field, graph)
        self.assertGreaterEqual(len(rings), 1)
        self.assertGreaterEqual(len(rings[0]), 4)

        # Failing control: impossible launch zone outside field produces 0 feasible poses and 0 rings.
        blocked_poses = sample_feasible_launch_poses(
            tgt, back_bot, fake_field, graph,
            allowed_launch_zones=(((10.0, 10.0), (11.0, 10.0), (11.0, 11.0), (10.0, 11.0)),),
        )
        self.assertEqual(blocked_poses, [])
        self.assertEqual(
            compute_feasible_scoring_footprint(
                tgt, back_bot, fake_field, graph,
                allowed_launch_zones=(((10.0, 10.0), (11.0, 10.0), (11.0, 11.0), (10.0, 11.0)),),
            ),
            [],
        )

    def test_discover_scoring_targets_from_field_excludes_endgame_and_filters_reach(self) -> None:
        """Catches endgame structures leaking into scoring targets and unreachable elevated targets slipping through."""
        ex_season = load_season("example")
        boundary = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
        bin_shape = _FakeShape("thing.bin", Alliance.BLUE, 1, ((5.0, -0.5), (5.8, -0.5), (5.8, 0.5), (5.0, 0.5)), (0.0, 1.50))
        perch_shape = _FakeShape("thing.perch", Alliance.BLUE, 1, ((6.5, -0.5), (7.0, -0.5), (7.0, 0.5), (6.5, 0.5)), (0.0, 1.90))
        fake_field = _FakeField(boundary, (bin_shape, perch_shape))

        all_tgts = discover_scoring_targets_from_field(ex_season, fake_field)
        ids = {t.resolved_id for t in all_tgts}
        self.assertIn("thing.bin blue 1", ids)
        self.assertNotIn("thing.perch blue 1", ids)

        # Failing control: a low-reach placer (place_height_max_m=0.80) filters out the 1.50 m bin target.
        low_placer = ConceptRobotSpec(
            id="low-placer", name="Low Placer", frame_x_m=0.68, frame_y_m=0.68, bumper_m=0.08,
            stowed_height_m=0.50, max_height_m=0.80, max_reach_m=0.25, mass_kg=45.0,
            top_speed_mps=4.0, accel_mps2=4.0, rot_rad_s=5.0, capacity=1, transfer_s=0.1,
            inputs=(IntakePortSpec("in", "front", 0.5, 0.15, 0.6, 0.3),),
            outputs=(OutputPortSpec("out", "front", "place", 0.4, place_height_min_m=0.2, place_height_max_m=0.80),),
        )
        filtered = discover_scoring_targets_from_field(ex_season, fake_field, bot_spec=low_placer)
        self.assertEqual(filtered, [])

    def test_ballistic_clearance_allows_tilted_hooded_opening_entry_from_front(self) -> None:
        """Catches false obstacle_occluded rejections on tilted front-entry openings beneath their own hood."""
        boundary = ((-8.5, -4.2), (8.5, -4.2), (8.5, 4.2), (-8.5, 4.2))
        hood = _FakeShape("thing.hooded-goal", Alliance.BLUE, 1, ((7.75, -2.05), (9.30, -2.05), (9.30, -0.83), (7.75, -0.83)), (1.98, 2.50))
        base = _FakeShape("thing.hooded-goal", Alliance.BLUE, 1, ((8.20, -2.60), (9.50, -2.60), (9.50, -0.25), (8.20, -0.25)), (0.0, 1.98))
        op = _FakeOpening(
            "thing.hooded-goal-opening", Alliance.BLUE, 1,
            ((8.04, -1.67, 2.04), (8.04, -1.21, 2.04), (8.04, -1.21, 2.04), (8.04, -1.67, 2.04)),
            (0.9703, 0.0, -0.2419),
        )
        fake_field = _FakeField(boundary, (hood, base, op))
        bot = _shooter_spec(elev_min_deg=25.0, elev_max_deg=72.0)
        tgt = ScoringTargetSpec(
            alliance="BLUE", opening_key="thing.hooded-goal-opening blue 1",
            center_xyz=(8.04, -1.44, 2.04), shoot_xy=(6.24, -1.44),
            opening_normal=(0.9703, 0.0, -0.2419), opening_radius_m=0.235, rim_outer_radius_m=0.228,
        )
        poses = sample_feasible_launch_poses(tgt, bot, fake_field, None, max_poses=4)
        self.assertGreaterEqual(len(poses), 1, "Tilted front-entry opening under own hood rejected all launch poses")

        # Failing control: shooting from behind the solid goal base must still be rejected.
        back_res = check_ballistic_clearance(
            (9.8, -1.44, 0.48), tgt.center_xyz, bot.output,
            field_obstacles=(
                PolygonObstacle("thing.hooded-goal blue 1", ((8.20, -2.60), (9.50, -2.60), (9.50, -0.25), (8.20, -0.25)), 0.0, 1.98),
            ),
            target_thing_id="thing.hooded-goal-opening",
            opening_normal=tgt.opening_normal, rim_outer_radius_m=tgt.rim_outer_radius_m, robot_yaw_rad=pi,
        )
        self.assertFalse(back_res.feasible)

    def test_sample_feasible_launch_poses_supports_asymmetric_turret_range(self) -> None:
        """Catches pose sampler orienting turret face straight at target when 0 rad is outside turret bounds."""
        boundary = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
        fake_field = _FakeField(boundary, ())
        tgt = ScoringTargetSpec(
            alliance="BLUE", opening_key="thing.goal-opening blue 1",
            center_xyz=(4.0, 0.0, 1.80), shoot_xy=(6.0, 0.0),
            opening_normal=(0.0, 0.0, -1.0), opening_radius_m=0.45, rim_outer_radius_m=0.55,
        )
        asym_bot = ConceptRobotSpec(
            id="asym-turret", name="Asym Turret", frame_x_m=0.68, frame_y_m=0.68, bumper_m=0.08,
            stowed_height_m=0.52, max_height_m=1.20, max_reach_m=0.30, mass_kg=45.0,
            top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=5.0, capacity=4, transfer_s=0.15,
            inputs=(IntakePortSpec("in", "front", 0.50, 0.15, 0.6, 0.3),),
            outputs=(OutputPortSpec(
                id="out", face="front", kind="ranged", seconds_per_piece=0.25, release_height_m=0.48,
                launch_speed_min_mps=4.5, launch_speed_max_mps=12.0, elev_min_rad=radians(50.0), elev_max_rad=radians(68.0),
                has_turret=True, turret_min_rad=radians(45.0), turret_max_rad=radians(135.0),
            ),),
        )
        poses = sample_feasible_launch_poses(tgt, asym_bot, fake_field, None, max_poses=4)
        self.assertGreaterEqual(len(poses), 1)
        for px, py, pyaw in poses:
            chk = check_ballistic_clearance((px, py, 0.48), tgt.center_xyz, asym_bot.output, robot_yaw_rad=pyaw)
            self.assertTrue(chk.feasible, chk)

    def test_trajectory_obstacle_clearance_aabb_pruning_matches_bruteforce(self) -> None:
        """Catches 3D segment AABB pruning or candidate sorting altering ballistic clearance on clear or occluded shots."""
        rng = random.Random(20261230)
        obs_list: list[PolygonObstacle] = []
        for idx in range(50):
            cx, cy = rng.uniform(-6.0, 6.0), rng.uniform(-4.0, 4.0)
            hx, hy = rng.uniform(0.15, 0.65), rng.uniform(0.15, 0.65)
            z0 = rng.uniform(0.0, 2.2)
            key = "thing.goal blue 1" if idx == 0 else f"thing.obs none {idx}"
            obs_list.append(PolygonObstacle(key, ((cx - hx, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy), (cx - hx, cy + hy)), z0, z0 + rng.uniform(0.2, 1.4)))

        def _brute(pts, target_xyz, tid, opening_normal):
            min_clr, t_xy = float("inf"), (target_xyz[0], target_xyz[1])
            base_tid = tid.removesuffix("-opening") if tid else ""
            front_entry = opening_normal is not None and opening_normal[2] >= -0.5 and hypot(float(opening_normal[0]), float(opening_normal[1])) > 0.35
            for obs in obs_list:
                key_owns = bool(tid and (obs.key == tid or obs.key == base_tid or obs.key.startswith(base_tid + " ")))
                owns = (_pt_in_poly(t_xy, obs.plan) or (key_owns and obs.z0 >= target_xyz[2] - 0.25)) and (not front_entry or obs.z0 >= target_xyz[2] - 0.25 or obs.z1 >= target_xyz[2])
                for k in range(len(pts) - 1):
                    p0, p1 = pts[k], pts[k + 1]
                    mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]), 0.5 * (p0[2] + p1[2]))
                    if owns and _in_target_interior(mid, target_xyz, 0.075, 0.55, None, opening_normal, (p1[0] - p0[0], p1[1] - p0[1])):
                        continue
                    d = _segment_prism_distance(p0, p1, obs)
                    if d < min_clr:
                        min_clr = d
            return min_clr

        saw_zero = False
        saw_pos = False
        for shot in range(60):
            x0, y0, z0 = rng.uniform(-5.5, 5.5), rng.uniform(-3.5, 3.5), rng.uniform(0.3, 0.8)
            tx, ty, tz = rng.uniform(-5.5, 5.5), rng.uniform(-3.5, 3.5), rng.uniform(1.2, 2.5)
            apex = max(z0, tz) + rng.uniform(0.3, 1.8)
            pts = [
                (x0 + (tx - x0) * (k / 20.0), y0 + (ty - y0) * (k / 20.0),
                 (1.0 - (k / 20.0)) * z0 + (k / 20.0) * tz + 4.0 * (apex - 0.5 * (z0 + tz)) * (k / 20.0) * (1.0 - (k / 20.0)))
                for k in range(21)
            ]
            normal = (0.0, 0.0, -1.0) if shot % 2 == 0 else (1.0, 0.0, -0.2)
            tid = "thing.goal-opening" if shot % 3 == 0 else None
            got = _trajectory_obstacle_clearance(pts, obs_list, (tx, ty, tz), 0.075, tid, 0.55, None, normal)
            exp = _brute(pts, (tx, ty, tz), tid, normal)
            self.assertEqual(got, exp)
            if got == 0.0:
                saw_zero = True
            else:
                saw_pos = True
        self.assertTrue(saw_zero and saw_pos)

        # Failing control: adding a thin plate intersecting the arc drops clearance to 0.0.
        clear_pts = [(0.0, 0.0, 1.0), (1.0, 0.0, 1.5), (2.0, 0.0, 1.0)]
        self.assertEqual(_trajectory_obstacle_clearance(clear_pts, (), (2.0, 0.0, 1.0), 0.075, None, 0.55, None, (0.0, 0.0, -1.0)), float("inf"))
        plate = PolygonObstacle("thing.plate none 1", ((0.95, -0.5), (1.05, -0.5), (1.05, 0.5), (0.95, 0.5)), 1.2, 1.8)
        self.assertEqual(_trajectory_obstacle_clearance(clear_pts, (plate,), (2.0, 0.0, 1.0), 0.075, None, 0.55, None, (0.0, 0.0, -1.0)), 0.0)


if __name__ == "__main__":
    unittest.main()
