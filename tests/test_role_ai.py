"""Tests for composable, capability-checked modular simulation AI."""

import unittest

from frc_design_kernel.trials.role_ai import (
    BankingOpportunity,
    DefendOpportunity,
    EndgameOpportunity,
    RoleState,
    Route,
    ScoreOpportunity,
    StockOption,
    WorldObservation,
    load_role_policy,
    step_role_ai,
)


def _policy(behaviors=None, *, retrieval="area-weighted", capabilities=("drive", "intake", "output", "climber")):
    base = {
        "format": 1,
        "label": "test-bot",
        "arbiter": {"decision_interval_s": 0.25, "commitment_s": 0.5, "confirm_s": 1.0, "recovery_s": 1.0, "cooldown_s": 2.0},
        "stock_selector": {
            "module": retrieval,
            "areas": {
                "zone.alpha": {"priority": 2.0, "max_route_m": 8.0},
                "zone.beta": {"priority": 1.0, "max_route_m": 8.0},
            },
        },
        "behaviors": behaviors or [
            {"module": "endgame_climb", "priority": 5.0, "params": {"start_remaining_s": 15.0, "expected_points": 10.0, "cycle_points": 3.0}},
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 2, "when_closed": "stage"}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 3}},
        ],
    }
    return load_role_policy(base, native_areas=("zone.alpha", "zone.beta"), capabilities=capabilities)


def _stock(tid: str, area: str = "zone.alpha", dist: float = 2.0, *, claimed: bool = False, at_intake: bool = False):
    return StockOption(tid, area, Route("reachable", dist, dist / 2.0), at_intake, claimed_by_partner=claimed)


class ModularRoleAI(unittest.TestCase):
    def test_batch_collection_skips_partner_claimed_and_delivers_when_batch_met(self):
        """Catches premature single-piece delivery or double-chasing a partner's claimed piece."""
        policy = _policy()
        state = RoleState()
        score = ScoreOpportunity("goal.1", Route("reachable", 3.0, 1.5), ready=False, window_open=True,
                                 next_window_in_s=0.0, service_s=0.5)
        obs1 = WorldObservation(
            now_s=1.0, distance_m=0.0, phase="AUTO", enabled=True, safe=True, remaining_s=100.0,
            held=("p1",), capacity=4, jammed=False,
            stock=(_stock("p2", dist=1.0, claimed=True), _stock("p3", dist=2.0, claimed=False)),
            score_target=score,
        )
        state, dec1 = step_role_ai(policy, state, obs1)
        self.assertEqual(dec1.module, "collect_stock")
        self.assertEqual(dec1.action, "drive_to_stock")
        self.assertEqual(dec1.goal_id, "p3")

        obs2 = WorldObservation(
            now_s=2.0, distance_m=2.0, phase="AUTO", enabled=True, safe=True, remaining_s=99.0,
            held=("p1", "p3"), capacity=4, jammed=False,
            stock=(_stock("p4", dist=1.5),), score_target=score,
        )
        _, dec2 = step_role_ai(policy, state, obs2)
        self.assertEqual(dec2.module, "score_target")
        self.assertEqual(dec2.action, "drive_to_score")

    def test_inactive_window_stage_vs_defer_to_collect_or_ferry(self):
        """Catches firing into a closed window or failing to defer to lower-priority collect/ferry modules."""
        score = ScoreOpportunity("goal.1", Route("reachable", 0.0, 0.0), ready=True, window_open=False,
                                 next_window_in_s=6.0, service_s=0.5)
        ferry = ScoreOpportunity("zone.home", Route("reachable", 1.5, 0.8), ready=False, window_open=True,
                                 next_window_in_s=0.0, service_s=0.5)
        obs = WorldObservation(
            now_s=30.0, distance_m=10.0, phase="TELEOP", enabled=True, safe=True, remaining_s=80.0,
            held=("p1", "p2"), capacity=6, jammed=False,
            stock=(_stock("p4", dist=2.0),), score_target=score, ferry_target=ferry,
        )
        p_stage = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 2, "when_closed": "stage"}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])
        _, dec_stage = step_role_ai(p_stage, RoleState(), obs)
        self.assertEqual(dec_stage.action, "stage_for_window")

        p_ferry = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 2, "when_closed": "defer"}},
            {"module": "ferry_stock", "priority": 2.5, "params": {"min_batch": 2, "only_when_window_closed": True}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])
        _, dec_ferry = step_role_ai(p_ferry, RoleState(), obs)
        self.assertEqual(dec_ferry.module, "ferry_stock")
        self.assertEqual(dec_ferry.action, "drive_to_ferry")

    def test_swapping_stock_selector_changes_target_without_changing_collect_module(self):
        """Catches hardcoding selection inside collect_stock instead of honoring stock_selector.module."""
        obs = WorldObservation(
            now_s=1.0, distance_m=0.0, phase="AUTO", enabled=True, safe=True, remaining_s=100.0,
            held=(), capacity=4, jammed=False,
            stock=(_stock("near_low", "zone.beta", dist=1.0), _stock("far_high", "zone.alpha", dist=3.0)),
        )
        _, dec_near = step_role_ai(_policy(retrieval="nearest"), RoleState(), obs)
        _, dec_area = step_role_ai(_policy(retrieval="area-weighted"), RoleState(), obs)
        self.assertEqual(dec_near.goal_id, "near_low")
        self.assertEqual(dec_area.goal_id, "far_high")

    def test_defender_module_backs_off_before_pin_foul_limit(self):
        """Catches a defender staying in contact past the foul threshold."""
        policy = _policy([{"module": "defend_zone", "priority": 2.0, "params": {"pin_margin_frac": 0.8}}],
                         capabilities=("drive",))
        obs_ok = WorldObservation(
            now_s=40.0, distance_m=5.0, phase="TELEOP", enabled=True, safe=True, remaining_s=60.0,
            held=(), capacity=2, jammed=False, stock=(),
            defend_target=DefendOpportunity("opp.1", Route("reachable", 1.0, 0.5), True, 1.0, 5.0),
        )
        _, dec_ok = step_role_ai(policy, RoleState(), obs_ok)
        self.assertEqual(dec_ok.action, "defend_shadow")

        obs_pin = WorldObservation(
            now_s=43.5, distance_m=5.0, phase="TELEOP", enabled=True, safe=True, remaining_s=56.5,
            held=(), capacity=2, jammed=False, stock=(),
            defend_target=DefendOpportunity("opp.1", Route("reachable", 0.2, 0.1), True, 4.2, 5.0),
        )
        _, dec_back = step_role_ai(policy, RoleState(), obs_pin)
        self.assertEqual(dec_back.action, "defend_back_off")

    def test_endgame_preempts_when_worthwhile_and_capability_check_rejects_missing_climber(self):
        """Catches allowing an unsupported module at load time or skipping a worthwhile climb."""
        with self.assertRaisesRegex(ValueError, "climber"):
            _policy(capabilities=("drive", "intake", "output"))

        policy = _policy()
        eg = EndgameOpportunity("ledge.1", Route("reachable", 3.0, 2.0), ready=False, latched=False, climb_s=3.5)
        obs = WorldObservation(
            now_s=148.0, distance_m=50.0, phase="TELEOP", enabled=True, safe=True, remaining_s=12.0,
            held=(), capacity=6, jammed=False, stock=(_stock("p1"),), endgame_target=eg,
        )
        _, dec = step_role_ai(policy, RoleState(), obs)
        self.assertEqual(dec.module, "endgame_climb")
        self.assertEqual(dec.action, "drive_to_endgame")

        # Once actively climbing at the fixture, do not abort mid-climb when remaining_s < climb_s
        eg_mid = EndgameOpportunity("ledge.1", Route("reachable", 0.0, 0.0), ready=True, latched=False, climb_s=3.5)
        obs_mid = WorldObservation(
            now_s=160.5, distance_m=53.0, phase="TELEOP", enabled=True, safe=True, remaining_s=2.5,
            held=("p1",), capacity=6, jammed=False, stock=(), endgame_target=eg_mid,
        )
        _, dec_mid = step_role_ai(policy, RoleState(active_module="endgame_climb", commit_until_s=161.0), obs_mid)
        self.assertEqual(dec_mid.module, "endgame_climb")
        self.assertEqual(dec_mid.action, "climb")

    def test_conditional_when_predicates_switch_tactics_by_phase_stock_and_margin(self):
        """Catches ignoring phase, field-stock or score-margin predicates on behavior modules."""
        policy = _policy([
            {"module": "defend_zone", "priority": 5.0, "when": {"phases": ["DRIVER_OPERATED"], "max_field_stock": 15, "min_score_margin": 10.0}},
            {"module": "score_target", "priority": 4.0, "params": {"min_batch": 1}, "when": {"phases": ["AUTONOMOUS"]}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 4}},
        ], capabilities=("drive", "intake", "output"))
        score = ScoreOpportunity("goal.1", Route("reachable", 2.0, 1.0), ready=True, window_open=True, next_window_in_s=0.0, service_s=0.4)
        defend = DefendOpportunity("opp.1", Route("reachable", 1.5, 0.7), True, 0.0, 3.0)

        obs_auto = WorldObservation(
            now_s=5.0, distance_m=1.0, phase="AUTONOMOUS", enabled=True, safe=True, remaining_s=150.0,
            held=("p1",), capacity=4, jammed=False, stock=(_stock("p2"),), score_target=score, defend_target=defend,
            field_stock_count=10, score_margin=20.0,
        )
        _, dec_auto = step_role_ai(policy, RoleState(), obs_auto)
        self.assertEqual(dec_auto.module, "score_target")

        obs_tele_rich = WorldObservation(
            now_s=60.0, distance_m=10.0, phase="DRIVER_OPERATED", enabled=True, safe=True, remaining_s=90.0,
            held=("p1",), capacity=4, jammed=False, stock=(_stock("p2"),), score_target=score, defend_target=defend,
            field_stock_count=80, score_margin=20.0,
        )
        _, dec_rich = step_role_ai(policy, RoleState(), obs_tele_rich)
        self.assertEqual(dec_rich.module, "collect_stock")

        obs_tele_def = WorldObservation(
            now_s=110.0, distance_m=20.0, phase="DRIVER_OPERATED", enabled=True, safe=True, remaining_s=40.0,
            held=("p1",), capacity=4, jammed=False, stock=(_stock("p2"),), score_target=score, defend_target=defend,
            field_stock_count=10, score_margin=15.0,
        )
        _, dec_def = step_role_ai(policy, RoleState(), obs_tele_def)
        self.assertEqual(dec_def.module, "defend_zone")

    def test_cluster_hysteresis_excludes_nearby_pile_and_switches_area_on_two_stalls(self):
        """Catches flip-flopping between adjacent jammed pieces within 0.6 m and staying in a repeatedly stalled area."""
        policy = _policy([
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 3}},
        ], retrieval="nearest", capabilities=("drive", "intake", "output"))
        st = RoleState()
        # Three pieces in zone.alpha (two within 0.35m of each other, one 1.5m away) + one in zone.beta
        stock = (
            StockOption("a1", "zone.alpha", Route("reachable", 0.3, 0.1), True, xy_m=(1.0, 0.0)),
            StockOption("a2", "zone.alpha", Route("reachable", 0.5, 0.2), False, xy_m=(1.35, 0.0)),
            StockOption("a3", "zone.alpha", Route("reachable", 1.8, 0.8), False, xy_m=(2.5, 0.0)),
            StockOption("b1", "zone.beta", Route("reachable", 3.2, 1.2), False, xy_m=(-2.0, 0.0)),
        )
        obs0 = WorldObservation(0.0, 0.0, "DRIVER_OPERATED", True, True, 90.0, (), 3, False, stock, pose_xy=(1.0, 0.0))
        st, dec0 = step_role_ai(policy, st, obs0)
        self.assertEqual(dec0.goal_id, "a1")
        # 1st confirm_timeout on a1 (1.2s >= confirm_s=1.0, < watchdog 1.8s) -> excludes a2 (0.35m <= 0.6m) and picks a3
        obs1 = WorldObservation(1.2, 0.0, "DRIVER_OPERATED", True, True, 88.8, (), 3, False, stock, pose_xy=(1.0, 0.0))
        st, dec1 = step_role_ai(policy, st, obs1)
        self.assertEqual(dec1.reason, "confirm_timeout")
        obs2 = WorldObservation(1.5, 0.1, "DRIVER_OPERATED", True, True, 88.5, (), 3, False, stock, pose_xy=(1.0, 0.0))
        st, dec2 = step_role_ai(policy, st, obs2)
        self.assertEqual(dec2.goal_id, "a3", "adjacent piece a2 within 0.6 m must be excluded after confirm_timeout")

        # 2nd stall in zone.alpha (area_stalls >= 2) -> cools zone.alpha and switches to zone.beta (b1)
        stock_at_a3 = (
            StockOption("a1", "zone.alpha", Route("reachable", 1.5, 0.6), False, xy_m=(1.0, 0.0)),
            StockOption("a2", "zone.alpha", Route("reachable", 1.2, 0.5), False, xy_m=(1.35, 0.0)),
            StockOption("a3", "zone.alpha", Route("reachable", 0.2, 0.1), True, xy_m=(2.5, 0.0)),
            StockOption("b1", "zone.beta", Route("reachable", 4.5, 1.6), False, xy_m=(-2.0, 0.0)),
        )
        obs3 = WorldObservation(2.0, 1.5, "DRIVER_OPERATED", True, True, 88.0, (), 3, False, stock_at_a3, pose_xy=(2.5, 0.0))
        st, _ = step_role_ai(policy, st, obs3)
        obs4 = WorldObservation(3.2, 1.5, "DRIVER_OPERATED", True, True, 86.8, (), 3, False, stock_at_a3, pose_xy=(2.5, 0.0))
        st, dec4 = step_role_ai(policy, st, obs4)
        self.assertEqual(dec4.reason, "confirm_timeout")
        self.assertTrue(any(k == "area:zone.alpha" for k, _ in st.cooldowns))
        obs5 = WorldObservation(3.5, 1.5, "DRIVER_OPERATED", True, True, 86.5, (), 3, False, stock_at_a3, pose_xy=(2.5, 0.0))
        _, dec5 = step_role_ai(policy, st, obs5)
        self.assertEqual(dec5.goal_id, "b1", "2nd area stall must switch to zone.beta")

    def test_stratified_observation_prevents_midfield_starvation_and_checks_port_yaw(self):
        """Catches Euclidean cands[:12] starving midfield stock and yaw=0.0 pose checks ignoring obstacles."""
        from math import pi
        from frc_design_kernel.trials.ai_observation import build_tactical_observation
        from frc_design_kernel.trials.ai_targets import _find_solvable_pose
        from frc_design_kernel.trials.concept_collision import prepare_polygon_obstacles
        from frc_design_kernel.trials.concept_geometry import PolygonObstacle
        from frc_design_kernel.trials.concept_spec import (
            ConceptMatchScenario, ConceptRobotSpec, IntakePortSpec, OutputPortSpec, RobotEntry, ScoringTargetSpec, StockSeed,
        )
        from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
        from frc_design_kernel.trials.traffic import AgentState

        pol = load_role_policy({
            "format": 1, "label": "strat-test",
            "stock_selector": {"module": "area-weighted", "areas": {
                "zone.home blue 1": {"priority": 1.0, "max_route_m": 25.0},
                "zone.mid none 1": {"priority": 3.0, "max_route_m": 25.0},
            }},
            "behaviors": [{"module": "score_target", "priority": 3.0}, {"module": "collect_stock", "priority": 2.0}],
        }, native_areas=("zone.home blue 1", "zone.mid none 1"), capabilities=("drive", "intake", "output"))
        spec = ConceptRobotSpec(
            "bot", "Bot", 0.90, 0.60, 0.08, 0.55, 0.90, 0.25, 45.0, 4.5, 4.5, 5.0, 4, 0.1,
            (IntakePortSpec("in", "front", 0.5, 0.15, 0.7, 0.2),),
            (OutputPortSpec("out", "front", "ranged", 0.2, release_height_m=0.5, launch_speed_min_mps=5.0, launch_speed_max_mps=11.0, elev_min_rad=0.8, elev_max_rad=1.2),),
        )
        # 18 closer home pieces + 4 farther midfield pieces
        stock = tuple(
            [StockSeed(f"h-{i}", "piece.orb", (4.5, -1.5 + 0.15 * i, 0.08), "zone.home blue 1") for i in range(18)]
            + [StockSeed(f"m-{i}", "piece.orb", (0.0, -0.5 + 0.3 * i, 0.08), "zone.mid none 1") for i in range(4)]
        )
        wall = PolygonObstacle("thing.mid-wall none 1", ((2.8, -0.5), (3.1, -0.5), (3.1, 0.5), (2.8, 0.5)), 0.0, 2.2)
        graph = CorridorGraph(
            {"home": NavNode("home", 5.5, 0.0, "blue"), "mid": NavNode("mid", 0.0, 0.0, "mid"), "bypass": NavNode("bypass", 2.9, 1.5, "mid")},
            (NavEdge("home", "bypass"), NavEdge("bypass", "mid")),
            solid_polygons=(wall,),
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (5.5, 0.0), pi)
        tgt = ScoringTargetSpec("BLUE", "thing.goal blue 1", (2.0, 0.0, 1.83), (3.9, 0.0), shoot_poses_xy=((3.9, 0.0), (4.8, 1.8)))
        scen = ConceptMatchScenario("strat", "strat", "test", (entry,), stock, 0.075, 0.22, graph, {"BLUE": tgt}, bounds_xy=(-8.0, 8.0, -4.0, 4.0))
        obs, _, _, _, _ = build_tactical_observation(
            entry, scen, t=1.0, auto_end=15.0, match_end=150.0, phase_ctrl="DRIVER_OPERATED", enabled=True,
            pos=(5.5, 0.0), vel=(0.0, 0.0), yaw=pi, odo=0.0, env=spec.to_envelope(), held_ids=(), latched=False,
            stock_xyz=[s.at_xyz for s in stock], all_held_idx=set(), in_flight_idx=set(), claimed=set(),
            agents_now={"B1": AgentState("B1", 5.5, 0.0)}, held_counts={"B1": 0}, active_actions={"B1": "stop"},
            pin_timers={}, scores={"BLUE": 0.0, "RED": 0.0}, alliance_signals={}, window_fn=lambda _a, _t: (True, 0.0),
            prepared_obs=prepare_polygon_obstacles((wall,)),
        )
        mid_opts = [o for o in obs.stock if o.area_id == "zone.mid none 1"]
        self.assertGreater(len(mid_opts), 0, "midfield stock must not be starved behind 18 closer home pieces")

        # Pose (3.9, 0.0) shoots straight through wall (2.8..3.1, -0.5..0.5) -> must reject and choose clear (4.8, 1.8)
        pose_xy, ok_pose, _, _, _ = _find_solvable_pose(
            entry, scen, (5.5, 0.0), spec.to_envelope(), {}, False, tgt, spec.output, (), {},
            prepared_obs=prepare_polygon_obstacles((wall,)),
        )
        self.assertTrue(ok_pose)
        self.assertAlmostEqual(pose_xy[1], 1.8, places=1)

    def test_endgame_auto_period_climb_and_unlatch_in_teleop(self):
        """Catches missing AUTO-period climbing, premature TELEOP re-climb, or missing unlatch after AUTO."""
        policy = _policy([
            {"module": "endgame_climb", "priority": 6.0, "params": {"period": "AUTO", "start_remaining_s": 5.0, "expected_points": 15.0}},
            {"module": "endgame_climb", "priority": 5.0, "params": {"period": "TELEOP", "start_remaining_s": 12.0, "expected_points": 30.0}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 3}},
        ])
        eg_auto = EndgameOpportunity(
            "bar.low", Route("reachable", 0.1, 0.05), ready=True, latched=False, climb_s=1.8,
            periods=("AUTO", "TELEOP"), points=15.0, unlatch_after_auto=True,
        )
        obs_auto = WorldObservation(
            now_s=16.0, distance_m=5.0, phase="AUTONOMOUS", enabled=True, safe=True, remaining_s=147.0,
            held=(), capacity=4, jammed=False, stock=(_stock("p1"),), endgame_target=eg_auto, auto_remaining_s=4.0,
        )
        st, dec_auto = step_role_ai(policy, RoleState(), obs_auto)
        self.assertEqual(dec_auto.action, "climb")

        # Once TELEOP begins while latched from AUTO, must emit unlatch and clear active_module
        eg_latched = EndgameOpportunity(
            "bar.low", Route("reachable", 0.0, 0.0), ready=True, latched=True, climb_s=1.8,
            periods=("AUTO", "TELEOP"), points=15.0, unlatch_after_auto=True, latched_period="AUTO",
        )
        obs_unlatch = WorldObservation(
            now_s=23.1, distance_m=5.0, phase="DRIVER_OPERATED", enabled=True, safe=True, remaining_s=139.9,
            held=(), capacity=4, jammed=False, stock=(_stock("p1"),), endgame_target=eg_latched, latched_period="AUTO",
        )
        st, dec_unlatch = step_role_ai(policy, st, obs_unlatch)
        self.assertEqual(dec_unlatch.action, "unlatch")
        self.assertIsNone(st.active_module)

        # Control: if unlatch_after_auto=False, stays latched ("stop") instead of unlatching
        eg_stay = EndgameOpportunity(
            "bar.low", Route("reachable", 0.0, 0.0), ready=True, latched=True, climb_s=1.8,
            periods=("AUTO", "TELEOP"), points=15.0, unlatch_after_auto=False, latched_period="AUTO",
        )
        _, dec_stay = step_role_ai(policy, RoleState(), WorldObservation(
            now_s=23.1, distance_m=5.0, phase="DRIVER_OPERATED", enabled=True, safe=True, remaining_s=139.9,
            held=(), capacity=4, jammed=False, stock=(), endgame_target=eg_stay, latched_period="AUTO",
        ))
        self.assertEqual(dec_stay.action, "stop")

    def test_bank_stock_activates_on_closed_window_and_respects_capacity(self):
        """Catches bank_stock firing when scoring window is open or when off-field buffer is full."""
        policy = _policy([
            {"module": "score_target", "priority": 4.0, "params": {"min_batch": 1, "when_closed": "defer"}},
            {"module": "bank_stock", "priority": 3.0, "params": {"min_batch": 1, "only_when_window_closed": True}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 3}},
        ])
        closed_score = ScoreOpportunity("goal.1", Route("reachable", 2.0, 1.0), ready=False, window_open=False, next_window_in_s=12.0, service_s=0.4)
        bank_ok = BankingOpportunity("bank:route.1", Route("reachable", 1.0, 0.5), ready=True, stored_count=2, capacity=5, service_s=0.3, route_id="route.1")
        obs_closed = WorldObservation(
            now_s=40.0, distance_m=10.0, phase="DRIVER_OPERATED", enabled=True, safe=True, remaining_s=80.0,
            held=("p1",), capacity=4, jammed=False, stock=(), score_target=closed_score, banking_target=bank_ok,
        )
        _, dec_bank = step_role_ai(policy, RoleState(), obs_closed)
        self.assertEqual(dec_bank.module, "bank_stock")
        self.assertEqual(dec_bank.action, "bank_release")

        # Control: full buffer stops bank_stock from routing/releasing
        bank_full = BankingOpportunity("bank:route.1", Route("reachable", 1.0, 0.5), ready=True, stored_count=5, capacity=5, service_s=0.3, route_id="route.1")
        _, dec_full = step_role_ai(policy, RoleState(), WorldObservation(
            now_s=40.0, distance_m=10.0, phase="DRIVER_OPERATED", enabled=True, safe=True, remaining_s=80.0,
            held=("p1",), capacity=4, jammed=False, stock=(_stock("p2"),), score_target=closed_score, banking_target=bank_full,
        ))
        self.assertNotEqual(dec_full.module, "bank_stock")


if __name__ == "__main__":
    unittest.main()
