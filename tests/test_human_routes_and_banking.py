"""Season-neutral tests for human delivery routes, two-way off-field banking, and 3D low-opening containment."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
import unittest
from xml.etree.ElementTree import Element, SubElement, tostring

from game_model import (
    Achievement, Alliance, Award, Basis, Belonging, Blank, Choice, Count,
    CountedUntil, Coverage, CreditEvent, DocKind, Document, Duration, Edges,
    Firmness, Game, Instant, Length, Limit, MatchLevel, Measure, Must, Nature,
    Observed, Penalty, PenaltyEffect, Per, Period, PeriodKind, Piece,
    PiecePassage, Points, Requirement, Route, Sanction, Season, Shape,
    Source, SourceKind, Stage, Supply, Tape, Thing, ThingKind, Tier,
    Unbounded, Whom, Zone, ZoneForm,
)
from game_model.geometry_types import FieldGeometry, GeometryItem, GeometryKind, ItemSource, PlanPiece
from game_model.referee import Referee, RefereeInputError
from game_model.scoring import Copy
from game_model.vocab import Actor, Control, Judge, Side

from frc_design_kernel.trials.concept_geometry import add_field_and_stock_xml, extract_season_supplies
from frc_design_kernel.trials.concept_human_routes import (
    BankingTargetSpec,
    OffFieldBufferPool,
    build_people_roster,
    clamp_outside_tape_planes,
    emit_human_delivery,
    extract_season_human_routes,
)
from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph


def _rect(x0: float, x1: float, y0: float, y1: float) -> tuple[tuple[float, float], ...]:
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _box_plan(cx: float, cy: float, h: float = 0.4) -> list[list[float]]:
    return [[cx - h, cy - h], [cx + h, cy - h], [cx + h, cy + h], [cx - h, cy + h]]


def _synthetic_route_season_and_field():
    """Build a purely synthetic, season-neutral Season + FieldGeometry with stacked openings, divider, bin, and goal."""
    doc = Document(id="doc.syn", label="Synthetic", kind=DocKind.MANUAL, version="1", issued=date(2000, 1, 1), location="synthetic", sha256="0" * 64)
    src = (Source(id="src.syn", label="Synthetic Rule", key="S1", kind=SourceKind.NUMBERED_RULE, document=doc, page=1, quote="synthetic", coverage=Coverage.COVERED),)
    p_auto = Period(id="period.auto", label="AUTO", sources=src, kind=PeriodKind.PHASE, start=Instant(0), end=Instant(15), control=Control.AUTONOMOUS)
    p_tele = Period(id="period.teleop", label="TELEOP", sources=src, kind=PeriodKind.PHASE, start=Instant(15), end=Instant(60), control=Control.DRIVER_OPERATED)
    game = Game(id="game", label="Synthetic Match", sources=src, alliances=Count(2), robots_per_alliance=Count(3), teams_per_alliance=Count(3), match_end=Instant(60), momentary_under=Duration(3), continuous_over=Duration(10), evidence_cutoff=Blank.NOT_STATED)

    orb = Piece(id="piece.orb", label="Orb", sources=src, shape=Shape.BALL, firmness=Firmness.RIGID, belongs=Belonging.SHARED)
    t_field = Thing(id="thing.field", label="Field", sources=src, kind=ThingKind.FIELD, belongs=Belonging.SHARED, copies=Count(1), part_of=())
    t_carpet = Thing(id="thing.carpet", label="Carpet", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.SHARED, copies=Count(1), part_of=(t_field,))
    t_wall = Thing(id="thing.barrier-wall", label="Barrier Wall", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(t_field,))
    t_ramp = Thing(id="thing.upper-ramp", label="Upper Ramp", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(t_wall,))
    t_up_gate = Thing(id="thing.upper-gate", label="Upper Gate", sources=src, kind=ThingKind.FEATURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(t_ramp,))
    t_bin = Thing(id="thing.lower-bin", label="Lower Bin", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(t_wall,))
    t_lo_gate = Thing(id="thing.lower-gate", label="Lower Gate", sources=src, kind=ThingKind.FEATURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(t_bin,))
    t_div = Thing(id="thing.lower-gate-divider", label="Lower Divider", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(t_wall,))
    t_goal = Thing(id="thing.goal-box", label="Goal Box", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(t_field,))
    t_g_open = Thing(id="thing.goal-opening", label="Goal Opening", sources=src, kind=ThingKind.FEATURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(t_goal,))
    t_g_det = Thing(id="thing.goal-detector", label="Goal Detector", sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(t_goal,))
    t_robot = Thing(id="thing.robot", label="Robot", sources=src, kind=ThingKind.ROBOT, belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=())
    t_attendant = Thing(id="thing.attendant", label="Attendant", sources=src, kind=ThingKind.PERSON, belongs=Belonging.EACH_TEAM, copies=Count(1), part_of=())

    z_field = Zone(id="zone.field-space", label="Field Space", sources=src, form=ZoneForm.VOLUME, belongs=Belonging.SHARED, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.INCLUDED, part_of=(t_field,))
    z_apron = Zone(id="zone.apron", label="Off-field Apron", sources=src, form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Blank.NOT_APPLICABLE, part_of=())
    z_tape = Zone(id="zone.apron-tape-plane", label="Apron Tape Plane", sources=src, form=ZoneForm.PLANE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.EXCLUDED, part_of=())

    own = lambda r: Copy(of=r, side=Side.OWN)
    rt_upper = Route(id="route.upper-feed", label="Upper Feed", sources=src, pieces=(orb,), from_place=own(t_ramp), to_place=z_field, through=(own(t_up_gate),), moved_by=t_attendant, during=(p_auto, p_tele), takes=Blank.NOT_APPLICABLE)
    rt_lower = Route(id="route.lower-feed", label="Lower Feed", sources=src, pieces=(orb,), from_place=own(t_bin), to_place=z_field, through=(own(t_lo_gate),), moved_by=t_attendant, during=(p_auto, p_tele), takes=Blank.NOT_APPLICABLE)
    rt_over = Route(id="route.over-barrier", label="Over Barrier", sources=src, pieces=(orb,), from_place=own(z_apron), to_place=z_field, through=(own(t_wall),), moved_by=t_attendant, during=(p_auto, p_tele), takes=Blank.NOT_APPLICABLE)
    rt_bank = Route(id="route.robot-bank", label="Robot Bank", sources=src, pieces=(orb,), from_place=z_field, to_place=own(t_bin), through=(own(t_lo_gate),), moved_by=t_robot, during=(p_auto, p_tele), takes=Blank.NOT_APPLICABLE)

    sup_ramp = Supply(id="supply.upper-ramp", label="Ramp Orbs", sources=src, piece=orb, at=own(t_ramp), whose=Belonging.EACH_ALLIANCE, least=Count(12), most=Count(12), chosen=Choice.FIXED, share_of=(), events=())
    pen_major = Penalty(id="pen.major", label="Major", sources=src, points_to_opponent=Points(15), effect=PenaltyEffect.POINTS_TO_OPPONENT)
    from game_model.vocab import Combine, Times
    conseq = (Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE, effects=(Sanction(penalty=pen_major, times=Times.ONCE, whom=Whom.VIOLATING_ALLIANCE),), officials_choose=False),)
    lim_tape = Limit(
        id="limit.tape-reach", label="No reach past tape plane", sources=src, subject=t_attendant, measure=Measure.EXTENSION,
        basis=Basis.MEASURED, per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=Length(0, "m"), edges=Edges.ALLOWED,
        or_meets=(), reference=own(z_tape), excludes=(), when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS,
        allowance=(), consequences=conseq,
    )
    req_routes = Requirement(
        id="req.delivery-routes", label="Allowed routes", sources=src, actor=t_attendant, must=Must.ONLY_THESE,
        among=(orb,), involves=(rt_upper, rt_lower, rt_over), excludes=(), demands=(), when=(Stage.WHOLE_MATCH,),
        conditions=(), judged_by=Judge.OFFICIALS, allowance=(), consequences=conseq,
    )

    ach_score = Achievement(id="ach.orb-scored", label="Orb scored", sources=src, actor=Actor.ALLIANCE, test=Observed(nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=(orb,), passage=PiecePassage(entry=own(t_g_open), detector=own(t_g_det), within=t_goal)))
    aw_tele = Award(id="award.orb-teleop", label="Teleop Orb", sources=src, achievement=ach_score, value=Points(2), during=(p_tele,), assessed=CountedUntil(until=Instant(60)), levels=(MatchLevel.QUALIFICATION,), credit_event=CreditEvent.SENSED)

    rows = [
        p_auto, p_tele, game, orb, t_field, t_carpet, t_wall, t_ramp, t_up_gate, t_bin, t_lo_gate, t_div,
        t_goal, t_g_open, t_g_det, t_robot, t_attendant, z_field, z_apron, z_tape,
        rt_upper, rt_lower, rt_over, rt_bank, sup_ramp, lim_tape, req_routes, ach_score, aw_tele,
    ]
    season = Season(rows)

    src0 = ItemSource()
    items = [
        GeometryItem(of="thing.carpet", kind=GeometryKind.SHAPE, alliance=Blank.NOT_APPLICABLE, copy=1, source=src0, pieces=(PlanPiece(plan=_rect(-6.0, 6.0, -3.0, 3.0), band=(0.0, 0.01)),)),
        GeometryItem(of="zone.field-space", kind=GeometryKind.SHAPE, alliance=Blank.NOT_APPLICABLE, copy=1, source=src0, pieces=(PlanPiece(plan=_rect(-6.0, 6.0, -3.0, 3.0), band=(0.0, 10.0)),)),
    ]
    for al, sgn in ((Alliance.BLUE, 1.0), (Alliance.RED, -1.0)):
        wx0, wx1 = (6.0, 6.12) if sgn > 0 else (-6.12, -6.0)
        bx0, bx1 = (6.02, 7.0) if sgn > 0 else (-7.0, -6.02)
        ax0, ax1 = (6.0, 8.5) if sgn > 0 else (-8.5, -6.0)
        y0, y1 = (1.6, 2.4) if sgn > 0 else (-2.4, -1.6)
        ym = 0.5 * (y0 + y1)
        wx = 6.0 * sgn
        tx = 6.35 * sgn
        gx = 2.8 * sgn
        items.extend([
            GeometryItem(of="thing.barrier-wall", kind=GeometryKind.SHAPE, alliance=al, copy=1, source=src0, pieces=(PlanPiece(plan=_rect(wx0, wx1, -3.0, 3.0), band=(0.0, 1.80)),)),
            GeometryItem(of="thing.upper-ramp", kind=GeometryKind.SHAPE, alliance=al, copy=1, source=src0, pieces=(PlanPiece(plan=_rect(bx0, bx1, y0, y1), band=(0.70, 1.05)),)),
            GeometryItem(of="thing.upper-gate", kind=GeometryKind.OPENING, alliance=al, copy=1, source=src0, through=(-sgn, 0.0, 0.0), outline=((wx, y0, 0.72), (wx, y1, 0.72), (wx, y1, 0.90), (wx, y0, 0.90))),
            GeometryItem(of="thing.lower-bin", kind=GeometryKind.SHAPE, alliance=al, copy=1, source=src0, pieces=(PlanPiece(plan=_rect(bx0, bx1, y0, y1), band=(0.0, 0.21)),)),
            GeometryItem(of="thing.lower-gate", kind=GeometryKind.OPENING, alliance=al, copy=1, source=src0, through=(sgn, 0.0, 0.0), outline=((wx, y0, 0.048), (wx, y1, 0.048), (wx, y1, 0.226), (wx, y0, 0.226))),
            GeometryItem(of="thing.lower-gate-divider", kind=GeometryKind.SHAPE, alliance=al, copy=1, source=src0, pieces=(PlanPiece(plan=_rect(wx + 0.01 * sgn - 0.02, wx + 0.01 * sgn + 0.02, ym - 0.022, ym + 0.022), band=(0.048, 0.225)),)),
            GeometryItem(of="zone.apron", kind=GeometryKind.SHAPE, alliance=al, copy=1, source=src0, pieces=(PlanPiece(plan=_rect(ax0, ax1, 1.4 * sgn if sgn > 0 else -2.8, 2.8 if sgn > 0 else -1.4), band=(0.0, 10.0)),)),
            GeometryItem(of="zone.apron-tape-plane", kind=GeometryKind.OPENING, alliance=al, copy=1, source=src0, through=(-sgn, 0.0, 0.0), outline=((tx, y0, 0.0), (tx, y1, 0.0), (tx, y1, 3.0), (tx, y0, 3.0))),
            GeometryItem(of="thing.goal-box", kind=GeometryKind.SHAPE, alliance=al, copy=1, source=src0, pieces=(PlanPiece(plan=_rect(gx - 0.45, gx + 0.45, -0.45, 0.45), band=(0.0, 1.60)),)),
            GeometryItem(of="thing.goal-opening", kind=GeometryKind.OPENING, alliance=al, copy=1, source=src0, through=(0.0, 0.0, -1.0), outline=((gx - 0.35, -0.35, 1.60), (gx + 0.35, -0.35, 1.60), (gx + 0.35, 0.35, 1.60), (gx - 0.35, 0.35, 1.60))),
            GeometryItem(of="thing.goal-detector", kind=GeometryKind.SHAPE, alliance=al, copy=1, source=src0, pieces=(PlanPiece(plan=_rect(gx - 0.30, gx + 0.30, -0.30, 0.30), band=(0.75, 1.15)),)),
        ])
    field = FieldGeometry(year=9999, manuals=(), boundary=_rect(-6.0, 6.0, -3.0, 3.0), items=tuple(items))
    return season, field


class HumanRoutesAndBankingTests(unittest.TestCase):
    def test_referee_forward_and_reverse_route_verdicts_with_reversed_control(self):
        """Catches wrong crossing direction or missing opening-plane clamping causing Referee RouteChecks VIOLATION."""
        season, field = _synthetic_route_season_and_field()
        sups, _ = extract_season_human_routes(season, field, route_modes="all")
        blue_upper = next(s for s in sups if s.alliance == "BLUE" and s.route_kind == "chute")
        blue_lower = next(s for s in sups if s.alliance == "BLUE" and s.route_kind == "floor_feed")
        up_outline = next(it.outline for it in field.items if it.of == "thing.upper-gate" and it.alliance == Alliance.BLUE)
        lo_outline = next(it.outline for it in field.items if it.of == "thing.lower-gate" and it.alliance == Alliance.BLUE)

        b1 = {
            "alliance": "BLUE", "slot": 1,
            "touches": [{"other": "thing.carpet none 1", "kind": "SUPPORT", "part": "ROBOT"}],
            "parts": {"ROBOT": {"plan": _box_plan(4.0, 0.0), "band": [0.0, 0.65], "upright_height_m": 0.65},
                      "BUMPERS": {"plan": _box_plan(4.0, 0.0), "band": [0.07, 0.14], "upright_height_m": 0.07}},
        }
        people = build_people_roster([{"id": "att-blue-1", "alliance": "BLUE", "role": "human_player", "pos": [7.5, 2.0, 0.0]}], {"B1": b1}, season=season, field=field)
        match = Referee(season, field).begin_rehearsal("BLUE", 1)
        match.step({"t": 0.0, "robots": {"B1": b1}, "people": people, "pieces": {}})

        # Valid FORWARD (upper gate) + valid REVERSE (lower gate, where through points into bin) -> ALLOWED, 0 violations
        r_fwd = emit_human_delivery(
            piece_id="orb_fwd", piece_kind="piece.orb", person_id="att-blue-1",
            release_xyz=blue_upper.release_xyz, arrival_xyz=blue_upper.drop_xyz,
            opening_key=blue_upper.opening_key, opening_through=blue_upper.opening_through,
            t_rel=20.0, t_cross=20.1, t_arrive=20.2, opening_outline=up_outline, route_kind="chute",
        )
        self.assertEqual(r_fwd["direction"], "FORWARD")
        match.step({"t": 20.1, "pieces": {"orb_fwd": r_fwd["crossing_piece"]}, "events": [r_fwd["crossing_event"]]})
        step_fwd = match.step({"t": 20.2, "pieces": {"orb_fwd": r_fwd["arrival_piece"]}, "deliveries": [r_fwd["delivery"]]})
        self.assertEqual(step_fwd["readings"][0]["delivery_verdicts"][0]["status"], "ALLOWED")
        self.assertEqual(step_fwd["readings"][0]["violations"], [])

        r_rev = emit_human_delivery(
            piece_id="orb_rev", piece_kind="piece.orb", person_id="att-blue-1",
            release_xyz=blue_lower.release_xyz, arrival_xyz=blue_lower.drop_xyz,
            opening_key=blue_lower.opening_key, opening_through=blue_lower.opening_through,
            t_rel=21.0, t_cross=21.1, t_arrive=21.2, opening_outline=lo_outline, route_kind="floor_feed",
        )
        self.assertEqual(r_rev["direction"], "REVERSE")
        match.step({"t": 21.1, "pieces": {"orb_rev": r_rev["crossing_piece"]}, "events": [r_rev["crossing_event"]]})
        step_rev = match.step({"t": 21.2, "pieces": {"orb_rev": r_rev["arrival_piece"]}, "deliveries": [r_rev["delivery"]]})
        self.assertEqual(step_rev["readings"][0]["delivery_verdicts"][0]["status"], "ALLOWED")
        self.assertEqual(step_rev["readings"][0]["violations"], [])

        # Failing control: forcing direction="FORWARD" on the REVERSE lower-gate crossing triggers VIOLATION!
        bad_ev = {**r_rev["crossing_event"], "piece": "orb_bad", "at": 22.1, "direction": "FORWARD"}
        bad_deliv = {**r_rev["delivery"], "piece": "orb_bad", "released_at": 22.0, "crossings": [{"key": blue_lower.opening_key, "at": 22.1}]}
        match.step({"t": 22.1, "pieces": {"orb_bad": r_rev["crossing_piece"]}, "events": [bad_ev]})
        step_bad = match.step({"t": 22.2, "pieces": {"orb_bad": r_rev["arrival_piece"]}, "deliveries": [bad_deliv]})
        self.assertEqual(step_bad["readings"][0]["delivery_verdicts"][0]["status"], "VIOLATION")
        self.assertGreater(len(step_bad["readings"][0]["violations"]), 0)

    def test_people_roster_slot_empty_alliance_guard_and_tape_plane_bounds(self):
        """Catches empty-alliance people crashing Referee (team_slot not in teams) and tape-plane reach bounds."""
        season, field = _synthetic_route_season_and_field()
        mans = [
            {"id": "att-b1", "alliance": "BLUE", "role": "human_player", "pos": [6.15, 2.0, 0.0]},  # inside tape plane x=6.35
            {"id": "att-r1", "alliance": "RED", "role": "human_player", "pos": [-7.5, -2.0, 0.0]},
        ]
        b1 = {
            "alliance": "BLUE", "slot": 1,
            "touches": [{"other": "thing.carpet none 1", "kind": "SUPPORT", "part": "ROBOT"}],
            "parts": {"ROBOT": {"plan": _box_plan(4.0, 0.0), "band": [0.0, 0.65], "upright_height_m": 0.65},
                      "BUMPERS": {"plan": _box_plan(4.0, 0.0), "band": [0.07, 0.14], "upright_height_m": 0.07}},
        }
        roster = build_people_roster(mans, {"B1": b1}, season=season, field=field)
        self.assertEqual(list(roster.keys()), ["att-b1"])
        self.assertEqual(roster["att-b1"]["team_slot"], 1)
        self.assertEqual(roster["att-b1"]["role"], "thing.attendant")
        self.assertGreater(mans[0]["pos"][0], 6.35)  # clamped outside tape plane!

        # Failing control: unclamped position fails tape-plane check; unguarded RED person crashes Referee!
        safe_x, _ = clamp_outside_tape_planes((6.15, 2.0), field, season, Alliance.BLUE)
        self.assertGreater(safe_x, 6.45)
        bad_roster = {"att-b1": {"role": "thing.attendant", "alliance": "BLUE", "team_slot": 1},
                      "att-r1": {"role": "thing.attendant", "alliance": "RED", "team_slot": 1}}
        with self.assertRaises(RefereeInputError):
            Referee(season, field).begin_rehearsal("BLUE", 1).step({"t": 0.0, "robots": {"B1": b1}, "people": bad_roster, "pieces": {}})

    def test_off_field_buffer_pool_fifo_continuity_and_duplicate_control(self):
        """Catches duplicate piece IDs, broken FIFO order, or capacity overflow in OffFieldBufferPool."""
        tgt = BankingTargetSpec("BLUE", "route.robot-bank", "thing.lower-bin blue 1", "thing.lower-gate blue 1", (1.0, 0.0, 0.0), (5.38, 1.8), (6.38, 1.79, 0.12), capacity_pieces=2)
        sup = StaffedSupplySpec("lower-feed-blue", "BLUE", "piece.orb", 0, (5.42, 1.79, 0.12), "zone.field-space none 1", route_kind="floor_feed", buffer_key="thing.lower-bin blue 1")
        pool = OffFieldBufferPool([tgt])
        queues = {"lower-feed-blue": []}

        self.assertTrue(pool.deposit("BLUE", tgt.key, 10, "orb-10", t=1.0, robot_id="B1", route_id=tgt.route_id))
        self.assertTrue(pool.deposit("BLUE", tgt.key, 11, "orb-11", t=1.5, robot_id="B1", route_id=tgt.route_id))
        # Failing controls: duplicate idx, duplicate piece_id, and over-capacity deposit all rejected!
        self.assertFalse(pool.deposit("BLUE", tgt.key, 10, "orb-99"))
        self.assertFalse(pool.deposit("BLUE", tgt.key, 99, "orb-11"))
        self.assertFalse(pool.deposit("BLUE", tgt.key, 12, "orb-12"))

        self.assertEqual(pool.available_for_supply(sup, queues), 2)
        p1 = pool.pop_for_supply(sup, queues)
        p2 = pool.pop_for_supply(sup, queues)
        self.assertEqual(p1[0], 10)
        self.assertEqual(p2[0], 11)
        self.assertIsNone(pool.pop_for_supply(sup, queues))

    def test_over_wall_score_emits_ballistic_arc_and_robot_none_passage(self):
        """Catches missing PiecePassage (robot=None) or barrier clearance failure on over_wall_score throws."""
        season, field = _synthetic_route_season_and_field()
        sups, _ = extract_season_human_routes(season, field, route_modes="over_wall_score")
        wall_sup = next(s for s in sups if s.alliance == "BLUE" and s.route_kind == "over_wall_score")
        tgt = SimpleNamespace(opening_key="thing.goal-opening blue 1", sensor_key="thing.goal-detector blue 1", center_xyz=(2.8, 0.0, 1.60))

        res_hit = emit_human_delivery(
            piece_id="orb_throw", piece_kind="piece.orb", person_id="att-b1",
            release_xyz=wall_sup.release_xyz, arrival_xyz=wall_sup.drop_xyz,
            opening_key=wall_sup.opening_key, opening_through=wall_sup.opening_through,
            t_rel=20.0, t_cross=20.1, t_arrive=20.2, route_kind="over_wall_score",
            wall_top_z=1.80, target=tgt, throw_succeeded=True,
        )
        self.assertIsNotNone(res_hit["ballistic_arc"])
        self.assertGreater(max(pt[2] for pt in res_hit["ballistic_arc"]), 1.95)
        self.assertEqual(len(res_hit["passage_events"]), 2)
        self.assertIsNone(res_hit["passage_events"][0]["robot"])

        # Score via native Referee with robot=None
        b1 = {"alliance": "BLUE", "slot": 1, "touches": [{"other": "thing.carpet none 1", "kind": "SUPPORT", "part": "ROBOT"}],
              "parts": {"ROBOT": {"plan": _box_plan(4.0, 0.0), "band": [0.0, 0.65], "upright_height_m": 0.65},
                        "BUMPERS": {"plan": _box_plan(4.0, 0.0), "band": [0.07, 0.14], "upright_height_m": 0.07}}}
        match = Referee(season, field).begin_rehearsal("BLUE", 1)
        match.step({"t": 0.0, "robots": {"B1": b1}, "people": {"att-b1": {"role": "thing.attendant", "alliance": "BLUE", "team_slot": 1}}, "pieces": {}})
        for ev in res_hit["passage_events"]:
            z = 1.60 if "opening" in ev["key"] else 0.90
            match.step({"t": ev["at"], "pieces": {"orb_throw": {"kind": "piece.orb", "at": [2.8, 0.0, z]}}, "events": [ev]})
        match.step({"t": 60.0})
        out = match.end()
        self.assertEqual(out["readings"][0]["score"]["alliances"]["BLUE"]["match_points"]["si"], 2.0)

        # Failing control: throw_succeeded=False emits zero PiecePassage events
        res_miss = emit_human_delivery(
            piece_id="orb_miss", piece_kind="piece.orb", person_id="att-b1",
            release_xyz=wall_sup.release_xyz, arrival_xyz=wall_sup.drop_xyz,
            opening_key=wall_sup.opening_key, opening_through=wall_sup.opening_through,
            t_rel=22.0, t_cross=22.1, t_arrive=22.2, route_kind="over_wall_score",
            wall_top_z=1.80, target=tgt, throw_succeeded=False,
        )
        self.assertEqual(res_miss["passage_events"], [])

    def test_backward_compatible_extract_season_supplies_defaults(self):
        """Catches extract_season_supplies silently injecting non-chute routes when route_modes is omitted."""
        season, field = _synthetic_route_season_and_field()
        default_sups = extract_season_supplies(season, field)["staffed_supplies"]
        self.assertTrue(all(s.route_kind == "chute" for s in default_sups))
        expanded = extract_season_supplies(season, field, route_modes="all")
        kinds = {s.route_kind for s in expanded["staffed_supplies"]}
        self.assertEqual(kinds, {"chute", "floor_feed", "over_wall"})
        self.assertGreater(len(expanded["banking_targets"]), 0)

    def test_mujoco_low_opening_containment_and_center_divider_control(self):
        """Catches stacked-aperture wall blockage or solid bin prism blocking low-rolled pieces in MuJoCo."""
        try:
            import mujoco as mj
        except ImportError:
            self.skipTest("mujoco not installed")
        season, field = _synthetic_route_season_and_field()
        sups, bank = extract_season_human_routes(season, field, route_modes="all")
        blue_bank = next(b for b in bank if b.alliance == "BLUE")
        spec = ConceptRobotSpec(
            id="bot", name="Bot", frame_x_m=0.65, frame_y_m=0.65, bumper_m=0.08,
            stowed_height_m=0.50, max_height_m=0.50, max_reach_m=0.25, mass_kg=45.0,
            top_speed_mps=4.0, accel_mps2=4.0, rot_rad_s=4.0,
            inputs=(IntakePortSpec("in", "front", 0.55, 0.15, 0.6, 0.2),),
            outputs=(OutputPortSpec("out", "front", "place", 0.2),),
            capacity=4, transfer_s=0.1,
        )
        sc = ConceptMatchScenario(
            id="low_opening_test", title="Low Opening", scope="test", robots=(), stock=(),
            piece_radius_m=0.075, piece_mass_kg=0.215, graph=CorridorGraph(points={}, edges=()),
            scoring_targets={}, staffed_supplies=tuple(sups),
        )
        del spec

        def _roll_x_at(y_launch: float) -> float:
            xml = Element("mujoco", model="low_open")
            SubElement(xml, "compiler", angle="degree")
            SubElement(xml, "option", timestep="0.004", gravity="0 0 -9.81")
            world = SubElement(xml, "worldbody")
            add_field_and_stock_xml(xml, world, field, sc, {})
            pb = SubElement(world, "body", name="piece_test", pos=f"5.65 {y_launch:.3f} 0.11")
            SubElement(pb, "freejoint", name="piece_test_free")
            SubElement(pb, "geom", name="piece_test_geom", type="sphere", size="0.075", mass="0.215")
            model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
            data = mj.MjData(model)
            bid = model.body("piece_test").id
            dadr = model.jnt_dofadr[model.body_jntadr[bid]]
            data.qvel[dadr:dadr + 3] = [3.0, 0.0, 0.0]
            for _ in range(180):
                mj.mj_step(model, data)
            return float(data.xpos[bid][0])

        # Off-divider lane (y=1.79 from BankingTargetSpec.drop_xyz) rolls cleanly past x=6.0 into bin!
        x_clear = _roll_x_at(blue_bank.drop_xyz[1])
        self.assertGreater(x_clear, 6.20, f"Low-rolled piece blocked before bin: x={x_clear}")

        # Failing control: rolling straight at center divider (y=2.00) is stopped before x=6.05!
        x_div = _roll_x_at(2.00)
        self.assertLess(x_div, 6.02, f"Divider failed to stop centered piece: x={x_div}")


if __name__ == "__main__":
    unittest.main()
