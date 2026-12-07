"""Tests for envelope-aware corridor navigation."""

import unittest

from frc_design_kernel.trials.corridor_nav import (
    BotEnvelope,
    CeilingZone,
    CorridorGraph,
    NavEdge,
    NavNode,
    load_corridor_graph,
)


def _two_corridor_graph() -> CorridorGraph:
    points = {
        "home": NavNode("home", 5.0, 0.0, region="home"),
        "low_a": NavNode("low_a", 4.5, 3.0, region="home"),
        "low_b": NavNode("low_b", 2.5, 3.0, region="mid"),
        "ramp_a": NavNode("ramp_a", 4.5, 1.5, region="home"),
        "ramp_b": NavNode("ramp_b", 2.5, 1.5, region="mid"),
        "mid": NavNode("mid", 0.0, 1.5, region="mid"),
    }
    edges = (
        NavEdge("home", "low_a"),
        NavEdge("home", "ramp_a"),
        NavEdge("low_a", "low_b", max_height_m=0.55, tag="underpass"),
        NavEdge("ramp_a", "ramp_b", min_clearance_m=0.03, grade_deg=15.0, speed_factor=0.6, tag="overpass"),
        NavEdge("low_b", "mid"),
        NavEdge("ramp_b", "mid"),
    )
    return CorridorGraph(points, edges)


class CorridorNavigation(unittest.TestCase):
    def test_low_bot_prefers_fast_underpass_while_tall_bot_routes_over_grade(self):
        """Catches ignoring upright height limits or failing to select the faster feasible passage."""
        graph = _two_corridor_graph()
        low_bot = BotEnvelope(width_m=0.75, upright_height_m=0.50, clearance_m=0.05, max_grade_deg=20.0, speed_mps=3.5)
        tall_bot = BotEnvelope(width_m=0.75, upright_height_m=0.68, clearance_m=0.05, max_grade_deg=20.0, speed_mps=3.5)

        low_route = graph.plan_route((5.0, 2.8), (0.0, 2.0), low_bot)
        tall_route = graph.plan_route((5.0, 2.8), (0.0, 2.0), tall_bot)

        self.assertEqual(low_route.status, "reachable")
        self.assertIn("underpass", low_route.edge_tags)
        self.assertEqual(tall_route.status, "reachable")
        self.assertIn("overpass", tall_route.edge_tags)
        self.assertNotIn("underpass", tall_route.edge_tags)

    def test_mid_corridor_start_does_not_backtrack_to_entry(self):
        """Catches replanning mid-corridor and sending the robot backward to the entry anchor."""
        graph = _two_corridor_graph()
        low_bot = BotEnvelope(width_m=0.75, upright_height_m=0.50, clearance_m=0.05, max_grade_deg=20.0, speed_mps=3.5)

        route = graph.plan_route((4.0, 3.0), (0.0, 2.0), low_bot)
        self.assertEqual(route.status, "reachable")
        self.assertEqual(route.waypoints[0], (2.5, 3.0))

    def test_tall_low_clearance_bot_is_blocked_with_reasons(self):
        """Catches silently routing a robot that violates every corridor's height or clearance limit."""
        graph = _two_corridor_graph()
        blocked_bot = BotEnvelope(width_m=0.75, upright_height_m=0.68, clearance_m=0.01, max_grade_deg=20.0, speed_mps=3.0)

        route = graph.plan_route((5.0, 2.0), (0.0, 1.5), blocked_bot)
        self.assertEqual(route.status, "blocked")
        self.assertIsNone(route.distance_m)
        self.assertIn("height_blocked", route.blocked_reasons)
        self.assertIn("clearance_blocked", route.blocked_reasons)

    def test_same_region_route_takes_direct_line(self):
        """Catches unnecessary graph detours when start and goal are in the same open region."""
        graph = _two_corridor_graph()
        bot = BotEnvelope(width_m=0.75, upright_height_m=0.50, clearance_m=0.05, max_grade_deg=20.0, speed_mps=2.0)

        route = graph.plan_route((0.5, 1.0), (0.5, 2.0), bot)
        self.assertEqual(route.status, "reachable")
        self.assertAlmostEqual(route.distance_m, 1.0)
        self.assertEqual(route.waypoints, ((0.5, 2.0),))

    def test_tall_bot_skips_low_portal_anchor_and_ceiling_zone_stock(self):
        """Catches tall robots anchoring to a low-ceiling portal or pursuing stock under a canopy."""
        raw = {
            "nodes": [
                {"id": "home", "x_m": 5.5, "y_m": 1.0, "region": "home"},
                {"id": "underpass_in", "x_m": 4.8, "y_m": 3.2, "region": "home", "max_height_m": 0.55},
                {"id": "underpass_out", "x_m": 2.4, "y_m": 3.2, "region": "mid", "max_height_m": 0.55},
                {"id": "overpass_in", "x_m": 4.8, "y_m": 1.5, "region": "home"},
                {"id": "overpass_out", "x_m": 2.4, "y_m": 1.5, "region": "mid"},
                {"id": "mid", "x_m": 0.5, "y_m": 1.5, "region": "mid"},
            ],
            "edges": [
                {"from": "home", "to": "underpass_in"},
                {"from": "home", "to": "overpass_in"},
                {"from": "underpass_in", "to": "underpass_out", "max_height_m": 0.55, "tag": "underpass"},
                {"from": "overpass_in", "to": "overpass_out", "grade_deg": 15.0, "speed_factor": 0.6, "tag": "overpass"},
                {"from": "underpass_out", "to": "mid"},
                {"from": "overpass_out", "to": "mid"},
            ],
            "ceiling_zones": [
                {"id": "low_canopy_north", "x_min_m": 2.4, "x_max_m": 4.8, "y_min_m": 2.5, "y_max_m": 4.0, "max_height_m": 0.55},
            ],
        }
        graph = load_corridor_graph(raw)
        low_bot = BotEnvelope(width_m=0.75, upright_height_m=0.50, clearance_m=0.05, max_grade_deg=20.0, speed_mps=3.5)
        tall_bot = BotEnvelope(width_m=0.75, upright_height_m=0.69, clearance_m=0.05, max_grade_deg=20.0, speed_mps=3.5)

        anchor = graph.nearest_point((4.85, 3.1), env=tall_bot)
        self.assertIsNotNone(anchor)
        self.assertNotEqual(anchor.node_id, "underpass_in")

        tall_under = graph.plan_route((5.5, 1.0), (3.8, 3.2), tall_bot)
        self.assertEqual(tall_under.status, "blocked")
        self.assertIn("ceiling_zone_blocked", tall_under.blocked_reasons)

        low_under = graph.plan_route((5.5, 1.0), (3.8, 3.2), low_bot)
        self.assertEqual(low_under.status, "reachable")

    def test_edge_congestion_penalty_reroutes_to_open_parallel_corridor(self):
        """Catches ignoring dynamic traffic penalties when a parallel corridor is open."""
        graph = _two_corridor_graph()
        low_bot = BotEnvelope(width_m=0.75, upright_height_m=0.50, clearance_m=0.05, max_grade_deg=20.0, speed_mps=3.5)
        rerouted = graph.plan_route((5.0, 2.8), (0.0, 2.0), low_bot, edge_penalties_s={("low_a", "low_b"): 8.0})
        self.assertEqual(rerouted.status, "reachable")
        self.assertIn("overpass", rerouted.edge_tags)
        self.assertNotIn("underpass", rerouted.edge_tags)


if __name__ == "__main__":
    unittest.main()
