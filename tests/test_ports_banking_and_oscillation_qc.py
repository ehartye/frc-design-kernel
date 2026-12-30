"""Tests for 3D banking release, multi-intake dwell/deployment, steering deadbands, lateral escape, and oscillation/sweep QC."""

from __future__ import annotations

import importlib.util
from math import hypot, pi
import unittest
from unittest import mock

from frc_design_kernel.trials.ai_targets import desired_port_yaw, follow_waypoints_safe
from frc_design_kernel.trials.concept_human_routes import BankingTargetSpec
from frc_design_kernel.trials.concept_kinematic import _init_state, _step_kinematic_robots
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    StockSeed,
    TimeBuckets,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph
from frc_design_kernel.trials.match_qc import evaluate_match_qc
from frc_design_kernel.trials.match_qc_motion import check_path_oscillation, compute_retrieval_sweep_metrics
from frc_design_kernel.trials.role_types import BehaviorSpec, RoleDecision, RolePolicy, RoleState
from frc_design_kernel.trials.traffic import AgentState, StaticObstacle, StuckState, _trigger_escape
from tests.test_human_routes_and_banking import _synthetic_route_season_and_field

HAVE_MUJOCO = importlib.util.find_spec("mujoco") is not None and importlib.util.find_spec("OCP") is not None


def _make_policy(*mods: str) -> RolePolicy:
    return RolePolicy(
        label="syn",
        retrieval="nearest",
        areas={},
        behaviors=tuple(BehaviorSpec(m, 10.0 - i, {}) for i, m in enumerate(mods)),
        decision_interval_s=0.2,
        commitment_s=1.0,
        confirm_s=0.2,
        recovery_s=0.4,
        cooldown_s=1.0,
    )


def _dual_intake_spec(*, capacity: int = 4, ext_m: float = 0.22, out_kind: str = "place") -> ConceptRobotSpec:
    in_f = IntakePortSpec("in_f", "front", 0.55, ext_m, 0.35, 0.20)
    in_b = IntakePortSpec("in_b", "back", 0.55, ext_m, 0.35, 0.20)
    out = OutputPortSpec(
        "out_f", "front", kind=out_kind, seconds_per_piece=0.25,
        place_height_min_m=0.0, place_height_max_m=1.5,
    )
    return ConceptRobotSpec(
        id="bot", name="Dual Bot", frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
        stowed_height_m=0.60, max_height_m=0.90, max_reach_m=0.30,
        mass_kg=45.0, top_speed_mps=4.0, accel_mps2=4.0, rot_rad_s=6.0,
        capacity=capacity, transfer_s=0.05, inputs=(in_f, in_b), outputs=(out,),
        ground_clearance_m=0.08,
    )


def _basic_scenario(robots: tuple[RobotEntry, ...], stock: tuple[StockSeed, ...] = (), banking=()) -> ConceptMatchScenario:
    return ConceptMatchScenario(
        id="syn", title="Synthetic", scope="solo" if len(robots) == 1 else "match",
        robots=robots, stock=stock, piece_radius_m=0.075, piece_mass_kg=0.20,
        graph=CorridorGraph({}, []), scoring_targets={},
        banking_targets=({"BLUE": tuple(banking)} if banking else {}),
        use_field_obstacles=False,
    )


class DeadbandAndEscapeTests(unittest.TestCase):
    def test_desired_port_yaw_deadband_and_face_stickiness(self):
        """Catches spinning on top of a piece within 0.24 m and flipping intakes near +-90 deg."""
        entry = RobotEntry("r1", "BLUE", 1, _dual_intake_spec(), _make_policy("collect_stock"), (0.0, 0.0), 0.0)
        dec = RoleDecision("s1", "collect", "running", "collect", 1.0, True, "collect_stock")
        # Within 0.24 m deadband: hold current yaw regardless of target angle.
        self.assertEqual(desired_port_yaw(entry, (0.0, 0.0), 0.73, dec, {"s1": (0.10, 0.18)}, None, entry.spec.output), 0.73)
        # Control: beyond 0.24 m, aligns toward target angle.
        far_yaw = desired_port_yaw(entry, (0.0, 0.0), 0.0, dec, {"s1": (1.0, 0.0)}, None, entry.spec.output)
        self.assertAlmostEqual(far_yaw, 0.0, places=3)
        # Stickiness: slightly past 90 deg (1.65 rad) stays on preferred front face; 1.85 rad flips to back.
        y_stick = desired_port_yaw(entry, (0.0, 0.0), 0.0, dec, {"s1": (-0.08, 1.0)}, None, entry.spec.output, preferred_intake_face="front")
        self.assertAlmostEqual(y_stick, 1.6506, delta=0.02)
        y_flip = desired_port_yaw(entry, (0.0, 0.0), 0.0, dec, {"s1": (-0.28, 1.0)}, None, entry.spec.output, preferred_intake_face="front")
        self.assertAlmostEqual(abs(y_flip), pi - 1.8439, delta=0.03)

    def test_follow_waypoints_safe_terminal_deadband_and_passthrough_speed(self):
        """Catches terminal waypoint creep/overshoot and sluggish pass-through corner speed."""
        ag = AgentState("r1", 0.0, 0.0, 0.0, 0.0, radius_m=0.45)
        st = StuckState(0.0, 0.0, 0.0)
        # Terminal stop deadband (< 0.05 m).
        v_stop, _, _, _, _ = follow_waypoints_safe(ag, 0.0, [(0.04, 0.0)], 0.0, 4.0, (), 0.1, st)
        self.assertEqual(v_stop, (0.0, 0.0))
        # Precision docking override keeps driving inside 0.05 m until terminal_deadband_m.
        v_dock, _, _, _, _ = follow_waypoints_safe(ag, 0.0, [(0.04, 0.0)], 0.0, 4.0, (), 0.1, st, terminal_deadband_m=0.01)
        self.assertGreater(hypot(*v_dock), 0.05)
        # Terminal slowdown (< 0.18 m): no 0.35 m/s floor.
        v_slow, _, _, _, _ = follow_waypoints_safe(ag, 0.0, [(0.10, 0.0)], 0.0, 4.0, (), 0.1, st)
        self.assertAlmostEqual(hypot(*v_slow), 0.24, delta=0.02)
        # Terminal (>= 0.18 m): keeps 0.30 floor / dist*2.4.
        v_mid, _, _, _, _ = follow_waypoints_safe(ag, 0.0, [(0.25, 0.0)], 0.0, 4.0, (), 0.1, st)
        self.assertAlmostEqual(hypot(*v_mid), 0.60, delta=0.02)
        # Pass-through (> 1 waypoint): maintains >= 0.85 m/s.
        v_pass, _, _, _, _ = follow_waypoints_safe(ag, 0.0, [(0.10, 0.0), (2.0, 0.0)], 0.0, 4.0, (), 0.1, st)
        self.assertAlmostEqual(hypot(*v_pass), 0.85, delta=0.02)

    def test_trigger_escape_prefers_lateral_and_breaks_symmetry(self):
        """Catches 180 deg bounce loops instead of lateral bypass around blockers."""
        ag = AgentState("r1", 0.0, 0.0, 0.0, 0.0, radius_m=0.45)
        bounds = (-8.0, 8.0, -4.0, 4.0)
        # Straight-ahead blocker with open sides -> lateral escape (not -1, 0).
        esc_mid = _trigger_escape(ag, (1.0, 0.0), (), (StaticObstacle(1.0, 0.0, 0.35),), bounds, 2.0)
        self.assertGreater(abs(esc_mid.escape_dir[1]), 0.5)
        # Blocker slightly left (+y) -> breaks symmetry to right (-y).
        esc_left = _trigger_escape(ag, (1.0, 0.0), (), (StaticObstacle(1.0, 0.25, 0.35),), bounds, 2.0)
        self.assertLess(esc_left.escape_dir[1], -0.4)
        # Control: blocker slightly right (-y) -> breaks symmetry to left (+y).
        esc_right = _trigger_escape(ag, (1.0, 0.0), (), (StaticObstacle(1.0, -0.25, 0.35),), bounds, 2.0)
        self.assertGreater(esc_right.escape_dir[1], 0.4)
        # Control: dead-end corridor blocking sides -> falls back to backing out (-x).
        wall_obs = (StaticObstacle(0.95, 0.0, 0.35), StaticObstacle(0.0, 0.95, 0.35), StaticObstacle(0.0, -0.95, 0.35))
        esc_dead = _trigger_escape(ag, (1.0, 0.0), (), wall_obs, bounds, 2.0)
        self.assertLess(esc_dead.escape_dir[0], -0.5)


class ClaimedAndOscillationQcTests(unittest.TestCase):
    def test_kinematic_symmetric_claimed_preseeding_and_prev_goal_id(self):
        """Catches teammate double-commits due to empty claimed set and dropped pursuit_id."""
        spec = _dual_intake_spec()
        r1 = RobotEntry("r1", "BLUE", 1, spec, _make_policy("collect_stock"), (0.0, 0.0), 0.0)
        r2 = RobotEntry("r2", "BLUE", 2, spec, _make_policy("collect_stock"), (2.0, 0.0), 0.0)
        scen = _basic_scenario((r1, r2), stock=(StockSeed("p1", "piece.orb", (1.0, 0.0, 0.075), "zone.field"),))
        season, field = _synthetic_route_season_and_field()
        st = _init_state(season, field, scen)
        st["ai_state"]["r1"] = RoleState(pursuit_id="p_pursuit", goal_anchor_id="p_anchor")
        st["ai_state"]["r2"] = RoleState(pursuit_id=None, goal_anchor_id="p_anchor_2")
        st["ai_dec"]["r1"] = RoleDecision("p_own", "collect", "running", "ok", 0.0, True, "collect_stock")
        st["ai_dec"]["r2"] = RoleDecision("p_peer", "drive_to_stock", "running", "ok", 0.0, True, "collect_stock")
        seen: dict[str, tuple[set[str], str | None]] = {}

        def _fake_obs(entry, *args, **kwargs):
            seen[entry.id] = (set(kwargs["claimed"]), kwargs["prev_goal_id"])
            return None, {}, {}, True, {}

        def _fake_step(entry, *args, **kwargs):
            gid = "p_new" if entry.id == "r1" else "p_peer"
            return st["ai_state"][entry.id], RoleDecision(gid, "collect", "running", "ok", 5.0, True, "collect_stock"), [], {"double_commit": 0, "hesitation": 0}

        with mock.patch("frc_design_kernel.trials.concept_kinematic.build_tactical_observation", side_effect=_fake_obs), \
             mock.patch("frc_design_kernel.trials.concept_kinematic.step_robot_decision", side_effect=_fake_step):
            _step_kinematic_robots(scen, st, TimeBuckets(["r1", "r2"]), 1.0, 0.1, 1, 10, 15.0, 60.0, "DRIVER_OPERATED", True, lambda al, t: (True, 0.0, None))
        # r1 saw r2's pre-seeded claim and discarded its own; r2 saw r1's updated claim and discarded its own.
        self.assertEqual(seen["r1"][0], {"p_peer"})
        self.assertEqual(seen["r1"][1], "p_pursuit")
        self.assertEqual(seen["r2"][0], {"p_new"})
        self.assertEqual(seen["r2"][1], "p_anchor_2")

    def test_low_speed_yoyo_caught_and_retrieval_sweep_metrics(self):
        """Catches 2.5 m / 0.17 m solo stock-zone yo-yos missed by 0.70 m/s threshold and verifies sweep metrics."""
        spec = _dual_intake_spec(capacity=4)
        scen = _basic_scenario((RobotEntry("r1", "BLUE", 1, spec, _make_policy("collect_stock", "score_target"), (0.0, 0.0), 0.0),))
        # 4.25 s stock-zone yo-yo: ~0.6 m/s reversals, ~2.55 m path, ~0.0..0.17 m net displacement.
        xs = [0.0, 0.17, 0.34, 0.17, 0.0, 0.17, 0.34, 0.17, 0.0, 0.17, 0.34, 0.17, 0.0, 0.17, 0.34, 0.17, 0.0, 0.17]
        yoyo = [
            {"t": 0.25 * k, "enabled": True, "pos": {"r1": (x, 0.0)}, "actions": {"r1": "collect"}, "modules": {"r1": "collect_stock"}, "held": {"r1": 0}}
            for k, x in enumerate(xs)
        ]
        fails, metrics = check_path_oscillation(scen, yoyo, {}, {})
        self.assertTrue(metrics["r1"]["oscillationDetected"])
        self.assertEqual(fails[0]["code"], "robot_path_oscillation")
        # Negative control 1: productive multi-piece sweep with captures stays excluded.
        ok_cap, ok_m = check_path_oscillation(scen, yoyo, {"r1": [1.0, 2.5, 4.0]}, {})
        self.assertEqual(ok_cap, [])
        self.assertFalse(ok_m["r1"]["oscillationDetected"])
        # Negative control 2: monotonic 0.6 m/s travel passes.
        smooth = [
            {"t": 0.25 * k, "enabled": True, "pos": {"r1": (0.15 * k, 0.0)}, "actions": {"r1": "drive_to_stock"}, "modules": {"r1": "collect_stock"}, "held": {"r1": 0}}
            for k in range(18)
        ]
        self.assertEqual(check_path_oscillation(scen, smooth, {}, {})[0], [])
        # Retrieval sweep metrics & evaluate_match_qc attachment.
        sweep_samples = [
            {"t": 0.0, "enabled": True, "pos": {"r1": (0.0, 0.0)}, "actions": {"r1": "collect"}, "held": {"r1": 1}},
            {"t": 0.25, "enabled": True, "pos": {"r1": (0.5, 0.0)}, "actions": {"r1": "collect"}, "held": {"r1": 2}},
            {"t": 0.50, "enabled": True, "pos": {"r1": (1.0, 0.0)}, "actions": {"r1": "drive_to_score"}, "held": {"r1": 2}},
            {"t": 0.75, "enabled": True, "pos": {"r1": (1.5, 0.0)}, "actions": {"r1": "drive_to_stock"}, "held": {"r1": 0}},
            {"t": 1.00, "enabled": True, "pos": {"r1": (2.0, 0.0)}, "actions": {"r1": "collect"}, "held": {"r1": 3}},
            {"t": 1.25, "enabled": True, "pos": {"r1": (2.5, 0.0)}, "actions": {"r1": "deliver"}, "held": {"r1": 3}},
        ]
        sw = compute_retrieval_sweep_metrics(scen, sweep_samples, {})
        self.assertEqual(sw["r1"], {"collectExits": 2, "meanFillAtExit": 0.625})
        qc = evaluate_match_qc(scen, {}, sweep_samples, (), duration_s=10.0)
        self.assertEqual(qc["retrievalSweep"]["r1"], {"collectExits": 2, "meanFillAtExit": 0.625})


@unittest.skipUnless(HAVE_MUJOCO, "MuJoCo is not installed (optional extra)")
class MujocoPortAndBankTests(unittest.TestCase):
    def test_3d_bank_release_executes_without_attribute_error(self):
        """Catches AttributeError when concept_mujoco passes sample_dt as data to drv.try_bank."""
        from frc_design_kernel.trials.concept_mujoco import _step_3d_robots
        from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver
        from frc_design_kernel.trials.concept_mujoco_setup import build_concept_match_xml, init_3d_context
        from frc_design_kernel.trials.mujoco_run import engine as mujoco_engine

        season, field = _synthetic_route_season_and_field()
        bt = BankingTargetSpec("BLUE", "route.robot-bank", "thing.lower-bin blue 1", "thing.lower-gate blue 1", (1.0, 0.0, 0.0), (5.38, 1.8), (6.38, 1.79, 0.12), capacity_pieces=4)
        spec = _dual_intake_spec(out_kind="place")
        r1 = RobotEntry("r1", "BLUE", 1, spec, _make_policy("bank_stock"), (5.38, 1.8), 0.0, preload_ids=("p1",))
        scen = _basic_scenario((r1,), stock=(StockSeed("p1", "piece.orb", (0.0, 0.0, 0.075), "zone.field"),), banking=(bt,))
        mj = mujoco_engine()
        model = mj.MjModel.from_xml_string(build_concept_match_xml(field, scen, 0.004, season=season, all_stock=list(scen.stock)))
        data = mj.MjData(model)
        ctx, stock_bodies, stock_bids, _ = init_3d_context(season, field, scen, model, list(scen.stock), set(), {})
        mj.mj_forward(model, data)
        drv: ConceptPortDriver = ctx["drivers"]["r1"]
        # Negative control: ready=False refuses to bank.
        self.assertFalse(drv.try_bank(mj, 2.0, model, data, True, False, bt, spec.output, ctx))
        self.assertEqual(len(drv.held), 1)
        # Actual _step_3d_robots bank_release path must succeed without AttributeError.
        ctx["ai_decs"]["r1"] = RoleDecision("bank:route.robot-bank", "bank_release", "running", "bank", 99.0, False, "bank_stock")
        ctx["meta"]["r1"] = {"bank_target": bt, "bank_yaw": 0.0, "output_port": spec.output}
        _step_3d_robots(mj, model, data, scen, ctx, stock_bodies, stock_bids, 2.0, 0.1, 15.0, 60.0, "DRIVER_OPERATED", True, lambda al, t: (True, 0.0, None))
        self.assertEqual(len(drv.held), 0)

    def test_multi_intake_deployment_sweep_dwell_and_gentle_expel(self):
        """Catches idx>0 intakes never deploying, argmin dwell resets on piles, and 2.2 m/s punting."""
        from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver, expel_beaching_pieces
        from frc_design_kernel.trials.concept_mujoco_setup import build_concept_match_xml, init_3d_context
        from frc_design_kernel.trials.mujoco_run import engine as mujoco_engine

        season, field = _synthetic_route_season_and_field()
        spec = _dual_intake_spec(ext_m=0.22)
        r1 = RobotEntry("r1", "BLUE", 1, spec, _make_policy("collect_stock"), (0.0, 0.0), 0.0)
        stock = (StockSeed("p1", "piece.orb", (0.60, -0.05, 0.075), "zone.field"), StockSeed("p2", "piece.orb", (0.60, 0.05, 0.075), "zone.field"))
        scen = _basic_scenario((r1,), stock=stock)
        mj = mujoco_engine()
        model = mj.MjModel.from_xml_string(build_concept_match_xml(field, scen, 0.004, season=season, all_stock=list(stock)))
        data = mj.MjData(model)
        ctx, _, stock_bids, _ = init_3d_context(season, field, scen, model, list(stock), set(), {})
        drv: ConceptPortDriver = ctx["drivers"]["r1"]
        # Both front (idx=0) and back (idx=1) intakes extend when deployed and enabled; retract otherwise.
        drv.set_intake(data, True, True)
        self.assertGreater(float(data.ctrl[drv.intake_ports[0][1]]), 0.20)
        self.assertGreater(float(data.ctrl[drv.intake_ports[1][1]]), 0.20)
        drv.set_intake(data, False, True)
        self.assertEqual(float(data.ctrl[drv.intake_ports[1][1]]), 0.0)
        # Swap which piece is closer every tick: dwell must accumulate for BOTH without resetting.
        drv.set_intake(data, True, True)
        mj.mj_forward(model, data)
        b1, b2 = stock_bids[0], stock_bids[1]
        j1, j2 = model.jnt_qposadr[model.body_jntadr[b1]], model.jnt_qposadr[model.body_jntadr[b2]]
        for step, (x1, x2) in enumerate(((0.56, 0.62), (0.62, 0.56), (0.56, 0.62))):
            data.qpos[j1:j1 + 3] = [x1, -0.04, 0.075]
            data.qpos[j2:j2 + 3] = [x2, 0.04, 0.075]
            mj.mj_forward(model, data)
            drv.try_capture(1.0 + 0.03 * step, 0.03, model, data, True, True, set(), set())
        self.assertEqual(len(drv.held), 1)
        # Negative control: piece far outside mouth does not accumulate dwell or capture.
        data.qpos[j2:j2 + 3] = [3.0, 3.0, 0.075]
        mj.mj_forward(model, data)
        drv.try_capture(2.0, 0.10, model, data, True, True, set(), set())
        self.assertNotIn(b2, drv.dwell)
        self.assertEqual(len(drv.held), 1)
        # Inside-chassis beaching nudge capped at 0.75 m/s (not 2.2 m/s).
        j_r = model.jnt_qposadr[model.body_jntadr[drv.root]]
        data.qpos[j_r:j_r + 3] = [0.0, 0.0, 0.12]
        data.qpos[j2:j2 + 3] = [0.05, 0.0, 0.075]
        data.qvel[:] = 0.0
        mj.mj_forward(model, data)
        expel_beaching_pieces(model, data, ctx, stock_bids)
        d2 = model.jnt_dofadr[model.body_jntadr[b2]]
        self.assertLessEqual(hypot(float(data.qvel[d2]), float(data.qvel[d2 + 1])), 0.80)
        # Back intake (idx=1) captures a piece placed at the rear mouth (not only idx=0).
        data.qpos[j_r:j_r + 3] = [0.0, 0.0, 0.051]
        data.qpos[j2:j2 + 3] = [-0.60, 0.0, 0.075]
        data.qvel[:] = 0.0
        mj.mj_forward(model, data)
        for step in range(4):
            drv.try_capture(3.0 + 0.03 * step, 0.03, model, data, True, True, set(), set())
        self.assertIn(b2, drv.held)
        self.assertEqual(len(drv.held), 2)


if __name__ == "__main__":
    unittest.main()
