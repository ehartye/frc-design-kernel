"""Check a robot design against every robot rule, and work out what breaking a rule costs."""

import json
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from .base import Checked, record
from .field import EventKind, Period, Thing, Zone, at_events, times_meet
from .quantities import Count, Duration, IdNumber, Points, Quantity, Version
from .rules import (AddsUp, AllOf, Bound, Cancel, Causes, CostOnRules, Deem, Dispute, Every, Exclusive, Gap, InState, InZone, Limit,
                    Measured, Requirement, Sanction, Tier, Touches, within)
from .scoring import Achievement, AnyOf, Award, Copy
from .season import Season
from .serial import encode
from .measures import MEASURE_QUANTITY
from .vocab import (Actor, Basis, Blank, CancelScope, Combine, Edges, Measure, Per, Stage, ThingKind, Times, Trigger, Unbounded)
from .vocab_docs import Treatment

ROBOT_KINDS = (ThingKind.ROBOT, ThingKind.ROBOT_PART, ThingKind.TEAM_EQUIPMENT)


@record
class Claim(Checked):
    """One measured or designed value of a robot concept. Claims are the designer's, never the model's.
    As JSON, a list: [{"subject": "thing.robot", "measure": "HEIGHT", "value": ["1.35", "m"], "when": [],
    "basis": "MEASURED", "per": ["EACH_ITEM"], "reference": "NOT_APPLICABLE", "excludes": []}]; every key after
    "when" may be left out for the value shown. The amount is an integer, a fraction like "27/2" or a decimal
    like "1.35"; it is read exactly. A version is its numbers joined by dots: ["4.2.1", "version"]. A claim meets
    only rules that measure the same way: same subject, measure, basis, per, reference and excludes (a height
    above the floor never meets a rule measured from a bar). A Copy is written "id:SIDE" ("piece.crate:ANY")."""
    subject: str = field(doc="Id of the Thing, Piece or Achievement the value is about, as in the season's limits; "
                             "or a member of a GROUPING a Limit bounds item by item (a port of one kind), judged by "
                             "the ways for that member (Bound.only).")
    measure: Measure = field(doc="What is measured.")
    basis: Basis = field(doc="Whether the value is measured, stated by the part's maker, or the team's setting.")
    value: Quantity = field(doc="The worst case over the times in `when`, in the measure's unit.")
    when: tuple[str, ...] = field(doc="Period ids or Stage names when the value holds. Empty: at all times.")
    per: tuple[str, ...] = field(default=("EACH_ITEM",),
                                 doc="Whose amount it is, as in Limit.per: Per names, or ids of Things or Zones. A "
                                     "claim for a Measured condition's value (the breaker a wire rule tests) uses "
                                     "that condition's own `per`, not the Limit's.")
    reference: str = field(default="NOT_APPLICABLE", doc="What it is measured from, as in Limit.reference: a Datum "
                                                         "name, an id, or NOT_APPLICABLE for sizes and counts.")
    excludes: tuple[str, ...] = field(default=(), doc="Ids of parts left out of the measurement, as in "
                                                      "Limit.excludes. Empty when none.")
    copy: str = field(default="", doc="Which copy of a holder in `per` the value is about, a name the designer "
                                      "chooses ('left drive controller'); claims with the same name are about the "
                                      "same copy. A Limit with a Measured condition per the same holder (`explain "
                                      "Measured.per`) is judged copy by copy, from the claims that name a copy. "
                                      "Empty: the worst case over every copy.")


def read_claims(path: str | Path) -> list[Claim]:
    """Claims from a JSON file (the form is in Claim's meaning)."""
    out = []
    for c in json.loads(Path(path).read_text(encoding="utf-8")):
        measure = Measure[c["measure"]]
        amount, unit = c["value"]
        if MEASURE_QUANTITY[measure] is Version:
            q = Version(*(int(p) for p in str(amount).split(".")))
        else:
            q = MEASURE_QUANTITY[measure](Fraction(str(amount)), unit)
        out.append(Claim(subject=c["subject"], measure=measure, basis=Basis[c.get("basis", "MEASURED")], value=q,
                         when=tuple(c.get("when", ())), per=tuple(c.get("per", ("EACH_ITEM",))),
                         reference=c.get("reference", "NOT_APPLICABLE"), excludes=tuple(c.get("excludes", ())),
                         copy=c.get("copy", "")))
    return out


def _name(x: object) -> str:
    """A row's id, a Copy as 'id:SIDE', or a word's name, as claims write them."""
    if isinstance(x, Copy):
        return f"{x.of.id}:{x.side.name}"
    if hasattr(x, "side"):
        return f"this state:{x.side.name}"
    return x.id if hasattr(x, "id") else x.name


def _member(claim: Claim, row: Limit) -> str | None:
    """'' when the claim is about the Limit's subject itself; the member's id when it is about a member of a
    GROUPING subject the Limit bounds item by item (a group's rule binds its members); None otherwise."""
    if claim.subject == _name(row.subject):
        return ""
    group = row.subject
    if isinstance(group, Thing) and group.kind is ThingKind.GROUPING and Per.EACH_ITEM in row.per:
        return claim.subject if claim.subject in {m.id for m in group.members} else None
    return None


def _same_way(claim: Claim, row: Limit) -> bool:
    """A claim measures what this Limit measures, the same way (basis aside)."""
    return (_member(claim, row) is not None and claim.measure is row.measure
            and set(claim.per) == {_name(p) for p in row.per} and claim.reference == _name(row.reference)
            and set(claim.excludes) == {_name(e) for e in row.excludes})


def _fits(season: Season, claim: Claim, cond: Measured, when: tuple) -> bool:
    """A claim speaks to a measured condition's subject, measure, basis and per at one of these times."""
    return (claim.subject == cond.subject.id and claim.measure is cond.measure and claim.basis is cond.basis
            and set(claim.per) == {_name(p) for p in cond.per} and times_meet(claim_times(season, claim), when))


def tied(row: Limit, cond: object) -> bool:
    """A Measured condition per a Thing or Zone that the Limit's own `per` names: it tests the same copy."""
    holders = {p.id for p in row.per if isinstance(p, (Thing, Zone))}
    return isinstance(cond, Measured) and any(isinstance(p, (Thing, Zone)) and p.id in holders for p in cond.per)


@dataclass
class Finding:
    """The verdict on one robot rule."""
    rule: str
    label: str
    status: str
    margin: Quantity | None
    detail: str


STATUSES = {
    "PASS": "The claimed value obeys the limit (one of its ways, if it has several); margin is how far inside it.",
    "FAIL": "Every way to obey the limit has a claim, and each breaks it; margin is negative (or zero at a bound "
            "that breaks).",
    "CANNOT_TELL": "No claim gives this subject and measure, measured the same way (basis, per, reference, "
                   "excludes), at these times (or a measured condition's value).",
    "DOES_NOT_APPLY": "A claim shows that one of the rule's measured conditions does not hold for this design, or "
                      "the rule holds only at kinds of event other than those given (--event).",
    "NEEDS_JUDGMENT": "Only people (inspectors or referees) can judge this rule.",
    "INCOMPLETE": "A gap or unresolved dispute touches this rule.",
}


def _blocked(season: Season) -> set[str]:
    ids = {r.id for g in season.of_type(Gap) for r in g.touches}
    return ids | {d.about.id for d in season.of_type(Dispute)
                  if d.treatment is Treatment.UNRESOLVED and d.id not in season.settled}


def _times(when: tuple) -> set[str]:
    return {w.id if isinstance(w, Period) else w.name for w in when}


def times_named(season: Season, names: tuple[str, ...]) -> tuple[Period | Stage, ...]:
    """Period ids and Stage names as periods and stages."""
    return tuple(Stage[w] if w in Stage.__members__ else season.get(w) for w in names)


def claim_times(season: Season, claim: Claim) -> tuple[Period | Stage, ...]:
    """A claim's times as periods and stages. Empty claims hold at all times."""
    return times_named(season, claim.when) if claim.when else (Stage.ALWAYS,)


def is_robot_rule(season: Season, row: Limit | Requirement) -> bool:
    """True for rules a robot design must meet: about the robot, its parts, or a group of them."""
    who = row.subject if isinstance(row, Limit) else row.actor
    if isinstance(row, Limit) and Per.EACH_ROBOT in row.per:
        return True
    who = who.of if isinstance(who, Copy) else who
    if isinstance(who, Achievement) and who.actor is Actor.PART:  # parts in a state ('the fuse feeding a pump')
        return any(isinstance(x, Thing) and _robot_thing(season, x) for x in who.test.involves)
    return isinstance(who, Thing) and _robot_thing(season, who)


def _robot_thing(season: Season, thing: Thing) -> bool:
    """The robot, a part, team equipment, a group with such members, or a feature of one of them."""
    if thing.kind is ThingKind.GROUPING:
        return any(isinstance(m, Thing) and _robot_thing(season, m) for m in thing.members)
    if thing.kind is ThingKind.FEATURE:
        return any(isinstance(p, Thing) and _robot_thing(season, p) for p in thing.part_of)
    return thing.kind in ROBOT_KINDS


def margin_of(way: Limit | Bound, value: Quantity) -> Quantity | None:
    """How far inside a limit's bounds (or one of its other ways) a value is. Negative means it breaks them.
    None for amounts that compare but do not subtract (versions, ID numbers)."""
    if isinstance(value, (Version, IdNumber)):
        return None
    gaps = []
    if not isinstance(way.most, Unbounded):
        gaps.append(way.most - value)
    if not isinstance(way.least, Unbounded):
        gaps.append(value - way.least)
    return min(gaps)


def _best(margins: list) -> Quantity | None:
    """The largest margin, or None when none can be given."""
    known = [m for m in margins if m is not None]
    return max(known, key=lambda m: m.si) if known else None


def widened(row: Limit, way: Bound) -> Bound:
    """A way to obey the Limit with its stated tolerance added to both bounds, for a MEASURED way."""
    tol = row.tolerance
    if isinstance(tol, Blank) or way.basis is not Basis.MEASURED:
        return way
    return Bound(basis=way.basis, edges=way.edges,
                 least=way.least if isinstance(way.least, Unbounded) else way.least - tol,
                 most=way.most if isinstance(way.most, Unbounded) else way.most + tol)


def _judge_ways(season: Season, row: Limit, claims: list[Claim]) -> tuple[str, Quantity | None, str]:
    """Each claim (an item, or the worst case of one) obeys when it meets any way of its basis that is for its
    subject (Bound.only). PASS when, for some basis, every claim of that basis obeys; FAIL when every basis the
    Limit has ways in has claims and none passes; else CANNOT_TELL. The margin is the worst claim's best way,
    measured to the bounds widened by any tolerance."""
    fits = [c for c in claims if _same_way(c, row) and times_meet(claim_times(season, c), row.when)]
    results, missing = [], []
    for basis in dict.fromkeys((row.basis, *(w.basis for w in row.or_meets if not w.only))):
        mine = [c for c in fits if c.basis is basis]
        if not mine:
            missing.append(basis.name)
            continue
        verdicts = []
        for c in mine:
            ways = [widened(row, w) for w in row.ways(_member(c, row)) if w.basis is basis]
            kept = [w for w in ways if within(c.value, w.least, w.most, w.edges)]
            verdicts.append((bool(kept), _best([margin_of(w, c.value) for w in kept or ways])))
        margins = [m for _, m in verdicts if m is not None]
        results.append((all(ok for ok, _ in verdicts), min(margins, key=lambda m: m.si) if margins else None))
    passing = [m for ok, m in results if ok]
    if passing:
        return "PASS", _best(passing), ""
    if results and not missing:
        return "FAIL", _best([m for _, m in results]), ""
    how = (f"per {'+'.join(_name(p) for p in row.per)}, from {_name(row.reference)}, "
           f"excluding [{', '.join(_name(e) for e in row.excludes)}]")
    return "CANNOT_TELL", None, f"no claim for {_name(row.subject)} {row.measure.name} ({' or '.join(missing)}; {how})"


def condition_text(conditions: tuple) -> str:
    """Conditions in words, for reports."""
    out = []
    for c in conditions:
        if isinstance(c, InZone):
            out.append(f"{c.robot.name.lower()} {c.part.id} {c.test.name} {_names(c.zones)}")
        elif isinstance(c, Touches):
            what = _names(c.things) or "anything"
            what += f" except {_names(c.excludes)}" if c.excludes else ""
            what += f" (directly or via {_names(c.via)})" if c.via else ""
            what += f" inside {_names(c.within)}" if c.within else ""
            out.append(f"{c.robot.name.lower()} {c.part.id} {'touches' if c.touching else 'touches none of'} {what}")
        elif isinstance(c, Causes):
            where = f" in {_names(c.within)}" if c.within else ""
            out.append(f"actor {'prevents' if c.prevents else 'causes'} {_name(c.change)}{where}")
        elif isinstance(c, InState):
            out.append(f"{c.robot.name.lower()} {'is' if c.holds else 'is not'} {c.row.id}")
        elif isinstance(c, AnyOf):
            out.append("any of (" + " | ".join(condition_text((x,)) for x in c.cases) + ")")
        else:
            out.append(f"{c.subject.id} {c.measure.name} ({c.basis.name.lower()}) per {_names(c.per)} "
                       f"from {c.least!r} to {c.most!r}")
    return "; ".join(out) or "always"


def _names(items: tuple) -> str:
    return "/".join(_name(x) for x in items)


def _measured_holds(season: Season, row: Limit, claims: list[Claim]) -> bool | None:
    """Whether every measured condition holds by the claims: True, False, or None when a claim is missing."""
    def one(c: Measured) -> bool | None:
        vals = [x.value for x in claims if _fits(season, x, c, row.when)]
        return None if not vals else any(c.holds(v) for v in vals)
    result = True
    for c in row.conditions:
        if isinstance(c, AnyOf):  # only cases that are all measured can be told from claims
            got = [one(x) for x in c.cases] if all(isinstance(x, Measured) for x in c.cases) else [True]
            held = True if True in got else None if None in got else False
        elif isinstance(c, Measured):
            held = one(c)
        else:
            continue
        if held is False:
            return False
        result = None if held is None else result
    return result


def check_robot(season: Season, claims: list[Claim], events: tuple[EventKind, ...] = ()) -> list[Finding]:
    """Every robot rule once: pass, fail, cannot tell, does not apply, needs judgment, or incomplete. With
    `events` (the kinds of event the robot will play at), a rule held only at other kinds does not apply."""
    blocked = _blocked(season)
    out = []
    for row in season.of_type(Limit) + season.of_type(Requirement):
        if not is_robot_rule(season, row):
            continue
        when = ", ".join(sorted(_times(row.when)))
        if row.events:
            when += "; only at " + "/".join(e.id for e in row.events)
            if events and not at_events(row.events, events):
                out.append(Finding(row.id, row.label, "DOES_NOT_APPLY", None, f"when {when}"))
                continue
        if row.id in blocked:
            out.append(Finding(row.id, row.label, "INCOMPLETE", None, "touched by a gap or unresolved dispute"))
            continue
        if isinstance(row, Requirement):
            out.append(Finding(row.id, row.label, "NEEDS_JUDGMENT", None, f"{row.judged_by.name} judge; when {when}"))
            continue
        status, margin, why = _judge_copies(season, row, claims)
        detail = f"{why}; when {when}" if why else f"when {when}; if {condition_text(row.conditions)}"
        out.append(Finding(row.id, row.label, status, margin, detail))
    return out


def _judge_limit(season: Season, row: Limit, claims: list[Claim]) -> tuple[str, Quantity | None, str]:
    """One verdict from these claims: DOES_NOT_APPLY when a measured condition fails, else as `_judge_ways`."""
    applies = _measured_holds(season, row, claims)
    if applies is False:
        return "DOES_NOT_APPLY", None, f"conditions {condition_text(row.conditions)}"
    status, margin, why = _judge_ways(season, row, claims)
    if status != "CANNOT_TELL" and applies is None:
        return "CANNOT_TELL", None, "no claim for a measured condition's value"
    return status, margin, why


def _judge_copies(season: Season, row: Limit, claims: list[Claim]) -> tuple[str, Quantity | None, str]:
    """Judge a Limit whose measured condition is tied to the same copy (`tied`) copy by copy, from claims that
    name the copy; the worst copy decides. With no copy named, a FAIL cannot be told apart from a design whose
    worst values sit on different copies, so it is CANNOT_TELL."""
    ties = [c for c in row.conditions if tied(row, c)]
    if not ties:
        return _judge_limit(season, row, claims)

    def is_tied(x: Claim) -> bool:
        return _same_way(x, row) or any(_fits(season, x, c, row.when) for c in ties)
    names = sorted({x.copy for x in claims if x.copy and is_tied(x)})
    if not names:
        status, margin, why = _judge_limit(season, row, claims)
        if status == "FAIL":
            holders = ", ".join(sorted({p.id for c in ties for p in c.per if isinstance(p, (Thing, Zone))}))
            return "CANNOT_TELL", None, (f"a condition is tested on the same copy of {holders} as the amount; "
                                         f"name each copy in the claims (Claim.copy)")
        return status, margin, why
    results = {k: _judge_limit(season, row, [x for x in claims if x.copy == k or not is_tied(x)]) for k in names}
    each = "copy by copy: " + ", ".join(f"{k} {r[0]}" for k, r in results.items())
    each += "".join(f"; {k}: {r[2]}" for k, r in results.items() if r[0] == "CANNOT_TELL" and r[2])[:300]
    for wanted in ("FAIL", "CANNOT_TELL", "PASS"):
        hits = [r for r in results.values() if r[0] == wanted]
        if hits:
            margins = [r[1] for r in hits if r[1] is not None]
            return wanted, (min(margins, key=lambda m: m.si) if margins else None), each
    return "DOES_NOT_APPLY", None, each


@dataclass
class Cost:
    """What one violation costs under the tiers that apply. opponent_points is None when a gap or an
    unresolved dispute touches the rule: then no number is given (INCOMPLETE), as in `robot` and `score`."""
    rule: str
    tiers: list[int]
    opponent_points: Points | None
    lines: list[str]


def tier_holds(i: int, tier, triggers: set[Trigger], stated: set[int], at: tuple, any_time: bool = False) -> bool:
    """Whether tier number i holds: the violation is at one of its times (if it lists any), one of its
    alternatives holds (if it lists any), and, for a cost left to an official's choice, the official chose it.
    OTHER_STATED words, typed conditions (contact, place, state, effect) and choices hold only for tier numbers
    listed in `stated`: the caller judges them. any_time: as if the violation happened at the tier's times."""
    if tier.when and not any_time and not times_meet(tier.when, at):
        return False
    if tier.officials_choose and i not in stated:
        return False
    if not tier.applies_if:
        return True

    def holds(x) -> bool:  # an AllOf holds when all its parts do; words and typed facts are the caller's to judge
        if isinstance(x, AllOf):
            return all(holds(p) for p in x.parts)
        return x in triggers if isinstance(x, Trigger) and x is not Trigger.OTHER_STATED else i in stated
    return any(holds(x) for x in tier.applies_if)


def tiers_for(tiers: tuple[Tier, ...], triggers: set[Trigger], stated: set[int] = frozenset(),
              at: tuple = (), first: int = 0) -> list[int]:
    """Numbers of the tiers that apply: the last REPLACE tier that holds, and every ADD tier that holds.
    `at` holds the periods or stages when the violation happened; a tier with times holds only if they meet.
    Tiers are numbered from `first` (a CostOnRules's tiers come after the rule's own)."""
    held = [i for i, t in enumerate(tiers, first) if tier_holds(i, t, triggers, set(stated), at)]
    replace = [i for i in held if tiers[i - first].combine is Combine.REPLACE]
    return sorted(replace[-1:] + [i for i in held if tiers[i - first].combine is Combine.ADD])


def all_tiers(season: Season, row: Limit | Requirement) -> list[tuple[str, Tier]]:
    """Every tier that bears on breaking `row`, numbered as `cost` prints them: its own, then those of each
    CostOnRules that names it (or every rule), each with the id of the row it comes from."""
    out = [(row.id, t) for t in row.consequences]
    for c in season.of_type(CostOnRules):
        if not c.rules or row.id in {r.id for r in c.rules}:
            out += [(c.id, t) for t in c.consequences]
    return out


def _count(s: Sanction, items: int, over: int, seconds: Duration) -> int:
    if isinstance(s.times, Every):
        return int(seconds.si // s.times.interval.si)
    return {Times.ONCE: 1, Times.PER_ITEM: items, Times.PER_ITEM_OVER_LIMIT: over}[s.times]


def _awards_for(season: Season, ach_id: str) -> str:
    vals = [f"{a.id}={a.value!r}" for a in season.of_type(Award) if a.achievement.id == ach_id]
    return ", ".join(vals) or "no award of its own"


def _effect_lines(season: Season, e, n: int) -> list[str]:
    if isinstance(e, Sanction):
        opp, ded = e.penalty.points_to_opponent * n, e.penalty.points_deducted * n
        if ded.si > 0 and opp.si == 0:
            return [f"{n} x {e.penalty.label} ({e.penalty.id}) to {e.whom.name.lower()}: "
                    f"loses {ded!r}; {e.penalty.effect.value}"]
        if ded.si > 0:
            return [f"{n} x {e.penalty.label} ({e.penalty.id}) to {e.whom.name.lower()}: "
                    f"opponent gets {opp!r}, loses {ded!r}; {e.penalty.effect.value}"]
        return [f"{n} x {e.penalty.label} ({e.penalty.id}) to {e.whom.name.lower()}: "
                f"opponent gets {opp!r}; {e.penalty.effect.value}"]
    if isinstance(e, Deem):
        among = "" if isinstance(e.among, Blank) else f" (those that reached {e.among.id})"
        if e.at_violation:
            among += f" (those for which, at the violation: {condition_text(e.at_violation)})"
        firm = "; no Cancel takes it away" if e.regardless else ""
        return [f"{e.whom.name.lower()}{among} treated as earning {e.award.id} ({e.award.value!r}){firm}"]
    if isinstance(e, Cancel):
        which = {CancelScope.RESULTING: "the occurrences this violation produced of",
                 CancelScope.FROM_VIOLATION: "the occurrences from the violation on of",
                 CancelScope.WHOLE_MATCH: "every occurrence in the match of"}[e.which]
        return [f"{e.whom.name.lower()} loses {which} {a.id} ({_awards_for(season, a.id)})" for a in e.achievements]
    names = ", ".join(r.id for r in e.rules) or "every rule"
    return [f"violations of {names} that this forced on the other alliance cost nothing"]


def _timed_lines(tiers: list, triggers: set[Trigger], stated: set[int], at: tuple) -> list[str]:
    """Tiers that would hold but for their times, when no time was given: say so instead of staying silent."""
    if at:
        return []
    return [f"tier {i} holds only at {', '.join(w.id if hasattr(w, 'id') else w.name for w in t.when)}: give --at"
            for i, (_, t) in enumerate(tiers)
            if t.when and tier_holds(i, t, triggers, stated, at, any_time=True)]


def adds_up_lines(season: Season, penalty, n: int, earlier: dict[str, int]) -> list[str]:
    """How a penalty this violation gives adds up with the same kind already received in the match (AddsUp)."""
    out = []
    for rule in season.of_type(AddsUp):
        if rule.penalty.id != penalty.id:
            continue
        levels = "/".join(lv.name.lower() for lv in rule.levels)
        holder = "team" if rule.per is Per.EACH_TEAM else "alliance"
        need = int(rule.count.si)
        if penalty.id in earlier:
            total = earlier[penalty.id] + n
            out.append(f"{rule.id} ({levels}): the {holder} now has {total} x {penalty.id} this match; "
                       + (f"from the {need}th on it is given as {rule.becomes.id}: {rule.becomes.effect.value}"
                          if total >= need else f"{need} are needed before it becomes {rule.becomes.id}"))
        else:
            out.append(f"{rule.id} ({levels}): if the {holder} already received {need - 1} x {penalty.id} this "
                       f"match, this one is given as {rule.becomes.id} (--earlier {penalty.id} says how many)")
    return out


def cost(season: Season, row: Limit | Requirement, triggers: set[Trigger] = frozenset(), items: int = 0,
         over: int = 0, seconds: Duration = Duration(0), stated: set[int] = frozenset(), at: tuple = (),
         earlier: dict[str, int] | None = None) -> Cost:
    """What breaking `row` costs, given which triggers hold, which tiers' stated conditions hold, how many
    items, how many over the limit, how long the problem lasted, when it happened (`at`), and how many of each
    penalty the holder already received in this match (`earlier`, by penalty id)."""
    earlier = earlier or {}
    if row.id in _blocked(season):
        why = [g.id for g in season.of_type(Gap) if row in g.touches]
        why += [d.id for d in season.of_type(Dispute) if d.about is row and d.treatment is Treatment.UNRESOLVED
                and d.id not in season.settled]
        return Cost(row.id, [], None, [f"INCOMPLETE: touched by {', '.join(why)}; no number is given"])
    tiers = all_tiers(season, row)
    chosen, first = [], 0
    for origin in dict.fromkeys(o for o, _ in tiers):
        group = tuple(t for o, t in tiers if o == origin)
        chosen += tiers_for(group, set(triggers), set(stated), tuple(at), first)
        first += len(group)
    timed = _timed_lines(tiers, set(triggers), set(stated), tuple(at))
    if not chosen:
        return Cost(row.id, [], Points(0), (["no tier applies with these conditions"] + timed if tiers
                                            else ["the rule states no cost (a robot rule: the robot fails inspection)"]))
    counted = isinstance(row, Limit) and isinstance(row.most, Count)
    if not over and items and counted:
        over = max(0, items - int(row.most.si))  # items beyond the Limit's own most
    total, lines = Points(0), []
    for i in chosen:
        origin, tier = tiers[i]
        for e in tier.effects:
            n = _count(e, items, over, seconds) if isinstance(e, Sanction) else 1
            if isinstance(e, Sanction):
                total += (e.penalty.points_to_opponent + e.penalty.points_deducted) * n
                if e.times is Times.PER_ITEM_OVER_LIMIT and items and not over and not counted:
                    lines.append("PER_ITEM_OVER_LIMIT counts the items beyond the limit: give --over N")
            lines += [x if origin == row.id else f"{x} (under {origin})" for x in _effect_lines(season, e, n)]
            if isinstance(e, Sanction):
                lines += adds_up_lines(season, e.penalty, n, earlier)
    for ex in season.of_type(Exclusive):
        if row in ex.rules:
            others = ", ".join(r.id for r in ex.rules if r is not row)
            lines.append(f"if the same action also breaks {others}, only the costliest is given ({ex.id})")
    return Cost(row.id, chosen, total, lines + timed + same_amount_lines(season, row))


def same_amount_lines(season: Season, row: Limit | Requirement) -> list[str]:
    """Other Limits on the very amount this Limit bounds (same subject, measure, basis, per, reference and
    excludes), at overlapping times, where one's conditions are among the other's (complementary Limits never
    apply together): a further threshold with a cost of its own is charged as well."""
    if not isinstance(row, Limit):
        return []
    keys = ("subject", "measure", "basis", "per", "reference", "excludes")
    mine = [encode(c) for c in row.conditions]

    def nested(o: Limit) -> bool:
        theirs = [encode(c) for c in o.conditions]
        return all(c in theirs for c in mine) or all(c in mine for c in theirs)
    def meet(o: Limit) -> bool:
        return not o.events or not row.events or any(e in o.events for e in row.events)
    same = [o for o in season.of_type(Limit) if o is not row and times_meet(o.when, row.when) and nested(o) and meet(o)
            and all(_name_all(getattr(o, k)) == _name_all(getattr(row, k)) for k in keys)]
    return [f"the same amount is also bounded by {o.id} ({_bounds(o)}, if {condition_text(o.conditions)}): a "
            f"violation that breaks it too costs that as well (`cost {o.id}`)" for o in same]


def _name_all(x: object) -> object:
    return tuple(_name(i) for i in x) if isinstance(x, tuple) else _name(x)


def _bounds(row: Limit) -> str:
    parts = [f"least {row.least!r}" if not isinstance(row.least, Unbounded) else "",
             f"most {row.most!r}" if not isinstance(row.most, Unbounded) else ""]
    return " ".join(p for p in parts if p)
