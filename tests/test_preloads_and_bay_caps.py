"""Tests for multi-piece preloads, InitialPlacementSpec, native bay capacity caps,
human-assisted solo_audit adjustments, post-saturation idle QC exemptions, and non-holonomic climb docking.

Every test docstring names the failure it catches and includes a control proving the check can fail.
"""

from __future__ import annotations

from dataclasses import replace
from math import hypot, pi
from pathlib import Path
from types import SimpleNamespace
import unittest

from game_model.geometry import read_geometry
from game_model.snapshots import read_snapshot

from frc_design_kernel.trials.ai_targets import _select_scoring_target
from frc_design_kernel.trials.ai_targets_endgame import follow_waypoints_safe
from frc_design_kernel.trials.concept_endgame import EndgamePortSpec, discover_endgame_targets
from frc_design_kernel.trials.concept_field import PlacementLedger
from frc_design_kernel.trials.concept_geometry import extract_season_supplies
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_preloads import (
    InitialPlacementSpec,
    compute_thing_piece_capacities,
    discover_negative_piece_states,
    extract_robot_preload_options,
    support_bay_remaining,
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
from frc_design_kernel.trials.corridor_compiler import compile_field_graph
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CorridorGraph, NavNode
from frc_design_kernel.trials.match_qc_motion import active_sample, check_robot_loops
from frc_design_kernel.trials.role_types import BehaviorSpec, RolePolicy
from frc_design_kernel.trials.solo_audit import estimate_expected_solo_score
from frc_design_kernel.trials.solo_audit_checks import _check_expected_explained
from frc_design_kernel.trials.solo_audit_scoring import allocate_scored_points, effective_target_capacity
from frc_design_kernel.trials.spatial_oracle import discover_scoring_targets_from_field
from frc_design_kernel.trials.traffic import AgentState, StuckState

ROOT = Path(__file__).resolve().parent.parent
S_2017 = ROOT / "seasons" / "2017"
S_2019 = ROOT / "seasons" / "2019"
S_2023 = ROOT / "seasons" / "2023"


def _simple_bot(drive_type: str = "swerve", piece_kinds: tuple[str, ...] = ("piece.alpha",), max_h: float = 2.1, cap: int = 1) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        f"bot-{drive_type}", f"bot-{drive_type}", 0.72, 0.72, 0.08, 0.045, max_h, 0.35, 50.0,
        4.0, 4.5, 5.0, cap, 0.1,
        (IntakePortSpec("in", "front", 0.60, 0.12, 0.8, 0.25, acquire_max_m=0.80, pieces=piece_kinds),),
        (OutputPortSpec("out", "front", "place", 0.40, success_fraction=1.0, place_height_min_m=0.20, place_height_max_m=max_h, pieces=piece_kinds),),
        drive_type=drive_type,
        endgame=EndgamePortSpec(enabled=False, climb_s=2.0, reach_height_m=0.80, climb_periods=("TELEOP",)),
    )


def _simple_policy() -> RolePolicy:
    return RolePolicy(
        "test", "nearest", {},
        (BehaviorSpec("collect_stock", 0.5, {}), BehaviorSpec("score_target", 1.0, {})),
        decision_interval_s=0.25, commitment_s=1.0, confirm_s=0.5, recovery_s=1.0, cooldown_s=1.5,
    )


class PreloadOptionsTests(unittest.TestCase):
    def test_extract_preload_options_covers_limit_grouping_and_multi_supply(self) -> None:
        """Catches lost preload piece kinds when seasons use MATCH_START grouping Limits,
        grouping Supplies, or multiple EACH_ROBOT Supply rows. Control: empty season yields ((), 0)."""
        # 2019: MATCH_START Limit on ThingKind.GROUPING with 2 playable piece kinds
        s19 = read_snapshot(S_2019 / "snapshot.json")
        f19 = read_geometry(S_2019 / "field")
        opts19, cap19 = extract_robot_preload_options(s19)
        self.assertEqual(len(opts19), 2)
        self.assertEqual(cap19, 1)
        sup19 = extract_season_supplies(s19, f19)
        self.assertEqual(sup19["preload_options"], opts19)
        self.assertEqual(sup19["preload_cap"], 1)
        self.assertEqual(sup19["preload"], opts19[0])
        # Negative piece state InState(..., False) is detected.
        neg19 = discover_negative_piece_states(s19)
        self.assertTrue(len(neg19) >= 1)

        # 2023: EACH_ROBOT Supply on a ThingKind.GROUPING expands all playable members
        s23 = read_snapshot(S_2023 / "snapshot.json")
        opts23, cap23 = extract_robot_preload_options(s23)
        self.assertEqual(len(opts23), 2)
        self.assertEqual(cap23, 1)

        # 2017: two separate EACH_ROBOT Supply rows are both preserved
        s17 = read_snapshot(S_2017 / "snapshot.json")
        opts17, cap17 = extract_robot_preload_options(s17)
        self.assertEqual(len(opts17), 2)
        self.assertEqual(cap17, 10)

        # Control: season with no robot Supply and no MATCH_START Limit yields empty options
        empty = SimpleNamespace(of_type=lambda _cls: [], rows={})
        self.assertEqual(extract_robot_preload_options(empty), ((), 0))


class InitialPlacementsAndBayCapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.s19 = read_snapshot(S_2019 / "snapshot.json")
        cls.f19 = read_geometry(S_2019 / "field")
        cls.graph19 = compile_field_graph(cls.f19)
        cls.tgts19 = discover_scoring_targets_from_field(cls.s19, cls.f19)
        cls.blue_tgts = [t for t in cls.tgts19 if t.alliance == "BLUE"]

    def test_initial_placements_scored_vs_blocker_and_bay_saturation(self) -> None:
        """Catches non-scoring blockers falsely awarding points or failing to occupy bay slots,
        and catches PlacementLedger / _select_scoring_target over-placing past native bay capacity."""
        ship_cargo_tgt = next(t for t in self.blue_tgts if "cargo-ship" in t.support_key and t.piece_kinds == ("piece.cargo",))
        ship_panel_tgt = next(t for t in self.blue_tgts if "cargo-ship" in t.support_key and t.piece_kinds == ("piece.hatch-panel",))
        bay_caps = compute_thing_piece_capacities(self.s19)
        self.assertEqual(bay_caps[("thing.cargo-ship", "piece.cargo")], 8)
        self.assertEqual(bay_caps[("thing.cargo-ship", "piece.hatch-panel")], 8)

        # Stage 2 scored cargo + 2 non-scoring blocker panels on the central bay structure.
        init_p = (
            InitialPlacementSpec("BLUE", ship_cargo_tgt.support_key, "piece.cargo", count=2, scored=True),
            InitialPlacementSpec("BLUE", ship_panel_tgt.support_key, "piece.hatch-panel", count=2, scored=False),
        )
        bot = _simple_bot("swerve", ("piece.cargo", "piece.hatch-panel"))
        entry = RobotEntry("B1", "BLUE", 1, bot, _simple_policy(), (5.5, 0.0), pi)
        scen = ConceptMatchScenario(
            "init-test", "init test", "solo", (entry,), (), 0.16, 0.3, self.graph19,
            {"BLUE": self.blue_tgts}, initial_placements=init_p,
        )
        ledger = PlacementLedger(self.s19, self.f19, scenario=scen)
        self.assertEqual(ledger.support_piece_counts[(ship_cargo_tgt.support_key, "piece.cargo")], 2)
        self.assertEqual(ledger.support_piece_counts[(ship_panel_tgt.support_key, "piece.hatch-panel")], 2)
        self.assertEqual(ledger.blocker_piece_counts[(ship_panel_tgt.support_key, "piece.hatch-panel")], 2)
        # Blocker must NOT increment scored_primary_by_alliance or emit scoring assertions.
        self.assertEqual(ledger.scored_primary_by_alliance.get(("BLUE", "piece.cargo"), 0), 2)
        self.assertEqual(ledger.scored_primary_by_alliance.get(("BLUE", "piece.hatch-panel"), 0), 0)
        self.assertEqual(support_bay_remaining(ledger, ship_cargo_tgt.support_key, ("piece.cargo",)), 6)
        self.assertEqual(support_bay_remaining(ledger, ship_panel_tgt.support_key, ("piece.hatch-panel",)), 6)

        # Fill the remaining 6 cargo bays; the 9th placement must be refused!
        for k in range(6):
            em = ledger.record_placement(ship_cargo_tgt.resolved_id, "BLUE", f"c-{k}", ship_cargo_tgt.support_key, piece_kind="piece.cargo")
            self.assertTrue(len(em) >= 1)
        self.assertEqual(support_bay_remaining(ledger, ship_cargo_tgt.support_key, ("piece.cargo",)), 0)
        self.assertTrue(ledger.is_target_saturated(ship_cargo_tgt, ("piece.cargo",)))
        overflow = ledger.record_placement(ship_cargo_tgt.resolved_id, "BLUE", "c-overflow", ship_cargo_tgt.support_key, piece_kind="piece.cargo")
        self.assertEqual(overflow, [])
        self.assertEqual(ledger.support_piece_counts[(ship_cargo_tgt.support_key, "piece.cargo")], 8)

        # _select_scoring_target must skip the saturated ship even when max_pieces is None.
        unbounded_ship = replace(ship_cargo_tgt, max_pieces=None)
        unbounded_scen = replace(scen, scoring_targets={"BLUE": [unbounded_ship]})
        opp, _, _, _, _ = _select_scoring_target(
            entry, unbounded_scen, (5.5, 0.0), (0.0, 0.0), pi, bot.to_envelope(), {}, False,
            ("piece.cargo",), {}, (), {}, True, None, bay_saturated_fn=ledger.is_target_saturated,
        )
        self.assertIsNone(opp)

        # Control: without initial_placements, ledger counts start at 0 and the unbounded ship is selectable.
        fresh = PlacementLedger(self.s19, self.f19, scenario=replace(unbounded_scen, initial_placements=()))
        self.assertEqual(support_bay_remaining(fresh, ship_cargo_tgt.support_key, ("piece.cargo",)), 8)
        self.assertFalse(fresh.is_target_saturated(unbounded_ship, ("piece.cargo",)))
        opp_ctrl, _, _, _, _ = _select_scoring_target(
            entry, replace(unbounded_scen, initial_placements=()), (5.5, 0.0), (0.0, 0.0), pi, bot.to_envelope(), {}, False,
            ("piece.cargo",), {}, (), {}, True, None, bay_saturated_fn=fresh.is_target_saturated,
        )
        self.assertIsNotNone(opp_ctrl)

    def test_kinematic_match_applies_initial_placements_at_t0(self) -> None:
        """Catches ConceptMatchScenario.initial_placements being ignored during kinematic simulation."""
        ship_tgt = next(t for t in self.blue_tgts if "cargo-ship" in t.support_key and t.piece_kinds == ("piece.cargo",))
        init_p = (
            InitialPlacementSpec("BLUE", ship_tgt.support_key, "piece.cargo", count=2, scored=True),
            InitialPlacementSpec("BLUE", ship_tgt.support_key, "piece.hatch-panel", count=2, scored=False),
        )
        bot = _simple_bot("swerve", ("piece.cargo",))
        entry = RobotEntry("B1", "BLUE", 1, bot, _simple_policy(), (6.47, 0.0), pi)
        scen_init = ConceptMatchScenario(
            "kin-init", "kin init", "solo", (entry,), (), 0.16, 0.3, self.graph19,
            {"BLUE": self.blue_tgts}, initial_placements=init_p,
        )
        scen_ctrl = replace(scen_init, initial_placements=())
        tr_init = run_kinematic_concept_match(self.s19, self.f19, scen_init, seconds=2.0, dt=0.10, save_frames=False)
        tr_ctrl = run_kinematic_concept_match(self.s19, self.f19, scen_ctrl, seconds=2.0, dt=0.10, save_frames=False)
        self.assertGreater(tr_init["summary"]["blueMatchPoints"], tr_ctrl["summary"]["blueMatchPoints"])
        self.assertEqual(tr_ctrl["summary"]["blueMatchPoints"], 0.0)


class SoloAuditMotionQcAndDockingTests(unittest.TestCase):
    def test_solo_audit_native_bay_caps_and_nonholonomic_timing(self) -> None:
        """Catches solo_audit ignoring native bay capacities (when max_pieces is None),
        ignoring place_height_max_m or initial_placements, or ignoring differential turn-and-stage overhead."""
        s19 = read_snapshot(S_2019 / "snapshot.json")
        f19 = read_geometry(S_2019 / "field")
        tgts = [t for t in discover_scoring_targets_from_field(s19, f19) if t.alliance == "BLUE"]
        ship_unbounded = replace(next(t for t in tgts if "cargo-ship" in t.support_key and t.piece_kinds == ("piece.cargo",)), max_pieces=None)
        low_bot = _simple_bot("swerve", ("piece.cargo",), max_h=1.0)
        init_p = (InitialPlacementSpec("BLUE", ship_unbounded.support_key, "piece.cargo", count=2, scored=True),)

        self.assertEqual(effective_target_capacity(ship_unbounded, s19, low_bot, (), alliance="BLUE"), 8)
        self.assertEqual(effective_target_capacity(ship_unbounded, s19, low_bot, init_p, alliance="BLUE"), 6)

        # High tier above place_height_max_m yields 0 capacity.
        high_tier = next(t for t in tgts if "rocket" in t.support_key and t.center_xyz[2] > 1.8)
        self.assertEqual(effective_target_capacity(replace(high_tier, max_pieces=None), s19, low_bot, (), alliance="BLUE"), 0)

        # Allocating 20 shots into an 8-bay structure with 2 initial placements caps at 6 scored!
        _, tele_cap6, _, _ = allocate_scored_points((ship_unbounded,), 0, 20, 1.0, s19, low_bot, initial_placements=init_p, alliance="BLUE")
        _, tele_cap8, _, _ = allocate_scored_points((ship_unbounded,), 0, 20, 1.0, s19, low_bot, initial_placements=(), alliance="BLUE")
        self.assertLess(tele_cap6, tele_cap8)

        # _check_expected_explained recognizes native bay saturation when max_pieces is None.
        graph = compile_field_graph(f19)
        entry = RobotEntry("B1", "BLUE", 1, low_bot, _simple_policy(), (6.47, 0.0), pi)
        scen_bay = ConceptMatchScenario("bay", "bay", "solo", (entry,), (), 0.16, 0.3, graph, {"BLUE": (ship_unbounded,)}, initial_placements=init_p)
        self.assertTrue(_check_expected_explained(scen_bay, entry, "BLUE", 40.0, [30.0, 50.0], 18.0, -22.0, 6, 0, 6, 0, True, season=s19))
        # Negative control: only 1 placed out of 6 available bays is NOT explained.
        self.assertFalse(_check_expected_explained(scen_bay, entry, "BLUE", 40.0, [30.0, 50.0], 3.0, -37.0, 1, 0, 1, 0, True, season=s19))

        # Non-holonomic differential robot has slower cycle estimate than identical swerve robot.
        sw_bot = _simple_bot("swerve", ("piece.cargo",))
        df_bot = _simple_bot("differential", ("piece.cargo",))
        sup_res = extract_season_supplies(s19, f19)
        scen_sw = ConceptMatchScenario("sw", "sw", "solo", (RobotEntry("B1", "BLUE", 1, sw_bot, _simple_policy(), (6.47, 0.0), pi),), sup_res["stock"], 0.16, 0.3, graph, {"BLUE": tgts}, staffed_supplies=sup_res["staffed_supplies"])
        scen_df = replace(scen_sw, robots=(RobotEntry("B1", "BLUE", 1, df_bot, _simple_policy(), (6.47, 0.0), pi),))
        est_sw = estimate_expected_solo_score(scen_sw, "B1", seconds=150.0, season=s19, field=f19)
        est_df = estimate_expected_solo_score(scen_df, "B1", seconds=150.0, season=s19, field=f19)
        self.assertLess(est_df["expectedCycles"], est_sw["expectedCycles"])

    def test_motion_qc_exempts_post_saturation_waits_but_fails_wall_stalls(self) -> None:
        """Catches false-positive robot_loop_without_progress on commanded post-saturation waits
        while keeping uncommanded drive/acquire/deliver wall stalls failing."""
        for act in ("stop", "idle", "wait", "stage_for_window"):
            self.assertFalse(active_sample({"enabled": True, "actions": {"B1": act}, "reasons": {"B1": "all_bays_saturated"}, "active_stock": 12}, "B1", "BLUE"))
            self.assertFalse(active_sample({"enabled": True, "actions": {"B1": act}, "reasons": {"B1": "waiting_for_endgame"}, "active_stock": 12}, "B1", "BLUE"))
        # Negative controls: generic idle stop with stock AND active drive/deliver stalls remain active.
        self.assertTrue(active_sample({"enabled": True, "actions": {"B1": "stop"}, "reasons": {"B1": "idle"}, "active_stock": 10}, "B1", "BLUE"))
        self.assertTrue(active_sample({"enabled": True, "actions": {"B1": "drive_to_stock"}, "reasons": {"B1": ""}, "active_stock": 10}, "B1", "BLUE"))
        self.assertTrue(active_sample({"enabled": True, "actions": {"B1": "deliver"}, "reasons": {"B1": ""}, "active_stock": 10}, "B1", "BLUE"))

        entry = RobotEntry("B1", "BLUE", 1, _simple_bot("swerve"), _simple_policy(), (0.0, 0.0), 0.0)
        graph = CorridorGraph({"a": NavNode("a", 0.0, 0.0, "none")}, ())
        scen = ConceptMatchScenario("qc", "qc", "solo", (entry,), (), 0.075, 0.2, graph, {})
        exempt_samples = [
            {"t": 0.5 * k, "enabled": True, "pos": {"B1": (2.0, 0.0)}, "actions": {"B1": "wait"}, "reasons": {"B1": "no_eligible_behavior"}, "modules": {"B1": ""}, "held": {"B1": 0}, "active_stock": 6}
            for k in range(20)
        ]
        self.assertEqual(check_robot_loops(scen, exempt_samples, {}, {}), [])
        stall_samples = [
            {"t": 0.5 * k, "enabled": True, "pos": {"B1": (2.0, 0.0)}, "actions": {"B1": "deliver"}, "reasons": {"B1": ""}, "modules": {"B1": "score_target"}, "held": {"B1": 1}, "active_stock": 6}
            for k in range(20)
        ]
        self.assertEqual(len(check_robot_loops(scen, stall_samples, {}, {})), 1)

    def test_nonholonomic_stage_to_dock_advances_instead_of_pausing(self) -> None:
        """Catches differential robots pausing indefinitely at the 1.15 m stage line instead of
        pivoting toward dock_yaw and advancing straight into the climb dock.
        Control: far off-line pose still routes through the staging point."""
        dock_xy = (6.71, 0.0)
        dock_yaw = 0.0
        # Robot near the 1.15 m stage line (5.56, -0.16) already heading-aligned: must drive forward!
        ag_aligned = AgentState("B1", 5.56, -0.16, 0.0, 0.0, radius_m=0.4)
        sv, _, _, _, _ = follow_waypoints_safe(
            ag_aligned, 0.05, (dock_xy,), dock_yaw, 2.5, (), 10.0, StuckState(),
            nonholonomic_stage_m=1.15, dock_yaw=dock_yaw,
        )
        self.assertGreater(sv[0], 0.5, f"expected forward advance toward dock, got {sv}")

        # Robot at stage line (5.56, -0.16) misaligned: pivots in place toward dock_yaw.
        sv_turn, tgt_yaw, _, _, _ = follow_waypoints_safe(
            ag_aligned, 0.70, (dock_xy,), dock_yaw, 2.5, (), 10.0, StuckState(),
            nonholonomic_stage_m=1.15, dock_yaw=dock_yaw,
        )
        self.assertEqual(sv_turn, (0.0, 0.0))
        self.assertAlmostEqual(tgt_yaw, dock_yaw, places=4)

        # Negative control: far off-line robot (4.0, -1.6) still steers toward stage point (5.56, 0.0).
        ag_far = AgentState("B1", 4.0, -1.6, 0.0, 0.0, radius_m=0.4)
        sv_far, _, _, _, _ = follow_waypoints_safe(
            ag_far, 0.0, (dock_xy,), dock_yaw, 2.5, (), 10.0, StuckState(),
            nonholonomic_stage_m=1.15, dock_yaw=dock_yaw,
        )
        self.assertGreater(hypot(*sv_far), 0.5)
        self.assertGreater(sv_far[1], sv_far[0] * 0.5)


if __name__ == "__main__":
    unittest.main()
