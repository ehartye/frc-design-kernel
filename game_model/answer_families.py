"""The answers families that read the robot's envelope, scoring, pieces and the field. Each selects rows by part role,
measure, stage, row type and kind, never by a row's id or label (answers.py assembles the document)."""

from .answer_geometry import geometry_answer
from .answer_places import award_pieces, field_side, once, targets
from .comply import all_tiers
from .answer_values import band, canon, named, ordered, plain, ref, term, times, trace, value
from .field import Piece, Thing, Zone
from .needed import PIECE_NEEDS, NEEDS, answering, not_stated, piece_not_stated, piece_sizes, places_robot, plays
from .pieces import Route, Supply
from .quantities import Quantity
from .rules import Limit, Requirement, Sanction
from .scoring import Achievement, Award, CountAtLeast, InState, Observed, PiecePassage, PointsAtLeast, WeightedCount, unwrap
from .season import Season
from .sizes import Dimension
from .stores import Store
from .vocab import Actor, Blank, Measure, Must, Result, ThingKind
from .vocab_select import PartRole

MISSING = ("no row states it and no NotStated row says the sources give none; `check` reports it")


def limit_entry(x: Limit, s: Season) -> dict:
    """One Limit: its subject, both bounds (Unbounded explicit), how it is measured, when, where it holds and what
    it leaves out; the penalties breaking it can cost, by term: its own tiers' and those of each CostOnRules that
    lists it or every rule (`comply.all_tiers`, as `cost` reads them; those rows join its trace); and the bounds of
    the stricter Limits it only escalates (`stricter`), so a further threshold is told apart from the rule itself."""
    tiers = all_tiers(s, x)
    others = [s.get(r) for r in sorted({r for r, _ in tiers} - {x.id})]  # by id: the order rows were written never shows
    return {"subject": ref(x.subject), "measure": x.measure.name, "basis": x.basis.name, "per": value(x.per),
            "least": value(x.least), "most": value(x.most), "edges": x.edges.name,
            "or_meets": ordered(plain(b)["bound"] for b in x.or_meets),
            "reference": value(x.reference), "tolerance": value(x.tolerance), "excludes": value(x.excludes),
            "when": times(x.when), "events": value(x.events), "conditions": value(x.conditions),
            "penalties": once((id(e.penalty), ref(e.penalty)) for _, tier in tiers for e in tier.effects
                              if isinstance(e, Sanction)),
            "escalates": ordered({"least": value(o.least), "most": value(o.most)} for o in stricter(s, x)),
            "trace": trace(x, *others)}


def _bounds(x: Limit) -> tuple:
    low = x.least.si if isinstance(x.least, Quantity) else None
    high = x.most.si if isinstance(x.most, Quantity) else None
    return low, high


def stricter(s: Season, x: Limit) -> list[Limit]:
    """The Limits a further threshold lies beyond: on the same subject, measure, holders, times, conditions,
    exclusions and kinds of event, with bounds strictly inside its own (each applies on its own, so breaking this
    one breaks those first; DESIGN.md 'thresholds stack')."""
    low, high = _bounds(x)
    same = (x.subject, x.measure, x.basis, x.per, frozenset(x.when), x.conditions, x.excludes, x.events)
    out = []
    for o in s.of_type(Limit):
        if o is x or (o.subject, o.measure, o.basis, o.per, frozenset(o.when), o.conditions, o.excludes,
                      o.events) != same:
            continue
        olow, ohigh = _bounds(o)
        inside = (low is None or (olow is not None and olow >= low)) and (
            high is None or (ohigh is not None and ohigh <= high))
        if inside and (olow, ohigh) != (low, high):
            out.append(o)
    return out


def _need(s: Season, n) -> dict:
    head = {"what": n.what, "role": n.role.name, "measure": value(n.measure), "stage": value(n.stage),
            "reference": value(n.reference), "parts": n.parts}
    rows = answering(s, n)
    if rows:
        if isinstance(n.measure, Blank):
            return {**head, "played_by": ordered(ref(t) for t in rows), "trace": trace(*rows)}
        return {**head, "limits": ordered(limit_entry(x, s) for x in rows)}
    said = not_stated(s, n)
    if said is not None:
        return {**head, "not_stated": said.reason, "trace": trace(said)}
    return {**head, "missing": MISSING}


def _piece_count(s: Season, x: Limit) -> bool:
    """A count of pieces (a kind, a group of kinds, or a piece state), whoever's count it bounds (`per`): a robot's,
    a person's ('a human player holds up to 2') or an alliance's ('at most 4 stored in its area')."""
    subject = unwrap(x.subject)
    piece = isinstance(subject, Piece) or (isinstance(subject, Achievement) and subject.actor is Actor.PIECE) or (
        isinstance(subject, Thing) and subject.kind is ThingKind.GROUPING
        and all(isinstance(m, Piece) for m in subject.members))
    return x.measure is Measure.COUNT and piece


def pieces_of(row: object, seen: frozenset = frozenset()) -> list:
    """The kinds of piece a row names: a piece, a group's members, a piece state's pieces (and its states')."""
    row = unwrap(row)
    if isinstance(row, Piece):
        return [row]
    if isinstance(row, Thing) and row.kind is ThingKind.GROUPING:
        return [p for m in row.members for p in pieces_of(m, seen)]
    if isinstance(row, Achievement) and isinstance(row.test, Observed) and row.id not in seen:
        return [p for x in row.test.involves for p in pieces_of(x, seen | {row.id})]
    return []


def _pieces(*rows: object) -> list:
    """The kinds of piece these rows name, each once (`once`)."""
    return once((id(p), ref(p)) for row in rows for p in pieces_of(row))


def robot_side(row: object) -> bool:
    """The robot, a part of it, or a group with the robot or a part of it among its members (what is brought to
    inspection)."""
    row = unwrap(row)
    return isinstance(row, Thing) and (row.kind in (ThingKind.ROBOT, ThingKind.ROBOT_PART) or (
        row.kind is ThingKind.GROUPING and any(robot_side(m) for m in row.members)))


def limits(s: Season) -> dict:
    """The robot's envelope by part role: each needed selector with its Limits, its NotStated reason, or 'missing';
    every mass limit on the robot or its parts with what it leaves out; every limit on how many pieces a robot, a
    person or an alliance may hold or keep, each with whose count it bounds (`per`)."""
    role_needs = [n for n in NEEDS if isinstance(n.measure, Blank)]
    measured = [n for n in NEEDS if not isinstance(n.measure, Blank)]
    mass = [x for x in s.of_type(Limit) if x.measure is Measure.MASS and robot_side(x.subject)]
    counts = [x for x in s.of_type(Limit) if _piece_count(s, x)]
    return {"roles": [_need(s, n) for n in role_needs], "envelope": [_need(s, n) for n in measured],
            "mass": ordered(limit_entry(x, s) for x in mass),
            "piece_counts": ordered({**limit_entry(x, s), "pieces": _pieces(x.subject)} for x in counts)}


def _kind(a: Achievement) -> str:
    t = a.test
    if isinstance(t, Observed):
        return t.nature.name
    if isinstance(t, Result):
        return "RESULT"
    return "COUNT_THRESHOLD" if isinstance(t, CountAtLeast) else "POINTS_THRESHOLD"


def _threshold(a: Achievement) -> dict | None:
    t = a.test
    if not isinstance(t, (CountAtLeast, PointsAtLeast)):
        return None
    out = {"at_least": value(t.at_least), "instead": ordered(
        {"at_least": value(o.at_least), "if_reached": value(o.if_reached), "events": value(o.events)}
        for o in t.instead)}
    if isinstance(t, CountAtLeast):
        out.update(counts=_counted(t.counts), whose=t.whose.name, each=t.each)
        if t.repeats:
            out["repeats"] = True
    else:
        out.update(sums=_counted(t.sums))
    return out


def _counted(rows: tuple) -> list:
    """What a threshold counts or sums, each once; a counted threshold with its own threshold ('3 full shelves',
    each full at 4)."""
    entries = []
    for x in rows:
        raw = unwrap(x.item if isinstance(x, WeightedCount) else x)
        entry = value(x)
        if isinstance(raw, Achievement) and _threshold(raw):
            entry = {**entry, "threshold": _threshold(raw)}
        entries.append(entry)
    return once((canon(e), e) for e in entries)  # by content: an award paid in two periods is two rows, one count


def _states(a: Achievement) -> list:
    """The states an achievement's definition needs (its InState conditions), each by the state's term with whether
    it must hold: what tells apart awards of one kind of play ('only for the alliance that led', 'during a surge')."""
    conditions = a.test.conditions if isinstance(a.test, Observed) else ()
    return ordered(value(c) for c in conditions if isinstance(c, InState))


def _passage(a: Achievement) -> dict | None:
    route = a.test.passage if isinstance(a.test, Observed) else None
    if not isinstance(route, PiecePassage):
        return None
    stages = {}
    for stage, place in (("entry", route.entry), ("detector", route.detector), ("within", route.within)):
        row = unwrap(place)
        kind = row.kind if isinstance(row, Thing) else row.form
        stages[stage] = {**ref(place), "kind": kind.name, "trace": trace(row)}
    return stages


def scoring(s: Season) -> dict:
    """What planning and display need of each award: its term, its achievement (term, who, what kind, the states
    it needs), pieces,
    target things, credit periods, value, match levels and thresholds by event. How officials time or cap it is
    `score`'s and the referee's, not answered here."""
    out = []
    for aw in s.of_type(Award):
        a = aw.achievement
        out.append({"term": term(aw), "achievement": {"term": term(a), "actor": a.actor.name, "kind": _kind(a),
                                                          "states": _states(a)},
                    "pieces": award_pieces(a), "targets": targets(a), "passage": _passage(a), "periods": times(aw.during),
                    "value": value(aw.value), "each_beyond": value(aw.each_beyond), "levels": value(aw.levels),
                    "credit_event": value(aw.credit_event) if aw.during else None, "threshold": _threshold(a),
                    "result": a.test.name if isinstance(a.test, Result) else None, "trace": trace(aw, a)})
    return {"awards": ordered(out)}


def size(d: Dimension) -> dict:
    """One stated size: what it is of, its measure, its band and what it is measured from."""
    return {"of": ref(d.of), "measure": d.measure.name, "value": band(d.value), "reference": value(d.reference),
            "trace": trace(d)}


def sizes_of(s: Season, rows: set[int]) -> list:
    """Dimensions of these rows, of a FEATURE that is part of one of them, or of a state of one of them as a field
    element (Actor.ELEMENT, the element in involves: 'the top of a perch set high is 1 m above the carpet')."""
    def about(d: Dimension) -> bool:
        of = unwrap(d.of)
        return id(of) in rows or (isinstance(of, Thing) and of.kind is ThingKind.FEATURE
                                  and any(id(w) in rows for w in of.part_of)) or (
            isinstance(of, Achievement) and of.actor is Actor.ELEMENT and isinstance(of.test, Observed)
            and any(id(unwrap(x)) in rows for x in of.test.involves))
    return ordered(size(d) for d in s.of_type(Dimension) if about(d))


def _supply_key(x: Supply) -> dict:
    return {"pieces": _pieces(x.piece), "at": ref(x.at), "whose": x.whose.name}


def forbidden(s: Season, r: Route) -> bool:
    """A way the rules forbid: a MUST_NOT Requirement names it ('may not hand pieces to an opponent robot')."""
    return any(q.must is Must.MUST_NOT and any(unwrap(x) is r for x in q.involves) for q in s.of_type(Requirement))


def _groups_of(s: Season, p: Piece) -> set[int]:
    """The groups a kind of piece is a member of: a size of a group is each member's (`explain Dimension.of`)."""
    return {id(g) for g in s.of_type(Thing) if g.kind is ThingKind.GROUPING and p in g.members}


def piece_measure(s: Season, p: Piece, measure: Measure) -> object:
    """A needed measure of a kind of piece (PIECE_NEEDS): its sizes of that measure (of the piece or a group it is
    in), the NotStated reason, or 'missing' (`check` reports it); never a missing key."""
    rows = piece_sizes(s, p, measure)
    if rows:
        return ordered(size(d) for d in rows)
    said = piece_not_stated(s, p, measure)
    return {"not_stated": said.reason, "trace": trace(said)} if said else {"missing": MISSING}


def supply(s: Season) -> dict:
    """Pieces with shape, firmness, sizes and each needed measure (its mass); where they start (totals, shares, preloads); the routes the rules let
    them take (not one a rule forbids); stores; and the stated capacities (HOLDS) of things."""
    pieces = ordered({**named(p), "shape": p.shape.name, "firmness": p.firmness.name, "belongs": p.belongs.name,
                      "sizes": sizes_of(s, {id(p)} | _groups_of(s, p)),
                      **{m.name.lower(): piece_measure(s, p, m) for m, _ in PIECE_NEEDS}, "trace": trace(p)}
                     for p in s.of_type(Piece))
    supplies = ordered({**_supply_key(x), "least": value(x.least), "most": value(x.most), "chosen": x.chosen.name,
                        "total": not x.share_of, "preload": plays(unwrap(x.at), PartRole.ROBOT),
                        "share_of": ordered(_supply_key(t) for t in x.share_of), "events": value(x.events),
                        "trace": trace(x)} for x in s.of_type(Supply))
    routes = ordered({"pieces": _pieces(*r.pieces), "from": ref(r.from_place),
                      "to": ref(r.to_place), "through": value(r.through), "moved_by": ref(r.moved_by),
                      "during": times(r.during), "takes": value(r.takes), "trace": trace(r)} for r in s.of_type(Route)
                     if not forbidden(s, r))
    stores = ordered({"holder": x.holder.name, "most": value(x.most), "fills": value(x.fills),
                      "used_by": ordered({"achievement": ref(u.achievement), "count": value(u.count)}
                                         for u in x.used_by), "trace": trace(x)} for x in s.of_type(Store))
    holds = ordered({"of": ref(d.of), "holds": band(d.value), "trace": trace(d)}
                    for d in s.of_type(Dimension) if d.measure is Measure.HOLDS)
    return {"pieces": pieces, "supplies": supplies, "routes": routes, "stores": stores, "capacities": holds}


def field(s: Season) -> dict:
    """The field's stated size; field things and zones with their copies and stated sizes, heights and clearances;
    zone form and tape; the rules that place a robot in a zone at the start of the match; and the field geometry
    (answer_geometry.py)."""
    fields_ = {id(t) for t in s.of_type(Thing) if t.kind is ThingKind.FIELD}
    size = {m.name.lower(): [d for d in sizes_of(s, fields_) if d["measure"] == m.name]
            for m in (Measure.DEPTH, Measure.WIDTH)}
    size = {k: v or {"missing": MISSING} for k, v in size.items()}
    things = ordered({**named(t), "kind": t.kind.name, "belongs": t.belongs.name, "copies": value(t.copies),
                      "part_of": value(t.part_of), "members": value(t.members), "sizes": sizes_of(s, {id(t)}),
                      "trace": trace(t)} for t in s.of_type(Thing) if field_side(t))
    zones = ordered({**named(z), "form": z.form.name, "belongs": z.belongs.name, "copies": value(z.copies),
                     "top": value(z.top), "tape": value(z.tape), "part_of": value(z.part_of),
                     "sizes": sizes_of(s, {id(z)}), "trace": trace(z)} for z in s.of_type(Zone))
    starting = ordered({"who": ref(r.actor), "must": r.must.name, "demands": value(r.demands),
                        "conditions": value(r.conditions), "when": times(r.when), "trace": trace(r)}
                       for r in s.of_type(Requirement) if places_robot(r))
    return {"size": size, "things": things, "zones": zones, "starting": starting, "geometry": geometry_answer(s)}

