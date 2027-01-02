"""Tests for person-fed Supply routing via Route.through, low floor rails and
platform fascia filtering, and stepped-platform level ranks, docking, and climb credit.

Each test names the failure it catches in its docstring and includes a control proving
the check can fail.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
import unittest
from xml.etree.ElementTree import Element, SubElement

from game_model.geometry import read_geometry
from game_model.geometry_types import GeometryKind
from game_model.snapshots import read_snapshot
from game_model.vocab import Alliance

from frc_design_kernel.trials.concept_chutes import find_chute_and_auto_lock
from frc_design_kernel.trials.concept_collision import obb_overlaps_obstacles, prepare_polygon_obstacles
from frc_design_kernel.trials.concept_endgame import EndgamePortSpec, discover_endgame_targets, discover_park_platforms
from frc_design_kernel.trials.concept_endgame_dock import elevated_start_exit_xy, resolve_endgame_dock_clear
from frc_design_kernel.trials.concept_geometry import (
    PolygonObstacle,
    add_field_and_stock_xml,
    extract_polygon_obstacles,
    extract_season_supplies,
)
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_season_env import (
    LOW_FLOOR_RAIL_MAX_Z_M,
    is_platform_fascia_piece,
)
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
)
from frc_design_kernel.trials.corridor_compiler import compile_field_graph, validate_corridor_graph
from frc_design_kernel.trials.corridor_nav import BotEnvelope
from frc_design_kernel.trials.role_types import AreaPolicy, BehaviorSpec, RolePolicy
from frc_design_kernel.trials.spatial_oracle import discover_scoring_targets_from_field

ROOT = Path(__file__).resolve().parent.parent
S_2019 = ROOT / "seasons" / "2019"


def _make_piece(plan, z0: float, z1: float):
    return SimpleNamespace(plan=tuple(plan), band=(float(z0), float(z1)))


def _make_shape(of: str, pieces, *, alliance=Alliance.BLUE, copy: int = 1):
    return SimpleNamespace(of=of, kind=GeometryKind.SHAPE, alliance=alliance, copy=copy, pieces=tuple(pieces))


def _rect(x0: float, x1: float, y0: float, y1: float):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


class RoutedSuppliesAndChutePriorityTests(unittest.TestCase):
    def test_self_station_chute_priority_over_adjacent_wall(self) -> None:
        """Catches find_chute_and_auto_lock picking a larger adjacent wall instead of the
        station's own elevated geometry, and catches a full-height standalone station wall
        stealing a neighboring wall behind another zone. Control: when the station item has
        its own elevated chute piece it selects that piece."""
        boundary = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
        station_elev = _make_shape("thing.alpha-chute", [_make_piece(_rect(8.1, 8.5, 2.8, 3.8), 0.90, 1.50)])
        bigger_neighbor = _make_shape("thing.beta-wall", [_make_piece(_rect(8.1, 8.4, 0.9, 2.7), 0.95, 1.90)])
        field = _SyntheticField([bigger_neighbor, station_elev], boundary=boundary)
        _, chute_top, _, _, chute_w, _ = find_chute_and_auto_lock(
            field, station_elev, Alliance.BLUE, boundary, lambda _it: (8.3, 3.3), season=None,
        )
        self.assertIsNotNone(chute_top)
        self.assertGreaterEqual(chute_top[1], 2.75)
        self.assertLessEqual(chute_w, 1.15)

        # Control: full-height standalone station wall with no elevated window returns None
        # instead of borrowing the adjacent wall at y=1.8.
        tall_station = _make_shape("thing.alpha-wall-station", [_make_piece(_rect(8.2, 8.6, 2.8, 4.0), 0.0, 1.98)])
        field_tall = _SyntheticField([bigger_neighbor, tall_station], boundary=boundary)
        _, tall_top, _, _, _, _ = find_chute_and_auto_lock(
            field_tall, tall_station, Alliance.BLUE, boundary, lambda _it: (8.4, 3.4), season=None,
        )
        self.assertIsNone(tall_top)

    def test_2019_person_fed_supplies_route_to_open_station_lanes(self) -> None:
        """Catches off-field person-fed Supply reserves dropping at the central alliance-station
        centroid behind the central platform or stealing depot-adjacent alliance-wall trim."""
        season = read_snapshot(S_2019 / "snapshot.json")
        field = read_geometry(S_2019 / "field")
        sup_res = extract_season_supplies(season, field)
        staffed = sup_res["staffed_supplies"]
        self.assertEqual(len(staffed), 12)
        for sup in staffed:
            self.assertGreater(abs(sup.drop_xyz[0]), 7.4, f"expected near-wall drop for {sup.supply_id}: {sup.drop_xyz}")
            self.assertGreater(abs(sup.drop_xyz[1]), 2.5, f"drop overlaps platform/depot for {sup.supply_id}: {sup.drop_xyz}")
            self.assertNotIn("depot", sup.area)
        blue_cargo = [s for s in staffed if s.alliance == "BLUE" and s.kind == "piece.cargo"]
        self.assertEqual(len(blue_cargo), 2)
        self.assertGreaterEqual(sum(s.count for s in blue_cargo), 9)
        self.assertEqual({round(s.drop_xyz[1], 1) > 0 for s in blue_cargo}, {True, False})


class LowFloorRailsAndFasciaTests(unittest.TestCase):
    def test_low_floor_rail_excluded_but_taller_curb_kept(self) -> None:
        """Catches ultra-low floor containment rails (<= 0.038 m) blocking corridor/obstacle
        queries or MuJoCo wheel motion. Control: a 0.045 m curb above the threshold is kept."""
        boundary = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
        low_rail = _make_shape("thing.low-rail", [_make_piece(_rect(6.8, 8.0, 1.6, 2.2), 0.003, 0.0286)])
        tall_curb = _make_shape("thing.tall-curb", [_make_piece(_rect(-3.0, -2.5, -1.0, 1.0), 0.0, 0.045)])
        field = _SyntheticField([low_rail, tall_curb], boundary=boundary)
        self.assertEqual(LOW_FLOOR_RAIL_MAX_Z_M, 0.038)
        obs = extract_polygon_obstacles(field)
        keys = [o.key for o in obs]
        self.assertFalse(any("low-rail" in k for k in keys))
        self.assertTrue(any("tall-curb" in k for k in keys))

        xml = Element("mujoco", model="rail-test")
        world = SubElement(xml, "worldbody")
        scen = SimpleNamespace(use_field_obstacles=True, stock=(), piece_radius_m=0.1, piece_mass_kg=0.2,
                               alliance_scoring_targets=lambda _al: (), staffed_supplies=())
        add_field_and_stock_xml(xml, world, field, scen, {})
        gnames = {g.get("name") for g in world.findall("geom")}
        self.assertNotIn("field_0_0", gnames)
        self.assertIn("field_1_0", gnames)

    def test_stepped_platform_thin_fascia_excluded_in_2019(self) -> None:
        """Catches thin vertical fascia strips spanning across adjacent stepped-platform exits
        blocking exit and docking. Control: primary thick platform decks remain solid."""
        field = read_geometry(S_2019 / "field")
        obs = extract_polygon_obstacles(field)
        self.assertFalse(any("depot-rail" in o.key for o in obs))
        l3_obs = [o for o in obs if "hab-level-3" in o.key]
        self.assertEqual(len(l3_obs), 2)  # BLUE and RED main decks only; 6 mm fascia excluded
        for o in l3_obs:
            self.assertGreater(o.bbox[1] - o.bbox[0], 1.0)

        # Synthetic fascia check + control
        deck = _make_piece(_rect(7.0, 8.2, -0.6, 0.6), 0.0, 0.55)
        fascia = _make_piece(_rect(7.0, 7.006, -1.6, 1.6), 0.003, 0.54)
        thick_side = _make_piece(_rect(7.0, 7.12, -1.6, 1.6), 0.0, 0.54)
        plat = _make_shape("thing.step-top", [deck, fascia, thick_side])
        self.assertTrue(is_platform_fascia_piece(plat, fascia))
        self.assertFalse(is_platform_fascia_piece(plat, deck))
        self.assertFalse(is_platform_fascia_piece(plat, thick_side))

    def test_all_season_corridors_valid_for_low_clearance_robot(self) -> None:
        """Catches low-rail or fascia changes regressing corridor validation on any season."""
        env = BotEnvelope(width_m=0.82, upright_height_m=1.10, clearance_m=0.04, max_grade_deg=20.0, speed_mps=4.0)
        for yr in ("2015", "2018", "2019", "2022", "2024", "2025", "2026"):
            sdir = ROOT / "seasons" / yr / "field"
            if not (sdir / "extracted.json").is_file():
                continue
            report = validate_corridor_graph(compile_field_graph(read_geometry(sdir)), env)
            self.assertTrue(report.valid, f"season {yr} corridor invalid: {report}")


class SteppedPlatformRankDockAndCreditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.season = read_snapshot(S_2019 / "snapshot.json")
        cls.field = read_geometry(S_2019 / "field")
        cls.graph = compile_field_graph(cls.field)

    def test_stepped_platform_level_ranks_and_docking(self) -> None:
        """Catches stepped platforms all receiving level_rank=1 and docking corridor checks
        rejecting the platform itself. Control: an external blocker at the dock shifts or fails."""
        eg_map = discover_endgame_targets(self.season, self.field)
        blue = eg_map["BLUE"]
        self.assertEqual([t.level_rank for t in blue], [1, 2, 2, 3])
        self.assertEqual([t.points_by_period["TELEOP"] for t in blue], [3.0, 6.0, 6.0, 12.0])

        prep = prepare_polygon_obstacles(extract_polygon_obstacles(self.field))
        bot = ConceptRobotSpec(
            "b", "B", 0.72, 0.72, 0.08, 0.045, 2.0, 0.35, 50.0, 4.0, 4.5, 5.0, 1, 0.1,
            (IntakePortSpec("in", "front", 0.60, 0.12, 0.8, 0.25, acquire_max_m=0.60, pieces=("piece.cargo",)),),
            (OutputPortSpec("out", "front", "place", 0.35, success_fraction=1.0, place_height_min_m=0.20, place_height_max_m=2.10, pieces=("piece.cargo",)),),
            endgame=EndgamePortSpec(enabled=True, climb_s=2.0, reach_height_m=0.80, climb_periods=("TELEOP",)),
        )
        for tg in blue:
            _, _, ok = resolve_endgame_dock_clear(tg.approach_xy, tg, bot, prep, obb_overlaps_obstacles)
            self.assertTrue(ok, f"expected clear dock for {tg.key} at {tg.approach_xy}")

        # Control: blocking obstacle directly between dock and platform fails the corridor check.
        l3 = blue[-1]
        blocker = PolygonObstacle("thing.blocker none 1", _rect(6.35, 6.85, -0.3, 0.3), 0.0, 0.6)
        blocked_prep = (*prep, *prepare_polygon_obstacles((blocker,)))
        _, _, blocked_ok = resolve_endgame_dock_clear(l3.approach_xy, l3, bot, blocked_prep, obb_overlaps_obstacles)
        self.assertFalse(blocked_ok)

    def test_elevated_start_exit_steers_straight_off_deck(self) -> None:
        """Catches robots starting on a raised deck (>= 0.10 m) turning sideways over either the
        upper deck or a connected lower stepped apron before clearing it with bumper margin.
        Controls: cleared poses past the apron + margin, floor starts, and disconnected decks return None."""
        pk = discover_park_platforms(self.season, self.field)
        exit_xy = elevated_start_exit_xy(pk, "BLUE", (7.65, 1.09), (7.65, 1.09))
        self.assertIsNotNone(exit_xy)
        self.assertLess(exit_xy[0], 5.45)
        self.assertAlmostEqual(exit_xy[1], 1.0874, delta=0.05)
        # Still on connected lower apron (hab-level-1: x=[5.91, 7.04]) and inside 0.55 m margin must stay straight.
        self.assertIsNotNone(elevated_start_exit_xy(pk, "BLUE", (7.65, 1.09), (6.40, 1.09)))
        self.assertIsNotNone(elevated_start_exit_xy(pk, "BLUE", (7.65, 1.09), (5.50, 1.09)))
        # Controls: past lower apron + margin, or starting on the lower deck itself, returns None.
        self.assertIsNone(elevated_start_exit_xy(pk, "BLUE", (7.65, 1.09), (5.20, 1.09)))
        self.assertIsNone(elevated_start_exit_xy(pk, "BLUE", (6.47, 0.0), (6.47, 0.0)))

        # Control: a disconnected lower deck beyond the gap does not extend the exit span.
        synth_pk = {
            "BLUE": (
                {"key": "upper", "z_top": 0.25, "plan": _rect(7.0, 8.2, -0.6, 0.6), "center_xy": (7.6, 0.0)},
                {"key": "far-lower", "z_top": 0.06, "plan": _rect(4.5, 5.5, -1.0, 1.0), "center_xy": (5.0, 0.0)},
            )
        }
        self.assertIsNone(elevated_start_exit_xy(synth_pk, "BLUE", (7.6, 0.0), (6.2, 0.0)))

        # One-shot guard: once a robot clears the apron once, re-entering does not push it back out.
        from frc_design_kernel.trials.concept_endgame_dock import consume_start_exit_xy
        done: set[str] = set()
        self.assertIsNotNone(consume_start_exit_xy(done, "b1", pk, "BLUE", (7.65, 1.09), (6.40, 1.09)))
        self.assertIsNone(consume_start_exit_xy(done, "b1", pk, "BLUE", (7.65, 1.09), (5.20, 1.09)))
        self.assertIsNone(consume_start_exit_xy(done, "b1", pk, "BLUE", (7.65, 1.09), (6.40, 1.09)))

    def test_differential_endgame_approach_staging_and_cross_track_gate(self) -> None:
        """Catches non-holonomic differential robots locking onto endgame_yaw while laterally
        off-axis (causing parallel ping-pong across the platform face) or prematurely triggering
        the stall watchdog while pivoting/staging. Controls: holonomic swerve keeps immediate
        endgame_yaw and bypasses staging; non-endgame score_target keeps normal stall timeout."""
        from frc_design_kernel.trials.ai_targets import desired_port_yaw
        from frc_design_kernel.trials.ai_targets_endgame import follow_waypoints_safe
        from frc_design_kernel.trials.role_ai_helpers import apply_stall_watchdog
        from frc_design_kernel.trials.role_types import EndgameOpportunity, RoleDecision, RoleState, Route, WorldObservation
        from frc_design_kernel.trials.traffic import AgentState, StuckState

        def _mk_entry(dtype: str) -> RobotEntry:
            sp = ConceptRobotSpec(
                dtype, dtype, 0.80, 0.76, 0.08, 0.045, 2.0, 0.35, 50.0, 4.0, 4.5, 5.0, 1, 0.1,
                (IntakePortSpec("in", "front", 0.60, 0.12, 0.8, 0.25, acquire_max_m=0.60, pieces=("piece.cargo",)),),
                (OutputPortSpec("out", "front", "place", 0.35, success_fraction=1.0, place_height_min_m=0.20, place_height_max_m=2.10, pieces=("piece.cargo",)),),
                drive_type=dtype,
                endgame=EndgamePortSpec(enabled=True, climb_s=2.0, reach_height_m=0.80, climb_periods=("TELEOP",)),
            )
            pol = RolePolicy("climber", "nearest", {}, (BehaviorSpec("endgame_climb", 95, {}),), 0.3, 1.0, 0.2, 0.5, 1.0)
            return RobotEntry("b1", "BLUE", 1, sp, pol, (5.5, 0.6), 0.0)

        diff_e, swerve_e = _mk_entry("differential"), _mk_entry("swerve")
        dec = RoleDecision("plat", "drive_to_endgame", "running", "endgame_approach", 1.0, False, "endgame_climb")
        coords = {"plat": (6.589, 0.0)}
        # Off-axis differential returns None instead of locking yaw=0 parallel to the face.
        self.assertIsNone(desired_port_yaw(diff_e, (6.40, 0.55), 0.0, dec, coords, None, diff_e.spec.output, endgame_yaw=0.0))
        # Control: aligned differential and off-axis swerve both retain endgame_yaw=0.0.
        self.assertEqual(desired_port_yaw(diff_e, (6.10, 0.05), 0.0, dec, coords, None, diff_e.spec.output, endgame_yaw=0.0), 0.0)
        self.assertEqual(desired_port_yaw(swerve_e, (6.40, 0.55), 0.0, dec, coords, None, swerve_e.spec.output, endgame_yaw=0.0), 0.0)

        # Off-axis differential near the face steers back (-x) to the staging point instead of forward (+x).
        ag_off = AgentState("b1", 6.40, 0.55, 0.0, 0.0, 0.45)
        vel_stage, _, _, _, _ = follow_waypoints_safe(
            ag_off, 0.0, [(6.589, 0.0)], 0.0, 3.0, (), 1.0, StuckState(6.40, 0.55, 0.0),
            nonholonomic_stage_m=1.15, dock_yaw=0.0,
        )
        self.assertLess(vel_stage[0], -0.2)
        self.assertLess(vel_stage[1], -0.1)
        # Control: holonomic swerve (nonholonomic_stage_m=0.0) steers directly toward dock_xy (+x).
        vel_holo, _, _, _, _ = follow_waypoints_safe(
            ag_off, 0.0, [(6.589, 0.0)], 0.0, 3.0, (), 1.0, StuckState(6.40, 0.55, 0.0),
            nonholonomic_stage_m=0.0, dock_yaw=0.0,
        )
        self.assertGreater(vel_holo[0], 0.0)

        # Stall watchdog grants extended pivot/staging window to endgame_climb (2.5 s does not cool down).
        pol = diff_e.policy
        eg_st = RoleState(active_module="endgame_climb", goal_anchor_id="plat", goal_anchor_xy=(5.45, 0.0), goal_anchor_s=10.0, goal_start_xy=(5.45, 0.0), goal_started_s=10.0)
        obs = WorldObservation(
            now_s=12.5, remaining_s=20.0, phase="TELEOP", enabled=True, pose_xy=(5.45, 0.02),
            distance_m=0.0, safe=True, jammed=False,
            held=(), capacity=1, stock=(), score_target=None,
            endgame_target=EndgameOpportunity("plat", Route("reachable", 1.1, 0.5), False, False, 2.0),
        )
        self.assertEqual(apply_stall_watchdog(pol, eg_st, obs).cooldowns, ())
        # Control: score_target at the same 2.5 s elapsed stall cools down immediately.
        sc_st = RoleState(active_module="score_target", goal_anchor_id="tgt", goal_anchor_xy=(5.45, 0.0), goal_anchor_s=10.0, goal_start_xy=(5.45, 0.0), goal_started_s=10.0)
        self.assertTrue(apply_stall_watchdog(pol, sc_st, obs).cooldowns)

    def test_2019_l1_l2_l3_climb_and_docking_rp_credit_natively(self) -> None:
        """Catches stepped-platform climbs failing to credit L1/L2/L3 points or docking RP
        in the native Referee. Control: idle robots staying off the platforms earn zero climb credit."""
        sup_res = extract_season_supplies(self.season, self.field)
        t_all = discover_scoring_targets_from_field(self.season, self.field, graph=self.graph)
        t_map = {"BLUE": tuple(t for t in t_all if t.alliance == "BLUE"), "RED": tuple(t for t in t_all if t.alliance == "RED")}
        eg_map = discover_endgame_targets(self.season, self.field)
        areas = ["zone.field none 1", "zone.depot blue 1", "zone.depot blue 2", "zone.hab-zone blue 1"]

        def _bot(name: str, reach_h: float, dtype: str, eg: bool) -> ConceptRobotSpec:
            return ConceptRobotSpec(
                name, name, 0.72, 0.72, 0.08, 0.045, 2.0, 0.35, 50.0, 4.0, 4.5, 5.0, 1, 0.1,
                (IntakePortSpec("in", "front", 0.60, 0.12, 0.8, 0.25, acquire_max_m=0.60, pieces=("piece.cargo", "piece.hatch-panel")),),
                (OutputPortSpec("out", "front", "place", 0.35, success_fraction=1.0, place_height_min_m=0.20, place_height_max_m=2.10, pieces=("piece.cargo", "piece.hatch-panel")),),
                drive_type=dtype,
                endgame=EndgamePortSpec(enabled=eg, climb_s=2.0, reach_height_m=reach_h, climb_periods=("TELEOP",)),
            )

        climb_pol = RolePolicy(
            "scorer", "nearest", {a: AreaPolicy(True, 25.0, 20.0) for a in areas},
            (BehaviorSpec("score_target", 70, {}), BehaviorSpec("collect_stock", 50, {}), BehaviorSpec("endgame_climb", 95, {"start_s": 120.0})),
            0.3, 1.0, 0.2, 0.5, 1.0,
        )
        idle_pol = RolePolicy("idle", "nearest", {}, (), 0.5, 1.0, 0.2, 0.5, 1.0)
        robots = (
            RobotEntry("b1", "BLUE", 1, _bot("l3", 0.80, "swerve", True), climb_pol, (6.47, 0.0), 3.1416),
            RobotEntry("b2", "BLUE", 2, _bot("l2", 0.45, "differential", True), climb_pol, (7.65, 1.09), 3.1416),
            RobotEntry("b3", "BLUE", 3, _bot("l1", 0.20, "swerve", True), climb_pol, (6.47, -1.1), 3.1416),
            RobotEntry("r1", "RED", 1, _bot("r", 0.20, "swerve", False), idle_pol, (-6.47, 0.0), 0.0),
            RobotEntry("r2", "RED", 2, _bot("r", 0.20, "swerve", False), idle_pol, (-7.65, 1.09), 0.0),
            RobotEntry("r3", "RED", 3, _bot("r", 0.20, "swerve", False), idle_pol, (-6.47, -1.1), 0.0),
        )
        scen = ConceptMatchScenario(
            "hab-l123", "HAB", "concept", robots, sup_res["stock"], 0.18, 0.22, self.graph, t_map, eg_map,
            staffed_supplies=sup_res["staffed_supplies"],
        )
        res = run_kinematic_concept_match(self.season, self.field, scen, seconds=None, save_frames=False)
        blue = res["nativeOutcome"]["readings"][0]["score"]["alliances"]["BLUE"]
        red = res["nativeOutcome"]["readings"][0]["score"]["alliances"]["RED"]
        blue_rows = {ln["row"]: ln["amount"]["si"] for ln in blue["lines"]}
        self.assertEqual(blue_rows.get("award.hab-climb-1"), 3.0)
        self.assertEqual(blue_rows.get("award.hab-climb-2"), 6.0)
        self.assertEqual(blue_rows.get("award.hab-climb-3"), 12.0)
        self.assertEqual(blue_rows.get("award.hab-docking-rp"), 1.0)
        self.assertEqual(res["liveViolations"], [])

        # Control: non-climbing RED alliance earns zero climb awards and zero docking RP.
        red_rows = {ln["row"] for ln in red["lines"]}
        self.assertFalse(any("hab-climb" in r or "hab-docking" in r for r in red_rows))


class _SyntheticField:
    def __init__(self, items, boundary=()):
        self.items = tuple(items)
        self.boundary = tuple(boundary)


if __name__ == "__main__":
    unittest.main()
