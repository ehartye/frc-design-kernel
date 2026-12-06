"""Evaluate reported deliveries against native route allow-lists."""

from dataclasses import dataclass
from math import fsum, isfinite

from . import plane
from .field import Piece, at_events
from .geometry_types import GeometryKind
from .pieces import Route
from .referee_index import sees
from .referee_types import CrossingDirection
from .scoring import Copy, unwrap
from .vocab import Blank, Must

# Geometry files are in metres. This tolerance is for a reported point's plane coordinate.
PLANE_EPS = 1e-6


@dataclass(frozen=True, slots=True)
class Assessment:
    failures: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()


class RouteChecks:
    def __init__(self, ix, match_events):
        self.ix = ix
        self.rules = tuple(rule for rule in ix.requirements if rule.must is Must.ONLY_THESE
                           and rule.involves and all(isinstance(r, Route) for r in rule.involves)
                           and (not rule.events or at_events(rule.events, match_events)))
        self.waypoints = {waypoint for rule in self.rules for route in rule.involves for ref in route.through
                          for waypoint in ix.places(unwrap(ref))}
        self.events = {}
        self.completed = set()
        self.verdicts = []

    def observe(self, world, rules):
        if not self.rules:
            return [], []
        for e in world.events:
            if e.person is not None and e.piece is not None:
                self.events[e.piece, e.key, e.at] = e
        results = []
        violations = []
        for delivery in world.deliveries:
            last = delivery.crossings[-1]
            key = delivery.piece, last.key, last.at
            if key in self.completed:
                continue
            self.completed.add(key)
            results.extend(self._evaluate(world, delivery))
        for result in results:
            if result["status"] == "VIOLATION":
                violations.append(rules.route_violation(result, world))
        self.verdicts.extend(results)
        return results, violations

    def _target_rules(self, kind, at):
        for rule in self.rules:
            if not self.ix.in_times(rule.when, at, False):
                continue
            if rule.among and all(isinstance(r, Piece) for r in rule.among):
                if not any(r.id in self.ix.kinds[kind] for r in rule.among):
                    continue
            yield rule

    def _evaluate(self, world, delivery):
        piece, person = world.pieces[delivery.piece], world.people[delivery.person]
        last = delivery.crossings[-1]
        events = [self.events.get((delivery.piece, ref.key, ref.at)) for ref in delivery.crossings]
        for rule in self._target_rules(piece.kind, last.at):
            basic = {"rule": rule.id, "piece": delivery.piece, "person": delivery.person,
                     "at": last.at, "route": None}
            if any(e is None or e.person != delivery.person for e in events):
                yield {**basic, "status": "UNRESOLVED", "reasons": ["linked crossings by that person and piece"]}
                continue
            if any((e.piece_facts.kind, e.piece_facts.alliance) != (piece.kind, piece.alliance) for e in events):
                yield {**basic, "status": "UNRESOLVED", "reasons": ["stable piece kind and alliance through the delivery"]}
                continue
            if rule.conditions or rule.excludes or any(not isinstance(p, Piece) for p in rule.among):
                yield {**basic, "status": "UNRESOLVED", "reasons": ["the rule's extra conditions or exclusions"]}
                continue
            attempted = [(route, self._assess(route, delivery, piece, person, events))
                         for route in rule.involves if self._paths_match(route, events)]
            allowed = next((route for route, result in attempted if not result.failures and not result.missing), None)
            if allowed is not None:
                yield {**basic, "status": "ALLOWED", "route": allowed.id, "reasons": []}
                continue
            undecided = [(route, result.missing) for route, result in attempted if not result.failures]
            if undecided:
                route, reasons = undecided[0]
                yield {**basic, "status": "UNRESOLVED", "route": route.id, "reasons": list(reasons)}
            else:
                reasons = list(dict.fromkeys(reason for _, result in attempted for reason in result.failures))
                status = "VIOLATION" if person.alliance is not Blank.NOT_APPLICABLE else "UNRESOLVED"
                yield {**basic, "status": status, "reasons": reasons or ["no allowed route has these crossings"]}

    def _paths_match(self, route, events):
        return len(route.through) == len(events) and all(
            self.ix.places(unwrap(ref)) & self.ix.wholes.get(e.of, frozenset())
            for ref, e in zip(route.through, events, strict=True))

    def _assess(self, route, delivery, piece, person, events):
        failures, missing = [], []
        if person.role not in self.ix.places(route.moved_by):
            failures.append("participant role is not allowed")
        if piece.alliance not in (person.alliance, Blank.NOT_APPLICABLE):
            failures.append("the piece belongs to the wrong alliance")
        if any(not self._owns(ref, person.alliance, e.alliance) for ref, e in zip(route.through, events, strict=True)):
            failures.append("crossing belongs to the wrong side")
        if not any(isinstance(p, Piece) and p.id in self.ix.kinds[piece.kind] for p in route.pieces):
            if any(not isinstance(p, Piece) for p in route.pieces):
                missing.append("the route's piece states")
            else:
                failures.append("piece kind is not allowed")
        if not all(self.ix.in_times(route.during, at, False)
                   for at in (delivery.released_at, *(e.at for e in events))):
            failures.append("release or crossing is outside the native route window")
        if not isinstance(route.takes, Blank):
            missing.append("the route's duration constraint")
        for ref, point, label in ((route.from_place, delivery.released_from, "release"),
                                  (route.to_place, piece.at, "destination")):
            found = self._in_place(ref, person.alliance, point)
            if found is None:
                missing.append(f"native geometry for the {label} position")
            elif not found:
                failures.append(f"{label} position is outside the route")
        points = [delivery.released_from, *(e.piece_facts.at for e in events), piece.at]
        for i, e in enumerate(events):
            issue = self._crossing(e, points[i], points[i + 2])
            if issue.holds is None:
                missing.extend(issue.missing)
            elif not issue.holds:
                failures.extend(issue.missing)
        return Assessment(tuple(failures), tuple(missing))

    @staticmethod
    def _owns(ref, side, placed):
        relation = ref.side if isinstance(ref, Copy) else None
        return sees(relation, side, unwrap(ref).belongs, placed)

    def _in_place(self, ref, side, point):
        row = unwrap(ref)
        pieces = [p for of in self.ix.places(row) for item in self.ix.zone_items.get(of, ())
                  if self._owns(ref, side, item.alliance) for p in item.pieces]
        return any(p.band[0] <= point[2] <= p.band[1] and plane.contains_ready(ready, point[:2])
                   for p, ready in self.ix.ready(tuple(pieces))) if pieces else None

    def _crossing(self, e, prior, later):
        opening = next((g for g in self.ix.zone_items.get(e.of, ()) if g.alliance is e.alliance and g.copy == e.copy), None)
        if opening is None or opening.kind is not GeometryKind.OPENING or not all(
                isfinite(value) for corner in opening.outline for value in corner):
            return CrossingCheck(None, (f"supported native opening geometry for {e.key}",))
        if e.direction is None:
            return CrossingCheck(None, (f"crossing direction through {e.key}",))
        normal = opening.through
        pivot = opening.outline[0]
        def distance(point):
            return fsum((a - b) * n for a, b, n in zip(point, pivot, normal, strict=True))
        drop = max(range(3), key=lambda i: abs(normal[i]))
        def project(point):
            return tuple(value for i, value in enumerate(point) if i != drop)
        ring = tuple(project(point) for point in opening.outline)
        at = e.piece_facts.at
        if abs(distance(at)) > PLANE_EPS or not plane.contains(ring, project(at)):
            return CrossingCheck(False, (f"crossing point is outside the native opening {e.key}",))
        sign = 1 if e.direction is CrossingDirection.FORWARD else -1
        before, after = sign * distance(prior), sign * distance(later)
        if before >= -PLANE_EPS or after <= PLANE_EPS:
            return CrossingCheck(False, (f"direction disagrees with entry and exit positions at {e.key}",))
        return CrossingCheck(True, ())

    def finish(self):
        for key, event in self.events.items():
            if key in self.completed or not self.waypoints & self.ix.wholes.get(event.of, frozenset()):
                continue
            for rule in self._target_rules(event.piece_facts.kind, event.at):
                self.verdicts.append({"rule": rule.id, "piece": event.piece, "person": event.person, "at": event.at,
                                      "route": None, "status": "UNRESOLVED", "reasons": ["completed delivery observation"]})


@dataclass(frozen=True, slots=True)
class CrossingCheck:
    holds: bool | None
    missing: tuple[str, ...]
