"""Season-neutral tests for batch-unload hysteresis, path-oscillation QC, serial 3D intake, corridor lane cost, physical climb docking, and expected solo scoring."""

from __future__ import annotations

import unittest

from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    EndgameTargetSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.cycle_isolator import estimate_expected_solo_score
from frc_design_kernel.trials.match_qc import evaluate_match_qc
from frc_design_kernel.trials.role_ai import load_role_policy, step_role_ai
from frc_design_kernel.trials.role_types import (
    BankingOpportunity,
    RoleState,
    Route,
    ScoreOpportunity,
    StockOption,
    WorldObservation,
)


def _policy(behaviors):
    return load_role_policy(
        {
            "format": 1,
            "behaviors": behaviors,
            "stock_selector": {"module": "nearest", "areas": {"zone.mid none 1": {"priority": 2.0, "max_route_m": 25.0}}},
        },
        native_areas=("zone.mid none 1",),
    )


def _bot_spec(*, height_m: float = 0.48, intake_s: float = 0.20, cap: int = 12) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="bot", name="Bot", frame_x_m=0.68, frame_y_m=0.68, bumper_m=0.08,
        stowed_height_m=height_m, max_height_m=height_m, max_reach_m=0.25, mass_kg=45.0,
        top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=4.5, capacity=cap, transfer_s=0.1,
        inputs=(IntakePortSpec(id="in", face="front", width_m=0.55, extension_m=0.16, heading_tol_rad=0.7, seconds_per_piece=intake_s, requires_stop=False, pieces=("piece.orb",)),),
        outputs=(OutputPortSpec(id="out", face="front", kind="ranged", seconds_per_piece=0.15, requires_stop=False, success_fraction=0.9, release_height_m=0.45, launch_speed_min_mps=5.0, launch_speed_max_mps=10.5, elev_min_rad=0.7, elev_max_rad=1.3, aim_tol_rad=0.1, pieces=("piece.orb",)),),
    )


class SoloExpectationAndOscillationTests(unittest.TestCase):
    def test_ferry_and_bank_unload_full_batch_without_one_piece_collect_ping_pong(self):
        """Catches collect_stock preempting ferry_stock/bank_stock after unloading 1 piece (50->49 ping-pong)."""
        pol = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 12, "when_closed": "defer", "stage_lead_s": 2.5}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 12}},
            {"module": "ferry_stock", "priority": 1.8, "params": {"min_batch": 1, "only_when_window_closed": True, "min_next_window_s": 7.5}},
        ])
        closed = ScoreOpportunity("goal", Route("reachable", 2.0, 0.5), ready=False, window_open=False, next_window_in_s=18.0, service_s=0.15)
        ferry = ScoreOpportunity("ferry:blue", Route("reachable", 0.1, 0.0), ready=True, window_open=True, next_window_in_s=0.0, service_s=0.15)
        stock = (StockOption("p1", "zone.mid none 1", Route("reachable", 3.0, 0.7), False, xy_m=(0.0, 0.0)),)
        obs = WorldObservation(
            40.0, 10.0, "DRIVER_OPERATED", True, True, 120.0,
            tuple(f"h{i}" for i in range(11)), 12, False, stock, closed, ferry,
        )
        # Robot is actively ferrying and just dropped from 12 -> 11: must continue ferrying, NOT drive back for 1 piece!
        _, dec = step_role_ai(pol, RoleState(active_module="ferry_stock"), obs)
        self.assertEqual(dec.module, "ferry_stock")
        self.assertEqual(dec.action, "ferry_release")

        # Same for bank_stock during solo closed-window gap (4.2s left > travel 0.5 + stage_lead 2.5): keep banking!
        pol_b = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 12, "when_closed": "defer", "stage_lead_s": 2.5}},
            {"module": "bank_stock", "priority": 2.5, "params": {"only_when_window_closed": True, "min_next_window_s": 5.0, "min_batch": 6}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 12}},
        ])
        closed_4s = ScoreOpportunity("goal", Route("reachable", 2.0, 0.5), ready=False, window_open=False, next_window_in_s=4.2, service_s=0.15)
        bank = BankingOpportunity("buf", Route("reachable", 0.1, 0.0), ready=True, stored_count=2, capacity=20, service_s=0.15)
        obs_b = WorldObservation(
            52.0, 12.0, "DRIVER_OPERATED", True, True, 108.0,
            ("h1", "h2", "h3"), 12, False, stock, closed_4s, None, None, None, banking_target=bank,
        )
        _, dec_b = step_role_ai(pol_b, RoleState(active_module="bank_stock"), obs_b)
        self.assertEqual(dec_b.module, "bank_stock")
        self.assertEqual(dec_b.action, "bank_release")

    def test_match_qc_catches_4s_back_and_forth_corridor_oscillation(self):
        """Catches high-speed 4s back-and-forth path thrashing that evades the 12s bounding-box loop check."""
        pol = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 4}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])

        class _Scen:
            robots = (RobotEntry("B1", "BLUE", 1, _bot_spec(), pol, (0.0, 0.0), 0.0),)
            stock = (StockSeed("s1", "piece.orb", (2.0, 0.0, 0.08), "zone.mid none 1"),)

        summary = {"shotCounts": {"B1": 10}, "placedCounts": {"B1": 0}}
        # Failing control: ping-ponging x = 2.0 -> 3.2 -> 2.0 -> 3.2 -> 2.0 in 4.0s (4.8m path, 0.0m net)
        xs = [2.0, 2.4, 2.8, 3.2, 2.8, 2.4, 2.0, 2.4, 2.8, 3.2, 2.8, 2.4, 2.0, 2.4, 2.8, 3.2, 2.8, 2.4, 2.0]
        bad_samples = [
            {
                "t": round(40.0 + 0.25 * k, 3), "enabled": True, "window_open": {"BLUE": False, "RED": True},
                "pos": {"B1": (xs[k], 0.0)}, "actions": {"B1": "drive_to_point"}, "modules": {"B1": "score_target"},
                "latched": {"B1": False}, "held": {"B1": 6}, "active_stock": 10,
            }
            for k in range(len(xs))
        ]
        res_bad = evaluate_match_qc(_Scen(), summary, bad_samples, _Scen.stock, duration_s=50.0)
        self.assertFalse(res_bad["passed"])
        self.assertTrue(any(f["code"] == "robot_path_oscillation" for f in res_bad["failures"]), res_bad)

        # Passing control: smooth straight transit across the same duration
        ok_samples = [
            {
                "t": round(40.0 + 0.25 * k, 3), "enabled": True, "window_open": {"BLUE": True, "RED": False},
                "pos": {"B1": (1.0 + 0.35 * k, 0.0)}, "actions": {"B1": "drive_to_stock"}, "modules": {"B1": "collect_stock"},
                "latched": {"B1": False}, "held": {"B1": 0}, "active_stock": 10,
            }
            for k in range(len(xs))
        ]
        res_ok = evaluate_match_qc(_Scen(), summary, ok_samples, _Scen.stock, duration_s=50.0)
        self.assertTrue(res_ok["passed"], res_ok)

    def test_mujoco_serial_intake_enforces_seconds_per_piece_across_cluster(self):
        """Catches parallel vacuum intake swallowing an entire 10-piece cluster in 0.10s."""
        try:
            import mujoco as mj
        except ImportError:
            self.skipTest("mujoco not installed")
        from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver
        from frc_design_kernel.trials.concept_mujoco import build_concept_match_xml

        pol = _policy([{"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 12}}])
        spec = _bot_spec(intake_s=0.20, cap=12)
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (0.0, 0.0), 0.0)
        # Cluster 10 pieces right in front of the robot's intake mouth (x ~ 0.50m)
        stock = tuple(StockSeed(f"p{i}", "piece.orb", (0.48 + 0.02 * (i % 3), -0.15 + 0.03 * i, 0.075), "zone.mid none 1") for i in range(10))
        graph = CorridorGraph({"n0": NavNode("n0", 0.0, 0.0)}, ())
        scen = ConceptMatchScenario(
            id="s", title="s", scope="s", bounds_xy=(-4.0, 4.0, -3.0, 3.0), graph=graph,
            robots=(entry,), stock=stock, scoring_targets=(), endgame_targets=(), piece_radius_m=0.075, piece_mass_kg=0.2,
        )
        model = mj.MjModel.from_xml_string(build_concept_match_xml(None, scen, 0.004, all_stock=stock))
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        stock_bids = [model.body(f"piece_{s.piece_id}").id for s in stock]
        drv = ConceptPortDriver(entry, model, {b: s.piece_id for b, s in zip(stock_bids, stock)}, {}, 0.075, 0.2, 1, stock_seeds={b: s for b, s in zip(stock_bids, stock)})
        for k in range(11):  # 0.0s .. 1.0s at 0.10s ticks -> at 0.20s/piece, at most 6 pieces can be captured
            drv.try_capture(round(k * 0.10, 4), 0.10, model, data, True, True, set())
        self.assertGreaterEqual(len(drv.held), 4)
        self.assertLessEqual(len(drv.held), 6)

    def test_corridor_envelope_prefers_flat_underpass_over_braked_ramp_for_low_bot(self):
        """Catches low-profile bots routing over 15-deg ramps instead of slightly wider flat underpasses."""
        pts = {
            "a": NavNode("a", 5.5, 0.0),
            "r1": NavNode("r1", 4.6, 1.4), "r2": NavNode("r2", 2.4, 1.4),
            "u1": NavNode("u1", 4.6, 3.0), "u2": NavNode("u2", 2.4, 3.0),
            "b": NavNode("b", 1.2, 1.5),
        }
        edges = (
            NavEdge("a", "r1"), NavEdge("r1", "r2", speed_factor=0.55, grade_deg=15.0, tag="ramp"), NavEdge("r2", "b"),
            NavEdge("a", "u1"), NavEdge("u1", "u2", max_height_m=0.56, speed_factor=1.0, grade_deg=0.0, tag="underpass"), NavEdge("u2", "b"),
        )
        graph = CorridorGraph(pts, edges)
        low_env = BotEnvelope(width_m=0.84, upright_height_m=0.48, clearance_m=0.05, speed_mps=4.5, max_grade_deg=18.0)
        tall_env = BotEnvelope(width_m=0.84, upright_height_m=0.68, clearance_m=0.05, speed_mps=4.5, max_grade_deg=18.0)
        self.assertIn("underpass", graph.plan_route((5.5, 0.0), (1.2, 1.5), low_env).edge_tags)
        self.assertIn("ramp", graph.plan_route((5.5, 0.0), (1.2, 1.5), tall_env).edge_tags)

    def test_unsnapped_climber_never_levitates_or_awards_latch(self):
        """Catches open-carpet levitation where step_3d_climber_driver teleports z_fin and sets latched_s when snapped=False."""
        try:
            import mujoco as mj
        except ImportError:
            self.skipTest("mujoco not installed")
        from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver
        from frc_design_kernel.trials.concept_mujoco import build_concept_match_xml

        pol = _policy([{"module": "endgame_climb", "priority": 4.0, "params": {"start_remaining_s": 15.0}}])
        eg_cfg = EndgamePortSpec(enabled=True, climb_s=2.0, reach_height_m=0.90, lift_height_m=0.25)
        spec = ConceptRobotSpec(
            id="climber", name="Climber", frame_x_m=0.68, frame_y_m=0.68, bumper_m=0.08,
            stowed_height_m=0.55, max_height_m=0.95, max_reach_m=0.25, mass_kg=48.0,
            top_speed_mps=4.0, accel_mps2=4.0, rot_rad_s=4.5, capacity=4, transfer_s=0.1,
            inputs=(IntakePortSpec("in", "front", 0.5, 0.15, 0.6, 0.2),),
            outputs=(OutputPortSpec("out", "front", "ranged", 0.2, release_height_m=0.45, launch_speed_min_mps=5.0, launch_speed_max_mps=10.0, elev_min_rad=0.7, elev_max_rad=1.2),),
            endgame=eg_cfg,
        )
        # Robot is 3.0m away from the rung -> cannot snap!
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (4.0, 0.0), 0.0)
        eg_tgt = EndgameTargetSpec("BLUE", "thing.rung blue 1", (6.7, 0.0), (7.2, 0.0, 0.72), ends_xyz=((7.2, -0.5, 0.72), (7.2, 0.5, 0.72)), lift_body_bottom_m=0.25)
        graph = CorridorGraph({"n0": NavNode("n0", 4.0, 0.0)}, ())
        scen = ConceptMatchScenario(
            id="s", title="s", scope="s", bounds_xy=(-8.0, 8.0, -4.0, 4.0), graph=graph,
            robots=(entry,), stock=(), scoring_targets=(), endgame_targets=(eg_tgt,),
            piece_radius_m=0.075, piece_mass_kg=0.2,
        )
        model = mj.MjModel.from_xml_string(build_concept_match_xml(None, scen, 0.004, all_stock=()))
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        drv = ConceptPortDriver(entry, model, {}, {}, 0.075, 0.2, 1, rung_ends_m=eg_tgt.ends_xyz)
        for k in range(30):
            drv.step_climber(k * 0.1, model, data, True, True, endgame_target=eg_tgt, all_targets=(eg_tgt,))
        self.assertFalse(drv.snapped)
        self.assertIsNone(drv.latched_s)
        self.assertLess(float(data.xpos[drv.root][2]), 0.15)

    def test_estimate_expected_solo_score_bounds_and_active_window_urgency(self):
        """Verifies analytical solo score estimation and active-window closing return urgency."""
        pol = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 20, "when_closed": "defer"}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 20}},
        ])
        # Active window closes in 3.0s while robot holds 10 pieces -> must return to score rather than collect more!
        open_closing = ScoreOpportunity("goal", Route("reachable", 4.0, 1.0), ready=False, window_open=True, next_window_in_s=0.0, service_s=0.15, window_remaining_s=3.0)
        stock = (StockOption("p1", "zone.mid none 1", Route("reachable", 1.0, 0.2), False, xy_m=(0.0, 0.0)),)
        obs = WorldObservation(
            77.0, 20.0, "DRIVER_OPERATED", True, True, 85.0,
            tuple(f"h{i}" for i in range(10)), 20, False, stock, open_closing,
        )
        _, dec = step_role_ai(pol, RoleState(), obs)
        self.assertEqual(dec.module, "score_target")
        self.assertEqual(dec.action, "drive_to_score")

        # Expected solo score estimator returns valid bounded range and physical intake floor.
        spec = _bot_spec(intake_s=0.20, cap=20)
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (4.5, 0.0), 0.0)
        graph = CorridorGraph({"n0": NavNode("n0", 4.5, 0.0), "n1": NavNode("n1", 0.0, 0.0)}, (NavEdge("n0", "n1", tag="flat"),))
        tgt = ScoringTargetSpec("BLUE", "thing.goal blue 1", (4.5, 0.0, 1.8), (5.5, 0.0), priority=1.0)
        stock_seeds = tuple(StockSeed(f"p{i}", "piece.orb", (0.0, -1.0 + 0.1 * i, 0.075), "zone.mid none 1") for i in range(40))
        scen = ConceptMatchScenario(
            id="s", title="s", scope="s", bounds_xy=(-8.0, 8.0, -4.0, 4.0), graph=graph,
            robots=(entry,), stock=stock_seeds, scoring_targets={"BLUE": (tgt,)}, endgame_targets={},
            piece_radius_m=0.075, piece_mass_kg=0.2,
        )
        est = estimate_expected_solo_score(scen, "B1", seconds=160.0)
        self.assertEqual(est["primaryCorridorTag"], "flat")
        self.assertAlmostEqual(est["minPhysicalAcquireSPerPiece"], 0.20, places=3)
        self.assertGreater(est["expectedTotalPts"], 0.0)
        self.assertLess(est["expectedRangePts"][0], est["expectedRangePts"][1])

    def test_solo_human_players_match_active_alliance_and_face_play_field(self):
        """Catches opponent-alliance human activation and outward-facing human yaw in solo studies."""
        from types import SimpleNamespace
        from frc_design_kernel.trials.concept_human_routes import audit_human_players_qc
        from frc_design_kernel.trials.concept_human_transport import compute_human_frame_poses, find_waiting_slot_request
        from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec

        pol = _policy([{"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}}])
        b1 = RobotEntry("B1", "BLUE", 1, _bot_spec(), pol, (5.0, 0.0), 0.0)
        sup_blue = StaffedSupplySpec(
            "wall-blue", "BLUE", "piece.orb", 10, (6.9, 2.9, 0.12), "zone.mid none 1",
            chute_dir_xyz=(0.0, 0.0, -1.0), route_kind="over_wall", release_xyz=(9.0, 2.9, 1.25),
        )
        sup_red = StaffedSupplySpec(
            "chute-red", "RED", "piece.orb", 10, (-7.7, -3.1, 0.12), "zone.mid none 1",
            chute_top_xyz=(-8.8, -3.1, 1.0), chute_dir_xyz=(1.0, 0.0, 0.0),
        )
        scen = SimpleNamespace(robots=(b1,), bounds_xy=(-8.27, 8.27, -4.03, 4.03), staffed_supplies=(sup_blue, sup_red))
        # Red chute must NOT activate in a solo BLUE study (no RED robots present)
        self.assertIsNone(find_waiting_slot_request(sup_red, scen, {"B1": (5.0, 0.0)}, {"B1": 0}, {}, set(), ()))

        # Default chute_dir_xyz=(0,0,-1) + worker_returns must STILL face into the play field (yaw ~ pi, dot >= 0.8)
        mans = [{"id": "hp-blue-1", "alliance": "BLUE", "role": "human_player", "pos": [9.02, 2.92, 0.0], "yawRad": 3.1416}]
        ctx = {
            "human_carries": [{"sup_id": "wall-blue", "worker": 0, "t0": 1.0, "t1": 2.0, "pick_xy": (9.02, 2.92), "dep_xy": (9.02, 2.92), "route_kind": "over_wall"}],
            "worker_returns": {}, "tray_clears": [],
        }
        poses_carry = compute_human_frame_poses(mans, scen, ctx, 1.5, "DRIVER_OPERATED")
        fails_ok, met_ok = audit_human_players_qc(scen, mans, [{"t": 1.5, "humanPoses": poses_carry}])
        self.assertEqual(fails_ok, [], fails_ok)
        self.assertGreaterEqual(met_ok["minInwardFacingDot"], 0.8)
        self.assertEqual(met_ok["mannequinAlliances"], ["BLUE"])

        # Failing controls: opponent RED mannequin/activation AND outward-facing yaw=0.0 at x=+9.02 must be caught!
        bad_mans = [
            {"id": "hp-blue-1", "alliance": "BLUE", "role": "human_player", "pos": [9.02, 2.92, 0.0], "yawRad": 0.0},
            {"id": "hp-red-1", "alliance": "RED", "role": "human_player", "pos": [-9.48, -3.37, 0.0], "yawRad": 0.0},
        ]
        bad_frames = [{"t": 2.0, "humanPoses": {"hp-blue-1": [9.02, 2.92, 0.0, 0.0, 1], "hp-red-1": [-9.48, -3.37, 0.0, 0.0, 1]}}]
        fails_bad, _ = audit_human_players_qc(scen, bad_mans, bad_frames)
        codes = {f["code"] for f in fails_bad}
        self.assertIn("inactive_alliance_human_present", codes)
        self.assertIn("inactive_alliance_human_activated", codes)
        self.assertIn("human_facing_away_from_field", codes)


if __name__ == "__main__":
    unittest.main()
