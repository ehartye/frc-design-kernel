"""The checks on a state's own definition (Observed.begun_by, conditions, ended_by), run when an Achievement is
written. They live here, beside the rows they check (scoring.py), and are added to scoring.STATE_RULES."""

from .field import Thing, ThisState, Zone, kinds_of
from .custody import InPersonCustody
from .scoring import (STATE_RULES, Achievement, Copy, InState, InZone, Measured, Observed, Touches, acts_on,
                      has_owner, leaves, unwrap)
from .base import Record
from .typecheck import FIELD_RULES, FieldError, flat, hints
from .vocab import Actor, Blank, Groups, Nature, Side, Tested, ThingKind

def _whose_copy(obj: object) -> None:
    """In a field that accepts Copy, a row with a copy per owner must come wrapped in one (FIELD_RULES;
    every row type, not only states)."""
    bare_ok = getattr(type(obj), "BARE", {})
    for name, t in hints(type(obj)).items():
        if Copy not in flat(t):
            continue
        value = getattr(obj, name)
        kinds = tuple(k for k in flat(t) if isinstance(k, type) and issubclass(k, Record))
        ident = getattr(obj, "id", None)
        where = f"{type(obj).__name__} {ident!r}" if ident else type(obj).__name__
        for item in value if isinstance(value, tuple) else (value,):
            if isinstance(item, Copy) and not isinstance(item.of, kinds):
                raise FieldError(f"{where}, field {name}: a Copy here names a {' or '.join(k.__name__ for k in kinds)}, "
                                 f"not a {type(item.of).__name__} ({item.of.id!r})")
            if isinstance(item, Record) and has_owner(item) and not (name in bare_ok and bare_ok[name](item)):
                raise FieldError(f"{where}, field {name}: {item.id!r} exists once per owner, so say whose: "
                                 f"Copy(of=..., side=Side.OWN, OPPONENT or ANY), seen from the one the row is about "
                                 f"(`explain Copy`)")


FIELD_RULES.append(_whose_copy)


MOVERS = (Actor.ROBOT, Actor.PERSON, Actor.PIECE, Actor.PART)
"""Whose states have a place and contact of their own."""


def this_states(conditions: tuple) -> list:
    """Every ThisState named in these conditions (Touches lists, and InState)."""
    return [x for c in leaves(conditions) for x in (c.things + c.excludes + c.via if isinstance(c, Touches) else
            (c.state,) if isinstance(c, InState) else ()) if isinstance(x, ThisState)]


def bare_robot(where: str, conditions: tuple) -> None:
    """A robot or person named bare in a Touches is 'that robot (or person) itself', which only a piece state's
    or a part state's conditions may say."""
    bare = sorted({x.id for c in leaves(conditions) if isinstance(c, Touches) for x in c.things + c.excludes + c.via
                   if isinstance(x, Thing) and x.kind in (ThingKind.ROBOT, ThingKind.PERSON) and has_owner(x)})
    if bare:
        raise FieldError(f"{where}: {bare} named bare in a Touches; say whose: Copy(it, Side.OWN, OPPONENT or ANY). "
                         f"The robot or person bare ('that robot itself') is only for a piece state's conditions, "
                         f"and a part state's (the robot it is part of: 'detached from its own robot')")


def field_of(test: Observed, c: object) -> str:
    """The name of the Observed field that holds condition `c`."""
    if any(x is c for p in test.pauses for x in p.on_any + p.resumed_by):
        return "pauses"
    return next(n for n in ("begun_by", "conditions", "ended_by") if any(x is c for x in leaves(getattr(test, n))))


def check_pauses(ach: Achievement, test: Observed) -> None:
    """A Pause belongs to a state begun by one condition that then runs; who must move to resume it is the one in
    it or, in a state between two robots, the other robot."""
    where = f"Achievement {ach.id!r}, field pauses"
    for p in test.pauses:
        if p.mover is Tested.OTHER_ROBOT and not acts_on(ach, Side.ANY):
            raise FieldError(f"{where}: mover OTHER_ROBOT is for a state between two robots (its involves names "
                             f"Copy(robot, side))")
        if p.mover not in (Tested.ACTOR, Tested.OTHER_ROBOT, Blank.NOT_APPLICABLE):
            raise FieldError(f"{where}: mover is Tested.ACTOR, Tested.OTHER_ROBOT or Blank.NOT_APPLICABLE")


def check_groups(ach: Achievement, test: Observed) -> None:
    """A count in groups (Measured.groups SETS or RUNS) defines how many times a state holds: one such COUNT,
    in the conditions of a robot's, alliance's or element's state."""
    grouped = [c for c in test.defining if isinstance(c, Measured) and c.groups is not Groups.WHOLE]
    if not grouped:
        return
    where = f"Achievement {ach.id!r}, field conditions"
    if len(grouped) > 1 or not any(c is grouped[0] for c in test.conditions):
        raise FieldError(f"{where}: one Measured with groups SETS or RUNS, in `conditions`: it says how many "
                         f"times the state holds (`explain Groups`)")
    if test.ever_in or test.begun_by:
        raise FieldError(f"{where}: a state counted in groups holds while its groups do; no ever_in or begun_by")


def check_conditions(ach: Achievement, test: Observed) -> None:
    """Its own or its alliance's states are conditions, tested on itself; never alliance states in involves."""
    check_pauses(ach, test)
    check_groups(ach, test)
    if ach.actor not in (Actor.PIECE, Actor.PART):
        for name in ("begun_by", "conditions", "ended_by"):
            bare_robot(f"Achievement {ach.id!r}, field {name}", getattr(test, name))
        bare_robot(f"Achievement {ach.id!r}, field pauses", tuple(x for p in test.pauses
                                                                 for x in p.on_any + p.resumed_by))
    if any(x is Tested.OTHER_ROBOT for c in test.defining if isinstance(c, Touches) for x in c.things) \
            and not acts_on(ach, Side.ANY):
        raise FieldError(f"Achievement {ach.id!r}, field conditions: Tested.OTHER_ROBOT is touched only in a state "
                         f"between two robots (its involves names Copy(robot, side)); elsewhere touch a Copy")
    if ach.actor in (Actor.ROBOT, Actor.ALLIANCE):
        states = [x.of.id for x in test.involves
                  if isinstance(x, Copy) and isinstance(x.of, Achievement) and x.of.actor is Actor.ALLIANCE]
        if states:
            raise FieldError(f"Achievement {ach.id!r}, field involves: {states} are alliance states; one that must "
                             f"hold, or not, is InState(robot=Tested.ACTOR, state=..., holds=...) in conditions")
    if ach.actor in MOVERS:
        zones = [unwrap(x).id for x in test.involves if isinstance(unwrap(x), Zone)]
        if zones:
            raise FieldError(f"Achievement {ach.id!r}, field involves: {zones} are places; where a robot, "
                             f"person, part or piece is (or is not) is a condition: Observed.conditions = (InZone("
                             f"robot=Tested.ACTOR, part=..., test=ZoneTest..., zones=...),); where it STARTED is "
                             f"that InZone with Observed.decided_at the moment (0: the match start)")
    if this_states(test.defining) and ach.actor not in MOVERS:
        raise FieldError(f"Achievement {ach.id!r}: ThisState is for a robot's, person's, part's or piece's state")
    kinds = kinds_of(ach)
    _check_places(ach, test, kinds)
    for c in test.defining:
        if isinstance(c, InPersonCustody):
            if ach.actor is not Actor.PIECE or test.nature is not Nature.STATE:
                raise FieldError(f"Achievement {ach.id!r}: person custody needs an observed piece state")
            continue
        where = f"Achievement {ach.id!r}, field {field_of(test, c)}"
        if isinstance(c, Measured):
            continue
        if c.robot is not Tested.ACTOR and not (c.robot is Tested.OTHER_ROBOT and acts_on(ach, Side.ANY)):
            raise FieldError(f"{where}: tested on Tested.ACTOR, the one in it; in a state between two robots "
                             f"(its involves names Copy(robot, side)) also OTHER_ROBOT, the one it acts on. A "
                             f"robot it touches: that robot's own state in Touches.things (`patterns contacted by`)")
        if not isinstance(c, InState):
            if ach.actor not in MOVERS:
                raise FieldError(f"{where}: only a robot's, person's, part's or piece's state has a place or "
                                 f"contact of its own (InZone, Touches)")
            continue
        check_instate(ach, c, kinds, where)
    touched = {unwrap(x).id for c in test.defining if isinstance(c, Touches) for x in c.things
               if not isinstance(x, (ThisState, Tested))}
    both = sorted({c.row.id for c in test.defining if isinstance(c, InState) and c.row is not None
                   and c.row.actor is Actor.ELEMENT and touched & {unwrap(x).id for x in c.row.test.involves}})
    if both:
        raise FieldError(f"Achievement {ach.id!r}, field conditions: {both} are states of an element it touches; "
                         f"name the state in Touches.things instead ('on its perch that is level': "
                         f"Copy(perch level, OWN)), and keep InState for elements it does not touch")


def _check_places(ach: Achievement, test: Observed, kinds: set[str]) -> None:
    """Place and contact are tested on the right part, and a row named in a condition is not in involves too."""
    parts = {x.id for x in test.involves if isinstance(x, Thing)}
    for c in test.defining:
        if not isinstance(c, (InZone, Touches)) or ach.actor not in MOVERS:
            continue
        ok = {Actor.PIECE: lambda p: p.id in kinds, Actor.PART: lambda p: p.id in parts}.get(
            ach.actor, lambda p: isinstance(p, Thing))
        if not ok(c.part):
            raise FieldError(f"Achievement {ach.id!r}, field conditions: a piece state's place and contact are "
                             f"tested on a kind it names in involves (part=that kind), a part state's on the "
                             f"part it names there; a robot's or person's on a Thing (the robot, a part, a role)")
    named = {unwrap(x).id for c in test.defining for x in (*getattr(c, "zones", ()), *getattr(c, "things", ()))
             if not isinstance(x, (ThisState, Tested))}
    own_kinds = kinds if ach.actor is Actor.PIECE else set()  # a crate resting on another crate names its kind
    twice = sorted(named & {unwrap(x).id for x in test.involves} - own_kinds)
    if twice:
        raise FieldError(f"Achievement {ach.id!r}, field involves: {twice} are named in its conditions; involves "
                         f"lists only what no condition holds (a robot touched: `patterns contacted by`; in a "
                         f"state between two robots, the one it acts on is Touches.things=(Tested.OTHER_ROBOT,))")


def check_instate(ach: Achievement, c: InState, kinds: set[str], where: str) -> None:
    """A piece state needs other states of the same piece only; no other row names a piece state in InState;
    ThisState in InState is for a robot state that acts on robots of that side."""
    if isinstance(c.state, ThisState):
        if not acts_on(ach, c.state.side):
            raise FieldError(f"{where}: InState of ThisState means others in this state act on the one in it, "
                             f"so this must be a robot state whose involves names Copy(robot, "
                             f"{c.state.side.name}) ('pinning an opponent')")
        return
    if ach.actor is Actor.PIECE:
        if c.row.actor is not Actor.PIECE or not kinds & kinds_of(c.row):
            raise FieldError(f"{where}: a piece state's InState names another state of the same piece (a piece "
                             f"state about one of its kinds: 'not already scored on another level'); a robot's or "
                             f"alliance's state is named where the piece state is used")
        return
    if c.row.actor is Actor.PIECE:
        raise FieldError(f"{where}: {c.row.id!r} is a piece state; pieces in a state are named in "
                         f"Touches.things, Observed.involves or a Measured COUNT")
    if ach.actor is Actor.ALLIANCE and c.row.actor not in (Actor.ALLIANCE, Actor.ELEMENT):
        raise FieldError(f"{where}: an alliance achievement depends on alliance or element states only, not "
                         f"{c.row.id!r}; how many robots are in a state is a Measured COUNT of it per EACH_ALLIANCE")


STATE_RULES.append(check_conditions)
