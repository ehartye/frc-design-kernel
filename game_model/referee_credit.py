"""What the referee credits: field events matched to the scoring events they are (by the places and pieces an
event achievement involves, whose copy, its conditions and its time), each credited to a period by its Award's
crediting event; states found at their Award's check, or at any moment; and the match log `score` pays."""

from dataclasses import dataclass
from fractions import Fraction

from .field import CheckedAt, CountedUntil, Period, Piece, Thing, Zone
from .quantities import Count, Instant
from .referee_facts import FALSE, Facts, V, Who, all_of, allowed, any_of, unknown
from .referee_index import Index
from .referee_passage import Passages
from .referee_states import EPS, StateBook, Undecided, judged
from .referee_stores import StoreBook
from .referee_world import Event, World, key_text
from .scoring import Achievement, Award, Copy, CreditLead, InState, Measured, Observed, PiecePassage, unwrap
from .vocab import Actor, Alliance, Belonging, Blank, Groups, MatchLevel, Nature, Tested, ThingKind
from .vocab_select import CreditEvent

NA = Blank.NOT_APPLICABLE


def _narrowest(periods: list) -> Period | None:
    return min(periods, key=lambda p: (p.end.si - p.start.si, p.start.si), default=None)


def _event_grace(award: Award, number):
    """The extra time after each credit period, measured from the last period's end.

    Event matching uses the running float clock. Planning uses the typed fractions before converting to seconds.
    """
    return max(0, number(award.assessed.until.si) - max(number(p.end.si) for p in award.during))


def _competition_winners(candidates: list, at: float) -> list:
    highest = max(c.priority(at) for c in candidates)
    return [c for c in candidates if c.priority(at) == highest]


@dataclass(slots=True)
class EventCredit:
    achievement: Achievement
    alliance: Alliance | None
    robot: str | None
    period: Period
    value: V

    def priority(self, at: float) -> tuple[bool, float]:
        """An active period wins over grace. Of grace periods, the last to end wins."""
        active = float(self.period.start) <= at < float(self.period.end)
        return active, 0.0 if active else float(self.period.end)


class Credits:
    """The occurrences credited so far, the field events seen, and the Award checks still to come."""

    def __init__(self, ix: Index, level: MatchLevel, facts: Facts, book: StateBook, undecided: Undecided) -> None:
        self.ix, self.level, self.facts, self.book, self.undecided = ix, level, facts, book, undecided
        self.lines: dict = {}
        self.checked_at: dict = {}
        self.rest_checks: dict = {}
        self.lead_states = tuple(state for state in ix.states if isinstance(state.test.credit_lead, CreditLead))
        self.credit_leads: list[dict] = []
        self.seen: list = []
        self.pending: list | None = None
        self.paid: set = set()
        self.passages = Passages(ix)
        self.stores = StoreBook(ix)

    def awards(self, achievement_id: str) -> list[Award]:
        return [aw for aw in self.ix.awards.get(achievement_id, []) if self.level in aw.levels]

    def observation_times(self) -> set[float]:
        """Award boundaries and assessments for this match level, including grace after each credit period."""
        times = set()
        for achievement_id in self.ix.awards:
            for award in self.awards(achievement_id):
                assessed = award.assessed
                times.update(float(t) for p in award.during for t in (p.start, p.end))
                if isinstance(assessed, CheckedAt):
                    times.add(float(assessed.at))
                    if isinstance(assessed.rest_from, Instant):
                        times.add(float(assessed.rest_from))
                    if isinstance(assessed.reached_by, Instant):
                        times.add(float(assessed.reached_by))
                else:
                    times.add(float(assessed.until))
                    grace = _event_grace(award, Fraction)
                    times.update(float(p.end.si + grace) for p in award.during)
        return times

    def rest_schedule(self) -> list[dict]:
        """Windows where an observed full roster can trigger an award check."""
        return [{"award": aw.id, "from": float(aw.assessed.rest_from), "deadline": float(aw.assessed.at)}
                for achievement_id in self.ix.awards for aw in self.awards(achievement_id)
                if isinstance(aw.assessed, CheckedAt) and isinstance(aw.assessed.rest_from, Instant)]

    def add(self, ach: Achievement, alliance: Alliance, robot: str | None, period: Period, v: V,
            copy: int | None = None, counted: int | None = None, copies: tuple = (), count: int = 1,
            holder: tuple | None = None) -> None:
        """Count occurrences under one log line: (achievement, alliance, robot, period, copy, counted, copies), and
        whether they rest on asserted facts and on an officials' call."""
        key = (ach.id, alliance.name, robot, period.id, copy, counted, tuple(copies), v.asserted, v.call, holder)
        self.lines[key] = self.lines.get(key, 0) + count

    # ---- field events

    def event_period(self, ach: Achievement, t: float) -> Period | None:
        """The period an event is credited to: the narrowest credit period of its Awards holding its moment; else one
        that ended within its Award's grace (CountedUntil.until less the end of the Award's last period, after each
        of its periods), the latest; else none, so an event in no period an Award pays is not credited. An
        achievement no Award pays at this level is credited to its stated window or the phase holding its moment."""
        awards = self.awards(ach.id)
        if not awards:
            return _narrowest([p for p in ach.test.when if float(p.start.si) <= t < float(p.end.si)]) or self.ix.phase_at(t)
        inside = _narrowest([p for aw in awards for p in aw.during if float(p.start.si) <= t < float(p.end.si)])
        if inside is not None:
            return inside
        late = []
        for aw in awards:
            if isinstance(aw.assessed, CountedUntil) and aw.during:
                grace = _event_grace(aw, float)
                late += [p for p in aw.during if float(p.end.si) <= t <= float(p.end.si) + grace + EPS]
        return max(late, key=lambda p: p.end.si) if late else None

    def lead_schedule(self) -> list[dict]:
        return [{"state": state.id, "at": float(state.test.decided_at),
                 "achievement": state.test.credit_lead.achievement.id, "period": state.test.credit_lead.period.id}
                for state in self.lead_states]

    def active_windows(self, state_id: str) -> list[dict]:
        """Active award periods for the lead's scoring family, apart from grace and physical eligibility."""
        state = next(row for row in self.lead_states if row.id == state_id)
        source = state.test.credit_lead.achievement
        family = {a.competition for a in self.awards(source.id) if isinstance(a.competition, str)}
        out = []
        for ach_id in self.ix.awards:
            for aw in self.awards(ach_id):
                if aw.achievement is not source and aw.competition not in family:
                    continue
                test = aw.achievement.test
                conditions = test.conditions
                modeled = aw.achievement.actor is Actor.ALLIANCE and all(
                    isinstance(c, InState) and c.row is state and c.robot is Tested.ACTOR for c in conditions)
                for period in aw.during:
                    first = max(period.start, state.test.decided_at) if modeled and conditions else period.start
                    for within in test.when or (period,):
                        start, end = max(first, within.start), min(period.end, within.end)
                        if start >= end:
                            continue
                        for alliance in (Alliance.BLUE, Alliance.RED):
                            who = Who("alliance", alliance.name, alliance)
                            eligible = all_of([self.facts.condition(c, who, float(start)) for c in conditions]) if modeled else None
                            out.append({"award": aw.id, "period": period.id, "alliance": alliance.name,
                                        "start": float(start), "end": float(end),
                                        "eligible": eligible.holds if eligible is not None else None})
        return sorted(out, key=lambda row: (row["start"], row["end"], row["alliance"], row["award"]))

    def forecast_event_credit(self, state_id: str, alliance: Alliance, at: float) -> dict:
        """Read timing for a qualifying event of the lead's source, conditional on its physical facts."""
        state = next(row for row in self.lead_states if row.id == state_id)
        source = state.test.credit_lead.achievement
        groups = {a.competition for a in self.awards(source.id) if isinstance(a.competition, str)}
        lead = next((r["alliance"] for r in self.credit_leads
                     if r["state"] == state_id and r["at"] <= at), None)
        routine, competition = [], {}
        uncertain = False
        for ident in self.ix.events:
            scoped = [aw for aw in self.awards(ident.id) if ident is source or aw.competition in groups]
            if not scoped or (ident.test.when and not self.ix.in_times(ident.test.when, at, False)):
                continue
            period = self.event_period(ident, at)
            awards = [aw for aw in self.awards(ident.id) if period in aw.during]
            if not any(aw in scoped for aw in awards):
                continue
            test = ident.test
            same_event = (ident.actor is Actor.ALLIANCE and test.involves == source.test.involves
                          and test.passage == source.test.passage)
            known = same_event and all(isinstance(c, InState) and c.state is state and c.robot is Tested.ACTOR
                                       for c in test.conditions)
            if known and test.conditions and lead is None:
                known = False
            eligible = all((lead == alliance.name) == c.holds for c in test.conditions) if known else None
            if eligible is False:
                continue
            group = (next((aw.competition for aw in awards if isinstance(aw.competition, str)), None)
                     if isinstance(test.passage, PiecePassage) else None)
            if group is None:
                if eligible is True:
                    routine.extend(aw.id for aw in awards)
                else:
                    uncertain = True
            else:
                condition = V(eligible if len(awards) == 1 else None)
                choice = EventCredit(ident, alliance, None, period, condition)
                competition.setdefault(group, []).append((choice, awards[0]))
        for options in competition.values():
            winners = _competition_winners([c for c, _ in options], at)
            if len(winners) == 1 and winners[0].value.holds is True:
                routine.append(next(aw.id for c, aw in options if c is winners[0]))
            else:
                uncertain = True
        return {"eligible": True if routine else None if uncertain else False, "awards": sorted(routine)}

    def _decide_leads(self, world: World, through: float) -> list[dict]:
        """Latch decisions before any event at or after their source clock boundary."""
        changes = []
        done = {row["state"] for row in self.credit_leads}
        for state in self.lead_states:
            at = float(state.test.decided_at)
            if state.id in done or through < at:
                continue
            lead = state.test.credit_lead
            counts = {"BLUE": 0, "RED": 0}
            for (achievement, alliance, _, period, *_), count in self.lines.items():
                if achievement == lead.achievement.id and period == lead.period.id:
                    counts[alliance] += count
            if counts["BLUE"] == counts["RED"]:
                winner = world.tie_breaks.get(state.id)
                basis = "TIE_BREAK" if winner is not None else "MISSING_TIE_BREAK"
            else:
                winner = Alliance[max(counts, key=counts.get)]
                basis = "CREDIT"
            self.credit_leads.append({"state": state.id, "at": at, "achievement": lead.achievement.id,
                                      "period": lead.period.id, "counts": counts,
                                      "alliance": winner.name if winner is not None else None, "basis": basis})
            if winner is not None:
                changes.extend(self.book.credit_leader(state, winner, at))
            else:
                self.undecided.add(state.id, "both alliances", "tie break",
                                   unknown("the field-system tie-break result"), at)
        return changes

    def events(self, world: World, t: float) -> list[dict]:
        """Credit this tick's field events; the state changes they make (a state ended by a count of them)."""
        changes = []
        for _, e in sorted(enumerate(world.events), key=lambda pair: (pair[1].at, pair[0])):
            if len(self.credit_leads) < len(self.lead_states):
                changes.extend(self._decide_leads(world, e.at))
            self.passages.observe(e, world)
            credited, counts = [], []
            for c in self._event_credits(e, world, t):
                ach, alliance, robot = c.achievement, c.alliance, c.robot
                if not self.stores.can_credit(ach.id, alliance.name, robot):
                    continue
                self.stores.record_credit(ach.id, alliance.name, robot)
                self.add(ach, alliance, robot if ach.actor is Actor.ROBOT else None, c.period, c.value,
                         self._copy(ach, e))
                credited.append(ach.id)
                if ach.id in self.ix.ends_by_count:
                    counts.append((ach, alliance.name, robot))
            for ach, alliance_name, robot in counts:
                changes += self.book.counted(ach, alliance_name, robot, e.at)
            seen = {"at": round(e.at, 6), "key": e.key, "piece": e.piece, "robot": e.robot, "credited": credited}
            if e.person is not None:
                seen["person"] = e.person
            if e.direction is not None:
                seen.update(at=e.at, direction=e.direction.name)
            if e.entry is not None:
                seen.update(at=e.at, entry={"key": e.entry.key, "at": e.entry.at})
            self.seen.append(seen)
        if self.passages.recent:
            self.passages.settle(world)
        if len(self.credit_leads) < len(self.lead_states):
            changes.extend(self._decide_leads(world, t))
        return changes

    def _event_credits(self, e: Event, world: World, t: float) -> list[EventCredit]:
        routine, competition, completed = [], {}, []
        for ach in self.ix.events:
            passage = ach.test.passage
            entry = self.passages.earlier(passage, e, world) if isinstance(passage, PiecePassage) else None
            if isinstance(entry, V):
                if entry.holds is None:
                    self.undecided.add(ach.id, e.key, "passage", entry, t)
                continue
            period = self.event_period(ach, e.at) if entry is not None else None
            awards = [aw for aw in self.awards(ach.id) if period in aw.during] if period is not None else []
            group = next((aw.competition for aw in awards if isinstance(aw.competition, str)), None)
            if entry is not None:
                scopes = self._passage_scopes(ach, awards)
                if scopes <= entry.counted:
                    continue
                completed.append((entry, scopes))
            found = self._event(ach, e, world, entry.event if entry is not None else None)
            if isinstance(found, V):
                if found.holds is None:
                    self.undecided.add(ach.id, e.key, "involves", found, t)
                    if group is not None:
                        competition.setdefault(group, []).append(EventCredit(ach, None, None, period, found))
                continue
            if entry is None:
                period = self.event_period(ach, e.at)
            for alliance, robot, fit in found:
                who = Who("robot", robot, alliance, robot) if ach.actor is Actor.ROBOT else Who(
                    "alliance", alliance.name, alliance)
                value = all_of([self.facts.condition(c, who, e.at) for c in ach.test.conditions])
                if value.holds is None:
                    self.undecided.add(ach.id, who.name, "conditions", value, t)
                if value.holds is False or period is None:
                    continue
                value = V(value.holds, True, value.missing, fit.call or value.call)
                if group is None:
                    if value.holds is True:
                        routine.append(EventCredit(ach, alliance, robot, period, value))
                else:
                    if len(awards) != 1:
                        value = unknown("one award for this achievement and credit period")
                        self.undecided.add(ach.id, e.key, "competition", value, t)
                    competition.setdefault(group, []).append(EventCredit(ach, alliance, robot, period, value))
        for entry, scopes in completed:
            entry.counted.update(scopes)
        for group, candidates in competition.items():
            winners = _competition_winners(candidates, e.at)
            if len(winners) == 1:
                if winners[0].value.holds is True:
                    routine.extend(winners)
            else:
                for credit in winners:
                    self.undecided.add(credit.achievement.id, e.key, "competition",
                                       unknown(f"one highest-priority award in {group}"), t)
        return routine

    def _passage_scopes(self, ach: Achievement, available: list[Award]) -> set[tuple[str, str]]:
        """A count consumes its competition group or independent achievement, even during an inactive period."""
        independent = ("achievement", ach.id)
        return {("competition", aw.competition) if isinstance(aw.competition, str) else independent
                for aw in (available or self.awards(ach.id))} or {independent}

    def _copy(self, ach: Achievement, e: Event) -> int | None:
        whole = self.ix.copy_of.get(ach.id)
        return e.copy if whole is not None and whole in self.ix.wholes.get(e.of, ()) else None

    def _event(self, ach: Achievement, e: Event, world: World, entry: Event | None):
        """The credited (alliance, robot, fit) before the conditions, or a false or undecided fit."""
        test = ach.test
        if test.when and not self.ix.in_times(test.when, e.at, False):
            return FALSE
        wholes = self.ix.wholes.get(e.of, frozenset())
        places = [x for x in test.involves if self.ix.is_place(unwrap(x))]
        if entry is None and not any(self.ix.places(unwrap(x)) & wholes for x in places):
            return FALSE
        robot = world.robots.get(e.robot) if e.robot else None
        if ach.actor is Actor.ROBOT and robot is None:
            return unknown(f"the robot that made {e.key} happen (FieldEvent.robot)")
        options = [robot.alliance] if ach.actor is Actor.ROBOT else [Alliance.BLUE, Alliance.RED]
        answers = {a: self._fits(test, e, a, entry) for a in options}
        fits = [a for a, v in answers.items() if v.holds is True]
        if len(fits) == 2:
            if robot is None:
                return unknown(f"which alliance {e.key} is credited to (FieldEvent.robot)")
            fits = [robot.alliance]
        if not fits:
            return any_of(list(answers.values()))
        return [(a, e.robot, answers[a]) for a in fits]

    def _fits(self, test: Observed, e: Event, a: Alliance, entry: Event | None) -> V:
        """Whether the event fits the achievement's places, pieces and robots as alliance a's."""
        out = []
        if entry is not None:
            for place, crossing in ((test.passage.entry, entry), (test.passage.detector, e)):
                side = place.side if isinstance(place, Copy) else None
                out.append(V(crossing.alliance in allowed(side, a, unwrap(place).belongs)))
        for x in test.involves:
            row, side = unwrap(x), x.side if isinstance(x, Copy) else None
            if isinstance(row, Achievement) and row.actor is Actor.PIECE:
                views = [v for v in allowed(side, a, 1) if v is not NA] if side else [a]
                out.append(FALSE if e.piece is None else any_of(
                    [self.facts.piece_state(row, e.piece, v, e.robot, at=e.at) for v in views]))
            elif isinstance(row, Piece) or row.id in self.ix.piece_groups:
                p = e.piece_facts
                out.append(V(p is not None and row.id in self.ix.kinds.get(p.kind, ())
                             and p.alliance in allowed(side, a, row.belongs)))
            elif isinstance(row, Thing) and row.kind is ThingKind.ROBOT:
                r = self.facts.world.robots.get(e.robot) if e.robot else None
                out.append(unknown(f"the robot of {e.key}") if r is None else V(r.alliance in allowed(side, a, 1)))
            elif self.ix.is_place(row) and self.ix.places(row) & self.ix.wholes.get(e.of, frozenset()):
                out.append(V(e.alliance in allowed(side, a, row.belongs)))
        return all_of(out) if out else FALSE

    # ---- states at their checks

    def _setup(self, world: World) -> None:
        self.pending = []
        for state in self.ix.states:
            if state.actor not in (Actor.ROBOT, Actor.ALLIANCE):
                continue
            for aw in self.awards(state.id):
                if hasattr(aw.assessed, "any_moment"):
                    self.pending += [(aw, state, who) for who in self.book.holders(state, world)]

    def moments(self, world: World, t: float) -> None:
        """Credit states counted at any moment of their periods (CheckedAt.any_moment) that hold now."""
        if self.pending is None:
            self._setup(world)
        for aw, state, who in self.pending:
            if aw.assessed.any_moment and t <= float(aw.assessed.at.si) + EPS:
                tr = self.book.tracks.get((state.id, who.name))
                period = _narrowest([p for p in aw.during if float(p.start.si) <= t < float(p.end.si)])
                if tr is not None and tr.value.holds is True and period is not None:
                    self._state_credit(state, who, period, tr.value, tr.lines)

    def checks(self, t: float, inclusive: bool, full_roster_at_rest: bool = False) -> None:
        """Check due states. A rest observation applies after this tick updates the state."""
        if self.pending is None:
            return
        keep = []
        for item in self.pending:
            aw, state, who = item
            assessed = aw.assessed
            deadline = float(assessed.at)
            rest_configured = isinstance(assessed.rest_from, Instant)
            early = (inclusive and full_roster_at_rest and rest_configured
                     and float(assessed.rest_from) <= t < deadline - EPS)
            if not (early or deadline < t - EPS or (inclusive and deadline <= t + EPS)):
                keep.append(item)
            elif not assessed.any_moment:
                at = Fraction(str(t)) if early else assessed.at.si
                if rest_configured:
                    self.rest_checks.setdefault(aw.id, {"award": aw.id, "at": float(at),
                                                        "basis": "REST" if early else "DEADLINE"})
                self._check(aw, state, who, at)
        self.pending = keep

    def _check(self, aw, state: Achievement, who: Who, at: Fraction) -> None:
        tr = self.book.tracks.get((state.id, who.name))
        v = tr.value if tr is not None else FALSE
        if v.holds is None and judged(state):
            self.undecided.add(state.id, who.name, "definition", v, float(at))
        if v.holds is not True or not tr.begins:
            return
        if aw.credit_event is not CreditEvent.REACHED:
            self._credit_at(aw, state, who, at, tr.begins[-1], v, tr.lines)
        elif tr.first_copy:
            for line in tr.lines or ():
                self._credit_at(aw, state, who, at, tr.first_copy[line["holder"]], v, [line], line["holder"])
        elif tr.first_claim:
            count = tr.lines[0]["count"] if tr.lines else 1
            previous = 0
            for reached, begun in tr.first_claim:
                n = min(count, reached) - previous
                self._credit_at(aw, state, who, at, begun, v, [{"count": n}], (reached,))
                if reached >= count:
                    break
                previous = reached
        else:
            self._credit_at(aw, state, who, at, tr.begins[-1], v, tr.lines)

    def _credit_at(self, aw, state, who, check_at: Fraction, begun, v, lines, holder=None) -> None:
        if isinstance(aw.assessed.reached_by, Blank) is False and begun > float(aw.assessed.reached_by.si) + EPS:
            return
        if aw.credit_event is CreditEvent.REACHED:
            period = _narrowest([p for p in aw.during if float(p.start.si) <= begun < float(p.end.si)])
        else:
            at = float(check_at)
            period = _narrowest([p for p in aw.during if float(p.start.si) <= at <= float(p.end.si)]) or max(
                aw.during, key=lambda p: p.end.si)
        if period is not None:
            self._state_credit(state, who, period, v, lines, holder, check_at=check_at)

    def _state_credit(self, state: Achievement, who: Who, period: Period, v: V, lines: list | None,
                      holder: tuple | None = None, *, check_at=None) -> None:
        """Credit a state once per holder and period: once, or as its lines say (one per copy it is counted in, a
        run's copies, a count the officials called)."""
        key = (state.id, who.name, period.id, holder)
        if key in self.paid:
            return
        self.paid.add(key)
        group = next((c.groups for c in getattr(state.test, "conditions", ()) if isinstance(c, Measured)
                      and c.groups is not Groups.WHOLE), None)
        beyond = any(isinstance(aw.each_beyond, Count) for aw in self.ix.awards.get(state.id, []))
        robot = who.name if state.actor is Actor.ROBOT else None
        for line in lines or [{"count": 1}]:
            source = V(True, v.asserted or line.get("asserted", False), (), v.call or line.get("call", False))
            if check_at is not None:
                credit = state.id, who.alliance.name, robot, period.id, source.asserted, source.call
                self.checked_at.setdefault(credit, set()).add(check_at)
            self.add(state, who.alliance, robot, period, source,
                     copy=line.get("copy") if state.id in self.ix.copy_of else None,
                     counted=line.get("counted") if group is Groups.SETS or beyond else None,
                     copies=tuple(line.get("copies", ())) if group is Groups.RUNS else (), count=line["count"],
                     holder=line.get("holder") if group in (Groups.RUNS, Groups.SETS) else None)

    def finish(self, last: float) -> None:
        """Complete fixed checks. A rest-window award needs its rest observation or deadline."""
        if self.pending is not None:
            remaining = []
            for item in self.pending:
                aw, _, who = item
                assessed = aw.assessed
                if isinstance(assessed.rest_from, Instant) and last < float(assessed.at) - EPS:
                    self.undecided.add(aw.id, who.name, "assessment",
                                       unknown("a full-roster rest observation or the award's deadline"), last)
                else:
                    remaining.append(item)
            self.pending = remaining
        self.checks(float("inf"), True)
        self._needed()

    def _needed(self) -> None:
        """List the states a credited achievement needs (InState holds True), and those a threshold counts, as the
        match log must (`score` refuses an occurrence whose needed state it does not list): each occurrence under
        the period it began in."""
        wanted = []
        for ach_id, alliance, robot, *_ in self.lines:
            wanted.extend(self._prerequisites(self.ix.season.get(ach_id), Alliance[alliance], robot))
        for state in self.ix.states:
            if state.id in self.ix.counted:
                wanted.extend((state, h, self._holder_alliance(state, h)) for sid, h in self.book.tracks
                              if sid == state.id)
        listed = {(k[0], k[2] or k[1]) for k in self.lines}
        while wanted:
            state, holder, alliance = wanted.pop()
            tr = self.book.tracks.get((state.id, holder))
            if tr is None or not tr.begins or (state.id, holder) in listed or state.test.nature is not Nature.STATE:
                continue
            listed.add((state.id, holder))
            robot = holder if state.actor is Actor.ROBOT else None
            for begun in tr.begins:
                period = _narrowest([p for p in state.test.when if float(p.start.si) <= begun < float(p.end.si)]) \
                    or self.ix.phase_at(begun) or self.ix.phases[0]
                self.add(state, alliance, robot, period,
                         V(True, tr.asserted, (), tr.call), count=(tr.called_counts or {}).get(begun, 1))
            wanted.extend(self._prerequisites(state, alliance, robot))

    def _holder_alliance(self, state: Achievement, holder: str) -> Alliance:
        if state.actor is Actor.ROBOT:
            return self.facts.world.robots[holder].alliance
        if state.actor is Actor.ELEMENT:
            return Alliance.__members__.get(holder.split(" ")[1].upper(), Alliance.BLUE)
        return Alliance[holder]

    def _prerequisites(self, ach: Achievement, alliance: Alliance, robot: str | None):
        for c in getattr(ach.test, "conditions", ()):
            if not isinstance(c, InState) or not c.holds or c.row is None:
                continue
            state, side = c.row, c.state.side if isinstance(c.state, Copy) else None
            if state.actor is Actor.ELEMENT:
                for key in self.ix.element_keys(state):
                    belongs = Belonging.SHARED if key[1] is NA else Belonging.EACH_ALLIANCE
                    if key[1] in allowed(side, alliance, belongs):
                        yield state, key_text(*key), alliance if key[1] is NA else key[1]
            elif state.actor in (Actor.ALLIANCE, Actor.ROBOT):
                for a in allowed(side, alliance, 1):
                    if a is not NA:
                        yield state, a.name if state.actor is Actor.ALLIANCE else robot, a

    # ---- outputs

    def credits(self) -> list[dict]:
        out: dict = {}
        for k, n in self.lines.items():
            key = (k[0], k[1], k[2], k[3], k[7], k[8])
            out[key] = out.get(key, 0) + n
        result = []
        for k, n in sorted(out.items(), key=lambda x: tuple(str(v) for v in x[0])):
            credit = {"achievement": k[0], "alliance": k[1], "robot": k[2], "period": k[3], "count": n,
                      "asserted": k[4], "officials_call": k[5]}
            if k in self.checked_at:
                credit["checks"] = [int(at) if at.denominator == 1 else str(at) for at in sorted(self.checked_at[k])]
            result.append(credit)
        return result

    def log_json(self, level: MatchLevel, events: tuple, penalties: list, world: World) -> dict:
        """The match log in `score`'s own form (`explain MatchLog`)."""
        alliances = []
        for a in (Alliance.RED, Alliance.BLUE):
            lines: dict = {}
            for (ach, alliance, robot, period, copy, counted, copies, _, _, holder), n in self.lines.items():
                if alliance == a.name:
                    key = (ach, period, world.robots[robot].slot if robot else None, copy, counted, copies, holder)
                    lines[key] = lines.get(key, 0) + n
            happened = [{"achievement": k[0], "period": k[1], "robot": k[2], "count": n,
                         **({"copy": k[3]} if k[3] is not None else {}),
                         **({"counted": k[4]} if k[4] is not None else {}),
                         **({"copies": list(k[5])} if k[5] else {})}
                        for k, n in sorted(lines.items(), key=lambda x: tuple(str(v) for v in x[0]))]
            given: dict = {}
            for p in penalties:
                if p["alliance"] == a.name:
                    key = (p["penalty"], p["robot"])
                    given[key] = given.get(key, 0) + p["count"]
            alliances.append({"alliance": a.name, "happened": happened,
                              "penalties": [{"penalty": k[0], "robot": k[1], "count": n}
                                            for k, n in sorted(given.items(), key=lambda x: (x[0][0], str(x[0][1])))]})
        return {"level": level.name, "events": list(events), "alliances": alliances}
