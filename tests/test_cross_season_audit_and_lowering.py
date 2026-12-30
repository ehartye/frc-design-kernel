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


class CrossSeasonScoringTests(unittest.TestCase):
    def test_target_piece_points_reads_native_scoring_across_seasons_and_falls_back(self):
        """Catches ignoring game_model.answers()['scoring'] when estimating per-target points."""
        checked = 0
        for s_name in ("2024", "2025", "2026"):
            season, field = _load_installed_season(s_name)
            if season is None or field is None:
                continue
            checked += 1
            ans_awards = [
                a for a in (answers(season).get("scoring") or {}).get("awards") or ()
                if (a.get("value") or {}).get("q") == "Points" and float((a.get("value") or {}).get("si", 0.0)) > 0.0
            ]
            # Verify any goal/shape target matched from field items resolves non-fallback native points.
            matched_targets = []
            for item in getattr(field, "items", ()):
                if item.of.startswith("zone.") or item.of in ("floor",):
                    continue
                tgt = ScoringTargetSpec(
                    alliance="BLUE",
                    opening_key=f"{item.of} blue {item.copy}",
                    center_xyz=(0.0, 0.0, 1.0),
                    shoot_xy=(-1.0, 0.0),
                    mode="place",
                    support_key=f"{item.of} blue {item.copy}",
                    zone_key=f"{item.of} blue {item.copy}",
                    priority=1.0,
                    target_id=f"tgt-{item.of}-{item.copy}",
                )
                a_pts, t_pts, src = target_piece_points(season, tgt)
                if src == "answers":
                    matched_targets.append((a_pts, t_pts))
            self.assertTrue(matched_targets, f"Expected at least one native award match for season {s_name}")
            # Control: when season is None, synthetic priority fallback is used instead.
            ctrl = ScoringTargetSpec(
                alliance="BLUE", opening_key="x", center_xyz=(0.0, 0.0, 1.0), shoot_xy=(0.0, 0.0),
                mode="place", support_key="x", zone_key="x", priority=3.5, target_id="ctrl",
            )
            c_a, c_t, c_src = target_piece_points(None, ctrl)
            self.assertEqual((c_a, c_t, c_src), (3.5, 3.5, "fallback"))
            self.assertTrue(ans_awards)
        self.assertGreaterEqual(checked, 1)

    def test_finite_pool_target_caps_and_capacity_one_shuttle(self):
        """Catches unbounded expected scores ignoring max_pieces overflow, finite stock, or capacity=1 shuttling."""
        t_high = ScoringTargetSpec(
            alliance="BLUE", opening_key="h", center_xyz=(4.0, 0.0, 1.2), shoot_xy=(3.0, 0.0),
            mode="place", support_key="h", zone_key="h", max_pieces=2, priority=5.0, target_id="high",
        )
        t_low = ScoringTargetSpec(
            alliance="BLUE", opening_key="l", center_xyz=(4.0, 1.0, 0.6), shoot_xy=(3.0, 1.0),
            mode="place", support_key="l", zone_key="l", max_pieces=4, priority=2.0, target_id="low",
        )
        auto_pts, tele_pts, total_cap, primary_pts = allocate_scored_points((t_high, t_low), 2.0, 2.0, 1.0, None, None)
        self.assertEqual(total_cap, 6)
        self.assertEqual(primary_pts, 5.0)
        # First 2 shots fill high (2*5=10), next 2 shots overflow to low (2*2=4).
        self.assertEqual(auto_pts, 10.0)
        self.assertEqual(tele_pts, 4.0)

        spec_cap1 = _dummy_spec(capacity=1)
        spec_cap3 = _dummy_spec(capacity=3)
        pol = _make_policy((BehaviorSpec("collect_stock", 10, {}), BehaviorSpec("score_target", 8, {})))
        # Only 3 finite pieces available total (1 preload + 1 floor + 1 staffed supply).
        stock = (StockSeed("p1", "piece", (1.0, 0.0, 0.1), "zone.floor"),)
        sup = (StaffedSupplySpec("sup1", "BLUE", "piece", 1, (-6.0, 0.0, 0.2), "zone.floor", interval_s=1.0),)
        scen1 = ConceptMatchScenario(
            id="s1", title="S1", scope="solo",
            robots=(RobotEntry("r1", "BLUE", 1, spec_cap1, pol, (-2.0, 0.0), 0.0, preload_ids=("pre",)),),
            stock=stock,
            piece_radius_m=0.1, piece_mass_kg=0.2,
            graph=CorridorGraph({}, []),
            scoring_targets={"BLUE": [t_high, t_low]},
            staffed_supplies=sup,
        )
        scen3 = ConceptMatchScenario(
            id="s3", title="S3", scope="solo",
            robots=(RobotEntry("r1", "BLUE", 1, spec_cap3, pol, (-2.0, 0.0), 0.0, preload_ids=("pre",)),),
            stock=stock,
            piece_radius_m=0.1, piece_mass_kg=0.2,
            graph=CorridorGraph({}, []),
            scoring_targets={"BLUE": [t_high, t_low]},
            staffed_supplies=sup,
        )
        exp1 = estimate_expected_solo_score(scen1, seconds=150.0, season=None)
        exp3 = estimate_expected_solo_score(scen3, seconds=150.0, season=None)
        # With 3 finite pieces and target caps (high max 2@5, low max 4@2), total piece pts <= 12.0.
        self.assertLessEqual(exp1["expectedTotalPts"], 12.0)
        # Control: unconstrained stock with capacity=3 yields strictly higher expected points than capacity=1.
        big_stock = tuple(StockSeed(f"s{i}", "piece", (0.5, 0.0, 0.1), "zone.floor") for i in range(40))
        t_open = replace(t_high, max_pieces=None)
        scen1_big = replace(scen1, stock=big_stock, scoring_targets={"BLUE": [t_open]})
        scen3_big = replace(scen3, stock=big_stock, scoring_targets={"BLUE": [t_open]})
        self.assertGreater(
            estimate_expected_solo_score(scen3_big, seconds=150.0, season=None)["expectedTotalPts"],
            estimate_expected_solo_score(scen1_big, seconds=150.0, season=None)["expectedTotalPts"],
        )
        self.assertGreaterEqual(exp3["expectedRangePts"][1], exp3["expectedRangePts"][0])

    def test_multi_period_climb_docking_checks_windows_and_catches_leak(self):
        """Catches false climb elevation failures on auto unlatch and missing lift at final latch."""
        spec = _dummy_spec()
        entry = RobotEntry("r1", "BLUE", 1, spec, _make_policy(()), (0.0, 0.0), 0.0)
        eg_l1 = EndgameTargetSpec("BLUE", "eg.l1", (0.0, 0.0), (0.0, 0.0, 0.4), level_rank=1, required_bumper_bottom_m=0.0, points_by_period={"AUTO": 10.0}, periods=("AUTONOMOUS",))
        eg_l3 = EndgameTargetSpec("BLUE", "eg.l3", (0.0, 0.0), (0.0, 0.0, 1.0), level_rank=3, required_bumper_bottom_m=0.50, points_by_period={"TELEOP": 30.0}, periods=("DRIVER_OPERATED",))
        scen = ConceptMatchScenario(
            id="climb", title="Climb", scope="solo",
            robots=(entry,),
            stock=(), piece_radius_m=0.1, piece_mass_kg=0.2,
            graph=CorridorGraph({}, []), scoring_targets={},
            endgame_targets={"BLUE": [eg_l1, eg_l3]},
        )
        # Valid multi-period climbs: auto climb [15..19] L1 unlatch + teleop climb [130..] L3 lifted.
        good_summary = {
            "climbs": {
                "r1": [
                    {"targetKey": "eg.l1", "latchedAtS": 15.0, "unlatchedAtS": 19.0, "levelRank": 1, "period": "AUTONOMOUS"},
                    {"targetKey": "eg.l3", "latchedAtS": 130.0, "levelRank": 3, "period": "TELEOP"},
                ]
            }
        }
        good_frames = [
            {"t": 5.0, "robotPoses": {"r1": [0.0, 0.0, 0.05]}},
            {"t": 16.5, "robotPoses": {"r1": [0.0, 0.0, 0.05]}},
            {"t": 50.0, "robotPoses": {"r1": [0.0, 0.0, 0.05]}},
            {"t": 132.0, "robotPoses": {"r1": [0.0, 0.0, 0.45]}},
        ]
        self.assertTrue(_check_climb_docking(scen, entry, good_summary, good_frames, 40.0, 150.0))

        # Control: robot stays at floor z during teleop L3 climb -> fails docking elevation check.
        flat_frames = [
            {"t": 16.5, "robotPoses": {"r1": [0.0, 0.0, 0.05]}},
            {"t": 132.0, "robotPoses": {"r1": [0.0, 0.0, 0.05]}},
        ]
        self.assertFalse(_check_climb_docking(scen, entry, good_summary, flat_frames, 40.0, 150.0))

    def test_capacity_one_fires_while_moving_auto_and_teleop_solo_estimate(self):
        """Catches underestimating capacity=1 fires_while_moving Auto release cadence and Teleop zone shooting."""
        def _ranged_spec(fwm: bool) -> ConceptRobotSpec:
            return ConceptRobotSpec(
                id="r-cap1", name="R Cap1", frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
                stowed_height_m=0.84, max_height_m=0.84, max_reach_m=0.25, mass_kg=48.0,
                top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=5.0, capacity=1, transfer_s=0.1,
                inputs=(IntakePortSpec("in", "front", 0.55, 0.15, 0.6, 0.25, pieces=("piece",)),),
                outputs=(OutputPortSpec(
                    "out", "front", "ranged", 0.25, requires_stop=not fwm, success_fraction=0.95,
                    release_height_m=0.55, launch_speed_min_mps=5.0, launch_speed_max_mps=13.0,
                    elev_min_rad=math.radians(20.0), elev_max_rad=math.radians(68.0),
                    has_turret=True, turret_min_rad=-3.14, turret_max_rad=3.14,
                    fires_while_moving=fwm, moving_max_speed_mps=3.5, moving_success_fraction=0.90,
                    pieces=("piece",),
                ),),
            )

        pol = _make_policy((BehaviorSpec("score_target", 10, {"min_batch": 1}), BehaviorSpec("collect_stock", 8, {"fill_target": 1})))
        tgt = ScoringTargetSpec(
            "BLUE", "goal.main", (8.0, -1.4, 2.0), (6.8, -1.4),
            mode="ranged", priority=2.0, piece_kinds=("piece",), shoot_zone_min_x_m=2.3,
        )
        # 3 near wing pieces inside moving-shot range + 5 distant centerline pieces + distant source supply.
        stock = (
            StockSeed("w0", "piece", (5.4, 0.0, 0.1), "zone.floor"),
            StockSeed("w1", "piece", (5.4, -1.4, 0.1), "zone.floor"),
            StockSeed("w2", "piece", (5.4, -2.8, 0.1), "zone.floor"),
            StockSeed("c0", "piece", (0.0, 2.0, 0.1), "zone.floor"),
            StockSeed("c1", "piece", (0.0, 1.0, 0.1), "zone.floor"),
            StockSeed("c2", "piece", (0.0, 0.0, 0.1), "zone.floor"),
            StockSeed("c3", "piece", (0.0, -1.0, 0.1), "zone.floor"),
            StockSeed("c4", "piece", (0.0, -2.0, 0.1), "zone.floor"),
        )
        sup = (StaffedSupplySpec("src-blue", "BLUE", "piece", 40, (-7.1, 3.1, 0.12), "zone.floor", interval_s=1.8),)
        scen_fwm = ConceptMatchScenario(
            id="fwm-1", title="FWM", scope="solo",
            robots=(RobotEntry("r1", "BLUE", 1, _ranged_spec(True), pol, (6.8, -1.4), 0.0, preload_ids=("w0",)),),
            stock=stock, piece_radius_m=0.15, piece_mass_kg=0.22,
            graph=CorridorGraph({}, []), scoring_targets={"BLUE": [tgt]}, staffed_supplies=sup,
        )
        scen_stat = replace(
            scen_fwm,
            id="stat-1",
            robots=(RobotEntry("r1", "BLUE", 1, _ranged_spec(False), pol, (6.8, -1.4), 0.0, preload_ids=("w0",)),),
        )
        est_fwm = estimate_expected_solo_score(scen_fwm, "r1", seconds=153.0, season=None)
        est_stat = estimate_expected_solo_score(scen_stat, "r1", seconds=153.0, season=None)
        # Moving shooter clears nearby auto cluster faster and shoots on the move in Teleop vs stationary control.
        self.assertGreater(est_fwm["expectedAutoPiecePts"], est_stat["expectedAutoPiecePts"])
        self.assertGreater(est_fwm["expectedTotalPts"], est_stat["expectedTotalPts"])
        # Still bounded by finite supply transit time (not inflated to infinite floor-centroid rate).
        self.assertLess(est_fwm["expectedTeleopPiecePts"], 75.0)

    def test_effective_pool_filters_incompatible_piece_kinds_with_empty_fallback(self):
        """Catches incompatible piece kinds polluting eligible_stock and biasing travel/pool estimates."""
        spec_alpha = ConceptRobotSpec(
            id="alpha-bot", name="Alpha", frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
            stowed_height_m=0.60, max_height_m=1.20, max_reach_m=0.25, mass_kg=45.0,
            top_speed_mps=4.0, accel_mps2=4.0, rot_rad_s=5.0, capacity=1, transfer_s=0.1,
            inputs=(IntakePortSpec("in", "front", 0.5, 0.1, 0.4, 0.25, pieces=("piece.alpha",)),),
            outputs=(OutputPortSpec("out", "front", "place", 0.4, place_height_min_m=0.2, place_height_max_m=2.0, pieces=("piece.alpha",)),),
        )
        pol = _make_policy((BehaviorSpec("collect_stock", 8, {}),))
        stock = (
            StockSeed("a1", "piece.alpha", (1.0, 0.0, 0.1), "zone.floor"),
            StockSeed("b1", "piece.beta", (6.0, 0.0, 0.1), "zone.floor"),
            StockSeed("b2", "piece.beta", (6.5, 0.0, 0.1), "zone.floor"),
        )
        scen = ConceptMatchScenario(
            id="compat", title="Compat", scope="solo",
            robots=(RobotEntry("r1", "BLUE", 1, spec_alpha, pol, (0.0, 0.0), 0.0),),
            stock=stock, piece_radius_m=0.1, piece_mass_kg=0.2,
            graph=CorridorGraph({}, []), scoring_targets={},
        )
        pool = effective_pool_and_supplies(scen, scen.robots[0], "BLUE")
        self.assertEqual([s.piece_id for s in pool["eligible_stock"]], ["a1"])
        # Control: if field has ZERO compatible stock, falls back to full scenario.stock rather than empty.
        scen_only_beta = replace(scen, stock=stock[1:])
        pool_fb = effective_pool_and_supplies(scen_only_beta, scen_only_beta.robots[0], "BLUE")
        self.assertEqual([s.piece_id for s in pool_fb["eligible_stock"]], ["b1", "b2"])

    def test_primary_lane_picks_nearest_feed_sup_without_averaging_or_stock_fallback(self):
        """Catches feed_sups falling back to floor stock and symmetric stations averaging onto a center obstacle."""
        spec = _dummy_spec()
        pol = _make_policy(())
        left_sup = StaffedSupplySpec("sup-l", "BLUE", "piece", 20, (-6.0, 3.0, 0.1), "zone.floor", interval_s=1.0)
        right_sup = StaffedSupplySpec("sup-r", "BLUE", "piece", 20, (-6.0, -3.0, 0.1), "zone.floor", interval_s=1.0)
        # Floor stock sits very close (0.5 m from target), which must NOT leak when stock_pool=() and feed_sups given.
        close_floor = (StockSeed("f0", "piece", (5.5, 0.0, 0.1), "zone.floor"),)
        scen = ConceptMatchScenario(
            id="sups", title="Sups", scope="solo",
            robots=(RobotEntry("r1", "BLUE", 1, spec, pol, (5.0, 2.5), 0.0),),
            stock=close_floor, piece_radius_m=0.1, piece_mass_kg=0.2,
            graph=CorridorGraph({}, []), scoring_targets={},
            staffed_supplies=(left_sup, right_sup),
        )
        score_xy = (5.0, 2.5)
        _, rt_sups = _primary_lane_and_travel(scen, scen.robots[0], score_xy, (), (left_sup, right_sup))
        # Nearest station is left_sup (-6.0, 3.0), d=11.01 m vs symmetric midpoint (-6.0, 0.0), d=11.28 m.
        expected_min_rt = 2.0 * math.hypot(-6.0 - 5.0, 3.0 - 2.5) / 4.0
        self.assertAlmostEqual(rt_sups, expected_min_rt, delta=0.15)
        # Control: if BOTH stock_pool and feed_sups are empty, fallback reads scenario.stock (near 0.5m).
        _, rt_fallback = _primary_lane_and_travel(scen, scen.robots[0], score_xy, (), ())
        self.assertLess(rt_fallback, 2.0)

    def test_teleop_staged_station_wait_respects_max_uncollected_queue(self):
        """Catches unconditionally adding station wait when staged queue max_uncollected >= 1 already overlaps transit."""
        spec = _dummy_spec(capacity=1)
        pol = _make_policy(())
        tgt = ScoringTargetSpec("BLUE", "g", (2.0, 0.0, 1.0), (2.0, 0.0), mode="place", support_key="g", zone_key="g")
        sup_queued = StaffedSupplySpec("sq", "BLUE", "piece", 30, (-4.0, 0.0, 0.1), "zone.floor", interval_s=2.0, max_uncollected=3)
        sup_unqueued = replace(sup_queued, max_uncollected=0)
        stock = (StockSeed("s0", "piece", (1.0, 0.0, 0.1), "zone.floor"),)
        scen = ConceptMatchScenario(
            id="q", title="Q", scope="solo",
            robots=(RobotEntry("r1", "BLUE", 1, spec, pol, (2.0, 0.0), 0.0),),
            stock=stock, piece_radius_m=0.1, piece_mass_kg=0.2,
            graph=CorridorGraph({}, []), scoring_targets={"BLUE": [tgt]},
            staffed_supplies=(sup_queued,),
        )
        # Base transit is ~3s > interval 2.0s -> queued waits 0.0s extra, while unqueued pays 0.9s extra dwell.
        pcs_q, _ = _teleop_open_pieces_and_cycles(
            scen, scen.robots[0], tgt, spec.output, 100.0, 0.0, 1, 0.5, 0.3, 2.5, 1.35, 2.0,
            stock, (sup_queued,), 1.0, 1, False, prim_cap=1,
        )
        pcs_unq, _ = _teleop_open_pieces_and_cycles(
            scen, scen.robots[0], tgt, spec.output, 100.0, 0.0, 1, 0.5, 0.3, 2.5, 1.35, 2.0,
            stock, (sup_unqueued,), 1.0, 1, False, prim_cap=1,
        )
        self.assertGreater(pcs_q, pcs_unq)

    def test_dual_piece_kind_primary_batch_and_secondary_score(self):
        """Catches dual-piece robots batching full total capacity on primary pieces or ignoring secondary targets."""
        spec_dual = ConceptRobotSpec(
            id="dual-bot", name="Dual", frame_x_m=0.72, frame_y_m=0.72, bumper_m=0.08,
            stowed_height_m=0.60, max_height_m=1.60, max_reach_m=0.25, mass_kg=50.0,
            top_speed_mps=4.2, accel_mps2=4.2, rot_rad_s=5.0, capacity=2, transfer_s=0.1,
            capacity_by_piece=(("piece_a", 1), ("piece_b", 1)),
            inputs=(
                IntakePortSpec("in_a", "front", 0.5, 0.1, 0.4, 0.25, pieces=("piece.piece_a",)),
                IntakePortSpec("in_b", "back", 0.5, 0.1, 0.4, 0.30, pieces=("piece.piece_b",)),
            ),
            outputs=(
                OutputPortSpec("out_a", "front", "place", 0.35, place_height_min_m=0.3, place_height_max_m=2.0, pieces=("piece.piece_a",), lift_rate_mps=1.2),
                OutputPortSpec("out_b", "back", "place", 0.30, place_height_min_m=0.2, place_height_max_m=2.5, pieces=("piece.piece_b",)),
            ),
        )
        pol = _make_policy((BehaviorSpec("score_target", 10, {"min_batch": 2}), BehaviorSpec("collect_stock", 8, {"fill_target": 2})))
        tgt_a = ScoringTargetSpec("BLUE", "goal.a", (3.0, 0.0, 1.4), (2.2, 0.0), mode="place", support_key="goal.a", zone_key="goal.a", priority=5.0, piece_kinds=("piece.piece_a",))
        tgt_b = ScoringTargetSpec("BLUE", "goal.b", (2.5, 1.5, 1.0), (1.8, 1.5), mode="place", support_key="goal.b", zone_key="goal.b", priority=4.0, piece_kinds=("piece.piece_b",))
        sup_a = (StaffedSupplySpec("sup-a", "BLUE", "piece.piece_a", 25, (-5.5, 0.0, 0.1), "zone.floor", interval_s=1.0, max_uncollected=2),)
        stock_a = tuple(StockSeed(f"a{i}", "piece.piece_a", (0.5, 0.0, 0.1), "zone.floor") for i in range(4))
        stock_b = tuple(StockSeed(f"b{i}", "piece.piece_b", (1.2, 1.2, 0.1), "zone.floor") for i in range(6))

        scen_primary_only = ConceptMatchScenario(
            id="dual-p", title="DualP", scope="solo",
            robots=(RobotEntry("r1", "BLUE", 1, spec_dual, pol, (2.2, 0.0), 0.0, preload_ids=("a0", "b0")),),
            stock=stock_a, piece_radius_m=0.1, piece_mass_kg=0.2,
            graph=CorridorGraph({}, []), scoring_targets={"BLUE": [tgt_a]}, staffed_supplies=sup_a,
        )
        scen_with_secondary = replace(
            scen_primary_only,
            id="dual-both",
            stock=stock_a + stock_b,
            scoring_targets={"BLUE": [tgt_a, tgt_b]},
        )
        # Same robot with capacity=2 primary cap (control) would batch 2 piece_a per cycle and score higher.
        spec_batch2 = replace(spec_dual, capacity_by_piece=(("piece_a", 2),))
        scen_batch2 = replace(
            scen_primary_only,
            robots=(RobotEntry("r1", "BLUE", 1, spec_batch2, pol, (2.2, 0.0), 0.0, preload_ids=("a0", "b0")),),
        )
        est_prim1 = estimate_expected_solo_score(scen_primary_only, "r1", seconds=150.0, season=None)
        est_batch2 = estimate_expected_solo_score(scen_batch2, "r1", seconds=150.0, season=None)
        est_dual = estimate_expected_solo_score(scen_with_secondary, "r1", seconds=150.0, season=None)
        # Primary capacity=1 on piece_a limits auto/teleop vs batch=2 control.
        self.assertLess(est_prim1["expectedTotalPts"], est_batch2["expectedTotalPts"])
        # Secondary compatible stock+target yields incremental secondary points on top of primary-only track.
        self.assertGreater(est_dual["expectedTotalPts"], est_prim1["expectedTotalPts"])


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
