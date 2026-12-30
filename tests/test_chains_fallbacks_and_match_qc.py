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
        """Catches a regression where match policy area resolves staging subzone to parent no longer holds."""
        areas = {"zone.midfield none 1": AreaPolicy(2.0, 28.0, None)}
        self.assertIsNotNone(match_policy_area("zone.midfield-orb-staging none 1", areas))
        self.assertIsNotNone(match_policy_area("zone.midfield-staging none 1", areas))
        self.assertIsNone(match_policy_area("zone.midfield-orb-staging red 1", areas, opp_tag=" red "))
        # Control: unrelated zone does not match
        self.assertIsNone(match_policy_area("zone.other-zone none 1", areas))

    def test_corridor_graph_blocks_tall_bot_across_suspended_bar_but_allows_low_bot(self):
        """Catches a regression where corridor graph blocks tall bot across suspended bar but allows low bot no longer holds."""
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
        """Catches a regression where endgame dock pose keeps climbing robot clear of suspended bar no longer holds."""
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
        """Catch premature single-stall fallback or missed >=2-stall/area-cooldown congestion fallback."""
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
        # Negative control: single stall (stall_count=1) without area: cooldown does NOT trigger premature score fallback
        obs2 = WorldObservation(3.2, 0.1, "DRIVER_OPERATED", True, True, 87.8, ("h1", "h2"), 8, False, stock, score_tgt, pose_xy=(6.05, -2.0))
        st, dec2 = step_role_ai(pol, st, obs2)
        self.assertEqual(st.stall_count, 1)
        self.assertFalse(any(k.startswith("area:") for k, until in st.cooldowns if obs2.now_s < until))
        self.assertEqual(dec2.action, "drive_to_stock")
        self.assertNotEqual(dec2.reason, "congestion_score_fallback")
        # Tick 3: second stall (stall_count>=2) cools area and triggers partial-batch score fallback
        obs3 = WorldObservation(5.4, 0.15, "DRIVER_OPERATED", True, True, 85.6, ("h1", "h2"), 8, False, stock, score_tgt, pose_xy=(6.08, -2.0))
        st, dec3 = step_role_ai(pol, st, obs3)
        self.assertGreaterEqual(st.stall_count, 2)
        self.assertEqual(dec3.action, "drive_to_score")
        self.assertEqual(dec3.reason, "congestion_score_fallback")
        # Positive control: active area: cooldown triggers fallback even with stall_count == 0
        st_area = RoleState(cooldowns=(("area:zone.home blue 1", 10.0),))
        _, dec_area = step_role_ai(pol, st_area, obs1)
        self.assertEqual(dec_area.action, "drive_to_score")
        self.assertEqual(dec_area.reason, "congestion_score_fallback")

    def test_match_qc_catches_loop_and_alliance_ignored_area_while_allowing_single_specialist(self):
        """Catches a regression where match qc catches loop and alliance ignored area while allowing single specialist no longer holds."""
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
        """Catches a regression where hold resting and parked keeps placed piece from falling no longer holds."""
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

    def test_stall_watchdog_breaks_back_and_forth_oscillation(self):
        """Catches a regression where stall watchdog breaks back and forth oscillation no longer holds."""
        pol = load_role_policy({
            "format": 1,
            "id": "osc-test",
            "stock_selector": {"module": "nearest", "areas": {"zone.mid": {"priority": 1, "max_route_m": 20.0}}},
            "behaviors": [{"module": "collect_stock"}, {"module": "score_target"}],
        }, native_areas={"zone.mid"})
        st = RoleState(
            active_module="collect_stock",
            pursuit_id="p-blocked",
            pursuit_area="zone.mid none 1",
            goal_anchor_id="p-blocked",
            goal_anchor_xy=(0.0, 0.0),
            goal_anchor_s=4.0,
            goal_start_xy=(0.0, 0.0),
            goal_started_s=0.0,
        )
        stock = (
            StockOption("p-blocked", "zone.mid none 1", Route("reachable", 0.9, 0.4), False),
            StockOption("p-alt", "zone.mid none 1", Route("reachable", 1.8, 0.8), False),
        )
        obs = WorldObservation(5.0, 6.0, "DRIVER_OPERATED", True, True, 90.0, (), 1, False, stock, None, pose_xy=(0.55, 0.0))
        st2, dec2 = step_role_ai(pol, st, obs)
        self.assertIn("p-blocked", {k for k, _ in st2.cooldowns})
        self.assertEqual(dec2.goal_id, "p-alt")

    def test_match_qc_ignores_deliberate_stop_supply_wait(self):
        """Catches a regression where match qc ignores deliberate stop supply wait no longer holds."""
        bot = _demo_bot()
        pol = load_role_policy({
            "format": 1,
            "id": "stop-wait",
            "stock_selector": {"module": "nearest", "areas": {"zone.home": {"priority": 1, "max_route_m": 20.0}}},
            "behaviors": [{"module": "collect_stock"}, {"module": "score_target"}],
        }, native_areas={"zone.home"})

        class _Scen:
            def __init__(self, robots):
                self.robots = robots

        scen = _Scen((RobotEntry("B1", "BLUE", 1, bot, pol, (5.0, 0.0), 0.0),))
        seeds = (StockSeed("h-0", "piece.a", (5.0, 0.0, 0.08), "zone.home blue 1"),)
        samples = [
            {
                "t": round(k * 0.5, 2),
                "enabled": True,
                "window_open": {"BLUE": True, "RED": True},
                "pos": {"B1": (5.0, 0.0)},
                "actions": {"B1": "stop"},
                "modules": {"B1": ""},
                "latched": {"B1": False},
            }
            for k in range(40)
        ]
        qc = evaluate_match_qc(
            scen,
            {"shotCounts": {"B1": 2}, "placedCounts": {"B1": 0}},
            samples,
            seeds,
            captured_log={"B1": [{"t": 2.0, "piece": "h-0"}]},
            released_log={"B1": [{"t": 4.0, "piece": "h-0"}]},
            duration_s=60.0,
        )
        self.assertTrue(qc["passed"], qc["failures"])

    @unittest.skipUnless(HAVE_MUJOCO, "mujoco not installed")
    def test_mujoco_ranged_shot_clears_low_hopper_and_reaches_target_height(self):
        """Catches a regression where mujoco ranged shot clears low hopper and reaches target height no longer holds."""
        import mujoco as mj
        from xml.etree.ElementTree import Element, SubElement, tostring
        from frc_design_kernel.trials.concept_mujoco import add_concept_bot_xml
        from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver
        from frc_design_kernel.trials.concept_spec import ScoringTargetSpec

        bot = _demo_bot(stowed_h=0.50)
        pol = load_role_policy({"format": 1, "id": "s", "behaviors": [{"module": "score_target"}]}, native_areas=set())
        entry = RobotEntry("B1", "BLUE", 1, bot, pol, (5.0, 0.0), 3.14159)
        xml = Element("mujoco", model="shot_clear")
        SubElement(xml, "compiler", angle="degree")
        SubElement(xml, "option", timestep="0.004", gravity="0 0 -9.81", integrator="implicitfast")
        world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
        SubElement(world, "geom", name="carpet", type="plane", size="10 10 0.1", contype="7", conaffinity="7")
        sb = SubElement(world, "body", name="piece_p0", pos="0 0 -5")
        SubElement(sb, "freejoint", name="piece_p0_free")
        SubElement(sb, "geom", name="piece_p0_geom", type="sphere", size="0.075", mass="0.22")
        add_concept_bot_xml(world, motors, xml, entry)
        model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        bid = model.body("piece_p0").id
        drv = ConceptPortDriver(entry, model, {bid: "p0"}, None, 0.075, 0.22, seed=1)
        drv.held.append(bid)
        drv.held_since[bid] = -5.0
        tgt = ScoringTargetSpec(alliance="BLUE", opening_key="thing.hub blue 1", sensor_key=None, center_xyz=(3.6, 0.0, 1.83), shoot_xy=(5.0, 0.0), target_id="hub-blue", mode="ranged")
        flags = drv.try_deliver(mj, 1.0, 0.004, model, data, True, True, tgt, bot.output)
        self.assertEqual(len(drv.released_log), 1, flags)
        peak_z = 0.0
        min_x = 99.0
        for _ in range(120):
            mj.mj_step(model, data)
            peak_z = max(peak_z, float(data.xpos[bid][2]))
            min_x = min(min_x, float(data.xpos[bid][0]))
        self.assertGreater(peak_z, 1.65, f"ball should clear hopper and reach target arc height, got {peak_z}")
        self.assertLess(min_x, 4.1, f"ball should travel forward toward target x=3.6, got min_x={min_x}")

    def test_hollow_opening_rim_clip_plan_leaves_front_edges_open(self):
        """Catches a regression where hollow opening rim clip plan leaves front edges open no longer holds."""
        from xml.etree.ElementTree import Element
        from frc_design_kernel.trials.concept_staging import append_hollow_opening_rim_xml

        outline = [(4.26, 0.0, 1.83), (3.95, 0.53, 1.83), (3.34, 0.53, 1.83), (3.03, 0.0, 1.83), (3.34, -0.53, 1.83), (3.95, -0.53, 1.83)]
        backboard_plan = [(2.77, -0.74), (3.66, -0.74), (3.66, 0.74), (2.77, 0.74)]
        world = Element("worldbody")
        append_hollow_opening_rim_xml(world, 1, 0, outline, 1.26, 3.06, clip_plan=backboard_plan)
        geoms = list(world.findall("geom"))
        self.assertEqual(len(geoms), 4, "only the 4 back/side edges inside clip_plan should become backboard walls")
        for g in geoms:
            x = float(g.attrib["pos"].split()[0])
            self.assertLess(x, 3.8, f"front edge wall should be omitted, got x={x}")

    @unittest.skipUnless(HAVE_MUJOCO, "mujoco not installed")
    def test_opening_passage_watcher_emits_sensor_strictly_after_entry(self):
        """Catches a regression where opening passage watcher emits sensor strictly after entry no longer holds."""
        import numpy as np
        from frc_design_kernel.trials.concept_mujoco_ports import OpeningPassageWatcher

        class _Geo:
            outline = [(4.26, 0.0, 1.83), (3.95, 0.53, 1.83), (3.34, 0.53, 1.83), (3.03, 0.0, 1.83), (3.34, -0.53, 1.83), (3.95, -0.53, 1.83)]
            through = (0.0, 0.0, -1.0)

        class _Field:
            def item(self, *_args):
                return _Geo()

        class _Data:
            def __init__(self, xyz):
                self.xpos = {1: np.array(xyz, dtype=float)}

        w = OpeningPassageWatcher(_Field(), "thing.goal-opening blue 1", "thing.goal-sensor blue 1", 0.075)
        w.register(1, "p0", "B1", np.array([3.64, 0.0, 2.05], dtype=float))
        ev1 = w.step(5.0, _Data([3.64, 0.0, 1.75]))
        self.assertEqual(len(ev1), 1)
        self.assertEqual(ev1[0]["key"], "thing.goal-opening blue 1")
        ev2 = w.step(5.14, _Data([3.64, 0.0, 1.20]))
        self.assertEqual(len(ev2), 1)
        self.assertEqual(ev2[0]["key"], "thing.goal-sensor blue 1")
        self.assertGreater(ev2[0]["at"], ev2[0]["entry"]["at"])

    def test_select_endgame_target_keeps_climbing_ready_and_shares_bar_slots(self):
        """Catches mid-climb ready drop after hook snap and 3-robot pileups on a 2-slot bar."""
        from frc_design_kernel.trials.ai_targets import _select_endgame_target
        from frc_design_kernel.trials.concept_spec import ConceptMatchScenario, EndgameTargetSpec, RobotEntry, ScoringTargetSpec
        from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode

        pol = load_role_policy(
            {
                "format": 1,
                "behaviors": [
                    {"module": "endgame_climb", "priority": 4.0, "params": {"start_remaining_s": 16.0}},
                    {"module": "score_target", "priority": 3.0, "params": {"min_batch": 1}},
                ],
                "stock_selector": {"module": "nearest", "areas": {"zone.home blue 1": {"priority": 1.0, "max_route_m": 25.0}}},
            },
            native_areas=("zone.home blue 1",),
        )
        spec = _demo_bot(stowed_h=0.52)
        eg = EndgameTargetSpec(
            alliance="BLUE",
            key="thing.rung-low blue 1",
            approach_xy=(6.58, 0.29),
            target_xyz=(7.21, 0.29, 0.69),
            ends_xyz=((7.19, -0.31, 0.69), (7.19, 0.89, 0.69)),
        )
        g = CorridorGraph(
            {"n0": NavNode("n0", 5.5, 0.29, "blue"), "n1": NavNode("n1", 6.58, 0.29, "blue")},
            (NavEdge("n0", "n1"),),
        )
        e1 = RobotEntry("B1", "BLUE", 1, spec, pol, (5.5, 0.29), 0.0)
        sc = ConceptMatchScenario(
            id="eg-slots", title="eg", scope="eg", robots=(e1,), stock=(),
            piece_radius_m=0.075, piece_mass_kg=0.22, graph=g,
            scoring_targets={"BLUE": ScoringTargetSpec("BLUE", "thing.goal blue 1", (3.6, 0.0, 1.8), (6.0, 0.0))},
            endgame_targets={"BLUE": eg}, bounds_xy=(-8.0, 8.0, -4.0, 4.0),
        )
        env = spec.to_envelope()
        # 1. Once climbing_active=True (snapped onto rung), ready stays True even pulled off approach_xy.
        opp, _, _, _, _ = _select_endgame_target(e1, sc, (6.97, 0.24), 0.0, env, {}, False, False, (), climbing_active=True)
        self.assertIsNotNone(opp)
        self.assertTrue(opp.ready)
        # 2. When one end of the 1.2 m bar is occupied by a climbing/latched partner, 2nd robot spreads to opposite bar end.
        opp2, _, dock2, _, _ = _select_endgame_target(e1, sc, (5.5, 0.29), 0.0, env, {}, False, False, ((6.58, -0.14),), busy_partner_xys=((6.58, -0.14),))
        self.assertIsNotNone(opp2)
        self.assertGreater(dock2[1], 0.60)
        # 3. When all bar slots are occupied by latched/climbing partners, 3rd robot defers (returns None).
        opp3, _, _, _, _ = _select_endgame_target(
            e1, sc, (5.5, 0.29), 0.0, env, {}, False, False,
            ((6.58, -0.10), (6.58, 0.68)), busy_partner_xys=((6.58, -0.10), (6.58, 0.68)),
        )
        self.assertIsNone(opp3)


if __name__ == "__main__":
    unittest.main()
