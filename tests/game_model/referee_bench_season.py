"""An invented season and field for the referee's speed benchmark, shaped like a real season as the referee reads
it: two alliances of three robots, a 160 s match, about 30 robot states, a few alliance states, piece states that
robots count on every piece, five scoring events, about 25 rules a match can break with a dozen live requirements, and
about 60 requirements officials judge. Nothing
here copies a real game or field; every word and number is made up.

The invented rule book: Opening 0-15 s (autonomous), Main 15-160 s, Late 130-160 s. Each alliance has eight pens
(zone.pen-1 to zone.pen-8), a pad and a switch, three towers with a mouth each and three bars. Orbs and crates are
pieces. A robot's state in a pen, on a bar, at a tower or carrying is checked at 160 s. Orbs through a mouth score;
while the switch is held the shot is worth more, and the boost (5 s, 2 s grace) adds more. Robots are limited in
height, in what they hold or herd, and must not touch the other alliance's towers or enter its pens in Opening."""

import hashlib
from datetime import date
from fractions import Fraction

from game_model import (Achievement, Actor, AnyOf, Award, Band, Basis, Belonging, Blank, CheckedAt, Combine, Control,
                        Copy, Count, CountedUntil, Coverage, Datum, Dimension, DocKind, Document, Duration, Edges,
                        Exactness, Firmness, Game, InState, InZone, Instant, Judge, Length, Limit, MatchLevel, Measure,
                        Measured, Must, Nature, Observed, Penalty, PenaltyEffect, Per, Period, PeriodKind, Piece,
                        Points, Requirement, Sanction, Season, Shape, Side, Source, SourceKind, Stage, Support, Tape,
                        Tested, Thing, ThingKind, Tier, Times, Touches, Unbounded, Whom, Zone, ZoneForm, ZoneTest)
from game_model.vocab_select import CreditEvent, PartRole

NA = Blank.NOT_APPLICABLE
BOOK_TEXT = __doc__
DOC = Document(id="doc.bench", label="invented benchmark rule book", kind=DocKind.MANUAL, version="1",
               issued=date(2000, 1, 1), location="tests/game_model/referee_bench_season.py",
               sha256=hashlib.sha256(BOOK_TEXT.encode()).hexdigest())
SRC = Source(id="src.bench", label="the rule book", key="B1", kind=SourceKind.NUMBERED_RULE, document=DOC, page=1,
             quote="the invented benchmark rule book", coverage=Coverage.COVERED)
S = (SRC,)
BOTH = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
PENS, TOWERS, SHELVES = 8, 3, 9
END = 160

GAME = Game(id="game", label="match", sources=S, alliances=Count(2), robots_per_alliance=Count(3),
            teams_per_alliance=Count(3), match_end=Instant(END), momentary_under=Duration(3),
            continuous_over=Duration(10), year=2000)
OPENING = Period(id="period.opening", label="Opening", sources=S, kind=PeriodKind.PHASE, start=Instant(0),
                 end=Instant(15), control=Control.AUTONOMOUS)
MAIN = Period(id="period.main", label="Main", sources=S, kind=PeriodKind.PHASE, start=Instant(15), end=Instant(END),
              control=Control.DRIVER_OPERATED)
LATE = Period(id="period.late", label="Late", sources=S, kind=PeriodKind.WINDOW, start=Instant(130), end=Instant(END),
              control=NA)
FIELD = Thing(id="thing.field", label="field", sources=S, kind=ThingKind.FIELD, belongs=Belonging.SHARED,
              copies=Count(1), part_of=())
FLOOR = Thing(id="thing.floor", label="floor", sources=S, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.SHARED,
              copies=Count(1), part_of=(FIELD,))
ROBOT = Thing(id="thing.robot", label="robot", sources=S, kind=ThingKind.ROBOT, belongs=Belonging.EACH_ALLIANCE,
              copies=Count(3), part_of=())
BUMPERS = Thing(id="thing.bumpers", label="bumpers", sources=S, kind=ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT,), roles=(PartRole.BUMPERS,))
ORB = Piece(id="piece.orb", label="orb", sources=S, shape=Shape.BALL, firmness=Firmness.RIGID, belongs=Belonging.SHARED)
CRATE = Piece(id="piece.crate", label="crate", sources=S, shape=Shape.CUBE, firmness=Firmness.RIGID,
              belongs=Belonging.SHARED)
MINOR = Penalty(id="pen.minor", label="minor", sources=S, points_to_opponent=Points(3),
                effect=PenaltyEffect.POINTS_TO_OPPONENT)
MAJOR = Penalty(id="pen.major", label="major", sources=S, points_to_opponent=Points(10),
                effect=PenaltyEffect.POINTS_TO_OPPONENT)


def own(row) -> Copy:
    return Copy(of=row, side=Side.OWN)


def theirs(row) -> Copy:
    return Copy(of=row, side=Side.OPPONENT)


def _thing(ident: str, kind=ThingKind.FIXED_STRUCTURE, part_of=None) -> Thing:
    return Thing(id=ident, label=ident.split(".")[1], sources=S, kind=kind, belongs=Belonging.EACH_ALLIANCE,
                 copies=Count(1), part_of=(FIELD,) if part_of is None else part_of)


def _zone(ident: str, top=Unbounded.UNBOUNDED) -> Zone:
    return Zone(id=ident, label=ident.split(".")[1], sources=S, form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE,
                copies=Count(1), top=top, tape=Tape.INCLUDED, part_of=(FIELD,))


TOWER = [_thing(f"thing.tower-{k}") for k in range(1, TOWERS + 1)]
MOUTH = [_thing(f"thing.mouth-{k}", ThingKind.FEATURE, (TOWER[k - 1],)) for k in range(1, TOWERS + 1)]
BAR = [_thing(f"thing.bar-{k}") for k in range(1, TOWERS + 1)]
SHELF = Thing(id="thing.shelf", label="shelf", sources=S, kind=ThingKind.FIXED_STRUCTURE,
              belongs=Belonging.EACH_ALLIANCE, copies=Count(SHELVES), part_of=(FIELD,))
PEN = [_zone(f"zone.pen-{k}") for k in range(1, PENS + 1)]
PAD, SWITCH, LIFT = _zone("zone.pad"), _zone("zone.switch"), _zone("zone.lift", Length(5))


def _state(ident: str, *conditions, actor=Actor.ROBOT, **test) -> Achievement:
    return Achievement(id=ident, label=ident.split(".")[1], sources=S, actor=actor,
                       test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=tuple(conditions),
                                     **test))


def _in(zone, test=ZoneTest.PARTLY_IN, part=ROBOT) -> InZone:
    return InZone(robot=Tested.ACTOR, part=part, test=test, zones=(own(zone),))


def _touch(things: tuple, support=Support.CONTACT, touching=True, part=ROBOT) -> Touches:
    return Touches(robot=Tested.ACTOR, part=part, things=things, excludes=(), via=(), within=(), touching=touching,
                   support=support)


def _count(subject, per=Per.EACH_ALLIANCE, least=1) -> Measured:
    return Measured(subject=subject, measure=Measure.COUNT, basis=Basis.MEASURED, per=(per,), least=Count(least),
                    most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED)


def robot_states() -> list:
    """About 30 robot states, as a real season has: pens partly and entirely in, bars, towers, choices and chains."""
    out = []
    for k, pen in enumerate(PEN, 1):
        out.append(_state(f"ach.in-pen-{k}", _in(pen)))
        out.append(_state(f"ach.all-in-pen-{k}", _in(pen, ZoneTest.ENTIRELY_IN, BUMPERS)))
    for k in range(TOWERS):
        out.append(_state(f"ach.on-bar-{k + 1}", _touch((own(BAR[k]),), Support.SOME)))
        out.append(_state(f"ach.at-tower-{k + 1}", _touch((own(TOWER[k]),))))
    out.append(_state("ach.hung", _touch((own(BAR[0]), own(BAR[1])), Support.ALL)))
    out.append(_state("ach.off-floor", _touch((FLOOR,), Support.SOME, touching=False)))
    out.append(_state("ach.near-towers", AnyOf(cases=(_in(PEN[0]), _in(PEN[1]), _in(PEN[2])))))
    out.append(_state("ach.in-lift", _in(LIFT, ZoneTest.ENTIRELY_IN)))
    out.append(_state("ach.carrying", _count(ORB, Per.EACH_ROBOT)))
    by_id = {s.id: s for s in out}
    out.append(_state("ach.parked", _in(PEN[7], ZoneTest.ENTIRELY_IN),
                      InState(robot=Tested.ACTOR, state=by_id["ach.on-bar-1"], holds=False)))
    out.append(_state("ach.loaded-at-tower", InState(robot=Tested.ACTOR, state=by_id["ach.carrying"], holds=True),
                      InState(robot=Tested.ACTOR, state=by_id["ach.at-tower-1"], holds=True)))
    return out


ROBOT_STATES = robot_states()
_BY_ID = {s.id: s for s in ROBOT_STATES}
ON_PAD = _state("ach.on-pad", _in(PAD))
ON_SWITCH = _state("ach.on-switch", _in(SWITCH))
BOOST = _state("ach.boost", actor=Actor.ALLIANCE, begun_by=(_count(ON_PAD),))
LIT = _state("ach.lit", _count(ON_SWITCH), actor=Actor.ALLIANCE)
CROWD = _state("ach.crowd", _count(_BY_ID["ach.in-pen-3"], least=2), actor=Actor.ALLIANCE)
PARKED_ALL = _state("ach.all-parked", _count(_BY_ID["ach.parked"], least=3), actor=Actor.ALLIANCE)
ALLIANCE_STATES = [BOOST, LIT, CROWD, PARKED_ALL]


def _piece_state(ident: str, *conditions) -> Achievement:
    return Achievement(id=ident, label=ident.split(".")[1], sources=S, actor=Actor.PIECE,
                       test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(ORB,),
                                     conditions=tuple(conditions)))


ORB_BORNE = _piece_state("ach.orb-borne", _touch((ROBOT,), Support.ALL, part=ORB))
ORB_TOUCHED = _piece_state("ach.orb-touched", _touch((ROBOT,), part=ORB))
ORB_HELD = _piece_state("ach.orb-held", AnyOf(cases=(_touch((ROBOT,), Support.SOME, part=ORB),
                                                     InState(robot=Tested.ACTOR, state=ORB_BORNE, holds=True))))
ORB_HERDED = _piece_state("ach.orb-herded", InState(robot=Tested.ACTOR, state=ORB_TOUCHED, holds=True),
                          InState(robot=Tested.ACTOR, state=ORB_HELD, holds=False))
PIECE_STATES = [ORB_BORNE, ORB_TOUCHED, ORB_HELD, ORB_HERDED]
"""Piece states, each tested on every piece for every robot that counts them, as real seasons' 'controls N pieces'."""
CONTROLS_TWO = _state("ach.controls-two", _count(ORB_HELD, Per.EACH_ROBOT, least=2))
HERDS = _state("ach.herds", _count(ORB_HERDED, Per.EACH_ROBOT))
ORB_SHELVED = _piece_state("ach.orb-shelved", _touch((Copy(of=SHELF, side=Side.ANY),), Support.SOME, part=ORB))


def _per_shelf(subject, per: tuple, least: int) -> Measured:
    return Measured(subject=subject, measure=Measure.COUNT, basis=Basis.MEASURED, per=per, least=Count(least),
                    most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED)


SHELF_FILLED = Achievement(id="ach.shelf-filled", label="shelf filled", sources=S, actor=Actor.ELEMENT,
                           test=Observed(nature=Nature.STATE, judged_by=Judge.FIELD_SYSTEM, involves=(SHELF,),
                                         conditions=(_per_shelf(ORB_SHELVED, (SHELF,), 1),)))
SHELF_STACKED = _state("ach.shelf-stacked", _per_shelf(ORB_SHELVED, (Per.EACH_ALLIANCE, SHELF), 2),
                       actor=Actor.ALLIANCE)
SHELF_STATES = [ORB_SHELVED, SHELF_FILLED, SHELF_STACKED]
"""Counts per copy of a Thing: orbs resting on each of an alliance's shelves, as real seasons count pieces per node."""


def _size(ident: str, measure: Measure, seconds: int) -> Dimension:
    return Dimension(id=ident, label=ident.split(".")[1], sources=S, of=BOOST, measure=measure, reference=NA,
                     value=Band(nominal=Duration(seconds), least=Blank.NOT_STATED, most=Duration(seconds),
                                exactness=Exactness.EXACT))


def _event(ident: str, place, *conditions) -> Achievement:
    return Achievement(id=ident, label=ident.split(".")[1], sources=S, actor=Actor.ALLIANCE,
                       test=Observed(nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=(ORB, own(place)),
                                     conditions=tuple(conditions)))


EVENTS = [_event(f"ach.orb-in-tower-{k + 1}", TOWER[k]) for k in range(TOWERS)] + [
    _event("ach.lit-shot", TOWER[0], InState(robot=Tested.ACTOR, state=LIT, holds=True)),
    _event("ach.boosted-orb", TOWER[1], InState(robot=Tested.ACTOR, state=BOOST, holds=True))]


def awards() -> list:
    out = []
    for s in ROBOT_STATES + [PARKED_ALL]:
        out.append(Award(id=f"award.{s.id[4:]}", label=s.label, sources=S, achievement=s, value=Points(2),
                         during=(MAIN,), assessed=CheckedAt(at=Instant(END), reached_by=NA), levels=BOTH,
                         credit_event=CreditEvent.CHECKED))
    for e in EVENTS:
        for period in (OPENING, MAIN):
            out.append(Award(id=f"award.{e.id[4:]}-{period.label.lower()}", label=e.label, sources=S, achievement=e,
                             value=Points(1), during=(period,), assessed=CountedUntil(until=period.end), levels=BOTH,
                             credit_event=CreditEvent.SENSED))
    return out


def _tier(penalty: Penalty) -> tuple:
    return (Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE, effects=(
        Sanction(penalty=penalty, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),)),)


def _limit(ident: str, measure: Measure, most, when: tuple, subject=ROBOT, conditions=(), reference=NA,
           penalty=MINOR) -> Limit:
    return Limit(id=ident, label=ident.split(".")[1], sources=S, subject=subject, measure=measure,
                 basis=Basis.MEASURED, per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=most,
                 edges=Edges.ALLOWED, or_meets=(), reference=reference, excludes=(), when=when,
                 conditions=tuple(conditions), judged_by=Judge.OFFICIALS, allowance=(), consequences=_tier(penalty))


def limits() -> list:
    """About 25 rules with a measure: heights by period, pieces held (in places), a state's length and count."""
    out = [_limit("limit.height-opening", Measure.HEIGHT, Length(1), (OPENING,)),
           _limit("limit.height-main", Measure.HEIGHT, Length(Fraction(6, 5)), (MAIN,)),
           _limit("limit.top-late", Measure.TOP_ABOVE, Length(Fraction(3, 2)), (LATE,),
                  reference=Datum.FIELD_CARPET),
           _limit("limit.bottom-main", Measure.BOTTOM_ABOVE, Length(Fraction(1, 2)), (MAIN,),
                  reference=Datum.FIELD_CARPET),
           _limit("limit.orbs-held", Measure.COUNT, Count(1), (Stage.WHOLE_MATCH,), subject=ORB),
           _limit("limit.crates-held", Measure.COUNT, Count(1), (Stage.WHOLE_MATCH,), subject=CRATE),
           _limit("limit.pen-5-time", Measure.DURATION, Duration(10), (MAIN,), subject=_BY_ID["ach.in-pen-5"]),
           _limit("limit.bar-uses", Measure.OCCURRENCES, Count(3), (MAIN,), subject=_BY_ID["ach.on-bar-1"])]
    for k, pen in enumerate(PEN, 1):
        out.append(_limit(f"limit.orbs-in-pen-{k}", Measure.COUNT, Count(0), (MAIN,), subject=ORB,
                          conditions=(_in(pen),)))
    for k, pen in enumerate(PEN[:5], 1):
        out.append(_limit(f"limit.tall-in-pen-{k}", Measure.HEIGHT, Length(Fraction(9, 10)), (MAIN,),
                          conditions=(_in(pen),)))
    out.append(_limit("limit.orbs-late", Measure.COUNT, Count(1), (LATE,), subject=ORB, penalty=MAJOR))
    out.append(_limit("limit.held", Measure.COUNT, Count(1), (Stage.WHOLE_MATCH,), subject=ORB_HELD))
    out.append(_limit("limit.borne-opening", Measure.COUNT, Count(0), (OPENING,), subject=ORB_BORNE))
    out.append(_limit("limit.herded", Measure.COUNT, Count(2), (MAIN,), subject=ORB_HERDED))
    return out


def _requirement(ident: str, must: Must, demands: tuple, when: tuple, conditions=(), penalty=MINOR) -> Requirement:
    return Requirement(id=ident, label=ident.split(".")[1], sources=S, actor=ROBOT, must=must, among=(), involves=(),
                       excludes=(), demands=demands, when=when, conditions=tuple(conditions),
                       judged_by=Judge.OFFICIALS, allowance=(), consequences=_tier(penalty), events=())


def requirements() -> list:
    """About 15 live requirements (places, contacts, states) and 60 that officials judge (no typed demand)."""
    out = [_requirement("req.start-in-pen", Must.MUST, (_in(PEN[0], ZoneTest.ENTIRELY_IN, BUMPERS),),
                        (Stage.MATCH_START,))]
    for k in range(TOWERS):
        out.append(_requirement(f"req.not-their-tower-{k + 1}", Must.MUST_NOT,
                                (_touch((theirs(TOWER[k]),)),), (Stage.WHOLE_MATCH,), penalty=MAJOR))
        out.append(_requirement(f"req.not-their-bar-{k + 1}", Must.MUST_NOT,
                                (_touch((theirs(BAR[k]),)),), (LATE,), penalty=MAJOR))
    for k, pen in enumerate(PEN[:5], 1):
        out.append(_requirement(f"req.not-their-pen-{k}", Must.MUST_NOT,
                                (InZone(robot=Tested.ACTOR, part=ROBOT, test=ZoneTest.PARTLY_IN,
                                        zones=(theirs(pen),)),), (OPENING,)))
    out.append(_requirement("req.not-hung-opening", Must.MUST_NOT,
                            (InState(robot=Tested.ACTOR, state=_BY_ID["ach.hung"], holds=True),), (OPENING,)))
    out.append(_requirement("req.not-crowding", Must.MUST_NOT,
                            (InState(robot=Tested.ACTOR, state=_BY_ID["ach.in-pen-6"], holds=True),), (LATE,),
                            conditions=(_in(PEN[6]),)))
    for k in range(60):
        out.append(_requirement(f"req.judged-{k + 1}", Must.MUST_NOT, (), (MAIN,)))
    return out


ROWS = [DOC, SRC, GAME, OPENING, MAIN, LATE, FIELD, FLOOR, ROBOT, BUMPERS, ORB, CRATE, MINOR, MAJOR, *TOWER, *MOUTH,
        *BAR, *PEN, PAD, SWITCH, LIFT, *ROBOT_STATES, ON_PAD, ON_SWITCH, *ALLIANCE_STATES, *PIECE_STATES, CONTROLS_TWO, HERDS,
        SHELF, *SHELF_STATES,
        _size("dim.boost-time", Measure.DURATION, 5), _size("dim.boost-grace", Measure.GRACE, 2), *EVENTS, *awards(),
        *limits(), *requirements()]


def season() -> Season:
    return Season(list(ROWS))


def box(x0: float, x1: float, y0: float, y1: float) -> list:
    """A rectangle's outline, corners turning anticlockwise seen from above."""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


BOUNDARY = (-8.0, 8.0, -4.0, 4.0)


def zones() -> dict:
    """Each blue zone's outline and heights; the red zone is the blue one turned half way round the field centre."""
    out = {}
    for k in range(PENS):
        x0, y0 = 0.5 + (k % 4) * 1.8, -3.5 + (k // 4) * 4.0
        out[f"zone.pen-{k + 1}"] = (box(x0, x0 + 1.6, y0, y0 + 3.0), [0.0, 10.0])
    out["zone.pad"] = (box(0.2, 1.2, -0.4, 0.4), [0.0, 10.0])
    out["zone.switch"] = (box(7.0, 7.9, -0.4, 0.4), [0.0, 10.0])
    out["zone.lift"] = (box(6.0, 7.6, -3.9, -2.4), [0.3, 5.0])
    return out


def authored() -> dict:
    items = []
    for of, (plan, band) in zones().items():
        for alliance, sign in (("blue", 1), ("red", -1)):
            items.append({"of": of, "alliance": alliance, "copy": 1, "kind": "shape", "source": {"cited": [SRC.id]},
                          "pieces": [{"plan": [[sign * x, sign * y] for x, y in plan], "band": band}]})
    return {"schema": "game_model/field-authored@1", "identity": {"year": 2000, "manuals": [DOC.sha256]},
            "boundary": box(*BOUNDARY), "items": items}


EXTRACTED = {"schema": "frc-design-kernel/field-geometry@1", "units": {"length": "m", "angle": "deg"}, "items": [],
             "skipped": {"parts": [], "items": []}}
