"""Tests for phase-scoped forbidden-zone steering/sweep guards, SSSP cache separation, and shared contact extraction."""

from __future__ import annotations

import unittest
from collections import OrderedDict

from frc_design_kernel.trials.concept_mujoco_contacts import extract_mujoco_contacts
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.phase_zones import (
    clamp_velocity_for_forbidden_zones,
    point_in_forbidden_zone,
)
from frc_design_kernel.trials.stock_sweep import compute_sweep_bonus_and_chord


def _rect_rule(x0: float, x1: float, y0: float, y1: float, *, test_name: str = "ENTIRELY_IN"):
    plan = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    bbox = (x0, x1, y0, y1)
    return ((test_name, "BUMPERS", ((plan, bbox, None),)),)


class PhaseForbiddenZoneTests(unittest.TestCase):
    def test_point_in_forbidden_zone_and_partly_in_margin(self):
        """Catches forbidden-zone membership missing interior points or PARTLY_IN bumper clearance."""
        rules_ent = _rect_rule(-4.0, 0.0, -3.0, 3.0, test_name="ENTIRELY_IN")
        self.assertTrue(point_in_forbidden_zone((-0.5, 0.0), rules_ent, bumper_radius_m=0.45, margin_m=0.10))
        self.assertTrue(point_in_forbidden_zone((0.05, 0.0), rules_ent, bumper_radius_m=0.45, margin_m=0.10))
        # Control: well clear on the legal side passes.
        self.assertFalse(point_in_forbidden_zone((0.60, 0.0), rules_ent, bumper_radius_m=0.45, margin_m=0.10))

        rules_part = _rect_rule(-4.0, 0.0, -3.0, 3.0, test_name="PARTLY_IN")
        self.assertTrue(point_in_forbidden_zone((0.35, 0.0), rules_part, bumper_radius_m=0.45, margin_m=0.10))
        self.assertFalse(point_in_forbidden_zone((0.80, 0.0), rules_part, bumper_radius_m=0.45, margin_m=0.10))

    def test_sweep_chord_refuses_forbidden_zone_and_prevents_near_seed_flip(self):
        """Catches forward sweep chords projecting into an active forbidden zone or flipping 180 deg near the seed."""
        forbidden = _rect_rule(-4.0, 0.0, -3.0, 3.0, test_name="ENTIRELY_IN")
        peers = [(0.15, 0.0), (-0.15, 0.0), (-0.45, 0.0)]
        # Robot on legal +X side driving toward -X seed at x=0.55 with dense peers crossing x=0.
        _, chord_blocked = compute_sweep_bonus_and_chord(
            (2.0, 0.0), 3.14159, (0.55, 0.0), peers,
            intake_width_m=0.55, piece_radius_m=0.075, bumper_radius_m=0.45,
            remaining_cap=5, bounds_xy=(-5.0, 5.0, -3.5, 3.5),
            forbidden_rules=forbidden, max_chord_dist_m=2.6,
        )
        self.assertIsNone(chord_blocked)
        # Control: with no forbidden rule active, the same geometry emits a forward sweep exit.
        _, chord_open = compute_sweep_bonus_and_chord(
            (2.0, 0.0), 3.14159, (0.55, 0.0), peers,
            intake_width_m=0.55, piece_radius_m=0.075, bumper_radius_m=0.45,
            remaining_cap=5, bounds_xy=(-5.0, 5.0, -3.5, 3.5),
            forbidden_rules=(), max_chord_dist_m=2.6,
        )
        self.assertIsNotNone(chord_open)
        self.assertLess(chord_open[0], 0.55)

        # Control: max_chord_dist_m skips chord exit cleanly for distant seeds.
        _, chord_far = compute_sweep_bonus_and_chord(
            (4.5, 0.0), 3.14159, (0.55, 0.0), peers,
            intake_width_m=0.55, piece_radius_m=0.075, bumper_radius_m=0.45,
            remaining_cap=5, bounds_xy=(-5.0, 5.0, -3.5, 3.5),
            forbidden_rules=(), max_chord_dist_m=2.6,
        )
        self.assertIsNone(chord_far)

    def test_clamp_velocity_blocks_inward_and_recovers_inside(self):
        """Catches driver velocity driving across a forbidden boundary or failing to recover once pushed inside."""
        forbidden = _rect_rule(-4.0, 0.0, -3.0, 3.0, test_name="ENTIRELY_IN")
        # Just outside boundary within margin=0.25 -> inward -X velocity zeroed, tangential Y kept.
        vx, vy = clamp_velocity_for_forbidden_zones((0.15, 0.0), (-2.0, 1.5), forbidden, 0.45, margin_m=0.25)
        self.assertGreaterEqual(vx, -1e-6)
        self.assertAlmostEqual(vy, 1.5, places=6)
        # Control: outward +X velocity passes through unmodified.
        ox, oy = clamp_velocity_for_forbidden_zones((0.15, 0.0), (2.0, -1.0), forbidden, 0.45, margin_m=0.25)
        self.assertEqual((ox, oy), (2.0, -1.0))
        # Inside forbidden zone -> restorative +X velocity applied.
        rx, ry = clamp_velocity_for_forbidden_zones((-0.30, 0.0), (-1.0, 0.5), forbidden, 0.45, margin_m=0.25)
        self.assertGreater(rx, 0.5)
        self.assertAlmostEqual(ry, 0.5, places=6)


class CacheAndContactExtractionTests(unittest.TestCase):
    def test_corridor_static_and_dynamic_sssp_caches_are_separated(self):
        """Catches dynamic edge penalties evicting or thrashing static shortest-path cache entries."""
        pts = {
            "a": NavNode("a", 0.0, 0.0, region="r1"),
            "b": NavNode("b", 2.0, 0.0, region="r2"),
            "c": NavNode("c", 4.0, 0.0, region="r3"),
        }
        edges = [NavEdge("a", "b"), NavEdge("b", "c")]
        graph = CorridorGraph(pts, edges)
        env = BotEnvelope(width_m=0.7, upright_height_m=0.6, clearance_m=0.05, max_grade_deg=15.0, speed_mps=3.5)

        r_static = graph.plan_route((0.0, 0.0), (4.0, 0.0), env, direct_same_region=False)
        self.assertEqual(r_static.status, "reachable")
        self.assertEqual(len(graph._sssp_static_cache), 1)
        self.assertIsInstance(graph._sssp_cache, OrderedDict)
        self.assertEqual(len(graph._sssp_cache), 0)

        r_dyn = graph.plan_route((0.0, 0.0), (4.0, 0.0), env, direct_same_region=False, edge_penalties_s={("a", "b"): 2.0})
        self.assertEqual(r_dyn.status, "reachable")
        self.assertEqual(len(graph._sssp_static_cache), 1)
        self.assertEqual(len(graph._sssp_cache), 1)
        self.assertGreater(r_dyn.travel_s, r_static.travel_s)

        # Control: unreachable dynamic penalty does not corrupt static route.
        r_again = graph.plan_route((0.0, 0.0), (4.0, 0.0), env, direct_same_region=False)
        self.assertAlmostEqual(r_again.travel_s, r_static.travel_s, places=6)

    def test_extract_mujoco_contacts_fallback_and_empty_control(self):
        """Catches contact extractor dropping geom pairs, normal_z, or crashing on empty contacts."""
        class _Con:
            def __init__(self, g1, g2, fz):
                self.geom1, self.geom2, self.frame = g1, g2, (0.0, 0.0, fz)

        class _ContactList(list):
            @property
            def geom(self):
                raise AttributeError("no ndarray view")

        class _Data:
            def __init__(self, items):
                self.ncon = len(items)
                self.contact = _ContactList(items)

        self.assertIsNone(extract_mujoco_contacts(_Data([])))
        got = extract_mujoco_contacts(_Data([_Con(2, 5, 0.9), _Con(7, 1, -0.4)]), with_normal_z=True)
        self.assertEqual(got, ([2, 7], [5, 1], [0.9, -0.4]))
        got_no_fz = extract_mujoco_contacts(_Data([_Con(2, 5, 0.9)]), with_normal_z=False)
        self.assertEqual(got_no_fz, ([2], [5], None))


if __name__ == "__main__":
    unittest.main()
