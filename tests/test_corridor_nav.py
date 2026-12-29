"""Tests for envelope-aware corridor navigation."""

from math import hypot
import random
from types import SimpleNamespace
import unittest

from frc_design_kernel.trials.concept_geometry import PolygonObstacle
from frc_design_kernel.trials.corridor_cache import (
    _obs_bbox,
    _pt_in_poly,
    _segs_hit,
    dist_pt_seg,
    min_distance_to_solid_polygons,
    seg_crosses_solid_polygons,
)
from frc_design_kernel.trials.corridor_compiler import compile_field_graph, validate_corridor_graph
from frc_design_kernel.trials.corridor_nav import (
    BotEnvelope,
    CeilingZone,
    CorridorGraph,
    NavEdge,
    NavNode,
    escape_ceiling_zones,
    load_corridor_graph,
    ramp_approach_speed_cap,
    segment_crosses_blocked_zone,
)
from game_model.geometry_types import GeometryKind, ItemSource, PlanPiece
from game_model.vocab import Blank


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

    def test_same_region_segment_does_not_cut_through_blocked_ceiling_zone(self):
        """Catches tall robots cutting diagonally across a low-ceiling zone in the same region."""
        graph = CorridorGraph(
            points={
                "north": NavNode("north", 1.0, 3.0, region="open"),
                "east": NavNode("east", 3.5, 1.5, region="open"),
                "south": NavNode("south", 1.0, 0.0, region="open"),
            },
            edges=(
                NavEdge("north", "east"),
                NavEdge("east", "south"),
            ),
            ceiling_zones=(
                CeilingZone("low_bar", 0.5, 1.8, 1.0, 2.0, max_height_m=0.55),
            ),
        )
        tall_bot = BotEnvelope(width_m=0.75, upright_height_m=0.70, clearance_m=0.05, max_grade_deg=20.0, speed_mps=3.0)
        low_bot = BotEnvelope(width_m=0.75, upright_height_m=0.45, clearance_m=0.05, max_grade_deg=20.0, speed_mps=3.0)

        tall_route = graph.plan_route((1.0, 2.8), (1.0, 0.2), tall_bot)
        self.assertEqual(tall_route.status, "reachable")
        self.assertGreater(len(tall_route.waypoints), 1)
        self.assertTrue(any(wp[0] > 2.5 for wp in tall_route.waypoints))

        low_route = graph.plan_route((1.0, 2.8), (1.0, 0.2), low_bot)
        self.assertEqual(low_route.status, "reachable")
        self.assertEqual(low_route.waypoints, ((1.0, 0.2),))

    def test_escape_ceiling_zones_and_explicit_clearance_margin_diagnostics(self):
        """Catches silent clearance-margin refusals and missing escape from inside a blocked ceiling zone."""
        graph = CorridorGraph(
            points={
                "a": NavNode("a", 0.0, 0.0, region="home"),
                "b": NavNode("b", 2.0, 0.0, region="mid"),
            },
            edges=(NavEdge("a", "b", max_height_m=0.60, tag="low_lane"),),
            ceiling_zones=(CeilingZone("low_bar", 0.5, 1.5, -0.5, 0.5, max_height_m=0.60),),
        )
        borderline = BotEnvelope(width_m=0.75, upright_height_m=0.58, clearance_m=0.05, max_grade_deg=20.0, speed_mps=3.0)

        # With default 0.03 m margin: 0.58 + 0.03 = 0.61 > 0.60 -> refused with explicit diagnosis
        refusals_default = graph.diagnose_refusals(borderline, margin_m=0.03)
        self.assertTrue(any(r["tag"] == "low_lane" and r["reason"] == "height_blocked" for r in refusals_default))
        self.assertEqual(graph.plan_route((0.0, 0.0), (2.0, 0.0), borderline, margin_m=0.03).status, "blocked")

        # With explicit 0.01 m margin: 0.58 + 0.01 = 0.59 <= 0.60 -> reachable, no refusal
        refusals_tight = graph.diagnose_refusals(borderline, margin_m=0.01)
        self.assertEqual(refusals_tight, [])
        self.assertEqual(graph.plan_route((0.0, 0.0), (2.0, 0.0), borderline, margin_m=0.01).status, "reachable")

        # Pose classification tags active corridor
        self.assertIn("low_lane", graph.classify_pose_tags((1.0, 0.0)))

        # Escape target from inside a blocked ceiling zone exits the zone
        escape_pt = escape_ceiling_zones((1.0, 0.1), graph.ceiling_zones, borderline, margin_m=0.03)
        self.assertIsNotNone(escape_pt)
        self.assertIsNone(escape_ceiling_zones(escape_pt, graph.ceiling_zones, borderline, margin_m=0.03))

    def test_can_shortcut_rejects_wall_edge_grazing_and_boundary_ceiling_exit(self):
        """Catches same-region shortcuts grazing long obstacle edges and boundary segments escaping blocked zones."""
        long_wall = PolygonObstacle("thing.barrier none 1", ((1.0, -2.5), (1.3, -2.5), (1.3, 2.5), (1.0, 2.5)), 0.0, 1.5)
        graph = CorridorGraph(
            points={
                "a": NavNode("a", 0.5, 1.8, region="mid"),
                "b": NavNode("b", 0.5, -1.8, region="mid"),
                "far": NavNode("far", 0.1, 0.0, region="mid"),
                "top": NavNode("top", 1.15, 3.3, region="mid"),
                "east": NavNode("east", 1.8, 0.0, region="mid"),
            },
            edges=(NavEdge("a", "far"), NavEdge("far", "b"), NavEdge("a", "top"), NavEdge("top", "east")),
            ceiling_zones=(CeilingZone("low_box", 2.0, 3.0, -0.5, 0.5, max_height_m=0.50),),
            solid_polygons=(long_wall,),
        )
        tall_bot = BotEnvelope(width_m=0.80, upright_height_m=0.68, clearance_m=0.05, max_grade_deg=20.0, speed_mps=4.0)
        low_bot = BotEnvelope(width_m=0.80, upright_height_m=0.45, clearance_m=0.05, max_grade_deg=20.0, speed_mps=4.0)

        # Failing control: segment starting ON the ceiling zone boundary (x=2.0) and exiting must still be rejected for tall_bot.
        hit_tall, reason = segment_crosses_blocked_zone((2.0, 0.0), (1.0, 0.0), graph.ceiling_zones, tall_bot, margin_m=0.02)
        self.assertTrue(hit_tall)
        self.assertEqual(reason, "ceiling_zone_blocked")
        # Passing control: low_bot fits under the zone.
        self.assertFalse(segment_crosses_blocked_zone((2.0, 0.0), (1.0, 0.0), graph.ceiling_zones, low_bot, margin_m=0.02)[0])

        # Failing control: same-region path grazing within 0.30 m (< half_diag=0.566 m) of the long wall edge cannot shortcut.
        graze_route = graph.plan_route((0.70, 1.5), (0.70, -1.5), tall_bot)
        self.assertEqual(graze_route.status, "reachable")
        self.assertGreater(len(graze_route.waypoints), 1)

        # Passing control: far from wall (> half_diag + margin) allows direct shortcut.
        clear_route = graph.plan_route((-0.2, 1.0), (-0.2, -1.0), tall_bot)
        self.assertEqual(clear_route.waypoints, ((-0.2, -1.0),))

    def test_compile_field_graph_fake_field_ramps_ceilings_and_validation(self):
        """Catches disconnected or obstacle-crossing compiled graphs, missing ramp triples, and missing ramp speed caps."""
        class _FakeItem:
            def __init__(self, of, plan, band):
                self.kind = GeometryKind.SHAPE
                self.of = of
                self.alliance = Blank.NOT_APPLICABLE
                self.copy = 1
                self.pieces = (PlanPiece(plan=plan, band=band),)
                self.configurations = ()
                self.source = ItemSource()

        class _FakeSupply:
            drop_xyz = (-7.3, 3.2, 0.05)
            slot_drops_xy = ((-7.2, 3.1),)

        class _FakeField:
            boundary = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
            items = (
                _FakeItem("thing.center-block", ((-0.8, -0.8), (0.8, -0.8), (0.8, 0.8), (-0.8, 0.8)), (0.0, 1.4)),
                _FakeItem("thing.ridge", ((-0.5, 1.0), (0.5, 1.0), (0.5, 2.5), (-0.5, 2.5)), (0.0, 0.16)),
                _FakeItem("zone.under-bar", ((-0.5, -3.8), (0.5, -3.8), (0.5, -2.4), (-0.5, -2.4)), (0.0, 0.56)),
            )

            def item(self, of, alliance, copy):
                return next((i for i in self.items if i.of == of), None)

        graph = compile_field_graph(_FakeField(), supplies=(_FakeSupply(),))
        low_bot = BotEnvelope(width_m=0.80, upright_height_m=0.48, clearance_m=0.05, max_grade_deg=20.0, speed_mps=4.5)
        report = validate_corridor_graph(graph, low_bot)
        self.assertTrue(report.valid, report)
        self.assertEqual(report.disconnected_nodes, ())
        self.assertEqual(report.ramp_issues, ())
        self.assertTrue(any(n.endswith("_crest") for n in graph.points))
        self.assertTrue(any(n.region == "supply" for n in graph.points.values()))

        # Ramp approach speed cap decelerates smoothly toward the ramp crest.
        crest = next(n for nid, n in graph.points.items() if nid.endswith("_crest"))
        cap_on = ramp_approach_speed_cap(graph, (crest.x_m, crest.y_m), low_bot)
        cap_near = ramp_approach_speed_cap(graph, (crest.x_m - 0.9, crest.y_m), low_bot)
        cap_far = ramp_approach_speed_cap(graph, (-6.0, -3.0), low_bot)
        self.assertLess(cap_on, 2.5)
        self.assertLessEqual(cap_on, cap_near)
        self.assertAlmostEqual(cap_far, low_bot.speed_mps)

        # Failing control: injecting an edge straight through the solid center block fails validate_corridor_graph.
        bad_graph = CorridorGraph(
            points={"l": NavNode("l", -2.0, 0.0, "west"), "r": NavNode("r", 2.0, 0.0, "east")},
            edges=(NavEdge("l", "r"),),
            solid_polygons=graph.solid_polygons,
        )
        bad_report = validate_corridor_graph(bad_graph, low_bot)
        self.assertFalse(bad_report.valid)
        self.assertTrue(any(r == "obstacle_blocked" for _, _, r in bad_report.blocked_edges))

    def test_dock_approach_between_half_width_and_half_diag_does_not_backtrack(self):
        """Catches backward oscillation when docking near a structure (> half_width + margin, < half_diag + margin)."""
        dock_post = PolygonObstacle("thing.post blue 1", ((7.15, -0.35), (7.30, -0.35), (7.30, 0.35), (7.15, 0.35)), 0.0, 1.8)
        graph = CorridorGraph(
            points={"hub": NavNode("hub", 5.1, 0.0, "east"), "far": NavNode("far", 3.5, 0.0, "east")},
            edges=(NavEdge("far", "hub"),),
            solid_polygons=(dock_post,),
        )
        bot = BotEnvelope(width_m=0.84, upright_height_m=0.55, clearance_m=0.05, max_grade_deg=20.0, speed_mps=4.4)
        start_xy = (6.21, -0.16)
        dock_xy = (6.576, -0.138)  # 0.574 m from post: > 0.44 m (half_width + margin), < 0.614 m (half_diag + margin)

        # Direct shortcut allowed when clearance exceeds half_width + margin.
        route = graph.plan_route(start_xy, dock_xy, bot, margin_m=0.02)
        self.assertEqual(route.status, "reachable")
        self.assertEqual(route.waypoints, (dock_xy,))

        # Even with direct_same_region=False (single-anchor forward pruning), must not backtrack to hub (5.1, 0.0).
        route_no_sc = graph.plan_route(start_xy, dock_xy, bot, margin_m=0.02, direct_same_region=False)
        self.assertEqual(route_no_sc.status, "reachable")
        self.assertEqual(route_no_sc.waypoints, (dock_xy,))

        # Failing control: approaching inside half_width + margin (< 0.44 m) must still refuse the shortcut.
        too_close_xy = (6.80, -0.138)  # 0.35 m from post
        self.assertFalse(
            graph._can_shortcut(start_xy, too_close_xy, graph.points["hub"], graph.points["hub"], 1.12, 1.70, bot, 0.02, 2.0)
        )

    def test_passage_traversal_does_not_backtrack_on_coincident_grid_portal_node(self):
        """Catches backward oscillation when a grid node sits ~2 cm outside a ceiling-portal entrance."""
        low_zone = CeilingZone("under-arch-1", -4.24, -3.05, -4.03, -2.76, max_height_m=0.565)
        interior_wall = PolygonObstacle("thing.center-wall none 1", ((-4.3, -2.75), (-3.0, -2.75), (-3.0, 2.5), (-4.3, 2.5)), 0.0, 2.0)
        graph = CorridorGraph(
            points={
                "g_east": NavNode("g_east", -2.55, -3.415, "west"),
                "pass_east": NavNode("pass_east", -2.548, -3.395, "passage"),
                "pass_west": NavNode("pass_west", -4.742, -3.395, "passage"),
                "g_west": NavNode("g_west", -5.10, -3.415, "west"),
                "goal_hub": NavNode("goal_hub", -6.546, -1.675, "west"),
            },
            edges=(
                NavEdge("g_east", "pass_east"),
                NavEdge("pass_east", "pass_west", max_height_m=0.565, tag="under-arch-1"),
                NavEdge("pass_west", "g_west"),
                NavEdge("g_west", "goal_hub"),
            ),
            ceiling_zones=(low_zone,),
            solid_polygons=(interior_wall,),
        )
        stowed_bot = BotEnvelope(width_m=0.83, upright_height_m=0.525, clearance_m=0.06, max_grade_deg=25.0, speed_mps=4.4)
        # Robot already inside the low passage at x=-3.51 heading west (-X) toward (-6.546, -1.675).
        route = graph.plan_route((-3.51, -3.43), (-6.546, -1.675), stowed_bot, margin_m=0.02)
        self.assertEqual(route.status, "reachable")
        self.assertLess(
            route.waypoints[0][0],
            -3.51,
            f"Robot inside passage was told to backtrack east to {route.waypoints[0]} instead of exiting west: {route.waypoints}",
        )

        # Control: tall robot cannot route through the low-ceiling passage edge.
        tall_bot = BotEnvelope(width_m=0.83, upright_height_m=0.75, clearance_m=0.06, max_grade_deg=25.0, speed_mps=4.4)
        tall_route = graph.plan_route((-2.55, -3.415), (-6.546, -1.675), tall_bot, margin_m=0.02)
        self.assertEqual(tall_route.status, "blocked")

    def test_polygon_aabb_pruning_matches_bruteforce_exact_parity(self):
        """Catches false AABB rejections or stale cached bbox values changing polygon clearance or crossing answers."""
        rng = random.Random(20261229)
        polys: list[PolygonObstacle] = []
        for idx in range(40):
            cx, cy = rng.uniform(-9.0, 9.0), rng.uniform(-5.0, 5.0)
            r = rng.uniform(0.15, 0.9)
            verts = tuple((cx + r * rng.uniform(0.4, 1.0) * (1 if k in (0, 3) else -1),
                           cy + r * rng.uniform(0.4, 1.0) * (1 if k in (2, 3) else -1)) for k in range(4))
            z0 = rng.uniform(0.0, 1.2)
            polys.append(PolygonObstacle(f"thing.box none {idx}", verts, z0, z0 + rng.uniform(0.2, 1.5)))

        def _brute_min_dist(a, b, obs_list, z_lo, z_hi):
            best = float("inf")
            mx, my = 0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])
            for obs in obs_list:
                if obs.z0 >= z_hi - 0.01 or obs.z1 <= z_lo + 0.01 or len(obs.plan) < 3:
                    continue
                if _pt_in_poly(a, obs.plan) or _pt_in_poly(b, obs.plan) or _pt_in_poly((mx, my), obs.plan):
                    return 0.0
                for i in range(len(obs.plan)):
                    c, d = obs.plan[i], obs.plan[(i + 1) % len(obs.plan)]
                    if _segs_hit(a, b, c, d):
                        return 0.0
                    best = min(
                        best,
                        dist_pt_seg(c[0], c[1], a[0], a[1], b[0], b[1]),
                        dist_pt_seg(a[0], a[1], c[0], c[1], d[0], d[1]),
                        dist_pt_seg(b[0], b[1], c[0], c[1], d[0], d[1]),
                    )
            return best

        # Check bbox population and duck-typed fallback.
        for obs in polys:
            self.assertEqual(obs.bbox, (min(p[0] for p in obs.plan), max(p[0] for p in obs.plan), min(p[1] for p in obs.plan), max(p[1] for p in obs.plan)))
        duck = SimpleNamespace(plan=((1.0, 2.0), (3.0, 2.0), (2.0, 5.0)), z0=0.0, z1=1.0)
        self.assertEqual(_obs_bbox(duck), (1.0, 3.0, 2.0, 5.0))
        duck_zero = SimpleNamespace(plan=((1.0, 2.0), (3.0, 2.0), (2.0, 5.0)), z0=0.0, z1=1.0, bbox=(0.0, 0.0, 0.0, 0.0))
        self.assertEqual(_obs_bbox(duck_zero), (1.0, 3.0, 2.0, 5.0))
        origin_poly = PolygonObstacle("thing.origin none 0", ((0.0, 0.0), (0.0, 0.0), (0.0, 0.0)), 0.0, 1.0)
        self.assertEqual(_obs_bbox(origin_poly), (0.0, 0.0, 0.0, 0.0))

        for _ in range(150):
            a = (rng.uniform(-9.5, 9.5), rng.uniform(-5.5, 5.5))
            b = (rng.uniform(-9.5, 9.5), rng.uniform(-5.5, 5.5))
            z_lo = rng.uniform(0.0, 0.8)
            z_hi = z_lo + rng.uniform(0.3, 1.2)
            req = rng.uniform(0.05, 0.65)
            got = min_distance_to_solid_polygons(a, b, polys, z_lo, z_hi)
            exp = _brute_min_dist(a, b, polys, z_lo, z_hi)
            self.assertEqual(got, exp)
            self.assertEqual(seg_crosses_solid_polygons(a, b, polys, z_lo, z_hi, req), exp < req)

        # Failing control: a thin polygon directly on segment (0,0)->(2,0) with a bogus distant bbox
        # proves seg_crosses_solid_polygons actively trusts _obs_bbox and can miss if bbox is wrong.
        blocker = SimpleNamespace(plan=((0.9, -0.5), (1.1, -0.5), (1.1, 0.5), (0.9, 0.5)), z0=0.0, z1=1.0, bbox=(90.0, 91.0, 90.0, 91.0))
        real_blocker = PolygonObstacle("thing.wall none 1", blocker.plan, 0.0, 1.0)
        self.assertTrue(seg_crosses_solid_polygons((0.0, 0.0), (2.0, 0.0), (real_blocker,), 0.0, 1.0, 0.1))
        self.assertFalse(seg_crosses_solid_polygons((0.0, 0.0), (2.0, 0.0), (blocker,), 0.0, 1.0, 0.1))

    def test_string_pull_and_nearest_point_honor_half_width_obstacle_clearance(self):
        """Catches waypoint string-pulling and anchor snapping cutting through narrow obstacle gaps (< half_width + margin)."""
        # Post sits at x=7.16..7.26 and end wall sits at x=8.26..8.40 (1.00 m gap).
        # Straight path at x=7.65 clears the post by 0.39 m (> 0.28 * 0.83 = 0.232 m, < 0.50 * 0.83 + 0.02 = 0.435 m).
        post_top = PolygonObstacle("thing.post none 1", ((7.16, 0.68), (7.26, 0.68), (7.26, 0.74), (7.16, 0.74)), 0.0, 1.8)
        post_bot = PolygonObstacle("thing.post none 2", ((7.16, -0.16), (7.26, -0.16), (7.26, -0.10), (7.16, -0.10)), 0.0, 1.8)
        end_wall = PolygonObstacle("thing.end-wall none 1", ((8.26, -0.40), (8.40, -0.40), (8.40, 1.00), (8.26, 1.00)), 0.0, 1.8)
        graph = CorridorGraph(
            points={
                "north": NavNode("north", 7.65, 1.70, "east"),
                "west_n": NavNode("west_n", 5.20, 1.70, "east"),
                "west_s": NavNode("west_s", 5.20, -1.70, "east"),
                "south": NavNode("south", 7.65, -1.70, "east"),
            },
            edges=(
                NavEdge("north", "west_n"),
                NavEdge("west_n", "west_s"),
                NavEdge("west_s", "south"),
            ),
            solid_polygons=(post_top, post_bot, end_wall),
        )
        wide_bot = BotEnvelope(width_m=0.83, upright_height_m=0.50, clearance_m=0.05, max_grade_deg=20.0, speed_mps=4.4)
        route = graph.plan_route((7.65, 1.65), (7.65, -1.65), wide_bot, margin_m=0.02)
        self.assertEqual(route.status, "reachable")
        self.assertGreater(len(route.waypoints), 1, f"Wide bot must detour instead of string-pulling through 0.39 m clearance: {route.waypoints}")
        self.assertLess(min(x for x, _ in route.waypoints), 6.0)

        # nearest_point must skip a CLOSER anchor separated by the narrow post gap when a clear anchor exists.
        anchor_gap_graph = CorridorGraph(
            points={
                "behind_post": NavNode("behind_post", 7.65, -0.70, "east"),
                "clear_north": NavNode("clear_north", 5.00, 1.65, "east"),
            },
            edges=(NavEdge("behind_post", "clear_north"),),
            solid_polygons=(post_top, post_bot, end_wall),
        )
        self.assertEqual(
            anchor_gap_graph.nearest_point((7.65, 1.65), env=wide_bot, margin_m=0.02).node_id,
            "clear_north",
        )

        # Monotonic approach toward a wall/dock endpoint must remain allowed (not treated as mid-segment pinch).
        dock_wall = PolygonObstacle("thing.dock-wall none 1", ((-0.6, -3.7), (0.6, -3.7), (0.6, -3.1), (-0.6, -3.1)), 0.0, 0.55)
        dock_graph = CorridorGraph(
            points={"mid": NavNode("mid", 0.0, 0.0, "mid")},
            edges=(),
            solid_polygons=(dock_wall,),
        )
        dock_route = dock_graph.plan_route((-0.4, -2.3), (-0.4, -2.83), wide_bot, margin_m=0.02)
        self.assertEqual(dock_route.status, "reachable")
        self.assertEqual(dock_route.waypoints, ((-0.4, -2.83),))

        # Failing control: a narrower robot (0.50 m wide -> half_width + margin = 0.27 m < 0.39 m) may take the direct shortcut.
        narrow_bot = BotEnvelope(width_m=0.50, upright_height_m=0.50, clearance_m=0.05, max_grade_deg=20.0, speed_mps=4.4)
        narrow_route = graph.plan_route((7.65, 1.65), (7.65, -1.65), narrow_bot, margin_m=0.02)
        self.assertEqual(narrow_route.status, "reachable")
        self.assertEqual(narrow_route.waypoints, ((7.65, -1.65),))


if __name__ == "__main__":
    unittest.main()
