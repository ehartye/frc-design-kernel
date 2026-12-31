"""Checks that look across rows. Checks on a single row run when the row is written (see typecheck).
Loops between rows cannot be written: rows are frozen and point only at rows that already exist,
and reading a snapshot refuses a loop."""

from dataclasses import fields

from .base import Fact, Source
from .forms import CHECKS as FORM_CHECKS, needed, one_form, terms
from .problem import Problem
from .serial import encode
from .field import EventKind, Game, Period, Piece, Thing, Zone, times_meet
from .pieces import Route, Supply
from .quantities import Instant, Length
from .rules import (Cancel, Causes, alternatives, CostOnRules, Deem, Dispute, Gap, InZone, Limit, Measured, Requirement, Touches,
                    Waive)
from .ceilings import Cap, Penalty
from .scoring import Achievement, Award, Copy, CountAtLeast, CountedUntil, CreditLead, InState, Observed, acts_on, leaves
from .season import Season
from .sizes import Dimension, Location
from .vocab import (Actor, Belonging, Blank, CapScope, Combine, MatchLevel, Measure, Must, Nature, PenaltyEffect, PeriodKind, Side,
                    ThingKind, Unbounded, ZoneTest)
from .vocab_docs import Coverage

CHECKS = {
    "one-game": "A season has exactly one Game row.",
    "phases": "Phases start at 0, follow each other without gap or overlap, and end at Game.match_end.",
    "control": "A phase says who controls the robots; a window says Blank.NOT_APPLICABLE.",
    "assessment": "Awards are counted or checked no earlier than the start of their periods, and on the match clock.",
    "duplicate": "No two rows of one type state the same fact under different ids.",
    "out-of-scope": "No fact row cites a source marked out of scope.",
    "source-key": "No two sources in one document share a key.",
    "copies": "Locations name an alliance exactly when the thing belongs to each alliance, and no more copies per "
              "alliance than it has (a copy number may be an official ID).",
    "cap-scope": "A cap per robot covers only awards for robot achievements.",
    "penalty": "A penalty that only gives points gives more than 0.",
    "dispute": "A dispute's followed and overruled sources are among its sources.",
    "limit-conflict": "Two limits that apply together on one measure of one subject can both be met.",
    "limit-shadowed": "No limit with the same cost as a stricter one applies only where or when that one does: "
                      "'X unless in zone Z, then Y' written without the complement condition on X. Two limits on "
                      "one amount that apply in the same circumstances are two thresholds (a further one with a "
                      "cost of its own: 'over 5 s a minor; over 20 s also a card'), each charged: no problem. "
                      "Limits with or_meets are left out of this check and limit-conflict.",
    "supply-share": "A share counts its total's kind of piece, or a GROUPING of kinds that includes it ('1 of "
                    "either kind', drawn from each kind's total); it is counted per owner no wider than the "
                    "total's, and never needs more than the total.",
    "tier-combine":"Deem, Cancel and Waive each sit in an ADD tier with no penalties. (Whether a penalty is given "
                    "instead or as well is the manual's word: 'plus', 'and', 'an additional' ADD; `explain Combine`.)",
    "same-copy": "In a Limit, a Measured condition per a Thing or Zone ('if that controller drives ...') names a "
                 "holder the Limit's own `per` names too, so both are about the same copy.",
    "repeated-threshold": "No threshold counts several thresholds that each count one entry with the same number "
                          "('7 on level 1', '7 on level 2', ...): that is one CountAtLeast over the entries with "
                          "each=True, its number written once.",
    "repeated-height": "A zone's height is its `top`, written once: never also a HEIGHT or TOP_ABOVE Dimension of "
                       "the zone with the same number (a Limit `robot` checks is not a repeat).",
    "empty-within": "A rule never names a state bare (read from its own side) that lies entirely in its own copy of "
                    "a zone while counting it only within the opponent's copy of that zone (no piece is both): the "
                    "opponent's state is Copy(state, OPPONENT).",
    "allow-list-kind": "An allow-list of parts or equipment whose actor is the robot names the kinds it ranges over "
                       "(`among`); without them it would allow the robot no other part at all, and two lists on "
                       "one robot would forbid each other's items. Two allow-lists of Routes for one actor each "
                       "name the kind of piece they range over, for the same reason.",
    "dead-at-check": "A state that holds only in its Observed.when is never named in the definition of a state "
                     "checked at a moment outside every one of those periods (its Award's CheckedAt.at): there it "
                     "can never hold, so the part of the definition naming it never applies. A state that still "
                     "counts after its time is Observed.ever_in.",
    "pair-reference": "A size of a state between two robots (its involves names Copy(robot, side)) is not taken from "
                      "Copy(robot, that side) or Copy(robot state, that side), the nearest such robot: the robot "
                      "the state is with is Tested.OTHER_ROBOT ('apart from each other').",
    **FORM_CHECKS,
}
"""Every check, by name, with what it demands."""

NOTES = {
    "empty-holder": "An amount per a Thing (a Limit's `per`, a Measured condition's `per`) counts the items that are "
                    "part_of that Thing, directly, through parts between, or through a member of a GROUPING holder; "
                    "noted when none of the subject's items is: as written the amount on every copy is 0, so the "
                    "row binds nothing (write part_of on the items, or say why in a reading).",
    "unkept": "A row the season file made that the season does not hold (no top-level name, list or row keeps it, "
              "and no kept row has its id): usually a Python name bound again to another row.",
}
"""Notes `check` prints after the problems: each is worth an answer, but none makes the season wrong to load."""


def validate(season: Season) -> list[Problem]:
    """Every problem found by the cross-row checks, in a stable order."""
    out: list[Problem] = []
    for fn in (_game, _phases, _assessment, _duplicates, _sources, _copies, _caps,
               _penalties, _disputes, _limit_pairs, _supplies, _tiers, _same_copy, _repeated, _empty_within,
               _allow_list_kind, _dead_at_check, _pair_reference, needed, terms, one_form):
        out.extend(fn(season))
    return out


def notes(season: Season) -> list[Problem]:
    """The notes (NOTES): rows that bind nothing as written, and rows made but not kept."""
    unkept = [Problem("unkept", r.id, f"a {type(r).__name__} the season file made but does not keep (was its "
                                      f"Python name bound again?)") for r in getattr(season, "unkept", ())]
    return _empty_holder(season) + unkept


def _game(s: Season) -> list[Problem]:
    games = s.of_type(Game)
    if len(games) == 1:
        return []
    return [Problem("one-game", ",".join(g.id for g in games) or "(season)", f"found {len(games)} Game rows")]


def _phases(s: Season) -> list[Problem]:
    out = []
    for p in s.of_type(Period):
        is_phase = p.kind is PeriodKind.PHASE
        if is_phase == isinstance(p.control, Blank):
            out.append(Problem("control", p.id, "a phase needs a Control; a window needs Blank.NOT_APPLICABLE"))
    phases = sorted((p for p in s.of_type(Period) if p.kind is PeriodKind.PHASE), key=lambda p: p.start)
    games = s.of_type(Game)
    if not phases:
        return out + [Problem("phases", "(season)", "no phases")]
    if phases[0].start.si != 0:
        out.append(Problem("phases", phases[0].id, f"the first phase starts at {phases[0].start!r}, not 0 s"))
    for a, b in zip(phases, phases[1:]):
        if b.start < a.end:
            out.append(Problem("phases", b.id, f"overlaps {a.id} by {a.end - b.start!r}"))
        elif b.start > a.end:
            out.append(Problem("phases", b.id, f"leaves a gap of {b.start - a.end!r} after {a.id}"))
    if len(games) == 1 and phases[-1].end != games[0].match_end:
        out.append(Problem("phases", phases[-1].id, f"the last phase ends at {phases[-1].end!r}, "
                                                   f"but Game.match_end is {games[0].match_end!r}"))
    return out


def _assessment(s: Season) -> list[Problem]:
    out = []
    games = s.of_type(Game)
    for a in s.of_type(Award):
        rest_from = getattr(a.assessed, "rest_from", None)
        if isinstance(rest_from, Instant) and len(games) == 1 and rest_from < games[0].match_end:
            out.append(Problem("assessment", a.id, "the full-roster rest window starts before the end of control"))
        moments = [getattr(a.assessed, n) for n in ("until", "at", "reached_by") if hasattr(a.assessed, n)]
        for moment in (m for m in moments if isinstance(m, Instant)):
            if moment.si < 0:
                out.append(Problem("assessment", a.id, "assessed before the match starts"))
            for p in a.during:
                if moment < p.start:
                    out.append(Problem("assessment", a.id, f"assessed at {moment!r}, before {p.id} starts"))
    return out + _credit_leads(s)


def _credit_leads(s: Season) -> list[Problem]:
    out = []
    awards = s.of_type(Award)
    for state in s.of_type(Achievement):
        if not isinstance(state.test, Observed):
            continue
        if state.test.nature is Nature.STATE and any(
            isinstance(c, InState) and isinstance(getattr(getattr(c.row, "test", None), "credit_lead", None), CreditLead)
            for c in state.test.defining
        ):
            out.append(Problem("assessment", state.id, "credit-lead states are available in event and rule conditions"))
        lead = state.test.credit_lead
        if not isinstance(lead, CreditLead):
            continue
        source = [a for a in awards if a.achievement is lead.achievement and lead.period in a.during
                  and isinstance(a.assessed, CountedUntil)]
        available = {level for a in source for level in a.levels}
        if available != set(MatchLevel):
            out.append(Problem("assessment", state.id, "the counted event needs an award in its period at every match level"))
        if any(lead.period.end.si + max(0, a.assessed.until.si - max(p.end.si for p in a.during)) > state.test.decided_at.si
               for a in source):
            out.append(Problem("assessment", state.id, "the counted event's period must finish its grace by the decision"))
    return out


NAMED = (Game, Period, EventKind, Thing, Zone, Piece, Achievement, Penalty)
"""Rows that name something. Two of them are the same fact only when their labels match too."""


QUOTED = (Requirement, Gap)
"""Rows whose meaning is in their sources' words. Two of them are the same only when their sources match too."""


def _one(x: object) -> object:
    """A GROUPING of one member names that member: the same fact written once bare and once through the group."""
    return x.members[0] if isinstance(x, Thing) and x.kind is ThingKind.GROUPING and len(x.members) == 1 else x


def _content(row: Fact) -> tuple:
    skip = ("id",) if isinstance(row, QUOTED) else ("id", "sources") if isinstance(row, NAMED) else ("id", "label", "sources")
    return tuple(_one(getattr(row, f.name)) for f in fields(row) if f.name not in skip)


def _duplicates(s: Season) -> list[Problem]:
    out, seen = [], {}
    for row in s:
        if not isinstance(row, Fact) or isinstance(row, Dispute):
            continue
        key = (type(row).__name__, _content(row))
        try:
            first = seen.setdefault(key, row.id)
        except TypeError:
            continue
        if first != row.id:
            out.append(Problem("duplicate", row.id, f"states the same fact as {first}; keep one row and list "
                                                    f"every source that states it (lettered acts only officials "
                                                    f"tell apart: label each by its act, `patterns lettered`)"))
    return out


def _sources(s: Season) -> list[Problem]:
    out, keys = [], {}
    for src in s.of_type(Source):
        k = (src.document.id, src.key)
        if k in keys:
            out.append(Problem("source-key", src.id, f"same key {src.key!r} as {keys[k]} in {src.document.id}"))
        keys.setdefault(k, src.id)
        if src.coverage is not Coverage.COVERED:
            for row in s.citing(src):
                out.append(Problem("out-of-scope", row.id, f"cites {src.id}, which is marked {src.coverage.name}"))
    return out


def _copies(s: Season) -> list[Problem]:
    out, rows = [], {}
    for loc in s.of_type(Location):
        per_alliance = loc.of.belongs is Belonging.EACH_ALLIANCE
        if per_alliance == isinstance(loc.alliance, Blank):
            out.append(Problem("copies", loc.id, "name the alliance exactly when the thing belongs to each alliance"))
        rows.setdefault((loc.of.id, loc.alliance), set()).add(loc.copy)
        if per_alliance and not isinstance(loc.of.copies, Blank) and len(rows[loc.of.id, loc.alliance]) > loc.of.copies.si:
            out.append(Problem("copies", loc.id, f"more copies of {loc.of.id} for {loc.alliance.name} than its "
                                                 f"{loc.of.copies!r} per alliance"))
    return out


def _caps(s: Season) -> list[Problem]:
    out = []
    for cap in s.of_type(Cap):
        if cap.per is CapScope.EACH_ROBOT:
            bad = [a.id for a in cap.over if a.achievement.actor is not Actor.ROBOT]
            if bad:
                out.append(Problem("cap-scope", cap.id, f"a per-robot cap over alliance awards {bad}"))
    return out


def _penalties(s: Season) -> list[Problem]:
    out = []
    for p in s.of_type(Penalty):
        if p.points_to_opponent.si < 0 or p.points_deducted.si < 0:
            out.append(Problem("penalty", p.id, "points_to_opponent and points_deducted must be 0 or more"))
        if p.effect is PenaltyEffect.POINTS_TO_OPPONENT:
            if p.points_to_opponent.si <= 0:
                out.append(Problem("penalty", p.id, "gives only points, so it must give more than 0"))
            if p.points_deducted.si > 0:
                out.append(Problem("penalty", p.id, "gives only points to the opponent, so points_deducted must be 0"))
        elif p.effect is PenaltyEffect.POINTS_DEDUCTED:
            if p.points_deducted.si <= 0:
                out.append(Problem("penalty", p.id, "only deducts points, so points_deducted must be more than 0"))
            if p.points_to_opponent.si != 0:
                out.append(Problem("penalty", p.id, "only deducts points, so points_to_opponent must be 0"))
    return out


def _disputes(s: Season) -> list[Problem]:
    out = []
    for d in s.of_type(Dispute):
        for name in ("followed", "overruled"):
            if getattr(d, name) not in d.sources:
                out.append(Problem("dispute", d.id, f"{name} source {getattr(d, name).id} is not in sources"))
    return out


def _covers(a: Limit, b: Limit) -> bool:
    """True when limit `a` applies whenever `b` does: same measurement, a's conditions among b's, a's times over b's."""
    names = ("subject", "measure", "basis", "per", "reference", "excludes")
    same = [encode(getattr(x, f)) for x in (a, b) for f in names]
    if same[:len(names)] != same[len(names):]:
        return False
    conds_b = [encode(c) for c in b.conditions]
    events = not a.events or (b.events and {e.id for e in b.events} <= {e.id for e in a.events})
    return (all(encode(c) in conds_b for c in a.conditions) and all(times_meet((w,), a.when) for w in b.when)
            and bool(events))


def _within(a: Limit, b: Limit) -> bool:
    """True when every amount that obeys `a` also obeys `b` (a is at least as strict)."""
    low = isinstance(b.least, Unbounded) or (not isinstance(a.least, Unbounded) and a.least >= b.least)
    high = isinstance(b.most, Unbounded) or (not isinstance(a.most, Unbounded) and a.most <= b.most)
    return low and high


def _limit_pairs(s: Season) -> list[Problem]:
    out, seen, limits = [], set(), s.of_type(Limit)
    for a in limits:
        for b in limits:
            pair = frozenset((a.id, b.id))
            if a is b or pair in seen or a.or_meets or b.or_meets or not _covers(a, b):
                continue
            lo = [x.least for x in (a, b) if not isinstance(x.least, Unbounded)]
            hi = [x.most for x in (a, b) if not isinstance(x.most, Unbounded)]
            if lo and hi and max(q.si for q in lo) > min(q.si for q in hi):
                seen.add(pair)
                out.append(Problem("limit-conflict", b.id, f"applies together with {a.id}; no amount meets both"))
            elif _within(a, b) and not _covers(b, a) and encode(a.consequences) == encode(b.consequences):
                seen.add(pair)
                out.append(Problem("limit-shadowed", b.id, f"{a.id} applies wherever and whenever it does, is at "
                                                           f"least as strict and costs the same, so this bound never "
                                                           f"decides; if it replaces {a.id} there ('unless in Z'), "
                                                           f"give {a.id} the complement condition; if another rule "
                                                           f"only restates it, drop it and let {a.id} cite both "
                                                           f"rules (`patterns same bound`)"))
    return out


_WIDTH = {Belonging.EACH_ROBOT: 0, Belonging.EACH_TEAM: 0, Belonging.EACH_ALLIANCE: 1, Belonging.SHARED: 2}


def _same_kind(share: Supply, total: Supply) -> bool:
    """The share counts the total's kind of piece, or a group that holds it."""
    if share.piece is total.piece:
        return True
    return isinstance(total.piece, Piece) and isinstance(share.piece, Thing) and total.piece in share.piece.members


def _supplies(s: Season) -> list[Problem]:
    out = []
    for share in s.of_type(Supply):
        for total in share.share_of:
            if not _same_kind(share, total):
                out.append(Problem("supply-share", share.id, f"its piece is not the kind counted by {total.id}"))
            if _WIDTH[share.whose] > _WIDTH[total.whose]:
                out.append(Problem("supply-share", share.id, f"counted per {share.whose.name}, wider than {total.id}"))
            if share.least > total.most:
                out.append(Problem("supply-share", share.id, f"needs at least {share.least!r}, more than {total.id}"))
    return out


def _same_copy(s: Season) -> list[Problem]:
    out = []
    for row in s.of_type(Limit):
        mine = {p.id for p in row.per if isinstance(p, (Thing, Zone))}
        for c in leaves(row.conditions):
            other = {p.id for p in getattr(c, "per", ()) if isinstance(p, (Thing, Zone))}
            if isinstance(c, Measured) and other and not other & mine:
                out.append(Problem("same-copy", row.id, f"a condition on {c.subject.id} is per {sorted(other)}, which "
                                                        f"this Limit's per does not name; add it to `per` (the same "
                                                        f"copy) or measure the condition per EACH_ITEM or EACH_ROBOT"))
    return out


def _on_holder(x: Thing, holders: set[str], seen: set[str]) -> bool:
    """Whether items of `x` sit on a copy of a holder: x is one, is part_of one (directly or through parts between),
    or, for a GROUPING, any member is."""
    if x.id in holders:
        return True
    if x.id in seen:
        return False
    seen.add(x.id)
    nxt = [*x.part_of, *(x.members if x.kind is ThingKind.GROUPING else ())]
    return any(isinstance(p, Thing) and _on_holder(p, holders, seen) for p in nxt)


def _empty_holder(s: Season) -> list[Problem]:
    out = []
    for row in s.of_type(Limit) + s.of_type(Requirement) + s.of_type(Achievement):
        test = getattr(row, "test", None)
        conds = leaves(getattr(row, "conditions", ()) + (test.conditions if isinstance(test, Observed) else ()))
        pairs = [(row.subject, row.per)] if isinstance(row, Limit) else []
        pairs += [(c.subject, c.per) for c in conds if isinstance(c, Measured)]
        for subject, per in pairs:
            if not isinstance(subject, Thing):
                continue
            for h in (p for p in per if isinstance(p, Thing)):
                holders = {h.id, *(m.id for m in h.members if isinstance(m, Thing))}
                if not _on_holder(subject, holders, set()):
                    out.append(Problem("empty-holder", row.id, f"{subject.id} is counted per {h.id}, but none of "
                                                               f"it is part_of {h.id} (directly, through parts "
                                                               f"between, or through a member), so the amount on "
                                                               f"each copy is 0 as written: write part_of on the "
                                                               f"items (`explain Limit.per`)"))
    return out


def _repeated(s: Season) -> list[Problem]:
    out = []
    for row in s.of_type(Achievement):
        if not isinstance(row.test, CountAtLeast):
            continue
        groups: dict[str, list[str]] = {}
        for x in row.test.counts:
            t = getattr(x, "test", None)
            if isinstance(t, CountAtLeast) and len(t.counts) == 1 and not t.each:
                groups.setdefault(repr(encode((t.at_least, t.instead, t.whose))), []).append(x.id)
        for ids in (g for g in groups.values() if len(g) > 1):
            out.append(Problem("repeated-threshold", row.id, f"counts {ids}, the same threshold written once per "
                                                             f"entry; write one CountAtLeast over their entries with "
                                                             f"each=True and count it (`patterns each level`)"))
    for d in s.of_type(Dimension):
        top = getattr(d.of, "top", None)
        if isinstance(d.of, Zone) and d.measure in (Measure.HEIGHT, Measure.TOP_ABOVE) and isinstance(top, Length)                 and top in (d.value.nominal, d.value.most):
            out.append(Problem("repeated-height", d.id, f"{d.of.id}'s height is its top ({top!r}); write it once"))
    return out


def _wholes(row: object) -> set[str]:
    """The row's id and the ids of every whole it is part of, directly or through others."""
    out, stack = set(), [row]
    while stack:
        r = stack.pop()
        if r.id not in out:
            out.add(r.id)
            stack.extend(getattr(r, "part_of", ()))
    return out


def _empty_within(s: Season) -> list[Problem]:
    out = []
    for row in s.of_type(Limit) + s.of_type(Requirement) + s.of_type(CostOnRules):
        items = [*getattr(row, "demands", ()), *leaves(getattr(row, "conditions", ())),
                 *(x for t in row.consequences for x in alternatives(t.applies_if))]
        for c in items:
            far = [w.of for w in getattr(c, "within", ()) if isinstance(w, Copy) and w.side is Side.OPPONENT]
            if not far or len(far) < len(c.within):
                continue
            named = [c.change] if isinstance(c, Causes) else list(c.things) if isinstance(c, Touches) else []
            for st in (x for x in named if isinstance(x, Achievement) and isinstance(x.test, Observed)):
                own = [z.of for k in leaves(st.test.conditions) if isinstance(k, InZone) and k.test is ZoneTest.ENTIRELY_IN
                       for z in k.zones if isinstance(z, Copy) and z.side is Side.OWN]
                if any(z.id in _wholes(w) or w.id in _wholes(z) for z in own for w in far):
                    out.append(Problem("empty-within", row.id, f"names {st.id} bare, read from its own side (entirely "
                                                               f"in its own {own[0].id}), but only within the "
                                                               f"opponent's {far[0].id}: no piece is both. For the "
                                                               f"opponent's state write Copy({st.id}, OPPONENT)"))
    return out


_PARTS = (ThingKind.ROBOT_PART, ThingKind.TEAM_EQUIPMENT)


def _is_part(x: object) -> bool:
    x = x.of if isinstance(x, Copy) else x
    return isinstance(x, Thing) and (x.kind in _PARTS or (x.kind is ThingKind.GROUPING and any(map(_is_part, x.members))))


def _allow_list_kind(s: Season) -> list[Problem]:
    lists = [r for r in s.of_type(Requirement) if r.must is Must.ONLY_THESE]
    out = [Problem("allow-list-kind", r.id, "an allow-list of parts on the robot with no `among`: as written the "
                                            "robot may have no other part at all; name the kind it ranges over "
                                            "('only motor kinds M1 and M2': among=(a Thing for the motor kind,))")
           for r in lists if not r.among and r.actor.kind is ThingKind.ROBOT and any(map(_is_part, r.involves))]
    routes = [r for r in lists if r.involves and all(isinstance(x, Route) for x in r.involves)]
    for r in routes:
        if not r.among and any(o is not r and o.actor.id == r.actor.id for o in routes):
            out.append(Problem("allow-list-kind", r.id, "one of two allow-lists of Routes for one actor, with no "
                                                        "`among`: each forbids the other's routes; name the kind of "
                                                        "piece each ranges over (among=(that Piece,))"))
    return out


def _named_states(ach: Achievement, seen: set[str]) -> list[Achievement]:
    """The states a state's definition names (InState, Touches lists), and theirs in turn; not this one."""
    if not isinstance(ach.test, Observed) or ach.id in seen:
        return []
    seen.add(ach.id)
    out = []
    for c in ach.test.defining:
        items = ([c.state] if isinstance(c, InState) else [c.subject] if isinstance(c, Measured)
                 else [*getattr(c, "things", ()), *getattr(c, "excludes", ()), *getattr(c, "via", ())])
        for x in items:
            x = x.of if isinstance(x, Copy) else x
            if isinstance(x, Achievement) and x.id not in seen:
                out += [x, *_named_states(x, seen)]
    return out


def _dead_at_check(s: Season) -> list[Problem]:
    users: dict[str, list[str]] = {}
    for aw in s.of_type(Award):
        at = getattr(aw.assessed, "at", None)
        if at is None or aw.assessed.any_moment:
            continue
        for named in _named_states(aw.achievement, set()):
            when = getattr(named.test, "when", ())
            if when and not any(w.start <= at <= w.end for w in when):
                users.setdefault(named.id, []).append(f"{aw.achievement.id} at {at!r} ({aw.id})")
    return [Problem("dead-at-check", k, f"holds only in {', '.join(w.id for w in s.get(k).test.when)}, but "
                                        f"{v[0]}{f' and {len(v) - 1} more' if len(v) > 1 else ''} names it and is "
                                        f"checked outside that time, so that part of its definition never applies; "
                                        f"if it still counts once it has held, write Observed.ever_in, not `when`")
            for k, v in sorted(users.items())]


def _robot_or_robot_state(x: object) -> bool:
    return (isinstance(x, Thing) and x.kind is ThingKind.ROBOT) or (isinstance(x, Achievement)
                                                                    and x.actor is Actor.ROBOT)


def _pair_reference(s: Season) -> list[Problem]:
    return [Problem("pair-reference", d.id, f"a size of {d.of.id}, a state between two robots, taken from "
                                            f"Copy({d.reference.of.id}, {d.reference.side.name}): the nearest such "
                                            f"robot, which may be a third one; from the robot the state is with "
                                            f"('apart from each other'), reference=Tested.OTHER_ROBOT")
            for d in s.of_type(Dimension) if isinstance(d.of, Achievement) and isinstance(d.reference, Copy)
            and _robot_or_robot_state(d.reference.of) and acts_on(d.of, d.reference.side)]


def _tiers(s: Season) -> list[Problem]:
    out = []
    for row in s.of_type(Limit) + s.of_type(Requirement) + s.of_type(CostOnRules):
        for i, t in enumerate(row.consequences):
            scoring = [e for e in t.effects if isinstance(e, (Deem, Cancel, Waive))]
            where = f"tier {i}"
            if scoring and len(scoring) < len(t.effects):
                out.append(Problem("tier-combine", row.id, f"{where} mixes penalties with Deem, Cancel or Waive; "
                                                           f"give those a tier of their own, ADD"))
            elif scoring and t.combine is Combine.REPLACE:
                out.append(Problem("tier-combine", row.id, f"{where}: a Deem, Cancel or Waive is given as well as "
                                                           f"the other costs; use ADD"))
    return out
