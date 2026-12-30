"""Tests for pursuit-target retention, dense-pile sweep chords, and collection-extension AI."""

from __future__ import annotations

from math import hypot, pi
from types import SimpleNamespace
import unittest

from frc_design_kernel.trials.ai_observation import (
    _select_stratified_candidates,
    build_tactical_observation,
)
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.role_ai import load_role_policy, step_role_ai
from frc_design_kernel.trials.role_ai_helpers import pick_stock, track_decision_anchor
from frc_design_kernel.trials.role_types import (
    AreaPolicy,
    BankingOpportunity,
    RoleDecision,
    RoleState,
    Route,
    ScoreOpportunity,
    StockOption,
    WorldObservation,
)
from frc_design_kernel.trials.stock_sweep import (
    compute_sweep_bonus_and_chord,
    retain_pursuit_candidate,
    should_extend_collection_sweep,
)
from frc_design_kernel.trials.traffic import AgentState


def _policy(behaviors, *, retrieval="nearest", areas=None, arbiter=None):
    return load_role_policy(
        {
            "format": 1,
            "behaviors": behaviors,
            "stock_selector": {
                "module": retrieval,
                "areas": areas or {
                    "zone.alpha": {"priority": 2.0, "max_route_m": 25.0},
                    "zone.beta": {"priority": 2.0, "max_route_m": 25.0},
                },
            },
            "arbiter": arbiter or {
                "decision_interval_s": 0.2,
                "commitment_s": 0.4,
                "confirm_s": 1.0,
                "recovery_s": 1.0,
                "cooldown_s": 2.0,
            },
        },
        native_areas=tuple((areas or {"zone.alpha": {}, "zone.beta": {}}).keys()),
    )


def _robot_entry(pol, *, capacity=8):
    spec = ConceptRobotSpec(
        id="r1",
        name="SweepBot",
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.09,
        stowed_height_m=0.55,
        max_height_m=1.20,
        max_reach_m=0.30,
        mass_kg=50.0,
        top_speed_mps=4.0,
        accel_mps2=4.0,
        rot_rad_s=6.0,
        capacity=capacity,
        transfer_s=0.1,
        inputs=(IntakePortSpec("in0", "front", 0.60, 0.15, 0.4, 0.25),),
        outputs=(OutputPortSpec("out0", "front", "ranged", 0.25),),
    )
    return RobotEntry("r1", "BLUE", 1, spec, pol, (0.0, 0.0), 0.0)


def _simple_graph(solid_polygons=()):
    pts = {
        "n0": NavNode("n0", 0.0, 0.0, region="open"),
        "n1": NavNode("n1", 1.5, 0.0, region="open"),
    }
    return CorridorGraph(pts, (NavEdge("n0", "n1"),), solid_polygons=solid_polygons)


class TestPursuitRetentionAndConfirmReset(unittest.TestCase):
    def test_retain_pursuit_candidate_keeps_evicted_goal_past_cap(self):
        """Catches active pursuit_id eviction when _select_stratified_candidates caps candidates at 18."""
        pol = _policy([{"module": "collect_stock", "priority": 2.0}])
        cands = [
            (0.5 + i * 0.2, f"p{i:02d}", "zone.alpha", (1.0 + i * 0.2, 0.0, 0.1), "zone.alpha", None)
            for i in range(25)
        ]
        chosen_raw = _select_stratified_candidates(cands, pol, (), cap=18)
        self.assertEqual(len(chosen_raw), 18)
        # Control: without retention, p24 is evicted by cap=18.
        self.assertFalse(any(row[1] == "p24" for row in chosen_raw))
        retained = retain_pursuit_candidate(chosen_raw, cands, "p24")
        self.assertEqual(len(retained), 18)
        self.assertTrue(any(row[1] == "p24" for row in retained))
        self.assertEqual(retained[-1][1], "p24")
        # Negative control: unknown prev_goal_id leaves the capped list unchanged.
        unchanged = retain_pursuit_candidate(chosen_raw, cands, "missing-id")
        self.assertEqual([r[1] for r in unchanged], [r[1] for r in chosen_raw])

    def test_confirm_until_cleared_when_leaving_at_intake_and_times_out_when_stalled(self):
        """Catches stale confirm_until_s causing instant false confirm_timeout after re-entering at_intake."""
        pol = _policy([{"module": "collect_stock", "priority": 2.0}])
        s_in = StockOption("p1", "zone.alpha", Route("reachable", 0.3, 0.1), True, service_s=0.25, xy_m=(1.0, 0.0))
        s_out = StockOption("p1", "zone.alpha", Route("reachable", 1.1, 0.4), False, service_s=0.25, xy_m=(1.0, 0.0))

        # Step 1: enters at_intake -> arms confirm_until_s.
        obs0 = WorldObservation(0.0, 0.0, "DRIVER_OPERATED", True, True, 90.0, (), 4, False, (s_in,), pose_xy=(0.8, 0.0))
        st, dec0 = step_role_ai(pol, RoleState(), obs0)
        self.assertEqual(dec0.action, "collect")
        self.assertIsNotNone(st.confirm_until_s)

        # Step 2: leaves at_intake -> must clear confirm_until_s.
        obs1 = WorldObservation(0.4, 0.3, "DRIVER_OPERATED", True, True, 89.6, (), 4, False, (s_out,), pose_xy=(0.1, 0.0))
        st_left, dec1 = step_role_ai(pol, st, obs1)
        self.assertEqual(dec1.action, "drive_to_stock")
        self.assertIsNone(st_left.confirm_until_s)

        # Negative control: staying stalled inside at_intake past due MUST trigger confirm_timeout.
        obs_stall = WorldObservation(1.5, 0.0, "DRIVER_OPERATED", True, True, 88.5, (), 4, False, (s_in,), pose_xy=(0.8, 0.0))
        _, dec_stall = step_role_ai(pol, st, obs_stall)
        self.assertEqual(dec_stall.reason, "confirm_timeout")
        self.assertEqual(dec_stall.outcome, "abandoned")


class TestSweepChordAndDensity(unittest.TestCase):
    def test_sweep_bonus_and_chord_with_bounds_solid_and_band_controls(self):
        """Catches missing sweep-through exit waypoints through dense clusters or unsafe chords into walls/solids/bands."""
        pos = (0.0, 0.0)
        seed = (1.5, 0.0)
        peers = [(2.1, 0.05), (2.4, -0.05), (1.7, 0.40)]
        bounds = (-6.0, 6.0, -3.5, 3.5)

        bonus_dense, sweep_xy = compute_sweep_bonus_and_chord(
            pos, 0.0, seed, peers, intake_width_m=0.60, piece_radius_m=0.10, bumper_radius_m=0.50,
            remaining_cap=4, bounds_xy=bounds, stowed_h_m=0.55,
        )
        bonus_iso, sweep_iso = compute_sweep_bonus_and_chord(
            pos, pi, seed, (), intake_width_m=0.60, piece_radius_m=0.10, bumper_radius_m=0.50,
            remaining_cap=4, bounds_xy=bounds, stowed_h_m=0.55,
        )
        self.assertGreater(bonus_dense, bonus_iso)
        self.assertIsNotNone(sweep_xy)
        self.assertGreaterEqual(sweep_xy[0] - seed[0], 0.55 - 1e-6)
        self.assertLessEqual(sweep_xy[0] - seed[0], 1.20 + 1e-6)
        self.assertIsNone(sweep_iso)

        # Control: remaining_cap == 1 produces no sweep-through exit chord.
        _, sweep_cap1 = compute_sweep_bonus_and_chord(
            pos, 0.0, seed, peers, 0.60, 0.10, 0.50, 1, bounds, stowed_h_m=0.55,
        )
        self.assertIsNone(sweep_cap1)

        # Control: wall bounds directly past seed suppress an unusable clamped chord.
        _, sweep_wall = compute_sweep_bonus_and_chord(
            pos, 0.0, seed, peers, 0.60, 0.10, 0.50, 4, (-6.0, 2.15, -3.5, 3.5), stowed_h_m=0.55,
        )
        self.assertIsNone(sweep_wall)

        # Control: solid polygon directly behind seed blocks chord.
        blocker = SimpleNamespace(z0=0.0, z1=1.0, plan=((2.0, -0.5), (2.6, -0.5), (2.6, 0.5), (2.0, 0.5)))
        _, sweep_solid = compute_sweep_bonus_and_chord(
            pos, 0.0, seed, peers, 0.60, 0.10, 0.50, 4, bounds, solid_polygons=(blocker,), stowed_h_m=0.55,
        )
        self.assertIsNone(sweep_solid)

        # Control: restricted low ceiling band suppresses chord.
        _, sweep_band = compute_sweep_bonus_and_chord(
            pos, 0.0, seed, peers, 0.60, 0.10, 0.50, 4, bounds,
            passage_band_fn=lambda xyz: xyz[0] >= 2.0, stowed_h_m=0.55,
        )
        self.assertIsNone(sweep_band)

    def test_build_tactical_observation_appends_sweep_waypoint_and_marks_partner_goals(self):
        """Catches build_tactical_observation dropping sweep chords, sweep_bonus_m, or partner_goals claims."""
        pol = _policy([{"module": "collect_stock", "priority": 2.0}])
        entry = _robot_entry(pol, capacity=6)
        seeds = (
            StockSeed("p1", "item", (1.2, 0.0, 0.08), "zone.alpha"),
            StockSeed("p2", "item", (1.8, 0.05, 0.08), "zone.alpha"),
            StockSeed("p3", "item", (2.1, -0.05, 0.08), "zone.alpha"),
            StockSeed("p4", "item", (1.4, 0.3, 0.08), "zone.alpha"),
        )
        scen = ConceptMatchScenario(
            id="s", title="t", scope="test", robots=(entry,), stock=seeds,
            piece_radius_m=0.08, piece_mass_kg=0.2, graph=_simple_graph(),
            scoring_targets={"BLUE": ScoringTargetSpec("BLUE", "g1", (5.0, 0.0, 1.5), (3.5, 0.0), piece_kinds=("item",))},
        )
        env = BotEnvelope(0.88, 0.55, 0.05, 10.0, 4.0)
        obs, _coords, planned, _w_open, _meta = build_tactical_observation(
            entry, scen, t=1.0, auto_end=15.0, match_end=150.0, phase_ctrl="DRIVER_OPERATED",
            enabled=True, pos=(0.0, 0.0), vel=(0.0, 0.0), yaw=0.0, odo=0.0, env=env,
            held_ids=(), latched=False, stock_xyz=[s.at_xyz for s in seeds],
            all_held_idx=set(), in_flight_idx=set(), claimed=set(),
            agents_now={"r1": AgentState("r1", 0.0, 0.0, 0.0, 0.0, 0.45)},
            held_counts={"r1": 0}, active_actions={"r1": "stop"}, pin_timers={},
            scores={"BLUE": 0.0, "RED": 0.0}, alliance_signals={},
            window_fn=lambda _a, _t: (True, 0.0, 60.0),
            partner_goals={"p4"},
        )
        by_id = {o.target_id: o for o in obs.stock}
        self.assertGreater(by_id["p1"].sweep_bonus_m, 0.0)
        self.assertGreaterEqual(len(planned["p1"].waypoints), 2)
        self.assertAlmostEqual(planned["p1"].waypoints[0][0], 1.2, places=2)
        self.assertGreaterEqual(planned["p1"].waypoints[-1][0] - 1.2, 0.55 - 1e-6)
        # Route.distance_m remains the unmodified distance to p1 (not the sweep chord exit).
        self.assertAlmostEqual(by_id["p1"].route.distance_m, 1.2, places=2)
        self.assertTrue(by_id["p4"].claimed_by_partner)
        self.assertFalse(by_id["p1"].claimed_by_partner)


class TestSweepExtensionAndWatchdog(unittest.TestCase):
    def test_should_extend_collection_sweep_dense_vs_thin_cap1_and_win_urgent(self):
        """Catches bulk hoppers peeling off mid-pile or single-capacity/urgent bots staying stuck collecting."""
        dense = (
            StockOption("p1", "zone.alpha", Route("reachable", 0.7, 0.2), False, xy_m=(0.7, 0.0)),
            StockOption("p2", "zone.alpha", Route("reachable", 1.1, 0.4), False, xy_m=(1.0, 0.4)),
        )
        self.assertTrue(should_extend_collection_sweep(2, 6, (0.0, 0.0), 0.0, dense))
        # Negative controls: capacity==1, thinned pile, claimed/station items.
        self.assertFalse(should_extend_collection_sweep(1, 1, (0.0, 0.0), 0.0, dense))
        thin = (StockOption("far", "zone.alpha", Route("reachable", 3.0, 1.0), False, xy_m=(3.0, 0.0)),)
        self.assertFalse(should_extend_collection_sweep(2, 6, (0.0, 0.0), 0.0, thin))
        station_only = (
            StockOption("station:s1:slot-1", "zone.alpha", Route("reachable", 0.4, 0.1), False, xy_m=(0.4, 0.0)),
            StockOption("p_claimed", "zone.alpha", Route("reachable", 0.4, 0.1), False, claimed_by_partner=True, xy_m=(0.4, 0.1)),
        )
        self.assertFalse(should_extend_collection_sweep(2, 6, (0.0, 0.0), 0.0, station_only))

        pol = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 2}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])
        sc_ok = ScoreOpportunity("g1", Route("reachable", 2.0, 0.8), False, True, 0.0, 0.3, window_remaining_s=40.0)
        obs_stay = WorldObservation(5.0, 1.0, "DRIVER_OPERATED", True, True, 85.0, ("h1", "h2"), 6, False, dense, sc_ok, pose_xy=(0.0, 0.0))
        _, dec_stay = step_role_ai(pol, RoleState(active_module="collect_stock", last_held_count=2), obs_stay)
        self.assertEqual(dec_stay.module, "collect_stock")

        # Control: thin pile -> peels off to score_target.
        obs_leave = WorldObservation(5.0, 1.0, "DRIVER_OPERATED", True, True, 85.0, ("h1", "h2"), 6, False, thin, sc_ok, pose_xy=(0.0, 0.0))
        _, dec_leave = step_role_ai(pol, RoleState(active_module="collect_stock", last_held_count=2), obs_leave)
        self.assertEqual(dec_leave.module, "score_target")

        # Control: win_urgent overrides sweep extension even in a dense pile.
        sc_urg = ScoreOpportunity("g1", Route("reachable", 2.0, 0.8), False, True, 0.0, 0.3, window_remaining_s=1.8)
        obs_urg = WorldObservation(5.0, 1.0, "DRIVER_OPERATED", True, True, 85.0, ("h1", "h2"), 6, False, dense, sc_urg, pose_xy=(0.0, 0.0))
        _, dec_urg = step_role_ai(pol, RoleState(active_module="collect_stock", last_held_count=2), obs_urg)
        self.assertEqual(dec_urg.module, "score_target")

    def test_pick_stock_uses_euclidean_deadband_and_sweep_bonus(self):
        """Catches corridor edge_pen jitter breaking target lock inside 0.65 m deadband."""
        lim = AreaPolicy(1.0, 10.0, None)
        pol = _policy([{"module": "collect_stock", "priority": 2.0}], areas={"zone.alpha": {"priority": 1.0, "max_route_m": 10.0}})
        s_prev = StockOption("s1", "zone.alpha", Route("reachable", 4.50, 1.5), False, xy_m=(2.0, 0.0))
        s_jitter = StockOption("s2", "zone.alpha", Route("reachable", 2.10, 0.7), False, xy_m=(1.7, 0.0))
        # Static Euclidean delta is 0.30 m < 0.65 m -> keeps s1 despite dynamic route_distance jump.
        chosen = pick_stock(pol, [(s_prev, lim), (s_jitter, lim)], prev_pursuit_id="s1", pose_xy=(0.0, 0.0))
        self.assertEqual(chosen.target_id, "s1")
        # Control: dense bonus wins when no prev_pursuit_id locks another target.
        s_iso = StockOption("iso", "zone.alpha", Route("reachable", 2.0, 0.8), False, xy_m=(2.0, 0.0), sweep_bonus_m=0.0)
        s_cl = StockOption("cl", "zone.alpha", Route("reachable", 2.4, 0.9), False, xy_m=(2.4, 0.0), sweep_bonus_m=0.9)
        self.assertEqual(pick_stock(pol, [(s_iso, lim), (s_cl, lim)]).target_id, "cl")

    def test_cluster_dither_keeps_goal_started_s_while_capture_resets_it(self):
        """Catches 2-ball zero-gain cluster dithering resetting watchdog and productive captures false-tripping it."""
        s1 = StockOption("p1", "zone.alpha", Route("reachable", 1.0, 0.4), False, xy_m=(1.0, 0.0))
        s2 = StockOption("p2", "zone.alpha", Route("reachable", 1.1, 0.4), False, xy_m=(1.8, 0.0))
        st0 = RoleState(
            active_module="collect_stock", goal_anchor_id="p1",
            goal_anchor_xy=(0.0, 0.0), goal_anchor_s=1.0,
            goal_start_xy=(0.0, 0.0), goal_started_s=1.0,
        )
        obs = WorldObservation(3.0, 0.8, "DRIVER_OPERATED", True, True, 80.0, (), 4, False, (s1, s2), pose_xy=(0.2, 0.0))
        dec = RoleDecision("p2", "drive_to_stock", "running", "nearest", 3.2, False, "collect_stock")
        st_dither = track_decision_anchor(st0, dec, obs)
        self.assertEqual(st_dither.goal_anchor_id, "p2")
        self.assertEqual(st_dither.goal_started_s, 1.0)
        self.assertEqual(st_dither.goal_start_xy, (0.0, 0.0))

        # Control: distant target switch (> 1.50 m) cleanly resets goal_started_s.
        s_far = StockOption("p_far", "zone.alpha", Route("reachable", 3.5, 1.2), False, xy_m=(4.0, 0.0))
        dec_far = RoleDecision("p_far", "drive_to_stock", "running", "nearest", 3.2, False, "collect_stock")
        obs_far = WorldObservation(3.0, 0.8, "DRIVER_OPERATED", True, True, 80.0, (), 4, False, (s1, s_far), pose_xy=(0.2, 0.0))
        st_far = track_decision_anchor(st0, dec_far, obs_far)
        self.assertEqual(st_far.goal_started_s, 3.0)
        self.assertEqual(st_far.goal_start_xy, (0.2, 0.0))

        # Control: real capture (len(held) increases) resets goal_started_s and goal_start_xy in step_role_ai.
        pol = _policy([{"module": "collect_stock", "priority": 2.0}])
        obs_cap = WorldObservation(5.2, 0.5, "DRIVER_OPERATED", True, True, 80.0, ("h1",), 4, False, (s2,), pose_xy=(0.4, 0.1))
        st_cap, _ = step_role_ai(pol, st0, obs_cap)
        self.assertEqual(st_cap.goal_started_s, 5.2)
        self.assertEqual(st_cap.goal_start_xy, (0.4, 0.1))

    def test_collection_congested_requires_two_stalls_or_area_cooldown(self):
        """Catches a single minor stall prematurely abandoning retrieval via congestion_score_fallback."""
        pol = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 6}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])
        stock = (
            StockOption("p1", "zone.alpha", Route("reachable", 1.0, 0.4), False, xy_m=(1.0, 0.0)),
            StockOption("p2", "zone.alpha", Route("reachable", 1.2, 0.5), False, xy_m=(1.2, 0.0)),
        )
        sc = ScoreOpportunity("g1", Route("reachable", 2.0, 0.8), False, True, 0.0, 0.3)

        # Single stall (stall_count=1) must keep collecting instead of dumping a partial batch.
        obs_s1 = WorldObservation(2.0, 0.1, "DRIVER_OPERATED", True, True, 88.0, ("h1", "h2"), 6, False, stock, sc, pose_xy=(0.0, 0.0))
        _, dec_s1 = step_role_ai(pol, RoleState(stall_count=1, last_held_count=2), obs_s1)
        self.assertEqual(dec_s1.action, "drive_to_stock")

        # Control: two stalls (stall_count=2) trigger congestion_score_fallback.
        _, dec_s2 = step_role_ai(pol, RoleState(stall_count=2, last_held_count=2), obs_s1)
        self.assertEqual(dec_s2.action, "drive_to_score")
        self.assertEqual(dec_s2.reason, "congestion_score_fallback")

        # Control: active area: cooldown also triggers congestion_score_fallback even with stall_count=0.
        st_area = RoleState(stall_count=0, last_held_count=2, cooldowns=(("area:zone.alpha", 10.0),))
        _, dec_area = step_role_ai(pol, st_area, obs_s1)
        self.assertEqual(dec_area.action, "drive_to_score")
        self.assertEqual(dec_area.reason, "congestion_score_fallback")

    def test_ferry_and_bank_extend_sweep_only_with_closed_window_margin(self):
        """Catches ferry/bank cutting off a dense pile sweep early or missing an imminent window open."""
        dense = (
            StockOption("p1", "zone.alpha", Route("reachable", 0.7, 0.2), False, xy_m=(0.7, 0.0)),
            StockOption("p2", "zone.alpha", Route("reachable", 1.1, 0.4), False, xy_m=(1.0, 0.4)),
        )
        sc_far = ScoreOpportunity("g1", Route("reachable", 2.0, 1.0), False, False, 10.0, 0.3)
        sc_soon = ScoreOpportunity("g1", Route("reachable", 2.0, 1.0), False, False, 5.0, 0.3)
        ferry = ScoreOpportunity("f1", Route("reachable", 2.0, 0.8), False, True, 0.0, 0.3)
        bank = BankingOpportunity("b1", Route("reachable", 2.0, 0.8), False, 0, 5, 0.3)

        pol_ferry = _policy([
            {"module": "score_target", "priority": 4.0, "params": {"when_closed": "defer", "stage_lead_s": 2.5}},
            {"module": "ferry_stock", "priority": 3.0, "params": {"min_batch": 2}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])
        st_col = RoleState(active_module="collect_stock", last_held_count=2)
        obs_far = WorldObservation(5.0, 1.0, "DRIVER_OPERATED", True, True, 85.0, ("h1", "h2"), 6, False, dense, sc_far, ferry_target=ferry, pose_xy=(0.0, 0.0))
        self.assertEqual(step_role_ai(pol_ferry, st_col, obs_far)[1].module, "collect_stock")
        # Control: tight closed window (5.0 <= 1.0 + 2.5 + 2.0) exits sweep for ferry_stock.
        obs_soon = WorldObservation(5.0, 1.0, "DRIVER_OPERATED", True, True, 85.0, ("h1", "h2"), 6, False, dense, sc_soon, ferry_target=ferry, pose_xy=(0.0, 0.0))
        self.assertEqual(step_role_ai(pol_ferry, st_col, obs_soon)[1].module, "ferry_stock")

        pol_bank = _policy([
            {"module": "score_target", "priority": 4.0, "params": {"when_closed": "defer", "stage_lead_s": 2.5}},
            {"module": "bank_stock", "priority": 3.0, "params": {"min_batch": 2}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])
        obs_bfar = WorldObservation(5.0, 1.0, "DRIVER_OPERATED", True, True, 85.0, ("h1", "h2"), 6, False, dense, sc_far, banking_target=bank, pose_xy=(0.0, 0.0))
        self.assertEqual(step_role_ai(pol_bank, st_col, obs_bfar)[1].module, "collect_stock")
        # Control: already in bank_stock continues unloading instead of extending sweep.
        st_bank = RoleState(active_module="bank_stock", last_held_count=2)
        self.assertEqual(step_role_ai(pol_bank, st_bank, obs_bfar)[1].module, "bank_stock")


if __name__ == "__main__":
    unittest.main()
