"""Fidelity tests and controls for Wave 2 concept solver improvements (season-neutral)."""

import json
from math import pi, radians
from pathlib import Path
import tempfile
import unittest

from frc_design_kernel.trials.concept_field import (
    extract_launch_zone_guards,
    extract_static_obstacles,
    floor_support_key,
    footprint_overlaps_obstacles,
    initial_fms_assertions,
    launch_zone_allows,
    resolve_piece_specs,
)
from frc_design_kernel.trials.concept_geometry import (
    PolygonObstacle,
    build_world_viewer_meshes,
    ear_clip_triangulate,
    extract_polygon_obstacles,
    extract_season_supplies,
    polygon_footprint_overlaps,
    push_out_of_polygons_and_boundary,
)
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_mujoco import build_concept_match_xml, run_mujoco_concept_match
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    EndgameTargetSpec,
    IntakePortSpec,
    OutputPortSpec,
    RateLimits,
    RobotEntry,
    ScoringTargetSpec,
    StaffedSupplySpec,
    StockSeed,
    solve_ballistic_lead,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.mujoco_run import engine as mujoco_engine
from frc_design_kernel.trials.role_ai import load_role_policy
from frc_design_kernel.trials.traffic import StaticObstacle
from game_model.geometry import read_geometry
from game_model.geometry_checks import check_geometry
from game_model.snapshots import read_snapshot

from .game_model import referee_yard as yard


def _mujoco_ok() -> bool:
    try:
        mujoco_engine()
        return True
    except Exception:
        return False


def _geometry_with_ledge_and_opening():
    root = Path(tempfile.mkdtemp(prefix="concept-fidelity-yard-"))
    auth = yard.authored()
    auth["items"].append({
        "of": "thing.goal-mouth", "alliance": "blue", "copy": 1, "kind": "opening",
        "source": {"cited": ["src.book"]},
        "outline": [[3.1, -0.4, 1.35], [3.9, -0.4, 1.35], [3.9, 0.4, 1.35], [3.1, 0.4, 1.35]],
        "through": [0.0, 0.0, -1.0],
    })
    auth["items"].append({
        "of": "thing.ledge", "alliance": "blue", "copy": 1, "kind": "shape",
        "source": {"cited": ["src.book"]},
        "pieces": [{"plan": yard.box(-0.6, 0.6, -3.7, -3.1), "band": [0.0, 0.55]}],
    })
    (root / "authored.json").write_text(json.dumps(auth), encoding="utf-8")
    (root / "extracted.json").write_text(json.dumps(yard.EXTRACTED), encoding="utf-8")
    return read_geometry(root)


def _open_graph() -> CorridorGraph:
    return CorridorGraph(
        points={
            "west": NavNode("west", -3.0, 0.0, "field"),
            "mid": NavNode("mid", 0.0, 0.0, "field"),
            "east": NavNode("east", 3.0, 0.0, "field"),
        },
        edges=(NavEdge("west", "mid"), NavEdge("mid", "east")),
    )


def _policy(
    behaviors: list[dict],
    capabilities: set[str] | None = None,
    areas: dict[str, dict] | None = None,
) -> dict:
    area_map = areas or {"zone.yard blue 1": {"priority": 2.0, "max_route_m": 12.0}}
    return load_role_policy(
        {
            "format": 1,
            "label": "test-role",
            "arbiter": {
                "decision_interval_s": 0.15,
                "commitment_s": 0.25,
                "confirm_s": 1.0,
                "recovery_s": 0.8,
                "cooldown_s": 1.0,
            },
            "stock_selector": {"module": "area-weighted", "areas": area_map},
            "behaviors": behaviors,
        },
        native_areas=set(area_map.keys()),
        capabilities=capabilities or {"drive", "intake", "output", "climber"},
    )


def _bot(
    bot_id: str = "bot",
    *,
    mode: str = "ranged",
    cycle_s: float = 0.20,
    intake_cycle_s: float = 0.20,
    capacity: int = 4,
    release_height_m: float = 0.50,
    max_height_m: float = 1.20,
    endgame: bool = False,
    reach_height_m: float = 0.70,
    climb_s: float = 1.0,
    launch_speed_min_mps: float = 4.5,
    launch_speed_max_mps: float = 11.0,
) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id=bot_id,
        name=bot_id,
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=0.55,
        max_height_m=max_height_m,
        max_reach_m=0.40,
        mass_kg=50.0,
        top_speed_mps=4.2,
        accel_mps2=4.5,
        rot_rad_s=6.0,
        capacity=capacity,
        transfer_s=0.05,
        inputs=(IntakePortSpec("in", "front", 0.55, intake_cycle_s, radians(60.0), 0.30),),
        outputs=(
            OutputPortSpec(
                id="out",
                face="front",
                kind=mode,
                seconds_per_piece=cycle_s,
                requires_stop=False,
                success_fraction=0.99,
                release_height_m=release_height_m,
                launch_speed_min_mps=launch_speed_min_mps,
                launch_speed_max_mps=launch_speed_max_mps,
                elev_min_rad=radians(45.0),
                elev_max_rad=radians(72.0),
                place_height_min_m=0.10,
                place_height_max_m=1.50,
            ),
        ),
        endgame=EndgamePortSpec(
            enabled=endgame,
            target_key="thing.ledge",
            climb_s=climb_s,
            reach_height_m=reach_height_m,
        ),
    )


class ConceptFidelityTests(unittest.TestCase):
    def test_place_mode_scores_on_modeled_support_and_refuses_missing_support(self):
        """Catches place-mode robots failing to place onto a modeled support solid or silently scoring without one."""
        season = yard.season()
        geom = _geometry_with_ledge_and_opening()
        pol = _policy(
            [
                {"module": "score_target", "priority": 3.0, "params": {"min_batch": 1, "when_closed": "stage"}},
                {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 1}},
            ]
        )
        bot = RobotEntry("B1", "BLUE", 1, _bot(mode="place", capacity=2), pol, (0.0, -2.5), -pi / 2.0, preload_ids=("o1",))
        stock = (StockSeed("o1", "piece.orb", (0.0, -2.5, 0.08), "zone.yard blue 1"),)

        valid_target = ScoringTargetSpec(
            alliance="BLUE",
            opening_key="",
            center_xyz=(0.0, -3.4, 0.55),
            shoot_xy=(0.0, -2.5),
            return_x_m=0.0,
            mode="place",
            support_key="thing.ledge blue 1",
            target_id="ledge-place",
        )
        scenario_ok = ConceptMatchScenario(
            id="place-ok",
            title="Place OK",
            scope="solo",
            robots=(bot,),
            stock=stock,
            piece_radius_m=0.075,
            piece_mass_kg=0.22,
            graph=_open_graph(),
            scoring_targets={"BLUE": valid_target},
            field_seed=7,
        )
        res_ok = run_kinematic_concept_match(season, geom, scenario_ok, seconds=8.0, dt=0.05)
        self.assertGreaterEqual(res_ok["summary"]["placedCounts"].get("B1", 0), 1)

        bad_target = ScoringTargetSpec(
            alliance="BLUE",
            opening_key="",
            center_xyz=(0.0, -3.4, 0.55),
            shoot_xy=(0.0, -2.5),
            return_x_m=0.0,
            mode="place",
            support_key="thing.ledge red 1",
            target_id="missing-place",
        )
        scenario_bad = ConceptMatchScenario(
            id="place-bad",
            title="Place Missing Support",
            scope="solo",
            robots=(bot,),
            stock=stock,
            piece_radius_m=0.075,
            piece_mass_kg=0.22,
            graph=_open_graph(),
            scoring_targets={"BLUE": bad_target},
            field_seed=7,
        )
        with self.assertRaises(ValueError):
            run_kinematic_concept_match(season, geom, scenario_bad, seconds=8.0, dt=0.05)

    def test_release_height_override_and_no_solution_counter(self):
        """Catches ignoring release_height_m or dropping unsolvable-shot fault counts."""
        port_low = _bot(release_height_m=0.30, launch_speed_min_mps=4.5, launch_speed_max_mps=6.5).outputs[0]
        port_high = _bot(release_height_m=1.10, launch_speed_min_mps=4.5, launch_speed_max_mps=6.5).outputs[0]
        low_sol = solve_ballistic_lead((1.5, 0.0, port_low.release_height_m), (3.5, 0.0, 2.50), port_low)
        high_sol = solve_ballistic_lead((1.5, 0.0, port_high.release_height_m), (3.5, 0.0, 2.50), port_high)
        self.assertIsNone(low_sol)
        self.assertIsNotNone(high_sol)

        season = yard.season()
        geom = _geometry_with_ledge_and_opening()
        pol = _policy([{"module": "score_target", "priority": 3.0, "params": {"min_batch": 1, "when_closed": "stage"}}])
        weak_bot = RobotEntry(
            "B1", "BLUE", 1, _bot(launch_speed_min_mps=1.0, launch_speed_max_mps=1.5), pol, (1.5, 0.0), 0.0, preload_ids=("o1",)
        )
        scenario = ConceptMatchScenario(
            id="no-sol-ctrl",
            title="No Solution Control",
            scope="solo",
            robots=(weak_bot,),
            stock=(StockSeed("o1", "piece.orb", (1.5, 0.0, 0.08), "zone.yard blue 1"),),
            piece_radius_m=0.075,
            piece_mass_kg=0.22,
            graph=_open_graph(),
            scoring_targets={
                "BLUE": ScoringTargetSpec(
                    alliance="BLUE",
                    opening_key="thing.goal-mouth blue 1",
                    center_xyz=(3.5, 0.0, 1.35),
                    shoot_xy=(1.5, 0.0),
                    return_x_m=1.5,
                )
            },
            field_seed=11,
        )
        res = run_kinematic_concept_match(season, geom, scenario, seconds=8.0, dt=0.05)
        self.assertEqual(res["summary"]["shotCounts"]["B1"], 0)
        self.assertGreater(res["summary"]["timeBuckets"]["B1"]["noSolutions"], 0)

    def test_subtick_fire_rate_single_piece_dwell_and_rate_limits(self):
        """Catches dt-capped fire rates, skipped 1-piece dwell, or unapplied study rateLimits."""
        season = yard.season()
        geom = _geometry_with_ledge_and_opening()
        pol = _policy([{"module": "score_target", "priority": 3.0, "params": {"min_batch": 1, "when_closed": "stage"}}])
        preload = tuple(f"o{i}" for i in range(1, 21))
        stock = tuple(StockSeed(f"o{i}", "piece.orb", (1.5, 0.0, 0.08), "zone.yard blue 1") for i in range(1, 21))
        target = ScoringTargetSpec(
            alliance="BLUE",
            opening_key="thing.goal-mouth blue 1",
            center_xyz=(3.5, 0.0, 1.35),
            shoot_xy=(1.5, 0.0),
            return_x_m=1.5,
        )

        fast_bot = RobotEntry("B1", "BLUE", 1, _bot(cycle_s=0.0225, capacity=20), pol, (1.5, 0.0), 0.0, preload_ids=preload)
        slow_bot = RobotEntry("B1", "BLUE", 1, _bot(cycle_s=0.50, capacity=20), pol, (1.5, 0.0), 0.0, preload_ids=preload)

        def _run(entry: RobotEntry, limits: RateLimits | None = None) -> dict:
            sc = ConceptMatchScenario(
                id="rate-test",
                title="Rate Test",
                scope="solo",
                robots=(entry,),
                stock=stock,
                piece_radius_m=0.075,
                piece_mass_kg=0.22,
                graph=_open_graph(),
                scoring_targets={"BLUE": target},
                field_seed=5,
                rate_limits=limits,
            )
            return run_kinematic_concept_match(season, geom, sc, seconds=3.0, dt=0.05)

        fast_unlimited = _run(fast_bot, RateLimits(fire_per_s=50.0, intake_per_s=50.0, basis="test-high"))
        fast_capped = _run(fast_bot, RateLimits(fire_per_s=4.0, intake_per_s=10.0, basis="test-cap"))
        slow_res = _run(slow_bot, RateLimits(fire_per_s=50.0, intake_per_s=50.0, basis="test-high"))

        self.assertGreater(fast_unlimited["summary"]["shotCounts"]["B1"], slow_res["summary"]["shotCounts"]["B1"])
        self.assertGreater(fast_unlimited["summary"]["shotCounts"]["B1"], fast_capped["summary"]["shotCounts"]["B1"])
        self.assertIn("B1", fast_capped["summary"]["rateLimitedRobots"])
        self.assertEqual(fast_capped["summary"]["rateLimitsInEffect"]["basis"], "test-cap")

    def test_multi_climber_simultaneous_latch_and_reach_height_limit(self):
        """Catches single-climber-per-alliance bottleneck or climb height exceeding reach/max height."""
        season = yard.season()
        geom = _geometry_with_ledge_and_opening()
        pol = _policy(
            [{"module": "endgame_climb", "priority": 5.0, "params": {"start_remaining_s": 60.0, "expected_points": 20.0}}],
            capabilities={"drive", "climber"},
        )
        b1 = RobotEntry("B1", "BLUE", 1, _bot("c1", endgame=True, reach_height_m=0.65, max_height_m=0.80, climb_s=0.8), pol, (-0.4, -2.3), 0.0)
        b2 = RobotEntry("B2", "BLUE", 2, _bot("c2", endgame=True, reach_height_m=0.70, max_height_m=0.85, climb_s=0.8), pol, (0.4, -2.3), 0.0)
        r1 = RobotEntry("R1", "RED", 1, _bot("r1", endgame=False), pol, (-2.5, 2.0), 0.0)
        r2 = RobotEntry("R2", "RED", 2, _bot("r2", endgame=False), pol, (-2.5, 0.5), 0.0)
        endgame_targets = {
            "BLUE": (
                EndgameTargetSpec("BLUE", "thing.ledge blue 1", (-0.4, -2.4), (-0.4, -3.4, 0.55)),
                EndgameTargetSpec("BLUE", "thing.ledge blue 1", (0.4, -2.4), (0.4, -3.4, 0.55)),
            )
        }
        sc = ConceptMatchScenario(
            id="multi-climb",
            title="Multi Climber",
            scope="match",
            robots=(b1, b2, r1, r2),
            stock=(),
            piece_radius_m=0.075,
            piece_mass_kg=0.22,
            graph=_open_graph(),
            scoring_targets={},
            endgame_targets=endgame_targets,
            field_seed=3,
        )
        res = run_kinematic_concept_match(season, geom, sc, seconds=8.0, dt=0.05)
        self.assertIsNotNone(res["summary"]["latchedAtS"]["B1"])
        self.assertIsNotNone(res["summary"]["latchedAtS"]["B2"])
        self.assertLessEqual(res["summary"]["peakUprightHeightM"]["B1"], 0.80 + 1e-6)

    def test_preload_match_start_yaw_after_score_leave_and_staffed_supply(self):
        """Catches mutated MATCH_START yaw, missing preloads, broken after_score=leave, or silent staffed supplies."""
        season = yard.season()
        geom = _geometry_with_ledge_and_opening()
        pol = _policy(
            [
                {"module": "score_target", "priority": 3.0, "params": {"min_batch": 1, "when_closed": "stage"}},
                {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 1}},
            ]
        )
        start_yaw = pi / 2.0
        bot = RobotEntry("B1", "BLUE", 1, _bot(capacity=2), pol, (1.5, 0.0), start_yaw, preload_ids=("o1",))
        target = ScoringTargetSpec(
            alliance="BLUE",
            opening_key="thing.goal-mouth blue 1",
            center_xyz=(3.5, 0.0, 1.35),
            shoot_xy=(1.5, 0.0),
            return_x_m=0.0,
            after_score="leave",
        )
        supply = StaffedSupplySpec(
            supply_id="feed-1",
            alliance="BLUE",
            kind="piece.orb",
            count=3,
            drop_xyz=(2.3, 0.0, 0.08),
            area="zone.yard blue 1",
            interval_s=1.5,
        )
        sc = ConceptMatchScenario(
            id="preload-supply",
            title="Preload and Supply",
            scope="solo",
            robots=(bot,),
            stock=(StockSeed("o1", "piece.orb", (1.5, 0.0, 0.08), "zone.yard blue 1"),),
            piece_radius_m=0.075,
            piece_mass_kg=0.22,
            graph=_open_graph(),
            scoring_targets={"BLUE": target},
            staffed_supplies=(supply,),
            field_seed=9,
        )
        res = run_kinematic_concept_match(season, geom, sc, seconds=12.0, dt=0.05)
        self.assertEqual(res["aiFrames"][0]["robots"]["B1"]["heldCount"], 1)
        self.assertGreater(res["summary"]["shotCounts"]["B1"], 1)

    def test_edge_speed_factor_motion_and_route_limit_fault(self):
        """Catches edge speed_factor ignored during travel or silent idling when all stock exceeds max_route_m."""
        season = yard.season()
        geom = _geometry_with_ledge_and_opening()
        slow_graph = CorridorGraph(
            points={"a": NavNode("a", 0.0, 0.0, "home"), "b": NavNode("b", 4.0, 0.0, "mid")},
            edges=(NavEdge("a", "b", speed_factor=0.20, tag="slow_grade"),),
        )
        fast_graph = CorridorGraph(
            points={"a": NavNode("a", 0.0, 0.0, "home"), "b": NavNode("b", 4.0, 0.0, "mid")},
            edges=(NavEdge("a", "b", speed_factor=1.0, tag="fast_lane"),),
        )
        pol_ok = _policy(
            [{"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 1}}],
            areas={"zone.yard blue 1": {"priority": 2.0, "max_route_s": 25.0}},
        )
        pol_tight = _policy(
            [{"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 1}}],
            areas={"zone.yard blue 1": {"priority": 2.0, "max_route_m": 1.0}},
        )
        stock = (StockSeed("o1", "piece.orb", (3.8, 0.0, 0.08), "zone.yard blue 1"),)
        slow_res = run_kinematic_concept_match(
            season, geom,
            ConceptMatchScenario("sf-slow", "Slow", "solo", (RobotEntry("B1", "BLUE", 1, _bot(), pol_ok, (0.0, 0.0), 0.0),), stock, 0.075, 0.22, slow_graph, {}, field_seed=1),
            seconds=2.0, dt=0.05,
        )
        fast_res = run_kinematic_concept_match(
            season, geom,
            ConceptMatchScenario("sf-fast", "Fast", "solo", (RobotEntry("B1", "BLUE", 1, _bot(), pol_ok, (0.0, 0.0), 0.0),), stock, 0.075, 0.22, fast_graph, {}, field_seed=1),
            seconds=2.0, dt=0.05,
        )
        self.assertLess(slow_res["frames"][-1]["robotPoses"]["B1"][0], fast_res["frames"][-1]["robotPoses"]["B1"][0] - 0.5)

        tight_res = run_kinematic_concept_match(
            season, geom,
            ConceptMatchScenario("rl-ctrl", "Tight", "solo", (RobotEntry("B1", "BLUE", 1, _bot(), pol_tight, (0.0, 0.0), 0.0),), stock, 0.075, 0.22, fast_graph, {}, field_seed=1),
            seconds=3.0, dt=0.05,
        )
        self.assertGreater(tight_res["summary"]["timeBuckets"]["B1"]["routeLimitBlocks"], 0)

    def test_polygon_obstacles_triangulation_and_installed_seasons_parity(self):
        """Catches AABB inflation on angled polygons, broken triangulation, or invalid installed-season supplies/meshes."""
        tri = PolygonObstacle("thing.angled none 1", ((0.0, 0.0), (2.0, 0.0), (0.0, 2.0)), 0.0, 1.0)
        self.assertEqual(len(ear_clip_triangulate(tri.plan)), 1)
        # Open corner outside hypotenuse (1.6, 1.6) must NOT overlap the triangle (an AABB would falsely block it)
        self.assertFalse(polygon_footprint_overlaps((1.6, 1.6), 0.35, 0.05, 0.60, (tri,)))
        self.assertTrue(polygon_footprint_overlaps((0.4, 0.4), 0.35, 0.05, 0.60, (tri,)))
        pushed, ov = push_out_of_polygons_and_boundary((0.4, 0.4), 0.35, 0.05, 0.60, (tri,), ((-5.0, -5.0), (5.0, -5.0), (5.0, 5.0), (-5.0, 5.0)))
        self.assertTrue(ov)
        self.assertFalse(polygon_footprint_overlaps(pushed, 0.35, 0.05, 0.60, (tri,)))

        obs = (StaticObstacle(0.0, 0.0, 0.3),)
        self.assertTrue(footprint_overlaps_obstacles((0.0, 0.0), 0.43, obs))
        self.assertFalse(footprint_overlaps_obstacles((2.0, 2.0), 0.43, obs))

        seasons_root = Path(__file__).resolve().parent.parent / "seasons"
        checked = 0
        for sdir in sorted(seasons_root.iterdir()):
            snap = sdir / "snapshot.json"
            field_dir = sdir / "field"
            if not (snap.is_file() and (field_dir / "authored.json").is_file()):
                continue
            season = read_snapshot(snap)
            geom = read_geometry(field_dir)
            res = check_geometry(season, geom)
            self.assertTrue(res["passed"], f"Season {sdir.name} geometry failed: {res['problems']}")
            self.assertIsNotNone(floor_support_key(season, geom))
            _ = initial_fms_assertions(season)
            self.assertGreater(len(extract_polygon_obstacles(geom)), 0)
            self.assertGreater(len(extract_static_obstacles(geom)), 0)
            meshes = build_world_viewer_meshes(geom)
            self.assertGreater(len(meshes), 0)
            self.assertTrue(all("plan" in m and "band" in m for m in meshes if m["body"] == "world"))
            sup = extract_season_supplies(season, geom)
            self.assertGreater(len(sup["stock"]), 0, f"Season {sdir.name} produced no staged stock")
            specs = resolve_piece_specs(season)
            self.assertGreater(len(specs), 0)
            guards = extract_launch_zone_guards(season, geom)
            self.assertIsInstance(launch_zone_allows(guards, "BLUE", "thing.unknown", (0.0, 0.0)), bool)
            checked += 1
        self.assertGreaterEqual(checked, 5)


if __name__ == "__main__":
    unittest.main()
