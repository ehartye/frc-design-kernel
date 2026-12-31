"""Season-neutral tests and failing controls for Wave 1 conceptual fidelity fixes."""

from __future__ import annotations

from datetime import date
import hashlib
import unittest
from unittest.mock import patch

from game_model import (
    Achievement,
    Actor,
    Alliance,
    Award,
    Basis,
    Belonging,
    Blank,
    CheckedAt,
    Control,
    Copy,
    Count,
    Coverage,
    CreditEvent,
    DocKind,
    Document,
    Duration,
    Edges,
    Firmness,
    Game,
    InState,
    Instant,
    Judge,
    MatchLevel,
    Measure,
    Measured,
    Nature,
    Observed,
    PartRole,
    Per,
    Period,
    PeriodKind,
    Piece,
    Points,
    Season,
    Shape,
    Side,
    Source,
    SourceKind,
    Support,
    Tape,
    Tested,
    Thing,
    ThingKind,
    Touches,
    Unbounded,
    Zone,
    ZoneForm,
)
from game_model.geometry_types import (
    Configuration,
    FieldGeometry,
    GeometryItem,
    GeometryKind,
    ItemSource,
    PlanPiece,
)
from game_model.referee import Referee

from frc_design_kernel.trials.concept_endgame import EndgamePortSpec, discover_endgame_targets
from frc_design_kernel.trials.concept_field import PlacementLedger, initial_fms_assertions
from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
from frc_design_kernel.trials.concept_prematch_states import resolve_prematch_endgame_setup
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import CeilingZone, CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.match_qc_motion import active_sample, check_path_oscillation
from frc_design_kernel.trials.role_ai import load_role_policy
from frc_design_kernel.trials.solo_audit import _primary_lane_and_travel, estimate_expected_solo_score
from frc_design_kernel.trials.solo_audit_checks import _check_lane_fidelity
from frc_design_kernel.trials.solo_audit_scoring import (
    estimate_secondary_track,
    partition_primary_and_secondary_tracks,
)
from frc_design_kernel.trials.traffic import AgentState, _choose_tangent

NA = Blank.NOT_APPLICABLE


def _synth_src():
    doc = Document(
        id="doc.synth",
        label="Synthetic fixture book",
        kind=DocKind.MANUAL,
        version="1",
        issued=date(2000, 1, 1),
        location="tests/test_conceptual_fidelity_gaps.py",
        sha256=hashlib.sha256(b"synth-fidelity").hexdigest(),
    )
    return (
        Source(
            id="src.r1",
            label="Section R1",
            key="R1",
            kind=SourceKind.NUMBERED_RULE,
            document=doc,
            page=1,
            quote="Synthetic rule text",
            coverage=Coverage.COVERED,
        ),
    )


def _synth_prematch_pod_season_and_field():
    src = _synth_src()
    both = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
    game = Game(
        id="game", label="Synth Pod Match", sources=src, alliances=Count(2),
        robots_per_alliance=Count(3), teams_per_alliance=Count(3), match_end=Instant(40),
        momentary_under=Duration(3), continuous_over=Duration(10), year=2002,
    )
    p_auto = Period(id="period.auto", label="Auto", sources=src, kind=PeriodKind.PHASE, start=Instant(0), end=Instant(15), control=Control.AUTONOMOUS)
    p_tele = Period(id="period.teleop", label="Teleop", sources=src, kind=PeriodKind.PHASE, start=Instant(15), end=Instant(40), control=Control.DRIVER_OPERATED)
    field_t = Thing(id="thing.field", label="Field", sources=src, kind=ThingKind.FIELD, belongs=Belonging.SHARED, copies=Count(1), part_of=())
    carpet = Thing(id="thing.carpet", label="Carpet", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.SHARED, copies=Count(1), part_of=(field_t,))
    robot = Thing(id="thing.robot", label="Robot", sources=src, kind=ThingKind.ROBOT, belongs=Belonging.EACH_ALLIANCE, copies=Count(3), part_of=())
    bumpers = Thing(id="thing.bumpers", label="Bumpers", sources=src, kind=ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(robot,), roles=(PartRole.BUMPERS,))
    pod = Thing(id="thing.pod", label="Pod", sources=src, kind=ThingKind.MOVING_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(3), part_of=(field_t,))
    z_field = Zone(id="zone.field-space", label="Field Space", sources=src, form=ZoneForm.VOLUME, belongs=Belonging.SHARED, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.EXCLUDED, part_of=(field_t,))

    ach_pod_low = Achievement(
        id="ach.pod-low", label="Pod Low", sources=src, actor=Actor.ELEMENT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(pod,), decided_at=Instant(0)),
    )
    ach_pod_high = Achievement(
        id="ach.pod-high", label="Pod High", sources=src, actor=Actor.ELEMENT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(pod,), decided_at=Instant(0)),
    )
    ach_touch = Achievement(
        id="ach.touch-pod", label="Touch own pod", sources=src, actor=Actor.ROBOT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=(
            Touches(robot=Tested.ACTOR, part=robot, things=(Copy(of=pod, side=Side.OWN),), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT),
        )),
    )
    ach_on_pod = Achievement(
        id="ach.on-pod", label="On own pod", sources=src, actor=Actor.ROBOT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=(
            Measured(
                subject=ach_touch, measure=Measure.COUNT, basis=Basis.MEASURED,
                per=(Per.EACH_ROBOT,), least=Count(1), most=Count(1), edges=Edges.ALLOWED,
            ),
            Touches(robot=Tested.ACTOR, part=robot, things=(carpet,), excludes=(), via=(), within=(), touching=False, support=Support.CONTACT),
        )),
    )
    ach_on_low = Achievement(
        id="ach.on-low-pod", label="On low pod", sources=src, actor=Actor.ROBOT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=(
            InState(robot=Tested.ACTOR, state=ach_on_pod, holds=True),
            Touches(robot=Tested.ACTOR, part=robot, things=(Copy(of=ach_pod_low, side=Side.OWN),), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT),
        )),
    )
    ach_on_high = Achievement(
        id="ach.on-high-pod", label="On high pod", sources=src, actor=Actor.ROBOT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=(
            InState(robot=Tested.ACTOR, state=ach_on_pod, holds=True),
            Touches(robot=Tested.ACTOR, part=robot, things=(Copy(of=ach_pod_high, side=Side.OWN),), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT),
        )),
    )
    aw_low = Award(id="award.low-pod", label="Low Pod", sources=src, achievement=ach_on_low, value=Points(12),
                   during=(p_tele,), assessed=CheckedAt(at=Instant(40), reached_by=NA), levels=both, credit_event=CreditEvent.CHECKED)
    aw_high = Award(id="award.high-pod", label="High Pod", sources=src, achievement=ach_on_high, value=Points(6),
                    during=(p_tele,), assessed=CheckedAt(at=Instant(40), reached_by=NA), levels=both, credit_event=CreditEvent.CHECKED)

    season = Season([
        game, p_auto, p_tele, field_t, carpet, robot, bumpers, pod, z_field,
        ach_pod_low, ach_pod_high, ach_touch, ach_on_pod, ach_on_low, ach_on_high, aw_low, aw_high,
    ])
    isrc = ItemSource(cited=("R1",))

    def _pod_item(al: Alliance, copy_n: int, y_m: float, z_lo: float, z_hi: float) -> GeometryItem:
        plan = ((-0.10, y_m - 0.10), (0.10, y_m - 0.10), (0.10, y_m + 0.10), (-0.10, y_m + 0.10))
        return GeometryItem(
            of="thing.pod", alliance=al, copy=copy_n, kind=GeometryKind.SHAPE, source=isrc,
            configurations=(Configuration(name="as drawn", pieces=(PlanPiece(plan=plan, band=(z_lo, z_hi)),), source=isrc),),
        )

    items = (
        GeometryItem(of="thing.carpet", alliance=NA, copy=1, kind=GeometryKind.SHAPE, source=isrc,
                     pieces=(PlanPiece(plan=((-6.0, -4.0), (6.0, -4.0), (6.0, 4.0), (-6.0, 4.0)), band=(0.0, 0.0)),)),
        GeometryItem(of="zone.field-space", alliance=NA, copy=1, kind=GeometryKind.SHAPE, source=isrc,
                     pieces=(PlanPiece(plan=((-6.0, -4.0), (6.0, -4.0), (6.0, 4.0), (-6.0, 4.0)), band=(0.0, 8.0)),)),
        _pod_item(Alliance.BLUE, 1, -1.0, 0.08, 0.69),
        _pod_item(Alliance.BLUE, 2, -2.1, 0.77, 1.38),
        _pod_item(Alliance.BLUE, 3, -3.2, 0.08, 0.69),
        _pod_item(Alliance.RED, 1, 1.0, 0.08, 0.69),
        _pod_item(Alliance.RED, 2, 2.1, 0.77, 1.38),
        _pod_item(Alliance.RED, 3, 3.2, 0.08, 0.69),
    )
    field = FieldGeometry(year=2002, manuals=(), items=items, boundary=((-6.0, -4.0), (6.0, -4.0), (6.0, 4.0), (-6.0, 4.0)))
    return season, field


def _synth_bin_season_and_field():
    src = _synth_src()
    both = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
    game = Game(
        id="game", label="Synth Bin Match", sources=src, alliances=Count(2),
        robots_per_alliance=Count(1), teams_per_alliance=Count(1), match_end=Instant(40),
        momentary_under=Duration(3), continuous_over=Duration(10), year=2003,
    )
    p_auto = Period(id="period.auto", label="Auto", sources=src, kind=PeriodKind.PHASE, start=Instant(0), end=Instant(15), control=Control.AUTONOMOUS)
    p_tele = Period(id="period.teleop", label="Teleop", sources=src, kind=PeriodKind.PHASE, start=Instant(15), end=Instant(40), control=Control.DRIVER_OPERATED)
    field_t = Thing(id="thing.field", label="Field", sources=src, kind=ThingKind.FIELD, belongs=Belonging.SHARED, copies=Count(1), part_of=())
    robot = Thing(id="thing.robot", label="Robot", sources=src, kind=ThingKind.ROBOT, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=())
    bumpers = Thing(id="thing.bumpers", label="Bumpers", sources=src, kind=ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(robot,), roles=(PartRole.BUMPERS,))
    bin_t = Thing(id="thing.bin", label="Bin", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field_t,))
    disc = Piece(id="piece.disc", label="Disc", sources=src, shape=Shape.RING, firmness=Firmness.RIGID, belongs=Belonging.SHARED)
    ach_hold = Achievement(
        id="ach.bin-holding-disc", label="Bin holding disc", sources=src, actor=Actor.ELEMENT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(bin_t, disc)),
    )
    ach_scored = Achievement(
        id="ach.disc-in-bin", label="Disc in bin", sources=src, actor=Actor.ALLIANCE,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=(
            Measured(
                subject=ach_hold, measure=Measure.COUNT, basis=Basis.MEASURED,
                per=(Per.EACH_ALLIANCE, bin_t), least=Count(1), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED,
            ),
        )),
    )
    aw_bin = Award(id="award.disc-in-bin", label="Disc in bin", sources=src, achievement=ach_scored, value=Points(5),
                   during=(p_tele,), assessed=CheckedAt(at=Instant(40), reached_by=NA), levels=both, credit_event=CreditEvent.CHECKED)
    season = Season([game, p_auto, p_tele, field_t, robot, bumpers, bin_t, disc, ach_hold, ach_scored, aw_bin])
    isrc = ItemSource(cited=("R1",))
    field = FieldGeometry(
        year=2003,
        manuals=(),
        items=(
            GeometryItem(of="thing.bin", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=isrc,
                         pieces=(PlanPiece(plan=((-1.0, -0.5), (-0.5, -0.5), (-0.5, 0.5), (-1.0, 0.5)), band=(0.5, 1.2)),)),
            GeometryItem(of="thing.bin", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=isrc,
                         pieces=(PlanPiece(plan=((0.5, -0.5), (1.0, -0.5), (1.0, 0.5), (0.5, 0.5)), band=(0.5, 1.2)),)),
        ),
        boundary=((-6.0, -4.0), (6.0, -4.0), (6.0, 4.0), (-6.0, 4.0)),
    )
    return season, field


def _make_entry(
    rid: str, alliance: str, slot: int, *, reach_h: float = 0.74, target_key: str = "",
    expanded_h: float = 0.0, cap: int = 4, stowed_cap: int = 4,
    inputs=None, outputs=None, behaviors=(), preload_ids=(),
) -> RobotEntry:
    inps = inputs or (IntakePortSpec("in", "front", 0.5, 0.1, 0.7, 0.2, pieces=("piece.alpha",)),)
    outs = outputs or (OutputPortSpec("out", "front", "ranged", 0.25, fires_while_moving=True, moving_max_speed_mps=2.5, pieces=("piece.alpha",)),)
    spec = ConceptRobotSpec(
        f"spec-{rid}", f"Spec {rid}", 0.70, 0.70, 0.08, 0.50, 1.40, 0.30, 48.0, 4.0, 4.0, 5.0,
        cap, 0.1, inps, outs,
        endgame=EndgamePortSpec(enabled=(reach_h > 0.0), target_key=target_key, reach_height_m=reach_h),
        expanded_height_m=expanded_h,
        stowed_capacity=stowed_cap,
    )
    behs = list(behaviors) or [{"module": "score_target", "priority": 1.0, "params": {}}]
    pol_doc = {"format": 1, "label": "p", "behaviors": behs}
    native_areas: tuple[str, ...] = ()
    if any(b.get("module") == "collect_stock" for b in behs):
        pol_doc["stock_selector"] = {"module": "nearest", "areas": {"zone.mid none 1": {"priority": 1.0, "max_route_m": 15.0}}}
        native_areas = ("zone.mid none 1",)
    pol = load_role_policy(pol_doc, native_areas=native_areas)
    return RobotEntry(rid, alliance, slot, spec, pol, (0.0, 0.0), 0.0, preload_ids=preload_ids)


def _bot_snap(slot: int, alliance: str, x: float, y: float, z0: float, touches: list[dict]) -> dict:
    return {
        "alliance": alliance, "slot": slot,
        "parts": {
            "ROBOT": {"plan": [[x - 0.3, y - 0.3], [x + 0.3, y - 0.3], [x + 0.3, y + 0.3], [x - 0.3, y + 0.3]], "band": [z0, z0 + 0.6]},
            "BUMPERS": {"plan": [[x - 0.35, y - 0.35], [x + 0.35, y - 0.35], [x + 0.35, y + 0.35], [x - 0.35, y + 0.35]], "band": [z0 + 0.05, z0 + 0.18]},
        },
        "touches": touches,
    }


class ConceptualFidelityGapTests(unittest.TestCase):
    def test_prematch_multi_copy_station_discovery_and_configuration(self):
        """Catches parallel copy collapse, wrong default height award, or overriding explicit high-z assertions."""
        season, field = _synth_prematch_pod_season_and_field()
        discovered = discover_endgame_targets(season, field)
        self.assertEqual(len(discovered["BLUE"]), 3)
        by_key = {t.key: t for t in discovered["BLUE"]}
        self.assertEqual(by_key["thing.pod blue 1"].award_ids, ("award.low-pod",))
        self.assertEqual(by_key["thing.pod blue 2"].award_ids, ("award.high-pod",))
        self.assertEqual(by_key["thing.pod blue 3"].award_ids, ("award.low-pod",))
        self.assertEqual(by_key["thing.pod blue 2"].ladder_keys, ("thing.pod blue 2",))

        graph = CorridorGraph({"a": NavNode("a", 0.0, 0.0, "none")}, ())
        reds = tuple(_make_entry(f"R{i}", "RED", i, reach_h=0.0) for i in (1, 2, 3))

        # Case (a): 3 low-reach climbers -> all 3 configure to low pod (3 x 12 = 36 pts)
        low_bots = tuple(_make_entry(f"B{i}", "BLUE", i, reach_h=0.74, target_key=f"thing.pod blue {i}") for i in (1, 2, 3))
        scen_a = ConceptMatchScenario("sa", "sa", "match", (*low_bots, *reds), (), 0.075, 0.2, graph, {}, endgame_targets=discovered)
        scen_a = resolve_prematch_endgame_setup(scen_a, season, field)
        init_a = initial_fms_assertions(season, field, scenario=scen_a)
        self.assertTrue(any(s["state"] == "ach.pod-low" and s["holder"] == "thing.pod blue 2" and s["holds"] for s in init_a))
        ref_a = Referee(season, field).begin("QUALIFICATION")
        bots_a = {
            **{b.id: _bot_snap(b.slot, "BLUE", 0.0, eg.target_xyz[1], 0.15, [{"part": "ROBOT", "other": eg.key, "kind": "SUPPORT"}])
               for b, eg in zip(low_bots, scen_a.endgame_targets["BLUE"])},
            **{r.id: _bot_snap(r.slot, "RED", 3.0, float(r.slot), 0.0, []) for r in reds},
        }
        ref_a.step({"t": 0.0, "robots": bots_a, "pieces": {}, "states": init_a})
        ref_a.step({"t": 39.0, "robots": bots_a, "pieces": {}})
        score_a = ref_a.end()["readings"][0]["score"]["alliances"]["BLUE"]
        self.assertEqual(score_a["match_points"]["si"], 36.0)

        # Case (b): 1 high-reach on copy 2 + 2 low-reach -> 2 x 12 + 6 = 30 pts
        mix_bots = (
            _make_entry("B1", "BLUE", 1, reach_h=0.74, target_key="thing.pod blue 1"),
            _make_entry("B2", "BLUE", 2, reach_h=1.15, target_key="thing.pod blue 2"),
            _make_entry("B3", "BLUE", 3, reach_h=0.74, target_key="thing.pod blue 3"),
        )
        scen_b = ConceptMatchScenario("sb", "sb", "match", (*mix_bots, *reds), (), 0.075, 0.2, graph, {}, endgame_targets=discovered)
        scen_b = resolve_prematch_endgame_setup(scen_b, season, field)
        init_b = initial_fms_assertions(season, field, scenario=scen_b)
        self.assertTrue(any(s["state"] == "ach.pod-high" and s["holder"] == "thing.pod blue 2" and s["holds"] for s in init_b))
        self.assertTrue(any(s["state"] == "ach.pod-low" and s["holder"] == "thing.pod blue 2" and not s["holds"] for s in init_b))
        ref_b = Referee(season, field).begin("QUALIFICATION")
        bots_b = {
            **{b.id: _bot_snap(b.slot, "BLUE", 0.0, eg.target_xyz[1], max(0.15, eg.target_xyz[2] - 0.15), [{"part": "ROBOT", "other": eg.key, "kind": "SUPPORT"}])
               for b, eg in zip(mix_bots, scen_b.endgame_targets["BLUE"])},
            **{r.id: _bot_snap(r.slot, "RED", 3.0, float(r.slot), 0.0, []) for r in reds},
        }
        ref_b.step({"t": 0.0, "robots": bots_b, "pieces": {}, "states": init_b})
        ref_b.step({"t": 39.0, "robots": bots_b, "pieces": {}})
        score_b = ref_b.end()["readings"][0]["score"]["alliances"]["BLUE"]
        self.assertEqual(score_b["match_points"]["si"], 30.0)
        lines_b = {ln["row"]: ln["amount"]["si"] for ln in score_b["lines"]}
        self.assertEqual(lines_b.get("award.low-pod"), 24.0)
        self.assertEqual(lines_b.get("award.high-pod"), 6.0)

        # Failing control: explicit high-pod award on copy 2 in initial_fms_assertions must never be overwritten to pod-low
        raw_init = initial_fms_assertions(season, field, scenario=ConceptMatchScenario("sc", "sc", "match", (*low_bots, *reds), (), 0.075, 0.2, graph, {}, endgame_targets=discovered))
        self.assertTrue(any(s["state"] == "ach.pod-high" and s["holder"] == "thing.pod blue 2" and s["holds"] for s in raw_init))

    def test_placement_ledger_discovers_element_piece_states_and_fails_on_control(self):
        """Catches PlacementLedger ignoring (Thing, Piece) element states or accepting missing supports."""
        season, field = _synth_bin_season_and_field()
        ledger = PlacementLedger(season, field)
        ledger.validate_support("thing.bin blue 1")
        with self.assertRaises(ValueError):
            ledger.validate_support("thing.bin blue 99")

        emitted = ledger.record_placement("bin-1", "BLUE", "disc-1", "thing.bin blue 1")
        self.assertEqual(emitted, [{"state": "ach.bin-holding-disc", "holder": "thing.bin blue 1", "holds": True}])

        ref = Referee(season, field).begin_rehearsal("BLUE", 1, "QUALIFICATION")
        b1 = _bot_snap(1, "BLUE", 0.0, 0.0, 0.0, [])
        ref.step({"t": 0.0, "robots": {"B1": b1}, "pieces": {}})
        ref.step({"t": 20.0, "robots": {"B1": b1}, "pieces": {}, "states": emitted})
        ref.step({"t": 39.0, "robots": {"B1": b1}, "pieces": {}})
        lines = {ln["row"]: ln["amount"]["si"] for ln in ref.end()["readings"][0]["score"]["alliances"]["BLUE"]["lines"]}
        self.assertEqual(lines.get("award.disc-in-bin"), 5.0)

        # Control: no placement emits nothing and credits 0
        ref_ctrl = Referee(season, field).begin_rehearsal("BLUE", 1, "QUALIFICATION")
        ref_ctrl.step({"t": 0.0, "robots": {"B1": b1}, "pieces": {}})
        ref_ctrl.step({"t": 39.0, "robots": {"B1": b1}, "pieces": {}})
        ctrl_lines = {ln["row"]: ln["amount"]["si"] for ln in ref_ctrl.end()["readings"][0]["score"]["alliances"]["BLUE"]["lines"]}
        self.assertNotIn("award.disc-in-bin", ctrl_lines)

    def test_motion_qc_window_closed_exemption_and_clustered_reversals(self):
        """Catches false-positive loop flags during window holds or sparse uncommanded reversals."""
        self.assertFalse(active_sample({"enabled": True, "actions": {"B1": "stop"}, "reasons": {"B1": "scoring_window_closed"}, "active_stock": 10}, "B1", "BLUE"))
        self.assertFalse(active_sample({"enabled": True, "actions": {"B1": "stop"}, "reasons": {"B1": "window_closed_hold"}, "active_stock": 10}, "B1", "BLUE"))
        # Failing control: ordinary stop with available stock remains active
        self.assertTrue(active_sample({"enabled": True, "actions": {"B1": "stop"}, "reasons": {"B1": "idle"}, "active_stock": 10}, "B1", "BLUE"))

        entry = _make_entry("B1", "BLUE", 1, behaviors=({"module": "collect_stock", "priority": 1.0, "params": {}},))
        graph = CorridorGraph({"a": NavNode("a", 0.0, 0.0, "none")}, ())
        scen = ConceptMatchScenario("osc", "osc", "solo", (entry,), (), 0.075, 0.2, graph, {})

        def _make_reversal_samples(base_times: list[float], xs: list[float]):
            samples = []
            for idx, (bt, bx) in enumerate(zip(base_times, xs)):
                samples.extend([
                    {"t": bt, "enabled": True, "pos": {"B1": (bx, 0.0)}, "actions": {"B1": "drive_to_stock"}, "modules": {"B1": "collect_stock"}, "held": {"B1": 0}},
                    {"t": bt + 0.5, "enabled": True, "pos": {"B1": (bx + 0.6, 0.0)}, "actions": {"B1": "drive_to_stock"}, "modules": {"B1": "collect_stock"}, "held": {"B1": 0}},
                    {"t": bt + 1.0, "enabled": True, "pos": {"B1": (bx, 0.0)}, "actions": {"B1": "drive_to_stock"}, "modules": {"B1": "collect_stock"}, "held": {"B1": 0}},
                ])
            return samples

        # Sparse 5 reversals across > 25 s and > 4 m must NOT trigger
        sparse = _make_reversal_samples([1.0, 10.0, 20.0, 30.0, 40.0], [0.0, 3.0, 6.0, 9.0, 12.0])
        fails_sparse, met_sparse = check_path_oscillation(scen, sparse, {}, {})
        self.assertEqual(fails_sparse, [])
        self.assertFalse(met_sparse["B1"]["oscillationDetected"])

        # Failing control: 4 reversals clustered inside 20 s and 2.5 m MUST trigger
        clustered = _make_reversal_samples([1.0, 5.0, 9.0, 13.0], [0.0, 0.5, 0.2, 0.8])
        fails_clust, met_clust = check_path_oscillation(scen, clustered, {}, {})
        self.assertEqual(len(fails_clust), 1)
        self.assertTrue(met_clust["B1"]["oscillationDetected"])

    def test_traffic_tangent_hysteresis_keeps_passing_side_and_breaks_head_on(self):
        """Catches single-tick passing-side flipping while preserving head-on right-hand symmetry break."""
        nb = AgentState("B2", 1.0, 0.0, -1.0, 0.0, radius_m=0.45)
        bounds = (-6.0, 6.0, -3.5, 3.5)
        # Already moving laterally toward -t (+y when right-hand tangent is (0, -1))
        me_lat = AgentState("B1", 0.0, 0.0, 1.0, 0.6, radius_m=0.45)
        tx, ty = _choose_tangent(me_lat, nb, (1.0, 0.0), 1.0, 0.0, bounds, dist_m=1.0)
        self.assertGreater(ty, 0.5)
        # Failing control: collinear head-on pair with zero lateral velocity still uses right-hand rule (0, -1)
        me_head = AgentState("B1", 0.0, 0.0, 1.0, 0.0, radius_m=0.45)
        hx, hy = _choose_tangent(me_head, nb, (1.0, 0.0), 1.0, 0.0, bounds, dist_m=1.0)
        self.assertLess(hy, -0.5)

    def test_solo_audit_expandable_hopper_lanes_ferry_and_secondary_feed(self):
        """Catches collapsed envelopes on expandable bots, ramp false fails, ferry cap, and missing secondary feed."""
        graph = CorridorGraph(
            {
                "s": NavNode("s", 5.0, 0.0, "blue"),
                "u0": NavNode("u0", 4.0, -1.5, "blue"),
                "u1": NavNode("u1", 2.0, -1.5, "blue"),
                "r0": NavNode("r0", 4.0, 1.5, "blue"),
                "r1": NavNode("r1", 2.0, 1.5, "blue"),
                "f": NavNode("f", 0.0, 0.0, "none"),
            },
            (
                NavEdge("s", "u0"), NavEdge("u0", "u1", tag="underpass"), NavEdge("u1", "f"),
                NavEdge("s", "r0"), NavEdge("r0", "r1", tag="ramp", grade_deg=12.0), NavEdge("r1", "f"),
            ),
            ceiling_zones=(CeilingZone("low-pass", 2.0, 4.0, -2.0, -1.0, 0.70),),
        )
        exp_entry = _make_entry(
            "B1", "BLUE", 1, reach_h=0.0, expanded_h=1.10, cap=12, stowed_cap=4,
            behaviors=(
                {"module": "collect_stock", "priority": 1.0, "params": {"fill_target": 12}},
                {"module": "score_target", "priority": 2.0, "params": {"min_batch": 6}},
                {"module": "ferry_stock", "priority": 1.5, "params": {}},
            ),
        )
        stock = (StockSeed("p1", "piece.alpha", (0.0, 0.0, 0.1), "zone.mid none 1"),)
        tgt = ScoringTargetSpec("BLUE", "thing.goal blue 1", (6.0, 0.0, 1.8), (5.0, 0.0), piece_kinds=("piece.alpha",))
        scen = ConceptMatchScenario("exp", "exp", "solo", (exp_entry,), stock, 0.075, 0.2, graph, {"BLUE": tgt})

        # Outbound uses stowed envelope (0 held), inbound uses expanded envelope (capacity held)
        seen_heights: list[float] = []
        orig_plan = graph.plan_route

        def _spy_plan(a, b, env, margin_m=0.02):
            seen_heights.append(env.upright_height_m)
            return orig_plan(a, b, env, margin_m=margin_m)

        with patch.object(graph, "plan_route", side_effect=_spy_plan):
            _primary_lane_and_travel(scen, exp_entry, (5.0, 0.0), stock, (), tgt=tgt, out=exp_entry.spec.output)
        self.assertAlmostEqual(seen_heights[0], 0.50, places=3)
        self.assertAlmostEqual(seen_heights[1], 1.10, places=3)

        # Expandable hopper allowed on ramp unless stalled >= 4.0 s
        ramp_frames = [
            {"t": 0.0, "robotPoses": {"B1": [5.0, 0.0, 0.05]}},
            {"t": 2.0, "robotPoses": {"B1": [3.0, 1.5, 0.12]}},
            {"t": 4.0, "robotPoses": {"B1": [0.0, 0.0, 0.05]}},
            {"t": 6.0, "robotPoses": {"B1": [3.0, 1.5, 0.12]}},
        ]
        ok_exp, _ = _check_lane_fidelity(scen, ramp_frames, "B1", "underpass", None, entry=exp_entry)
        self.assertTrue(ok_exp)
        # Failing control 1: non-expandable bot fails same ramp frames
        fix_entry = _make_entry("B1", "BLUE", 1, reach_h=0.0, expanded_h=0.0, cap=12, stowed_cap=12)
        ok_fix, _ = _check_lane_fidelity(scen, ramp_frames, "B1", "underpass", None, entry=fix_entry)
        self.assertFalse(ok_fix)
        # Failing control 2: expandable bot still fails if stalled >= 4.0 s on ramp
        stall_frames = ramp_frames + [{"t": 9.0, "robotPoses": {"B1": [3.0, 1.5, 0.12]}}, {"t": 11.0, "robotPoses": {"B1": [3.0, 1.5, 0.12]}}]
        ok_stall, _ = _check_lane_fidelity(scen, stall_frames, "B1", "underpass", None, entry=exp_entry)
        self.assertFalse(ok_stall)

        # Solo ferry_stock expectation allows > 0.5 pre-batches
        est_solo = estimate_expected_solo_score(scen, "B1", seconds=160.0)
        partner = _make_entry("B2", "BLUE", 2, reach_h=0.0)
        scen_pair = ConceptMatchScenario("exp2", "exp2", "match", (exp_entry, partner), stock, 0.075, 0.2, graph, {"BLUE": tgt})
        est_pair = estimate_expected_solo_score(scen_pair, "B1", seconds=160.0)
        self.assertGreaterEqual(est_solo["expectedTotalPts"], est_pair["expectedTotalPts"])

        # Dual-supply secondary track credits secondary_feed even when secondary_stock is empty
        dual_entry = _make_entry(
            "B1", "BLUE", 1, reach_h=0.0, cap=2, stowed_cap=2,
            inputs=(
                IntakePortSpec("in-a", "front", 0.5, 0.1, 0.7, 0.2, pieces=("piece.alpha",)),
                IntakePortSpec("in-b", "back", 0.5, 0.1, 0.7, 0.2, pieces=("piece.beta",)),
            ),
            outputs=(
                OutputPortSpec("out-a", "front", "ranged", 0.25, pieces=("piece.alpha",)),
                OutputPortSpec("out-b", "back", "place", 0.30, place_height_min_m=0.4, place_height_max_m=1.2, pieces=("piece.beta",)),
            ),
        )
        t_alpha = ScoringTargetSpec("BLUE", "thing.goal blue 1", (5.5, 0.0, 1.5), (4.5, 0.0), piece_kinds=("piece.alpha",), priority=2.0)
        t_beta = ScoringTargetSpec("BLUE", "thing.rack blue 1", (5.0, -1.0, 0.8), (4.2, -1.0), mode="place", piece_kinds=("piece.beta",), priority=1.0)
        beta_feed = StaffedSupplySpec("sup-beta", "BLUE", "piece.beta", 8, (4.8, -2.0, 0.12), "zone.mid none 1", 2.0, 2)
        dual_scen = ConceptMatchScenario("dual", "dual", "solo", (dual_entry,), stock, 0.075, 0.2, graph, {"BLUE": (t_alpha, t_beta)}, staffed_supplies=(beta_feed,))
        pool = {"preload_n": 0, "eligible_stock": list(stock), "feed_sups": [beta_feed], "direct_sups": [], "finite_pool": 9}
        trk = partition_primary_and_secondary_tracks(dual_scen, dual_entry, (t_alpha, t_beta), pool)
        self.assertEqual(len(trk["secondary_feed"]), 1)
        sec_pts, sec_t = estimate_secondary_track(
            dual_scen, dual_entry, trk["secondary_targets"], trk["secondary_stock"],
            60.0, 2, None, _primary_lane_and_travel, sec_feed=trk["secondary_feed"], primary_time_used_s=10.0,
        )
        self.assertGreater(sec_pts, 0.0)
        self.assertGreater(sec_t, 0.0)
        # Failing control: no secondary stock and no secondary feed returns 0.0
        z_pts, z_t = estimate_secondary_track(
            dual_scen, dual_entry, trk["secondary_targets"], [], 60.0, 2, None, _primary_lane_and_travel,
        )
        self.assertEqual((z_pts, z_t), (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
