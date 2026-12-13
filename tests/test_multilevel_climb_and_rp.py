"""Season-neutral tests for R107-compliant staged multi-level climbing, Auto unlatch, banking, watcher, QC, and RP outcome."""

from __future__ import annotations

from datetime import date
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from frc_design_kernel.source.concept import parse_concept
from frc_design_kernel.trials.concept_endgame import (
    discover_endgame_targets,
    target_matches_robot,
)
from frc_design_kernel.trials.concept_human_routes import BankingTargetSpec, OffFieldBufferPool
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec, TimeBuckets, _bucket_for, summarize_match_outcome
from frc_design_kernel.trials.concept_mujoco import run_mujoco_concept_match
from frc_design_kernel.trials.concept_mujoco_watcher import OpeningPassageWatcher
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
    concept_to_robot_spec,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.match_qc import evaluate_match_qc
from frc_design_kernel.trials.role_ai import load_role_policy
from game_model import (
    Achievement, Actor, Alliance, Award, Band, Basis, Belonging, Blank, CheckedAt, Combine, Control, Copy, Count, Coverage,
    Datum, DocKind, Document, Duration, Edges, Exactness, Firmness, Game, InZone, Instant, Judge, Length, Limit,
    MatchLevel, Measure, Nature, Observed, Penalty, PenaltyEffect, Per, Period, PeriodKind, Piece,
    Points, PointsAtLeast, RankingPoints, Sanction, Season, Shape, Side, Source, SourceKind,
    Support, Tape, Tested, Thing, ThingKind, Tier, Times, Touches, Unbounded, Whom, Zone, ZoneForm,
    ZoneTest,
)
from game_model.geometry_types import FieldGeometry, GeometryItem, GeometryKind, ItemSource, PlanPiece
from game_model.vocab_select import CreditEvent, PartRole

HAVE_MUJOCO = importlib.util.find_spec("mujoco") is not None
NA = Blank.NOT_APPLICABLE


def _invented_climb_season_and_field():
    doc = Document(
        id="doc.synth", label="Synthetic climb & RP rulebook", kind=DocKind.MANUAL, version="1",
        issued=date(2000, 1, 1), location="tests/test_multilevel_climb_and_rp.py",
        sha256=hashlib.sha256(b"synth-climb-rp").hexdigest(),
    )
    src = (Source(id="src.r1", label="Rule R1", key="R1", kind=SourceKind.NUMBERED_RULE, document=doc, page=1, quote="Synthetic climb rules", coverage=Coverage.COVERED),)
    both = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
    qual = (MatchLevel.QUALIFICATION,)

    def own(row):
        return Copy(of=row, side=Side.OWN)

    game = Game(id="game", label="Synth Match", sources=src, alliances=Count(2), robots_per_alliance=Count(2),
                teams_per_alliance=Count(2), match_end=Instant(40), momentary_under=Duration(3), continuous_over=Duration(10), year=2001)
    p_auto = Period(id="period.auto", label="Auto", sources=src, kind=PeriodKind.PHASE, start=Instant(0), end=Instant(15), control=Control.AUTONOMOUS)
    p_gap = Period(id="period.gap", label="Pause", sources=src, kind=PeriodKind.PHASE, start=Instant(15), end=Instant(18), control=Control.NO_CONTROL)
    p_tele = Period(id="period.teleop", label="Teleop", sources=src, kind=PeriodKind.PHASE, start=Instant(18), end=Instant(40), control=Control.DRIVER_OPERATED)

    field_t = Thing(id="thing.field", label="Field", sources=src, kind=ThingKind.FIELD, belongs=Belonging.SHARED, copies=Count(1), part_of=())
    carpet = Thing(id="thing.carpet", label="Carpet", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.SHARED, copies=Count(1), part_of=(field_t,))
    robot = Thing(id="thing.robot", label="Robot", sources=src, kind=ThingKind.ROBOT, belongs=Belonging.EACH_ALLIANCE, copies=Count(2), part_of=())
    bumpers = Thing(id="thing.bumpers", label="Bumpers", sources=src, kind=ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(robot,), roles=(PartRole.BUMPERS,))
    bar_low = Thing(id="thing.bar-low", label="Bar Low", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field_t,))
    bar_mid = Thing(id="thing.bar-mid", label="Bar Mid", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field_t,))
    bar_high = Thing(id="thing.bar-high", label="Bar High", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field_t,))
    bars = Thing(id="thing.bars", label="Bars", sources=src, kind=ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field_t,), members=(bar_low, bar_mid, bar_high))
    goal_open = Thing(id="thing.goal-opening", label="Goal Opening", sources=src, kind=ThingKind.FEATURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field_t,))
    orb = Piece(id="piece.orb", label="Orb", sources=src, shape=Shape.BALL, firmness=Firmness.RIGID, belongs=Belonging.SHARED)

    z_field = Zone(id="zone.field-space", label="Field Space", sources=src, form=ZoneForm.VOLUME, belongs=Belonging.SHARED, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.EXCLUDED, part_of=(field_t,))
    z_bel1 = Zone(id="zone.below-bar-low", label="Below Bar Low", sources=src, form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Length(Fraction("0.70")), tape=Tape.EXCLUDED, part_of=(field_t,))
    z_abv1 = Zone(id="zone.above-bar-low", label="Above Bar Low", sources=src, form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Length(Fraction("1.16")), tape=Tape.EXCLUDED, part_of=(field_t,))
    z_abv2 = Zone(id="zone.above-bar-mid", label="Above Bar Mid", sources=src, form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.EXCLUDED, part_of=(field_t,))

    lim_h = Limit(
        id="limit.height", label="Max upright height", sources=src, subject=robot, measure=Measure.HEIGHT,
        basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Unbounded.UNBOUNDED, most=Length(Fraction("0.762")),
        edges=Edges.ALLOWED, or_meets=(), reference=NA, excludes=(), when=(p_auto, p_tele),
        conditions=(), judged_by=Judge.OFFICIALS, allowance=(), consequences=(),
    )
    pen = Penalty(id="pen.foul", label="FOUL", term="FOUL", sources=src, points_to_opponent=Points(5), effect=PenaltyEffect.POINTS_TO_OPPONENT)

    ach_l1 = Achievement(
        id="ach.bar-l1", label="Bar L1", sources=src, actor=Actor.ROBOT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=(
            Touches(robot=Tested.ACTOR, part=robot, things=(own(bars),), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT),
            Touches(robot=Tested.ACTOR, part=robot, things=(carpet,), excludes=(), via=(), within=(), touching=False, support=Support.CONTACT),
            InZone(robot=Tested.ACTOR, part=bumpers, test=ZoneTest.ENTIRELY_IN, zones=(own(z_bel1),)),
        )),
    )
    ach_l2 = Achievement(
        id="ach.bar-l2", label="Bar L2", sources=src, actor=Actor.ROBOT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=(
            Touches(robot=Tested.ACTOR, part=robot, things=(own(bars),), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT),
            InZone(robot=Tested.ACTOR, part=bumpers, test=ZoneTest.ENTIRELY_IN, zones=(own(z_abv1),)),
        )),
    )
    ach_l3 = Achievement(
        id="ach.bar-l3", label="Bar L3", sources=src, actor=Actor.ROBOT,
        test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=(
            Touches(robot=Tested.ACTOR, part=robot, things=(own(bars),), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT),
            InZone(robot=Tested.ACTOR, part=bumpers, test=ZoneTest.ENTIRELY_IN, zones=(own(z_abv2),)),
        )),
    )
    aw_l1_auto = Award(id="award.bar-level-1-auto", label="Bar L1 Auto", sources=src, achievement=ach_l1, value=Points(15),
                       during=(p_auto,), assessed=CheckedAt(at=Instant(15), reached_by=NA), levels=both, credit_event=CreditEvent.CHECKED)
    aw_l1_tele = Award(id="award.bar-level-1-teleop", label="Bar L1 Teleop", sources=src, achievement=ach_l1, value=Points(10),
                       during=(p_tele,), assessed=CheckedAt(at=Instant(40), reached_by=NA), levels=both, credit_event=CreditEvent.CHECKED)
    aw_l2 = Award(id="award.bar-level-2", label="Bar L2", sources=src, achievement=ach_l2, value=Points(20),
                  during=(p_tele,), assessed=CheckedAt(at=Instant(40), reached_by=NA), levels=both, credit_event=CreditEvent.CHECKED)
    aw_l3 = Award(id="award.bar-level-3", label="Bar L3", sources=src, achievement=ach_l3, value=Points(30),
                  during=(p_tele,), assessed=CheckedAt(at=Instant(40), reached_by=NA), levels=both, credit_event=CreditEvent.CHECKED)

    ach_rp = Achievement(id="ach.climb-rp", label="Climb RP", sources=src, actor=Actor.ALLIANCE,
                         test=PointsAtLeast(sums=(aw_l1_auto, aw_l1_tele, aw_l2, aw_l3), at_least=Points(40)))
    aw_rp = Award(id="award.bonus-climb-rp", label="Bonus Climb RP", sources=src, term="Climb RP", achievement=ach_rp, value=RankingPoints(1),
                  during=(), assessed=CheckedAt(at=Instant(40), reached_by=NA), levels=qual, credit_event=NA)

    season = Season([game, p_auto, p_gap, p_tele, field_t, carpet, robot, bumpers, bar_low, bar_mid, bar_high, bars,
                     goal_open, orb, z_field, z_bel1, z_abv1, z_abv2, lim_h, pen, ach_l1, ach_l2, ach_l3,
                     aw_l1_auto, aw_l1_tele, aw_l2, aw_l3, ach_rp, aw_rp])

    src_item = ItemSource(cited=("R1",))
    items = (
        GeometryItem(of="thing.carpet", alliance=NA, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-6.0, -3.5), (6.0, -3.5), (6.0, 3.5), (-6.0, 3.5)), band=(0.0, 0.0)),)),
        GeometryItem(of="zone.field-space", alliance=NA, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-6.0, -3.5), (6.0, -3.5), (6.0, 3.5), (-6.0, 3.5)), band=(0.0, 10.0)),)),
        GeometryItem(of="thing.bar-low", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((5.18, -0.6), (5.22, -0.6), (5.22, 0.6), (5.18, 0.6)), band=(0.66, 0.70)),)),
        GeometryItem(of="thing.bar-mid", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((5.18, -0.6), (5.22, -0.6), (5.22, 0.6), (5.18, 0.6)), band=(1.12, 1.16)),)),
        GeometryItem(of="thing.bar-high", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((5.18, -0.6), (5.22, -0.6), (5.22, 0.6), (5.18, 0.6)), band=(1.58, 1.62)),)),
        GeometryItem(of="thing.bar-low", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-5.22, -0.6), (-5.18, -0.6), (-5.18, 0.6), (-5.22, 0.6)), band=(0.66, 0.70)),)),
        GeometryItem(of="thing.bar-mid", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-5.22, -0.6), (-5.18, -0.6), (-5.18, 0.6), (-5.22, 0.6)), band=(1.12, 1.16)),)),
        GeometryItem(of="thing.bar-high", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-5.22, -0.6), (-5.18, -0.6), (-5.18, 0.6), (-5.22, 0.6)), band=(1.58, 1.62)),)),
        GeometryItem(of="zone.below-bar-low", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-6.0, -3.5), (6.0, -3.5), (6.0, 3.5), (-6.0, 3.5)), band=(0.0, 0.70)),)),
        GeometryItem(of="zone.above-bar-low", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-6.0, -3.5), (6.0, -3.5), (6.0, 3.5), (-6.0, 3.5)), band=(0.70, 1.16)),)),
        GeometryItem(of="zone.above-bar-mid", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-6.0, -3.5), (6.0, -3.5), (6.0, 3.5), (-6.0, 3.5)), band=(1.16, 5.0)),)),
        GeometryItem(of="zone.below-bar-low", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-6.0, -3.5), (6.0, -3.5), (6.0, 3.5), (-6.0, 3.5)), band=(0.0, 0.70)),)),
        GeometryItem(of="zone.above-bar-low", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-6.0, -3.5), (6.0, -3.5), (6.0, 3.5), (-6.0, 3.5)), band=(0.70, 1.16)),)),
        GeometryItem(of="zone.above-bar-mid", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=src_item,
                     pieces=(PlanPiece(plan=((-6.0, -3.5), (6.0, -3.5), (6.0, 3.5), (-6.0, 3.5)), band=(1.16, 5.0)),)),
        GeometryItem(of="thing.goal-opening", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.OPENING, source=src_item,
                     outline=((3.0, -0.5, 1.8), (3.5, -0.5, 1.8), (3.5, 0.5, 1.8), (3.0, 0.5, 1.8)), through=(0.0, 0.0, -1.0)),
    )
    field = FieldGeometry(year=2001, manuals=("doc.synth",), boundary=((-6.0, -3.5), (6.0, -3.5), (6.0, 3.5), (-6.0, 3.5)), items=items)
    return season, field


class MultiLevelClimbAndRpTests(unittest.TestCase):
    def test_concept_schema_accepts_multistage_endgame_and_rejects_bad_period(self):
        """Catches schema rejecting new endgame fields or failing to reject invalid period values."""
        raw = {
            "schema": "frc-design-kernel/concept@1",
            "id": "staged-climber",
            "name": "Staged Climber",
            "basis": "Test R107 multi-stage concept parsing",
            "body": {
                "frameLength": {"value": 0.72, "unit": "m", "label": "assumed", "basis": "test"},
                "frameWidth": {"value": 0.72, "unit": "m", "label": "assumed", "basis": "test"},
                "bumper": {"value": 0.08, "unit": "m", "label": "assumed", "basis": "test"},
                "stowedHeight": {"value": 0.50, "unit": "m", "label": "assumed", "basis": "test"},
                "maxHeight": {"value": 0.75, "unit": "m", "label": "assumed", "basis": "test"},
                "maxReach": {"value": 0.25, "unit": "m", "label": "assumed", "basis": "test"},
            },
            "drive": {
                "type": "swerve",
                "topSpeed": {"value": 4.2, "unit": "m/s", "label": "assumed", "basis": "test"},
                "accel": {"value": 4.5, "unit": "m/s2", "label": "assumed", "basis": "test"},
                "rotation": {"value": 300.0, "unit": "deg/s", "label": "assumed", "basis": "test"},
            },
            "inputs": [{
                "id": "in", "face": "front",
                "width": {"value": 0.5, "unit": "m", "label": "assumed", "basis": "test"},
                "extension": {"value": 0.12, "unit": "m", "label": "assumed", "basis": "test"},
                "pieces": ["piece.orb"],
                "headingTolerance": {"value": 35.0, "unit": "deg", "label": "assumed", "basis": "test"},
                "acquireHeight": {"min": 0.0, "max": 0.25, "unit": "m", "label": "assumed", "basis": "test"},
                "secondsPerPiece": {"value": 0.25, "unit": "s", "label": "assumed", "basis": "test"},
                "requiresStop": False,
            }],
            "storage": {
                "capacity": {"piece.orb": {"value": 4, "unit": "pieces", "label": "assumed", "basis": "test"}},
                "transferTime": {"value": 0.1, "unit": "s", "label": "assumed", "basis": "test"},
            },
            "outputs": [{
                "id": "out", "face": "front", "kind": "ranged", "pieces": ["piece.orb"],
                "secondsPerPiece": {"value": 0.25, "unit": "s", "label": "assumed", "basis": "test"},
                "requiresStop": False,
                "successFraction": {"value": 0.9, "unit": "1", "label": "assumed", "basis": "test"},
                "ranged": {
                    "releaseHeight": {"value": 0.5, "unit": "m", "label": "assumed", "basis": "test"},
                    "launchSpeed": {"min": 5.0, "max": 10.0, "unit": "m/s", "label": "assumed", "basis": "test"},
                    "elevation": {"min": 40.0, "max": 70.0, "unit": "deg", "label": "assumed", "basis": "test"},
                    "aimTolerance": {"value": 6.0, "unit": "deg", "label": "assumed", "basis": "test"},
                },
            }],
            "endgame": {
                "climbTime": {"value": 5.5, "unit": "s", "label": "assumed", "basis": "test"},
                "reachHeight": {"value": 0.75, "unit": "m", "label": "assumed", "basis": "test"},
                "liftHeight": {"value": 1.18, "unit": "m", "label": "assumed", "basis": "test"},
                "targetKey": "thing.bar-high blue 1",
                "periods": ["AUTO", "TELEOP"],
                "unlatchAfterAuto": True,
                "multiStage": True,
                "maxStages": 3,
            },
        }
        c = parse_concept(raw)
        spec = concept_to_robot_spec(c)
        self.assertTrue(spec.endgame.multi_stage)
        self.assertEqual(spec.endgame.max_stages, 3)
        self.assertEqual(spec.endgame.climb_periods, ("AUTO", "TELEOP"))
        self.assertAlmostEqual(spec.endgame.lift_height_m, 1.18, places=3)

        bad = json.loads(json.dumps(raw))
        bad["endgame"]["periods"] = ["PREGAME"]
        with self.assertRaises(Exception):
            parse_concept(bad)

        bad_stages = json.loads(json.dumps(raw))
        bad_stages["endgame"]["maxStages"] = 0
        with self.assertRaises(Exception):
            parse_concept(bad_stages)

    def test_discover_and_r107_staged_auto_l1_unlatch_teleop_l3_with_rp(self):
        """Catches broken rung discovery, R107 upright-height violation, missing Auto unlatch, or dropped RP/climb reporting."""
        season, field = _invented_climb_season_and_field()
        eg_targets = discover_endgame_targets(season, field)
        blue = eg_targets["BLUE"]
        self.assertEqual([t.level_rank for t in blue], [1, 2, 3])
        self.assertEqual(blue[2].ladder_keys, ("thing.bar-low blue 1", "thing.bar-mid blue 1", "thing.bar-high blue 1"))
        self.assertLess(blue[2].step_reach_m, 0.50)

        # Control: non-multi-stage robot cannot match L2 or L3 targets
        single_port = EndgamePortSpec(enabled=True, climb_s=2.0, reach_height_m=0.75, climb_periods=("TELEOP",), multi_stage=False, max_stages=1)
        self.assertTrue(target_matches_robot(blue[0], single_port, "TELEOP", 0.75))
        self.assertFalse(target_matches_robot(blue[1], single_port, "TELEOP", 0.75))
        self.assertFalse(target_matches_robot(blue[2], single_port, "TELEOP", 0.75))

        pol = load_role_policy({
            "format": 1, "label": "auto-l1-teleop-l3",
            "behaviors": [
                {"module": "endgame_climb", "priority": 6.0, "params": {"period": "AUTO", "start_remaining_s": 5.5, "expected_points": 15.0}},
                {"module": "endgame_climb", "priority": 5.0, "params": {"period": "TELEOP", "start_remaining_s": 11.0, "expected_points": 30.0}},
            ],
        }, native_areas=())
        spec = ConceptRobotSpec(
            "l3", "L3", 0.72, 0.72, 0.08, 0.50, 0.75, 0.25, 48.0, 4.2, 4.5, 5.0, 2, 0.1,
            (IntakePortSpec("in", "front", 0.5, 0.12, 0.7, 0.2, pieces=("piece.orb",)),),
            (OutputPortSpec("out", "front", "ranged", 0.25, pieces=("piece.orb",)),),
            endgame=EndgamePortSpec(enabled=True, target_key="thing.bar-high blue 1", climb_s=5.4, reach_height_m=0.75,
                                      climb_periods=("AUTO", "TELEOP"), unlatch_after_auto=True, multi_stage=True, max_stages=3),
        )
        graph = CorridorGraph({"h": NavNode("h", 3.6, 0.0, "blue"), "t": NavNode("t", 4.65, 0.0, "blue")}, (NavEdge("h", "t"),))
        e1 = RobotEntry("B1", "BLUE", 1, spec, pol, (3.6, 0.0), 0.0)
        e2 = RobotEntry("B2", "BLUE", 2, spec, load_role_policy({"format": 1, "behaviors": [{"module": "defend_zone", "priority": 1.0}]}, native_areas=(), capabilities=("drive",)), (1.5, 1.5), 0.0)
        e3 = RobotEntry("R1", "RED", 1, spec, load_role_policy({"format": 1, "behaviors": [{"module": "defend_zone", "priority": 1.0}]}, native_areas=(), capabilities=("drive",)), (-3.6, 0.0), 3.14159)
        e4 = RobotEntry("R2", "RED", 2, spec, load_role_policy({"format": 1, "behaviors": [{"module": "defend_zone", "priority": 1.0}]}, native_areas=(), capabilities=("drive",)), (-1.5, -1.5), 3.14159)
        scen = ConceptMatchScenario("synth-l3", "synth-l3", "match", (e1, e2, e3, e4), (), 0.075, 0.2, graph,
                                    {"BLUE": ScoringTargetSpec("BLUE", "thing.goal-opening blue 1", (3.25, 0.0, 1.8), (2.0, 0.0))},
                                    endgame_targets=eg_targets, use_field_obstacles=False)
        res = run_kinematic_concept_match(season, field, scen, verify_replay=True)
        summ = res["summary"]
        self.assertEqual(summ["blueMatchPoints"], 45.0)
        self.assertEqual(summ["awardLines"]["BLUE"].get("award.bar-level-1-auto"), 15.0)
        self.assertEqual(summ["awardLines"]["BLUE"].get("award.bar-level-3"), 30.0)
        self.assertIn("award.bonus-climb-rp", summ["bonusRankingPoints"]["BLUE"])
        self.assertEqual(summ["blueRankingPoints"], 1.0)
        self.assertLessEqual(summ["peakUprightHeightM"]["B1"], 0.762)
        self.assertEqual(len(summ["climbs"]["B1"]), 2)
        self.assertEqual(summ["climbs"]["B1"][0]["period"], "AUTO")
        self.assertIsNotNone(summ["climbs"]["B1"][0]["unlatchedAtS"])
        self.assertEqual(summ["climbs"]["B1"][1]["period"], "TELEOP")
        self.assertEqual(summ["climbs"]["B1"][1]["levelRank"], 3)
        self.assertEqual(_bucket_for(True, False, "unlatch"), "endgameS")

        if HAVE_MUJOCO:
            mj_res = run_mujoco_concept_match(season, field, scen, verify_replay=True)
            mj_sum = mj_res["summary"]
            self.assertEqual(mj_sum["blueMatchPoints"], 45.0)
            self.assertLessEqual(mj_sum["peakUprightHeightM"]["B1"], 0.762)
            self.assertIn("award.bonus-climb-rp", mj_sum["bonusRankingPoints"]["BLUE"])

    def test_watcher_robot_none_match_qc_and_banking_outcome(self):
        """Catches KeyError(None) in OpeningPassageWatcher, match_qc false-failing pure bankers/off-field supplies, and missing bank/outcome fields."""
        if HAVE_MUJOCO:
            import numpy as np

            class _Geo:
                outline = [[3.5, -0.5, 1.8], [3.5, 0.5, 1.8], [3.0, 0.5, 1.8], [3.0, -0.5, 1.8]]
                through = (0.0, 0.0, -1.0)

            class _Field:
                def item(self, *_args):
                    return _Geo()

            class _Data:
                def __init__(self, p1, p2):
                    self.xpos = {1: np.array(p1, dtype=float), 2: np.array(p2, dtype=float)}

            w = OpeningPassageWatcher(_Field(), "thing.goal-opening blue 1", "", 0.075)
            w.register(1, "p1", None, np.array([3.25, 0.0, 2.0]), t_reg=1.0)
            w.register(2, "p2", None, np.array([1.0, 2.0, 0.5]), t_reg=1.0)
            evs = w.step(1.6, _Data([3.25, 0.0, 1.5], [1.0, 2.0, 0.05]))
            self.assertEqual(len(evs), 1)
            self.assertIsNone(evs[0]["robot"])
            self.assertEqual(w.human_entered, 1)
            misses = w.finalize_misses()
            self.assertEqual(misses, {})
            self.assertEqual(w.human_missed, 1)

        # match_qc: pure bank_stock robot + off-field supplies exempt, while ignored on-field major area still fails
        pol_bank = load_role_policy({
            "format": 1,
            "behaviors": [{"module": "bank_stock", "priority": 3.0}, {"module": "collect_stock", "priority": 2.0}],
            "stock_selector": {"module": "nearest", "areas": {
                "zone.alpha blue 1": {"priority": 2.0, "max_route_m": 20.0},
                "zone.midfield none 1": {"priority": 1.5, "max_route_m": 20.0},
            }},
        }, native_areas=("zone.alpha blue 1", "zone.midfield none 1"))
        spec = ConceptRobotSpec(
            "bk", "BK", 0.70, 0.70, 0.08, 0.50, 0.75, 0.25, 45.0, 4.0, 4.0, 5.0, 4, 0.1,
            (IntakePortSpec("in", "front", 0.5, 0.12, 0.7, 0.2),),
            (OutputPortSpec("out", "front", "ranged", 0.25),),
        )
        bt = BankingTargetSpec("BLUE", "route.bank", "thing.bin blue 1", "thing.slot blue 1", (1.0, 0.0, 0.0), (5.3, 0.0), (6.3, 0.0, 0.12))
        sup = StaffedSupplySpec("floor-feed-blue", "BLUE", "piece.orb", 0, (5.3, 0.0, 0.12), "zone.offfield blue 1",
                                route_id="route.feed", route_kind="floor_feed", opening_key="thing.slot blue 1", buffer_key="thing.bin blue 1")
        e = RobotEntry("B1", "BLUE", 1, spec, pol_bank, (0.0, 0.0), 0.0)
        scen = ConceptMatchScenario(
            "qc-bank", "qc-bank", "test", (e,), (), 0.075, 0.2, CorridorGraph({}, ()),
            {"BLUE": ScoringTargetSpec("BLUE", "thing.goal blue 1", (3.0, 0.0, 1.8), (2.0, 0.0))},
            staffed_supplies=(sup,), banking_targets={"BLUE": (bt,)}, bounds_xy=(-6.0, 6.0, -3.5, 3.5),
        )
        seeds_off = (
            StockSeed("a1", "piece.orb", (1.0, 0.0, 0.08), "zone.alpha blue 1"),
            StockSeed("a2", "piece.orb", (1.2, 0.0, 0.08), "zone.alpha blue 1"),
            StockSeed("off1", "piece.orb", (6.3, 0.0, 0.12), "zone.offfield blue 1"),
            StockSeed("off2", "piece.orb", (6.3, 0.2, 0.12), "zone.offfield blue 1"),
            StockSeed("off3", "piece.orb", (6.3, -0.2, 0.12), "zone.offfield blue 1"),
        )
        samples = [{"t": k * 0.25, "enabled": True, "pos": {"B1": (1.0 + 0.6 * (k % 6), 0.0)}, "actions": {"B1": "bank_release" if k % 6 == 5 else "collect"}, "modules": {"B1": "bank_stock" if k % 6 == 5 else "collect_stock"}, "latched": {"B1": False}} for k in range(36)]
        qc_pass = evaluate_match_qc(
            scen, {"shotCounts": {"B1": 0}, "placedCounts": {"B1": 0}, "bankedCounts": {"B1": 3}},
            samples, seeds_off, captured_log={"B1": [{"t": 1.0, "piece": "a1"}, {"t": 4.0, "piece": "a2"}]},
            released_log={"B1": [{"t": 2.0, "piece": "a1"}, {"t": 5.0, "piece": "a2"}]}, duration_s=60.0,
        )
        self.assertTrue(qc_pass["passed"], qc_pass["failures"])

        # Control: bankedCounts=0 fails robot_zero_scoring_progress, and ignored on-field major area fails
        seeds_on = seeds_off[:2] + tuple(StockSeed(f"mid{k}", "piece.orb", (-2.0, -0.5 + 0.1 * k, 0.08), "zone.midfield none 1") for k in range(9))
        qc_fail = evaluate_match_qc(
            scen, {"shotCounts": {"B1": 0}, "placedCounts": {"B1": 0}, "bankedCounts": {"B1": 0}},
            samples, seeds_on, captured_log={"B1": [{"t": 1.0, "piece": "a1"}]}, released_log={"B1": []}, duration_s=60.0,
        )
        fail_codes = {f["code"] for f in qc_fail["failures"]}
        self.assertIn("robot_zero_scoring_progress", fail_codes)
        self.assertIn("alliance_ignored_major_stock_area", fail_codes)

        # OffFieldBufferPool + summarize_match_outcome integration check
        pool = OffFieldBufferPool((bt,))
        self.assertTrue(pool.deposit("BLUE", "thing.bin blue 1", 0, "p0", t=1.0, robot_id="B1", route_id="route.bank"))
        out = summarize_match_outcome(
            "kinematic",
            {
                "readings": [{
                    "credits": [],
                    "score": {"alliances": {
                        "BLUE": {"match_points": {"si": 10.0}, "ranking_points": {"si": 4.0},
                                 "lines": [{"row": "award.win", "term": "Win", "label": "Win", "amount": {"q": "RankingPoints", "si": 3.0}},
                                           {"row": "award.bonus-climb-rp", "term": "Bonus", "label": "Bonus", "amount": {"q": "RankingPoints", "si": 1.0}}]},
                        "RED": {"match_points": {"si": 2.0}, "ranking_points": {"si": 0.0}, "lines": []},
                    }},
                    "log": {"alliances": []},
                    "delivery_verdicts": [{"rule": "req.r", "route": "route.feed", "status": "ALLOWED"}],
                    "timeline": [{"at": 40.0}],
                }]
            },
            scen, 0.2,
            {
                "released": {"B1": [{"t": 2.0, "piece": "p0", "kind": "bank", "route_id": "route.bank", "target": "thing.bin blue 1"}]},
                "captured": {"B1": []}, "peak_pitch": {"B1": 0.0}, "peak_height": {"B1": 0.5},
                "peak_ext": {"B1": 0.0}, "latched": {"B1": None}, "human_shots": 3, "human_scored": 2,
            },
            TimeBuckets(["B1"]),
        )
        self.assertEqual(out["blueRankingPoints"], 4.0)
        self.assertEqual(out["bonusRankingPoints"]["BLUE"], ["award.bonus-climb-rp"])
        self.assertEqual(out["deliveryRoutes"]["ALLOWED"], {"route.feed": 1})
        self.assertEqual(out["bankedCounts"], {"B1": 1})
        self.assertEqual(out["humanShots"], 3)
        self.assertEqual(out["humanScored"], 2)

    def test_wide_rung_slots_and_two_endpoint_target_ladder(self):
        """Catches IndexError on 2-endpoint target_xyz and missing 3-slot approach_poses_xy on wide rungs."""
        from frc_design_kernel.trials.ai_targets import _select_endgame_target
        from frc_design_kernel.trials.concept_endgame import resolve_target_ladder
        from frc_design_kernel.trials.concept_spec import EndgameTargetSpec

        season, field = _invented_climb_season_and_field()
        eg_targets = discover_endgame_targets(season, field)
        low_blue = eg_targets["BLUE"][0]
        self.assertEqual(len(low_blue.approach_poses_xy), 3)
        self.assertEqual([round(p[1], 2) for p in low_blue.approach_poses_xy], [-0.34, 0.0, 0.34])

        # Legacy 2-endpoint target_xyz must not raise IndexError in resolve_target_ladder.
        legacy_eg = EndgameTargetSpec(
            "BLUE", "thing.bar-low blue 1", (4.65, 0.0), ((5.2, -0.5, 0.78), (5.2, 0.5, 0.78)),
        )
        keys, _, zs, _ = resolve_target_ladder(
            legacy_eg, (legacy_eg,), EndgamePortSpec(enabled=True, climb_s=2.0, reach_height_m=0.82), 0.90,
        )
        self.assertEqual(keys, ("thing.bar-low blue 1",))
        self.assertAlmostEqual(zs[0], 0.78, places=4)

        # Control: when one outer slot on the wide rung is occupied, second robot picks opposite outer slot.
        pol = load_role_policy({"format": 1, "behaviors": [{"module": "endgame_climb", "priority": 5.0}]}, native_areas=())
        spec = ConceptRobotSpec(
            "sc", "SC", 0.68, 0.68, 0.08, 0.50, 0.75, 0.25, 45.0, 4.2, 4.5, 5.0, 2, 0.1,
            (IntakePortSpec("in", "front", 0.5, 0.12, 0.7, 0.2),), (OutputPortSpec("out", "front", "ranged", 0.25),),
            endgame=EndgamePortSpec(enabled=True, climb_s=2.0, reach_height_m=0.75, climb_periods=("TELEOP",)),
        )
        g = CorridorGraph({"a": NavNode("a", 3.6, 0.0, "blue"), "b": NavNode("b", 4.65, 0.0, "blue")}, (NavEdge("a", "b"),))
        e1 = RobotEntry("B1", "BLUE", 1, spec, pol, (3.6, 0.0), 0.0)
        scen = ConceptMatchScenario("wide", "wide", "match", (e1,), (), 0.075, 0.2, g, {}, endgame_targets=eg_targets, use_field_obstacles=False)
        opp, _, dock_xy, _, _ = _select_endgame_target(
            e1, scen, (3.6, 0.0), 0.0, spec.to_envelope(), {}, False, False,
            ((4.65, -0.34),), busy_partner_xys=((4.65, -0.34),), phase="DRIVER_OPERATED",
        )
        self.assertIsNotNone(opp)
        self.assertGreater(dock_xy[1], 0.25)


if __name__ == "__main__":
    unittest.main()
