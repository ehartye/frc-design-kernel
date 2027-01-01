"""Season-neutral tests for passive-structure recirculation, central 4-quadrant returns, and solo-audit checks."""

from __future__ import annotations

from dataclasses import replace
import random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from game_model.base import Document, Source
from game_model.field import Piece, Thing
from game_model.pieces import Route
from game_model.quantities import Count
from game_model.vocab import Belonging, Blank, ThingKind
from game_model.vocab_docs import Coverage, DocKind, SourceKind

from frc_design_kernel.trials.ai_observation_stock import _collect_stock_candidates
from frc_design_kernel.trials.concept_geometry import PolygonObstacle, point_in_polygon
from frc_design_kernel.trials.concept_human_transport import intuit_after_score_by_opening
from frc_design_kernel.trials.concept_kinematic_ports import _finish_piece
from frc_design_kernel.trials.concept_lead_aim import try_release_ranged_shot
from frc_design_kernel.trials.concept_mujoco_watcher import OpeningPassageWatcher
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.role_ai import load_role_policy
from frc_design_kernel.trials.solo_audit import estimate_expected_solo_score
from frc_design_kernel.trials.solo_audit_checks import _check_expected_explained


class _FakeSeason:
    def __init__(self, routes: tuple = (), things: tuple = ()):
        self._routes = routes
        self._things = things

    def of_type(self, cls):
        if cls is Route:
            return self._routes
        if cls is Thing:
            return self._things
        return ()


class _FakeOpeningField:
    def __init__(self, geo):
        self._geo = geo

    def item(self, of, alliance, copy):
        if (of, alliance, copy) == ("thing.central-open", Blank.NOT_APPLICABLE, 1):
            return self._geo
        return None


def _make_robot_spec(
    *,
    cap: int = 12,
    fires_while_moving: bool = False,
    has_turret: bool = False,
    requires_stop: bool = False,
    intake_s: float = 0.25,
    fire_s: float = 0.20,
) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="bot-test",
        name="Bot Test",
        frame_x_m=0.68,
        frame_y_m=0.68,
        bumper_m=0.08,
        stowed_height_m=0.50,
        max_height_m=1.10,
        max_reach_m=0.25,
        mass_kg=45.0,
        top_speed_mps=4.5,
        accel_mps2=4.5,
        rot_rad_s=4.5,
        capacity=cap,
        transfer_s=0.10,
        inputs=(
            IntakePortSpec(
                id="in",
                face="front",
                width_m=0.55,
                extension_m=0.16,
                heading_tol_rad=0.7,
                seconds_per_piece=intake_s,
                requires_stop=False,
                pieces=("piece.orb",),
            ),
        ),
        outputs=(
            OutputPortSpec(
                id="out",
                face="front",
                kind="ranged",
                seconds_per_piece=fire_s,
                requires_stop=requires_stop,
                fires_while_moving=fires_while_moving,
                has_turret=has_turret,
                success_fraction=0.90,
                moving_success_fraction=0.80,
                release_height_m=0.60,
                launch_speed_min_mps=4.0,
                launch_speed_max_mps=11.0,
                elev_min_rad=0.5,
                elev_max_rad=1.4,
                aim_tol_rad=0.25,
                pieces=("piece.orb",),
            ),
        ),
    )


def _make_solo_scenario(
    *,
    cap: int = 12,
    stock_n: int = 36,
    after_score: str = "return",
    fires_while_moving: bool = False,
    has_turret: bool = False,
    requires_stop: bool = False,
    areas: dict | None = None,
) -> ConceptMatchScenario:
    area_cfg = areas if areas is not None else {"zone.mid none 1": {"priority": 2.0, "max_route_m": 25.0}}
    pol = load_role_policy(
        {
            "format": 1,
            "behaviors": [
                {"module": "score_target", "priority": 3.0, "params": {"min_batch": min(cap, 8)}},
                {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": cap}},
            ],
            "stock_selector": {"module": "nearest", "areas": area_cfg},
        },
        native_areas=tuple(area_cfg.keys()),
    )
    spec = _make_robot_spec(
        cap=cap,
        fires_while_moving=fires_while_moving,
        has_turret=has_turret,
        requires_stop=requires_stop,
    )
    entry = RobotEntry("B1", "BLUE", 1, spec, pol, (-4.0, 0.0), 0.0)
    tgt = ScoringTargetSpec("BLUE", "thing.goal none 1", (0.0, 0.0, 2.0), (-3.0, 0.0), after_score=after_score)
    stock = tuple(
        StockSeed(f"p{i}", "piece.orb", (-2.0 + 0.1 * (i % 6), -1.0 + 0.2 * (i // 6), 0.10), "zone.mid none 1")
        for i in range(stock_n)
    )
    graph = CorridorGraph(
        {"a": NavNode("a", -4.0, 0.0), "b": NavNode("b", -1.5, 0.0)},
        (NavEdge("a", "b", tag="flat"),),
    )
    return ConceptMatchScenario(
        id="recirc-solo",
        title="Recirc Solo",
        scope="solo",
        bounds_xy=(-8.0, 8.0, -4.0, 4.0),
        graph=graph,
        robots=(entry,),
        stock=stock,
        scoring_targets={"BLUE": (tgt,)},
        piece_radius_m=0.09,
        piece_mass_kg=0.22,
    )


class PassiveStructureRecirculationTests(unittest.TestCase):
    """Tests for passive-structure Route -> part_of opening return intuition."""

    def test_passive_structure_route_propagates_return_across_two_part_of_hops(self) -> None:
        """Catches passive-structure return routes failing to mark nested part_of entry openings as 'return'."""
        doc = Document(id="doc.test", label="Synthetic Doc", kind=DocKind.MANUAL, version="1", issued=Blank.NOT_STATED)
        src = Source(id="src.test", label="Test Rule", key="T1", kind=SourceKind.NUMBERED_RULE, document=doc, page=1, quote="Synthetic test rule.", coverage=Coverage.COVERED)
        field_place = SimpleNamespace(id="thing.field", kind=ThingKind.FIELD)

        def _thing(tid: str, label: str, kind: ThingKind, part_of: tuple = ()) -> Thing:
            return Thing(
                id=tid, label=label, sources=(src,), term=Blank.NOT_STATED,
                kind=kind, belongs=Belonging.SHARED, copies=Count(1), part_of=part_of,
            )

        goal = _thing("thing.goal", "Goal", ThingKind.FIXED_STRUCTURE)
        sub_funnel = _thing("thing.funnel", "Funnel", ThingKind.MOVING_STRUCTURE, part_of=(goal,))
        entry_open = _thing("thing.entry-open", "Entry", ThingKind.FIXED_STRUCTURE, part_of=(sub_funnel,))
        chute = _thing("thing.chute", "Chute", ThingKind.FIXED_STRUCTURE)
        dead_open = _thing("thing.dead-open", "Dead", ThingKind.FIXED_STRUCTURE)
        off_field = SimpleNamespace(id="zone.off-field", kind=None)
        orb = SimpleNamespace(id="piece.orb")
        # Return route: passive structure -> field, moved by passive structure (no rt.through entry).
        rt_return = SimpleNamespace(
            from_place=goal,
            to_place=field_place,
            moved_by=chute,
            through=(),
            pieces=(orb,),
        )
        # Failing control: route through dead_open terminates off-field with no person origin -> must stay "leave".
        rt_leave = SimpleNamespace(
            from_place=dead_open,
            to_place=off_field,
            moved_by=chute,
            through=(dead_open,),
            pieces=(orb,),
        )
        season = _FakeSeason(routes=(rt_return, rt_leave), things=(goal, sub_funnel, entry_open, chute, dead_open))
        field = SimpleNamespace(boundary=((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0)), items=())
        res = intuit_after_score_by_opening(season, field, ())
        self.assertEqual(res.get(("thing.goal", "BLUE")), "return")
        self.assertEqual(res.get(("thing.funnel", "RED")), "return")
        self.assertEqual(res.get(("thing.entry-open", "BLUE")), "return")
        self.assertEqual(res.get(("thing.entry-open", "NONE")), "return")
        # Control: non-returning structure keeps "leave".
        self.assertEqual(res.get(("thing.dead-open", "BLUE")), "leave")
        self.assertEqual(res.get(("thing.dead-open", "RED")), "leave")


class CentralGoalReturnAndVisibilityTests(unittest.TestCase):
    """Tests for 4-quadrant obstacle-safe central return and own-alliance cross-midline visibility."""

    def test_kinematic_central_return_cycles_quadrants_and_pushes_outside_obstacle(self) -> None:
        """Catches central-goal kinematic returns stacking on one side or spawning inside solid goal obstacles."""
        center_box = PolygonObstacle(
            "thing.central-base none 1",
            ((-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5)),
            0.0,
            2.0,
        )
        boundary = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
        st = {
            "rng": random.Random(7),
            "stock_pos": [[0.0, 0.0, 0.09] for _ in range(4)],
            "in_flight": set(),
            "flights": [],
            "polygons": (center_box,),
            "boundary_xy": boundary,
        }
        expected_signs = ((1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0))
        for idx, (qx, qy) in enumerate(expected_signs):
            fl = {"after_score": "return", "return_x": 0.0, "center_xy": (0.0, 0.0), "return_y_band": (-1.1, 1.1)}
            _finish_piece(fl, idx, st, 0.09, 1.0)
            roll = st["flights"][-1]
            sx, sy = roll["start_xy"]
            ex, ey = roll["land_xy"]
            self.assertGreater(sx * qx, 0.0)
            self.assertGreater(sy * qy, 0.0)
            self.assertGreater(ex * qx, 0.0)
            self.assertGreater(ey * qy, 0.0)
            self.assertFalse(point_in_polygon((sx, sy), center_box.plan))
            self.assertFalse(point_in_polygon((ex, ey), center_box.plan))

    def test_try_release_ranged_shot_includes_center_xy(self) -> None:
        """Catches shot flight dicts dropping center_xy needed for central-goal 4-quadrant returns."""
        scen = _make_solo_scenario(cap=2, stock_n=1)
        entry = scen.robots[0]
        tgt = scen.scoring_targets["BLUE"][0]
        out_p = entry.spec.output
        st = {
            "pos": {"B1": (-3.0, 0.0)},
            "yaw": {"B1": 0.0},
            "vel": {"B1": (0.0, 0.0)},
            "held": {"B1": [0]},
            "held_since": {0: -1.0},
            "deliver_dwell": {"B1": 1.0},
            "in_flight": set(),
            "flights": [],
            "replan": {"B1": False},
            "released": {"B1": []},
            "all_stock": scen.stock,
            "rng": random.Random(1),
            "polygons": (),
        }
        flags = {"no_solution": False, "launch_zone_refusal": False}
        with patch("frc_design_kernel.trials.concept_lead_aim.solve_unobstructed_ballistic_lead", return_value=((3.0, 0.0, 6.0), 0.8, None)), \
                patch("frc_design_kernel.trials.concept_lead_aim.record_shot_outcome", return_value=True):
            ok = try_release_ranged_shot(entry, scen, st, tgt, out_p, 0, 1.0, 0.2, flags)
        self.assertTrue(ok)
        self.assertEqual(st["flights"][-1]["center_xy"], (0.0, 0.0))

    def test_watcher_central_return_cycles_quadrants_and_pushes_outside_obstacle(self) -> None:
        """Catches OpeningPassageWatcher central returns omitting 4-quadrant ejection or landing inside goal obstacles."""
        geo = SimpleNamespace(
            outline=((-0.4, -0.4, 2.0), (0.4, -0.4, 2.0), (0.4, 0.4, 2.0), (-0.4, 0.4, 2.0)),
            through=(0.0, 0.0, -1.0),
        )
        obs = PolygonObstacle(
            "thing.central-base none 1",
            ((-1.2, -1.2), (1.2, -1.2), (1.2, 1.2), (-1.2, 1.2)),
            0.0,
            2.0,
        )
        watcher = OpeningPassageWatcher(
            _FakeOpeningField(geo),
            "thing.central-open none 1",
            "",
            0.10,
            after_score="return",
            return_x_m=0.0,
            polygons=(obs,),
            boundary=((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0)),
            seed=3,
        )
        model = SimpleNamespace(
            body_geomadr=[0], body_jntadr=[0], jnt_qposadr=[0], jnt_dofadr=[0],
            geom_contype=[0], geom_conaffinity=[0],
        )
        expected_signs = ((1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0))
        for qx, qy in expected_signs:
            data = SimpleNamespace(qpos=[0.0] * 7, qvel=[0.0] * 6)
            watcher._recirculate_piece(0, model, data, {}, t_now=1.0)
            px, py = data.qpos[0], data.qpos[1]
            vx, vy = data.qvel[0], data.qvel[1]
            self.assertGreater(px * qx, 0.0)
            self.assertGreater(py * qy, 0.0)
            self.assertFalse(point_in_polygon((px, py), obs.plan))
            self.assertGreater(vx * qx, 0.0)
            self.assertGreater(vy * qy, 0.0)

    def test_own_alliance_piece_visible_across_midline_while_unowned_opponent_area_filtered(self) -> None:
        """Catches own-alliance pieces on the opposite half being hidden while preserving opponent-area filtering for unowned pieces."""
        scen = _make_solo_scenario(
            cap=4,
            stock_n=0,
            areas={"zone.field": {"priority": 2.0, "max_route_m": 25.0}},
        )
        stock = (
            StockSeed("own-far", "piece.orb", (4.0, 0.0, 0.10), "zone.field red 1", alliance="BLUE"),
            StockSeed("unowned-opp", "piece.orb", (4.2, 0.0, 0.10), "zone.field red 1", alliance=None),
        )
        scen = replace(scen, stock=stock)
        entry = scen.robots[0]
        cands, _, _ = _collect_stock_candidates(
            entry,
            scen,
            (-4.0, 0.0),
            [s.at_xyz for s in stock],
            stock,
            (),
            set(),
            set(),
            set(),
            lambda _p: False,
            lambda _p, a: a,
        )
        ids = {row[1] for row in cands}
        self.assertIn("own-far", ids)
        self.assertNotIn("unowned-opp", ids)


class SoloAuditBulkAndOvershootTests(unittest.TestCase):
    """Tests for bulk-hopper pile-sweep scaling, turret moving-fire scaling, and piece-conservation overshoot checks."""

    def test_bulk_hopper_and_turret_moving_fire_raise_expected_score(self) -> None:
        """Catches bulk-hopper pile_gap_s or turret moving-fire fire_stall_s scaling regressing expectations."""
        scen_bulk_many = _make_solo_scenario(cap=16, stock_n=36)
        scen_bulk_few = _make_solo_scenario(cap=16, stock_n=18)
        est_many = estimate_expected_solo_score(scen_bulk_many, "B1", seconds=150.0)
        est_few = estimate_expected_solo_score(scen_bulk_few, "B1", seconds=150.0)
        self.assertGreater(est_many["expectedTotalPts"], est_few["expectedTotalPts"])

        scen_turret = _make_solo_scenario(cap=16, stock_n=36, fires_while_moving=True, has_turret=True, requires_stop=False)
        scen_fixed = _make_solo_scenario(cap=16, stock_n=36, fires_while_moving=True, has_turret=False, requires_stop=False)
        est_turret = estimate_expected_solo_score(scen_turret, "B1", seconds=150.0)
        est_fixed = estimate_expected_solo_score(scen_fixed, "B1", seconds=150.0)
        self.assertGreater(est_turret["expectedTotalPts"], est_fixed["expectedTotalPts"])

    def test_expected_explained_upside_requires_piece_conservation_and_lower_bound_stays_strict(self) -> None:
        """Catches phantom-shot overshoots passing audit or legitimate conserved overshoots / shortfalls misclassified."""
        scen = _make_solo_scenario(cap=12, stock_n=30, after_score="return")
        entry = scen.robots[0]
        exp_range = [40.0, 70.0]

        # Passing upside: conserved shots (shots + placed <= captured + preload_n) and > 0.
        self.assertTrue(
            _check_expected_explained(scen, entry, "BLUE", 55.0, exp_range, 95.0, 40.0, 45, 45, 0, 0, True)
        )
        # Failing control: phantom shots exceed captured + preload_n.
        self.assertFalse(
            _check_expected_explained(scen, entry, "BLUE", 55.0, exp_range, 95.0, 40.0, 20, 45, 0, 0, True)
        )
        # Failing control: zero scored pieces cannot justify upside overshoot.
        self.assertFalse(
            _check_expected_explained(scen, entry, "BLUE", 55.0, exp_range, 95.0, 40.0, 45, 0, 0, 0, True)
        )
        # Failing control: other_six=False blocks upside allowance even when conserved.
        self.assertFalse(
            _check_expected_explained(scen, entry, "BLUE", 55.0, exp_range, 95.0, 40.0, 45, 45, 0, 0, False)
        )
        # Failing control: below-range underperformance remains strictly rejected on recirculating targets.
        self.assertFalse(
            _check_expected_explained(scen, entry, "BLUE", 55.0, exp_range, 20.0, -35.0, 20, 20, 0, 0, True)
        )


if __name__ == "__main__":
    unittest.main()
