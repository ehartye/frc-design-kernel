"""Season-neutral tests and controls for pocket escape, anchor snapping, hysteresis, and solo audit math."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
import unittest

from frc_design_kernel.trials.ai_observation import (
    _append_station_slot_options,
    build_tactical_observation,
)
from frc_design_kernel.trials.concept_human_routes import BankingTargetSpec
from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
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
from frc_design_kernel.trials.role_ai import load_role_policy
from frc_design_kernel.trials.role_ai_helpers import apply_stall_watchdog, pick_stock
from frc_design_kernel.trials.role_types import (
    AreaPolicy,
    RoleState,
    Route,
    StockOption,
    WorldObservation,
)
from frc_design_kernel.trials.solo_audit import estimate_expected_solo_score
from frc_design_kernel.trials.traffic import AgentState, _trigger_escape


def _policy(behaviors, *, retrieval="nearest", areas=None, cooldown_s=2.0):
    area_map = areas or {"zone.alpha": {"priority": 2.0, "max_route_m": 25.0}}
    return load_role_policy(
        {
            "format": 1,
            "behaviors": behaviors,
            "stock_selector": {"module": retrieval, "areas": area_map},
            "arbiter": {
                "decision_interval_s": 0.2,
                "commitment_s": 0.4,
                "confirm_s": 1.0,
                "recovery_s": 1.0,
                "cooldown_s": cooldown_s,
            },
        },
        native_areas=tuple(area_map.keys()),
    )


def _robot_entry(pol, *, capacity=12, intake_s=0.20, height_m=0.50):
    spec = ConceptRobotSpec(
        id="r1",
        name="TestBot",
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=height_m,
        max_height_m=1.20,
        max_reach_m=0.30,
        mass_kg=50.0,
        top_speed_mps=4.5,
        accel_mps2=4.5,
        rot_rad_s=6.0,
        capacity=capacity,
        transfer_s=0.1,
        inputs=(IntakePortSpec("in0", "front", 0.60, 0.16, 0.6, intake_s, requires_stop=False, pieces=("piece.orb",)),),
        outputs=(OutputPortSpec("out0", "front", "ranged", 0.15, requires_stop=False, success_fraction=0.9, pieces=("piece.orb",)),),
    )
    return RobotEntry("r1", "BLUE", 1, spec, pol, (0.0, 0.0), 0.0)


def _poly(x0, y0, x1, y1, z0=0.0, z1=1.8):
    return SimpleNamespace(plan=((x0, y0), (x1, y0), (x1, y1), (x0, y1)), z0=z0, z1=z1, bbox=(x0, x1, y0, y1))


class PocketEscapeAndHysteresisTests(unittest.TestCase):
    def test_trigger_escape_prefers_wide_exit_over_shallow_pocket_and_backs_off(self):
        """Catches 0.35 m clearance cap picking a shallow dead-end corner and fixed 0.70 s re-escape thrashing."""
        # Robot at (0, 0) faces +X into a distant blocking pillar at x=1.25..1.45, y=-0.4..0.4.
        # -Y has a shallow dead-end pocket (wall at y=-1.66 -> clr = 0.36 m at step 0.85).
        # +Y is wide open (bounds at y=+4.0 -> clr > 1.45 m, triggers +0.28 lateral bypass).
        # -X is also open behind the robot.
        front_wall = _poly(1.25, -0.45, 1.45, 0.45)
        south_pocket = _poly(-1.5, -1.78, 1.25, -1.66)
        bounds = (-4.0, 4.0, -4.0, 4.0)
        ag = AgentState("r1", 0.0, 0.0, radius_m=0.45)

        esc1 = _trigger_escape(ag, (1.0, 0.0), (), (), bounds, 10.0, (front_wall, south_pocket))
        self.assertGreater(esc1.escape_dir[1], 0.5, f"Expected wide +Y lateral exit, got {esc1.escape_dir}")
        self.assertAlmostEqual(esc1.escape_until_s - 10.0, 0.70, places=3)
        self.assertAlmostEqual(esc1.last_escape_s, 10.0, places=3)

        # Control: re-escaping within 3.0 s extends duration to 1.15 s.
        esc2 = _trigger_escape(ag, (1.0, 0.0), (), (), bounds, 12.2, (front_wall, south_pocket), esc1.last_escape_s)
        self.assertAlmostEqual(esc2.escape_until_s - 12.2, 1.15, places=3)

        # Negative control: after > 3.0 s cooldown, escape duration returns to 0.70 s.
        esc3 = _trigger_escape(ag, (1.0, 0.0), (), (), bounds, 16.0, (front_wall, south_pocket), esc1.last_escape_s)
        self.assertAlmostEqual(esc3.escape_until_s - 16.0, 0.70, places=3)

    def test_nearest_point_prevents_corner_graze_cross_field_anchor_jump(self):
        """Catches 1 cm wall-corner pinch snapping nearest_point > 4 m away instead of a clear 1.0 m node."""
        # Wall panel corner sits right beside xy=(8.19, 0.822).
        wall_south = _poly(8.26, -0.34, 8.32, 0.91)
        wall_north = _poly(8.259, 0.922, 8.63, 2.74)
        graph = CorridorGraph(
            points={
                "near_east": NavNode("near_east", 7.65, 1.71, "east"),
                "far_west": NavNode("far_west", 4.74, 3.40, "west"),
            },
            edges=(NavEdge("near_east", "far_west"),),
            solid_polygons=(wall_south, wall_north),
        )
        wide_bot = BotEnvelope(width_m=0.83, upright_height_m=0.52, clearance_m=0.06, max_grade_deg=20.0, speed_mps=4.4)
        self.assertEqual(graph.nearest_point((8.19, 0.822), env=wide_bot, margin_m=0.02).node_id, "near_east")

        # Negative control: in open space (not pinched against a wall), a narrow gap between two posts MUST still skip the blocked closer anchor.
        post_a = _poly(7.16, 0.68, 7.26, 0.74)
        post_b = _poly(7.16, -0.16, 7.26, -0.10)
        gap_graph = CorridorGraph(
            points={
                "behind_post": NavNode("behind_post", 7.65, -0.70, "east"),
                "clear_north": NavNode("clear_north", 5.00, 1.65, "east"),
            },
            edges=(NavEdge("behind_post", "clear_north"),),
            solid_polygons=(post_a, post_b, wall_south),
        )
        self.assertEqual(gap_graph.nearest_point((7.65, 1.65), env=wide_bot, margin_m=0.02).node_id, "clear_north")

    def test_station_slot_filters_active_pts_and_applies_hysteresis_radius(self):
        """Catches out-of-bounds or airborne pieces suppressing a supply slot and 1.95 m chatter dropping active pursuit."""
        pol = _policy([{"module": "collect_stock", "priority": 2.0}])
        entry = _robot_entry(pol)
        sup = StaffedSupplySpec("sup-b", "BLUE", "piece.orb", 4, (6.0, 2.0, 0.08), "zone.alpha", interval_s=1.0)
        scen = ConceptMatchScenario(
            id="st-test", title="ST", scope="test", bounds_xy=(-8.0, 8.0, -4.0, 4.0),
            robots=(entry,), stock=(), staffed_supplies=(sup,), piece_radius_m=0.08, piece_mass_kg=0.2,
            graph=CorridorGraph({"n0": NavNode("n0", 5.0, 2.0, "open")}, ()),
            scoring_targets={"BLUE": ScoringTargetSpec("BLUE", "g1", (5.0, 0.0, 1.5), (4.0, 0.0), piece_kinds=("piece.orb",))},
        )
        env = entry.spec.to_envelope()
        slot_id = "station:sup-b:slot-1"

        def _call(seeds, xyz, prev_goal=None):
            opts, coords, planned, syaws = [], {}, {}, {}
            _append_station_slot_options(
                entry, scen, (4.5, 2.0), env, {}, False, "DRIVER_OPERATED", (), None,
                seeds, xyz, set(), set(), set(), lambda _p: False, set(), set(), (), None,
                opts, coords, planned, syaws, prev_goal_id=prev_goal,
            )
            return opts

        # Out-of-bounds piece (x=8.5) and airborne piece (z=1.5) must NOT suppress the slot.
        seeds = (StockSeed("oob", "piece.orb", (8.5, 2.0, 0.08), "zone.alpha"), StockSeed("air", "piece.orb", (6.0, 2.0, 1.5), "zone.alpha"))
        self.assertEqual(len(_call(seeds, [s.at_xyz for s in seeds])), 1)

        # Piece at 1.70 m from slot: suppresses new entry (1.95 m), but keeps active pursuit (1.50 m).
        near_seed = (StockSeed("mid", "piece.orb", (6.0, 0.30, 0.08), "zone.alpha"),)
        self.assertEqual(len(_call(near_seed, [near_seed[0].at_xyz], prev_goal=None)), 0)
        self.assertEqual(len(_call(near_seed, [near_seed[0].at_xyz], prev_goal=slot_id)), 1)

        # Negative control: piece at 1.20 m suppresses even when actively pursued (< 1.50 m).
        close_seed = (StockSeed("close", "piece.orb", (6.0, 0.80, 0.08), "zone.alpha"),)
        self.assertEqual(len(_call(close_seed, [close_seed[0].at_xyz], prev_goal=slot_id)), 0)

    def test_build_tactical_observation_force_graph_route_bypasses_direct_shortcut(self):
        """Catches stalled robots continuing to take direct same-region shortcuts into an obstacle pocket."""
        pol = _policy([{"module": "collect_stock", "priority": 2.0}])
        entry = _robot_entry(pol)
        seeds = (StockSeed("p1", "piece.orb", (4.0, 0.0, 0.08), "zone.alpha"),)
        graph = CorridorGraph(
            points={
                "a": NavNode("a", 0.0, 0.0, "open"),
                "b": NavNode("b", 2.0, 2.0, "open"),
                "c": NavNode("c", 4.0, 0.0, "open"),
            },
            edges=(NavEdge("a", "b"), NavEdge("b", "c")),
        )
        scen = ConceptMatchScenario(
            id="fg", title="FG", scope="test", robots=(entry,), stock=seeds,
            piece_radius_m=0.08, piece_mass_kg=0.2, graph=graph,
            scoring_targets={"BLUE": ScoringTargetSpec("BLUE", "g1", (6.0, 0.0, 1.5), (5.0, 0.0), piece_kinds=("piece.orb",))},
        )
        env = entry.spec.to_envelope()

        def _plan(force_graph):
            _, _, planned, _, _ = build_tactical_observation(
                entry, scen, t=1.0, auto_end=15.0, match_end=150.0, phase_ctrl="DRIVER_OPERATED",
                enabled=True, pos=(0.0, 0.0), vel=(0.0, 0.0), yaw=0.0, odo=0.0, env=env,
                held_ids=(), latched=False, stock_xyz=[seeds[0].at_xyz], all_held_idx=set(), in_flight_idx=set(),
                claimed=set(), agents_now={"r1": AgentState("r1", 0.0, 0.0, 0.0, 0.0, 0.45)},
                held_counts={"r1": 0}, active_actions={"r1": "stop"}, pin_timers={},
                scores={"BLUE": 0.0, "RED": 0.0}, alliance_signals={},
                window_fn=lambda _a, _t: (True, 0.0, 60.0), force_graph_route=force_graph,
            )
            return planned["p1"].waypoints

        # Control: without force_graph_route, same-region shortcut goes straight to (4.0, 0.0).
        self.assertEqual(_plan(False), ((4.0, 0.0),))
        # With force_graph_route=True, route detours via graph node b=(2.0, 2.0).
        self.assertIn((2.0, 2.0), _plan(True))

    def test_pick_stock_reversal_hysteresis_and_enroute_area_cooldown(self):
        """Catches cross-field target thrashing on opposite directions and stuck en-route robots retrying the same area."""
        lim = AreaPolicy(2.0, 25.0, None)
        pol = _policy([{"module": "collect_stock", "priority": 2.0}])
        prev_it = StockOption("prev", "zone.alpha", Route("reachable", 3.0, 1.0), False, xy_m=(3.0, 0.0))
        opp_mid = StockOption("opp_mid", "zone.alpha", Route("reachable", 1.8, 0.6), False, xy_m=(-1.8, 0.0))
        opp_close = StockOption("opp_close", "zone.alpha", Route("reachable", 1.1, 0.4), False, xy_m=(-1.1, 0.0))
        same_dir = StockOption("same_dir", "zone.alpha", Route("reachable", 1.8, 0.6), False, xy_m=(1.8, 0.0))

        # Opposite direction (cos=-1.0, sep=4.8 m > 2.0 m), delta=1.2 m < 1.65 m -> stick to prev.
        self.assertEqual(pick_stock(pol, [(prev_it, lim), (opp_mid, lim)], prev_pursuit_id="prev", pose_xy=(0.0, 0.0)).target_id, "prev")
        # Negative control: same direction (cos=+1.0), delta=1.2 m > 0.65 m -> switch to same_dir.
        self.assertEqual(pick_stock(pol, [(prev_it, lim), (same_dir, lim)], prev_pursuit_id="prev", pose_xy=(0.0, 0.0)).target_id, "same_dir")
        # Negative control: opposite direction but delta=1.9 m > 1.65 m -> switch to opp_close.
        self.assertEqual(pick_stock(pol, [(prev_it, lim), (opp_close, lim)], prev_pursuit_id="prev", pose_xy=(0.0, 0.0)).target_id, "opp_close")

        # En-route stall with stall_count >= 1 cools area:zone.alpha.
        obs_far = WorldObservation(
            10.0, 0.0, "DRIVER_OPERATED", True, True, 80.0, (), 4, False,
            (StockOption("f1", "zone.alpha", Route("reachable", 4.0, 1.2), False, xy_m=(4.0, 0.0)),),
            pose_xy=(0.0, 0.0),
        )
        st_enroute = RoleState(
            active_module="collect_stock", pursuit_id="f1", pursuit_area="zone.alpha",
            goal_anchor_id="f1", goal_anchor_xy=(0.0, 0.0), goal_anchor_s=7.0,
            goal_start_xy=(0.0, 0.0), goal_started_s=7.0, stall_count=1,
        )
        nxt = apply_stall_watchdog(pol, st_enroute, obs_far)
        self.assertTrue(any(k == "area:zone.alpha" and u >= 12.5 for k, u in nxt.cooldowns))

        # Negative controls: stall_count == 0 OR close target (<= 0.95 m) must NOT cool area:zone.alpha.
        st_first = replace(st_enroute, stall_count=0)
        self.assertFalse(any(k == "area:zone.alpha" for k, _ in apply_stall_watchdog(pol, st_first, obs_far).cooldowns))
        obs_near = WorldObservation(
            10.0, 0.0, "DRIVER_OPERATED", True, True, 80.0, (), 4, False,
            (StockOption("f1", "zone.alpha", Route("reachable", 0.5, 0.2), False, xy_m=(0.5, 0.0)),),
            pose_xy=(0.0, 0.0),
        )
        self.assertFalse(any(k == "area:zone.alpha" for k, _ in apply_stall_watchdog(pol, st_enroute, obs_near).cooldowns))

    def test_solo_audit_bulk_sweep_and_closed_only_bank_estimates(self):
        """Catches conservative sparse-pool penalties on dense piles and open-window penalties on closed-only banks."""
        def _scen(*, stock_n: int, cap: int, behaviors, banking=()):
            pol = _policy(behaviors)
            entry = _robot_entry(pol, capacity=cap, intake_s=0.18)
            stock = tuple(StockSeed(f"p{i}", "piece.orb", (0.0, -0.5 + 0.03 * (i % 35), 0.075), "zone.alpha") for i in range(stock_n))
            graph = CorridorGraph({"a": NavNode("a", 5.0, 0.0, "open"), "b": NavNode("b", 0.0, 0.0, "open")}, (NavEdge("a", "b"),))
            return ConceptMatchScenario(
                id="sa", title="SA", scope="solo", bounds_xy=(-8.0, 8.0, -4.0, 4.0), graph=graph,
                robots=(entry,), stock=stock, piece_radius_m=0.075, piece_mass_kg=0.2,
                scoring_targets={"BLUE": ScoringTargetSpec("BLUE", "g1", (6.0, 0.0, 1.5), (5.0, 0.0), after_score="return")},
                banking_targets=({"BLUE": tuple(banking)} if banking else {}),
            )

        beh_bulk = [{"module": "score_target", "priority": 3.0, "params": {"min_batch": 10}}, {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 28}}]
        est_bulk = estimate_expected_solo_score(_scen(stock_n=40, cap=30, behaviors=beh_bulk), "B1", seconds=160.0)
        est_sparse = estimate_expected_solo_score(_scen(stock_n=25, cap=30, behaviors=beh_bulk), "B1", seconds=160.0)
        self.assertGreater(est_bulk["expectedTotalPts"], est_sparse["expectedTotalPts"])

        bt = BankingTargetSpec("BLUE", "route.bank", "thing.bin blue 1", "thing.gate blue 1", (1.0, 0.0, 0.0), (5.0, 1.5), (6.0, 1.5, 0.12), capacity_pieces=10)
        beh_closed = [*beh_bulk, {"module": "bank_stock", "priority": 2.5, "params": {"only_when_window_closed": True}}]
        beh_anytime = [*beh_bulk, {"module": "bank_stock", "priority": 2.5, "params": {"only_when_window_closed": False}}]
        est_closed = estimate_expected_solo_score(_scen(stock_n=40, cap=24, behaviors=beh_closed, banking=(bt,)), "B1", seconds=160.0)
        est_anytime = estimate_expected_solo_score(_scen(stock_n=40, cap=24, behaviors=beh_anytime, banking=(bt,)), "B1", seconds=160.0)
        self.assertGreater(est_closed["expectedTotalPts"], est_anytime["expectedTotalPts"])

    def test_preserve_forward_path_blocks_reprepended_anchor_ping_pong(self):
        """Catches routine replans re-prepending an earlier anchor behind the robot and causing bang-bang oscillation."""
        from frc_design_kernel.trials.corridor_nav_helpers import preserve_forward_path

        prev_path = [(7.651, 1.707), (8.19, 0.798)]
        reprepended = [(5.1, 0.0), (7.651, 1.707), (8.19, 0.798)]
        # Same goal, routine replan -> keeps forward prev_path.
        self.assertEqual(preserve_forward_path("p1", "p1", prev_path, reprepended), prev_path)
        # Negative control 1: force_replan=True accepts new_path (e.g. after escape).
        self.assertEqual(preserve_forward_path("p1", "p1", prev_path, reprepended, force_replan=True), reprepended)
        # Negative control 2: goal changed -> accepts new_path.
        self.assertEqual(preserve_forward_path("p1", "p2", prev_path, reprepended), reprepended)
        # Negative control 3: genuinely different detour (prev_path[0] absent) -> accepts new_path.
        detour = [(5.1, 3.4), (7.6, 3.4), (8.19, 0.798)]
        self.assertEqual(preserve_forward_path("p1", "p1", prev_path, detour), detour)


if __name__ == "__main__":
    unittest.main()
