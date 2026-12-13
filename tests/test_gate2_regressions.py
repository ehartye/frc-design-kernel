"""Gate 2 regression tests for reproducible kernel bugs uncovered during empirical probing."""

from __future__ import annotations

import importlib.util
from types import SimpleNamespace
import unittest

from frc_design_kernel.trials.concept_human_transport import step_3d_human_transport
from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
from frc_design_kernel.trials.concept_mujoco import run_mujoco_concept_match
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.role_ai import load_role_policy
from tests.test_multilevel_climb_and_rp import _invented_climb_season_and_field

HAVE_MUJOCO = importlib.util.find_spec("mujoco") is not None


class Gate2RegressionTests(unittest.TestCase):
    def test_zero_headroom_climber_stays_under_height_limit_in_mujoco(self):
        """Catches max(0.02, max_height - stowed_height) forcing lift_jnt above max_height_m (0.762 m limit)."""
        if not HAVE_MUJOCO:
            self.skipTest("mujoco not installed")
        season, field = _invented_climb_season_and_field()
        from frc_design_kernel.trials.concept_endgame import discover_endgame_targets

        eg_targets = discover_endgame_targets(season, field)
        pol = load_role_policy(
            {
                "format": 1,
                "label": "teleop-l2",
                "behaviors": [
                    {
                        "module": "endgame_climb",
                        "priority": 6.0,
                        "params": {"period": "TELEOP", "start_remaining_s": 8.0, "expected_points": 20.0},
                    }
                ],
            },
            native_areas=(),
        )
        # Robot stowed right at 0.75 m with maxHeight=0.75 m and reachHeight=0.75 m (0.0 m upward headroom).
        spec = ConceptRobotSpec(
            "tall-l2",
            "Tall L2",
            0.671,
            0.671,
            0.08,
            0.75,
            0.75,
            0.25,
            50.0,
            4.2,
            4.5,
            5.0,
            4,
            0.1,
            (IntakePortSpec("in", "front", 0.5, 0.12, 0.7, 0.2, pieces=("piece.orb",)),),
            (OutputPortSpec("out", "front", "ranged", 0.25, pieces=("piece.orb",)),),
            endgame=EndgamePortSpec(
                enabled=True,
                target_key="thing.bar-mid blue 1",
                climb_s=4.0,
                reach_height_m=0.75,
                climb_periods=("TELEOP",),
                multi_stage=True,
                max_stages=2,
            ),
        )
        graph = CorridorGraph(
            {"h": NavNode("h", 4.65, 0.0, "blue"), "t": NavNode("t", 4.65, 0.0, "blue")},
            (NavEdge("h", "t"),),
        )
        e1 = RobotEntry("B1", "BLUE", 1, spec, pol, (4.65, 0.0), 0.0)
        scen = ConceptMatchScenario(
            "tall-l2-r107",
            "tall-l2-r107",
            "match",
            (e1,),
            (),
            0.075,
            0.2,
            graph,
            {"BLUE": ScoringTargetSpec("BLUE", "thing.goal-opening blue 1", (3.25, 0.0, 1.8), (2.0, 0.0))},
            endgame_targets=eg_targets,
            use_field_obstacles=False,
        )
        mj_res = run_mujoco_concept_match(season, field, scen, verify_replay=True)
        summ = mj_res["summary"]
        self.assertEqual(summ["violationCount"], 0, mj_res["nativeOutcome"]["readings"][0]["violations"])
        self.assertLessEqual(summ["peakUprightHeightM"]["B1"], 0.762)

    def test_in_flight_human_carry_does_not_release_during_no_control_pause(self):
        """Catches step_3d_human_transport releasing an in-flight carry during NO_CONTROL, triggering a route violation."""
        if not HAVE_MUJOCO:
            self.skipTest("mujoco not installed")
        import mujoco as mj

        xml = """
        <mujoco model="human_pause">
          <option timestep="0.01" gravity="0 0 -9.81"/>
          <worldbody>
            <body name="p0" pos="0 0 -5">
              <freejoint name="p0_free"/>
              <geom name="p0_geom" type="sphere" size="0.075" mass="0.2"/>
            </body>
          </worldbody>
        </mujoco>
        """
        model = mj.MjModel.from_xml_string(xml)
        data = mj.MjData(model)
        bid = model.body("p0").id
        sup = StaffedSupplySpec(
            supply_id="sup-blue",
            alliance="BLUE",
            kind="piece.orb",
            count=1,
            drop_xyz=(5.0, 2.0, 0.1),
            area="zone.field-space none 1",
            route_id="route.upper-feed",
            route_kind="chute",
            opening_key="thing.upper-gate blue 1",
            opening_through=(-1.0, 0.0, 0.0),
            release_xyz=(6.4, 2.0, 0.9),
        )
        scen = SimpleNamespace(robots=(), staffed_supplies=(sup,))
        import random

        ctx = {
            "rng": random.Random(1),
            "inactive_idx": {0},
            "rack_poses": {0: (6.4, 2.0, 0.9)},
            "all_stock": [SimpleNamespace(piece_id="sup-blue-1", kind="piece.orb")],
            "supply_queues": {"sup-blue": []},
            "supply_next": {"sup-blue": 0.0},
            "people_roster": {"hp-blue-1": {"role": "thing.attendant", "alliance": "BLUE", "team_slot": 1}},
            "opening_outlines": {"thing.upper-gate blue 1": ((6.0, 1.6, 0.72), (6.0, 2.4, 0.72), (6.0, 2.4, 0.90), (6.0, 1.6, 0.90))},
            "human_carries": [
                {
                    "idx": 0,
                    "sup_id": "sup-blue",
                    "worker": 0,
                    "slot_idx": 0,
                    "p0": (6.6, 2.0, 0.9),
                    "p1": (6.1, 2.0, 0.9),
                    "pick_xy": (6.6, 2.0),
                    "dep_xy": (6.2, 2.0),
                    "t0": 14.5,
                    "t1": 15.1,
                    "dir_xyz": (-1.0, 0.0, 0.0),
                    "route_kind": "chute",
                    "sup": sup,
                    "person_id": "hp-blue-1",
                }
            ],
            "worker_returns": {},
            "pending_human_events": [],
            "pending_human_deliveries": [],
        }
        # During NO_CONTROL pause (enabled=False), in-flight carry must NOT release or emit crossing events.
        step_3d_human_transport(scen, model, data, ctx, [bid], t=15.15, enabled=False, phase_ctrl="NO_CONTROL")
        self.assertEqual(ctx["pending_human_events"], [])
        self.assertEqual(ctx["pending_human_deliveries"], [])
        self.assertEqual(len(ctx["human_carries"]), 1)

        # Control: once enabled in DRIVER_OPERATED, carry completes and emits delivery.
        step_3d_human_transport(scen, model, data, ctx, [bid], t=18.0, enabled=True, phase_ctrl="DRIVER_OPERATED")
        self.assertEqual(len(ctx["pending_human_events"]), 1)
        self.assertEqual(len(ctx["human_carries"]), 0)


if __name__ == "__main__":
    unittest.main()
