"""Season-neutral tests for solo-cycle stage decomposition and fault isolation."""

from __future__ import annotations

import unittest

from frc_design_kernel.trials.cycle_isolator import STAGES, isolate_solo_cycle_faults


def _base_trace(*, duration_s: float = 166.0, tb_overrides: dict | None = None, summary_overrides: dict | None = None, ai_frames: list | None = None, frames: list | None = None) -> dict:
    tb = {
        "travelEmptyS": 18.0, "acquireS": 12.0, "travelLoadedS": 16.0, "windowWaitS": 1.5,
        "deliverS": 14.0, "defendS": 0.0, "endgameS": 4.0, "idleOrDisabledS": 1.0,
        "trafficEscapes": 0, "confirmTimeouts": 0, "doubleCommits": 0, "hesitations": 0,
        "pinResets": 0, "corridorBlocks": 0, "noSolutions": 0, "launchZoneRefusals": 0,
        "obstacleOverlapFrames": 0, "robotOverlapFrames": 0, "ceilingEscapes": 0, "routeLimitBlocks": 0,
    }
    if tb_overrides:
        tb.update(tb_overrides)
    summary = {
        "mode": "physics3d",
        "blueMatchPoints": 120.0,
        "redMatchPoints": 0.0,
        "capturedCounts": {"B1": 24},
        "shotCounts": {"B1": 24},
        "placedCounts": {"B1": 0},
        "openingPassages": {"B1": 22},
        "missedShots": {"B1": {"total": 2, "accuracyRollMiss": 2, "rimOrWallCollision": 0}},
        "peakPitchDeg": {"B1": 14.0},
        "sustainedPitchSec": {"B1": 0.0},
        "latchedAtS": {"B1": 162.5},
        "refusedCorridors": {"B1": []},
        "timeBuckets": {"B1": tb},
        "matchQc": {"passed": True, "failures": []},
    }
    if summary_overrides:
        summary.update(summary_overrides)
    return {
        "durationS": duration_s,
        "stepS": 0.1,
        "stockKinds": ["piece.orb"],
        "summary": summary,
        "aiFrames": ai_frames or [],
        "frames": frames or [],
    }


class CycleIsolatorTests(unittest.TestCase):
    def test_healthy_solo_trace_passes_with_all_seven_stages_ok(self):
        """Catches false-positive fault isolation on a clean solo rehearsal trace."""
        ai_frames = [
            {"t": 1.0, "robots": {"B1": {"action": "drive_to_stock", "reason": "nearest", "heldCount": 0, "latched": False}}},
            {"t": 4.0, "robots": {"B1": {"action": "collect", "reason": "acquiring_stock", "heldCount": 0, "latched": False}}},
            {"t": 6.0, "robots": {"B1": {"action": "drive_to_score", "reason": "routing_to_score", "heldCount": 2, "latched": False}}},
            {"t": 8.0, "robots": {"B1": {"action": "deliver", "reason": "window_open_fire", "heldCount": 2, "latched": False}}},
            {"t": 160.0, "robots": {"B1": {"action": "drive_to_endgame", "reason": "endgame_approach", "heldCount": 0, "latched": False}}},
            {"t": 162.5, "robots": {"B1": {"action": "climb", "reason": "endgame_latched", "heldCount": 0, "latched": True}}},
        ]
        res = isolate_solo_cycle_faults(_base_trace(ai_frames=ai_frames), "B1")
        self.assertTrue(res["passed"], res)
        self.assertEqual([s["stage"] for s in res["stages"]], list(STAGES))
        self.assertEqual(res["failureCodes"], [])
        self.assertTrue(all(s["status"] == "ok" for s in res["stages"]))

    def test_isolates_all_nine_solo_cycle_fault_codes(self):
        """Catches missing isolation of any of the 9 solo-cycle physical or AI failure modes."""
        # 1. no_reachable_stock
        r1 = isolate_solo_cycle_faults(_base_trace(
            tb_overrides={"routeLimitBlocks": 4, "travelEmptyS": 0.0},
            summary_overrides={"capturedCounts": {"B1": 0}, "shotCounts": {"B1": 0}, "openingPassages": {"B1": 0}},
        ))
        self.assertFalse(r1["passed"])
        self.assertIn("no_reachable_stock", r1["failureCodes"])

        # 2. pickup_oscillation (via spatial loop in frames + aiFrames)
        loop_ai = [{"t": round(k * 0.5, 2), "robots": {"B1": {"action": "drive_to_stock", "reason": "nearest", "heldCount": 0, "latched": False}}} for k in range(24)]
        loop_fr = [{"t": round(k * 0.5, 2), "robotPoses": {"B1": [1.0 + (0.45 if k % 2 else -0.45), 0.0, 0.05]}} for k in range(24)]
        r2 = isolate_solo_cycle_faults(_base_trace(ai_frames=loop_ai, frames=loop_fr))
        self.assertIn("pickup_oscillation", r2["failureCodes"])

        # 3. corridor_height_blocked
        r3 = isolate_solo_cycle_faults(_base_trace(
            tb_overrides={"ceilingEscapes": 2},
            summary_overrides={"refusedCorridors": {"B1": [{"kind": "edge", "id": "a->b", "reason": "height_blocked"}]}},
        ))
        self.assertIn("corridor_height_blocked", r3["failureCodes"])

        # 4. ramp_pitch_snag
        r4 = isolate_solo_cycle_faults(_base_trace(
            summary_overrides={"peakPitchDeg": {"B1": 46.5}},
        ))
        self.assertIn("ramp_pitch_snag", r4["failureCodes"])

        # 5. window_stall_no_fallback
        r5 = isolate_solo_cycle_faults(_base_trace(
            tb_overrides={"windowWaitS": 7.2},
            summary_overrides={"matchQc": {"passed": False, "failures": [{"code": "robot_loop_without_progress", "robot": "B1", "detail": "B1 stalled (stage_for_window)"}]}},
        ))
        self.assertIn("window_stall_no_fallback", r5["failureCodes"])

        # 6 & 7. shot_occluded_by_obstacle & shot_clipped_rim_or_side
        r6 = isolate_solo_cycle_faults(_base_trace(
            summary_overrides={
                "shotCounts": {"B1": 30}, "openingPassages": {"B1": 12},
                "missedShots": {"B1": {"total": 18, "accuracyRollMiss": 3, "rimOrWallCollision": 15}},
            },
        ))
        self.assertIn("shot_occluded_by_obstacle", r6["failureCodes"])
        self.assertIn("shot_clipped_rim_or_side", r6["failureCodes"])

        # 8. pose_yaw_unsolvable
        r8 = isolate_solo_cycle_faults(_base_trace(
            tb_overrides={"noSolutions": 5, "deliverS": 6.0},
            summary_overrides={"shotCounts": {"B1": 0}, "openingPassages": {"B1": 0}},
        ))
        self.assertIn("pose_yaw_unsolvable", r8["failureCodes"])

        # 9. endgame_approach_blocked
        r9 = isolate_solo_cycle_faults(_base_trace(
            tb_overrides={"endgameS": 6.5},
            summary_overrides={"latchedAtS": {"B1": None}},
        ))
        self.assertIn("endgame_approach_blocked", r9["failureCodes"])

    def test_isolate_solo_cycle_faults_runs_kinematic_scenario_end_to_end(self):
        """Catches broken live scenario execution or field-seed overrides in isolate_solo_cycle_faults."""
        from frc_design_kernel.trials.concept_spec import (
            ConceptMatchScenario, ConceptRobotSpec, IntakePortSpec, OutputPortSpec, RobotEntry, ScoringTargetSpec, StockSeed,
        )
        from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
        from frc_design_kernel.trials.role_ai import load_role_policy
        from game_model.field import Piece, Thing
        import tests.game_model.referee_yard as yard

        season = yard.season()
        field = yard.geometry()
        piece_id = season.of_type(Piece)[0].id
        pol = load_role_policy({
            "format": 1,
            "behaviors": [{"module": "score_target", "priority": 3.0}, {"module": "collect_stock", "priority": 2.0}],
            "stock_selector": {"module": "nearest", "areas": {"zone.yard blue 1": {"priority": 2.0, "max_route_m": 20.0}}},
        }, native_areas=("zone.yard blue 1",), capabilities=("drive", "intake", "output"))
        spec = ConceptRobotSpec(
            "bot", "Bot", 0.65, 0.65, 0.08, 0.50, 0.85, 0.25, 45.0, 4.2, 4.5, 5.0, 2, 0.05,
            (IntakePortSpec("in", "front", 0.5, 0.15, 0.7, 0.15),),
            (OutputPortSpec("out", "front", "ranged", 0.15, release_height_m=0.45, launch_speed_min_mps=3.5, launch_speed_max_mps=12.0, elev_min_rad=0.3, elev_max_rad=1.2),),
        )
        graph = CorridorGraph(
            {"w": NavNode("w", -2.5, 0.0, "field"), "c": NavNode("c", 0.0, 0.0, "field"), "e": NavNode("e", 2.5, 0.0, "field")},
            (NavEdge("w", "c"), NavEdge("c", "e")),
        )
        stock = tuple(StockSeed(f"p{i}", piece_id, (2.2 + 0.3 * i, 0.0, 0.10), "zone.yard blue 1") for i in range(3))
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (-2.5, 0.0), 0.0)
        scen = ConceptMatchScenario(
            "iso-yard", "Iso Yard", "test", (entry,), stock, 0.10, 0.20, graph,
            {"BLUE": ScoringTargetSpec("BLUE", "thing.goal-mouth blue 1", (4.5, 0.0, 1.5), (2.7, 0.0))},
            use_field_obstacles=False,
        )
        res = isolate_solo_cycle_faults(scen, "B1", mode="kinematic", seconds=12.0, seed=3, season=season, field=field)
        self.assertEqual(res["mode"], "kinematic")
        self.assertEqual(len(res["stages"]), 7)
        # Control: missing season raises ValueError clearly
        with self.assertRaises(ValueError):
            isolate_solo_cycle_faults(scen, "B1", mode="kinematic", seconds=5.0)

    def test_exhausted_field_stop_is_not_flagged_as_no_reachable_stock(self):
        """Catches false-positive no_reachable_stock when all field/supply pieces have been collected."""
        boundary = [[-8.0, -4.0], [8.0, -4.0], [8.0, 4.0], [-8.0, 4.0]]
        stop_ai = [
            {"t": round(159.5 + 0.5 * k, 2), "robots": {"B1": {"action": "stop", "reason": "no_eligible_behavior", "heldCount": 0, "latched": False}}}
            for k in range(8)
        ]
        # Exhausted field: all pieces are parked off-field (z = -5.0)
        exhausted_frames = [
            {"t": round(159.5 + 0.5 * k, 2), "robotPoses": {"B1": [0.0, 0.0, 0.05]}, "centersM": [[0.0, 0.0, -5.0], [0.0, 0.0, -5.0]]}
            for k in range(8)
        ]
        tr_ok = _base_trace(ai_frames=stop_ai, frames=exhausted_frames)
        tr_ok["fieldBoundary"] = boundary
        res_ok = isolate_solo_cycle_faults(tr_ok, "B1")
        self.assertTrue(res_ok["passed"], res_ok)
        self.assertNotIn("no_reachable_stock", res_ok["failureCodes"])

        # Failing control: uncollected floor pieces ARE present mid-match during stop -> must flag
        mid_stop_ai = [
            {"t": round(50.0 + 0.5 * k, 2), "robots": {"B1": {"action": "stop", "reason": "no_eligible_behavior", "heldCount": 0, "latched": False}}}
            for k in range(8)
        ]
        uncollected_frames = [
            {"t": round(50.0 + 0.5 * k, 2), "robotPoses": {"B1": [0.0, 0.0, 0.05]}, "centersM": [[2.5, 1.0, 0.08], [0.0, 0.0, -5.0]]}
            for k in range(8)
        ]
        tr_bad = _base_trace(ai_frames=mid_stop_ai, frames=uncollected_frames)
        tr_bad["fieldBoundary"] = boundary
        res_bad = isolate_solo_cycle_faults(tr_bad, "B1")
        self.assertFalse(res_bad["passed"])
        self.assertIn("no_reachable_stock", res_bad["failureCodes"])

    def test_endgame_climb_tilt_not_attributed_to_transit_ramp_pitch(self):
        """Catches endgame climb/latch tilt being misattributed to transit_back ramp_pitch_snag."""
        from math import cos, radians, sin

        q_flat = (1.0, 0.0, 0.0, 0.0)
        q_tilt = (cos(radians(22.5)), 0.0, sin(radians(22.5)), 0.0)  # 45 deg pitch -> r22 = cos(45 deg)
        # Note: _pose_tilt_deg uses qx, qy -> put tilt in qy (pitch around Y)
        ai_frames = [
            {"t": 20.0, "robots": {"B1": {"action": "drive_to_score", "reason": "routing", "heldCount": 2, "latched": False}}},
            {"t": 22.0, "robots": {"B1": {"action": "deliver", "reason": "window_open_fire", "heldCount": 2, "latched": False}}},
            {"t": 156.0, "robots": {"B1": {"action": "climb", "reason": "endgame_climb", "heldCount": 0, "latched": False}}},
            {"t": 158.0, "robots": {"B1": {"action": "stop", "reason": "endgame_latched", "heldCount": 0, "latched": True}}},
        ]
        frames_eg = [
            {"t": 20.0, "robotPoses": {"B1": [1.0, 0.0, 0.05, *q_flat]}},
            {"t": 22.0, "robotPoses": {"B1": [2.0, 0.0, 0.05, *q_flat]}},
            {"t": 156.0, "robotPoses": {"B1": [3.0, 0.0, 0.15, *q_tilt]}},
            {"t": 158.0, "robotPoses": {"B1": [3.0, 0.0, 0.25, *q_tilt]}},
        ]
        res_eg = isolate_solo_cycle_faults(_base_trace(
            ai_frames=ai_frames, frames=frames_eg,
            summary_overrides={"peakPitchDeg": {"B1": 45.0}, "sustainedPitchSec": {"B1": 2.0}},
        ), "B1")
        self.assertNotIn("ramp_pitch_snag", res_eg["failureCodes"])
        self.assertIn("endgame_climb_instability", res_eg["failureCodes"])
        by_st = {s["stage"]: s for s in res_eg["stages"]}
        self.assertEqual(by_st["transit_back"]["status"], "ok")
        self.assertEqual(by_st["endgame"]["status"], "failed")

        # Failing control: 45 deg pitch during transit_back (drive_to_score) MUST isolate ramp_pitch_snag on transit_back
        frames_tr = [
            {"t": 20.0, "robotPoses": {"B1": [1.0, 0.0, 0.12, *q_tilt]}},
            {"t": 22.0, "robotPoses": {"B1": [2.0, 0.0, 0.05, *q_flat]}},
            {"t": 156.0, "robotPoses": {"B1": [3.0, 0.0, 0.15, *q_flat]}},
            {"t": 158.0, "robotPoses": {"B1": [3.0, 0.0, 0.25, *q_flat]}},
        ]
        res_tr = isolate_solo_cycle_faults(_base_trace(
            ai_frames=ai_frames, frames=frames_tr,
            summary_overrides={"peakPitchDeg": {"B1": 45.0}},
        ), "B1")
        self.assertIn("ramp_pitch_snag", res_tr["failureCodes"])
        self.assertNotIn("endgame_climb_instability", res_tr["failureCodes"])

    def test_end_of_match_score_clock_tail_not_flagged_as_no_reachable_stock(self):
        """Catches false-positive no_reachable_stock during final score_clock tail when stock was captured earlier."""
        boundary = [[-8.0, -4.0], [8.0, -4.0], [8.0, 4.0], [-8.0, 4.0]]
        tail_ai = [
            {"t": round(159.5 + 0.5 * k, 2), "robots": {"B1": {"action": "stop", "reason": "no_eligible_behavior", "heldCount": 0, "latched": False}}}
            for k in range(8)
        ]
        frames_with_stock = [
            {"t": round(159.5 + 0.5 * k, 2), "robotPoses": {"B1": [0.0, 0.0, 0.05]}, "centersM": [[5.5, 1.0, 0.08]]}
            for k in range(8)
        ]
        tr_tail = _base_trace(duration_s=166.0, ai_frames=tail_ai, frames=frames_with_stock)
        tr_tail["fieldBoundary"] = boundary
        res_tail = isolate_solo_cycle_faults(tr_tail, "B1")
        self.assertTrue(res_tail["passed"], res_tail)
        self.assertNotIn("no_reachable_stock", res_tail["failureCodes"])

        # Failing control 1: same stop mid-match (t=40..43.5s) while stock exists -> MUST flag no_reachable_stock
        mid_ai = [
            {"t": round(40.0 + 0.5 * k, 2), "robots": {"B1": {"action": "stop", "reason": "no_eligible_behavior", "heldCount": 0, "latched": False}}}
            for k in range(8)
        ]
        mid_frames = [
            {"t": round(40.0 + 0.5 * k, 2), "robotPoses": {"B1": [0.0, 0.0, 0.05]}, "centersM": [[5.5, 1.0, 0.08]]}
            for k in range(8)
        ]
        tr_mid = _base_trace(duration_s=166.0, ai_frames=mid_ai, frames=mid_frames)
        tr_mid["fieldBoundary"] = boundary
        res_mid = isolate_solo_cycle_faults(tr_mid, "B1")
        self.assertIn("no_reachable_stock", res_mid["failureCodes"])

        # Failing control 2: zero captures across the match -> MUST flag no_reachable_stock even in tail
        tr_zero = _base_trace(
            duration_s=166.0, ai_frames=tail_ai, frames=frames_with_stock,
            summary_overrides={"capturedCounts": {"B1": 0}, "shotCounts": {"B1": 0}, "openingPassages": {"B1": 0}},
        )
        tr_zero["fieldBoundary"] = boundary
        res_zero = isolate_solo_cycle_faults(tr_zero, "B1")
        self.assertIn("no_reachable_stock", res_zero["failureCodes"])

    def test_mujoco_3d_climber_extends_reach_before_snap_and_latches_upright(self):
        """Catches step_climber snapping before reach extension and yanking chassis into a 47 deg pitch flip."""
        import importlib.util
        if importlib.util.find_spec("mujoco") is None:
            self.skipTest("mujoco extra not installed")
        from frc_design_kernel.trials.concept_mujoco import run_mujoco_concept_match
        from frc_design_kernel.trials.concept_spec import (
            ConceptMatchScenario, ConceptRobotSpec, EndgamePortSpec, EndgameTargetSpec,
            IntakePortSpec, OutputPortSpec, RobotEntry, ScoringTargetSpec,
        )
        from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
        from frc_design_kernel.trials.role_ai import load_role_policy
        import tests.game_model.referee_yard as yard

        season = yard.season()
        field = yard.geometry()
        pol = load_role_policy({
            "format": 1,
            "behaviors": [{"module": "endgame_climb", "priority": 5.0, "params": {"start_remaining_s": 100.0, "expected_points": 50.0}}],
            "stock_selector": {"module": "nearest", "areas": {"zone.yard blue 1": {"priority": 1.0, "max_route_m": 20.0}}},
        }, native_areas=("zone.yard blue 1",), capabilities=("drive", "intake", "output", "climber"))
        spec = ConceptRobotSpec(
            "climber", "Climber", 0.70, 0.70, 0.08, 0.52, 1.10, 0.25, 48.0, 4.2, 4.5, 5.0, 1, 0.1,
            (IntakePortSpec("in", "front", 0.5, 0.15, 0.7, 0.2),),
            (OutputPortSpec("out", "front", "ranged", 0.2, release_height_m=0.5, launch_speed_min_mps=4.0, launch_speed_max_mps=10.0, elev_min_rad=0.4, elev_max_rad=1.2),),
            endgame=EndgamePortSpec(enabled=True, target_key="thing.ledge blue 1", climb_s=2.2, reach_height_m=0.80),
        )
        # Robot starts 0.48 m back from rung at y=0, facing +X toward rung at x=0.48 (typical dock standoff)
        graph = CorridorGraph(
            {"a": NavNode("a", -0.5, 0.0, "blue"), "b": NavNode("b", 0.0, 0.0, "blue")},
            (NavEdge("a", "b"),),
        )
        eg = EndgameTargetSpec(
            "BLUE", "thing.ledge blue 1", (0.0, 0.0), (0.48, 0.0, 0.72),
            ends_xyz=((0.48, -0.55, 0.72), (0.48, 0.55, 0.72)),
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (0.0, 0.0), 0.0)
        scen = ConceptMatchScenario(
            "climb-3d", "Climb 3D", "test", (entry,), (), 0.10, 0.20, graph,
            {},
            endgame_targets={"BLUE": eg}, use_field_obstacles=False,
        )
        res = run_mujoco_concept_match(season, field, scen, seconds=5.5, save_frames=True)
        self.assertIsNotNone(res["summary"]["latchedAtS"]["B1"], res["summary"])
        self.assertLess(res["summary"]["peakPitchDeg"]["B1"], 25.0, res["summary"])
        self.assertTrue(res["summary"]["matchQc"]["passed"], res["summary"]["matchQc"])
        iso = isolate_solo_cycle_faults(res, "B1")
        self.assertTrue(iso["passed"], iso)

    def test_mujoco_3d_low_bot_with_rung_and_overhead_structure_does_not_overhoist(self):
        """Catches step_climber pre-snap coasting and unchecked -0.41m hoist driving a 0.50m chassis into rung/overhead structure."""
        import importlib.util
        if importlib.util.find_spec("mujoco") is None:
            self.skipTest("mujoco extra not installed")
        from types import SimpleNamespace
        from frc_design_kernel.trials.concept_mujoco import run_mujoco_concept_match
        from frc_design_kernel.trials.concept_spec import (
            ConceptMatchScenario, ConceptRobotSpec, EndgamePortSpec, EndgameTargetSpec,
            IntakePortSpec, OutputPortSpec, RobotEntry,
        )
        from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
        from frc_design_kernel.trials.role_ai import load_role_policy
        from game_model.geometry_types import GeometryItem, GeometryKind, ItemSource, PlanPiece
        from game_model.vocab import Alliance
        import tests.game_model.referee_yard as yard

        season = yard.season()
        base_field = yard.geometry()
        # Solid low rung (z=0.665..0.707) + overhead structure (z=0.72..1.10)
        rung_item = GeometryItem(
            of="thing.ledge", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=ItemSource(),
            pieces=(PlanPiece(plan=((0.46, -0.60), (0.50, -0.60), (0.50, 0.60), (0.46, 0.60)), band=(0.665, 0.707)),),
        )
        overhead_item = GeometryItem(
            of="thing.ledge", alliance=Alliance.BLUE, copy=2, kind=GeometryKind.SHAPE, source=ItemSource(),
            pieces=(PlanPiece(plan=((0.55, -0.60), (1.10, -0.60), (1.10, 0.60), (0.55, 0.60)), band=(0.72, 1.10)),),
        )
        field = SimpleNamespace(
            boundary=base_field.boundary,
            items=(*base_field.items, rung_item, overhead_item),
        )
        pol = load_role_policy({
            "format": 1,
            "behaviors": [{"module": "endgame_climb", "priority": 5.0, "params": {"start_remaining_s": 100.0, "expected_points": 50.0}}],
            "stock_selector": {"module": "nearest", "areas": {"zone.yard blue 1": {"priority": 1.0, "max_route_m": 20.0}}},
        }, native_areas=("zone.yard blue 1",), capabilities=("drive", "intake", "output", "climber"))
        spec = ConceptRobotSpec(
            "low-climber", "Low Climber", 0.68, 0.68, 0.08, 0.50, 1.05, 0.25, 48.0, 4.5, 4.5, 5.0, 1, 0.1,
            (IntakePortSpec("in", "front", 0.5, 0.15, 0.7, 0.2),),
            (OutputPortSpec("out", "front", "ranged", 0.2, release_height_m=0.45, launch_speed_min_mps=4.0, launch_speed_max_mps=10.0, elev_min_rad=0.4, elev_max_rad=1.2),),
            endgame=EndgamePortSpec(enabled=True, target_key="thing.ledge blue 1", climb_s=2.2, reach_height_m=0.78),
        )
        # Start 1.0 m back so bot drives at full speed into dock pose before climbing
        graph = CorridorGraph(
            {"a": NavNode("a", -1.2, 0.0, "blue"), "b": NavNode("b", 0.0, 0.0, "blue")},
            (NavEdge("a", "b"),),
        )
        eg = EndgameTargetSpec(
            "BLUE", "thing.ledge blue 1", (0.0, 0.0), (0.48, 0.0, 0.686),
            ends_xyz=((0.48, -0.55, 0.686), (0.48, 0.55, 0.686)),
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (-1.0, 0.0), 0.0)
        scen = ConceptMatchScenario(
            "climb-overhoist-guard", "Climb Guard", "test", (entry,), (), 0.10, 0.20, graph,
            {}, endgame_targets={"BLUE": eg}, use_field_obstacles=True,
        )
        res = run_mujoco_concept_match(season, field, scen, seconds=6.0, save_frames=True)
        self.assertIsNotNone(res["summary"]["latchedAtS"]["B1"], res["summary"])
        self.assertLess(res["summary"]["peakPitchDeg"]["B1"], 25.0, res["summary"])
        self.assertEqual(res["summary"]["sustainedPitchSec"]["B1"], 0.0, res["summary"])
        final_z = float(res["frames"][-1]["robotPoses"]["B1"][2])
        self.assertGreaterEqual(final_z, 0.12)
        self.assertLessEqual(final_z, 0.34)
        self.assertTrue(res["summary"]["matchQc"]["passed"], res["summary"]["matchQc"])

    def test_mujoco_3d_low_clearance_robot_traverses_dense_ball_pile_without_beaching(self):
        """Catches low-clearance robots wedging loose balls under rounded bumpers/chassis and stalling."""
        import importlib.util
        if importlib.util.find_spec("mujoco") is None:
            self.skipTest("mujoco extra not installed")
        from frc_design_kernel.trials.concept_mujoco import run_mujoco_concept_match
        from frc_design_kernel.trials.concept_spec import (
            ConceptMatchScenario, ConceptRobotSpec, EndgamePortSpec, EndgameTargetSpec,
            IntakePortSpec, OutputPortSpec, RobotEntry, StockSeed,
        )
        from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
        from frc_design_kernel.trials.role_ai import load_role_policy
        import tests.game_model.referee_yard as yard

        season = yard.season()
        field = yard.geometry()
        pol = load_role_policy({
            "format": 1,
            "behaviors": [{"module": "endgame_climb", "priority": 5.0, "params": {"start_remaining_s": 100.0, "expected_points": 50.0}}],
            "stock_selector": {"module": "nearest", "areas": {"zone.yard blue 1": {"priority": 1.0, "max_route_m": 20.0}}},
        }, native_areas=("zone.yard blue 1",), capabilities=("drive", "intake", "output", "climber"))
        spec = ConceptRobotSpec(
            "low-clear-plow", "Low Clear", 0.68, 0.68, 0.08, 0.52, 1.05, 0.25, 48.0, 4.5, 4.5, 5.0, 4, 0.1,
            (IntakePortSpec("in", "front", 0.5, 0.15, 0.7, 0.2),),
            (OutputPortSpec("out", "front", "place", 0.2, place_height_min_m=0.0, place_height_max_m=2.0),),
            ground_clearance_m=0.063,
            endgame=EndgamePortSpec(enabled=True, target_key="thing.ledge blue 1", climb_s=2.2, reach_height_m=0.78),
        )
        # 36 dense 0.075 m floor balls packed across the robot's straight-line path x=-0.48..+0.42, y=-0.45..+0.45
        stock = tuple(
            StockSeed(f"orb_{ix}_{iy}", "piece.orb", (-0.48 + ix * 0.18, -0.45 + iy * 0.18, 0.075), "zone.yard blue 1")
            for ix in range(6) for iy in range(6)
        )
        self.assertEqual(len(stock), 36)
        graph = CorridorGraph(
            {"a": NavNode("a", -1.2, 0.0, "blue"), "b": NavNode("b", 1.15, 0.0, "blue")},
            (NavEdge("a", "b"),),
        )
        eg = EndgameTargetSpec("BLUE", "thing.ledge blue 1", (1.15, 0.0), (1.60, 0.0, 0.70))
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (-1.2, 0.0), 0.0)
        scen = ConceptMatchScenario(
            "pile-traversal", "Pile Traversal", "test", (entry,), stock, 0.075, 0.22, graph,
            {}, endgame_targets={"BLUE": eg}, use_field_obstacles=True,
        )
        res = run_mujoco_concept_match(season, field, scen, seconds=4.5, save_frames=True)
        # Robot traverses through the 36-ball pile past x=0.65 without stalling or staying lifted on balls
        xs = [float(f["robotPoses"]["B1"][0]) for f in res["frames"]]
        self.assertGreaterEqual(max(xs), 0.65, f"Robot beached before crossing pile: max_x={max(xs):.3f}")
        self.assertLess(res["summary"]["peakPitchDeg"]["B1"], 20.0, res["summary"])
        self.assertEqual(res["summary"]["sustainedPitchSec"]["B1"], 0.0, res["summary"])
        # During the pile crossing itself (before climb hoist), chassis stays grounded on tires (< 0.075 m)
        cross_zs = [float(f["robotPoses"]["B1"][2]) for f in res["frames"] if -0.6 <= float(f["robotPoses"]["B1"][0]) <= 0.7]
        self.assertTrue(cross_zs)
        self.assertLess(max(cross_zs), 0.075, f"Robot high-centered on balls: max_z={max(cross_zs):.4f}")
        self.assertTrue(res["summary"]["matchQc"]["passed"], res["summary"]["matchQc"])

    def test_mujoco_3d_red_yaw_pi_climber_damping_stays_upright(self):
        """Catches body-frame freejoint qvel[3:6] applied directly in world torque at yaw=pi (positive-feedback flip)."""
        import importlib.util
        if importlib.util.find_spec("mujoco") is None:
            self.skipTest("mujoco extra not installed")
        import math
        from frc_design_kernel.trials.concept_mujoco import run_mujoco_concept_match
        from frc_design_kernel.trials.concept_spec import (
            ConceptMatchScenario, ConceptRobotSpec, EndgamePortSpec, EndgameTargetSpec,
            IntakePortSpec, OutputPortSpec, RobotEntry,
        )
        from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
        from frc_design_kernel.trials.role_ai import load_role_policy
        import tests.game_model.referee_yard as yard

        season = yard.season()
        field = yard.geometry()
        pol = load_role_policy({
            "format": 1,
            "behaviors": [{"module": "endgame_climb", "priority": 5.0, "params": {"start_remaining_s": 100.0, "expected_points": 50.0}}],
            "stock_selector": {"module": "nearest", "areas": {"zone.yard red 1": {"priority": 1.0, "max_route_m": 20.0}}},
        }, native_areas=("zone.yard red 1",), capabilities=("drive", "intake", "output", "climber"))
        spec = ConceptRobotSpec(
            "red-climber", "Red Climber", 0.70, 0.70, 0.08, 0.52, 1.10, 0.25, 48.0, 4.2, 4.5, 5.0, 1, 0.1,
            (IntakePortSpec("in", "front", 0.5, 0.15, 0.7, 0.2),),
            (OutputPortSpec("out", "front", "ranged", 0.2, release_height_m=0.5, launch_speed_min_mps=4.0, launch_speed_max_mps=10.0, elev_min_rad=0.4, elev_max_rad=1.2),),
            endgame=EndgamePortSpec(enabled=True, target_key="thing.ledge red 1", climb_s=2.2, reach_height_m=0.80),
        )
        # RED robot facing yaw = pi toward -X rung
        graph = CorridorGraph(
            {"a": NavNode("a", 0.5, 0.0, "red"), "b": NavNode("b", 0.0, 0.0, "red")},
            (NavEdge("a", "b"),),
        )
        eg = EndgameTargetSpec(
            "RED", "thing.ledge red 1", (0.0, 0.0), (-0.48, 0.0, 0.72),
            ends_xyz=((-0.48, -0.50, 0.72), (-0.48, 0.50, 0.72)),
        )
        entry = RobotEntry("R1", "RED", 1, spec, pol, (0.48, 0.0), math.pi)
        scen = ConceptMatchScenario(
            "red-climb-yaw-pi", "Red Climb", "test", (entry,), (), 0.10, 0.20, graph,
            {}, endgame_targets={"RED": eg}, use_field_obstacles=False,
        )
        res = run_mujoco_concept_match(season, field, scen, seconds=5.5, save_frames=True)
        self.assertIsNotNone(res["summary"]["latchedAtS"]["R1"], res["summary"])
        self.assertLess(res["summary"]["peakPitchDeg"]["R1"], 25.0, res["summary"])
        self.assertEqual(res["summary"]["sustainedPitchSec"]["R1"], 0.0, res["summary"])
        self.assertTrue(res["summary"]["matchQc"]["passed"], res["summary"]["matchQc"])


if __name__ == "__main__":
    unittest.main()
