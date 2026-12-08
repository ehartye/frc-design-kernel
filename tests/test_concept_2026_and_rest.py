"""2026 CreditLead step-0 parity, full-season zone stock packing, and post-match rest observation."""

from math import radians
import unittest
from pathlib import Path

from game_model.geometry import season_geometry
from game_model.scoring import CreditLead
from game_model.snapshots import read_snapshot

from frc_design_kernel.trials.concept_field import initial_fms_assertions
from frc_design_kernel.trials.concept_geometry import extract_season_supplies
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.rest_observer import RosterRestObserver
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.driver_profile import load_driver_profile
from frc_design_kernel.trials.role_ai import load_role_policy

SEASONS = Path(__file__).resolve().parents[1] / "seasons"


class Concept2026AndRestTests(unittest.TestCase):
    def _season_2026(self):
        season = read_snapshot(SEASONS / "2026" / "snapshot.json")
        field = season_geometry(season)
        return season, field

    def test_2026_initial_fms_assertions_skips_credit_lead_and_kinematic_match_completes(self):
        """Catches CreditLead states asserted at step 0 causing RefereeInputError on 2026 matches."""
        season, field = self._season_2026()
        init_states = initial_fms_assertions(season)
        for st in init_states:
            row = season.rows.get(st["state"])
            self.assertFalse(isinstance(getattr(getattr(row, "test", None), "credit_lead", None), CreditLead),
                             f"initial_fms_assertions must not emit CreditLead state {st['state']}")

        spec = ConceptRobotSpec(
            id="test-cycler", name="Test Cycler",
            frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
            stowed_height_m=0.52, max_height_m=1.10, max_reach_m=0.25,
            mass_kg=50.0, top_speed_mps=4.2, accel_mps2=4.5, rot_rad_s=5.0,
            capacity=4, transfer_s=0.10,
            inputs=(IntakePortSpec("in", "front", 0.55, 0.16, radians(45.0), 0.25),),
            outputs=(OutputPortSpec("out", "front", "ranged", 0.25, False, 0.99, 0.55, 4.5, 11.0, radians(35.0), radians(75.0)),),
        )
        supplies = extract_season_supplies(season, field, max_zone_pieces=24)
        self.assertTrue(supplies["stock_warnings"], "explicit max_zone_pieces cap must emit stock_warnings")
        areas = sorted({s.area for s in supplies["stock"] if s.area})
        policy = load_role_policy({
            "format": 1, "id": "cycler", "label": "Cycler",
            "stock_selector": {
                "module": "nearest",
                "areas": {a: {"priority": 1.0, "max_route_m": 20.0} for a in areas},
            },
            "behaviors": [
                {"id": "score", "module": "score_target", "priority": 2.0},
                {"id": "collect", "module": "collect_stock", "priority": 1.0},
            ],
        }, native_areas=areas)
        graph = CorridorGraph(
            points={
                "b_home": NavNode("b_home", -4.5, 0.0, "field"),
                "mid": NavNode("mid", 0.0, 0.0, "field"),
                "r_home": NavNode("r_home", 4.5, 0.0, "field"),
            },
            edges=(NavEdge("b_home", "mid"), NavEdge("mid", "r_home")),
        )
        robots = tuple(
            RobotEntry(
                id=f"{al[0]}{slot}", alliance=al, slot=slot, spec=spec, policy=policy,
                driver=load_driver_profile("veteran"),
                start_xy=(-4.5 if al == "BLUE" else 4.5, (slot - 2) * 1.4),
                start_yaw_rad=0.0,
            )
            for al in ("BLUE", "RED") for slot in (1, 2, 3)
        )
        scenario = ConceptMatchScenario(
            id="test-2026-full", title="2026 test", scope="test",
            robots=robots, stock=supplies["stock"],
            piece_radius_m=0.075, piece_mass_kg=0.22,
            graph=graph,
            scoring_targets={
                "BLUE": ScoringTargetSpec(alliance="BLUE", opening_key="thing.hub-opening blue 1", center_xyz=(-4.6, 0.0, 1.83), shoot_xy=(-2.8, 0.0), sensor_key="thing.hub-sensor-array blue 1"),
                "RED": ScoringTargetSpec(alliance="RED", opening_key="thing.hub-opening red 1", center_xyz=(4.6, 0.0, 1.83), shoot_xy=(2.8, 0.0), sensor_key="thing.hub-sensor-array red 1"),
            },
            physical_events=("event.regional-district",),
        )
        res = run_kinematic_concept_match(season, field, scenario, dt=0.25, save_frames=False)
        self.assertGreaterEqual(res["durationS"], 166.0)
        reading = res["nativeOutcome"]["readings"][0]
        self.assertNotIn("error", reading["score"])
        self.assertIsNotNone(res["restObservation"]["triggeredAtS"])
        self.assertTrue(any(rc["basis"] == "REST" for rc in reading.get("rest_checks", ())),
                        "Complete resting 6-robot roster must trigger REST assessment before deadline")

    def test_2026_season_supplies_places_full_neutral_zone_minimum_by_default(self):
        """Catches extract_season_supplies silently capping 2026 NEUTRAL ZONE FUEL at 48 pieces."""
        season, field = self._season_2026()
        full = extract_season_supplies(season, field)
        self.assertEqual(full["stock_warnings"], ())
        neutral = [s for s in full["stock"] if "neutral" in s.area or "neutral" in s.piece_id]
        self.assertGreaterEqual(len(neutral), 360, f"Expected >= 360 NEUTRAL ZONE FUEL, got {len(neutral)}")

        capped = extract_season_supplies(season, field, max_zone_pieces=48)
        self.assertTrue(any(w["nativeCount"] >= 360 and w["placedCount"] == 48 for w in capped["stock_warnings"]))

    def test_rest_observer_rejects_moving_robot_and_solo_roster(self):
        """Catches RosterRestObserver triggering early rest while a robot is still moving or in solo rehearsal."""
        season, _ = self._season_2026()
        schedule = {"readings": [{"rest_checks": [{"from": 163.0, "deadline": 166.0}]}]}
        obs = RosterRestObserver(season, schedule, is_solo=False, dwell_s=0.20)
        roster = ["B1", "B2", "B3", "R1", "R2", "R3"]
        moving = {r: {"linearMps": 0.0, "angularRadps": 0.0, "mechanismMps": 0.0} for r in roster}
        moving["R3"]["linearMps"] = 0.25
        self.assertIsNone(obs._evaluate(163.5, 0.25, roster, moving))
        self.assertIsNone(obs.triggered_at_s)

        solo = RosterRestObserver(season, schedule, is_solo=True, dwell_s=0.20)
        still = {r: {"linearMps": 0.0, "angularRadps": 0.0, "mechanismMps": 0.0} for r in roster}
        self.assertIsNone(solo._evaluate(163.5, 0.25, ["B1"], {"B1": still["B1"]}))
        self.assertIsNone(solo.triggered_at_s)
