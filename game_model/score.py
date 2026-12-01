"""Score a match from a log of what happened. One calculation serves every season; it reads no labels."""

from dataclasses import dataclass, field

from .matchlog import AllianceLog, Happened, MatchLog, PenaltyGiven, read_log  # noqa: F401
from .field import EventKind, Game, Period, at_events, times_meet
from .quantities import Count, OtherCredit, Points, RankingPoints
from .rules import AddsUp, Deem, Dispute, Gap
from .ceilings import Cap, Penalty
from .measures import groups_made
from .scoring import Achievement, Award, Copy, CountAtLeast, InState, Measured, Observed, PointsAtLeast, counted_by
from .season import Season, references
from .stores import Store
from .vocab import (Actor, Alliance, Blank, CapScope, Groups, MatchLevel, PenaltyEffect, Per, Result, Side, Whose)
from .vocab_docs import Treatment


def grouped_by(ach: Achievement) -> Measured | None:
    """The Measured COUNT counted in groups (SETS or RUNS) that says how many times a state holds, or None."""
    return next((c for c in getattr(ach.test, "conditions", ()) if isinstance(c, Measured)
                 and c.groups is not Groups.WHOLE), None)


@dataclass
class AllianceScore:
    """One alliance's result."""
    alliance: Alliance
    match_points: Points
    ranking_points: RankingPoints
    team_ranking_points: dict[int, RankingPoints]
    other_credit: OtherCredit
    result: Result
    lines: list[tuple[str, str, object]]
    reached: list[str]
    notes: list[str]


@dataclass
class MatchScore:
    """A match result, or the reasons it is incomplete. Always names the release it used. When the rows that
    cannot be scored touch only ranking points or other credit, the match points and results stand and `untold`
    names the totals that are not given."""
    release: str
    level: MatchLevel
    alliances: dict[Alliance, AllianceScore]
    incomplete: list[str]
    untold: list[str] = field(default_factory=list)

    def text(self) -> str:
        """The result in plain words."""
        if self.incomplete and not self.alliances:
            return f"Release {self.release}: INCOMPLETE. These rows cannot be scored yet:\n  " + "\n  ".join(self.incomplete)
        out = [f"Release {self.release}, {self.level.name.lower()} match."]
        if self.untold:
            out.append(f"INCOMPLETE for {' and '.join(self.untold)}; match points stand. These rows cannot be scored "
                       f"yet:\n  " + "\n  ".join(self.incomplete))
        for a in self.alliances.values():
            rp = ("ranking points not told (those that can be are listed below)" if "ranking points" in self.untold
                  else repr(a.ranking_points))
            credit = ", other credit not told" if "other credit" in self.untold else (
                f", {a.other_credit!r} for each team" if a.other_credit.si else "")
            out.append(f"{a.alliance.name}: {a.match_points!r}, {rp}{credit}, {a.result.name}.")
            out.extend(f"  {amount!r:>22}  {rid} ({label})" for rid, label, amount in a.lines)
            if a.reached:
                out.append("  reached: " + ", ".join(a.reached))
            out.extend(f"  note: {n}" for n in a.notes)
        return "\n".join(out)


class LogError(ValueError):
    """The match log does not fit the season."""


class _Scorer:
    def __init__(self, season: Season, log: MatchLog) -> None:
        self.s, self.log = season, log
        games = season.of_type(Game)
        self.robots = int(games[0].robots_per_alliance.si) if games else 3
        self.blocked = {r.id for g in season.of_type(Gap) for r in g.touches}
        self.blocked |= {d.about.id for d in season.of_type(Dispute)
                         if d.treatment is Treatment.UNRESOLVED and d.id not in season.settled}
        self.incomplete: set[str] = set()
        self.why: dict[str, str] = {}
        self.events = {self._row(e, EventKind) for e in log.events}
        self.occ: dict[Alliance, dict[str, list[tuple[str | None, int | None, int]]]] = {}
        self.seen: dict[Alliance, dict[str, list[tuple[str | None, int | None, int]]]] = {}  # not deemed
        self.items: dict[tuple[Alliance, str], list[tuple[str | None, int | None, int, int | None]]] = {}
        self.pens: dict[Alliance, list[tuple[Penalty, int | None, int]]] = {}
        self.memo: dict[tuple, object] = {}
        self.capped: dict[tuple[Alliance, str], list[tuple[int | None, int]]] = {}
        self.cap_lines: dict[Alliance, dict[str, tuple[str, object]]] = {}
        self.store_notes: dict[Alliance, list[str]] = {a: [] for a in Alliance}
        self.copied: dict[tuple[Alliance, str], list[tuple[str | None, int | None, int, int]]] = {}
        self.copy_kept: dict[tuple[Alliance, str], list[tuple[int | None, int]]] = {}
        self.per_copy = {aw.achievement.id: cap for cap in season.of_type(Cap) if not isinstance(cap.each_copy_of, Blank)
                         for aw in cap.over}
        self._read_log()
        self._add_up()

    def _touch(self, row) -> None:
        if row.id in self.blocked:
            self.incomplete.add(row.id)

    def _read_log(self) -> None:
        if {a.alliance for a in self.log.alliances} != set(Alliance) or len(self.log.alliances) != 2:
            raise LogError("the log needs exactly one entry for each alliance")
        for a in self.log.alliances:
            occ = self.occ.setdefault(a.alliance, {})
            for h in a.happened:
                ach = self._row(h.achievement, Achievement)
                self._touch(ach)
                period = None if isinstance(h.period, Blank) else self._row(h.period, Period).id
                robot = None if isinstance(h.robot, Blank) else h.robot
                if (robot is None) == (ach.actor is Actor.ROBOT) or (robot is not None and not 1 <= robot <= self.robots):
                    raise LogError(f"{h.achievement}: a {ach.actor.name} achievement; " + (
                        f"give its robot number, 1-{self.robots}" if ach.actor is Actor.ROBOT else
                        "give no robot number (an alliance's, a field element's or a piece's state is listed for the "
                        "alliance it is credited to)"))
                if h.count < 1:
                    raise LogError(f"{h.achievement}: count must be 1 or more")
                if isinstance(h.deemed_by, Blank):
                    self._check_when(ach, period)
                    self.seen.setdefault(a.alliance, {}).setdefault(ach.id, []).append((period, robot, h.count))
                else:
                    self._check_deem(ach, period, h.deemed_by)
                occ.setdefault(ach.id, []).append((period, robot, h.count))
                self.items.setdefault((a.alliance, ach.id), []).append((period, robot, h.count, self._counted(ach, h)))
                self._copy(a.alliance, ach, h, period, robot)
                self._unpaid(a.alliance, ach, period)
            self.pens[a.alliance] = []
            for p in a.penalties:
                pen = self._row(p.penalty, Penalty)
                self._touch(pen)
                self.pens[a.alliance].append((pen, None if isinstance(p.robot, Blank) else p.robot, p.count))
        for a in Alliance:
            self._check_conditions(a)
            self._check_stores(a)
        both = [x.id for x in self.s.of_type(Achievement) if getattr(x.test, "one_alliance", False)
                and all(x.id in self.occ[a] for a in Alliance)]
        if both:
            raise LogError(f"{both[0]}: only one alliance can hold it in a match (Observed.one_alliance), but the "
                           f"log lists it for both")

    def _counted(self, ach: Achievement, h: Happened) -> int | None:
        """Happened.counted, given exactly for a state an Award pays per counted item, within its count's bounds;
        for a state counted in groups, `counted` or `copies` must make exactly `count` groups."""
        group = grouped_by(ach)
        if group is not None:
            runs = group.groups is Groups.RUNS
            if (not h.copies) != (not runs) or isinstance(h.counted, Blank) == (not runs):
                raise LogError(f"{ach.id}: a state counted in {group.groups.name} lists "
                               + ("`copies`, the numbers of the copies in the state along one holder copy"
                                  if runs else "`counted`, the items on one holder copy") + " (`explain Happened`)")
            made = groups_made(int(group.least.si), None if runs else h.counted, h.copies)
            if made != h.count:
                raise LogError(f"{ach.id}: these items make {made} groups of {group.least.si} "
                               f"({group.groups.name}), but the log says count {h.count}"
                               + (" (none: leave the line out)" if not made else ""))
            return None
        if h.copies:
            raise LogError(f"{ach.id}: `copies` is only for a state counted in RUNS (Measured.groups)")
        paid = any(isinstance(aw.each_beyond, Count) for aw in self.s.of_type(Award) if aw.achievement is ach)
        if isinstance(h.counted, Blank):
            return None
        if not paid:
            raise LogError(f"{ach.id}: `counted` is only for a state an Award pays per counted item (each_beyond)")
        count = counted_by(ach)
        if not count.holds(Count(h.counted)):
            raise LogError(f"{ach.id}: counted {h.counted}, but the state holds only for a count its Measured "
                           f"condition allows ({count.least!r} to {count.most!r})")
        return h.counted

    def _copy(self, a: Alliance, ach: Achievement, h: Happened, period: str | None, robot: int | None) -> None:
        """Happened.copy: given, within the copies, exactly for an achievement a ceiling in each copy covers."""
        cap = self.per_copy.get(ach.id)
        if cap is None or isinstance(h.copy, Blank):
            if cap is not None or not isinstance(h.copy, Blank):
                raise LogError(f"{ach.id}: " + (f"{cap.id} holds in each copy of {cap.each_copy_of.id}; give the copy "
                                                f"each line is in (Happened.copy)" if cap else
                                                "`copy` is only for an achievement a ceiling in each copy covers "
                                                "(Cap.each_copy_of)"))
            return
        most = cap.each_copy_of.copies
        if h.copy < 1 or (isinstance(most, Count) and h.copy > most.si):
            raise LogError(f"{ach.id}: copy {h.copy} of {cap.each_copy_of.id}, which has copies 1 to {most!r} per owner")
        self.copied.setdefault((a, ach.id), []).append((period, robot, h.count, h.copy))

    def _unpaid(self, a: Alliance, ach: Achievement, period: str | None) -> None:
        """A note for a line credited to a period that none of its achievement's awards pays at this match level."""
        awards = [aw for aw in self.s.of_type(Award) if aw.achievement is ach and aw.during]
        if period is None or not awards or any(self.log.level in aw.levels and period in {p.id for p in aw.during}
                                               for aw in awards):
            return
        paying = sorted({p.id for aw in awards if self.log.level in aw.levels for p in aw.during})
        self.store_notes[a].append(f"{ach.id} under {period}: no award pays it in that period at this match level "
                                   f"(its awards pay in {', '.join(paying) or 'none at this level'}), so it earns 0")

    def _check_deem(self, ach: Achievement, period: str | None, rule_id: str) -> None:
        """A deemed occurrence (Happened.deemed_by) needs a rule whose tiers deem an Award of it for that period."""
        rule = self._row(rule_id, object)
        awards = [e.award for t in getattr(rule, "consequences", ()) for e in t.effects if isinstance(e, Deem)]
        if not any(aw.achievement is ach and (period is None or period in {p.id for p in aw.during}) for aw in awards):
            raise LogError(f"{ach.id}: {rule_id} deems no Award of it credited to {period} (Deem.award; "
                           f"`show {rule_id}`)")

    def _check_when(self, ach: Achievement, period: str | None) -> None:
        """An achievement whose definition names its time (Observed.when, or ever_in: the period it began in) is
        listed under one of those periods or a period inside one, or under a credit period of one of its own Awards
        that shares time with them."""
        when = getattr(ach.test, "when", ()) or getattr(ach.test, "ever_in", ())
        if not when:
            return
        p = None if period is None else self.s.get(period)
        inside = p is not None and any(w.start <= p.start and p.end <= w.end for w in when)
        credit = p is not None and times_meet((p,), when) and any(
            aw.achievement is ach and p in aw.during for aw in self.s.of_type(Award))
        if not (inside or credit):
            raise LogError(f"{ach.id} happens or begins only in {', '.join(w.id for w in when)} (Observed.when or "
                           f"ever_in); list it under that period (or a credit period of its own award that shares "
                           f"time with it)")

    def _check_stores(self, a: Alliance) -> None:
        """A store can give out only what was put in: the log's uses of a Store (count each) may not exceed its
        fills, for the alliance or for each robot. The order of events is not in the log, so a store that was full
        when an item arrived is not checked."""
        for store in self.s.of_type(Store):
            def total(achs, robot):
                return sum(n * k for ach, k in achs for _, r, n in self.occ[a].get(ach.id, [])
                           if store.holder is Actor.ALLIANCE or r == robot)
            robots = [None] if store.holder is Actor.ALLIANCE else range(1, self.robots + 1)
            for robot in robots:
                filled = total([(f, 1) for f in store.fills], robot)
                used = total([(u.achievement, int(u.count.si)) for u in store.used_by], robot)
                if used > filled:
                    who = f"{a.name} robot {robot}" if robot else a.name
                    raise LogError(f"{store.id}: the log's uses take {used} items for {who}, but its fills put in "
                                   f"only {filled} (Store.fills)")
                if used or filled:
                    self.store_notes[a].append(f"{store.id}: {filled} put in, {used} used")

    def _check_conditions(self, a: Alliance) -> None:
        """An occurrence whose achievement needs a state (Observed.conditions, holds True) is impossible when the
        log never lists that state for the same alliance (and the same robot, for a robot achievement)."""
        for ach_id, lines in self.seen.get(a, {}).items():  # a deemed occurrence needs no state
            ach = self.s.get(ach_id)
            for c in getattr(ach.test, "conditions", ()):
                if not isinstance(c, InState) or not c.holds or c.row is None:
                    continue
                side = c.state.side if isinstance(c.state, Copy) else Side.OWN
                sides = {Side.OWN: [a], Side.OPPONENT: [self.other(a)]}.get(side, list(Alliance))
                if c.row.actor is Actor.ELEMENT and not isinstance(c.state, Copy):
                    sides = list(Alliance)  # a shared element's state may be listed under either alliance
                have = [x for s in sides for x in self.occ[s].get(c.row.id, [])]
                other = isinstance(c.state, Copy) and c.row.actor is Actor.ROBOT  # another robot acts on this one
                for _, robot, _ in lines:
                    if not any(other or r == robot or robot is None or r is None for _, r, _ in have):
                        who = f"{a.name} robot {robot}" if robot else a.name
                        raise LogError(f"{ach_id} is listed for {who}, but it counts only while {c.row.id} holds, "
                                       f"which the log does not list for {who}")

    def _add_up(self) -> None:
        """Penalties that add up within the match (AddsUp, at this match level): from the count-th one a holder
        receives on, each is given as `becomes` instead."""
        for rule in self.s.of_type(AddsUp):
            if self.log.level not in rule.levels:
                continue
            for a in Alliance:
                out, seen = [], {}
                for pen, robot, n in self.pens[a]:
                    if pen.id != rule.penalty.id:
                        out.append((pen, robot, n))
                        continue
                    if rule.per is Per.EACH_TEAM and robot is None:
                        raise LogError(f"{pen.id}: give the robot whose team received it ({rule.id} counts each "
                                       f"team's own)")
                    key = robot if rule.per is Per.EACH_TEAM else None
                    keep = max(0, min(n, int(rule.count.si) - 1 - seen.get(key, 0)))
                    seen[key] = seen.get(key, 0) + n
                    out += [(pen, robot, keep)] if keep else []
                    if n > keep:
                        out.append((rule.becomes, key, n - keep))
                        who = f"robot {robot}'s team" if key else f"the {a.name} alliance"
                        self.store_notes[a].append(f"{rule.id}: {who} received {seen[key]} x {pen.id} this match; "
                                                   f"{n - keep} given as {rule.becomes.id}")
                self.pens[a] = out

    def disqualified_alliance(self, a: Alliance) -> bool:
        """In a playoff match, whether the alliance is disqualified: when both are, only the one the log names
        as first_disqualified."""
        if self.log.level is not MatchLevel.PLAYOFF or not self.disqualified(a):
            return False
        if not self.disqualified(self.other(a)):
            return True
        if isinstance(self.log.first_disqualified, Blank):
            raise LogError("both alliances are disqualified in this playoff match; say which came first "
                           "(MatchLog first_disqualified)")
        return self.log.first_disqualified is a

    def result(self, a: Alliance) -> Result:
        """By match points; in a playoff match a disqualified alliance loses."""
        if self.disqualified_alliance(a) or self.disqualified_alliance(self.other(a)):
            return Result.LOSS if self.disqualified_alliance(a) else Result.WIN
        mine, theirs = self.match_points(a), self.match_points(self.other(a))
        return Result.WIN if mine > theirs else Result.TIE if mine == theirs else Result.LOSS

    def _row(self, rid: str, cls: type):
        try:
            row = self.s.get(rid)
        except KeyError as e:
            raise LogError(str(e)) from None
        if not isinstance(row, cls):
            raise LogError(f"{rid} is a {type(row).__name__}, not a {cls.__name__}")
        return row

    def other(self, a: Alliance) -> Alliance:
        return Alliance.BLUE if a is Alliance.RED else Alliance.RED

    def instances(self, a: Alliance, award: Award) -> list[tuple[int | None, int]]:
        """(robot, count) pairs the award pays for, before ceilings. An observed award is 'used' (and so
        blocked by a gap) only when the log lists occurrences for it; a threshold is always worked out."""
        if self.log.level not in award.levels:
            return []
        ach = award.achievement
        if isinstance(ach.test, Observed):
            wanted = {p.id for p in award.during}
            found = [(r, n) for per, r, n in self.occ[a].get(ach.id, []) if per in wanted]
            if isinstance(award.each_beyond, Count):
                lines = [(r, n, c) for per, r, n, c in self.items.get((a, ach.id), []) if per in wanted]
                if any(c is None for _, _, c in lines):
                    raise LogError(f"{ach.id}: {award.id} pays once per counted item beyond "
                                   f"{award.each_beyond.si}; give how many were counted (Happened.counted)")
                found = [(r, n * (c - int(award.each_beyond.si))) for r, n, c in lines if c > award.each_beyond.si]
            if found:
                self._touch(award)
            return found
        self._touch(award)
        n = self.times(a, ach)
        return [(None, n)] if n else []

    def paid(self, a: Alliance, award: Award) -> list[tuple[int | None, int]]:
        """(robot, count) pairs after count ceilings. Ceilings keep the most valuable occurrences."""
        key = (a, award.id)
        if key not in self.capped:
            self.capped[key] = self.instances(a, award)
            for cap in sorted(self.s.of_type(Cap), key=lambda c: isinstance(c.each_copy_of, Blank)):
                if isinstance(cap.most, Count) and award in cap.over:
                    self._apply_count_cap(a, cap)
        return self.capped[key]

    def _apply_count_cap(self, a: Alliance, cap: Cap) -> None:
        units, each_copy = [], not isinstance(cap.each_copy_of, Blank)
        for aw in sorted(cap.over, key=lambda x: -x.value.si):
            if each_copy:
                units += [(aw.id, r, c) for r, c in self._copy_units(a, aw)]
                continue
            got = self.capped.get((a, aw.id))
            got = self.instances(a, aw) if got is None else got
            units += [(aw.id, r, None) for r, n in got for _ in range(n)]
        if units:
            self._touch(cap)
        limit, kept, used = cap.most.si, {}, {}
        for aw_id, r, c in units:
            scope = (r if cap.per is CapScope.EACH_ROBOT else None, c)
            used[scope] = used.get(scope, 0) + 1
            if used[scope] <= limit:
                kept.setdefault(aw_id, []).append((r, c))
        for aw in cap.over:
            got = kept.get(aw.id, [])
            self.capped[(a, aw.id)] = [(r, sum(1 for x, _ in got if x == r)) for r in dict.fromkeys(x for x, _ in got)]
            if each_copy:
                self.copy_kept[(a, aw.id)] = got
        for (r, c), n in used.items():
            if each_copy and n > limit:
                self.store_notes[a].append(f"{cap.id}: copy {c} of {cap.each_copy_of.id} holds {n}"
                                           + (f" for robot {r}" if r else "") + f"; {int(limit)} paid (Cap.each_copy_of)")

    def _copy_units(self, a: Alliance, award: Award) -> list[tuple[int | None, int]]:
        """(robot, copy) for each occurrence an award pays, by the log's copies; after an earlier ceiling in each
        copy, what it kept."""
        if (a, award.id) in self.copy_kept:
            return self.copy_kept[(a, award.id)]
        if self.log.level not in award.levels:
            return []
        wanted = {p.id for p in award.during}
        return [(r, c) for per, r, n, c in self.copied.get((a, award.achievement.id), []) if per in wanted
                for _ in range(n)]

    def amount(self, a: Alliance, award: Award):
        total = sum(n for _, n in self.paid(a, award))
        return award.value * total

    def reached(self, a: Alliance, ach: Achievement) -> bool:
        key = ("reached", a, ach.id)
        if key in self.memo:
            return self.memo[key]
        self.memo[key] = False
        self._touch(ach)
        if ach.id in self.occ[a]:
            self.memo[key] = True
            return True
        t = ach.test
        if isinstance(t, CountAtLeast):
            ok = self.times(a, ach) >= 1
        elif isinstance(t, PointsAtLeast):
            ok = sum((self.amount(a, aw) for aw in t.sums), Points(0)).si >= self._threshold(a, t)
        elif isinstance(t, Result):
            ok = self.result(a) is t
        else:
            ok = False
        self.memo[key] = ok
        return ok

    def times(self, a: Alliance, ach: Achievement) -> int:
        """How many times a threshold or result occurs: 1 once reached; for a CountAtLeast with `each`, once per
        entry that reaches it; a threshold the log lists, its listed count."""
        key = ("times", a, ach.id)
        if key in self.memo:
            return self.memo[key]
        self.memo[key] = 0
        t = ach.test
        if ach.id in self.occ[a]:
            n = sum(k for _, _, k in self.occ[a][ach.id])
        elif isinstance(t, CountAtLeast):
            sides = [a] if t.whose is Whose.OWN else [a, self.other(a)]
            groups = [(x,) for x in t.counts] if t.each else [t.counts]
            n = sum(all(self._count(side, g) >= self._threshold(side, t) for side in sides) for g in groups)
        else:
            n = 1 if self.reached(a, ach) else 0
        self.memo[key] = n
        return n

    def _count(self, a: Alliance, items: tuple) -> int:
        """An Award counts its achievement's occurrences credited to its periods; an Achievement, all of them."""
        total = 0
        for item in items:
            ach = item.achievement if isinstance(item, Award) else item
            wanted = {p.id for p in item.during} if isinstance(item, Award) else None
            if isinstance(ach.test, Observed):
                total += sum(n for per, _, n in self.occ[a].get(ach.id, []) if wanted is None or per in wanted)
            else:
                total += self.times(a, ach)
        return total

    def _threshold(self, a: Alliance, t: CountAtLeast | PointsAtLeast) -> int | float:
        """The last other threshold that applies, else at_least. A threshold that cannot be told (no event named
        while one differs by event, or not stated at this event) makes the score incomplete."""
        chosen = t.at_least
        for other in t.instead:
            if other.events and not self.events:
                return self._cannot(t, "the log names no kind of event (MatchLog.events), and this threshold "
                                       "differs by kind of event")
            if at_events(other.events, tuple(self.events)) and all(self.reached(a, x) for x in other.if_reached):
                chosen = other.at_least
        if isinstance(chosen, Blank):
            return self._cannot(t, "the sources do not state this threshold at this kind of event")
        return chosen.si

    def _cannot(self, t: CountAtLeast | PointsAtLeast, why: str) -> float:
        owner = next(x for x in self.s.of_type(Achievement) if x.test is t)
        self.incomplete.add(owner.id)
        self.why[owner.id] = why
        return float("inf")

    def match_points(self, a: Alliance) -> Points:
        key = ("points", a)
        if key in self.memo:
            return self.memo[key]
        self.memo[key] = Points(0)
        total = sum((self.amount(a, aw) for aw in self.s.of_type(Award) if isinstance(aw.value, Points)), Points(0))
        total = self._cap_total(a, total, Points)
        total += sum((pen.points_to_opponent * n for pen, _, n in self.pens[self.other(a)]), Points(0))
        if self.disqualified_alliance(a):
            total = Points(0)
        self.memo[key] = total
        return total

    def _cap_total(self, a: Alliance, total, kind):
        for cap in self.s.of_type(Cap):
            if type(cap.most) is kind:
                group = sum((self.amount(a, aw) for aw in cap.over), kind(0))
                if group.si:
                    self._touch(cap)
                if group > cap.most:
                    total -= group - cap.most
                    self.cap_lines.setdefault(a, {})[cap.id] = (cap.label, cap.most - group)
        return total

    def disqualified(self, a: Alliance) -> set[int | None]:
        return {r for pen, r, _ in self.pens[a] if pen.effect is PenaltyEffect.DISQUALIFIED}

    def alliance(self, a: Alliance) -> AllianceScore:
        pts = self.match_points(a)
        rp = sum((self.amount(a, aw) for aw in self.s.of_type(Award) if isinstance(aw.value, RankingPoints)),
                 RankingPoints(0))
        rp = self._cap_total(a, rp, RankingPoints)
        credit = sum((self.amount(a, aw) for aw in self.s.of_type(Award) if isinstance(aw.value, OtherCredit)),
                     OtherCredit(0))
        credit = self._cap_total(a, credit, OtherCredit)
        dq = self.disqualified(a)
        teams = {n: (RankingPoints(0) if n in dq or None in dq else rp) for n in range(1, self.robots + 1)}
        lines = [(aw.id, aw.label, self.amount(a, aw)) for aw in self.s.of_type(Award) if self.paid(a, aw)]
        lines += [(pen.id, f"{pen.label} given to {self.other(a).name}", pen.points_to_opponent * n)
                  for pen, _, n in self.pens[self.other(a)] if pen.points_to_opponent.si]
        lines += [(cid, f"ceiling: {label}", cut) for cid, (label, cut) in self.cap_lines.get(a, {}).items()]
        reached = [x.id for x in self.s.of_type(Achievement) if not isinstance(x.test, Observed) and self.reached(a, x)]
        notes = [f"robot {r}'s team is disqualified" for r in sorted(r for r in dq if r)]
        notes += self.store_notes[a]
        notes += [f"{_holder(r)} received {n} x {pen.id} ({pen.effect.name})"
                  for pen, r, n in self.pens[a] if not pen.points_to_opponent.si]
        if self.log.level is MatchLevel.QUALIFICATION and dq:
            notes.append("disqualified teams get 0 match points and 0 ranking points; the alliance score stands")
        return AllianceScore(a, pts, rp, teams, credit, self.result(a), lines, reached, notes)


def _holder(robot: int | None) -> str:
    return f"robot {robot}'s team" if robot else "the alliance"


def unscorable(season: Season, bad_ids: set[str]) -> set[str]:
    """These rows, every threshold that counts, sums or waits on one of them (through awards too), and every
    observed achievement whose definition names one of them (a state it needs)."""
    bad, changed = set(bad_ids), True
    while changed:
        changed = False
        for ach in season.of_type(Achievement):
            t, deps = ach.test, set()
            if isinstance(t, (CountAtLeast, PointsAtLeast)):
                deps = {x.id for o in t.instead for x in o.if_reached}
                items = t.sums if isinstance(t, PointsAtLeast) else t.counts
                deps |= {y for x in items for y in ((x.id, x.achievement.id) if isinstance(x, Award) else (x.id,))}
            elif isinstance(t, Observed):  # the states its definition names: a paid state needs them
                deps = {x.id for x in references(t) if isinstance(x, Achievement)}
            if ach.id not in bad and deps & bad:
                bad.add(ach.id)
                changed = True
    return bad


def touched_kinds(season: Season, bad_ids: set[str], level: MatchLevel | None = None) -> set[type]:
    """The kinds of total (Points, RankingPoints, OtherCredit) that rows which cannot be scored reach: through the
    awards that pay them at this match level, the thresholds that count them, ceilings and penalties. Anything
    else: Points."""
    bad = unscorable(season, bad_ids)
    kinds = {type(aw.value) for aw in season.of_type(Award) if (aw.id in bad or aw.achievement.id in bad)
             and (level is None or level in aw.levels)}
    for rid in bad_ids:
        row = season.get(rid)
        if isinstance(row, Cap):
            kinds |= {type(aw.value) for aw in row.over} if isinstance(row.most, Count) else {type(row.most)}
        elif not isinstance(row, (Award, Achievement)):
            kinds.add(Points)
    return kinds


def told(season: Season, row_id: str, bad: set[str]) -> bool:
    """Whether a result line can still be given: an award that reaches no row that cannot be scored."""
    row = season.get(row_id)
    return isinstance(row, Award) and row.id not in bad and row.achievement.id not in bad


def score(season: Season, log: MatchLog) -> MatchScore:
    """Score one match. Gives no numbers when a row this log uses is touched by a gap or an unresolved
    dispute: an achievement or penalty the log lists, an award that pays for it, a threshold, or a ceiling
    that has something to limit. A gap on awards the log never earns does not stop the score."""
    sc = _Scorer(season, log)
    results = {a: sc.alliance(a) for a in Alliance}
    name = season.release.name if season.release else "(unreleased season file)"
    if sc.incomplete:
        notes = []
        for rid in sorted(sc.incomplete):
            why = [g.id for g in season.of_type(Gap) if rid in {r.id for r in g.touches}]
            why += [d.id for d in season.of_type(Dispute) if d.about.id == rid and d.treatment is Treatment.UNRESOLVED
                    and d.id not in season.settled]
            notes.append(f"{rid} (touched by {', '.join(why)})" if why else f"{rid} ({sc.why.get(rid, '')})")
        kinds, bad = touched_kinds(season, sc.incomplete, log.level), unscorable(season, sc.incomplete)
        if Points in kinds:
            return MatchScore(name, log.level, {}, notes)
        untold = [w for k, w in ((RankingPoints, "ranking points"), (OtherCredit, "other credit")) if k in kinds]
        for r in results.values():  # a total that cannot be told is never given as a number
            if RankingPoints in kinds:
                r.ranking_points, r.team_ranking_points = None, {}
            if OtherCredit in kinds:
                r.other_credit = None
            r.lines = [x for x in r.lines if type(x[2]) not in kinds or told(season, x[0], bad)]
        return MatchScore(name, log.level, results, notes, untold)
    return MatchScore(name, log.level, results, [])

