"""An invented season and field for the referee tests, and small ways to write snapshot streams for it. Nothing here
copies a real game or field; every word and number is made up.

The invented rule book: two alliances of two robots. Opening 0-10 s (autonomous), Main 10-60 s. Orbs are shared
pieces. An orb passing its alliance's goal mouth earns 1 point. A robot partly in its yard at 60 s earns 2 points,
entirely in it 3 more; resting on its ledge at 60 s earns 5; entirely in its lift space (0.3 m up to 5 m above the
carpet) at 60 s earns 4. A robot on its pad starts its alliance's boost: it lasts 5 s, and orbs sensed up to 2 s after
it ends still earn 2 more points. While a robot of the alliance is on its switch, its target is lit, and an orb through
the target's mouth earns 3 points. In Main a robot may be at most 1.0 m tall (minor foul: 3 points to the opponent).
"""

import hashlib
import json
import tempfile
from datetime import date
from pathlib import Path

from game_model import (Achievement, Actor, Award, Band, Basis, Belonging, Blank, CheckedAt, Combine, Control, Count, CountedUntil,
                        Coverage, Dimension, DocKind, Document, Duration, Edges, Exactness, Game, InState, InZone,
                        Instant, Judge, Length, Limit, MatchLevel, Measure, Measured, Nature, Observed, Penalty,
                        PenaltyEffect, Per, Period, PeriodKind, Piece, Points, Sanction, Season, Shape, Firmness,
                        Source, SourceKind, Thing, ThingKind, Tier, Times, Touches, Unbounded, Whom, Zone, ZoneForm,
                        ZoneTest, Copy, Side, Support, Tested, Tape)
from game_model.geometry import read_geometry
from game_model.snapshots import write_snapshot
from game_model.vocab_select import CreditEvent, PartRole

NA = Blank.NOT_APPLICABLE
BOOK_TEXT = __doc__
DOC = Document(id="doc.book", label="invented rule book", kind=DocKind.MANUAL, version="1", issued=date(2000, 1, 1),
               location="tests/game_model/referee_yard.py", sha256=hashlib.sha256(BOOK_TEXT.encode()).hexdigest())
SRC = Source(id="src.book", label="the rule book", key="R1", kind=SourceKind.NUMBERED_RULE, document=DOC, page=1,
             quote="the invented rule book", coverage=Coverage.COVERED)
S = (SRC,)
BOTH = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)


def own(row) -> Copy:
    return Copy(of=row, side=Side.OWN)


def _robot_state(ident: str, *conditions) -> object:
    return Achievement(id=ident, label=ident.split(".")[1], sources=S, actor=Actor.ROBOT,
                       test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=tuple(conditions)))


def _checked(ident: str, achievement, points: int) -> Award:
    return Award(id=ident, label=ident.split(".")[1], sources=S, achievement=achievement, value=Points(points),
                 during=(MAIN,), assessed=CheckedAt(at=Instant(60), reached_by=NA), levels=BOTH,
                 credit_event=CreditEvent.CHECKED)


def _sensed(ident: str, achievement, points: int, period: Period) -> Award:
    return Award(id=ident, label=ident.split(".")[1], sources=S, achievement=achievement, value=Points(points),
                 during=(period,), assessed=CountedUntil(until=period.end), levels=BOTH,
                 credit_event=CreditEvent.SENSED)


def _zone(ident: str, top=Unbounded.UNBOUNDED) -> Zone:
    return Zone(id=ident, label=ident.split(".")[1], sources=S, form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE,
                copies=Count(1), top=top, tape=Tape.INCLUDED, part_of=(FIELD,))


def _thing(ident: str, kind=ThingKind.FIXED_STRUCTURE, part_of=None) -> Thing:
    return Thing(id=ident, label=ident.split(".")[1], sources=S, kind=kind, belongs=Belonging.EACH_ALLIANCE,
                 copies=Count(1), part_of=(FIELD,) if part_of is None else part_of)


GAME = Game(id="game", label="match", sources=S, alliances=Count(2), robots_per_alliance=Count(2),
            teams_per_alliance=Count(2), match_end=Instant(60), momentary_under=Duration(3), continuous_over=Duration(10),
            year=2000)
OPENING = Period(id="period.opening", label="Opening", sources=S, kind=PeriodKind.PHASE, start=Instant(0),
                 end=Instant(10), control=Control.AUTONOMOUS)
MAIN = Period(id="period.main", label="Main", sources=S, kind=PeriodKind.PHASE, start=Instant(10), end=Instant(60),
              control=Control.DRIVER_OPERATED)
FIELD = Thing(id="thing.field", label="field", sources=S, kind=ThingKind.FIELD, belongs=Belonging.SHARED,
              copies=Count(1), part_of=())
ROBOT = Thing(id="thing.robot", label="robot", sources=S, kind=ThingKind.ROBOT, belongs=Belonging.EACH_ALLIANCE,
              copies=Count(2), part_of=())
BUMPERS = Thing(id="thing.bumpers", label="bumpers", sources=S, kind=ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, copies=Blank.NOT_APPLICABLE, part_of=(ROBOT,), roles=(PartRole.BUMPERS,))
GOAL, TARGET, LEDGE = _thing("thing.goal"), _thing("thing.target"), _thing("thing.ledge")
MOUTH = _thing("thing.goal-mouth", ThingKind.FEATURE, (GOAL,))
TARGET_MOUTH = _thing("thing.target-mouth", ThingKind.FEATURE, (TARGET,))
ORB = Piece(id="piece.orb", label="orb", sources=S, shape=Shape.BALL, firmness=Firmness.RIGID, belongs=Belonging.SHARED)
YARD, PAD, SWITCH = _zone("zone.yard"), _zone("zone.pad"), _zone("zone.switch")
LIFT = _zone("zone.lift", Length(5))

IN_YARD = _robot_state("ach.in-yard", InZone(robot=Tested.ACTOR, part=ROBOT, test=ZoneTest.PARTLY_IN, zones=(own(YARD),)))
ALL_IN_YARD = _robot_state("ach.all-in-yard",
                           InZone(robot=Tested.ACTOR, part=ROBOT, test=ZoneTest.ENTIRELY_IN, zones=(own(YARD),)))
ON_LEDGE = _robot_state("ach.on-ledge", Touches(robot=Tested.ACTOR, part=ROBOT, things=(own(LEDGE),), excludes=(),
                                                via=(), within=(), touching=True, support=Support.SOME))
ON_LIFT = _robot_state("ach.on-lift", InZone(robot=Tested.ACTOR, part=ROBOT, test=ZoneTest.ENTIRELY_IN, zones=(own(LIFT),)))
ON_PAD = _robot_state("ach.on-pad", InZone(robot=Tested.ACTOR, part=ROBOT, test=ZoneTest.PARTLY_IN, zones=(own(PAD),)))
ON_SWITCH = _robot_state("ach.on-switch",
                         InZone(robot=Tested.ACTOR, part=ROBOT, test=ZoneTest.PARTLY_IN, zones=(own(SWITCH),)))


def _count_of(state) -> Measured:
    return Measured(subject=state, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ALLIANCE,),
                    least=Count(1), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED)


def _alliance(ident: str, **test):
    return Achievement(id=ident, label=ident.split(".")[1], sources=S, actor=Actor.ALLIANCE,
                       test=Observed(nature=Nature.STATE, judged_by=Judge.FIELD_SYSTEM, **test))


def _event(ident: str, place, *conditions):
    return Achievement(id=ident, label=ident.split(".")[1], sources=S, actor=Actor.ALLIANCE,
                       test=Observed(nature=Nature.EVENT, judged_by=Judge.FIELD_SYSTEM, involves=(ORB, own(place)),
                                     conditions=tuple(conditions)))


BOOST = _alliance("ach.boost", begun_by=(_count_of(ON_PAD),))
LIT = _alliance("ach.lit", conditions=(_count_of(ON_SWITCH),))


def _size(ident: str, measure: Measure, seconds: int) -> Dimension:
    return Dimension(id=ident, label=ident.split(".")[1], sources=S, of=BOOST, measure=measure, reference=NA,
                     value=Band(nominal=Duration(seconds), least=Blank.NOT_STATED, most=Duration(seconds),
                                exactness=Exactness.EXACT))


BOOST_TIME, BOOST_GRACE = _size("dim.boost-time", Measure.DURATION, 5), _size("dim.boost-grace", Measure.GRACE, 2)
ORB_IN = _event("ach.orb-in-goal", GOAL)
BOOSTED = _event("ach.boosted-orb", GOAL, InState(robot=Tested.ACTOR, state=BOOST, holds=True))
LIT_SHOT = _event("ach.lit-shot", TARGET, InState(robot=Tested.ACTOR, state=LIT, holds=True))
MINOR = Penalty(id="pen.minor", label="minor", sources=S, points_to_opponent=Points(3),
                effect=PenaltyEffect.POINTS_TO_OPPONENT)
TALL = Limit(id="limit.height", label="at most 1.0 m in Main", sources=S, subject=ROBOT, measure=Measure.HEIGHT,
             basis=Basis.MEASURED, per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=Length(1), edges=Edges.ALLOWED,
             or_meets=(), reference=NA, excludes=(), when=(MAIN,), conditions=(), judged_by=Judge.OFFICIALS,
             allowance=(), consequences=(Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE, effects=(
                 Sanction(penalty=MINOR, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),)),))
AWARDS = (_checked("award.in-yard", IN_YARD, 2), _checked("award.all-in-yard", ALL_IN_YARD, 3),
          _checked("award.on-ledge", ON_LEDGE, 5), _checked("award.on-lift", ON_LIFT, 4),
          _sensed("award.orb-opening", ORB_IN, 1, OPENING), _sensed("award.orb-main", ORB_IN, 1, MAIN),
          _sensed("award.boosted", BOOSTED, 2, MAIN), _sensed("award.lit-shot", LIT_SHOT, 3, MAIN))
ROWS = [DOC, SRC, GAME, OPENING, MAIN, FIELD, ROBOT, BUMPERS, GOAL, TARGET, LEDGE, MOUTH, TARGET_MOUTH, ORB, YARD, PAD,
        SWITCH, LIFT, IN_YARD, ALL_IN_YARD, ON_LEDGE, ON_LIFT, ON_PAD, ON_SWITCH, BOOST, LIT, BOOST_TIME, BOOST_GRACE,
        ORB_IN, BOOSTED, LIT_SHOT, MINOR, TALL, *AWARDS]


def season(grace: bool = True) -> Season:
    """The invented season; without the boost's grace for the timed-state control."""
    return Season([r for r in ROWS if grace or r is not BOOST_GRACE])


def box(x0: float, x1: float, y0: float, y1: float) -> list:
    """A rectangle's outline, corners turning anticlockwise seen from above."""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


ZONES = {"zone.yard": (box(2.0, 4.0, -1.0, 1.0), [0.0, 10.0]), "zone.pad": (box(0.5, 1.5, 2.0, 3.0), [0.0, 10.0]),
         "zone.switch": (box(0.5, 1.5, -3.0, -2.0), [0.0, 10.0]), "zone.lift": (box(5.0, 6.0, -3.0, -2.0), [0.3, 5.0])}
"""Each blue zone's outline and heights; the red zone is the blue one turned half way round the field centre."""


def authored() -> dict:
    items = []
    for of, (plan, band) in ZONES.items():
        for alliance, sign in (("blue", 1), ("red", -1)):
            items.append({"of": of, "alliance": alliance, "copy": 1, "kind": "shape", "source": {"cited": ["src.book"]},
                          "pieces": [{"plan": [[sign * x, sign * y] for x, y in plan], "band": band}]})
    return {"schema": "game_model/field-authored@1", "identity": {"year": 2000, "manuals": [DOC.sha256]},
            "boundary": box(-8.0, 8.0, -4.0, 4.0), "items": items}


EXTRACTED = {"schema": "frc-design-kernel/field-geometry@1", "units": {"length": "m", "angle": "deg"}, "items": [],
             "skipped": {"parts": [], "items": []}}
_FOLDER: dict[str, Path] = {}


def written(grace: bool = True) -> Path:
    """The season as a snapshot file with its field folder beside it, written once per test run; its path."""
    key = "grace" if grace else "plain"
    if key not in _FOLDER:
        root = Path(tempfile.mkdtemp(prefix="referee-yard-"))
        snap = write_snapshot(season(grace), root / "yard" / "snapshot.json")
        (snap.parent / "field").mkdir()
        (snap.parent / "field" / "authored.json").write_text(json.dumps(authored()), encoding="utf-8")
        (snap.parent / "field" / "extracted.json").write_text(json.dumps(EXTRACTED), encoding="utf-8")
        _FOLDER[key] = snap
    return _FOLDER[key]


def geometry():
    """The invented field geometry, read by the season's own reader."""
    return read_geometry(written().parent / "field")


# ---- snapshots

ROBOTS = {"B1": ("BLUE", 1), "B2": ("BLUE", 2), "R1": ("RED", 1), "R2": ("RED", 2)}
HOME = {"B1": (-0.4, -3.6), "B2": (-0.4, 3.2), "R1": (-7.0, 1.0), "R2": (-7.0, -1.0)}
"""Where each robot's lower-left corner waits, away from every zone (metres)."""


def robot(name: str, x: float | None = None, y: float | None = None, band: list | None = (0.0, 0.8),
          touches: list = (), upright_height_m: float | None = 0.8) -> dict:
    """One robot's square footprint at (x, y), world height band, upright height and touches."""
    alliance, slot = ROBOTS[name]
    x0, y0 = HOME[name] if x is None else (x, y)
    part = {"plan": box(x0, x0 + 0.8, y0, y0 + 0.8)}
    if band is not None:
        part["band"] = list(band)
    if upright_height_m is not None:
        part["upright_height_m"] = upright_height_m
    return {"alliance": alliance, "slot": slot, "parts": {"ROBOT": part}, "touches": list(touches)}


def full(t: float, robots: dict | None = None, pieces: dict | None = None, events: list = ()) -> dict:
    """A full snapshot: every robot (at home unless given) and the given pieces."""
    out = {name: robot(name) for name in ROBOTS}
    out.update(robots or {})
    return {"t": t, "robots": out, "pieces": dict(pieces or {}), "events": list(events)}


def orb_event(at: float, mouth: str = "thing.goal-mouth blue 1", piece: str = "o1", by: str | None = None) -> dict:
    """An orb passing a mouth (a field event, asserted by the engine)."""
    return {"key": mouth, "piece": piece, "robot": by, "at": at}


def orb(x: float = 0.0, y: float = 0.0, holder: str | None = None) -> dict:
    return {"kind": "piece.orb", "at": [x, y, 0.1], "holder": holder}
