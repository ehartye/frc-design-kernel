"""Follow one timed state through a worked case: `python -m game_model timeline FILE STATE [CASE.json]`.

The case says, step by step, which of the state's own conditions hold (officials see places and contact; this
reads none) and whose movement brought each step about. The state's typed definition then decides when an
occurrence begins, runs, pauses, resumes and ends (`explain Observed.begun_by`, `explain Pause`), how long its
count is, and when a DURATION Limit on it is broken. Writers use it to test a form against a timeline they
worked by hand from the manual; readers to ask "is this a violation?".
"""

import json
from dataclasses import dataclass, field as dc_field
from fractions import Fraction
from pathlib import Path

from .base import Checked, record
from .quantities import Duration, Instant
from .rules import Limit
from .scoring import Achievement, Observed, unwrap
from .season import Season
from .sizes import Dimension
from .vocab import Edges, Measure, Nature, Tested, Unbounded


@record
class Step(Checked):
    """One stretch of a worked case (`timeline`): from its moment to the next step's, these facts of the state's
    definition hold and no others."""
    at: Instant = dc_field(doc="When the stretch begins, in seconds on the match clock (or any clock: only "
                               "differences matter).")
    holds: tuple[str, ...] = dc_field(doc="Names of the state's facts that hold during the stretch, as `timeline "
                                          "FILE STATE` lists them ('begun_by.1', 'pauses.1.on_any.1'); every "
                                          "other fact does not hold.")
    moved: tuple[Tested, ...] = dc_field(
        doc="Whose movement brought about the change at this step's start: Tested.ACTOR (the one in the state), "
            "Tested.OTHER_ROBOT, both, or empty (no one: something else changed). A Pause with a mover resumes "
            "only at a step its mover moved to bring about.", default=())


@record
class Timeline(Checked):
    """A worked case for one timed state (`timeline FILE STATE CASE.json`). As JSON: {"state": "ach.pin", "end":
    12, "steps": [{"at": 0, "holds": ["begun_by.1"], "moved": ["ACTOR"]}, {"at": "3.5", "holds": ["pauses.1.on_any.1"],
    "moved": ["ACTOR"]}]}; times are integers, decimals or fractions ("7/2"), read exactly."""
    state: str = dc_field(doc="Id of the Achievement followed: an observed STATE.")
    steps: tuple[Step, ...] = dc_field(doc="The stretches in time order, the first at the case's start.")
    end: Instant = dc_field(doc="When the last stretch ends, in seconds on the same clock.")


def read_timeline(path: str | Path) -> Timeline:
    """A worked case from a JSON file (the form is in Timeline's meaning)."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    at = lambda x: Instant(Fraction(str(x)))
    return Timeline(state=raw.get("state", ""), end=at(raw["end"]), steps=tuple(
        Step(at=at(s["at"]), holds=tuple(s.get("holds", ())), moved=tuple(Tested[m] for m in s.get("moved", ())))
        for s in raw["steps"]))


def facts(test: Observed) -> dict[str, object]:
    """Every fact of a state's definition, by the name a case uses: field, then position from 1."""
    out: dict[str, object] = {}
    for name in ("begun_by", "conditions", "ended_by"):
        out.update({f"{name}.{i}": c for i, c in enumerate(getattr(test, name), 1)})
    for k, p in enumerate(test.pauses, 1):
        out.update({f"pauses.{k}.on_any.{i}": c for i, c in enumerate(p.on_any, 1)})
        out.update({f"pauses.{k}.resumed_by.{i}": c for i, c in enumerate(p.resumed_by, 1)})
    return out


def describe(c: object) -> str:
    """One condition in short words: its kind, who is tested, and what it names."""
    names = lambda xs: ", ".join(getattr(unwrap(x), "id", getattr(x, "name", str(x))) for x in xs)
    kind = type(c).__name__
    if kind == "InState":
        what = getattr(c.state, "id", None) or getattr(unwrap(c.state), "id", "ThisState")
        return f"InState {c.robot.name} {'in' if c.holds else 'not in'} {what}"
    if kind == "Touches":
        return f"Touches {c.robot.name} {'touches' if c.touching else 'touches none of'} {names(c.things) or 'anything'}"
    if kind == "InZone":
        return f"InZone {c.robot.name} {c.test.name} {names(c.zones)}"
    if kind == "AnyOf":
        return "AnyOf (holds when one holds): " + " | ".join(describe(x) for x in c.cases)
    return f"Measured {c.measure.name} of {c.subject.id} {c.least!r} to {c.most!r}"


def _plain_gap(season: Season, state: Achievement) -> Fraction | None:
    """The state's TIME_BETWEEN Dimension (the longest pause of its conditions), in seconds, or None."""
    for d in season.of_type(Dimension):
        if d.of is state and d.measure is Measure.TIME_BETWEEN:
            v = d.value.most if isinstance(d.value.most, Duration) else d.value.nominal
            return v.si if isinstance(v, Duration) else None
    return None


@dataclass
class _Run:
    """Where the state is in the case."""
    occurrence: int = 0
    active: bool = False
    count: Fraction = Fraction(0)
    pauses: dict[int, Fraction] = dc_field(default_factory=dict)
    held: dict[int, Fraction] = dc_field(default_factory=dict)
    was_on: dict[int, bool] = dc_field(default_factory=dict)
    plain_since: Fraction | None = None
    lines: list[str] = dc_field(default_factory=list)
    counts: list[Fraction] = dc_field(default_factory=list)


def _end(run: _Run, at: Fraction, why: str) -> None:
    run.lines.append(f"  t={_s(at)}  ENDED ({why}); occurrence {run.occurrence} counted {_s(run.count)} s")
    run.counts.append(run.count)
    run.active, run.pauses, run.held, run.plain_since = False, {}, {}, None


def _s(x: Fraction) -> str:
    return str(float(x)) if x.denominator in (1, 2, 4, 5, 8, 10, 20, 25, 50, 100) else str(x)


def _expired(run: _Run, test: Observed, gap: Fraction | None, now: Fraction) -> tuple[Fraction, str] | None:
    """The first moment before `now` at which a pause outlasted its end, or None."""
    ends = [(start + p.ends_after.si, f"pause {k} lasted more than {_s(p.ends_after.si)} s")
            for k, start in run.pauses.items() for p in (test.pauses[k - 1],) if isinstance(p.ends_after, Duration)]
    ends += [(start + p.ends_after_held.si, f"pause {k}'s on_any held more than {_s(p.ends_after_held.si)} s")
             for k, start in run.held.items() for p in (test.pauses[k - 1],) if isinstance(p.ends_after_held, Duration)]
    if run.plain_since is not None and gap is not None:
        ends.append((run.plain_since + gap, f"its conditions failed for more than {_s(gap)} s (TIME_BETWEEN)"))
    ends = [e for e in ends if e[0] < now]
    return min(ends) if ends else None


def _step(run: _Run, test: Observed, gap: Fraction | None, t0: Fraction, on: set[str], moved: tuple) -> None:
    """The state at the start of one stretch: ends, resumptions, new pauses, beginnings."""
    if run.active and (hit := _expired(run, test, gap, t0)):
        _end(run, *hit)
    if run.active and any(f"ended_by.{i}" in on for i in range(1, len(test.ended_by) + 1)):
        _end(run, t0, "ended_by")
    holds = lambda prefix, n: all(f"{prefix}.{i}" in on for i in range(1, n + 1))
    if not run.active:
        starts = holds("begun_by", len(test.begun_by)) if test.begun_by else holds("conditions", len(test.conditions))
        if starts and not any(f"ended_by.{i}" in on for i in range(1, len(test.ended_by) + 1)):
            run.occurrence += 1
            run.active, run.count, run.was_on = True, Fraction(0), {}
            run.lines.append(f"  t={_s(t0)}  BEGINS occurrence {run.occurrence}")
    if not run.active:
        return
    for k, p in enumerate(test.pauses, 1):
        on_now = any(f"pauses.{k}.on_any.{i}" in on for i in range(1, len(p.on_any) + 1))
        if not on_now:
            run.held.pop(k, None)
        if k in run.pauses:
            back = (holds(f"pauses.{k}.resumed_by", len(p.resumed_by)) if p.resumed_by else not on_now)
            if back and (not isinstance(p.mover, Tested) or p.mover in moved):
                del run.pauses[k]
                run.held.pop(k, None)
                run.lines.append(f"  t={_s(t0)}  pause {k} resumed")
            elif back:
                run.lines.append(f"  t={_s(t0)}  pause {k} stays on: the change was not {p.mover.name}'s movement")
        elif on_now and not run.was_on.get(k, False):
            run.pauses[k] = t0
            run.lines.append(f"  t={_s(t0)}  pause {k} begins")
        if on_now and k in run.pauses:
            run.held.setdefault(k, t0)
        run.was_on[k] = on_now
    plain_ok = holds("conditions", len(test.conditions))
    if plain_ok:
        run.plain_since = None
    elif run.plain_since is None:
        if not test.begun_by and gap is None:
            _end(run, t0, "its conditions no longer hold")
            return
        run.plain_since = t0


def follow(season: Season, case: Timeline) -> str:
    """The state's occurrences and count through the case, and each DURATION Limit on it broken or not."""
    state = season.get(case.state)
    test = state.test if isinstance(state, Achievement) else None
    if not isinstance(test, Observed) or test.nature is not Nature.STATE or test.ever_in \
            or isinstance(test.decided_at, Instant):
        raise ValueError(f"{case.state}: `timeline` follows an observed STATE that runs and pauses (no ever_in, no "
                         f"decided_at: those hold to the end once they hold)")
    names = facts(test)
    unknown = sorted({n for s in case.steps for n in s.holds} - set(names))
    if unknown:
        raise ValueError(f"facts {unknown} are not in {case.state}'s definition; `timeline FILE {case.state}` lists them")
    times = [s.at.si for s in case.steps] + [case.end.si]
    if times != sorted(times) or len(set(times)) != len(times):
        raise ValueError("steps must be in time order, each after the one before, and end after the last")
    gap, run = _plain_gap(season, state), _Run()
    limits = [x for x in season.of_type(Limit) if unwrap(x.subject) is state and x.measure is Measure.DURATION
              and isinstance(x.most, Duration)]
    broken: dict[str, list[str]] = {x.id: [] for x in limits}
    for s, t1 in zip(case.steps, times[1:]):
        t0 = s.at.si
        on = {n for n, c in names.items() if any(c == names[h] for h in s.holds)}  # the same condition twice
        _step(run, test, gap, t0, on, s.moved)
        running = run.active and not run.pauses and run.plain_since is None
        if running:
            before, run.count = run.count, run.count + (t1 - t0)
            for x in limits:
                over = run.count > x.most.si if x.edges is Edges.ALLOWED else run.count >= x.most.si
                was = before > x.most.si if x.edges is Edges.ALLOWED else before >= x.most.si
                if over and not was:
                    broken[x.id].append(f"broken at t={_s(t0 + x.most.si - before)} in occurrence {run.occurrence}")
        mode = "RUNNING" if running else "PAUSED" if run.active else "not in the state"
        run.lines.append(f"  {_s(t0)}-{_s(t1)} s  {mode}, count {_s(run.count)} s"
                         + (f"  [holds: {', '.join(s.holds) or 'nothing'}]"))
    if run.active and (hit := _expired(run, test, gap, case.end.si)):
        _end(run, *hit)
    if run.active:
        run.counts.append(run.count)
    out = [f"{state.id} through the case ({len(case.steps)} steps, to t={_s(case.end.si)}):", *run.lines,
           "Occurrences: " + (", ".join(f"{i} counted {_s(c)} s" for i, c in enumerate(run.counts, 1)) or "none")]
    for x in limits:
        edge = "more than" if x.edges is Edges.ALLOWED else "at least"
        out.append(f"{x.id} (DURATION, broken at {edge} {_s(x.most.si)} s): "
                   + ("; ".join(broken[x.id]) if broken[x.id] else "not broken"))
    out.append("The case's facts are yours to judge (places, contact, who moved); the counting is the rows'.")
    return "\n".join(out)


def fact_list(season: Season, state_id: str) -> str:
    """The facts a case names for one state, and a case to copy."""
    state = season.get(state_id)
    if not isinstance(state, Achievement) or not isinstance(state.test, Observed):
        raise ValueError(f"{state_id} is not an observed Achievement")
    names = facts(state.test)
    lines = [f"Facts of {state_id} (a step's `holds` lists those that hold; `explain Timeline` for the form):"]
    lines += [f"  {n:<26} {describe(c)}" for n, c in names.items()]
    for k, p in enumerate(state.test.pauses, 1):
        lines.append(f"  pause {k}: resumes {'when its resumed_by facts hold' if p.resumed_by else 'when none of its on_any holds'}"
                     + (f", only by {p.mover.name}'s movement" if isinstance(p.mover, Tested) else "")
                     + (f"; ends the occurrence after {_s(p.ends_after.si)} s" if p.ends_after is not Unbounded.UNBOUNDED
                        else "; its length never ends it")
                     + (f"; ends it once on_any has held {_s(p.ends_after_held.si)} s without a break"
                        if p.ends_after_held is not Unbounded.UNBOUNDED else ""))
    first = next(iter(names), "")
    lines.append('Case: {"state": "%s", "end": 10, "steps": [{"at": 0, "holds": ["%s"], "moved": ["ACTOR"]}, '
                 '{"at": 4, "holds": [], "moved": ["OTHER_ROBOT"]}]}' % (state_id, first))
    return "\n".join(lines)
