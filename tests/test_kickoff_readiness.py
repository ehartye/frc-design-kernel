"""Season-neutral tests for rear-chamfer drive bounds, post-climb place reach, solo audit, and central-opening symmetry."""

from __future__ import annotations

import random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from game_model.geometry_types import GeometryKind, ItemSource, PlanPiece
from game_model.vocab import Alliance, Blank

from frc_design_kernel.source.concept_lower_drive import drivetrain_solids_for_type
from frc_design_kernel.source.concept_packaging import point_inside_frame_outline, swerve_module_keepouts_m
from frc_design_kernel.trials.ai_targets import _compatible_output
from frc_design_kernel.trials.concept_endgame_dock import (
    EndgameTargetSpec,
    elevated_lift_for_target,
    find_post_climb_place_target,
    has_elevated_only_place_port,
)
from frc_design_kernel.trials.concept_kinematic_ports import _step_deliver, _step_post_climb_place
from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.role_ai import load_role_policy, step_role_ai
from frc_design_kernel.trials.role_types import RoleState, Route, ScoreOpportunity, WorldObservation
from frc_design_kernel.trials.solo_audit import estimate_expected_solo_score
from frc_design_kernel.trials.solo_audit_checks import _check_expected_explained
from frc_design_kernel.trials.spatial_oracle import discover_scoring_targets_from_field


def _center_y(solid: dict) -> float:
    f_mm, t_mm = solid["shape"]["fromMm"], solid["shape"]["toMm"]
    return 0.5 * (float(f_mm[1]) + float(t_mm[1]))


def _make_place_entry(
    *,
    max_height_m: float = 0.85,
    place_min_m: float = 1.20,
    place_max_m: float = 1.65,
    endgame_enabled: bool = True,
    reach_height_m: float = 0.72,
    include_ranged: bool = False,
    seconds_per_piece: float = 0.4,
) -> RobotEntry:
    outputs = [
        OutputPortSpec(
            id="placer",
            face="front",
            kind="place",
            seconds_per_piece=seconds_per_piece,
            success_fraction=1.0,
            stand_off_max_m=0.25,
            place_height_min_m=place_min_m,
            place_height_max_m=place_max_m,
            pieces=("piece.orb",),
        )
    ]
    if include_ranged:
        outputs.insert(
            0,
            OutputPortSpec(
                id="shooter",
                face="front",
                kind="ranged",
                seconds_per_piece=0.20,
                success_fraction=0.95,
                release_height_m=0.50,
                launch_speed_min_mps=4.0,
                launch_speed_max_mps=11.0,
                elev_min_rad=0.5,
                elev_max_rad=1.4,
                pieces=("piece.orb",),
            ),
        )
    spec = ConceptRobotSpec(
        id="bot-place",
        name="Bot Place",
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=0.60,
        max_height_m=max_height_m,
        max_reach_m=0.30,
        mass_kg=45.0,
        top_speed_mps=4.5,
        accel_mps2=4.5,
        rot_rad_s=4.5,
        capacity=3,
        transfer_s=0.05,
        inputs=(IntakePortSpec("in", "front", 0.55, 0.15, 0.6, 0.25, pieces=("piece.orb",)),),
        outputs=tuple(outputs),
        endgame=EndgamePortSpec(enabled=endgame_enabled, climb_s=2.0, reach_height_m=reach_height_m),
    )
    pol = load_role_policy(
        {
            "format": 1,
            "behaviors": [
                {"module": "endgame_climb", "priority": 4.0, "params": {"start_remaining_s": 15.0}},
                {"module": "score_target", "priority": 3.0, "params": {"min_batch": 1}},
                {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 2}},
            ],
            "stock_selector": {"module": "nearest", "areas": {"zone.mid none 1": {"priority": 1.0, "max_route_m": 25.0}}},
        },
        native_areas=("zone.mid none 1",),
    )
    return RobotEntry("B1", "BLUE", 1, spec, pol, (-2.0, 0.0), 0.0)


class _FakePlacements:
    def __init__(self, shape_keys: set[str] | None = None):
        self.field = object() if shape_keys is not None else None
        self.shape_keys = shape_keys or set()
        self.occupied: dict[str, int] = {}
        self.piece_support: dict[str, str] = {}
        self.recorded: list[tuple[str, str, str, str]] = []

    def record_placement(self, target_id: str, alliance: str, piece_id: str, support_key: str) -> list[dict]:
        self.occupied[target_id] = self.occupied.get(target_id, 0) + 1
        self.piece_support[piece_id] = support_key
        self.recorded.append((target_id, alliance, piece_id, support_key))
        return [{"state": "st.placed", "holder": support_key, "holds": True}]


class RearChamferDriveAndKeepoutTests(unittest.TestCase):
    def test_asymmetric_front_rear_y_on_swerve_and_mecanum_with_un_chamfered_control(self) -> None:
        """Catches rear-chamfer frames pulling unchamfered front swerve/mecanum corners inward."""
        hx, hy, gc, cx, cy = 350.0, 350.0, 50.8, 70.0, 70.0
        for dt, prefix in (("swerve", "module"), ("mecanum", "mecanum")):
            solids, _ = drivetrain_solids_for_type(dt, hx, hy, gc, cx, cy)
            by_name = {s["name"]: s for s in solids}
            y_fl = abs(_center_y(by_name[f"{prefix}_fl"]))
            y_fr = abs(_center_y(by_name[f"{prefix}_fr"]))
            y_bl = abs(_center_y(by_name[f"{prefix}_bl"]))
            y_br = abs(_center_y(by_name[f"{prefix}_br"]))
            self.assertAlmostEqual(y_fl, y_fr, places=2)
            self.assertAlmostEqual(y_bl, y_br, places=2)
            self.assertGreater(y_fl, y_bl + 40.0)

            # Control: zero chamfer keeps front and rear tracks equal.
            flat_solids, _ = drivetrain_solids_for_type(dt, hx, hy, gc, 0.0, 0.0)
            flat_map = {s["name"]: s for s in flat_solids}
            self.assertAlmostEqual(abs(_center_y(flat_map[f"{prefix}_fl"])), abs(_center_y(flat_map[f"{prefix}_bl"])), places=2)
            self.assertAlmostEqual(abs(_center_y(flat_map[f"{prefix}_fl"])), y_fl, places=2)

    def test_differential_wheels_stay_colinear_along_y_rear(self) -> None:
        """Catches 6-wheel differential track misalignment on rear-chamfer frames."""
        solids, _ = drivetrain_solids_for_type("differential", 350.0, 350.0, 50.8, 70.0, 70.0)
        by_name = {s["name"]: s for s in solids}
        y_left = [_center_y(by_name[n]) for n in ("wheel_fl", "wheel_ml", "wheel_bl")]
        y_right = [_center_y(by_name[n]) for n in ("wheel_fr", "wheel_mr", "wheel_br")]
        self.assertAlmostEqual(y_left[0], y_left[1], places=2)
        self.assertAlmostEqual(y_left[1], y_left[2], places=2)
        self.assertAlmostEqual(y_right[0], -y_left[0], places=2)
        self.assertAlmostEqual(y_right[1], -y_left[1], places=2)
        self.assertAlmostEqual(y_right[2], -y_left[2], places=2)

    def test_swerve_keepouts_shift_only_rear_corners_for_rear_chamfer(self) -> None:
        """Catches rear swerve keepouts protruding outside a rear-chamfer outline."""
        profile = {"kind": "rear-chamfer", "shortSideFractions": [0.12, 0.12]}
        fx, fy, gc = 0.70, 0.70, 0.0508
        hx, hy = 0.35, 0.35
        cham = {k["name"]: k for k in swerve_module_keepouts_m(fx, fy, gc, profile=profile)}
        rect = {k["name"]: k for k in swerve_module_keepouts_m(fx, fy, gc)}
        self.assertEqual(cham["swerve_keepout_fl"]["toM"][1], hy)
        self.assertEqual(cham["swerve_keepout_fr"]["fromM"][1], -hy)
        self.assertLess(cham["swerve_keepout_bl"]["toM"][1], rect["swerve_keepout_bl"]["toM"][1])
        self.assertGreater(cham["swerve_keepout_br"]["fromM"][1], rect["swerve_keepout_br"]["fromM"][1])
        # All 4 corners of rear-left keepout must lie inside chamfered outline.
        bl = cham["swerve_keepout_bl"]
        for x in (bl["fromM"][0], bl["toM"][0]):
            for y in (bl["fromM"][1], bl["toM"][1]):
                self.assertTrue(point_inside_frame_outline(x, y, hx, hy, profile))
        # Failing control: unshifted rectangular bl rear outer corner lies outside chamfered outline.
        r_bl = rect["swerve_keepout_bl"]
        self.assertFalse(point_inside_frame_outline(r_bl["fromM"][0], r_bl["toM"][1], hx, hy, profile))


class PostClimbPlaceReachTests(unittest.TestCase):
    def test_floor_vs_latched_height_reachability_and_high_elevator_control(self) -> None:
        """Catches unclimbed robots scoring overhead post-climb place targets or blocking high-elevator floor targets."""
        low_bot = _make_place_entry(max_height_m=0.85, place_min_m=1.20, place_max_m=1.65)
        overhead = ScoringTargetSpec("BLUE", "", (0.0, 0.0, 1.45), (0.0, 0.0), mode="place", support_key="thing.slot blue 1", after_score="rest")
        self.assertIsNone(_compatible_output(low_bot, overhead, "piece.orb", elevated_lift_m=0.0))
        self.assertIsNotNone(_compatible_output(low_bot, overhead, "piece.orb", elevated_lift_m=0.55))
        self.assertTrue(has_elevated_only_place_port(low_bot.spec))

        # Control: 2.35 m elevator reaching 1.83 m floor target remains fully accepted.
        high_elev = _make_place_entry(max_height_m=2.35, place_min_m=0.40, place_max_m=2.10)
        high_tgt = ScoringTargetSpec("BLUE", "", (1.0, 0.0, 1.83), (0.5, 0.0), mode="place", support_key="thing.shelf blue 1", after_score="rest")
        self.assertIsNotNone(_compatible_output(high_elev, high_tgt, "piece.orb", elevated_lift_m=0.0))
        self.assertFalse(has_elevated_only_place_port(high_elev.spec))

    def test_post_climb_place_helper_and_kinematic_execution(self) -> None:
        """Catches post-climb placement ignoring reach, occupied support_key, dwell, or single-attempt rule."""
        entry = _make_place_entry(max_height_m=0.85, place_min_m=1.20, place_max_m=1.65, seconds_per_piece=0.4)
        near_tgt = ScoringTargetSpec("BLUE", "", (0.3, 0.0, 1.45), (0.0, 0.0), mode="place", support_key="thing.slot blue 1", after_score="rest", max_pieces=1)
        far_tgt = ScoringTargetSpec("BLUE", "", (2.5, 0.0, 1.45), (2.2, 0.0), mode="place", support_key="thing.slot blue 2", after_score="rest", max_pieces=1)
        graph = CorridorGraph({"a": NavNode("a", 0.0, 0.0)}, ())
        scen = ConceptMatchScenario(
            id="pc-test", title="PC Test", scope="solo", bounds_xy=(-4.0, 4.0, -3.0, 3.0),
            graph=graph, robots=(entry,), stock=(StockSeed("p1", "piece.orb", (0.0, 0.0, 0.1), "zone.mid none 1"),),
            scoring_targets={"BLUE": (far_tgt, near_tgt)},
            piece_radius_m=0.09, piece_mass_kg=0.22,
        )
        placements = _FakePlacements(shape_keys={"thing.slot blue 1", "thing.slot blue 2"})
        eg_tgt = EndgameTargetSpec("BLUE", "thing.station blue 1", (0.0, 0.0), (0.0, 0.0, 1.0), lift_body_bottom_m=0.55)
        elev = elevated_lift_for_target(entry.spec, eg_tgt)
        self.assertAlmostEqual(elev, 0.55, places=4)

        found = find_post_climb_place_target(entry, scen, (0.0, 0.0), elev, placements, "piece.orb", _compatible_output)
        self.assertIsNotNone(found)
        self.assertEqual(found[0].support_key, "thing.slot blue 1")

        # Kinematic dwell and single execution.
        st = {
            "latched": {"B1": 10.0}, "held": {"B1": [0]}, "held_since": {0: 5.0},
            "meta": {"B1": {"endgame_target": eg_tgt}}, "pos": {"B1": (0.0, 0.0)},
            "placements": placements, "all_stock": scen.stock, "rng": random.Random(1),
            "scores": {"BLUE": 0.0, "RED": 0.0}, "stock_pos": [[0.0, 0.0, 0.1]],
            "inactive_stock": set(), "pending_states": [], "pending_events": [],
            "default_radius": 0.1, "released": {"B1": []}, "piece_visibility_dirty": False,
        }
        # Too early: dwell < 0.4 + 0.6 = 1.0s
        _step_post_climb_place(entry, scen, st, 10.8, True)
        self.assertEqual(len(st["held"]["B1"]), 1)
        self.assertEqual(st["scores"]["BLUE"], 0.0)
        # Due at 11.0s -> succeeds once and records on ledger.
        _step_post_climb_place(entry, scen, st, 11.05, True)
        self.assertEqual(len(st["held"]["B1"]), 0)
        self.assertEqual(st["scores"]["BLUE"], 1.0)
        self.assertEqual(len(placements.recorded), 1)
        self.assertTrue(st["released"]["B1"][0]["postClimb"])
        # Control: occupied support_key is no longer offered.
        self.assertIsNone(find_post_climb_place_target(entry, scen, (0.0, 0.0), elev, placements, "piece.orb", _compatible_output))

    def test_mujoco_try_post_climb_place_and_unlatch_reset(self) -> None:
        """Catches MuJoCo ConceptPortDriver skipping dwell, failing to place while latched, or leaking state across unlatch."""
        entry = _make_place_entry(max_height_m=0.85, place_min_m=1.20, place_max_m=1.65, seconds_per_piece=0.4)
        tgt = ScoringTargetSpec("BLUE", "", (0.2, 0.0, 1.45), (0.0, 0.0), mode="place", support_key="thing.slot blue 1", after_score="rest", max_pieces=1)
        scen = ConceptMatchScenario(
            id="mj-pc", title="MJ PC", scope="solo", bounds_xy=(-4.0, 4.0, -3.0, 3.0),
            graph=CorridorGraph({"a": NavNode("a", 0.0, 0.0)}, ()), robots=(entry,),
            stock=(StockSeed("p1", "piece.orb", (0.0, 0.0, 0.1), "zone.mid none 1"),),
            scoring_targets={"BLUE": (tgt,)},
            piece_radius_m=0.09, piece_mass_kg=0.22,
        )
        placements = _FakePlacements(shape_keys={"thing.slot blue 1"})
        drv = ConceptPortDriver.__new__(ConceptPortDriver)
        drv.entry, drv.name, drv.spec = entry, "B1", entry.spec
        drv.root, drv.has_climber, drv.latched_s = 0, True, 20.0
        drv._post_climb_latched_s = None
        drv.held, drv.held_since = [0], {0: 12.0}
        drv.stock, drv.stock_seeds = {0: "p1"}, {0: scen.stock[0]}
        drv.placements, drv.rng, drv.radius = placements, random.Random(2), 0.1
        drv.resting_poses, drv.released_log, drv.last_shot_s = {}, [], -10.0

        class _Vec(list):
            def __setitem__(self, idx, val):
                if isinstance(idx, slice) and isinstance(val, (int, float)):
                    super().__setitem__(idx, [val] * len(range(*idx.indices(len(self)))))
                else:
                    super().__setitem__(idx, val)

        model = SimpleNamespace(
            body_jntadr=[0], body_geomadr=[0], jnt_qposadr=[0], jnt_dofadr=[0],
            geom_contype=[1], geom_conaffinity=[1],
        )
        data = SimpleNamespace(xpos=[[0.0, 0.0, 0.5]], qpos=_Vec([0.0] * 7), qvel=_Vec([0.0] * 6))
        eg_tgt = EndgameTargetSpec("BLUE", "thing.station blue 1", (0.0, 0.0), (0.0, 0.0, 1.0), lift_body_bottom_m=0.55)

        early = drv.try_post_climb_place(20.5, model, data, True, scen, endgame_target=eg_tgt)
        self.assertFalse(early["placed"])
        self.assertEqual(drv.held, [0])

        done = drv.try_post_climb_place(21.1, model, data, True, scen, endgame_target=eg_tgt, inactive_idx=set(), bid_to_idx={0: 0})
        self.assertTrue(done["placed"])
        self.assertEqual(drv.held, [])
        self.assertEqual(len(done["states"]), 1)
        self.assertAlmostEqual(data.qpos[2], 1.45, places=4)
        self.assertEqual(model.geom_contype[0], 0)
        self.assertTrue(drv.released_log[0]["postClimb"])
        # Second call during same latch does nothing.
        self.assertIsNotNone(drv._post_climb_latched_s)
        with patch("frc_design_kernel.trials.concept_mujoco_ports.unlatch_3d_climber_driver"):
            drv.unlatch(22.0, model, data)
        self.assertIsNone(drv._post_climb_latched_s)

    def test_reserve_last_piece_in_role_ai_and_kinematic_ranged_deliver(self) -> None:
        """Catches ranged delivery burning the final held piece reserved for post-climb placement."""
        entry = _make_place_entry(max_height_m=0.85, place_min_m=1.20, place_max_m=1.65, include_ranged=True)
        score_opp = ScoreOpportunity("tgt", Route("reachable", 1.0, 0.4), True, True, 0.0, 0.2)
        obs_one = WorldObservation(
            135.0, 10.0, "TELEOP", True, True, 15.0, ("p1",), 3, False, (),
            score_target=score_opp, reserve_post_climb_piece=True,
        )
        _, dec_one = step_role_ai(entry.policy, RoleState(), obs_one)
        self.assertNotEqual(dec_one.action, "deliver")

        # Control: with 2 pieces held, firing down to 1 piece is still allowed.
        obs_two = WorldObservation(
            135.0, 10.0, "TELEOP", True, True, 15.0, ("p1", "p2"), 3, False, (),
            score_target=score_opp, reserve_post_climb_piece=True,
        )
        _, dec_two = step_role_ai(entry.policy, RoleState(), obs_two)
        self.assertEqual(dec_two.action, "deliver")

        # Control: kinematic _step_deliver also refuses to shoot the last piece when reserve flag is active.
        ranged_tgt = ScoringTargetSpec("BLUE", "thing.goal blue 1", (2.0, 0.0, 2.0), (0.0, 0.0), mode="ranged")
        scen = ConceptMatchScenario(
            id="res-test", title="Res Test", scope="solo", bounds_xy=(-4.0, 4.0, -3.0, 3.0),
            graph=CorridorGraph({"a": NavNode("a", 0.0, 0.0)}, ()), robots=(entry,),
            stock=(StockSeed("p1", "piece.orb", (0.0, 0.0, 0.1), "zone.mid none 1"),),
            scoring_targets={"BLUE": (ranged_tgt,)},
            piece_radius_m=0.09, piece_mass_kg=0.22,
        )
        st = {
            "meta": {"B1": {"score_target": ranged_tgt, "output_port": entry.spec.outputs[0], "reserve_post_climb_piece": True}},
            "pos": {"B1": (0.0, 0.0)}, "yaw": {"B1": 0.0}, "held": {"B1": [0]}, "held_since": {0: 1.0},
            "deliver_dwell": {"B1": 1.0}, "last_snap_t": 0.0, "intake_ext": {"B1": 0.0}, "lift_ext": {"B1": 0.0},
            "latched": {"B1": None}, "launch_guards": {},
        }
        with patch("frc_design_kernel.trials.concept_kinematic_ports.try_release_ranged_shot") as mock_fire:
            _step_deliver(entry, scen, st, dec_two, 135.0, 0.1, True)
            mock_fire.assert_not_called()


class SoloAuditAndCentralSymmetryTests(unittest.TestCase):
    def test_stationary_vs_moving_fire_bulk_hopper_pile_gap(self) -> None:
        """Catches stationary bulk hoppers inheriting moving-fire pile_gap_s=0.06 instead of 0.18."""
        def _make_scen(fires_while_moving: bool) -> ConceptMatchScenario:
            spec = ConceptRobotSpec(
                id="bulk", name="Bulk", frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
                stowed_height_m=0.55, max_height_m=1.0, max_reach_m=0.2, mass_kg=45.0,
                top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=4.5, capacity=16, transfer_s=0.1,
                inputs=(IntakePortSpec("in", "front", 0.55, 0.15, 0.6, 0.25, pieces=("piece.orb",)),),
                outputs=(OutputPortSpec("out", "front", "ranged", 0.20, requires_stop=not fires_while_moving,
                                        fires_while_moving=fires_while_moving, success_fraction=0.90,
                                        moving_success_fraction=0.90, pieces=("piece.orb",)),),
            )
            pol = load_role_policy(
                {
                    "format": 1,
                    "behaviors": [
                        {"module": "score_target", "priority": 3.0, "params": {"min_batch": 8}},
                        {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 16}},
                    ],
                    "stock_selector": {"module": "nearest", "areas": {"zone.mid none 1": {"priority": 1.0, "max_route_m": 25.0}}},
                },
                native_areas=("zone.mid none 1",),
            )
            stock = tuple(StockSeed(f"p{i}", "piece.orb", (-2.0 + 0.08 * (i % 6), -1.0 + 0.15 * (i // 6), 0.1), "zone.mid none 1") for i in range(36))
            return ConceptMatchScenario(
                id="bulk-s", title="Bulk", scope="solo", bounds_xy=(-8.0, 8.0, -4.0, 4.0),
                graph=CorridorGraph({"a": NavNode("a", -4.0, 0.0), "b": NavNode("b", -1.5, 0.0)}, (NavEdge("a", "b", tag="flat"),)),
                robots=(RobotEntry("B1", "BLUE", 1, spec, pol, (-4.0, 0.0), 0.0),),
                stock=stock,
                scoring_targets={"BLUE": (ScoringTargetSpec("BLUE", "thing.goal none 1", (0.0, 0.0, 2.0), (-3.0, 0.0), after_score="return"),)},
                piece_radius_m=0.09, piece_mass_kg=0.22,
            )

        est_moving = estimate_expected_solo_score(_make_scen(True), "B1", seconds=150.0)
        est_stat = estimate_expected_solo_score(_make_scen(False), "B1", seconds=150.0)
        self.assertGreater(est_moving["expectedTotalPts"], est_stat["expectedTotalPts"])
        # Control: lower bound stays strict on shortfall.
        scen_stat = _make_scen(False)
        self.assertFalse(_check_expected_explained(scen_stat, scen_stat.robots[0], "BLUE", 60.0, [42.0, 78.0], 15.0, -45.0, 15, 15, 0, 0, True))

    def test_discover_scoring_targets_central_opening_symmetric_own_side(self) -> None:
        """Catches shared central openings assigning both alliances shoot_xy on the same side of midfield."""
        def _field_with_blue_on(sign: float):
            bx = 5.5 * sign
            items = (
                SimpleNamespace(
                    kind=GeometryKind.OPENING, of="thing.central-goal", alliance=Blank.NOT_APPLICABLE, copy=1,
                    outline=((-0.5, -0.5, 2.2), (0.5, -0.5, 2.2), (0.5, 0.5, 2.2), (-0.5, 0.5, 2.2)),
                    through=(0.0, 0.0, -1.0), pieces=(), configurations=(), source=ItemSource(),
                ),
                SimpleNamespace(
                    kind=GeometryKind.SHAPE, of="zone.alliance-area", alliance=Alliance.BLUE, copy=1,
                    pieces=(PlanPiece(plan=((bx - 1.0, -2.0), (bx + 1.0, -2.0), (bx + 1.0, 2.0), (bx - 1.0, 2.0)), band=(0.0, 0.05)),),
                    configurations=(), source=ItemSource(),
                ),
            )
            return SimpleNamespace(
                boundary=((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0)),
                items=items,
                item=lambda of, al, cp: next((i for i in items if i.of == of and i.alliance == al and i.copy == cp), None),
            )

        for blue_sign in (-1.0, 1.0):
            targets = discover_scoring_targets_from_field(None, _field_with_blue_on(blue_sign))
            by_al = {t.alliance: t for t in targets}
            self.assertIn("BLUE", by_al)
            self.assertIn("RED", by_al)
            self.assertGreater(by_al["BLUE"].shoot_xy[0] * blue_sign, 0.0)
            self.assertLess(by_al["RED"].shoot_xy[0] * blue_sign, 0.0)


if __name__ == "__main__":
    unittest.main()
