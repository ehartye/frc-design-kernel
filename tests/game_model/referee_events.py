"""When an engine sends a snapshot, reporting by events (Decision 8, game_model/DESIGN.md 'When to send a
snapshot'): at a field event, a body crossing the edge of a zone some test reads (for a robot's part, the zones its
part role is tested in; for a piece, those piece states test it in or a touch names), a touch, support, holder or
bearer starting or ending, a part's upright height crossing a limit, its world band crossing a limit or zone,
a period boundary, an Award's check or count-until moment, or a moment the season decides a state.
Everything else is held (Decision 3).

`Moments(season, geometry).filter(ticks)` keeps, from whole ticks (t, robots, pieces, events) an engine steps at its
own rate, the ticks at which any of those changed, plus the first and the last, and gives at each only the bodies
whose rule-visible facts changed since they were last given. A season with a Pause that waits on a robot's movement
(its mover) sees every movement: there a robot's footprint is rule-visible."""

from game_model import plane
from game_model.field import Period, Zone
from game_model.quantities import Instant, Quantity
from game_model.referee_index import _bounds, role_of
from game_model.referee_rules import breaks
from game_model.rules import Limit, Requirement
from game_model.scoring import Achievement, AnyOf, Award, CheckedAt, CountedUntil, InZone, Observed, Touches, unwrap
from game_model.vocab import Actor, Measure, Tested

CARPET_HEIGHTS = (Measure.TOP_ABOVE, Measure.BOTTOM_ABOVE)


def _box(plan) -> tuple:
    return min(p[0] for p in plan), max(p[0] for p in plan), min(p[1] for p in plan), max(p[1] for p in plan)


def _apart(a: tuple, b: tuple) -> bool:
    return a[1] < b[0] or b[1] < a[0] or a[3] < b[2] or b[3] < a[2]


def _conditions(cs) -> list:
    """Every condition, through AnyOf."""
    out = []
    for c in cs:
        out += _conditions(c.cases) if isinstance(c, AnyOf) else [c]
    return out


def read_zones(season) -> tuple[dict, set]:
    """({part role: zone ids its InZone tests read}, zone ids a piece is tested in or a touch names)."""
    robots: dict = {}
    pieces: set = set()
    for row in season:
        if isinstance(row, Achievement) and isinstance(row.test, Observed):
            found = _conditions(row.test.defining + tuple(row.test.conditions))
            on_piece = row.actor is Actor.PIECE
        elif isinstance(row, (Limit, Requirement)):
            found = _conditions(tuple(row.conditions) + tuple(getattr(row, "demands", ())))
            on_piece = False
        else:
            continue
        for c in found:
            if isinstance(c, InZone):
                ids = {unwrap(z).id for z in c.zones}
                if on_piece:
                    pieces |= ids
                else:
                    robots.setdefault(role_of(c.part) or "ROBOT", set()).update(ids)
            if isinstance(c, Touches):
                pieces |= {unwrap(x).id for x in c.things + c.via + c.excludes if isinstance(unwrap(x), Zone)}
    return robots, pieces


class Moments:
    """What the rules of a season can see: the zone pieces its geometry places, the heights its limits and zones
    name, and the moments its periods, Awards and decided states fix."""

    def __init__(self, season, geometry) -> None:
        robots, pieces = read_zones(season)
        placed = lambda ids: [(p, _box(p.plan)) for item in getattr(geometry, "items", ()) if item.of in ids
                              for p in item.pieces]
        self.parts = {role: placed(ids) for role, ids in robots.items()}
        self.pieces = placed(pieces)
        self.upright_bounds = tuple(_bounds(x) for x in season.of_type(Limit) if x.measure is Measure.HEIGHT)
        levels = {float(v.si) for x in season.of_type(Limit) if x.measure in CARPET_HEIGHTS
                  for v in (x.least, x.most) if isinstance(v, Quantity)}
        levels |= {h for zs in self.parts.values() for p, _ in zs for h in p.band}
        self.levels = sorted(levels)
        times = {float(t.si) for p in season.of_type(Period) for t in (p.start, p.end)}
        for aw in season.of_type(Award):
            if isinstance(aw.assessed, CheckedAt):
                times.add(float(aw.assessed.at.si))
            if isinstance(aw.assessed, CountedUntil):
                times.add(float(aw.assessed.until.si))
        times |= {float(a.test.decided_at.si) for a in season.of_type(Achievement)
                  if isinstance(a.test, Observed) and isinstance(a.test.decided_at, Instant)}
        self.times = times
        self.movers = any(isinstance(p.mover, Tested) for a in season.of_type(Achievement)
                          if isinstance(a.test, Observed) for p in a.test.pauses)

    def _band(self, band: list | None) -> tuple:
        """Which side of every level the world band's bottom and top lie on."""
        if not band:
            return ()
        bottom, top = band
        return tuple((bottom > x, top > x) for x in self.levels)

    def _robot(self, facts: dict) -> tuple:
        parts = []
        for role, place in sorted(facts["parts"].items()):
            plan, zones = place.get("plan"), self.parts.get(role, [])
            box = _box(plan) if plan and zones else None
            over = () if box is None else tuple(i for i, (p, b) in enumerate(zones)
                                                if not _apart(box, b) and plane.overlaps(plan, p.plan))
            inside = tuple(i for i in over if plane.covered(plan, [zones[i][0].plan]))
            upright = place.get("upright_height_m")
            heights = None if upright is None else tuple(breaks(bounds, upright) for bounds in self.upright_bounds)
            parts.append((role, over, inside, self._band(place.get("band")), heights))
        touches = tuple(sorted(tuple(sorted(x.items())) for x in facts.get("touches", [])))
        plan = repr(facts["parts"].get("ROBOT", {}).get("plan")) if self.movers else None  # its movement is seen
        return facts["alliance"], facts["slot"], tuple(parts), touches, plan

    def _piece(self, facts: dict) -> tuple:
        at = facts["at"]
        inside = tuple(i for i, (p, b) in enumerate(self.pieces) if b[0] <= at[0] <= b[1] and b[2] <= at[1] <= b[3]
                       and plane.contains(p.plan, at[:2]) and p.band[0] <= at[2] <= p.band[1])
        touches = tuple(sorted(tuple(sorted(x.items())) for x in facts.get("touches", [])))
        return facts["kind"], facts.get("alliance"), facts.get("holder"), facts.get("borne_by"), touches, inside

    def filter(self, ticks):
        """The snapshots to send, from whole ticks: at the first tick every body; then, at each tick with an event,
        at a fixed moment, or with a body whose rule-visible facts differ from what was last sent for it, only those
        bodies (with their facts now); and the last tick. Between sends a body's facts are held as last sent: a
        robot's footprint may be stale, but it lies in the same zones."""
        sent: dict = {}
        known: dict = {}  # a piece's facts object (unchanged pieces keep theirs) and what the rules see of it
        last = None
        for n, (t, robots, pieces, events) in enumerate(ticks):
            now = {("r", k): self._robot(v) for k, v in robots.items()}
            for k, v in pieces.items():
                held = known.get(k)
                if held is None or held[0] is not v:
                    held = known[k] = (v, self._piece(v))
                now[("p", k)] = held[1]
            moved = [k for k, v in now.items() if sent.get(k) != v]
            if n == 0 or events or moved or any(abs(t - x) < 1e-9 for x in self.times):
                sent.update((k, now[k]) for k in moved)
                given = set(moved) if n else set(now)
                yield (t, {k: v for k, v in robots.items() if ("r", k) in given},
                       {k: v for k, v in pieces.items() if ("p", k) in given}, events)
                last = None
            else:
                last = (t, {}, {}, [])
        if last is not None:
            yield last
