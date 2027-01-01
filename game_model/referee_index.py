"""What the referee reads from a season, worked out once per season (and per reading of an open dispute) and held
across matches: wholes and kinds, the states in the order they depend on each other, awards, the sizes that time a
state, the zones' geometry and the rules a match can break."""

from fractions import Fraction
import math

from . import plane
from .ceilings import Cap
from .field import Game, Period, Piece, Thing, Zone
from .geometry_types import GeometryKind, PlanPiece
from .quantities import Count, Duration, Instant, Length, Quantity
from .rules import Causes, Limit, Requirement
from .scoring import Achievement, Award, CountAtLeast, InState, Measured, Observed, WeightedCount, unwrap
from .season import Season
from .sizes import Dimension
from .timeline import _plain_gap, facts
from .vocab import (Actor, Alliance, Basis, Belonging, Blank, Judge, Measure, Must, Nature, PeriodKind, Side, Stage,
                    ThingKind, ZoneForm)
from .vocab_select import CreditEvent

NA = Blank.NOT_APPLICABLE
MATCH_TIMES = (Stage.WHOLE_MATCH, Stage.ALWAYS, Stage.MATCH_START)
"""Stages a match's snapshots can show; a rule held only at INSPECTION or AFTER_MATCH is not the referee's."""


def seconds(value: object) -> float | None:
    """A Duration's (or Band's most, else nominal) seconds as a float, or None."""
    for v in (getattr(value, "most", None), getattr(value, "nominal", None), value):
        if isinstance(v, Duration):
            return float(v.si)
    return None


def role_of(part: object) -> str | None:
    """The part role whose place a snapshot gives for this Thing: ROBOT for the robot's kind, else its first role,
    else the role of the first whole it is part of that lists one (a cover that is part of the bumpers: BUMPERS).
    None for a part no listed role reaches (an arm on the robot itself) and for a whole less some parts: neither has
    a footprint of its own."""
    if isinstance(part, Thing):
        if part.kind is ThingKind.ROBOT:
            return "ROBOT"
        if part.roles:
            return part.roles[0].name
        if not part.leaves_out:
            return next((r for w in part.part_of if isinstance(w, Thing) and w.kind is not ThingKind.ROBOT
                         for r in (role_of(w),) if r is not None), None)
    return None


def _depends(test: Observed) -> set[str]:
    """Ids of the states a state's definition reads (InState, Measured subjects)."""
    out = set()
    for c in test.defining:
        if isinstance(c, InState) and c.row is not None:
            out.add(c.row.id)
        if isinstance(c, Measured) and isinstance(c.subject, Achievement):
            out.add(c.subject.id)
    return out


def _ordered(states: list[Achievement]) -> list[Achievement]:
    """States after the states they read (a loop is broken in the season's order)."""
    by_id, done, out = {s.id: s for s in states}, set(), []

    def visit(s: Achievement, path: frozenset) -> None:
        if s.id in done or s.id in path:
            return
        for dep in sorted(_depends(s.test)):
            if dep in by_id:
                visit(by_id[dep], path | {s.id})
        done.add(s.id)
        out.append(s)
    for s in states:
        visit(s, frozenset())
    return out


def match_rule(row: Limit | Requirement) -> bool:
    """Whether a rule is the referee's: one broken during a match (its times are periods or match stages) that
    officials or the field system judge (a rule robot inspectors judge is `robot`'s, from claims)."""
    return row.judged_by is not Judge.INSPECTORS and any(isinstance(w, Period) or w in MATCH_TIMES for w in row.when)


def judged_requirement(row: Requirement) -> bool:
    """A Requirement officials judge: no typed demand, or an effect (Causes), or an allow-list."""
    return row.must is Must.ONLY_THESE or not row.demands or any(isinstance(d, Causes) for d in row.demands)


class Index:
    """The season as the referee reads it."""

    def __init__(self, season: Season, geometry: object) -> None:
        self.season, self.geometry = season, geometry
        game = season.of_type(Game)[0]
        self.robots_per_alliance = int(game.robots_per_alliance.si)
        self.match_end = float(game.match_end.si)
        self.periods = season.of_type(Period)
        self.phases = sorted((p for p in self.periods if p.kind is PeriodKind.PHASE), key=lambda p: p.start)
        self.start = float(self.phases[0].start.si) if self.phases else 0.0
        self.wholes = {r.id: self._wholes(r) for r in season if isinstance(r, (Thing, Zone))}
        self.kinds = {p.id: self._kinds(p) for p in season.of_type(Piece)}
        self.piece_groups = frozenset(g for kinds in self.kinds.values() for g in kinds)
        self._places: dict[str, frozenset] = {}
        self._element_keys: dict[str, list] = {}
        observed = [a for a in season.of_type(Achievement) if isinstance(a.test, Observed)]
        self.states = _ordered([a for a in observed if a.test.nature is Nature.STATE
                                and a.actor in (Actor.ROBOT, Actor.ALLIANCE, Actor.ELEMENT)])
        self.events = [a for a in observed if a.test.nature is Nature.EVENT and a.actor in (Actor.ROBOT, Actor.ALLIANCE)]
        self.awards: dict[str, list[Award]] = {}
        for aw in season.of_type(Award):
            self.awards.setdefault(aw.achievement.id, []).append(aw)
        dims = season.of_type(Dimension)
        self.duration = {d.of.id: seconds(d.value) for d in dims if d.measure is Measure.DURATION
                         and isinstance(d.of, Achievement)}
        self.grace: dict[str, list] = {}
        for d in dims:
            if d.measure is Measure.GRACE and isinstance(d.of, Achievement):
                ref = d.reference.measure.name if isinstance(d.reference, Dimension) else None
                self.grace.setdefault(d.of.id, []).append((seconds(d.value), ref))
        self.ends_by_count: dict[str, list] = {}
        for d in dims:
            ref = unwrap(d.reference)
            if d.measure is Measure.OCCURRENCES and isinstance(d.of, Achievement) and isinstance(ref, Achievement):
                most = d.value.most if isinstance(d.value.most, Count) else d.value.nominal
                if isinstance(most, Count):
                    self.ends_by_count.setdefault(d.of.id, []).append((ref, int(most.si)))
        self.gap = {s.id: _plain_gap(season, s) for s in self.states}
        self.copy_of = {aw.achievement.id: cap.each_copy_of.id for cap in season.of_type(Cap)
                        if not isinstance(cap.each_copy_of, Blank) for aw in cap.over}
        self.reached_states = {state for state, awards in self.awards.items()
                               if any(aw.credit_event is CreditEvent.REACHED for aw in awards)}
        self.counted = {raw.id for a in season.of_type(Achievement) if isinstance(a.test, CountAtLeast)
                        for x in a.test.counts for raw in (x.item if isinstance(x, WeightedCount) else x,)
                        if isinstance(raw, Achievement)}
        self.limits = [x for x in season.of_type(Limit) if match_rule(x)]
        self.requirements = [x for x in season.of_type(Requirement) if match_rule(x)]
        self.zone_items: dict[str, list] = {}
        for item in getattr(geometry, "items", ()):
            self.zone_items.setdefault(item.of, []).append(item)
        self._tables(season)

    def observation_times(self) -> set[float]:
        """Clock and period boundaries, and the instants when the rules fix a state."""
        times = {self.start, self.match_end}
        times.update(float(t) for p in self.periods for t in (p.start, p.end))
        times.update(float(a.test.decided_at) for a in self.season.of_type(Achievement)
                     if isinstance(a.test, Observed) and isinstance(a.test.decided_at, Instant))
        return times

    def _tables(self, season: Season) -> None:
        """What every tick reads, worked out once: each period's span in seconds, each state's facts by name, the
        rules a match can break that are decided (a Requirement officials judge is skipped), each Limit's measured
        bounds, what a piece state tests (and whether it is only asserted), and each zone's copies as ready outlines."""
        self.span = {p.id: (float(p.start.si), float(p.end.si)) for p in self.periods}
        self.facts = {s.id: [(name, c, name.startswith("conditions")) for name, c in facts(s.test).items()]
                      for s in self.states}
        self.starts = {s.id: frozenset(f"begun_by.{i}" for i in range(1, len(s.test.begun_by) + 1)) if s.test.begun_by
                       else frozenset(f"conditions.{i}" for i in range(1, len(s.test.conditions) + 1))
                       for s in self.states}
        self.rules = self.limits + [r for r in self.requirements if not judged_requirement(r)]
        self.bounds = {r.id: _bounds(r) for r in self.limits}
        self.piece_states = {}
        for a in season.of_type(Achievement):
            if a.actor is Actor.PIECE and isinstance(a.test, Observed):
                t = a.test
                kinds = frozenset(k.id for k in t.involves
                                  if isinstance(k, Piece) or (isinstance(k, Thing) and k.kind is ThingKind.GROUPING))
                momentary = t.conditions or not isinstance(t.person_custody, Blank)
                history = bool(t.begun_by or t.ever_in or not isinstance(t.decided_at, Blank) or not momentary)
                self.piece_states[a.id] = (kinds, not t.defining, history)
        self.outline = {id(p): plane.ready(p.plan) for items in self.zone_items.values() for i in items
                        for p in i.pieces + tuple(q for c in i.configurations for q in c.pieces)}
        self.zone_copies = {(z.id, id(side), id(a)): self.copies(z, side, a) for z in season.of_type(Zone)
                            for side in (None, *Side) for a in (Alliance.BLUE, Alliance.RED, NA)}

    def copies(self, zone: Zone, side: object, alliance: object) -> list | str:
        """[(item, (piece, outline) pairs or None when a setting picks them, tall)] of one zone's copies seen from
        an alliance, or the missing fact that keeps them from being tested (Facts answers it undecided)."""
        if self.geometry is None:
            return "the season's field geometry (it has none yet)"
        if zone.form is ZoneForm.PLANE:
            items = [i for i in self.zone_items.get(zone.id, []) if sees(side, alliance, zone.belongs, i.alliance)]
            out = []
            for item in items:
                if item.kind is GeometryKind.OPENING and len(item.outline) >= 2 and len(item.through) >= 2:
                    nx, ny = float(item.through[0]), float(item.through[1])
                    norm = math.hypot(nx, ny)
                    if norm > 1e-6:
                        ux, uy = nx / norm, ny / norm
                        tx, ty = -uy, ux
                        pts_xy = [(float(p[0]), float(p[1])) for p in item.outline]
                        ts = [p[0] * tx + p[1] * ty for p in pts_xy]
                        ss = [p[0] * ux + p[1] * uy for p in pts_xy]
                        t_lo, t_hi = min(ts), max(ts)
                        s0 = sum(ss) / len(ss)
                        if t_hi - t_lo > 1e-6:
                            zs = [float(p[2]) for p in item.outline if len(p) >= 3 and math.isfinite(float(p[2]))]
                            has_inf = any(len(p) >= 3 and not math.isfinite(float(p[2])) for p in item.outline)
                            z0 = min(zs) if zs else 0.0
                            z1 = float("inf") if has_inf else (max(zs) if zs else 0.0)
                            if math.isfinite(z1) and z1 - z0 <= 1e-6:
                                z0, z1 = 0.0, max(3.0, z1)
                            depth = 100.0
                            plan = (
                                (round(s0 * ux + t_lo * tx, 6), round(s0 * uy + t_lo * ty, 6)),
                                (round(s0 * ux + t_hi * tx, 6), round(s0 * uy + t_hi * ty, 6)),
                                (round((s0 + depth) * ux + t_hi * tx, 6), round((s0 + depth) * uy + t_hi * ty, 6)),
                                (round((s0 + depth) * ux + t_lo * tx, 6), round((s0 + depth) * uy + t_lo * ty, 6)),
                            )
                            pc = PlanPiece(plan=plan, band=(z0, z1))
                            out.append((item, ((pc, plane.ready(plan)),), self.tall(zone, (pc,))))
            if out:
                return out
            return f"a place relative to plane {zone.id} (reaching past it is a Limit's EXTENSION)"
        items = [i for i in self.zone_items.get(zone.id, []) if sees(side, alliance, zone.belongs, i.alliance)]
        if not items:
            return f"a geometry item for zone {zone.id}"
        out = []
        for item in items:
            if item.configurations:
                out.append((item, None, None))
            else:
                out.append((item, self.ready(item.pieces), self.tall(zone, item.pieces)))
        return out

    def ready(self, pieces: tuple) -> tuple:
        """(piece, ready outline) for each geometry piece."""
        return tuple((p, self.outline[id(p)]) for p in pieces)

    @staticmethod
    def tall(zone: Zone, pieces: tuple) -> bool:
        """Whether height counts in a zone: its row states a top, or a piece of it is raised."""
        return isinstance(zone.top, Length) or any(p.band[0] > 0 for p in pieces)

    def _wholes(self, row: Thing | Zone) -> frozenset[str]:
        out, todo = set(), [row]
        while todo:
            r = todo.pop()
            if r.id not in out:
                out.add(r.id)
                todo.extend(w for w in r.part_of if isinstance(w, (Thing, Zone)))
        return frozenset(out)

    def places(self, row: Thing | Zone) -> frozenset[str]:
        """The ids a field thing's key must be part of (its wholes) to be this row: the row, and for a GROUPING of
        field things or zones, each member's (through members of members)."""
        if row.id not in self._places:
            self._places[row.id] = frozenset({row.id})
            if isinstance(row, Thing) and row.kind is ThingKind.GROUPING and row.id not in self.piece_groups:
                self._places[row.id] = frozenset({row.id}).union(
                    *(self.places(m) for m in row.members if isinstance(m, (Thing, Zone))))
        return self._places[row.id]

    def is_place(self, row: object) -> bool:
        """A field thing or zone, or a group of them (not a robot, a person or a kind of piece)."""
        return isinstance(row, Zone) or (isinstance(row, Thing) and row.kind not in (
            ThingKind.ROBOT, ThingKind.PERSON) and row.id not in self.piece_groups)

    def _kinds(self, piece: Piece) -> frozenset[str]:
        """The piece's own id and every GROUPING listing it, directly or through another group."""
        out, changed = {piece.id}, True
        groups = [t for t in self.season.of_type(Thing) if t.kind is ThingKind.GROUPING]
        while changed:
            changed = False
            for g in groups:
                if g.id not in out and any(m.id in out for m in g.members):
                    out.add(g.id)
                    changed = True
        return frozenset(out)

    def element_keys(self, state: Achievement) -> list[tuple]:
        """(of, alliance, copy) of every copy of the field elements an element state is about; a GROUPING of them
        ('any of the posts') by its members' copies."""
        from .vocab import Alliance
        if state.id in self._element_keys:
            return self._element_keys[state.id]
        out, players = [], (ThingKind.ROBOT, ThingKind.ROBOT_PART, ThingKind.PERSON, ThingKind.TEAM_EQUIPMENT)
        things = sorted({p for t in state.test.involves if isinstance(t, Thing) and t.kind not in players
                         for p in self.places(t)})
        for thing in (self.season.get(t) for t in things):
            if not isinstance(thing, Thing) or thing.kind is ThingKind.GROUPING:
                continue
            sides = (NA,) if thing.belongs is Belonging.SHARED else (Alliance.BLUE, Alliance.RED)
            copies = int(thing.copies.si) if isinstance(thing.copies, Count) else max(
                [i.copy for i in self.zone_items.get(thing.id, [])] or [1])
            out += [(thing.id, side, n) for side in sides for n in range(1, copies + 1)]
        self._element_keys[state.id] = out
        return out

    def phase_at(self, t: float) -> Period | None:
        """The phase holding a moment, or None before the first or after the last."""
        return next((p for p in self.phases if float(p.start.si) <= t < float(p.end.si)), None)

    def in_times(self, when: tuple, t: float, first: bool) -> bool:
        """Whether a moment is in one of these periods or match stages (MATCH_START: the first snapshot)."""
        for w in when:
            if isinstance(w, Period):
                start, end = self.span[w.id] if w.id in self.span else (float(w.start.si), float(w.end.si))
                if start <= t < end:
                    return True
                continue
            if w is Stage.ALWAYS or (w is Stage.MATCH_START and first) or (
                    w is Stage.WHOLE_MATCH and self.start <= t < self.match_end):
                return True
        return False


def sees(side: object, a: object, belongs: object, x: object) -> bool:
    """Whether copy alliance x is one a reference names seen from alliance a (referee_facts.allowed)."""
    if side is None:
        return x is NA if belongs is Belonging.SHARED or belongs is None else x is a
    if side is Side.OWN:
        return x is a
    if side is Side.OPPONENT:
        return x is (Alliance.BLUE if a is Alliance.RED else Alliance.RED if a is Alliance.BLUE else NA)
    return x is Alliance.RED or x is Alliance.BLUE or x is NA


def _bounds(row: Limit) -> tuple:
    """A Limit's measured ways to be obeyed, as (least, most, edges), each bound widened by its tolerance."""
    tolerance = float(row.tolerance.si) if isinstance(row.tolerance, Quantity) else 0.0
    return tuple((float(b.least.si) - tolerance if isinstance(b.least, Quantity) else None,
                  float(b.most.si) + tolerance if isinstance(b.most, Quantity) else None, b.edges)
                 for b in row.ways() if b.basis is Basis.MEASURED)


def exact(x: float) -> Fraction:
    """A clock reading or size as an exact amount, to the microsecond or micrometre."""
    return Fraction(round(x * 1_000_000), 1_000_000)
