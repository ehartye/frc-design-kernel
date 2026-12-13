"""Tests for solo match QC coverage/pitch/miss checks, ramp speed caps, watcher attribution, and upright-safe endgame docking."""

from __future__ import annotations

import importlib.util
from math import hypot
import unittest

from frc_design_kernel.trials.ai_targets import _select_endgame_target, follow_waypoints_safe
from frc_design_kernel.trials.concept_collision import obb_overlaps_obstacles, prepare_polygon_obstacles
from frc_design_kernel.trials.concept_geometry import PolygonObstacle
from frc_design_kernel.trials.concept_metrics import summarize_match_outcome
from frc_design_kernel.trials.concept_mujoco_watcher import OpeningPassageWatcher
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
    TimeBuckets,
)
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.match_qc import evaluate_match_qc
from frc_design_kernel.trials.role_ai import load_role_policy
from frc_design_kernel.trials.traffic import AgentState, StuckState

HAVE_MUJOCO = importlib.util.find_spec("mujoco") is not None


def _demo_bot(stowed_h: float = 0.60, cap: int = 8) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="demo-bot",
        name="Demo Bot",
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=stowed_h,
        max_height_m=1.12,
        max_reach_m=0.25,
        mass_kg=48.0,
        top_speed_mps=4.4,
        accel_mps2=4.5,
        rot_rad_s=4.8,
        capacity=cap,
        transfer_s=0.15,
        inputs=(IntakePortSpec(id="in", face="front", width_m=0.55, extension_m=0.14, heading_tol_rad=0.7, seconds_per_piece=0.25, pieces=("orb",), acquire_min_m=0.0, acquire_max_m=0.35),),
        outputs=(OutputPortSpec(id="out", face="front", kind="ranged", release_height_m=0.60, seconds_per_piece=0.35, launch_speed_min_mps=7.0, launch_speed_max_mps=11.0, success_fraction=0.9, moving_success_fraction=0.9, pieces=("orb",)),),
        endgame=EndgamePortSpec(enabled=True, climb_s=2.0, reach_height_m=0.82),
    )


class MatchQcAndWatcherTests(unittest.TestCase):
    def test_solo_area_coverage_pitch_flip_and_high_shot_miss_rate_qc(self):
        """Catches unvisited >=60% solo stock areas, 3D pitch flips (>35 deg), and rim/wall shot-miss inflation."""
        pol = load_role_policy(
            {
                "format": 1,
                "behaviors": [{"module": "score_target", "priority": 3.0}, {"module": "collect_stock", "priority": 2.0}],
                "stock_selector": {"module": "nearest", "areas": {
                    "zone.home blue 1": {"priority": 2.0, "max_route_m": 25.0},
                    "zone.midfield none 1": {"priority": 2.0, "max_route_m": 25.0},
                }},
            },
            native_areas=("zone.home blue 1", "zone.midfield none 1"),
        )
        bot = _demo_bot()
        seeds = tuple(
            [StockSeed(f"h-{i}", "orb", (6.5, -1.0 + 0.3 * i, 0.08), "zone.home blue 1") for i in range(3)]
            + [StockSeed(f"m-{i}", "orb", (0.0, -1.5 + 0.3 * i, 0.08), "zone.midfield none 1") for i in range(9)]
        )

        class _Scen:
            def __init__(self, robots):
                self.robots = robots

        scen = _Scen((RobotEntry("B1", "BLUE", 1, bot, pol, (6.0, 0.0), 0.0),))
        samples = [
            {
                "t": round(k * 0.25, 2), "enabled": True, "window_open": {"BLUE": True, "RED": True},
                "pos": {"B1": (6.0 - 0.1 * (k % 15), 0.0)}, "actions": {"B1": "drive_to_stock"},
                "modules": {"B1": "collect_stock"}, "latched": {"B1": False},
            }
            for k in range(40)
        ]
        qc_bad = evaluate_match_qc(
            scen,
            {
                "shotCounts": {"B1": 30}, "placedCounts": {"B1": 0}, "openingPassages": {"B1": 18},
                "missedShots": {"B1": {"total": 12, "accuracyRollMiss": 3, "rimOrWallCollision": 9}},
                "peakPitchDeg": {"B1": 41.2}, "sustainedPitchSec": {"B1": 0.2},
            },
            samples,
            seeds,
            captured_log={"B1": [{"t": 3.0, "piece": "h-0"}]},
            released_log={"B1": [{"t": 6.0, "piece": "h-0"}]},
            duration_s=60.0,
        )
        codes = {f["code"] for f in qc_bad["failures"]}
        self.assertIn("alliance_ignored_major_stock_area", codes)
        self.assertIn("excessive_pitch_flip", codes)
        self.assertIn("high_shot_miss_rate", codes)

        ok_samples = [
            {
                "t": round(k * 0.25, 2), "enabled": True, "window_open": {"BLUE": True, "RED": True},
                "pos": {"B1": (0.0 + 0.1 * (k % 15), 0.0)}, "actions": {"B1": "drive_to_stock"},
                "modules": {"B1": "collect_stock"}, "latched": {"B1": False},
            }
            for k in range(40)
        ]
        qc_ok = evaluate_match_qc(
            scen,
            {
                "shotCounts": {"B1": 30}, "placedCounts": {"B1": 0}, "openingPassages": {"B1": 27},
                "missedShots": {"B1": {"total": 3, "accuracyRollMiss": 3, "rimOrWallCollision": 0}},
                "peakPitchDeg": {"B1": 22.0}, "sustainedPitchSec": {"B1": 0.0},
            },
            ok_samples,
            seeds,
            captured_log={"B1": [{"t": 3.0, "piece": "m-0"}]},
            released_log={"B1": [{"t": 6.0, "piece": "m-0"}]},
            duration_s=60.0,
        )
        self.assertTrue(qc_ok["passed"], qc_ok["failures"])

    def test_ramp_approach_speed_cap_and_watcher_miss_attribution(self):
        """Catches missing ramp speed caps in follow_waypoints_safe and missing missedShots attribution."""
        from types import SimpleNamespace

        g = CorridorGraph(
            {"a": NavNode("a", -2.0, 0.0), "r0": NavNode("r0", 0.0, 0.0, "ramp"), "r1": NavNode("r1", 1.0, 0.0, "ramp")},
            (NavEdge("a", "r0"), NavEdge("r0", "r1", grade_deg=15.0, speed_factor=0.45, tag="ramp-1")),
        )
        env = BotEnvelope(0.82, 0.55, 0.05, 20.0, 4.8)
        vel, _, _, _, _ = follow_waypoints_safe(
            AgentState("B1", -0.1, 0.0), 0.0, [(1.0, 0.0)], None, 4.8, (), 1.0, StuckState(), graph=g, env=env,
        )
        self.assertLessEqual(hypot(vel[0], vel[1]), 2.26)

        if HAVE_MUJOCO:
            import numpy as np

            class _Geo:
                outline = [(4.26, 0.0, 1.83), (3.95, 0.53, 1.83), (3.34, 0.53, 1.83), (3.03, 0.0, 1.83), (3.34, -0.53, 1.83), (3.95, -0.53, 1.83)]
                through = (0.0, 0.0, -1.0)

            class _Field:
                def item(self, *_args):
                    return _Geo()

            class _Data:
                def __init__(self, p1, p2):
                    self.xpos = {1: np.array(p1, dtype=float), 2: np.array(p2, dtype=float)}

            w = OpeningPassageWatcher(_Field(), "thing.goal-opening blue 1", "", 0.075)
            w.register(1, "p1", "B1", np.array([5.5, 0.0, 0.5]), t_reg=1.0, nominal_clear=True, nominal_reason="ok")
            w.register(2, "p2", "B1", np.array([3.6, 2.0, 0.5]), t_reg=1.0, nominal_clear=False, nominal_reason="obstacle_occluded")
            w.step(1.6, _Data([1.0, 0.0, 0.05], [3.6, 1.8, 0.05]))
            misses = w.finalize_misses()
            self.assertEqual(misses["B1"], {"total": 2, "accuracyRollMiss": 1, "rimOrWallCollision": 1})

            pol = load_role_policy({"format": 1, "behaviors": [{"module": "score_target"}]}, native_areas=set())
            scen = SimpleNamespace(robots=(RobotEntry("B1", "BLUE", 1, _demo_bot(), pol, (0.0, 0.0), 0.0),), graph=g, rate_limits=None, clearance_margin_m=0.02)
            out = summarize_match_outcome(
                "physics3d",
                {"readings": [{"credits": [], "score": {"alliances": {"BLUE": {"match_points": {"si": 0}}, "RED": {"match_points": {"si": 0}}}}, "log": {"alliances": []}}]},
                scen, 0.1,
                {
                    "released": {"B1": [{"kind": "shot"}, {"kind": "shot"}]},
                    "captured": {"B1": []}, "peak_pitch": {"B1": 10.0}, "sustained_pitch_s": {"B1": 0.0},
                    "peak_height": {"B1": 0.6}, "peak_ext": {"B1": 0.0}, "latched": {"B1": None},
                    "opening_passages": {"B1": 0}, "missed_shots": misses,
                },
                TimeBuckets(["B1"]),
            )
            self.assertEqual(out["missedShots"]["B1"], {"total": 2, "accuracyRollMiss": 1, "rimOrWallCollision": 1})

    def test_endgame_slot_selection_avoids_structural_uprights(self):
        """Catches side dock slots (p0 +/- 0.43 m) landing directly on vertical uprights."""
        pol = load_role_policy(
            {"format": 1, "behaviors": [{"module": "endgame_climb", "priority": 5.0, "params": {"start_remaining_s": 100.0}}]},
            native_areas=("zone.home blue 1",),
        )
        spec = _demo_bot(stowed_h=0.52)
        eg = EndgameTargetSpec(
            alliance="BLUE",
            key="thing.ledge-low blue 1",
            approach_xy=(6.58, -0.29),
            target_xyz=(7.21, -0.29, 0.69),
            ends_xyz=((7.19, -0.89, 0.69), (7.19, 0.31, 0.69)),
        )
        posts = prepare_polygon_obstacles((
            PolygonObstacle("thing.post blue 1", ((7.12, -0.77), (7.26, -0.77), (7.26, -0.67), (7.12, -0.67)), 0.0, 1.8),
            PolygonObstacle("thing.post blue 2", ((7.12, 0.09), (7.26, 0.09), (7.26, 0.19), (7.12, 0.19)), 0.0, 1.8),
        ))
        g = CorridorGraph(
            {"n0": NavNode("n0", 5.5, -0.29, "blue"), "n1": NavNode("n1", 6.58, -0.29, "blue")},
            (NavEdge("n0", "n1"),),
        )
        e1 = RobotEntry("B1", "BLUE", 1, spec, pol, (5.5, -0.29), 0.0)
        sc = ConceptMatchScenario(
            id="eg-posts", title="eg", scope="eg", robots=(e1,), stock=(),
            piece_radius_m=0.075, piece_mass_kg=0.22, graph=g,
            scoring_targets={"BLUE": ScoringTargetSpec("BLUE", "thing.goal blue 1", (3.6, 0.0, 1.8), (6.0, 0.0))},
            endgame_targets={"BLUE": eg}, bounds_xy=(-8.0, 8.0, -4.0, 4.0),
        )
        env = spec.to_envelope()
        _, _, bad_xy, bad_yaw, _ = _select_endgame_target(e1, sc, (5.5, -0.29), 0.0, env, {}, False, False, (), prepared_obs=())
        self.assertIsNotNone(bad_xy)
        self.assertLess(abs(bad_xy[1] - (-0.72)), 0.08)
        self.assertTrue(obb_overlaps_obstacles((6.92, bad_xy[1]), bad_yaw, 0.25, 0.22, 0.04, 0.45, posts, tol_m=0.002))
        opp, _, dock_xy, dock_yaw, _ = _select_endgame_target(e1, sc, (5.5, -0.29), 0.0, env, {}, False, False, (), prepared_obs=posts)
        self.assertIsNotNone(opp)
        self.assertIsNotNone(dock_xy)
        self.assertFalse(obb_overlaps_obstacles(dock_xy, dock_yaw, 0.5 * spec.bumper_x_m, 0.5 * spec.bumper_y_m, 0.02, 1.0, posts, tol_m=0.002))
        self.assertAlmostEqual(dock_xy[1], -0.29, delta=0.08)


if __name__ == "__main__":
    unittest.main()
