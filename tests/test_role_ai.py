"""Tests for composable, capability-checked modular simulation AI."""

import unittest

from frc_design_kernel.trials.role_ai import (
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


if __name__ == "__main__":
    unittest.main()
