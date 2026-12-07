"""The states the referee holds, tick by tick, for every robot, alliance and field element: each state's occurrences
begin, pause, resume and end by the semantics `timeline` follows (begun_by, Pause, ended_by, TIME_BETWEEN), end after a
DURATION Dimension of the state or an OCCURRENCES Dimension counted within it, count on after an end for a GRACE
Dimension, hold from their first moment (ever_in) or from a moment (decided_at), and only in their `when`."""

from dataclasses import dataclass, field

from .field import ThisState
from .referee_facts import FALSE, PAIRS, Facts, V, Who, all_of, unknown
from .referee_index import Index, exact
from .referee_world import World, key_text
from .scoring import Achievement, CreditLead, Touches, acts_on
from .timeline import _end, _expired, _Run, _step
from .quantities import Instant
from .vocab import Actor, Alliance, Judge, Side, Tested

EPS = 1e-9


def judged(state: Achievement) -> bool:
    """A state whose definition holds no typed condition: its judge decides it, the referee cannot."""
    return not isinstance(state.test.credit_lead, CreditLead) and not state.test.defining


def names_itself(state: Achievement) -> bool:
    """A state whose definition names others in it (ThisState in a Touches): worked as a fixed point."""
    return any(isinstance(x, ThisState) for c in state.test.defining if isinstance(c, Touches)
               for x in c.things + c.excludes + c.via)


@dataclass
class Track:
    """One state of one holder: its run (timeline's), this tick's answer, and its occurrences."""
    run: _Run = field(default_factory=_Run)
    value: V = FALSE
    status: str = "out"
    begins: list = field(default_factory=list)
    active_from: float | None = None
    assertion: tuple[float, bool] | None = None
    ended_at: float | None = None
    end_reason: str = ""
    latched: V | None = None
    asserted: bool = False
    tally: int = 0
    call: bool = False
    lines: list | None = None
    first_copy: dict | None = None
    first_claim: list | None = None
    called_counts: dict | None = None


class Undecided:
    """The typed tests not decided, by test, holder, fact and missing fact, with when and how often."""

    def __init__(self) -> None:
        self.found: dict = {}

    def add(self, test: str, holder: str, fact: str, v: V, t: float) -> None:
        for missing in v.missing:
            entry = self.found.setdefault((test, holder, fact, missing), [t, t, 0, None])
            entry[1] = t
            if entry[3] != t:
                entry[2], entry[3] = entry[2] + 1, t

    def entries(self) -> list[dict]:
        return [{"test": k[0], "holder": k[1], "fact": k[2], "missing": k[3], "first": round(v[0], 6),
                 "last": round(v[1], 6), "ticks": v[2]} for k, v in sorted(self.found.items())]


class StateBook:
    """Every state's track, the state timeline, and the answers InState reads (`book(state, holder, at)`)."""

    def __init__(self, ix: Index, undecided: Undecided) -> None:
        self.ix, self.undecided = ix, undecided
        self.tracks: dict = {}
        self.timeline: list = []
        self.prev_t: float | None = None
        self.world: World | None = None
        self.now = 0.0
        self.exact_now = exact(0.0)
        self.before_tick: dict = {}

    def __call__(self, row: Achievement, holder: str, at: float | None) -> V:
        """Whether a holder is in a state this tick; with `at`, as an achievement's condition reads it at that moment:
        also while an occurrence ended at this tick still ran, and within the state's GRACE after it ended."""
        key = row.id, holder
        tr = self.tracks.get(key)
        if isinstance(row.test.credit_lead, CreditLead):
            at = self.now if at is None else at
            if tr is None or at < float(row.test.decided_at):
                return unknown(f"{row.id}: the credit-lead state has no decision at this time")
            return tr.value
        if tr is None:
            return FALSE
        if at is None:
            return tr.value
        if tr.assertion is not None and row.test.when and at < self.now - EPS:
            return self._windowed_assertion(row, key, tr, at)
        if tr.value.holds is True:
            if tr.active_from is None or at >= tr.active_from - EPS:
                return tr.value
            before = self.before_tick.get(key, (FALSE, None))[0]
            if tr.ended_at is None or at < tr.ended_at - EPS:
                return before
            return V(self._in_grace(row, tr, at), before.asserted, (), before.call)
        if tr.assertion is not None and at < tr.assertion[0] - EPS:
            return self.before_tick.get(key, (FALSE, None))[0]
        if tr.status == "paused" and at < self.now - EPS:
            return self.before_tick.get(key, (FALSE, None))[0]
        if tr.ended_at is None or not tr.begins:
            return tr.value
        since = at - tr.ended_at
        if tr.begins[-1] - EPS <= at and since < -EPS:
            return self.before_tick.get(key, (FALSE, None))[0]
        if self._in_grace(row, tr, at):
            return V(True, tr.asserted, (), tr.call)
        return tr.value

    def _windowed_assertion(self, row: Achievement, key: tuple, tr: Track, at: float) -> V:
        """The applicable call inside an event's own window, including a window batched across both edges."""
        before, older = self.before_tick.get(key, (FALSE, None))
        assertion = tr.assertion if at >= tr.assertion[0] - EPS else older
        if assertion is None or at < assertion[0] - EPS:
            return before
        if tr.ended_at is not None and at >= tr.ended_at - EPS:
            if self._in_grace(row, tr, at):
                return V(True, tr.asserted, (), tr.call)
            if tr.end_reason == "OCCURRENCES" and assertion[0] <= tr.ended_at and not tr.value.holds:
                return V(False, True, (), tr.call)
        return V(assertion[1] and self.ix.in_times(row.test.when, at, False), True, (), tr.call)

    def _window(self, when: tuple, at: float) -> tuple[float, float] | None:
        """The continuous interval that contains this time, joining adjacent or overlapping periods."""
        start = end = None
        for left, right in sorted(self.ix.span[p.id] for p in when):
            if left > at:
                break
            if end is not None and left <= end:
                end = max(end, right)
            else:
                start, end = left, right
        return (start, end) if end is not None and at < end else None

    def _in_grace(self, row: Achievement, tr: Track, at: float) -> bool:
        since = at - tr.ended_at
        return any(seconds is not None and -EPS <= since <= seconds + EPS and reference in (None, tr.end_reason)
                   for seconds, reference in self.ix.grace.get(row.id, ()))

    def track(self, row: Achievement, holder: str) -> float | None:
        """How long the holder's current occurrence of a state has run, unpaused, or None when it is not in one."""
        tr = self.tracks.get((row.id, holder))
        return float(tr.run.count) if tr is not None and tr.run.active else None

    def holders(self, state: Achievement, world: World, robots: list | None = None) -> list[Who]:
        """Who can hold a state: robots by alliance and slot (`robots`: that order, when already sorted)."""
        if state.actor is Actor.ROBOT:
            if robots is None:
                robots = sorted(world.robots.items(), key=lambda x: (x[1].alliance.name, x[1].slot))
            return [Who("robot", n, r.alliance, n, state=state.id) for n, r in robots]
        if state.actor is Actor.ALLIANCE:
            return [Who("alliance", a.name, a, state=state.id) for a in (Alliance.BLUE, Alliance.RED)]
        return [Who("element", key_text(*k), k[1], state=state.id) for k in self.ix.element_keys(state)]

    def tick(self, facts_now: Facts, world: World, t: float, first: bool) -> list[dict]:
        """Advance every state to this tick; the changes, in order."""
        changes: list[dict] = []
        self.now, self.exact_now, self.world = t, exact(t), world
        self.before_tick = ({k: (tr.value, tr.assertion) for k, tr in self.tracks.items()}
                            if any(e.at < t for e in world.events) else {})
        robots = sorted(world.robots.items(), key=lambda x: (x[1].alliance.name, x[1].slot))
        for state in self.ix.states:
            if isinstance(state.test.credit_lead, CreditLead):
                continue
            whos = self.holders(state, world, robots)
            if state.actor is Actor.ROBOT and acts_on(state, Side.ANY):
                for who in whos:
                    self._track(state, who).value = unknown(PAIRS)
                continue
            if judged(state):
                for who in whos:
                    changes += self._asserted(state, who, world.asserted.get((state.id, who.name)))
                continue
            if names_itself(state):
                self._fixed_point(facts_now, state, whos)
            named, alone = self.ix.facts[state.id], not names_itself(state)
            for who in whos:
                work = lambda: {name: facts_now.condition(c, who, t if condition else None) for name, c, condition in named}
                values = facts_now.carried(("state", state.id, who.name), work) if alone else work()
                tr = self._track(state, who)
                changes += self._advance(state, who, tr, values, t, world)
                tr.lines = facts_now.multi.pop((state.id, who.name), None) if tr.status == "running" else None
                if tr.lines and state.id in self.ix.reached_states:
                    if tr.first_copy is None:
                        tr.first_copy = {}
                    for line in tr.lines:
                        tr.first_copy.setdefault(line["holder"], t)
        self.prev_t = t
        self.timeline += changes
        return changes

    def credit_leader(self, state: Achievement, winner: Alliance, at: float) -> list[dict]:
        """Record the field-system state derived from this match's native credit."""
        out = []
        for who in self.holders(state, self.world):
            tr = self._track(state, who)
            if who.alliance is winner:
                tr.value = V(True)
                tr.status = "running"
                tr.begins.append(at)
                tr.active_from = at
                out.append(self._change(state, who, "BEGIN", at))
            else:
                tr.value = FALSE
        self.timeline.extend(out)
        return out

    def _asserted(self, state: Achievement, who: Who, found: tuple | None) -> list[dict]:
        """A state with no typed condition: as the engine last asserted it (asserted), in the season's own time: not
        before its `decided_at` (an earlier assertion takes effect then) and only in its `when`; else undecided."""
        tr, test, t = self._track(state, who), state.test, self.now
        if found is None and state.id not in self.world.called:
            tr.value = unknown(f"{state.id}: its definition holds no typed condition (its judge decides; the engine "
                               f"may assert it for the field system or the officials: `explain StateFact`)")
            return []
        holds, at, count = found or (False, self.world.called[state.id], 1)
        tr.call = test.judged_by is Judge.OFFICIALS
        tr.lines = [{"count": count}] if count != 1 else None
        decided = float(test.decided_at.si) if isinstance(test.decided_at, Instant) else None
        start = at if decided is None else max(at, decided)
        tr.assertion = start, holds
        window = self._window(test.when, t) if test.when else None
        now = holds and t >= start - EPS and (not test.when or window is not None)
        out = []
        if now and tr.status != "running":
            begun = max(start, window[0]) if window else start
            tr.begins.append(begun)
            tr.active_from = begun
            tr.status, tr.asserted = "running", True
            out.append(self._change(state, who, "BEGIN", begun))
        elif not now and tr.status == "running":
            prior_window = self._window(test.when, self.prev_t) if test.when and self.prev_t is not None else None
            ended = at if not holds else prior_window[1] if prior_window else t
            out.append(self._ended(state, who, tr, ended, "asserted"))
        if now and (count != 1 or tr.called_counts is not None):
            if tr.called_counts is None:
                tr.called_counts = {}
            tr.called_counts[tr.begins[-1]] = count
        if now and state.id in self.ix.reached_states:
            if tr.first_claim is None:
                tr.first_claim = []
            # A count without named places keeps its first claims when the total drops and then recovers.
            if not tr.first_claim or count > tr.first_claim[-1][0]:
                tr.first_claim.append((count, start))
        tr.value = V(now, True, (), tr.call)
        return out

    def asserted_piece(self, state: Achievement, piece: str, at: float | None = None) -> V:
        """The applicable call about a piece at the event or snapshot time."""
        at = self.now if at is None else at
        key = state.id, piece
        found = self.world.asserted.get(key) if self.world is not None else None
        if found is not None and found[1] > at + EPS:
            found = self.world.previous_piece_calls.get(key)
        first_call = self.world.called.get(state.id) if self.world is not None else None
        if first_call is None or first_call > at + EPS:
            return unknown(f"{state.id}: its definition holds no typed condition (its judge decides; the engine may "
                           f"assert it: `explain StateFact`)")
        test = state.test
        decided = float(test.decided_at.si) if isinstance(test.decided_at, Instant) else None
        timely = (decided is None or at >= decided - EPS) and (
            not test.when or self.ix.in_times(test.when, at, False))
        holds = found is not None and found[0] and found[1] <= at + EPS
        return V(holds and timely, True, (), test.judged_by is Judge.OFFICIALS)

    def _track(self, state: Achievement, who: Who) -> Track:
        key = state.id, who.name
        tr = self.tracks.get(key)
        if tr is None:
            tr = self.tracks[key] = Track()
        return tr

    def _fixed_point(self, facts_now: Facts, state: Achievement, whos: list[Who]) -> None:
        """'Touching only ... and others that are themselves in it': the largest set of robots each of which meets
        the state's conditions with the others of the set (each Who gets the set as `this`)."""
        assumed = frozenset(w.name for w in whos)
        for _ in range(len(whos) + 1):
            for w in whos:
                w.this = assumed
            held = frozenset(w.name for w in whos if all_of(
                [facts_now.condition(c, w, None) for c in state.test.conditions]).holds is True)
            if held == assumed:
                break
            assumed = held
        for w in whos:
            w.this = assumed

    def _change(self, state: Achievement, who: Who, change: str, at: float) -> dict:
        return {"state": state.id, "holder": who.name, "change": change, "at": round(at, 6)}

    def _latched(self, state: Achievement, who: Who, tr: Track, values: dict, t: float) -> list[dict]:
        """ever_in and decided_at: once decided, held to the end of the match."""
        test, out = state.test, []
        if tr.latched is None:
            conds = all_of([v for n, v in values.items() if n.startswith("conditions")])
            if test.ever_in:
                if self.ix.in_times(test.ever_in, t, False) and conds.holds is True:
                    tr.latched = conds
                tr.value = tr.latched or (conds if conds.holds is None and self.ix.in_times(test.ever_in, t, False)
                                          else FALSE)
            elif t >= float(test.decided_at.si) - EPS:
                tr.latched = conds
                tr.value = conds
            if tr.latched is not None and tr.latched.holds is True:
                tr.begins.append(t)
                tr.active_from = t
                tr.asserted, tr.call = tr.latched.asserted, tr.latched.call
                out.append(self._change(state, who, "BEGIN", t))
        if tr.latched is not None and tr.latched.holds is None:
            self.undecided.add(state.id, who.name, "conditions", tr.latched, t)
        return out

    def _advance(self, state: Achievement, who: Who, tr: Track, values: dict, t: float, world: World) -> list[dict]:
        test = state.test
        if test.ever_in or isinstance(test.decided_at, Instant):
            return self._latched(state, who, tr, values, t)
        out, run = [], tr.run
        if test.when and not self.ix.in_times(test.when, t, False):
            values = {n: FALSE for n in values}
        on = {n for n, v in values.items() if v.holds is True}
        out += self._count(state, who, tr)
        now = self.exact_now
        if run.active and (hit := _expired(run, test, self.ix.gap[state.id], now)):
            _end(run, *hit)
            out.append(self._ended(state, who, tr, float(hit[0]), "expired"))
        occurrence, ended = run.occurrence, len(run.counts)
        if run.active or self.ix.starts[state.id] <= on:  # else timeline's step leaves a run that cannot begin as it is
            moved = (Tested.ACTOR,) if who.kind == "robot" and who.name in world.moved else ()
            _step(run, test, self.ix.gap[state.id], now, on, moved)
        if len(run.counts) > ended:
            out.append(self._ended(state, who, tr, t, "ended"))
        if run.occurrence > occurrence:
            tr.begins.append(t)
            tr.active_from = t
            tr.tally, tr.status = 0, "running"
            out.append(self._change(state, who, "BEGIN", t))
        status = "out" if not run.active else "running" if not run.pauses and run.plain_since is None else "paused"
        if {tr.status, status} == {"running", "paused"}:
            if status == "running":
                tr.active_from = t
            out.append(self._change(state, who, "PAUSE" if status == "paused" else "RESUME", t))
        tr.status = status
        tr.value = self._value(test, tr, values, on)
        if tr.value.holds is None:
            for name, v in values.items():
                if v.holds is None:
                    self.undecided.add(state.id, who.name, name, v, t)
        return out

    def _value(self, test, tr: Track, values: dict, on: set) -> V:
        if tr.status == "running":
            tr.asserted = any(values[n].asserted for n in on)
            tr.call = any(values[n].call for n in on)
            return V(True, tr.asserted, (), tr.call)
        starts = ("begun_by",) if test.begun_by and tr.status == "out" else ("conditions",) if tr.status == "out" \
            else tuple({n.split(".")[0] for n in values})
        lacking, asserted, called = [], False, False
        for name, value in values.items():
            if name.split(".")[0] in starts:
                if value.holds is None:
                    lacking.append(value)
                elif value.holds is False:
                    asserted, called = asserted or value.asserted, called or value.call
        return all_of(lacking) if lacking else V(False, asserted, (), called) if asserted or called else FALSE

    def _count(self, state: Achievement, who: Who, tr: Track) -> list[dict]:
        """Add the stretch since the last tick to a running occurrence; end it at its DURATION Dimension."""
        if tr.status != "running" or self.prev_t is None:
            return []
        before = tr.run.count
        tr.run.count = before + exact(self.now) - exact(self.prev_t)
        duration = self.ix.duration.get(state.id)
        if duration is not None and tr.run.count >= exact(duration):
            at = exact(self.prev_t) + exact(duration) - before
            tr.run.count = exact(duration)
            _end(tr.run, at, "its DURATION")
            return [self._ended(state, who, tr, float(at), "DURATION")]
        return []

    def _ended(self, state: Achievement, who: Who, tr: Track, at: float, reason: str) -> dict:
        tr.ended_at, tr.end_reason, tr.status = at, reason, "out"
        return self._change(state, who, "END", at)

    def counted(self, event: Achievement, alliance: str, robot: str | None, at: float) -> list[dict]:
        """An event credited to an alliance (and robot) counts toward each state an OCCURRENCES Dimension ends after
        so many of it, held by that alliance (or robot); the changes it makes (a state ended at the event's moment)."""
        out = []
        for state, most in self.ix.ends_by_count.get(event.id, []):
            holder = alliance if state.actor is Actor.ALLIANCE else robot
            tr = self.tracks.get((state.id, holder))
            if tr is None or tr.status != "running" or at < tr.begins[-1] - EPS:
                continue
            tr.tally += 1
            if tr.tally >= most:
                _end(tr.run, exact(at), "its OCCURRENCES")
                out.append(self._ended(state, Who("", holder, None), tr, at, "OCCURRENCES"))
                tr.value = FALSE
        self.timeline += out
        return out
