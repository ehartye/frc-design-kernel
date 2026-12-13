"""Season-neutral tests for solo expectation auditing (7 invariants) and non-resimulating isolation."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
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
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.cycle_isolator import isolate_solo_cycle_faults
from frc_design_kernel.trials.role_ai import load_role_policy
from frc_design_kernel.trials.solo_audit import estimate_expected_solo_score, evaluate_solo_expectation


def _policy(behaviors):
    return load_role_policy(
        {
            "format": 1,
            "behaviors": behaviors,
            "stock_selector": {"module": "nearest", "areas": {"zone.mid none 1": {"priority": 2.0, "max_route_m": 25.0}}},
        },
        native_areas=("zone.mid none 1",),
    )


def _bot_spec(*, height_m: float = 0.48, intake_s: float = 0.25, cap: int = 12, endgame: EndgamePortSpec | None = None) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="bot-a", name="Bot A", frame_x_m=0.68, frame_y_m=0.68, bumper_m=0.08,
        stowed_height_m=height_m, max_height_m=max(height_m, 1.10), max_reach_m=0.25, mass_kg=45.0,
        top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=4.5, capacity=cap, transfer_s=0.1,
        inputs=(IntakePortSpec(id="in", face="front", width_m=0.55, extension_m=0.16, heading_tol_rad=0.7, seconds_per_piece=intake_s, requires_stop=False, pieces=("piece.orb",)),),
        outputs=(OutputPortSpec(id="out", face="front", kind="ranged", seconds_per_piece=0.15, requires_stop=False, success_fraction=0.9, release_height_m=0.45, launch_speed_min_mps=5.0, launch_speed_max_mps=10.5, elev_min_rad=0.7, elev_max_rad=1.3, aim_tol_rad=0.1, pieces=("piece.orb",)),),
        endgame=endgame or EndgamePortSpec(),
    )


def _dual_lane_graph() -> CorridorGraph:
    pts = {
        "a": NavNode("a", 5.5, 0.0),
        "r1": NavNode("r1", 4.6, 1.4), "r2": NavNode("r2", 2.4, 1.4),
        "u1": NavNode("u1", 4.6, 3.0), "u2": NavNode("u2", 2.4, 3.0),
        "b": NavNode("b", 0.0, 0.0),
    }
    edges = (
        NavEdge("a", "r1"), NavEdge("r1", "r2", speed_factor=0.55, grade_deg=15.0, tag="ramp"), NavEdge("r2", "b"),
        NavEdge("a", "u1"), NavEdge("u1", "u2", max_height_m=0.56, speed_factor=1.0, grade_deg=0.0, tag="underpass"), NavEdge("u2", "b"),
    )
    return CorridorGraph(pts, edges)


def _base_scenario(*, with_climb: bool = False, staffed: tuple = (), stock_n: int = 30, after_score: str = "return", behaviors=None, banking_targets=None) -> ConceptMatchScenario:
    eg_port = EndgamePortSpec(enabled=with_climb, climb_s=2.0, reach_height_m=0.95, climb_periods=("TELEOP",), lift_height_m=0.45)
    pol = _policy(behaviors or (
        [{"module": "score_target", "priority": 3.0, "params": {"min_batch": 8}}, {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 10}}]
        + ([{"module": "endgame_climb", "priority": 4.0, "params": {"start_remaining_s": 14.0, "period": "TELEOP"}}] if with_climb else [])
    ))
    entry = RobotEntry("B1", "BLUE", 1, _bot_spec(endgame=eg_port), pol, (5.5, 0.0), 0.0)
    tgt = ScoringTargetSpec("BLUE", "thing.goal blue 1", (5.5, 0.0, 1.8), (5.5, 0.0), priority=1.0, after_score=after_score)
    stock = tuple(StockSeed(f"p{i}", "piece.orb", (0.0, -0.5 + 0.05 * (i % 20), 0.075), "zone.mid none 1") for i in range(stock_n))
    eg_tgts = {}
    if with_climb:
        eg_tgts = {
            "BLUE": (
                EndgameTargetSpec(
                    "BLUE", "thing.rung blue 1", (6.7, 0.0), (7.2, 0.0, 0.80),
                    ends_xyz=((7.2, -0.5, 0.80), (7.2, 0.5, 0.80)),
                    award_ids=("award.teleop_climb",), periods=("TELEOP",),
                    points_by_period={"TELEOP": 15.0}, required_bumper_bottom_m=0.40,
                    lift_body_bottom_m=0.42, level_rank=2,
                ),
            )
        }
    return ConceptMatchScenario(
        id="solo-test", title="Solo Test", scope="solo", bounds_xy=(-8.0, 8.0, -4.0, 4.0),
        graph=_dual_lane_graph(), robots=(entry,), stock=stock,
        scoring_targets={"BLUE": (tgt,)}, endgame_targets=eg_tgts,
        staffed_supplies=staffed, banking_targets=banking_targets or {},
        piece_radius_m=0.075, piece_mass_kg=0.2,
    )


def _passing_trace(scen: ConceptMatchScenario, *, seconds: float = 160.0) -> dict:
    est = estimate_expected_solo_score(scen, "B1", seconds=seconds)
    exp_pts = est["expectedTotalPts"]
    # 3 clean underpass crossings (a -> u1 -> u2 -> b -> u2 -> u1 -> a)
    frames = [
        {"t": 0.0, "robotPoses": {"B1": [5.5, 0.0, 0.05, 1.0, 0.0, 0.0, 0.0]}},
        {"t": 2.0, "robotPoses": {"B1": [3.5, 3.0, 0.05, 1.0, 0.0, 0.0, 0.0]}},
        {"t": 4.0, "robotPoses": {"B1": [0.0, 0.0, 0.05, 1.0, 0.0, 0.0, 0.0]}},
        {"t": 6.0, "robotPoses": {"B1": [3.5, 3.0, 0.05, 1.0, 0.0, 0.0, 0.0]}},
        {"t": 8.0, "robotPoses": {"B1": [5.5, 0.0, 0.05, 1.0, 0.0, 0.0, 0.0]}},
        {"t": 10.0, "robotPoses": {"B1": [3.5, 3.0, 0.05, 1.0, 0.0, 0.0, 0.0]}},
    ]
    ai_frames = [
        {"t": 0.0, "robots": {"B1": {"action": "drive_to_stock", "heldCount": 0}}},
        {"t": 1.0, "robots": {"B1": {"action": "collect", "heldCount": 1}}},
        {"t": 1.3, "robots": {"B1": {"action": "collect", "heldCount": 2}}},
        {"t": 1.6, "robots": {"B1": {"action": "deliver", "heldCount": 0}}},
    ]
    return {
        "durationS": seconds,
        "stepS": 0.1,
        "mannequins": [{"id": "hp-blue-1", "alliance": "BLUE", "role": "human_player", "pos": [8.6, 2.0, 0.0], "yawRad": 3.1416}],
        "frames": frames,
        "aiFrames": ai_frames,
        "summary": {
            "mode": "physics3d",
            "blueMatchPoints": exp_pts,
            "redMatchPoints": 0.0,
            "capturedCounts": {"B1": 20},
            "shotCounts": {"B1": 20},
            "placedCounts": {"B1": 0},
            "bankedCounts": {"B1": 0},
            "timeBuckets": {"B1": {"acquireS": 6.0}},
            "deliveryRoutes": {"ALLOWED": {"score": 20}, "UNRESOLVED": {}, "VIOLATION": {}},
            "climbs": {"B1": []},
            "latchedAtS": {"B1": None},
            "awardLines": {"BLUE": {"award.auto_score": 10.0, "award.teleop_score": max(0.0, exp_pts - 10.0)}},
            "matchQc": {
                "passed": True,
                "failures": [],
                "pathOscillation": {"B1": {"sharpReversals": 1, "uncommandedReversals": 0, "oscillationDetected": False}},
            },
        },
    }


class SoloAuditTests(unittest.TestCase):
    def test_passing_control_satisfies_all_seven_invariants(self):
        """Passing control: all 7 invariants pass and all schema keys are populated."""
        scen = _base_scenario()
        trace = _passing_trace(scen)
        res = evaluate_solo_expectation(
            scen, trace, "B1", seconds=160.0, run_id="run-1", study_id="study-1", context_id="ctx-1", candidate_id="cand-1",
        )
        self.assertTrue(res["allChecksPassed"], res)
        self.assertEqual(res["failureCodes"], [])
        self.assertEqual(res["runId"], "run-1")
        self.assertEqual(res["studyId"], "study-1")
        self.assertEqual(res["contextId"], "ctx-1")
        self.assertEqual(res["candidateId"], "cand-1")
        self.assertEqual(res["primaryLane"], "underpass")
        self.assertIn("underpass 100%", res["laneSummary"])
        self.assertEqual(res["sharpReversals"], 1)
        self.assertEqual(res["uncommandedReversals"], 0)
        self.assertEqual(res["mannequinAlliances"], ["BLUE"])
        self.assertGreaterEqual(res["minInwardFacingDot"], 0.8)
        self.assertEqual(res["autoPts"], 10.0)
        self.assertGreater(res["teleopPts"], 0.0)

    def test_serial_intake_fails_on_vacuum_rate_or_single_frame_jump(self):
        """Failing controls: catches acquireS/captured below 70% physical floor and multi-piece single-frame jump."""
        scen = _base_scenario()
        # Control 1: acquire rate too fast (1.0s / 20 = 0.05s < 0.70 * 0.25 = 0.175s)
        tr_rate = _passing_trace(scen)
        tr_rate["summary"]["timeBuckets"]["B1"]["acquireS"] = 1.0
        res_rate = evaluate_solo_expectation(scen, tr_rate, "B1", seconds=160.0)
        self.assertFalse(res_rate["serialIntakeOk"])
        self.assertIn("serial_intake_violation", res_rate["failureCodes"])

        # Control 2: single-frame heldCount jump of +5 after t > 0.25s
        tr_jump = _passing_trace(scen)
        tr_jump["aiFrames"].append({"t": 2.0, "robots": {"B1": {"action": "collect", "heldCount": 5}}})
        res_jump = evaluate_solo_expectation(scen, tr_jump, "B1", seconds=160.0)
        self.assertFalse(res_jump["serialIntakeOk"])

    def test_path_smoothness_fails_on_oscillation_or_loop_failure(self):
        """Failing controls: catches oscillationDetected=True and matchQc loop/oscillation failures."""
        scen = _base_scenario()
        tr_osc = _passing_trace(scen)
        tr_osc["summary"]["matchQc"]["pathOscillation"]["B1"] = {"sharpReversals": 9, "uncommandedReversals": 6, "oscillationDetected": True}
        res_osc = evaluate_solo_expectation(scen, tr_osc, "B1", seconds=160.0)
        self.assertFalse(res_osc["pathSmoothnessOk"])
        self.assertEqual(res_osc["sharpReversals"], 9)
        self.assertEqual(res_osc["uncommandedReversals"], 6)

        tr_loop = _passing_trace(scen)
        tr_loop["summary"]["matchQc"]["failures"] = [{"code": "robot_loop_without_progress", "robot": "B1"}]
        res_loop = evaluate_solo_expectation(scen, tr_loop, "B1", seconds=160.0)
        self.assertFalse(res_loop["pathSmoothnessOk"])

    def test_lane_fidelity_fails_on_ramp_preference_or_ramp_parking(self):
        """Failing controls: catches low bot taking ramp > 50% or parking >= 4.0s on ramp."""
        scen = _base_scenario()
        # Control 1: 2 ramp crossings vs 0 underpass crossings
        tr_ramp = _passing_trace(scen)
        tr_ramp["frames"] = [
            {"t": 0.0, "robotPoses": {"B1": [5.5, 0.0, 0.05]}},
            {"t": 2.0, "robotPoses": {"B1": [3.5, 1.4, 0.12]}},
            {"t": 4.0, "robotPoses": {"B1": [0.0, 0.0, 0.05]}},
            {"t": 6.0, "robotPoses": {"B1": [3.5, 1.4, 0.12]}},
        ]
        res_ramp = evaluate_solo_expectation(scen, tr_ramp, "B1", seconds=160.0)
        self.assertFalse(res_ramp["laneFidelityOk"])
        self.assertIn("ramp", res_ramp["laneSummary"])

        # Control 2: robot parks stationary on ramp for 5.0s
        tr_park = _passing_trace(scen)
        tr_park["frames"].extend([
            {"t": 20.0, "robotPoses": {"B1": [3.5, 1.4, 0.12]}},
            {"t": 22.5, "robotPoses": {"B1": [3.5, 1.4, 0.12]}},
            {"t": 25.0, "robotPoses": {"B1": [3.5, 1.4, 0.12]}},
        ])
        res_park = evaluate_solo_expectation(scen, tr_park, "B1", seconds=160.0)
        self.assertFalse(res_park["laneFidelityOk"])

        # Regression control: visiting ramp approach endpoints (4.6, 1.4) / (2.4, 1.4) while using underpass must NOT count as ramp crossings
        tr_app = _passing_trace(scen)
        tr_app["frames"].extend([
            {"t": 12.0, "robotPoses": {"B1": [4.6, 1.4, 0.05]}},
            {"t": 14.0, "robotPoses": {"B1": [2.4, 1.4, 0.05]}},
        ])
        res_app = evaluate_solo_expectation(scen, tr_app, "B1", seconds=160.0)
        self.assertTrue(res_app["laneFidelityOk"], res_app)
        self.assertIn("underpass 100%", res_app["laneSummary"])

        # Field-polygon ramp check: TraversableRamp polygon is authoritative (clearance_m=1.0 detects ramp occupancy)
        from frc_design_kernel.trials.concept_season_env import TraversableRamp
        ramp_poly = TraversableRamp("thing.ramp none 1", ((3.0, 1.0), (4.0, 1.0), (4.0, 1.8), (3.0, 1.8)), height_m=0.16)
        with patch("frc_design_kernel.trials.solo_audit.extract_traversable_ramps", return_value=(ramp_poly,)):
            res_poly_ok = evaluate_solo_expectation(scen, tr_app, "B1", seconds=160.0, field=object())
            self.assertTrue(res_poly_ok["laneFidelityOk"], res_poly_ok)
            self.assertIn("underpass 100%", res_poly_ok["laneSummary"])
            res_poly_bad = evaluate_solo_expectation(scen, tr_ramp, "B1", seconds=160.0, field=object())
            self.assertFalse(res_poly_bad["laneFidelityOk"], res_poly_bad)
            self.assertIn("ramp 100%", res_poly_bad["laneSummary"])

    def test_climb_docking_fails_on_far_latch_low_elevation_or_missing_climb(self):
        """Failing controls: catches open-carpet climb, insufficient elevated z, and missing expected climb."""
        scen = _base_scenario(with_climb=True)
        # Control 1: missing climb on full match when expectedClimbPts > 0
        tr_miss = _passing_trace(scen)
        res_miss = evaluate_solo_expectation(scen, tr_miss, "B1", seconds=160.0)
        self.assertFalse(res_miss["climbDockingOk"])

        # Control 2: credited climb while robot is 3m away from rung
        tr_far = _passing_trace(scen)
        tr_far["summary"]["climbs"]["B1"] = [{"period": "TELEOP", "targetKey": "thing.rung blue 1", "levelRank": 2, "latchedAtS": 155.0, "awardId": "award.teleop_climb"}]
        tr_far["frames"].append({"t": 155.0, "robotPoses": {"B1": [4.0, 0.0, 0.45]}})
        res_far = evaluate_solo_expectation(scen, tr_far, "B1", seconds=160.0)
        self.assertFalse(res_far["climbDockingOk"])

        # Control 3: docked at rung XY, but elevated level_rank=2 did not lift (z=0.10 < 0.55*0.40=0.22)
        tr_low = _passing_trace(scen)
        tr_low["summary"]["climbs"]["B1"] = [{"period": "TELEOP", "targetKey": "thing.rung blue 1", "levelRank": 2, "latchedAtS": 155.0, "awardId": "award.teleop_climb"}]
        tr_low["frames"].append({"t": 155.0, "robotPoses": {"B1": [6.9, 0.0, 0.10]}})
        res_low = evaluate_solo_expectation(scen, tr_low, "B1", seconds=160.0)
        self.assertFalse(res_low["climbDockingOk"])

        # Passing control: docked at rung XY and elevated z=0.35 >= 0.22
        tr_ok = _passing_trace(scen)
        tr_ok["summary"]["climbs"]["B1"] = [{"period": "TELEOP", "targetKey": "thing.rung blue 1", "levelRank": 2, "latchedAtS": 155.0, "awardId": "award.teleop_climb"}]
        tr_ok["summary"]["awardLines"]["BLUE"]["award.teleop_climb"] = 15.0
        tr_ok["frames"].append({"t": 155.0, "robotPoses": {"B1": [6.9, 0.0, 0.35]}})
        res_ok = evaluate_solo_expectation(scen, tr_ok, "B1", seconds=160.0)
        self.assertTrue(res_ok["climbDockingOk"], res_ok)
        self.assertEqual(res_ok["climbPts"], 15.0)

    def test_route_exercised_fails_on_violation_or_idle_primary_route(self):
        """Failing controls: catches deliveryRoutes VIOLATION, idle primary human route, and idle bank-only bot."""
        scen = _base_scenario()
        tr_v = _passing_trace(scen)
        tr_v["summary"]["deliveryRoutes"]["VIOLATION"] = {"illegal_drop": 1}
        self.assertFalse(evaluate_solo_expectation(scen, tr_v, "B1", seconds=160.0)["routeExercisedOk"])

        sup = StaffedSupplySpec("wall-b", "BLUE", "piece.orb", 10, (6.9, 2.5, 0.12), "zone.mid none 1", route_kind="over_wall", release_xyz=(8.5, 2.5, 1.2))
        scen_hp = _base_scenario(staffed=(sup,), stock_n=0)
        tr_idle = _passing_trace(scen_hp)
        tr_idle["summary"]["deliveryRoutes"] = {"ALLOWED": {}, "UNRESOLVED": {}, "VIOLATION": {}}
        tr_idle["summary"]["capturedCounts"]["B1"] = 0
        tr_idle["summary"]["humanShots"] = 0
        self.assertFalse(evaluate_solo_expectation(scen_hp, tr_idle, "B1", seconds=160.0)["routeExercisedOk"])

        scen_bank = _base_scenario(
            behaviors=[{"module": "bank_stock", "priority": 3.0, "params": {}}, {"module": "collect_stock", "priority": 2.0, "params": {}}],
            banking_targets={"BLUE": (object(),)},
        )
        tr_bank = _passing_trace(scen_bank)
        tr_bank["summary"]["deliveryRoutes"] = {"ALLOWED": {}, "UNRESOLVED": {}, "VIOLATION": {}}
        tr_bank["summary"]["capturedCounts"]["B1"] = 0
        tr_bank["summary"]["bankedCounts"]["B1"] = 0
        self.assertFalse(evaluate_solo_expectation(scen_bank, tr_bank, "B1", seconds=160.0)["routeExercisedOk"])

    def test_human_players_fails_on_opponent_mannequin_or_outward_yaw(self):
        """Failing control: catches inactive alliance mannequin and outward-facing yaw."""
        scen = _base_scenario()
        tr_hp = _passing_trace(scen)
        tr_hp["mannequins"] = [
            {"id": "hp-blue-1", "alliance": "BLUE", "role": "human_player", "pos": [8.6, 2.0, 0.0], "yawRad": 0.0},
            {"id": "hp-red-1", "alliance": "RED", "role": "human_player", "pos": [-8.6, -2.0, 0.0], "yawRad": 0.0},
        ]
        res = evaluate_solo_expectation(scen, tr_hp, "B1", seconds=160.0)
        self.assertFalse(res["humanPlayersOk"])
        self.assertIn("RED", res["mannequinAlliances"])
        self.assertLess(res["minInwardFacingDot"], 0.25)

    def test_expected_vs_actual_explained_fails_when_unexplained_and_passes_at_finite_ceiling(self):
        """Failing control catches unexplained score shortfall; passing edge allows finite non-recirculating ceiling."""
        scen = _base_scenario()
        tr_bad = _passing_trace(scen)
        tr_bad["summary"]["blueMatchPoints"] = 1.0
        res_bad = evaluate_solo_expectation(scen, tr_bad, "B1", seconds=160.0)
        self.assertFalse(res_bad["expectedVsActualExplainedOk"])
        self.assertIn("expected_vs_actual_unexplained", res_bad["failureCodes"])

        # Finite non-recirculating pool of 10 pieces: bot captures all 10 -> explained even if score below band
        scen_fin = _base_scenario(stock_n=10, after_score="rest")
        tr_fin = _passing_trace(scen_fin)
        tr_fin["summary"]["capturedCounts"]["B1"] = 9
        tr_fin["summary"]["shotCounts"]["B1"] = 9
        tr_fin["summary"]["blueMatchPoints"] = 2.0
        res_fin = evaluate_solo_expectation(scen_fin, tr_fin, "B1", seconds=160.0)
        self.assertTrue(res_fin["expectedVsActualExplainedOk"], res_fin)

    def test_isolate_solo_cycle_faults_attaches_audit_without_resimulating_trace(self):
        """Passing a completed Mapping trace + scenario= attaches expectedSolo and soloAudit without re-simulating."""
        scen = _base_scenario()
        trace = _passing_trace(scen)
        with patch("frc_design_kernel.trials.cycle_isolator._run_scenario_for_isolation", side_effect=AssertionError("must not re-simulate")):
            report = isolate_solo_cycle_faults(trace, "B1", seconds=160.0, scenario=scen)
        self.assertIn("expectedSolo", report)
        self.assertIn("soloAudit", report)
        self.assertTrue(report["soloAudit"]["allChecksPassed"], report["soloAudit"])

    def test_stationary_shooter_does_not_enter_deliver_outside_launch_zone(self):
        """Catches stationary non-fires_while_moving deliver deadlock when <0.42m from pose_xy but outside launch zone."""
        from game_model import plane
        from frc_design_kernel.trials.ai_targets import _select_scoring_target

        pol = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 1}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 4}},
        ])
        spec = _bot_spec()
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (4.70, 0.0), 0.0)
        # Target at (7.0, 0.0, 1.8), shoot_xy at (5.05, 0.0); launch zone requires bumpers overlapping x >= 5.20
        tgt = ScoringTargetSpec("BLUE", "thing.goal blue 1", (7.0, 0.0, 1.8), (5.05, 0.0), priority=1.0)
        graph = CorridorGraph({"a": NavNode("a", 4.5, 0.0), "b": NavNode("b", 5.5, 0.0)}, (NavEdge("a", "b", tag="flat"),))
        scen = ConceptMatchScenario(
            id="lz-test", title="LZ Test", scope="solo", bounds_xy=(-8.0, 8.0, -4.0, 4.0),
            graph=graph, robots=(entry,), stock=(), scoring_targets={"BLUE": (tgt,)},
            endgame_targets={}, piece_radius_m=0.075, piece_mass_kg=0.2,
        )
        guards = {("BLUE", "thing.goal"): (("BUMPERS", (plane.ready([[5.20, -3.0], [8.0, -3.0], [8.0, 3.0], [5.20, 3.0]]),)),)}
        env = spec.to_envelope()
        # Failing control: at x=4.70 (0.35m < 0.42m from shoot_xy=5.05), bumpers end at 5.12 < 5.20 -> must NOT be ready!
        opp_out, _, _, _, _ = _select_scoring_target(
            entry, scen, (4.70, 0.0), (0.0, 0.0), 0.0, env, {}, False, ("piece.orb",), {}, (), guards, True, 0.0,
        )
        self.assertIsNotNone(opp_out)
        self.assertFalse(opp_out.ready)
        # Passing control: at x=5.05, bumpers reach 5.47 >= 5.20 -> ready to deliver!
        opp_in, _, _, _, _ = _select_scoring_target(
            entry, scen, (5.05, 0.0), (0.0, 0.0), 0.0, env, {}, False, ("piece.orb",), {}, (), guards, True, 0.0,
        )
        self.assertIsNotNone(opp_in)
        self.assertTrue(opp_in.ready)

    def test_narrow_turret_does_not_suppress_drivetrain_aim_yaw(self):
        """Catches +-5 deg micro-turret returning None from desired_port_yaw within 0.15 rad and stalling deliver."""
        from types import SimpleNamespace
        from frc_design_kernel.trials.ai_targets import desired_port_yaw

        out_narrow = OutputPortSpec(
            id="out", face="front", kind="ranged", seconds_per_piece=0.1, requires_stop=True,
            has_turret=True, turret_min_rad=-0.087, turret_max_rad=0.087, aim_tol_rad=0.10, pieces=("piece.orb",),
        )
        out_wide = OutputPortSpec(
            id="out", face="front", kind="ranged", seconds_per_piece=0.1, requires_stop=False,
            has_turret=True, turret_min_rad=-2.5, turret_max_rad=2.5, aim_tol_rad=0.10, pieces=("piece.orb",),
        )
        pol = _policy([{"module": "score_target", "priority": 3.0, "params": {"min_batch": 1}}])
        entry = RobotEntry("B1", "BLUE", 1, _bot_spec(), pol, (5.0, 0.0), 0.14)
        tgt = ScoringTargetSpec("BLUE", "thing.goal blue 1", (7.0, 0.0, 1.8), (5.0, 0.0))
        dec = SimpleNamespace(action="deliver", target_yaw=None, goal_id="goal")
        # Failing control: narrow +-5 deg turret at 0.14 rad error MUST return desired chassis yaw 0.0
        self.assertAlmostEqual(desired_port_yaw(entry, (5.0, 0.0), 0.14, dec, {}, tgt, out_narrow), 0.0, places=3)
        # Passing control: wide +-143 deg turret at 0.14 rad error lets turret aim (returns None)
        self.assertIsNone(desired_port_yaw(entry, (5.0, 0.0), 0.14, dec, {}, tgt, out_wide))


if __name__ == "__main__":
    unittest.main()
