"""Tests for grouping/helper-achievement discovery, multi-piece tiered & stacked scoring,
stepped-platform endgame climbs + elevated prematch starts, split-field corridor validation,
alliance-side ref_node pose sampling, and NotStated piece mass fallbacks.

Each test states the failure it catches in its docstring and includes a control proving the
check can fail.
"""

from __future__ import annotations

from pathlib import Path
import unittest

from game_model import Award
from game_model.geometry import read_geometry
from game_model.referee import Referee
from game_model.snapshots import read_snapshot

from frc_design_kernel.trials.concept_endgame import (
    EndgamePortSpec,
    discover_endgame_targets,
    discover_park_platforms,
    resolve_start_platform_for_pose,
)
from frc_design_kernel.trials.concept_field import PlacementLedger, resolve_piece_specs
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    StockSeed,
    normalize_piece_token,
    piece_matches,
)
from frc_design_kernel.trials.corridor_compiler import (
    compile_field_graph,
    validate_corridor_graph,
)
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CorridorGraph, NavNode
from frc_design_kernel.trials.placement_rules import (
    build_piece_alias_map,
    canonical_piece_id,
    is_opening_period_award,
    is_perimeter_wall_id,
)
from frc_design_kernel.trials.role_types import AreaPolicy, BehaviorSpec, RolePolicy
from frc_design_kernel.trials.spatial_oracle import discover_scoring_targets_from_field

ROOT = Path(__file__).resolve().parent.parent
S_2015 = ROOT / "seasons" / "2015"
S_2019 = ROOT / "seasons" / "2019"


def _scorer_policy(areas: list[str], *, endgame: bool = False) -> RolePolicy:
    behs = [BehaviorSpec("score_target", 70, {}), BehaviorSpec("collect_stock", 50, {})]
    if endgame:
        behs.append(BehaviorSpec("endgame_climb", 90, {"start_s": 120.0}))
    return RolePolicy(
        label="scorer",
        retrieval="nearest",
        areas={a: AreaPolicy(True, 25.0, 20.0) for a in areas},
        behaviors=tuple(behs),
        decision_interval_s=0.3,
        commitment_s=1.0,
        confirm_s=0.2,
        recovery_s=0.5,
        cooldown_s=1.0,
    )


class MultiTierStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.season = read_snapshot(S_2019 / "snapshot.json")
        cls.field = read_geometry(S_2019 / "field")

    def test_grouping_discovery_and_complete_structure_rp(self) -> None:
        """Catches target discovery returning zero targets or empty completion rules when
        alliances score pieces via ThingKind.GROUPING members, and catches low-reach bots
        being granted upper-tier or completion bonuses. Control: low release height omits
        upper tiers and suppresses the completion state assertion."""
        tgts = discover_scoring_targets_from_field(self.season, self.field)
        blue_ids = {t.resolved_id for t in tgts if t.alliance == "BLUE"}
        self.assertTrue(any(tid.startswith("thing.rocket blue 1#") and tid.endswith("@1.97") for tid in blue_ids))
        self.assertTrue(any(tid.startswith("thing.cargo-ship blue 1#") for tid in blue_ids))
        self.assertFalse(any("nosecone" in tid for tid in blue_ids))
        self.assertFalse(any("alliance-wall" in tid or "guardrail" in tid for tid in blue_ids))

        # Control: a low-reach robot cannot see upper rocket tiers.
        low_bot = ConceptRobotSpec(
            "low", "Low", 0.70, 0.70, 0.08, 0.65, 1.0, 0.35, 50.0, 4.0, 4.5, 5.0, 2, 0.1,
            (IntakePortSpec("in", "front", 0.60, 0.12, 0.8, 0.25, pieces=("piece.cargo", "piece.hatch-panel")),),
            (OutputPortSpec("out", "front", "place", 0.35, place_height_min_m=0.20, place_height_max_m=0.95, pieces=("piece.cargo", "piece.hatch-panel")),),
        )
        low_tgts = discover_scoring_targets_from_field(self.season, self.field, bot_spec=low_bot)
        self.assertTrue(all(t.center_xyz[2] <= 0.98 for t in low_tgts))

        # Ledger asserts piece-specific scoring states and completion state only when full + high reach.
        ledger_hi = PlacementLedger(self.season, self.field)
        emitted: list[dict] = []
        for i in range(6):
            emitted.extend(ledger_hi.record_placement("r1-h", "BLUE", f"hp-{i}", "thing.rocket blue 1", piece_kind="piece.hatch-panel", release_height_max_m=2.10))
        for i in range(6):
            emitted.extend(ledger_hi.record_placement("r1-c", "BLUE", f"cg-{i}", "thing.rocket blue 1", piece_kind="piece.cargo", release_height_max_m=2.10))
        states = {a["state"] for a in emitted}
        self.assertIn("ach.hatch-panel-scored", states)
        self.assertIn("ach.cargo-scored", states)
        self.assertIn("ach.complete-rocket", states)

        # Control: insufficient release height suppresses completion even with 6+6 pieces.
        ledger_lo = PlacementLedger(self.season, self.field)
        emitted_lo: list[dict] = []
        for i in range(6):
            emitted_lo.extend(ledger_lo.record_placement("r1-h", "BLUE", f"hp-{i}", "thing.rocket blue 1", piece_kind="piece.hatch-panel", release_height_max_m=1.20))
            emitted_lo.extend(ledger_lo.record_placement("r1-c", "BLUE", f"cg-{i}", "thing.rocket blue 1", piece_kind="piece.cargo", release_height_max_m=1.20))
        self.assertNotIn("ach.complete-rocket", {a["state"] for a in emitted_lo})

    def test_stepped_platform_endgame_and_elevated_start_exclusion(self) -> None:
        """Catches opening-period awards leaking into endgame climb targets, perimeter walls
        being misclassified as climb bars, and missing stepped platform climb/start elevations.
        Control: off-platform start returns None and perimeter walls are rejected."""
        eg = discover_endgame_targets(self.season, self.field)
        blue_keys = [sp.key for sp in eg["BLUE"]]
        self.assertEqual(
            blue_keys,
            ["thing.hab-level-1 blue 1", "thing.hab-level-2 blue 1", "thing.hab-level-2 blue 2", "thing.hab-level-3 blue 1"],
        )
        by_key = {sp.key: sp for sp in eg["BLUE"]}
        self.assertEqual(by_key["thing.hab-level-1 blue 1"].points_by_period["TELEOP"], 3.0)
        self.assertEqual(by_key["thing.hab-level-2 blue 1"].points_by_period["TELEOP"], 6.0)
        self.assertEqual(by_key["thing.hab-level-3 blue 1"].points_by_period["TELEOP"], 12.0)
        self.assertFalse(any("sandstorm" in a for sp in eg["BLUE"] for a in sp.award_ids))
        self.assertTrue(is_perimeter_wall_id("thing.alliance-wall"))
        self.assertFalse(is_perimeter_wall_id("thing.hab-level-3"))

        pk = discover_park_platforms(self.season, self.field)
        self.assertEqual(resolve_start_platform_for_pose(pk, "BLUE", (6.5, 0.0)), ("thing.hab-level-1 blue 1", 0.0635))
        self.assertEqual(resolve_start_platform_for_pose(pk, "BLUE", (7.65, 1.1)), ("thing.hab-level-2 blue 1", 0.2286))
        self.assertIsNone(resolve_start_platform_for_pose(pk, "BLUE", (4.0, 0.0)))  # control: floor start

        for aw in self.season.of_type(Award):
            if "sandstorm-bonus" in aw.id:
                self.assertTrue(is_opening_period_award(aw))
            elif "hab-climb" in aw.id:
                self.assertFalse(is_opening_period_award(aw))

    def test_not_stated_piece_masses_are_positive_fallbacks(self) -> None:
        """Catches NotStated piece mass propagating a None/zero mass or polluting across
        heterogeneous groupings. Control: explicit mass overrides still replace fallback."""
        specs = resolve_piece_specs(self.season, default_mass_kg=0.22)
        self.assertGreater(specs["piece.cargo"].mass_kg, 0.0)
        self.assertGreater(specs["piece.hatch-panel"].mass_kg, 0.0)
        over = resolve_piece_specs(self.season, default_mass_kg=0.22, overrides={"piece.cargo": (0.16, 0.45)})
        self.assertAlmostEqual(over["piece.cargo"].mass_kg, 0.45, places=4)


class StackingAndSplitFieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.season = read_snapshot(S_2015 / "snapshot.json")
        cls.field = read_geometry(S_2015 / "field")

    def test_piece_term_slug_aliases_and_homogeneous_mass_fallback(self) -> None:
        """Catches piece matching failing on slugified Piece.term tokens or heterogeneous
        groupings copying heavy rigid-piece mass onto a light NotStated piece. Control:
        mismatched tokens still return False."""
        aliases = build_piece_alias_map(self.season)
        self.assertEqual(canonical_piece_id("recycling-container", aliases), "piece.rc")
        self.assertEqual(canonical_piece_id("RECYCLING CONTAINER", aliases), "piece.rc")
        self.assertEqual(normalize_piece_token("Gray TOTE"), "gray-tote")
        self.assertTrue(piece_matches(("piece.gray-tote",), "Gray TOTE"))
        self.assertFalse(piece_matches(("piece.gray-tote",), "piece.rc"))

        specs = resolve_piece_specs(self.season, default_mass_kg=0.22)
        self.assertAlmostEqual(specs["piece.litter"].mass_kg, 0.22, places=4)  # NotStated fallback, not 3.54 kg
        self.assertAlmostEqual(specs["piece.yellow-tote"].mass_kg, specs["piece.gray-tote"].mass_kg, places=4)

    def test_stacked_ledger_levels_and_container_bonus_fallback(self) -> None:
        """Catches helper-achievement discovery missing stack levels, container-bonus pairing,
        and fallback zone scoring. Control: scoring bonus piece without a primary container
        falls back to the zone award instead of claiming the bonus."""
        ledger = PlacementLedger(self.season, self.field)
        # First place bonus piece with zero containers -> fallback zone award.
        fb = ledger.record_placement("p1", "BLUE", "lt-0", "thing.scoring-platform blue 1", piece_kind="piece.litter")
        self.assertEqual([a["state"] for a in fb], ["ach.litter-in-landfill"])

        # Stack 3 gray totes then score container -> level 4 (bounded by release height).
        for i in range(3):
            gt = ledger.record_placement("p1", "BLUE", f"gt-{i}", "thing.scoring-platform blue 1", piece_kind="piece.gray-tote", release_height_max_m=1.80, piece_height_m=0.307)
            self.assertEqual([a["state"] for a in gt], ["ach.gray-tote-scored"])
        rc = ledger.record_placement("p1", "BLUE", "rc-1", "thing.scoring-platform blue 1", piece_kind="piece.rc", release_height_max_m=1.80, piece_height_m=0.307)
        self.assertEqual([a["state"] for a in rc], ["ach.rc-level-4"])

        # Now litter pairs with the scored container -> bonus award.
        lt_bonus = ledger.record_placement("p1", "BLUE", "lt-1", "thing.scoring-platform blue 1", piece_kind="piece.litter")
        self.assertEqual([a["state"] for a in lt_bonus], ["ach.rc-with-litter"])

        # Control: stack cap keeps a low-reach robot at level 1.
        low_ledger = PlacementLedger(self.season, self.field)
        rc_low = low_ledger.record_placement("p1", "BLUE", "rc-lo", "thing.scoring-platform blue 1", piece_kind="piece.rc", release_height_max_m=0.25, piece_height_m=0.307)
        self.assertEqual([a["state"] for a in rc_low], ["ach.rc-level-1"])

    def test_alliance_side_ref_node_and_split_field_validation(self) -> None:
        """Catches BLUE approach poses on a central shared divider being sampled on RED's side
        and split-field corridor validation falsely failing when a full-width barrier divides
        the field. Control: a genuinely isolated node inside one half still fails validation."""
        gr = compile_field_graph(self.field)
        env = BotEnvelope(width_m=0.80, upright_height_m=1.10, clearance_m=0.05, max_grade_deg=20.0, speed_mps=4.0)
        report = validate_corridor_graph(gr, env)
        self.assertTrue(report.valid, f"expected valid split-field graph, got {report}")
        self.assertEqual(report.disconnected_nodes, ())

        tgts = discover_scoring_targets_from_field(self.season, self.field, graph=gr)
        blue_step = next(t for t in tgts if t.alliance == "BLUE" and t.support_key == "thing.step none 1")
        red_step = next(t for t in tgts if t.alliance == "RED" and t.support_key == "thing.step none 1")
        self.assertGreater(blue_step.shoot_xy[0], 0.0)
        self.assertLess(red_step.shoot_xy[0], 0.0)

        # Control: add an isolated node on the east half and ensure validation catches it.
        bad_nodes = dict(gr.points)
        bad_nodes["isolated_east"] = NavNode("isolated_east", 6.2, -3.5, region="east")
        bad_graph = CorridorGraph(bad_nodes, list(gr.edges), ceiling_zones=gr.ceiling_zones, solid_polygons=gr.solid_polygons)
        bad_report = validate_corridor_graph(bad_graph, env)
        self.assertFalse(bad_report.valid)
        self.assertIn("isolated_east", bad_report.disconnected_nodes)

    def test_kinematic_match_scores_auto_and_opening_bonuses(self) -> None:
        """Catches end-to-end kinematic Referee scoring regressing on elevated prematch starts
        (opening bonuses) and auto-zone set scoring, or failing to keep both alliances clean.
        Control: floor-starting robots earn zero opening-platform start bonuses."""
        s19 = read_snapshot(S_2019 / "snapshot.json")
        f19 = read_geometry(S_2019 / "field")
        gr19 = compile_field_graph(f19)
        t19 = discover_scoring_targets_from_field(s19, f19)
        eg19 = discover_endgame_targets(s19, f19)
        t19_map = {"BLUE": tuple(t for t in t19 if t.alliance == "BLUE"), "RED": tuple(t for t in t19 if t.alliance == "RED")}
        bot19 = ConceptRobotSpec(
            "b19", "Placer", 0.70, 0.70, 0.08, 0.65, 2.2, 0.35, 50.0, 4.2, 4.8, 5.0, 2, 0.1,
            (IntakePortSpec("in", "front", 0.60, 0.12, 0.8, 0.25, acquire_max_m=0.60, pieces=("piece.cargo", "piece.hatch-panel")),),
            (OutputPortSpec("out", "front", "place", 0.35, success_fraction=1.0, place_height_min_m=0.20, place_height_max_m=2.10, pieces=("piece.cargo", "piece.hatch-panel")),),
            endgame=EndgamePortSpec(enabled=True, climb_s=2.0, reach_height_m=0.80, climb_periods=("TELEOP",)),
        )
        stock19 = tuple(
            [StockSeed(f"hp-b{i}", "piece.hatch-panel", (4.5, -2.5 + i * 0.6, 0.10), "zone.field none 1") for i in range(4)]
            + [StockSeed(f"cg-b{i}", "piece.cargo", (3.8, -2.5 + i * 0.6, 0.16), "zone.field none 1") for i in range(4)]
            + [StockSeed(f"hp-r{i}", "piece.hatch-panel", (-4.5, -2.5 + i * 0.6, 0.10), "zone.field none 1") for i in range(4)]
            + [StockSeed(f"cg-r{i}", "piece.cargo", (-3.8, -2.5 + i * 0.6, 0.16), "zone.field none 1") for i in range(4)]
        )
        sc19 = ConceptMatchScenario(
            "t19-unit", "Test", "concept",
            (
                RobotEntry("b1", "BLUE", 1, bot19, _scorer_policy(["zone.field none 1"], endgame=True), (6.5, 0.0), 3.1416),
                RobotEntry("b2", "BLUE", 2, bot19, _scorer_policy(["zone.field none 1"], endgame=True), (7.65, 1.1), 3.1416),
                RobotEntry("b3", "BLUE", 3, bot19, _scorer_policy(["zone.field none 1"], endgame=True), (6.5, -1.1), 3.1416),
                RobotEntry("r1", "RED", 1, bot19, _scorer_policy(["zone.field none 1"], endgame=True), (-6.5, 0.0), 0.0),
                RobotEntry("r2", "RED", 2, bot19, _scorer_policy(["zone.field none 1"], endgame=True), (-7.65, 1.1), 0.0),
                RobotEntry("r3", "RED", 3, bot19, _scorer_policy(["zone.field none 1"], endgame=True), (-6.5, -1.1), 0.0),
            ),
            stock19, 0.18, 0.22, gr19, t19_map, eg19,
        )
        res = run_kinematic_concept_match(s19, f19, sc19, save_frames=False)
        al = res["nativeOutcome"]["readings"][0]["score"]["alliances"]
        blue_rows = {ln["row"] for ln in al["BLUE"]["lines"]}
        red_rows = {ln["row"] for ln in al["RED"]["lines"]}
        self.assertGreater(al["BLUE"]["match_points"]["si"], 0.0)
        self.assertGreater(al["RED"]["match_points"]["si"], 0.0)
        self.assertTrue("award.sandstorm-bonus-1" in blue_rows and "award.sandstorm-bonus-2" in blue_rows)
        self.assertTrue("award.sandstorm-bonus-1" in red_rows and "award.sandstorm-bonus-2" in red_rows)
        self.assertEqual(res["summary"]["matchQc"]["failures"], [])

        # Control: floor-starting robots earn zero opening-platform start bonuses.
        sc_floor = ConceptMatchScenario(
            "t19-floor", "Floor Control", "concept",
            (
                RobotEntry("b1", "BLUE", 1, bot19, _scorer_policy(["zone.field none 1"], endgame=False), (4.0, 0.0), 3.1416),
                RobotEntry("b2", "BLUE", 2, bot19, _scorer_policy(["zone.field none 1"], endgame=False), (4.0, 1.1), 3.1416),
                RobotEntry("b3", "BLUE", 3, bot19, _scorer_policy(["zone.field none 1"], endgame=False), (4.0, -1.1), 3.1416),
                RobotEntry("r1", "RED", 1, bot19, _scorer_policy(["zone.field none 1"], endgame=False), (-4.0, 0.0), 0.0),
                RobotEntry("r2", "RED", 2, bot19, _scorer_policy(["zone.field none 1"], endgame=False), (-4.0, 1.1), 0.0),
                RobotEntry("r3", "RED", 3, bot19, _scorer_policy(["zone.field none 1"], endgame=False), (-4.0, -1.1), 0.0),
            ),
            (), 0.18, 0.22, gr19, t19_map, eg19,
        )
        res_floor = run_kinematic_concept_match(s19, f19, sc_floor, seconds=20.0, save_frames=False)
        floor_al = res_floor["nativeOutcome"]["readings"][0]["score"]["alliances"]
        self.assertFalse(any("sandstorm-bonus" in ln["row"] for ln in floor_al["BLUE"]["lines"]))
        self.assertFalse(any("sandstorm-bonus" in ln["row"] for ln in floor_al["RED"]["lines"]))

        # Verify 2015 auto-zone set scoring for both alliances.
        gr15 = compile_field_graph(self.field)
        t15 = discover_scoring_targets_from_field(self.season, self.field, graph=gr15)
        t15_map = {"BLUE": tuple(t for t in t15 if t.alliance == "BLUE"), "RED": tuple(t for t in t15 if t.alliance == "RED")}
        bot15 = ConceptRobotSpec(
            "b15", "Stacker", 0.70, 0.70, 0.08, 0.65, 2.0, 0.35, 50.0, 4.0, 4.5, 5.0, 3, 0.1,
            (IntakePortSpec("in", "front", 0.65, 0.12, 0.8, 0.25, acquire_max_m=0.80, pieces=("piece.gray-tote", "piece.yellow-tote", "piece.rc", "piece.litter")),),
            (OutputPortSpec("out", "front", "place", 0.35, success_fraction=1.0, place_height_min_m=0.15, place_height_max_m=1.95, pieces=("piece.gray-tote", "piece.yellow-tote", "piece.rc", "piece.litter")),),
        )
        sc15 = ConceptMatchScenario(
            "t15-auto", "Auto Set", "concept",
            (
                RobotEntry("b1", "BLUE", 1, bot15, _scorer_policy(["zone.auto blue 1", "zone.field none 1"]), (4.0, 0.0), 3.1416),
                RobotEntry("b2", "BLUE", 2, bot15, _scorer_policy(["zone.auto blue 1", "zone.field none 1"]), (4.0, 1.5), 3.1416),
                RobotEntry("b3", "BLUE", 3, bot15, _scorer_policy(["zone.auto blue 1", "zone.field none 1"]), (4.0, -1.5), 3.1416),
                RobotEntry("r1", "RED", 1, bot15, _scorer_policy(["zone.auto red 1", "zone.field none 1"]), (-4.0, 0.0), 0.0),
                RobotEntry("r2", "RED", 2, bot15, _scorer_policy(["zone.auto red 1", "zone.field none 1"]), (-4.0, 1.5), 0.0),
                RobotEntry("r3", "RED", 3, bot15, _scorer_policy(["zone.auto red 1", "zone.field none 1"]), (-4.0, -1.5), 0.0),
            ),
            (), 0.25, 0.22, gr15, t15_map,
        )
        res15 = run_kinematic_concept_match(self.season, self.field, sc15, seconds=20.0, save_frames=False)
        al15 = res15["nativeOutcome"]["readings"][0]["score"]["alliances"]
        self.assertIn("award.robot-set", {ln["row"] for ln in al15["BLUE"]["lines"]})
        self.assertIn("award.robot-set", {ln["row"] for ln in al15["RED"]["lines"]})


if __name__ == "__main__":
    unittest.main()
