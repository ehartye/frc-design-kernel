"""Wave 10 regression tests: value-diffed referee _changed, sparse snapshots, corridor anchor cache, supply filtering, and bare area matching."""

from types import SimpleNamespace
import unittest

from frc_design_kernel.trials.concept_geometry import _enclosing_zone_key
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.role_ai import load_role_policy, match_policy_area
from game_model.field import Piece
from game_model.geometry_types import GeometryItem, GeometryKind, ItemSource, PlanPiece
from game_model.referee import Referee
from game_model.vocab import Alliance, Blank
import tests.game_model.referee_yard as yard


class TestWave10SpeedAndSupplies(unittest.TestCase):
    def test_world_changed_ignores_unchanged_pieces_and_preserves_running_parity(self):
        """Catches a regression where world changed ignores unchanged pieces and preserves running parity no longer holds."""
        season = yard.season()
        field = yard.geometry()
        ref_run = Referee(season, field, running=True).begin()
        ref_oracle = Referee(season, field, running=False).begin()
        robots = {
            "B1": {"alliance": "BLUE", "slot": 1, "parts": {"ROBOT": {"plan": [[-2.0, -0.3], [-1.3, -0.3], [-1.3, 0.3], [-2.0, 0.3]], "band": [0.05, 0.5]}, "BUMPERS": {"plan": [[-2.0, -0.3], [-1.3, -0.3], [-1.3, 0.3], [-2.0, 0.3]], "band": [0.05, 0.2]}}},
            "B2": {"alliance": "BLUE", "slot": 2, "parts": {"ROBOT": {"plan": [[-2.0, 0.5], [-1.3, 0.5], [-1.3, 1.1], [-2.0, 1.1]], "band": [0.05, 0.5]}, "BUMPERS": {"plan": [[-2.0, 0.5], [-1.3, 0.5], [-1.3, 1.1], [-2.0, 1.1]], "band": [0.05, 0.2]}}},
            "R1": {"alliance": "RED", "slot": 1, "parts": {"ROBOT": {"plan": [[1.3, -0.3], [2.0, -0.3], [2.0, 0.3], [1.3, 0.3]], "band": [0.05, 0.5]}, "BUMPERS": {"plan": [[1.3, -0.3], [2.0, -0.3], [2.0, 0.3], [1.3, 0.3]], "band": [0.05, 0.2]}}},
            "R2": {"alliance": "RED", "slot": 2, "parts": {"ROBOT": {"plan": [[1.3, 0.5], [2.0, 0.5], [2.0, 1.1], [1.3, 1.1]], "band": [0.05, 0.5]}, "BUMPERS": {"plan": [[1.3, 0.5], [2.0, 0.5], [2.0, 1.1], [1.3, 1.1]], "band": [0.05, 0.2]}}},
        }
        piece_kind = season.of_type(Piece)[0].id
        pieces = {f"p{i}": {"kind": piece_kind, "at": [0.0, -1.0 + 0.1 * i, 0.1]} for i in range(10)}
        snap0 = {"t": 0.0, "robots": robots, "pieces": pieces}
        ref_run.step(snap0)
        ref_oracle.step(snap0)
        # Re-sending identical pieces with only p0 moved should only mark p0 changed (not p1..p9).
        pieces2 = dict(pieces)
        pieces2["p0"] = {"kind": piece_kind, "at": [-0.5, 0.0, 0.1]}
        snap1 = {"t": 1.0, "robots": robots, "pieces": pieces2}
        ref_run.step(snap1)
        ref_oracle.step(snap1)
        self.assertIn("p0", ref_run.world.changed)
        self.assertNotIn("p1", ref_run.world.changed)
        self.assertNotIn("p9", ref_run.world.changed)
        self.assertEqual(ref_run.end(), ref_oracle.end())

    def test_enclosing_zone_key_ignores_mirrored_whole_field_rule_volumes_and_prefers_neutral(self):
        """Catches a regression where enclosing zone key ignores mirrored whole field rule volumes and prefers neutral no longer holds."""
        full_plan = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
        field = SimpleNamespace(
            boundary=full_plan,
            items=(
                GeometryItem(of="zone.bumper-zone", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=ItemSource(), pieces=(PlanPiece(plan=full_plan, band=(0.0, 0.5)),)),
                GeometryItem(of="zone.bumper-zone", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=ItemSource(), pieces=(PlanPiece(plan=full_plan, band=(0.0, 0.5)),)),
                GeometryItem(of="zone.field", alliance=Blank.NOT_APPLICABLE, copy=1, kind=GeometryKind.SHAPE, source=ItemSource(), pieces=(PlanPiece(plan=full_plan, band=(0.0, 3.0)),)),
            ),
        )
        self.assertEqual(_enclosing_zone_key(field, (0.0, 0.0)), "zone.field none 1")

    def test_bare_and_copy_qualified_stock_areas_match_without_allowing_opponent_zones(self):
        """Catches a regression where bare and copy qualified stock areas match without allowing opponent zones no longer holds."""
        pol = load_role_policy(
            {
                "format": 1,
                "label": "bare-area-test",
                "behaviors": [{"module": "collect_stock", "priority": 2.0}],
                "stock_selector": {"module": "nearest", "areas": {"zone.wing": {"priority": 2.0, "max_route_m": 20.0}}},
            },
            native_areas=("zone.wing blue 1", "zone.wing red 1", "zone.field none 1"),
        )
        self.assertIsNotNone(match_policy_area("zone.wing blue 1", pol.areas, opp_tag=" red "))
        self.assertIsNone(match_policy_area("zone.wing red 1", pol.areas, opp_tag=" red "))
        self.assertIsNone(match_policy_area("zone.field none 1", pol.areas, opp_tag=" red "))

    def test_corridor_anchor_cache_reuses_and_returns_nearest_node(self):
        """Catches a regression where corridor anchor cache reuses and returns nearest node no longer holds."""
        g = CorridorGraph(
            points={"a": NavNode("a", 0.0, 0.0), "b": NavNode("b", 4.0, 0.0)},
            edges=(NavEdge("a", "b"),),
        )
        env = BotEnvelope(width_m=0.8, upright_height_m=0.5, clearance_m=0.05, max_grade_deg=15.0, speed_mps=4.0)
        p1 = g.nearest_point((0.2, 0.1), env=env)
        p2 = g.nearest_point((0.2, 0.1), env=env)
        self.assertEqual(p1.node_id, "a")
        self.assertIs(p1, p2)
        self.assertEqual(len(g._anchor_cache), 1)


if __name__ == "__main__":
    unittest.main()
