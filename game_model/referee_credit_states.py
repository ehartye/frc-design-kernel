"""State-check, credit accounting, and match-log serialization mixin for referee Credits."""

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


class CreditStateMixin:
    """State check scheduling, prerequisite gating, and match-log output for Credits."""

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
