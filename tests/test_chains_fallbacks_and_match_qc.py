"""Tests for staging-area resolution, solid overhead-bar docking, congestion fallbacks, match QC, and 3D resting poses."""

from __future__ import annotations

import importlib.util
from math import hypot
import unittest

from frc_design_kernel.trials.ai_targets import resolve_endgame_dock_pose
from frc_design_kernel.trials.concept_collision import obb_overlaps_obstacles, prepare_polygon_obstacles
from frc_design_kernel.trials.concept_geometry import PolygonObstacle
from frc_design_kernel.trials.concept_mujoco_ports import hold_resting_and_parked
from frc_design_kernel.trials.concept_spec import (
    ConceptRobotSpec,
    EndgamePortSpec,
    EndgameTargetSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.match_qc import evaluate_match_qc
from frc_design_kernel.trials.role_ai import load_role_policy, match_policy_area, step_role_ai
from frc_design_kernel.trials.role_types import (
    AreaPolicy,
    RoleState,
    Route,
    ScoreOpportunity,
    StockOption,
    WorldObservation,
)

HAVE_MUJOCO = importlib.util.find_spec("mujoco") is not None


def _demo_bot(stowed_h: float = 0.60, cap: int = 8) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="demo-bot",
        name="Demo Bot",
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=stowed_h,
        max_height_m=1.12,
        max_reach_m=0.25,
        mass_kg=48.0,
        top_speed_mps=4.4,
        accel_mps2=4.5,
        rot_rad_s=4.8,
        capacity=cap,
        transfer_s=0.15,
        inputs=(IntakePortSpec(id="in", face="front", width_m=0.55, extension_m=0.14, heading_tol_rad=0.7, seconds_per_piece=0.25, pieces=("orb",), acquire_min_m=0.0, acquire_max_m=0.35),),
        outputs=(OutputPortSpec(id="out", face="front", kind="ranged", release_height_m=0.60, seconds_per_piece=0.35, launch_speed_min_mps=7.0, launch_speed_max_mps=11.0, success_fraction=0.9, moving_success_fraction=0.9, pieces=("orb",)),),
        endgame=EndgamePortSpec(enabled=True, climb_s=2.0, reach_height_m=0.82),
    )


class StagingAndOverheadObstacleTests(unittest.TestCase):
    def test_match_policy_area_resolves_staging_subzone_to_parent(self):
        areas = {"zone.midfield none 1": AreaPolicy(2.0, 28.0, None)}
        self.assertIsNotNone(match_policy_area("zone.midfield-orb-staging none 1", areas))
        self.assertIsNotNone(match_policy_area("zone.midfield-staging none 1", areas))
        self.assertIsNone(match_policy_area("zone.midfield-orb-staging red 1", areas, opp_tag=" red "))
        # Control: unrelated zone does not match
        self.assertIsNone(match_policy_area("zone.other-zone none 1", areas))

    def test_corridor_graph_blocks_tall_bot_across_suspended_bar_but_allows_low_bot(self):
        bar = PolygonObstacle(
            "thing.suspended-bar blue 1",
            ((2.49, -1.20), (2.53, -1.20), (2.53, 1.20), (2.49, 1.20)),
            0.718,
            1.18,
        )
        g = CorridorGraph(
            {
                "a": NavNode("a", 1.5, 0.0, "mid"),
                "b": NavNode("b", 3.5, 0.0, "blue"),
                "top": NavNode("top", 2.5, 2.2, "mid"),
            },
            (NavEdge("a", "b"), NavEdge("a", "top"), NavEdge("top", "b")),
            solid_polygons=(bar,),
        )
        tall_env = BotEnvelope(0.86, 0.84, 0.05, 15.0, 4.4)
        low_env = BotEnvelope(0.86, 0.60, 0.05, 15.0, 4.4)
        r_tall = g.plan_route((1.5, 0.0), (3.5, 0.0), tall_env)
        r_low = g.plan_route((1.5, 0.0), (3.5, 0.0), low_env)
        self.assertEqual(r_tall.status, "reachable")
        self.assertGreater(r_tall.distance_m, 3.0)  # detoured via top
        self.assertEqual(r_low.status, "reachable")
        self.assertLess(r_low.distance_m, 2.1)  # passed straight underneath

    def test_endgame_dock_pose_keeps_climbing_robot_clear_of_suspended_bar(self):
        bar = PolygonObstacle(
            "thing.suspended-bar blue 1",
            ((2.498, -1.21), (2.525, -1.21), (2.525, 1.21), (2.498, 1.21)),
            0.718,
            1.18,
        )
        core = PolygonObstacle(
            "thing.overhead-core blue 1",
            ((2.60, -1.10), (4.80, -0.05), (4.80, 0.05), (2.60, 1.10)),
            0.711,
            1.94,
        )
        prepared = prepare_polygon_obstacles((bar, core))
        eg = EndgameTargetSpec(
            alliance="BLUE",
            key="thing.suspended-bar blue 1",
            approach_xy=(2.108, 0.0),
            target_xyz=(2.658, 0.0, 0.95),
            ends_xyz=((2.658, 1.29, 0.95), (2.658, -1.29, 0.95)),
        )
        spec = _demo_bot(stowed_h=0.60)
        # Control: raw approach_xy overlaps the bar at climbed height
        self.assertTrue(obb_overlaps_obstacles(eg.approach_xy, 0.0, 0.43, 0.43, 0.02, 1.04, prepared, tol_m=0.002))
        dock_xy, dock_yaw = resolve_endgame_dock_pose(eg.approach_xy, eg, spec, prepared)
        self.assertFalse(obb_overlaps_obstacles(dock_xy, dock_yaw, 0.43, 0.43, 0.02, 1.04, prepared, tol_m=0.002))
        self.assertLess(dock_xy[0], 2.09)


class CongestionFallbackAndMatchQcTests(unittest.TestCase):
    def test_stall_watchdog_cools_congested_area_and_triggers_partial_batch_score_fallback(self):
        pol = load_role_policy(
            {
                "format": 1,
                "arbiter": {"decision_interval_s": 0.25, "commitment_s": 0.4, "confirm_s": 1.2, "recovery_s": 1.0, "cooldown_s": 1.5},
                "behaviors": [
                    {"module": "score_target", "priority": 3.0, "params": {"min_batch": 8, "when_closed": "stage"}},
                    {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 8}},
                ],
                "stock_selector": {
                    "module": "nearest",
                    "areas": {
                        "zone.home blue 1": {"priority": 2.0, "max_route_m": 25.0},
                        "zone.midfield none 1": {"priority": 2.0, "max_route_m": 25.0},
                    },
                },
            },
            native_areas=("zone.home blue 1", "zone.midfield none 1"),
        )
        stock = (
            StockOption("p-home-1", "zone.home blue 1", Route("reachable", 1.0, 0.4), False),
            StockOption("p-home-2", "zone.home blue 1", Route("reachable", 1.2, 0.5), False),
            StockOption("p-mid-1", "zone.midfield none 1", Route("reachable", 5.0, 1.6), False),
        )
        score_tgt = ScoreOpportunity("goal-blue", Route("reachable", 2.0, 0.8), False, True, 0.0, 0.35)
        st = RoleState()
        # Tick 1: picks nearest home piece while holding 2 pieces (< min_batch=8)
        obs1 = WorldObservation(1.0, 0.0, "DRIVER_OPERATED", True, True, 90.0, ("h1", "h2"), 8, False, stock, score_tgt, pose_xy=(6.0, -2.0))
        st, dec1 = step_role_ai(pol, st, obs1)
        self.assertEqual(dec1.action, "drive_to_stock")
        self.assertEqual(dec1.goal_id, "p-home-1")
        # Tick 2: stalled for 2.2s at same spot -> watchdog cools p-home-1, stall_count=1 -> partial-batch score fallback!
        obs2 = WorldObservation(3.2, 0.1, "DRIVER_OPERATED", True, True, 87.8, ("h1", "h2"), 8, False, stock, score_tgt, pose_xy=(6.05, -2.0))
        st, dec2 = step_role_ai(pol, st, obs2)
        self.assertEqual(dec2.action, "drive_to_score")
        self.assertEqual(dec2.reason, "congestion_score_fallback")

    def test_match_qc_catches_loop_and_alliance_ignored_area_while_allowing_single_specialist(self):
        pol_both = load_role_policy(
            {
                "format": 1,
                "behaviors": [
                    {"module": "score_target", "priority": 3.0},
                    {"module": "collect_stock", "priority": 2.0},
                ],
                "stock_selector": {
                    "module": "nearest",
                    "areas": {
                        "zone.home blue 1": {"priority": 2.0, "max_route_m": 25.0},
                        "zone.midfield none 1": {"priority": 2.0, "max_route_m": 25.0},
                    },
                },
            },
            native_areas=("zone.home blue 1", "zone.midfield none 1"),
        )
        pol_home_only = load_role_policy(
            {
                "format": 1,
                "behaviors": [
                    {"module": "score_target", "priority": 3.0},
                    {"module": "collect_stock", "priority": 2.0},
                ],
                "stock_selector": {
                    "module": "nearest",
                    "areas": {"zone.home blue 1": {"priority": 2.0, "max_route_m": 25.0}},
                },
            },
            native_areas=("zone.home blue 1", "zone.midfield none 1"),
        )
        bot = _demo_bot()
        seeds = tuple(
            [StockSeed(f"h-{i}", "orb", (6.5, -2.0 + 0.1 * i, 0.08), "zone.home blue 1") for i in range(4)]
            + [StockSeed(f"m-{i}", "orb", (0.0, -1.0 + 0.2 * i, 0.08), "zone.midfield none 1") for i in range(12)]
        )

        class _DummyScen:
            def __init__(self, robots):
                self.robots = robots

        # 1. Negative control: entire BLUE alliance ignores midfield + B1 oscillates in a 1m box for 14s
        scen_bad = _DummyScen((
            RobotEntry("B1", "BLUE", 1, bot, pol_home_only, (6.0, 0.0), 0.0),
            RobotEntry("B2", "BLUE", 2, bot, pol_home_only, (6.0, 1.0), 0.0),
        ))
        osc_samples = [
            {
                "t": round(k * 0.25, 2),
                "enabled": True,
                "window_open": {"BLUE": True, "RED": True},
                "pos": {"B1": (6.0 + (0.6 if k % 2 else -0.6), 0.0), "B2": (6.0, 1.0 + 0.05 * k)},
                "actions": {"B1": "drive_to_stock", "B2": "drive_to_stock"},
                "modules": {"B1": "collect_stock", "B2": "collect_stock"},
                "latched": {"B1": False, "B2": False},
            }
            for k in range(60)
        ]
        bad_qc = evaluate_match_qc(
            scen_bad,
            {"shotCounts": {"B1": 0, "B2": 3}, "placedCounts": {"B1": 0, "B2": 0}},
            osc_samples,
            seeds,
            captured_log={"B1": [], "B2": [{"t": 5.0, "piece": "h-0"}]},
            released_log={"B1": [], "B2": [{"t": 8.0, "piece": "h-0"}]},
            duration_s=60.0,
        )
        codes = {f["code"] for f in bad_qc["failures"]}
        self.assertFalse(bad_qc["passed"])
        self.assertIn("robot_loop_without_progress", codes)
        self.assertIn("robot_zero_scoring_progress", codes)
        self.assertIn("alliance_policy_ignores_major_area", codes)

        # 2. Positive control: B1 is home-only specialist while B2 covers midfield -> PASS
        scen_ok = _DummyScen((
            RobotEntry("B1", "BLUE", 1, bot, pol_home_only, (6.0, 0.0), 0.0),
            RobotEntry("B2", "BLUE", 2, bot, pol_both, (0.0, 0.0), 0.0),
        ))
        ok_samples = [
            {
                "t": round(k * 0.25, 2),
                "enabled": True,
                "window_open": {"BLUE": True, "RED": True},
                "pos": {"B1": (6.0 - 0.1 * (k % 20), 0.0), "B2": (0.0 + 0.1 * (k % 20), 0.0)},
                "actions": {"B1": "drive_to_stock", "B2": "drive_to_stock"},
                "modules": {"B1": "collect_stock", "B2": "collect_stock"},
                "latched": {"B1": False, "B2": False},
            }
            for k in range(40)
        ]
        ok_qc = evaluate_match_qc(
            scen_ok,
            {"shotCounts": {"B1": 2, "B2": 4}, "placedCounts": {"B1": 0, "B2": 0}},
            ok_samples,
            seeds,
            captured_log={"B1": [{"t": 3.0, "piece": "h-0"}], "B2": [{"t": 4.0, "piece": "m-0"}]},
            released_log={"B1": [{"t": 6.0, "piece": "h-0"}], "B2": [{"t": 7.0, "piece": "m-0"}]},
            duration_s=60.0,
        )
        self.assertTrue(ok_qc["passed"], ok_qc["failures"])

    @unittest.skipUnless(HAVE_MUJOCO, "mujoco not installed")
    def test_hold_resting_and_parked_keeps_placed_piece_from_falling(self):
        import mujoco as mj

        xml = """<mujoco><option timestep="0.004" gravity="0 0 -9.81"/>
        <worldbody>
          <geom name="floor" type="plane" size="5 5 0.1"/>
          <body name="p0" pos="1.0 0.0 1.4"><freejoint/><geom type="cylinder" size="0.05 0.15" mass="0.3" contype="0" conaffinity="0"/></body>
          <body name="p1" pos="0.0 0.0 -5.0"><freejoint/><geom type="sphere" size="0.08" mass="0.2" contype="0" conaffinity="0"/></body>
        </worldbody></mujoco>"""
        model = mj.MjModel.from_xml_string(xml)
        data = mj.MjData(model)
        b0, b1 = model.body("p0").id, model.body("p1").id

        class _Drv:
            resting_poses = {b0: (1.0, 0.0, 1.4)}

        ctx = {"drivers": {"B1": _Drv()}, "inactive_idx": {0, 1}}
        for _ in range(100):
            hold_resting_and_parked(model, data, ctx, [b0, b1])
            mj.mj_step(model, data)
        self.assertAlmostEqual(float(data.xpos[b0][2]), 1.4, delta=0.01)
        self.assertGreater(float(data.xpos[b1][2]), -5.5)


if __name__ == "__main__":
    unittest.main()
