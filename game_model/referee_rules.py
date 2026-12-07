"""The rules the referee computes from snapshots: each Limit whose measure a snapshot carries (a part's height, top or
bottom; pieces held or in a piece state; a state's occurrences or length), and each Requirement whose demands are
typed places, contacts or states, in their periods and conditions, robot by robot. A broken rule is a violation from
the moment it breaks to the moment it is met again, with what it costs (`cost`, with no trigger the officials judge)."""

from fractions import Fraction

from .comply import all_tiers, cost
from .custody import InPersonCustody
from .field import Period, Thing, at_events
from .quantities import Count, Duration, Instant
from .referee_facts import Facts, V, Who, all_of, any_of, negate, unknown
from .referee_index import Index, exact, judged_requirement, role_of
from .referee_states import EPS, StateBook, Undecided
from .referee_world import World
from .rules import Every, Limit, Requirement, Sanction
from .scoring import Achievement, unwrap
from .serial import encode
from .vocab import Actor, Basis, Blank, Datum, Edges, Measure, Must, Per, PeriodKind, Stage, ThingKind, Times, Whom

HEIGHTS = (Measure.HEIGHT, Measure.TOP_ABOVE, Measure.BOTTOM_ABOVE)


def breaks(bounds: tuple, value: float) -> bool:
    """Whether a measured value breaks a Limit: it meets none of its measured ways, given as the Index's bounds
    (least, most, edges), each widened by the Limit's tolerance."""
    for low, high, edges in bounds:
        if edges is Edges.BREAKS:
            if (low is None or value > low + EPS) and (high is None or value < high - EPS):
                return False
        elif (low is None or value >= low - EPS) and (high is None or value <= high + EPS):
            return False
    return True


class Rules:
    """Open and closed violations, robot by robot."""

    def __init__(self, ix: Index, facts: Facts, book: StateBook, undecided: Undecided, events: tuple) -> None:
        self.ix, self.facts, self.book, self.undecided = ix, facts, book, undecided
        self.events = tuple(events)
        self.open: dict = {}
        self.closed: list = []

    def tick(self, world: World, t: float, first: bool) -> list[dict]:
        """Every rule on every robot at this tick; the violations that began now."""
        out = []
        for rule in self.ix.rules:
            if (rule.events and not at_events(rule.events, self.events)) or not self.ix.in_times(rule.when, t, first):
                for key in [k for k in self.open if k[0] == rule.id]:
                    self._close(key, t)  # the rule no longer applies: its violations end
                continue
            if isinstance(rule, Requirement) and self._judged(rule, t):
                continue
            for who in self._actors(rule, world, t):
                found, value, fact = self.facts.carried(("rule", rule.id, who.name), lambda: self._broken(rule, who))
                key = (rule.id, who.name)
                if found.holds is None:
                    self.undecided.add(rule.id, who.name, fact, found, t)
                elif found.holds and key not in self.open:
                    actor = {"robot": who.name} if who.kind == "robot" else {"robot": None, "person": who.name}
                    self.open[key] = {"rule": rule.id, **actor, "alliance": who.alliance.name,
                                      "begin": round(t, 6), "end": None, "period": self._period(rule, t, first),
                                      "value": value, "asserted": found.asserted,
                                      "excusable": [getattr(a, "name", type(a).__name__) for a in rule.allowance]}
                    out.append(self._costed(dict(self.open[key]), rule, 0.0))
                elif not found.holds and key in self.open:
                    self._close(key, t)
        return out

    def _actors(self, rule: Limit | Requirement, world: World, t: float):
        if isinstance(rule, Limit) and rule.measure is Measure.COUNT and len(rule.per) == 1:
            role, = rule.per
            if isinstance(role, Thing) and role.kind is ThingKind.PERSON:
                if world.people is None:
                    self.undecided.add(rule.id, role.id, "actor", unknown("the opening person roster"), t)
                    return
                for name, person in sorted(world.people.items()):
                    if person.role == role.id:
                        yield Who("person", name, person.alliance)
                return
        for name, robot in sorted(world.robots.items()):
            yield Who("robot", name, robot.alliance, name)

    def _judged(self, rule: Requirement, t: float) -> bool:
        """A Requirement officials judge is neither decided nor listed; one whose actor a snapshot does not show
        (a person, team equipment) is listed."""
        if judged_requirement(rule):
            return True
        if rule.actor.kind is not ThingKind.ROBOT:
            self.undecided.add(rule.id, rule.actor.id, "actor", unknown(f"facts about {rule.actor.id} (a snapshot "
                                                                         f"holds facts about robots and pieces)"), t)
            return True
        return False

    def _period(self, rule, t: float, first: bool) -> str:
        if first and Stage.MATCH_START in rule.when and not any(isinstance(w, Period) for w in rule.when):
            return Stage.MATCH_START.name
        p = self.ix.phase_at(t)
        windows = [w for w in self.ix.periods if w.kind is PeriodKind.WINDOW and float(w.start.si) <= t < float(
            w.end.si)]
        return (min(windows, key=lambda w: w.end.si - w.start.si) if windows else p).id if (windows or p) else \
            Stage.WHOLE_MATCH.name

    def _broken(self, rule: Limit | Requirement, who: Who) -> tuple[V, float | None, str]:
        """(broken or not, the measured value, which fact) for one robot now."""
        conditions = [(f"conditions.{i}", self.facts.condition(c, who)) for i, c in enumerate(rule.conditions, 1)]
        failed = [(n, v) for n, v in conditions if v.holds is False]
        if failed:
            return failed[0][1], None, failed[0][0]
        lacking = [(n, v) for n, v in conditions if v.holds is None]
        if isinstance(rule, Limit):
            value, v = self._value(rule, who)
            found = v if value is None else all_of([v, V(breaks(self.ix.bounds[rule.id], value), v.asserted)])
            fact = "measure"
        else:
            demands = [(f"demands.{i}", self.facts.condition(d, who, None, rule.excludes))
                       for i, d in enumerate(rule.demands, 1)]
            held = all_of([v for _, v in demands])
            found = held if rule.must is Must.MUST_NOT else negate(held)
            fact = next((n for n, v in demands if v.holds is None), "demands")
            value = None
        if lacking and found.holds is not False:
            return all_of([v for _, v in lacking] + [found]), value, lacking[0][0]
        asserted = found.asserted or any(v.asserted for _, v in conditions)
        return V(found.holds, asserted, found.missing), value, fact

    def _value(self, rule: Limit, who: Who) -> tuple[float | None, V]:
        subject, measure = unwrap(rule.subject), rule.measure
        if who.kind == "person":
            return self._person_value(rule, who, subject)
        if rule.excludes:
            return None, unknown(f"the {measure.name} of {subject.id} leaving out "
                                 f"{', '.join(unwrap(x).id for x in rule.excludes)}")
        if rule.basis is not Basis.MEASURED or tuple(rule.per) not in ((Per.EACH_ITEM,), (Per.EACH_ROBOT,)):
            return None, unknown(f"the {measure.name} of {subject.id} as {rule.basis.name.lower()}, per "
                                 f"{', '.join(getattr(p, 'name', getattr(p, 'id', '')) for p in rule.per)}")
        self.facts.read(who.name)
        robot = self.facts.world.robots[who.name]
        if measure in HEIGHTS:
            role = role_of(subject)
            part = robot.parts.get(role) if role else None
            if measure is Measure.HEIGHT:
                if part is None or part.upright_height_m is None:
                    return None, unknown(f"the upright height of part {role or subject.id} of robot {who.name}")
                return part.upright_height_m, V(True)
            if part is None or part.band is None:
                return None, unknown(f"the height band of part {role or subject.id} of robot {who.name}")
            bottom, top = part.band
            if rule.reference is Datum.FIELD_CARPET:
                return (top if measure is Measure.TOP_ABOVE else bottom), V(True)
            return None, unknown(f"the {measure.name} of {subject.id} from {getattr(rule.reference, 'name', rule.reference)}")
        if measure is Measure.COUNT:
            found = self.facts.count(rule.subject, who.alliance, who.name)
            if isinstance(found, V):
                return None, found
            n, asserted, called, undecided = found
            return (None, undecided) if undecided is not None else (float(n), V(True, asserted, (), called))
        if isinstance(subject, Achievement) and subject.actor is Actor.ROBOT and measure in (Measure.OCCURRENCES,
                                                                                               Measure.DURATION):
            self.facts.volatile = True  # a held state's track
            tr = self.book.tracks.get((subject.id, who.name))
            if tr is None:
                return 0.0, V(True)
            if measure is Measure.DURATION:
                return float(tr.run.count) if tr.run.active else 0.0, V(True, tr.asserted)
            return float(sum(1 for b in tr.begins if self.ix.in_times(rule.when, b, False))), V(True, tr.asserted)
        return None, unknown(f"the {measure.name} of {subject.id}")

    def _person_value(self, rule: Limit, who: Who, subject) -> tuple[float | None, V]:
        person = self.facts.world.people[who.name]
        test = getattr(subject, "test", None)
        if (rule.basis is not Basis.MEASURED or not isinstance(subject, Achievement)
                or subject.actor is not Actor.PIECE or not isinstance(test.person_custody, InPersonCustody)
                or test.person_custody.role.id != person.role):
            return None, unknown(f"the count of {subject.id} in {who.name}'s custody")
        self.facts.volatile = True
        n = 0
        for name, piece in self.facts.world.pieces.items():
            if piece.person_custody is None or piece.person_custody.person != who.name:
                continue
            held = self.facts.piece_state(subject, name, who.alliance, None)
            excluded = any_of([self.facts.match(row, name, who) for row in rule.excludes])
            result = all_of([held, negate(excluded)])
            if result.holds is None:
                return None, result
            n += int(result.holds)
        return float(n), V(True, True)

    def _close(self, key: tuple, t: float) -> None:
        v = self.open.pop(key)
        v["end"] = round(t, 6)
        self.closed.append(v)

    def finish(self, t: float) -> None:
        """Close every violation still going at the end of the stream."""
        for key in list(self.open):
            self._close(key, t)

    def _row(self, rule_id: str):
        return self.ix.season.get(rule_id)

    def _at(self, v: dict) -> tuple:
        if v["period"] == Stage.MATCH_START.name:
            return (Stage.MATCH_START,)
        rule = self._row(v["rule"])
        moment = Fraction(exact(v["begin"]))
        return (Period(id="period.violation-moment", label="the violation's moment", sources=rule.sources,
                       kind=PeriodKind.WINDOW, start=Instant(moment), end=Instant(moment + Fraction(1, 10 ** 6)),
                       control=Blank.NOT_APPLICABLE),)

    def route_violation(self, verdict: dict, world: World) -> dict:
        rule = self._row(verdict["rule"])
        time = verdict["at"]
        person = verdict["person"]
        row = {"rule": rule.id, "robot": None, "person": person, "alliance": world.people[person].alliance.name,
               "begin": time, "end": time, "period": self._period(rule, time, time == self.ix.start),
               "value": None, "asserted": True,
               "excusable": [getattr(a, "name", type(a).__name__) for a in rule.allowance]}
        self.closed.append(row)
        return self._costed(dict(row), rule, 0.0)

    def _items(self, rule, v: dict) -> tuple[int, int]:
        if isinstance(rule, Limit) and rule.measure is Measure.COUNT and v["value"] is not None:
            items = int(v["value"])
            return items, max(0, items - int(rule.most.si)) if isinstance(rule.most, Count) else 0
        return 1, 0

    def _costed(self, v: dict, rule, seconds: float) -> dict:
        items, over = self._items(rule, v)
        found = cost(self.ix.season, rule, items=items, over=over, seconds=Duration(exact(seconds)), at=self._at(v))
        v["cost"] = {"tiers": found.tiers, "lines": found.lines,
                     "opponent_points": None if found.opponent_points is None else encode(found.opponent_points)}
        return v

    def violations(self) -> list[dict]:
        """Every violation of the match, with its cost over its length."""
        out = [self._costed(dict(v), self._row(v["rule"]), v["end"] - v["begin"]) for v in self.closed]
        return sorted(out, key=lambda v: (v["begin"], v["rule"], v.get("person") or v["robot"]))

    def penalties(self, world: World, found: list[dict]) -> list[dict]:
        """The penalties the violations' chosen tiers give, as a match log lists them (given to the violating
        alliance; a Deem, Cancel or Waive is in the cost's lines, not applied)."""
        out = []
        for v in found:
            rule = self._row(v["rule"])
            tiers = all_tiers(self.ix.season, rule)
            items, over = self._items(rule, v)
            for i in v["cost"]["tiers"]:
                for e in tiers[i][1].effects:
                    if not isinstance(e, Sanction) or e.whom not in (Whom.VIOLATING_ROBOT, Whom.VIOLATING_ALLIANCE):
                        continue
                    n = int((v["end"] - v["begin"]) // float(e.times.interval.si)) if isinstance(e.times, Every) \
                        else {Times.ONCE: 1, Times.PER_ITEM: items, Times.PER_ITEM_OVER_LIMIT: over}[e.times]
                    if n:
                        if e.whom is Whom.VIOLATING_ROBOT and v["robot"] is None:
                            continue
                        out.append({"alliance": v["alliance"], "penalty": e.penalty.id, "count": n,
                                    "robot": world.robots[v["robot"]].slot if e.whom is Whom.VIOLATING_ROBOT else None})
        return out
