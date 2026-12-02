"""Checks that a season says what the answers need, in one form, under the manual's own names: the needed facts
(needed.py), terms used once per type, and one form for each fact the seasons wrote two ways."""

from collections import defaultdict

from .base import Named
from .field import EventKind, Piece, Thing, times_meet
from .answers import untermed
from .needed import (ANSWERS_TERM, FIELD_NEEDS, NEEDS, PIECE_NEEDS, NotStated, answering, lacking, not_stated,
                     piece_sizes, plays, read_whole, selects)
from .problem import Problem
from .rules import Limit
from .scoring import Award, InState, unwrap
from .season import Season
from .sizes import Dimension
from .vocab import Blank, Datum, Measure, Stage, ThingKind
from .vocab_select import PartRole

CHECKS = {
    "needed": "The season states every fact the answers need (`explain Need`): each part role and each measure of a "
              "role at its stage, or a NotStated row with its reason; every needed field entered (any value but "
              "Blank.NOT_ENTERED); the rows every manual states (a manual and its edition, the field's depth and width, "
              "each piece's size and total, where a robot starts: `explain Need`); a part role for each part a robot "
              "mass limit leaves out. A NotStated row names a "
              "needed selector that the season does not state. The starting configuration is Stage.MATCH_START: a "
              "Limit at INSPECTION does not state a starting size.",
    "term": "No two rows of one type share a term (the manual's name), compared without case or spacing; two awards "
            "of one term differ in their credit periods (`during`). No two kinds of event share a level word "
            "(EventKind.level), which names them.",
    "one-form": "Each fact the seasons wrote two ways has one form: the field's long size is a DEPTH (Measure.DEPTH), "
                "never a LENGTH; the robot's height is a HEIGHT, never a TOP_ABOVE from the flat floor; a starting "
                "size (a measure a MATCH_START need selects) held only in a state of the robot names "
                "Stage.MATCH_START, never INSPECTION with the starting configuration as a state; each part role is "
                "played by one Thing.",
}
"""The checks this module adds to `check` (validate.CHECKS holds them with the others)."""


@read_whole
def needed(s: Season) -> list[Problem]:
    """The needed facts the season neither states nor says are not stated, needed fields left not entered, parts
    left out of the robot's mass without a role, and NotStated rows that answer nothing or contradict a row."""
    out = []
    for n in NEEDS:
        if not answering(s, n) and not_stated(s, n) is None:
            what = n.role.name if isinstance(n.measure, Blank) else f"{n.measure.name} of {n.role.name} at {n.stage.name}"
            out.append(Problem("needed", "(season)", f"{n.what}: no row states it ({what}"
                               + (f", from {n.reference.name}" if isinstance(n.reference, PartRole) else "")
                               + "); write it, or a NotStated row with the reason the sources give none"))
    out += [Problem("needed", where, message) for where, message in lacking(s)]
    covered = {id(r) for row_type, name, which, _ in FIELD_NEEDS if name == "term" for r in s.of_type(row_type)
               if which(r, s)}
    named = untermed(s)
    unlevelled = [r.id for r in named if isinstance(r, EventKind)]
    if unlevelled:
        out.append(Problem("needed", "EventKind.level", f"{', '.join(unlevelled)}: a kind of event the answers name "
                           f"has no level word (EventKind.level, `explain EventLevel`); the answers name a kind of "
                           f"event by it"))
    more = [r.id for r in named if id(r) not in covered and not isinstance(r, EventKind)]
    if more:
        out.append(Problem("needed", "term", f"{len(more)} named by the answers but not entered ({ANSWERS_TERM}): "
                           + ", ".join(more[:8]) + (" ..." if len(more) > 8 else "")))
    for lim in s.of_type(Limit):
        if lim.measure is Measure.MASS and _holds_robot(lim.subject):
            bare = [x.id for x in map(unwrap, lim.excludes) if isinstance(x, Thing) and not x.roles
                    and x.kind is not ThingKind.ROBOT]
            out += [Problem("needed", lim.id, f"{x} is left out of the robot's mass but plays no part role "
                                              f"(Thing.roles, `explain PartRole`)") for x in bare]
    for row in s.of_type(NotStated):
        if isinstance(row.piece, Piece):
            if row.measure not in {m for m, _ in PIECE_NEEDS}:
                out.append(Problem("needed", row.id, "names a measure of a piece no needed fact has (`explain Need`)"))
            elif piece_sizes(s, row.piece, row.measure):
                out.append(Problem("needed", row.id, "the season states this fact; remove the NotStated row"))
            continue
        wanted = selects(row)
        if not wanted:
            out.append(Problem("needed", row.id, "names a selector no needed fact has (`explain Need`)"))
        elif any(answering(s, n) for n in wanted):
            out.append(Problem("needed", row.id, "the season states this fact; remove the NotStated row"))
    return out


def _holds_robot(subject: object) -> bool:
    """The robot, the robot less some parts, or a group with the robot among its members."""
    subject = unwrap(subject)
    return plays(subject, PartRole.ROBOT) or any(plays(m, PartRole.ROBOT) for m in getattr(subject, "members", ()))


def terms(s: Season) -> list[Problem]:
    """Two rows of one type with one term (an award's term with its credit periods)."""
    seen: dict[tuple, str] = {}
    out = []
    for row in s:
        if not isinstance(row, Named) or not isinstance(row.term, str):
            continue
        key = (type(row).__name__, " ".join(row.term.casefold().split()))
        if isinstance(row, Award):
            key += (tuple(sorted(p.id for p in row.during)),)
        if key in seen:
            out.append(Problem("term", row.id, f"{type(row).__name__} term {row.term!r} is also {seen[key]}'s; two "
                                               f"rows of one type never share the manual's name"))
        seen.setdefault(key, row.id)
    levels: dict[object, str] = {}
    for row in s.of_type(EventKind):
        if not isinstance(row.level, Blank) and levels.setdefault(row.level, row.id) != row.id:
            out.append(Problem("term", row.id, f"EventKind level {row.level.name} is also {levels[row.level]}'s; "
                                               f"two kinds of event never share a level, which names them"))
    return out


@read_whole
def one_form(s: Season) -> list[Problem]:
    """The second form of a fact the seasons wrote two ways."""
    out = []
    for d in s.of_type(Dimension):
        if d.measure is Measure.LENGTH and isinstance(d.of, Thing) and d.of.kind is ThingKind.FIELD:
            out.append(Problem("one-form", d.id, "the field's long size is a DEPTH (its long direction, x of the "
                                                 "field frame) and its other a WIDTH; LENGTH is for lines and edges"))
    for lim in s.of_type(Limit):
        if lim.measure is Measure.TOP_ABOVE and lim.reference is Datum.FLAT_FLOOR and plays(lim.subject, PartRole.ROBOT):
            out.append(Problem("one-form", lim.id, "the robot's height is a HEIGHT (as if resting on a flat floor), "
                                                   "not a TOP_ABOVE from the flat floor"))
    out += [Problem("one-form", lim.id, "a starting size is a Limit at Stage.MATCH_START (the starting configuration "
                                        "is a stage, not a state condition at INSPECTION)") for lim in _late_starts(s)]
    players: dict[PartRole, list[str]] = defaultdict(list)
    for t in s.of_type(Thing):
        for role in t.roles:
            players[role].append(t.id)
    out += [Problem("one-form", ids[1], f"{role.name} is played by {', '.join(ids)}; one Thing plays each role")
            for role, ids in players.items() if len(ids) > 1]
    return out


def _late_starts(s: Season) -> list[Limit]:
    """Limits a MATCH_START need would select but for their time: at INSPECTION, not MATCH_START, and held only in
    a state of the robot (InState), the starting configuration written as a state."""
    starts = [n for n in NEEDS if n.stage is Stage.MATCH_START and not isinstance(n.measure, Blank)]
    return [lim for lim in s.of_type(Limit) if Stage.INSPECTION in lim.when
            and not times_meet((Stage.MATCH_START,), lim.when)
            and any(isinstance(c, InState) for c in lim.conditions)
            and any(lim.measure is n.measure and plays(lim.subject, n.role, n.parts)
                    and (isinstance(n.reference, Blank) or plays(lim.reference, n.reference)) for n in starts)]
