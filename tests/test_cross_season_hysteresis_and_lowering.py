"""Regression tests for cross-season solo scoring/audit, oscillation prevention, QC diagnostics, and concept lowering."""

from __future__ import annotations

import copy
from functools import lru_cache
import json
import math
import tempfile
import unittest
import warnings
from dataclasses import replace
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement

import frc_design_kernel as kernel
from frc_design_kernel.builder.manifest import manifest
from frc_design_kernel.measure import jobs as measure_jobs
from frc_design_kernel.source.concept import load_concept
from frc_design_kernel.source.concept_lower import lower_concept_to_design
from frc_design_kernel.trials import ready as ready_report
from frc_design_kernel.trials.concept_field import cached_static_field_geometry
from frc_design_kernel.trials.concept_geometry import add_field_and_stock_xml
from frc_design_kernel.trials.concept_human_routes_qc import audit_human_players_qc
from frc_design_kernel.trials.concept_mujoco_setup import build_concept_match_xml
from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgameTargetSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph
from frc_design_kernel.trials.corridor_nav_helpers import advance_waypoints
from frc_design_kernel.trials.match_qc_motion import check_path_oscillation
from frc_design_kernel.trials.role_ai_helpers import (
    closed_window_margin_ok,
    pick_closed_window_patrol,
    pick_stock,
)
from frc_design_kernel.trials.role_types import (
    AreaPolicy,
    BehaviorSpec,
    RolePolicy,
    RoleState,
    Route,
    ScoreOpportunity,
    StockOption,
    WorldObservation,
)
from frc_design_kernel.trials.solo_audit import (
    _check_climb_docking,
    _primary_lane_and_travel,
    _teleop_open_pieces_and_cycles,
    estimate_expected_solo_score,
)
from frc_design_kernel.trials.solo_audit_scoring import (
    allocate_scored_points,
    effective_pool_and_supplies,
    target_piece_points,
)
from game_model import installed
from game_model.answers import answers
from game_model.cli import INSTALLED, load as load_season
from game_model.geometry import season_geometry

ROOT = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=None)
def _load_installed_season(name: str):
    if name not in installed.names():
        return None, None
    season = load_season(f"{INSTALLED}{name}")
    return season, season_geometry(season)


def _make_route(dist_m: float, status: str = "reachable") -> Route:
    return Route(status, dist_m, dist_m / 3.0)


def _make_obs(
    *,
    now_s: float = 30.0,
    stock: tuple[StockOption, ...] = (),
    score_target: ScoreOpportunity | None = None,
    pose_xy: tuple[float, float] = (0.0, 0.0),
) -> WorldObservation:
    return WorldObservation(
        now_s=now_s,
        distance_m=0.0,
        phase="TELEOP",
        enabled=True,
        safe=True,
        remaining_s=120.0,
        held=(),
        capacity=1,
        jammed=False,
        stock=stock,
        score_target=score_target,
        ferry_target=ScoreOpportunity("ferry-1", _make_route(2.0), True, True, None, 0.4),
        pose_xy=pose_xy,
    )


def _make_policy(behaviors: tuple[BehaviorSpec, ...], *, retrieval: str = "nearest", areas: dict | None = None) -> RolePolicy:
    return RolePolicy(
        label="test",
        retrieval=retrieval,
        areas=areas or {"zone.floor": AreaPolicy(1.0, 20.0, None)},
        behaviors=behaviors,
        decision_interval_s=0.25,
        commitment_s=1.0,
        confirm_s=0.2,
        recovery_s=0.8,
        cooldown_s=1.5,
    )


def _dummy_spec(*, capacity: int = 1, stowed_h: float = 0.60) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="bot-a",
        name="Bot A",
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=stowed_h,
        max_height_m=1.20,
        max_reach_m=0.25,
        mass_kg=45.0,
        top_speed_mps=4.0,
        accel_mps2=4.0,
        rot_rad_s=6.0,
        capacity=capacity,
        transfer_s=0.1,
        inputs=(IntakePortSpec("in", "front", 0.5, 0.1, 0.4, 0.25),),
        outputs=(
            OutputPortSpec(
                id="out",
                face="front",
                kind="place",
                seconds_per_piece=0.4,
                place_height_min_m=0.2,
                place_height_max_m=2.2,
            ),
        ),
    )



class HysteresisAndQCTests(unittest.TestCase):
    def test_pick_stock_stickiness_and_switch_threshold(self):
        """Catches target thrashing between nearly equal-distance stock seeds."""
        lim = AreaPolicy(1.0, 10.0, None)
        pol = _make_policy((), retrieval="nearest", areas={"a": lim})
        s_prev = StockOption("s1", "a", _make_route(3.00), False, xy_m=(1.0, 0.0))
        s_tiny = StockOption("s2", "a", _make_route(2.70), False, xy_m=(1.0, 1.0))
        # Delta 0.30 m < 0.55 m hysteresis keeps prev pursuit.
        chosen = pick_stock(pol, [(s_prev, lim), (s_tiny, lim)], prev_pursuit_id="s1")
        self.assertEqual(chosen.target_id, "s1")
        # Control: significantly closer stock (delta 1.20 m >= 0.55 m) cleanly switches.
        s_far_closer = StockOption("s3", "a", _make_route(1.80), False, xy_m=(0.5, 0.0))
        switched = pick_stock(pol, [(s_prev, lim), (s_far_closer, lim)], prev_pursuit_id="s1")
        self.assertEqual(switched.target_id, "s3")

    def test_closed_window_patrol_hold_and_ferry_deadband(self):
        """Catches closed-window ping-pong patrol and ferry/stage chatter."""
        patrol_s = StockOption("p1", "a", _make_route(4.0), False, xy_m=(4.0, 0.0))
        sc = ScoreOpportunity("g1", _make_route(1.5), True, False, 8.0, 0.4)
        # Already arrived at patrol point (< 0.9 m) -> hold instead of ping-ponging to another seed.
        obs_here = _make_obs(pose_xy=(3.6, 0.0), stock=(patrol_s,), score_target=sc)
        spec_st = BehaviorSpec("score_target", 10, params={"when_closed": "stage", "stage_lead_s": 2.0})
        res = pick_closed_window_patrol(spec_st, RoleState(active_module="score_target", pursuit_id="p1"), obs_here, sc, 2.0, 0.5, RoleState())
        self.assertIsNotNone(res)
        self.assertEqual(res[1].action, "stage_for_window")

        # Control: when far (> 0.9 m), drives toward patrol point.
        obs_far = _make_obs(pose_xy=(0.0, 0.0), stock=(patrol_s,), score_target=sc)
        res_far = pick_closed_window_patrol(spec_st, RoleState(active_module="score_target"), obs_far, sc, 2.0, 0.5, RoleState())
        self.assertEqual(res_far[1].action, "drive_to_point")

        # Deadband: 3.1s wait vs 0.5s travel + 2.5s lead -> outside start deadband (+0.5s => 3.5s), inside active hold (-0.5s => 2.5s).
        spec_defer = BehaviorSpec("score_target", 10, params={"when_closed": "defer", "stage_lead_s": 2.5})
        ferry_b = BehaviorSpec("ferry_stock", 5, {})
        sc_tight = ScoreOpportunity("g1", _make_route(1.5), True, False, 3.1, 0.4)
        obs_tight = _make_obs(score_target=sc_tight)
        self.assertFalse(closed_window_margin_ok(ferry_b, spec_defer, RoleState(active_module=None), obs_tight, solo_gap=True))
        self.assertTrue(closed_window_margin_ok(ferry_b, spec_defer, RoleState(active_module="ferry_stock"), obs_tight, solo_gap=True))

    def test_advance_waypoints_respects_blocked_corners(self):
        """Catches waypoint corner-cutting through solid obstacles."""
        wps = [(1.0, 0.0), (2.0, 1.0), (3.0, 1.0)]
        # Unblocked advance within 0.40 m pops corner cleanly.
        self.assertEqual(advance_waypoints((0.8, 0.0), wps, blocked_fn=lambda a, b: False), [(2.0, 1.0), (3.0, 1.0)])
        # Control: blocked shortcut retains corner waypoint.
        self.assertEqual(advance_waypoints((0.8, 0.0), wps, blocked_fn=lambda a, b: True), wps)

    def test_oscillation_and_human_player_qc_diagnostics(self):
        """Catches missing diagnostic context on robot_path_oscillation and human player QC violations."""
        spec = _dummy_spec()
        scen = ConceptMatchScenario(
            id="osc", title="Osc", scope="solo",
            robots=(RobotEntry("r1", "BLUE", 1, spec, _make_policy((BehaviorSpec("score_target", 10, {}),)), (0.0, 0.0), 0.0),),
            stock=(), piece_radius_m=0.1, piece_mass_kg=0.2,
            graph=CorridorGraph({}, []), scoring_targets={},
        )
        # Back-and-forth thrashing in 4 s window.
        thrash = [
            {"t": 0.5 * k, "enabled": True, "pos": {"r1": (0.45 if k % 2 else -0.45, 0.0)}, "actions": {"r1": "drive_to_stock"}, "modules": {"r1": "collect_stock"}, "held": {"r1": 0}}
            for k in range(12)
        ]
        fails, metrics = check_path_oscillation(scen, thrash, {}, {})
        self.assertTrue(metrics["r1"]["oscillationDetected"])
        self.assertEqual(fails[0]["code"], "robot_path_oscillation")
        self.assertIn("locationXy", fails[0])
        self.assertIn("timestampsS", fails[0])
        self.assertIn("module", fails[0])
        # Control: monotonic travel yields zero oscillation failures.
        smooth = [
            {"t": 0.5 * k, "enabled": True, "pos": {"r1": (0.8 * k, 0.0)}, "actions": {"r1": "drive_to_stock"}, "modules": {"r1": "collect_stock"}, "held": {"r1": 0}}
            for k in range(12)
        ]
        ok_fails, ok_metrics = check_path_oscillation(scen, smooth, {}, {})
        self.assertEqual(ok_fails, [])
        self.assertFalse(ok_metrics["r1"]["oscillationDetected"])

        # Human player outward facing + wrong alliance diagnostics.
        mans_bad = [
            {"id": "h_red", "alliance": "RED", "station": "S1", "pos": (7.9, 0.0), "yawRad": 3.14},
            {"id": "h_blue_out", "alliance": "BLUE", "station": "S2", "pos": (-7.9, 0.0), "yawRad": 3.14},
        ]
        hp_fails, hp_summary = audit_human_players_qc(scen, mans_bad, [])
        codes = {f["code"] for f in hp_fails}
        self.assertIn("inactive_alliance_human_present", codes)
        self.assertIn("human_facing_away_from_field", codes)
        facing_f = next(f for f in hp_fails if f["code"] == "human_facing_away_from_field")
        self.assertLess(facing_f["minInwardFacingDot"], 0.25)
        self.assertEqual(facing_f["violationKind"], "human_player_facing_violation")
        self.assertLess(hp_summary["minInwardFacingDot"], 0.25)
        # Control: inward-facing BLUE human passes clean.
        hp_ok, _ = audit_human_players_qc(scen, [{"id": "h_ok", "alliance": "BLUE", "station": "S1", "pos": (-7.9, 0.0), "yawRad": 0.0}], [])
        self.assertEqual(hp_ok, [])


class XmlWarningsCacheAndLoweringTests(unittest.TestCase):
    def test_static_field_cache_and_xml_no_warnings(self):
        """Catches un-cached repeated field parsing or ElementTree truthiness DeprecationWarnings."""
        season, field = _load_installed_season("2024")
        if season is not None and field is not None:
            g1 = cached_static_field_geometry(season, field)
            g2 = cached_static_field_geometry(season, field)
            self.assertIs(g1, g2)
            # Control: different field object is not aliased across instances.
            self.assertIsNot(g1, cached_static_field_geometry(season, copy.copy(field)))

        spec = _dummy_spec()
        scen = ConceptMatchScenario(
            id="xml", title="Xml", scope="solo",
            robots=(RobotEntry("r1", "BLUE", 1, spec, _make_policy(()), (-2.0, 0.0), 0.0),),
            stock=(), piece_radius_m=0.1, piece_mass_kg=0.2,
            graph=CorridorGraph({}, []),
            scoring_targets={"BLUE": ScoringTargetSpec("BLUE", "k", (3.0, 0.0, 1.0), (2.0, 0.0), mode="place", support_key="k", zone_key="k")},
        )
        xml_text = build_concept_match_xml(field, scen, season=season)
        self.assertIn("<mujoco", xml_text)

        # Control for concept_geometry.add_field_and_stock_xml: pre-existing empty <asset/>
        # previously triggered Python 3.14 ElementTree truthiness DeprecationWarning and duplicated <asset>.
        xml_empty_asset = Element("mujoco", model="empty-asset")
        SubElement(xml_empty_asset, "asset")
        world_el = SubElement(xml_empty_asset, "worldbody")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            add_field_and_stock_xml(xml_empty_asset, world_el, None, scen, {})
        dep_warns = [w for w in caught if issubclass(w.category, DeprecationWarning)]
        self.assertEqual(dep_warns, [])
        self.assertEqual(len(xml_empty_asset.findall("asset")), 1)

    def _assert_lowered_design_healthy(self, design_dict: dict, expect_swerve: bool) -> None:
        self.assertIn("motors", design_dict)
        self.assertIn("drives", design_dict)
        drive_key = "swerve_drive" if expect_swerve else "drivetrain"
        self.assertIn(drive_key, design_dict["drives"])
        self.assertEqual(len(design_dict["drives"][drive_key]["turns"]), 4)
        self.assertIn("intake_drive", design_dict["drives"])
        self.assertIn("output_drive", design_dict["drives"])

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "design.json"
            path.write_text(json.dumps(design_dict, indent=2), encoding="utf-8")
            asm = kernel.build(kernel.load(path))
            att = measure_jobs.perform(asm, measure_jobs.normalized(asm.data, {"kind": "attachment"}))
            self.assertEqual(att["notConnectedToBase"], [])
            clr = measure_jobs.perform(asm, measure_jobs.normalized(asm.data, {"kind": "clearance", "pose": "stowed", "minGapMm": 1.0}))
            self.assertFalse(any(p["closerThanMinGap"] for p in clr["pairs"]))
            for m_name in ("acquire", "transfer", "deliver", "park", "service_output"):
                m_job = measure_jobs.normalized(asm.data, {"kind": "clearance", "motion": m_name, "minGapMm": 1.0})
                res = measure_jobs.combined(asm.data, m_job, None, [measure_jobs.perform_share(asm, m_job, (0, 1))])
                self.assertFalse(any(p["closerThanMinGap"] for p in res["pairs"]))
            # Electrical load succeeds on every motion that commands or runs a drive.
            for m_name in ("acquire", "transfer", "deliver", "park"):
                el_job = measure_jobs.normalized(asm.data, {"kind": "electrical", "motion": m_name})
                el_res = measure_jobs.perform(asm, el_job)
                self.assertIn("bus", el_res)
                self.assertGreater(el_res["bus"]["volts"]["value"], 10.0)
            rep = ready_report.report(asm)
            self.assertEqual(rep["drivesNotOnASolid"], [])
            self.assertEqual(rep["solidsWithNoMass"], [])
            self.assertIn("solids", manifest(asm))
            self.assertEqual(manifest(asm)["schema"], "frc-design-kernel/manifest@1")

    def test_lower_concept_drives_motors_and_ready_for_elevating_and_fixed_concepts(self):
        """Catches missing swerve/mechanism drives, colliding motorSolids, or broken electrical/readyFor3d checks."""
        concept = load_concept(ROOT / "examples" / "concept" / "turret-cycler.json")
        elevating_design = lower_concept_to_design(concept)
        self._assert_lowered_design_healthy(elevating_design, expect_swerve=True)

        # Control: removing turns from swerve_drive is caught by readyFor3d report.
        broken = copy.deepcopy(elevating_design)
        broken["drives"]["swerve_drive"].pop("turns")
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "broken.json"
            p.write_text(json.dumps(broken, indent=2), encoding="utf-8")
            broken_asm = kernel.build(kernel.load(p))
            self.assertEqual(ready_report.report(broken_asm)["drivesNotOnASolid"], ["swerve_drive"])

        # Non-elevating + fixed-extension left-face concept also lowers cleanly with roller/flywheel drives.
        raw = json.loads((ROOT / "examples" / "concept" / "turret-cycler.json").read_text(encoding="utf-8"))
        raw["id"] = "fixed-left-shooter"
        raw["body"]["maxHeight"] = copy.deepcopy(raw["body"]["stowedHeight"])
        raw["inputs"][0]["face"] = "left"
        raw["inputs"][0]["extension"] = {"value": 0.0, "unit": "in", "label": "assumed", "basis": "Fixed roller."}
        with tempfile.TemporaryDirectory() as folder:
            cp = Path(folder) / "fixed.json"
            cp.write_text(json.dumps(raw, indent=2), encoding="utf-8")
            fixed_design = lower_concept_to_design(load_concept(cp))
        self._assert_lowered_design_healthy(fixed_design, expect_swerve=True)


if __name__ == "__main__":
    unittest.main()
