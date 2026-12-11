"""Regression tests for robot-to-robot and real field-obstacle OBB collisions and 3D ramps.

Every test names the specific failure mode it catches and includes a failing control.
"""

from __future__ import annotations

import json
from math import hypot, pi, radians
from pathlib import Path
import tempfile
import unittest

from frc_design_kernel.trials.concept_collision import (
    build_ramp_mjcf_vertices,
    obb_corners,
    obb_overlaps_obstacles,
    prepare_polygon_obstacles,
    ramp_pose_3d,
    resolve_kinematic_collisions,
    robots_overlap_obb,
    sat_convex_mtv,
)
from frc_design_kernel.trials.concept_geometry import PolygonObstacle, polygon_footprint_overlaps
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_mujoco import build_concept_match_xml, run_mujoco_concept_match
from frc_design_kernel.trials.concept_season_env import TraversableRamp
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.mujoco_run import engine as mujoco_engine
from frc_design_kernel.trials.role_ai import load_role_policy
from game_model.geometry import read_geometry

from .game_model import referee_yard as yard


def _mujoco_available() -> bool:
    try:
        mujoco_engine()
        return True
    except Exception:
        return False


def _basic_spec(*, stowed_h: float = 0.65, mass_kg: float = 54.0, frame: float = 0.72, bumper: float = 0.08) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="test-bot", name="Test Bot", frame_x_m=frame, frame_y_m=frame, bumper_m=bumper,
        stowed_height_m=stowed_h, max_height_m=1.20, max_reach_m=0.25, mass_kg=mass_kg,
        top_speed_mps=4.2, accel_mps2=7.0, rot_rad_s=5.0, capacity=2, transfer_s=0.10,
        inputs=(IntakePortSpec("in", "front", 0.50, 0.14, radians(45.0), 0.25),),
        outputs=(OutputPortSpec("out", "front", "ranged", 0.30, False, 0.99, 0.50, 4.5, 11.0, radians(45.0), radians(72.0)),),
        endgame=EndgamePortSpec(enabled=False, target_key="thing.ledge", climb_s=2.0, reach_height_m=0.70),
        ground_clearance_m=0.05,
    )


def _open_graph() -> CorridorGraph:
    return CorridorGraph(
        points={
            "left": NavNode("left", -2.5, 0.0, "field"),
            "mid": NavNode("mid", 0.0, 0.0, "field"),
            "right": NavNode("right", 2.5, 0.0, "field"),
        },
        edges=(NavEdge("left", "mid"), NavEdge("mid", "right")),
    )


def _scorer_policy():
    return load_role_policy(
        {
            "format": 1,
            "label": "scorer",
            "arbiter": {"decision_interval_s": 0.25, "commitment_s": 0.4, "confirm_s": 1.2, "recovery_s": 1.0, "cooldown_s": 1.5},
            "stock_selector": {"module": "area-weighted", "areas": {"zone.yard blue 1": {"priority": 2.0, "max_route_m": 12.0}}},
            "behaviors": [
                {"module": "score_target", "priority": 3.0, "params": {"min_batch": 1, "when_closed": "stage"}},
                {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 2}},
            ],
        },
        native_areas={"zone.yard blue 1"},
        capabilities={"drive", "intake", "output"},
    )


def _yard_field():
    root = Path(tempfile.mkdtemp(prefix="concept-col-"))
    auth = yard.authored()
    auth["items"].append({
        "of": "thing.goal-mouth", "alliance": "blue", "copy": 1, "kind": "opening",
        "source": {"cited": ["src.book"]},
        "outline": [[3.1, -0.4, 1.35], [3.9, -0.4, 1.35], [3.9, 0.4, 1.35], [3.1, 0.4, 1.35]],
        "through": [0.0, 0.0, -1.0],
    })
    auth["items"].append({
        "of": "thing.goal-mouth", "alliance": "red", "copy": 1, "kind": "opening",
        "source": {"cited": ["src.book"]},
        "outline": [[-3.9, -0.4, 1.35], [-3.1, -0.4, 1.35], [-3.1, 0.4, 1.35], [-3.9, 0.4, 1.35]],
        "through": [0.0, 0.0, -1.0],
    })
    (root / "authored.json").write_text(json.dumps(auth), encoding="utf-8")
    (root / "extracted.json").write_text(json.dumps(yard.EXTRACTED), encoding="utf-8")
    return read_geometry(root)


class TestConceptCollisions(unittest.TestCase):
    def test_sat_rotated_obb_catches_corner_clip_missed_by_inscribed_circle(self):
        """Catches rotated bumper corners clipping a field pillar when an inscribed circle reports clear."""
        pillar = PolygonObstacle("thing.pillar none 1", ((0.50, -0.40), (0.90, -0.40), (0.90, 0.40), (0.50, 0.40)), 0.0, 1.0)
        prepared = prepare_polygon_obstacles((pillar,))
        # Control: inscribed circle (0.44 m) misses the pillar at x = 0.50.
        self.assertFalse(polygon_footprint_overlaps((0.0, 0.0), 0.44, 0.05, 0.65, (pillar,)))
        # Exact rotated OBB detects the 0.122 m corner penetration.
        self.assertTrue(obb_overlaps_obstacles((0.0, 0.0), pi / 4.0, 0.44, 0.44, 0.05, 0.65, prepared))
        mtv = sat_convex_mtv(obb_corners((0.0, 0.0), pi / 4.0, 0.44, 0.44), prepared[0].parts[0])
        self.assertIsNotNone(mtv)
        self.assertAlmostEqual(mtv[0], -1.0, places=4)
        self.assertGreater(mtv[2], 0.10)

    def test_height_gated_obstacle_allows_low_robot_blocks_tall_robot(self):
        """Catches missing Z-band gating on overhead field structures."""
        beam = PolygonObstacle("thing.beam none 1", ((-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4)), 0.80, 1.40)
        prepared = prepare_polygon_obstacles((beam,))
        # Control: tall robot (1.10 m) overlaps the overhead beam.
        self.assertTrue(obb_overlaps_obstacles((0.0, 0.0), 0.0, 0.44, 0.44, 0.05, 1.10, prepared))
        # Low robot (0.65 m) passes cleanly underneath.
        self.assertFalse(obb_overlaps_obstacles((0.0, 0.0), 0.0, 0.44, 0.44, 0.05, 0.65, prepared))

    def test_resolve_kinematic_collisions_separates_robots_and_respects_latched_anchor(self):
        """Catches robot-to-robot pass-through and latched-robot displacement during collision resolution."""
        pol = _scorer_policy()
        e1 = RobotEntry("B1", "BLUE", 1, _basic_spec(), pol, (-0.20, 0.0), 0.0)
        e2 = RobotEntry("R1", "RED", 1, _basic_spec(), pol, (0.20, 0.0), pi)
        # Control: initial poses deeply overlap.
        self.assertTrue(robots_overlap_obb(e1.start_xy, 0.0, 0.44, 0.44, e2.start_xy, pi, 0.44, 0.44))
        st = {
            "pos": {"B1": (-0.20, 0.0), "R1": (0.20, 0.0)},
            "vel": {"B1": (2.0, 0.0), "R1": (-2.0, 0.0)},
            "yaw": {"B1": 0.0, "R1": pi},
            "lift_ext": {"B1": 0.0, "R1": 0.0},
            "latched": {"B1": 10.0, "R1": None},
            "ai_dec": {"B1": None, "R1": None},
            "held": {"B1": [], "R1": []},
            "stock_pos": [],
        }
        r_ov, o_ov = resolve_kinematic_collisions((e1, e2), st, (-6.0, 6.0, -3.5, 3.5), (), ())
        self.assertEqual(r_ov, set())
        self.assertEqual(o_ov, set())
        # Latched B1 stayed anchored; R1 was pushed clear.
        self.assertAlmostEqual(st["pos"]["B1"][0], -0.20, places=4)
        self.assertFalse(robots_overlap_obb(st["pos"]["B1"], 0.0, 0.44, 0.44, st["pos"]["R1"], pi, 0.44, 0.44))

    def test_head_on_kinematic_match_has_zero_robot_overlaps(self):
        """Catches robots passing through each other in a live kinematic concept match."""
        season, field = yard.season(), _yard_field()
        pol = _scorer_policy()
        sc = ConceptMatchScenario(
            id="head-on-collision", title="Head-on collision test", scope="full_match",
            robots=(
                RobotEntry("B1", "BLUE", 1, _basic_spec(), pol, (-2.0, 0.0), 0.0),
                RobotEntry("B2", "BLUE", 2, _basic_spec(), pol, (-2.0, 1.4), 0.0),
                RobotEntry("R1", "RED", 1, _basic_spec(), pol, (2.0, 0.0), pi),
                RobotEntry("R2", "RED", 2, _basic_spec(), pol, (2.0, -1.4), pi),
            ),
            stock=(
                StockSeed("o1", "piece.orb", (1.6, 0.0, 0.08), "zone.yard blue 1"),
                StockSeed("o2", "piece.orb", (-1.6, 0.0, 0.08), "zone.yard blue 1"),
            ),
            piece_radius_m=0.075, piece_mass_kg=0.22,
            graph=_open_graph(),
            scoring_targets={
                "BLUE": ScoringTargetSpec("BLUE", "thing.goal-mouth blue 1", (3.5, 0.0, 1.35), (1.5, 0.0), return_x_m=1.7),
                "RED": ScoringTargetSpec("RED", "thing.goal-mouth red 1", (-3.5, 0.0, 1.35), (-1.5, 0.0), return_x_m=-1.7),
            },
            bounds_xy=(-5.0, 5.0, -3.5, 3.5),
            use_field_obstacles=False,
        )
        res = run_kinematic_concept_match(season, field, sc, seconds=12.0, dt=0.10, save_frames=True)
        for rid, tb in res["summary"]["timeBuckets"].items():
            self.assertEqual(tb["robotOverlapFrames"], 0, f"{rid} had unresolved robot overlaps")
        for fr in res["frames"]:
            pb, pr = fr["robotPoses"]["B1"], fr["robotPoses"]["R1"]
            self.assertGreaterEqual(hypot(pb[0] - pr[0], pb[1] - pr[1]), 0.85)

    def test_ramp_pose_3d_and_mjcf_vertices(self):
        """Catches flat kinematic ramp poses and invalid MuJoCo ramp mesh vertices."""
        ramp = TraversableRamp("thing.ramp none 1", ((-0.6, -1.0), (0.6, -1.0), (0.6, 1.0), (-0.6, 1.0)), height_m=0.16)
        # Control: off-ramp returns flat z=0 and pure yaw quaternion.
        z_off, q_off = ramp_pose_3d((3.0, 0.0), 0.0, (ramp,), 0.05)
        self.assertEqual(z_off, 0.0)
        self.assertAlmostEqual(q_off[0], 1.0, places=5)
        # On-ramp slope has positive elevation and non-zero pitch component.
        z_on, q_on = ramp_pose_3d((-0.3, 0.0), 0.0, (ramp,), 0.05)
        self.assertAlmostEqual(z_on, 0.08, places=4)
        self.assertGreater(abs(q_on[2]), 0.05)
        # MJCF ramp vertices produce 12 vertices (36 floats) with crowned top at z1.
        verts = [float(v) for v in build_ramp_mjcf_vertices(ramp.plan, 0.0, 0.16).split()]
        self.assertEqual(len(verts), 36)
        self.assertAlmostEqual(max(verts[2::3]), 0.16, places=5)

    @unittest.skipUnless(_mujoco_available(), "mujoco extra not installed")
    def test_physics3d_respects_use_field_obstacles_and_runs_with_preloads(self):
        """Catches unwired preloads or obstacle flags in Tier-2 MuJoCo concept matches."""
        season, field = yard.season(), _yard_field()
        pol = _scorer_policy()
        sc = ConceptMatchScenario(
            id="mj-preload", title="MuJoCo preload test", scope="solo",
            robots=(RobotEntry("B1", "BLUE", 1, _basic_spec(), pol, (1.2, 0.0), 0.0, preload_ids=("o1",)),),
            stock=(StockSeed("o1", "piece.orb", (1.8, 0.0, 0.08), "zone.yard blue 1"),),
            piece_radius_m=0.075, piece_mass_kg=0.22,
            graph=_open_graph(),
            scoring_targets={"BLUE": ScoringTargetSpec("BLUE", "thing.goal-mouth blue 1", (3.5, 0.0, 1.35), (1.5, 0.0), return_x_m=1.7)},
            bounds_xy=(-5.0, 5.0, -3.5, 3.5),
            use_field_obstacles=False,
        )
        xml = build_concept_match_xml(field, sc, season=season)
        self.assertNotIn('name="field_', xml)
        res = run_mujoco_concept_match(season, field, sc, seconds=3.0, step_dt=0.004, sample_dt=0.10, save_frames=True)
        self.assertEqual(res["summary"]["mode"], "physics3d")
        self.assertGreater(len(res["frames"]), 5)

    @unittest.skipUnless(_mujoco_available(), "mujoco extra not installed")
    def test_physics3d_crowned_ramp_clears_without_high_centering(self):
        """Catches 3D swerve high-centering on a 0.1654 m double-sloped ramp crest."""
        from dataclasses import replace
        import mujoco as mj
        from xml.etree.ElementTree import Element, SubElement, tostring
        from frc_design_kernel.trials.concept_mujoco import add_concept_bot_xml, swerve_drive

        ramp_plan = ((-0.564, -1.0), (0.564, -1.0), (0.564, 1.0), (-0.564, 1.0))
        spec = replace(_basic_spec(), frame_x_m=0.671, frame_y_m=0.671, bumper_m=0.08, ground_clearance_m=0.063, mass_kg=46.0)
        for start_yaw in (0.0, -2.45):
            xml = Element("mujoco", model="ramp-clear")
            SubElement(xml, "compiler", angle="degree")
            SubElement(xml, "option", timestep="0.004", gravity="0 0 -9.81", integrator="implicitfast")
            asset = SubElement(xml, "asset")
            world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
            SubElement(world, "geom", name="carpet", type="plane", size="8 8 0.1", friction="0.85 0.010 0.014", contype="7", conaffinity="7")
            SubElement(asset, "mesh", name="ramp_0", vertex=build_ramp_mjcf_vertices(ramp_plan, 0.003, 0.1654))
            SubElement(world, "geom", name="field_ramp", type="mesh", mesh="ramp_0", friction="0.95 0.005 0.001", contype="7", conaffinity="7")
            entry = RobotEntry("B1", "BLUE", 1, spec, _scorer_policy(), (-1.6, 0.0), start_yaw)
            add_concept_bot_xml(world, motors, xml, entry)
            model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
            data = mj.MjData(model)
            bid = model.body("B1").id
            in_act = model.actuator("B1_intake_act").id
            for _ in range(750):
                data.ctrl[in_act] = spec.inputs[0].extension_m if start_yaw < 0 else 0.0
                swerve_drive(model, data, "B1", (2.2, 0.0), 1.5 if start_yaw < 0 else 0.0)
                mj.mj_step(model, data)
            self.assertGreater(float(data.xpos[bid][0]), 1.0, f"robot stalled on ramp at yaw={start_yaw} x={float(data.xpos[bid][0]):.3f}")


if __name__ == "__main__":
    unittest.main()
