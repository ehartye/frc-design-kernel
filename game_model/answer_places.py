"""What an achievement is about, for the scoring answers: the places and pieces its conditions name, each with whose
copy it is as seen from the one that scores. A copy of a state lends its side to the bare element inside it, an
opponent's state is seen from the opponent, a count per alliance is the alliance's own, and a state that must not hold
or a thing that must not be touched names nothing."""

from .answer_values import ordered, ref
from .field import FIELD_SIDE, Piece, Thing, Zone
from .scoring import Achievement, AnyOf, Copy, InState, InZone, Measured, Observed, PiecePassage, Touches, unwrap
from .vocab import Actor, Belonging, Nature, Per, Side, Tested, ThingKind

FLIP = {Side.OWN: Side.OPPONENT, Side.OPPONENT: Side.OWN}


def seen_from(side: Side | None, outer: Side | None) -> Side | None:
    """A side written inside a state, as seen by whoever reaches that state through a copy with side `outer`: the
    same for its own (or a bare) state, OWN and OPPONENT swapped for an opponent's, either for any alliance's."""
    if side is None or outer in (None, Side.OWN) or side is Side.SAME_COPY:
        return side
    return FLIP.get(side, side) if outer is Side.OPPONENT else Side.ANY


def _split(x: object) -> tuple[object, Side | None]:
    return (x.of, x.side) if isinstance(x, Copy) else (x, None)


def _shared(row: object) -> bool:
    return getattr(row, "belongs", None) is Belonging.SHARED


def named_in(a: Achievement, seen: frozenset = frozenset(), outer: Side | None = None) -> list[tuple]:
    """(row, side) for what an observed achievement is about: what it involves, the zones it must be in or out of,
    what it touches and where, what it counts and where the count is taken; and the same of the states it names that
    way (an element's setting, a piece in a slot, a state it is built on), each side seen from the one that scores.
    Not followed: a state that must not hold, an event's InState (a condition on who scores, not a place). Left out:
    what its own conditions say it must touch none of, even when a state it is built on names it; and the places of
    a piece state an element's state pairs with that element (the element is the place, the state gives pieces)."""
    if not isinstance(a.test, Observed) or a.id in seen:
        return []
    seen, out, banned = seen | {a.id}, [], set()
    element = a.actor is Actor.ELEMENT
    for x in a.test.involves:  # a bare element in its own state is the copy the state was reached through
        row, side = _split(x)
        out.append((row, outer, True) if side is None and element else (row, side, False))
    if isinstance(a.test.passage, PiecePassage):
        out.extend((*_split(place), False) for place in (a.test.passage.entry, a.test.passage.detector))
    paired = {id(unwrap(x)) for x in a.test.involves} if element else set()
    stack = list(a.test.conditions) + list(a.test.begun_by)
    while stack:
        c = stack.pop()
        if isinstance(c, AnyOf):
            stack.extend(c.cases)
        elif isinstance(c, InState) and a.test.nature is Nature.STATE and c.robot is Tested.ACTOR and c.holds:
            out.append((*_split(c.state), False))
        elif isinstance(c, InZone):
            out.extend((*_split(z), False) for z in c.zones)
        elif isinstance(c, Touches) and c.touching:
            out.extend((*_split(x), False) for x in (*c.things, *c.within)
                       if isinstance(unwrap(x), (Thing, Zone, Piece, Achievement)))
        elif isinstance(c, Touches):
            banned |= {unwrap(x).id for x in c.things if hasattr(unwrap(x), "id")}
        elif isinstance(c, Measured):
            mine = Side.OWN if Per.EACH_ALLIANCE in c.per else None
            out.append((c.subject, mine, False))
            out.extend((p, outer, True) if element and p in a.test.involves else  # per the element itself
                       (p, mine if getattr(p, "belongs", None) is Belonging.EACH_ALLIANCE else None, False)
                       for p in c.per if isinstance(p, (Thing, Zone)))
    found = []
    for row, side, done in out:
        side = side if done else seen_from(side, outer)
        if isinstance(row, Achievement):
            inner = named_in(row, seen, side if side is not None else outer)
            if id(row) in paired and row.actor is Actor.PIECE:  # 'this shelf holding a crate': the shelf is the place
                inner = [(r, s) for r, s in inner if not target(r)]
            found.extend(inner)
        else:
            found.append((row, None if _shared(row) else side))
    return [(r, s) for r, s in found if getattr(r, "id", None) not in banned]


def place(row: object, side: Side | None) -> dict:
    """A place or piece as the answers name it, with whose copy it is when it has one."""
    return {**ref(row), "side": side.name} if side is not None else ref(row)


def pieces_of(row: object, side: Side | None = None, seen: frozenset = frozenset()) -> list:
    """The kinds of piece a row names (a piece, a group's members, a piece state's pieces and its states'), each
    with the side it was named with, seen through the copies that lead to it: (piece, side) pairs."""
    inner, own = _split(row)
    side = seen_from(own, side) if own is not None else side
    if isinstance(inner, Piece):
        return [(inner, side)]
    if isinstance(inner, Thing) and inner.kind is ThingKind.GROUPING:
        return [p for m in inner.members for p in pieces_of(m, side, seen)]
    if isinstance(inner, Achievement) and isinstance(inner.test, Observed) and inner.id not in seen:
        return [p for x in inner.test.involves for p in pieces_of(x, side, seen | {inner.id})]
    return []


def _pieces_only(row: object) -> bool:
    """A kind of piece, or a group of kinds of piece only."""
    return isinstance(row, Piece) or (isinstance(row, Thing) and row.kind is ThingKind.GROUPING
                                      and all(_pieces_only(m) for m in row.members))


def field_side(row: object) -> bool:
    """A zone, a field thing, or a group of them, which may also list kinds of piece (the manual's venue: 'the
    field, the scoring pieces, ...'); a group of pieces only is a group of pieces, not a field thing."""
    row = unwrap(row)
    if isinstance(row, Zone):
        return True
    if not isinstance(row, Thing):
        return False
    if row.kind is not ThingKind.GROUPING:
        return row.kind in FIELD_SIDE
    return (all(field_side(m) or _pieces_only(m) for m in row.members)
            and any(field_side(m) for m in row.members))


def target(row: object) -> bool:
    """A place an award can be about: a field-side thing or zone, or an opening or other FEATURE of one."""
    row = unwrap(row)
    return field_side(row) or (isinstance(row, Thing) and row.kind is ThingKind.FEATURE
                               and any(field_side(w) for w in row.part_of))


def once(pairs) -> list:
    """Each row once, by its identity (and side), never by its answer: two rows the answers write alike (members of
    an unordered group) stay two entries, and one row reached twice is one. Pairs are (key, entry)."""
    return ordered({key: entry for key, entry in pairs}.values())


def targets(a: Achievement) -> list:
    """The field things, zones and their openings an achievement is about, with whose copy."""
    return once(((id(r), s), place(r, s)) for r, s in named_in(a) if target(r))


def award_pieces(a: Achievement) -> list:
    """The kinds of piece an achievement is about, with the side they are named with."""
    return once(((id(p), ps), place(p, ps)) for r, s in named_in(a) for p, ps in pieces_of(r, s))
