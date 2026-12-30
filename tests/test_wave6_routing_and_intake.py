"""Wave 6 regression tests: single-source corridor routing cache, port-aware intake, confirm_s, staffed drops, dynamic area."""

from __future__ import annotations

from pathlib import Path
import time
import unittest

from frc_design_kernel.trials.concept_field import build_field_area_classifier
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CeilingZone, CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.role_ai import load_role_policy, step_role_ai
from frc_design_kernel.trials.role_types import RoleState, Route, StockOption, WorldObservation
from game_model.geometry import season_geometry
from game_model.snapshots import read_snapshot

SEASONS = Path(__file__).resolve().parents[1] / "seasons"


class Wave6RoutingAndIntakeTests(unittest.TestCase):
    def test_corridor_sssp_cache_speed_and_blocked_reasons(self):
        # Build a 60-node, ~200-edge grid with a ceiling zone and a height-blocked edge.
        """Catches a regression where corridor sssp cache speed and blocked reasons no longer holds."""
        nodes = {}
        edges = []
        for ix in range(10):
            for iy in range(6):
                nid = f"n_{ix}_{iy}"
                nodes[nid] = NavNode(nid, -6.0 + ix * 1.3, -3.0 + iy * 1.2)
        for ix in range(10):
            for iy in range(6):
                cur = f"n_{ix}_{iy}"
                if ix + 1 < 10:
                    max_h = 0.40 if (ix == 4 and iy == 2) else None
                    edges.append(NavEdge(cur, f"n_{ix+1}_{iy}", max_height_m=max_h, tag="trench" if max_h else ""))
                if iy + 1 < 6:
                    edges.append(NavEdge(cur, f"n_{ix}_{iy+1}"))
                if ix + 1 < 10 and iy + 1 < 6:
                    edges.append(NavEdge(cur, f"n_{ix+1}_{iy+1}"))
        graph = CorridorGraph(
            nodes, edges,
            ceiling_zones=(CeilingZone("low_box", -1.0, 0.5, -0.5, 0.5, max_height_m=0.35),),
        )
        env = BotEnvelope(width_m=0.82, upright_height_m=0.60, clearance_m=0.05, max_grade_deg=20.0, speed_mps=4.4)
        targets = [(-5.5 + (k % 10) * 1.2, -2.8 + (k // 10) * 0.7) for k in range(75)]

        t0 = time.monotonic()
        for _ in range(70):
            for gxy in targets:
                pr = graph.plan_route((-5.8, -2.9), gxy, env)
                self.assertIn(pr.status, ("reachable", "blocked"))
        elapsed = time.monotonic() - t0
        self.assertLess(elapsed, 1.5, f"5,250 cached plan_route calls took {elapsed:.2f}s")

        # Isolated node unreachable via height-blocked edge reports height_blocked reason.
        iso_nodes = {"a": NavNode("a", 0.0, 0.0), "b": NavNode("b", 2.0, 0.0)}
        iso_edges = (NavEdge("a", "b", max_height_m=0.40),)
        iso_g = CorridorGraph(iso_nodes, iso_edges)
        pr_blk = iso_g.plan_route((0.0, 0.0), (2.0, 0.0), env)
        self.assertEqual(pr_blk.status, "blocked")
        self.assertIn("height_blocked", pr_blk.blocked_reasons)

    def test_port_kind_height_and_per_piece_capacity(self):
        """Catches a regression where port kind height and per piece capacity no longer holds."""
        coral_only = ConceptRobotSpec(
            id="coral_bot", name="Coral Only",
            frame_x_m=0.72, frame_y_m=0.72, bumper_m=0.08,
            stowed_height_m=0.55, max_height_m=1.9, max_reach_m=0.35,
            mass_kg=48.0, top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=6.0,
            capacity=1, transfer_s=0.1,
            inputs=(IntakePortSpec("in_coral", "front", 0.4, 0.1, 0.5, 0.4, acquire_min_m=0.0, acquire_max_m=0.25, pieces=("coral",)),),
            outputs=(OutputPortSpec("out_coral", "front", "place", 0.4, pieces=("coral",)),),
            capacity_by_piece=(("coral", 1),),
        )
        self.assertIsNotNone(coral_only.matching_input("piece.coral", 0.12))
        self.assertIsNone(coral_only.matching_input("piece.algae", 0.20))
        self.assertFalse(coral_only.can_hold_piece("piece.algae", ()))
        self.assertTrue(coral_only.can_hold_piece("piece.coral", ()))
        self.assertFalse(coral_only.can_hold_piece("piece.coral", ("piece.coral",)))
        self.assertFalse(coral_only.can_output_piece("piece.algae"))

        algae_high = ConceptRobotSpec(
            id="algae_bot", name="Algae High",
            frame_x_m=0.72, frame_y_m=0.72, bumper_m=0.08,
            stowed_height_m=0.55, max_height_m=1.9, max_reach_m=0.35,
            mass_kg=48.0, top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=6.0,
            capacity=2, transfer_s=0.1,
            inputs=(
                IntakePortSpec("in_coral", "front", 0.4, 0.1, 0.5, 0.4, acquire_min_m=0.0, acquire_max_m=0.25, pieces=("coral",)),
                IntakePortSpec("in_algae", "front", 0.4, 0.1, 0.5, 0.5, acquire_min_m=0.20, acquire_max_m=1.40, pieces=("algae",)),
            ),
            outputs=(OutputPortSpec("out_all", "front", "place", 0.4, pieces=("coral", "algae")),),
            capacity_by_piece=(("coral", 1), ("algae", 1)),
        )
        self.assertIsNotNone(algae_high.matching_input("piece.algae", 1.31))
        self.assertIsNone(coral_only.matching_input("piece.coral", 1.31))
        self.assertTrue(algae_high.can_hold_piece("piece.algae", ("piece.coral",)))
        self.assertFalse(algae_high.can_hold_piece("piece.algae", ("piece.algae",)))

    def test_confirm_s_protects_slow_intake_dwell(self):
        """Catches a regression where confirm s protects slow intake dwell no longer holds."""
        pol = load_role_policy({
            "format": 1, "label": "slow-in",
            "arbiter": {"decision_interval_s": 0.25, "commitment_s": 0.45, "confirm_s": 1.2, "recovery_s": 1.0, "cooldown_s": 2.0},
            "stock_selector": {"module": "nearest", "areas": {"zone.mid": {"priority": 2.0, "max_route_m": 12.0}}},
            "behaviors": [{"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 1}}],
        }, native_areas={"zone.mid"})
        st = RoleState()
        # Simulate at_intake for 2.6 s with a 2.5 s intake service time under confirm_s=1.2
        for k in range(11):
            t = round(k * 0.25, 4)
            obs = WorldObservation(
                now_s=t, distance_m=0.0, phase="DRIVER_OPERATED", enabled=True, safe=True, remaining_s=100.0 - t,
                held=(), capacity=1, jammed=False,
                stock=(StockOption("p1", "zone.mid", Route("reachable", 0.2, 0.1), True, False, 3.5, service_s=2.5),),
                score_target=None, ferry_target=None, defend_target=None, endgame_target=None,
                releases=(), field_stock_count=1, score_margin=0.0,
            )
            st, dec = step_role_ai(pol, st, obs)
            self.assertEqual(dec.action, "collect", f"abandoned prematurely at t={t} ({dec.reason})")

    def test_staffed_supply_between_snapshots_never_crashes_referee(self):
        """Catches a regression where staffed supply between snapshots never crashes referee no longer holds."""
        season = read_snapshot(SEASONS / "2024" / "snapshot.json")
        field = season_geometry(season)
        graph = CorridorGraph(
            {"a": NavNode("a", -6.5, 0.0), "b": NavNode("b", -4.0, 0.0), "c": NavNode("c", 0.0, 0.0)},
            (NavEdge("a", "b"), NavEdge("b", "c")),
        )
        pol = load_role_policy({
            "format": 1, "label": "cycler",
            "arbiter": {"decision_interval_s": 0.25, "commitment_s": 0.45, "confirm_s": 1.2, "recovery_s": 1.0, "cooldown_s": 1.5},
            "stock_selector": {"module": "nearest", "areas": {"zone.field none 1": {"priority": 2.0, "max_route_m": 25.0}}},
            "behaviors": [
                {"module": "score_target", "priority": 3.0, "params": {"min_batch": 1}},
                {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 1}},
            ],
        }, native_areas={"zone.field none 1"})
        spec = ConceptRobotSpec(
            id="bot", name="Bot", frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
            stowed_height_m=0.50, max_height_m=1.0, max_reach_m=0.3, mass_kg=45.0,
            top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=6.0, capacity=1, transfer_s=0.05,
            inputs=(IntakePortSpec("in", "front", 0.4, 0.1, 0.5, 0.2),),
            outputs=(OutputPortSpec("out", "front", "ranged", 0.2, release_height_m=0.5, launch_speed_min_mps=4.0, launch_speed_max_mps=12.0, elev_min_rad=0.3, elev_max_rad=1.2),),
        )
        scenario = ConceptMatchScenario(
            id="staffed-leave", title="Staffed Leave", scope="test",
            robots=(RobotEntry("B1", "BLUE", 1, spec, pol, (-6.2, 0.0), 0.0),),
            stock=(), piece_radius_m=0.178, piece_mass_kg=0.235, graph=graph,
            scoring_targets={
                "BLUE": ScoringTargetSpec("BLUE", "thing.speaker-opening blue 1", (-8.1, 1.44, 2.05), (-6.2, 0.0), after_score="leave"),
            },
            staffed_supplies=(
                StaffedSupplySpec("notes-source-area-blue", "BLUE", "piece.note", 8, (-6.2, 0.0, 0.10), "zone.field none 1", interval_s=1.0, max_uncollected=2),
            ),
            use_field_obstacles=False,
        )
        res = run_kinematic_concept_match(season, field, scenario, seconds=18.0, save_frames=False, verify_replay=True)
        self.assertGreaterEqual(res["summary"]["capturedCounts"]["B1"], 1)

    def test_dynamic_field_area_classifier_updates_returned_piece(self):
        """Catches a regression where dynamic field area classifier updates returned piece no longer holds."""
        season = read_snapshot(SEASONS / "2026" / "snapshot.json")
        field = season_geometry(season)
        classify = build_field_area_classifier(field)
        self.assertIsNotNone(classify)
        # Piece originally seeded in blue alliance zone, moved to neutral zone center (0, 0, 0.08).
        area = classify((0.0, 0.0, 0.08), "zone.alliance-zone blue 1")
        self.assertEqual(area, "zone.neutral-zone none 1")


if __name__ == "__main__":
    unittest.main()
