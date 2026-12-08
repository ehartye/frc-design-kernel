"""Tests for season-neutral concept match solvers (kinematic and 3D MuJoCo) with Referee parity."""

import json
from math import radians
from pathlib import Path
import tempfile
import unittest

from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_mujoco import (
    build_concept_match_xml,
    run_mujoco_concept_match,
)
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
    TimeBuckets,
    sample_ballistic_arc,
    solve_ballistic_lead,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.mujoco_run import engine as mujoco_engine
from frc_design_kernel.trials.role_ai import load_role_policy
from game_model.geometry import read_geometry

from .game_model import referee_yard as yard


def mujoco_available() -> bool:
    try:
        mujoco_engine()
        return True
    except Exception:
        return False


def _make_bot(stowed_height_m: float = 0.55, endgame: bool = False) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="test-cycler",
        name="Test Cycler",
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=stowed_height_m,
        max_height_m=0.90,
        max_reach_m=0.25,
        mass_kg=50.0,
        top_speed_mps=4.2,
        accel_mps2=4.5,
        rot_rad_s=5.0,
        capacity=3,
        transfer_s=0.10,
        inputs=(IntakePortSpec("in", "front", 0.55, 0.16, radians(45.0), 0.25),),
        outputs=(OutputPortSpec("out", "front", "ranged", 0.25, False, 0.99, 0.50, 4.5, 11.0, radians(45.0), radians(72.0)),),
        endgame=EndgamePortSpec(enabled=endgame, target_key="thing.ledge", climb_s=2.0, reach_height_m=0.70),
    )


def _make_graph() -> CorridorGraph:
    pts = {
        "left": NavNode("left", -2.0, 0.0, "field"),
        "mid": NavNode("mid", 0.0, 0.0, "field"),
        "right": NavNode("right", 2.5, 0.0, "field"),
    }
    return CorridorGraph(
        points=pts,
        edges=(
            NavEdge("left", "mid"),
            NavEdge("mid", "right"),
        ),
    )


def _make_scenario(stowed_height_m: float = 0.55) -> ConceptMatchScenario:
    pol = load_role_policy(
        {
            "format": 1,
            "label": "scorer",
            "arbiter": {"decision_interval_s": 0.25, "commitment_s": 0.4, "confirm_s": 1.2, "recovery_s": 1.0, "cooldown_s": 1.5},
            "stock_selector": {
                "module": "area-weighted",
                "areas": {"zone.yard blue 1": {"priority": 2.0, "max_route_m": 10.0}},
            },
            "behaviors": [
                {"module": "score_target", "priority": 3.0, "params": {"min_batch": 1, "when_closed": "stage"}},
                {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 2}},
            ],
        },
        native_areas={"zone.yard blue 1"},
        capabilities={"drive", "intake", "output"},
    )
    bot = RobotEntry("B1", "BLUE", 1, _make_bot(stowed_height_m=stowed_height_m), pol, (1.2, 0.0), 0.0)
    stock = tuple(
        StockSeed(f"o{i}", "piece.orb", (1.6 + 0.25 * i, 0.0, 0.08), "zone.yard blue 1")
        for i in range(1, 5)
    )
    target = ScoringTargetSpec(
        alliance="BLUE",
        opening_key="thing.goal-mouth blue 1",
        center_xyz=(3.5, 0.0, 1.35),
        shoot_xy=(1.5, 0.0),
        return_x_m=1.7,
    )
    return ConceptMatchScenario(
        id="synthetic-yard",
        title="Synthetic Yard Trial",
        scope="solo",
        robots=(bot,),
        stock=stock,
        piece_radius_m=0.075,
        piece_mass_kg=0.22,
        graph=_make_graph(),
        scoring_targets={"BLUE": target},
        field_seed=42,
    )


def _geometry_with_opening():
    root = Path(tempfile.mkdtemp(prefix="concept-yard-"))
    auth = yard.authored()
    auth["items"].append({
        "of": "thing.goal-mouth", "alliance": "blue", "copy": 1, "kind": "opening",
        "source": {"cited": ["src.book"]},
        "outline": [[3.1, -0.4, 1.35], [3.9, -0.4, 1.35], [3.9, 0.4, 1.35], [3.1, 0.4, 1.35]],
        "through": [0.0, 0.0, -1.0],
    })
    (root / "authored.json").write_text(json.dumps(auth), encoding="utf-8")
    (root / "extracted.json").write_text(json.dumps(yard.EXTRACTED), encoding="utf-8")
    return read_geometry(root)


class ConceptMatchTests(unittest.TestCase):
    def test_ballistic_lead_and_arc_controls(self):
        """Catches broken ballistic launch math or missing out-of-range rejection."""
        out = _make_bot().output
        sol = solve_ballistic_lead((1.5, 0.0, 0.55), (3.5, 0.0, 1.35), out)
        self.assertIsNotNone(sol)
        vel, fl_s = sol
        arc = sample_ballistic_arc((1.5, 0.0, 0.55), vel, fl_s, n=10)
        self.assertEqual(len(arc), 11)
        self.assertAlmostEqual(arc[-1][0], 3.5, places=2)
        self.assertAlmostEqual(arc[-1][2], 1.35, places=2)
        # Failing control: impossible 50 m target must return None
        self.assertIsNone(solve_ballistic_lead((0.0, 0.0, 0.5), (50.0, 0.0, 5.0), out))

    def test_time_buckets_are_pure_numeric(self):
        """Catches advice text leaking into kernel TimeBuckets output."""
        tb = TimeBuckets(["B1"])
        tb.step("B1", 2.0, True, False, "drive_to_stock")
        tb.step("B1", 1.0, True, False, "deliver")
        rep = tb.report({"B1": 2})["B1"]
        self.assertEqual(rep["travelEmptyS"], 2.0)
        self.assertEqual(rep["deliverS"], 1.0)
        self.assertEqual(rep["avgSecPerDeliveredPiece"], 1.5)
        self.assertNotIn("bottleneckHint", rep)

    def test_kinematic_solo_match_scores_and_replays(self):
        """Catches live/replay referee divergence or broken kinematic scoring loop."""
        res = run_kinematic_concept_match(yard.season(), yard.geometry(), _make_scenario(), seconds=15.0, dt=0.10, verify_replay=True)
        self.assertTrue(res["independentNativeReplay"])
        self.assertEqual(res["summary"]["mode"], "kinematic")
        self.assertEqual(res["summary"]["violationCount"], 0)
        self.assertGreater(res["summary"]["blueMatchPoints"], 0)
        self.assertGreater(res["summary"]["shotCounts"]["B1"], 0)
        self.assertIn("B1", res["summary"]["timeBuckets"])

    def test_kinematic_height_violation_control(self):
        """Control: proves the kinematic solver surfaces a native Main-phase height foul."""
        res = run_kinematic_concept_match(yard.season(), yard.geometry(), _make_scenario(stowed_height_m=1.25), seconds=15.0, dt=0.10)
        self.assertGreaterEqual(res["summary"]["violationCount"], 1)

    @unittest.skipUnless(mujoco_available(), "mujoco extra not installed")
    def test_mujoco_3d_match_scores_and_extracts_meshes(self):
        """Catches broken 3D MuJoCo world build, port drivers, replay parity or viewer meshes."""
        field = _geometry_with_opening()
        scenario = _make_scenario()
        xml = build_concept_match_xml(field, scenario)
        self.assertIn("B1_chassis", xml)
        res = run_mujoco_concept_match(yard.season(), field, scenario, seconds=6.0, step_dt=0.004, sample_dt=0.10, verify_replay=True)
        self.assertTrue(res["independentNativeReplay"])
        self.assertEqual(res["summary"]["mode"], "physics3d")
        self.assertEqual(res["summary"]["violationCount"], 0)
        self.assertGreater(len(res["viewerMeshes"]), 5)
        self.assertGreater(len(res["aiFrames"]), 5)
        self.assertGreaterEqual(res["summary"]["capturedCounts"]["B1"], 1)

    @unittest.skipUnless(mujoco_available(), "mujoco extra not installed")
    def test_mujoco_3d_height_violation_control(self):
        """Control: proves 3D MuJoCo snapshots trigger the native Main-phase height foul."""
        field = _geometry_with_opening()
        res = run_mujoco_concept_match(yard.season(), field, _make_scenario(stowed_height_m=1.25), seconds=12.0, step_dt=0.004, sample_dt=0.10)
        self.assertGreaterEqual(res["summary"]["violationCount"], 1)


if __name__ == "__main__":
    unittest.main()
