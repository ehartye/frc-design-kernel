"""The referee's three-valued answers (V): True, False or undecided with the missing facts named, whether an
asserted fact was read, and whether that fact is an officials' call; how answers join ('and', 'or', 'not'); and
whose copies a reference names, seen from one alliance."""

from dataclasses import dataclass
from typing import NamedTuple

from .vocab import Alliance, Belonging, Blank, Side

NA = Blank.NOT_APPLICABLE


class V(NamedTuple):
    """One test's answer: holds (True, False, or None when undecided), whether an asserted fact was read, the facts
    that were missing, and whether it rests on an officials' call (an asserted state officials judge)."""
    holds: bool | None
    asserted: bool = False
    missing: tuple = ()
    call: bool = False


TRUE, FALSE = V(True), V(False)


def unknown(why: str) -> V:
    return V(None, False, (why,))


def _missing(vs: list) -> tuple:
    return tuple(dict.fromkeys(m for v in vs for m in v.missing))


def all_of(vs: list) -> V:
    """'And': False when any is False, else undecided when any is, else True (one pass over the answers)."""
    if len(vs) == 1:
        v = vs[0]
        return v if v[0] is not False or v[1] or v[3] else FALSE
    false = none = false_said = false_call = said = called = False
    for holds, asserted, _, call in vs:
        if holds is False:
            false, false_said, false_call = True, false_said or asserted, false_call or call
        elif holds is None:
            none = True
        said, called = said or asserted, called or call
    if false:
        return V(False, false_said, (), false_call) if false_said or false_call else FALSE
    if none:
        return V(None, said, _missing(vs), called)
    return V(True, said, (), called) if said or called else TRUE


def any_of(vs: list) -> V:
    """'Or': True when any is True (asserted, or a call, only when every true case is), else undecided when any is,
    else False (one pass over the answers)."""
    if len(vs) == 1:
        v = vs[0]
        return v if v[0] is not True or v[1] or v[3] else TRUE
    true = none = said = called = False
    true_said = true_call = True
    for holds, asserted, _, call in vs:
        if holds is True:
            true, true_said, true_call = True, true_said and asserted, true_call and call
        elif holds is None:
            none = True
        said, called = said or asserted, called or call
    if true:
        return V(True, true_said, (), true_call) if true_said or true_call else TRUE
    if none:
        return V(None, said, _missing(vs), called)
    return V(False, said, (), called) if said or called else FALSE


def negate(v: V) -> V:
    return v if v.holds is None else V(not v.holds, v.asserted, v.missing, v.call)


def other(a: object) -> object:
    return Alliance.BLUE if a is Alliance.RED else Alliance.RED if a is Alliance.BLUE else NA


def allowed(side: Side | None, a: object, belongs: object) -> set:
    """The alliances whose copies a reference names, seen from alliance a (a bare row: the shared copy, or a's)."""
    if side is None:
        return {NA} if belongs in (Belonging.SHARED, None) else {a}
    return {Side.OWN: {a}, Side.OPPONENT: {other(a)}}.get(side, {Alliance.RED, Alliance.BLUE, NA})


@dataclass(slots=True)
class Who:
    """Who or what a condition is tested on: a robot, an alliance, a piece or a field thing; its alliance (from whose
    side its copies are read); 'that robot' for a piece state; the others assumed in a state being defined; the state
    being worked out for it."""
    kind: str
    name: str
    alliance: object
    robot: str | None = None
    this: frozenset | None = None
    state: str = ""
    copy: object = None
