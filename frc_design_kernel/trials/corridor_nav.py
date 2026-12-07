"""Envelope-aware corridor navigation over a static graph of field passages.

Each node or edge may declare a ceiling height, minimum ground clearance,
maximum width, surface grade and speed factor, and rectangular ceiling zones
may screen floor coordinates directly. A robot's current envelope selects
feasible corridors automatically without hardcoding paths per robot variant.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
import heapq
from math import hypot, isfinite
from typing import Literal


def _check_nonneg(value: float, name: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not isfinite(value) or value < 0.0:
        raise ValueError(f"{name} must be a finite nonnegative number")
    return float(value)


def _check_pos(value: float, name: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be a finite positive number")
    return float(value)


@dataclass(frozen=True, slots=True)
class BotEnvelope:
    """Physical travel envelope and drive speed used to screen corridor edges."""

    width_m: float
    upright_height_m: float
    clearance_m: float
    max_grade_deg: float
    speed_mps: float

    def __post_init__(self):
        _check_pos(self.width_m, "envelope.width_m")
        _check_pos(self.upright_height_m, "envelope.upright_height_m")
        _check_nonneg(self.clearance_m, "envelope.clearance_m")
        _check_nonneg(self.max_grade_deg, "envelope.max_grade_deg")
        _check_pos(self.speed_mps, "envelope.speed_mps")


@dataclass(frozen=True, slots=True)
class NavNode:
    """Named planar waypoint on the corridor graph."""

    node_id: str
    x_m: float
    y_m: float
    region: str = ""
    max_height_m: float | None = None
    min_clearance_m: float = 0.0
    max_width_m: float | None = None

    def __post_init__(self):
        if not self.node_id:
            raise ValueError("node_id must be nonempty")
        if not (isfinite(self.x_m) and isfinite(self.y_m)):
            raise ValueError("node coordinates must be finite")
        if self.max_height_m is not None:
            _check_pos(self.max_height_m, "node.max_height_m")
        _check_nonneg(self.min_clearance_m, "node.min_clearance_m")
        if self.max_width_m is not None:
            _check_pos(self.max_width_m, "node.max_width_m")


@dataclass(frozen=True, slots=True)
class CeilingZone:
    """Axis-aligned planar footprint with a ceiling height or width limit."""

    zone_id: str
    x_min_m: float
    x_max_m: float
    y_min_m: float
    y_max_m: float
    max_height_m: float
    max_width_m: float | None = None

    def __post_init__(self):
        if not self.zone_id:
            raise ValueError("zone_id must be nonempty")
        if not all(isfinite(v) for v in (self.x_min_m, self.x_max_m, self.y_min_m, self.y_max_m)):
            raise ValueError("ceiling zone bounds must be finite")
        if self.x_min_m > self.x_max_m or self.y_min_m > self.y_max_m:
            raise ValueError("ceiling zone min bounds must not exceed max bounds")
        _check_pos(self.max_height_m, "zone.max_height_m")
        if self.max_width_m is not None:
            _check_pos(self.max_width_m, "zone.max_width_m")


@dataclass(frozen=True, slots=True)
class NavEdge:
    """Directed or bidirectional passage between two corridor graph points."""

    from_id: str
    to_id: str
    max_height_m: float | None = None
    min_clearance_m: float = 0.0
    max_width_m: float | None = None
    grade_deg: float = 0.0
    speed_factor: float = 1.0
    bidirectional: bool = True
    tag: str = ""

    def __post_init__(self):
        if self.max_height_m is not None:
            _check_pos(self.max_height_m, "edge.max_height_m")
        _check_nonneg(self.min_clearance_m, "edge.min_clearance_m")
        if self.max_width_m is not None:
            _check_pos(self.max_width_m, "edge.max_width_m")
        _check_nonneg(self.grade_deg, "edge.grade_deg")
        _check_pos(self.speed_factor, "edge.speed_factor")


@dataclass(frozen=True, slots=True)
class PlannedRoute:
    """Feasible path and timing estimate, or the blocking reasons when unreachable."""

    status: Literal["reachable", "blocked"]
    distance_m: float | None
    travel_s: float | None
    waypoints: tuple[tuple[float, float], ...]
    edge_tags: tuple[str, ...]
    blocked_reasons: tuple[str, ...] = ()


def node_allowed(node: NavNode, env: BotEnvelope, margin_m: float = 0.02) -> tuple[bool, str]:
    """Check whether a robot envelope satisfies every geometric limit on a portal node."""
    _check_nonneg(margin_m, "margin_m")
    if node.max_height_m is not None and env.upright_height_m + margin_m > node.max_height_m:
        return False, "height_blocked"
    if env.clearance_m < node.min_clearance_m:
        return False, "clearance_blocked"
    if node.max_width_m is not None and env.width_m + margin_m > node.max_width_m:
        return False, "width_blocked"
    return True, "ok"


def point_allowed_in_zones(
    xy: tuple[float, float],
    zones: Collection[CeilingZone],
    env: BotEnvelope,
    margin_m: float = 0.02,
) -> tuple[bool, str]:
    """Check whether a planar point falls inside a ceiling or width zone that blocks env."""
    _check_nonneg(margin_m, "margin_m")
    x, y = xy
    for zone in zones:
        if zone.x_min_m <= x <= zone.x_max_m and zone.y_min_m <= y <= zone.y_max_m:
            if env.upright_height_m + margin_m > zone.max_height_m:
                return False, "ceiling_zone_blocked"
            if zone.max_width_m is not None and env.width_m + margin_m > zone.max_width_m:
                return False, "width_zone_blocked"
    return True, "ok"


def edge_allowed(edge: NavEdge, env: BotEnvelope, margin_m: float = 0.02) -> tuple[bool, str]:
    """Check whether a robot envelope satisfies every geometric limit on an edge."""
    _check_nonneg(margin_m, "margin_m")
    if edge.max_height_m is not None and env.upright_height_m + margin_m > edge.max_height_m:
        return False, "height_blocked"
    if env.clearance_m < edge.min_clearance_m:
        return False, "clearance_blocked"
    if edge.max_width_m is not None and env.width_m + margin_m > edge.max_width_m:
        return False, "width_blocked"
    if edge.grade_deg > env.max_grade_deg:
        return False, "grade_blocked"
    return True, "ok"


class CorridorGraph:
    """Static passage graph supporting envelope-filtered Dijkstra routing."""

    def __init__(
        self,
        points: Mapping[str, NavNode],
        edges: Collection[NavEdge],
        *,
        ceiling_zones: Collection[CeilingZone] = (),
    ):
        self.points = dict(points)
        self.edges = tuple(edges)
        self.ceiling_zones = tuple(ceiling_zones)
        for edge in self.edges:
            if edge.from_id not in self.points or edge.to_id not in self.points:
                raise ValueError(f"edge references unknown point: {edge.from_id} -> {edge.to_id}")
        adj: dict[str, list[tuple[str, NavEdge, float]]] = {key: [] for key in self.points}
        for edge in self.edges:
            a, b = self.points[edge.from_id], self.points[edge.to_id]
            dist = hypot(b.x_m - a.x_m, b.y_m - a.y_m)
            adj[edge.from_id].append((edge.to_id, edge, dist))
            if edge.bidirectional:
                adj[edge.to_id].append((edge.from_id, edge, dist))
        self._adj = adj

    def nearest_point(
        self,
        xy: tuple[float, float],
        *,
        blocked: Collection[str] = (),
        region: str | None = None,
        env: BotEnvelope | None = None,
        margin_m: float = 0.02,
    ) -> NavNode | None:
        """Return the closest unblocked, envelope-feasible graph point."""
        blocked_set = set(blocked)
        candidates = [
            pt for key, pt in self.points.items()
            if key not in blocked_set
            and (region is None or pt.region == region)
            and (env is None or node_allowed(pt, env, margin_m=margin_m)[0])
        ]
        if not candidates:
            return None
        return min(candidates, key=lambda pt: (hypot(pt.x_m - xy[0], pt.y_m - xy[1]), pt.node_id))

    def _can_shortcut(
        self,
        start_xy: tuple[float, float],
        goal_xy: tuple[float, float],
        start_pt: NavNode,
        goal_pt: NavNode,
        start_link: float,
        goal_link: float,
        env: BotEnvelope,
        margin_m: float,
        max_anchor_m: float,
    ) -> bool:
        if not (start_pt.region and start_pt.region == goal_pt.region):
            return False
        if start_link > max_anchor_m or goal_link > max_anchor_m:
            return False
        mid = ((start_xy[0] + goal_xy[0]) * 0.5, (start_xy[1] + goal_xy[1]) * 0.5)
        for sample in (start_xy, mid, goal_xy):
            if not point_allowed_in_zones(sample, self.ceiling_zones, env, margin_m=margin_m)[0]:
                return False
        return True

    def plan_route(
        self,
        start_xy: tuple[float, float],
        goal_xy: tuple[float, float],
        env: BotEnvelope,
        *,
        blocked_points: Collection[str] = (),
        margin_m: float = 0.02,
        direct_same_region: bool = True,
        same_region_max_anchor_m: float = 1.6,
        edge_penalties_s: Mapping[tuple[str, str], float] | None = None,
    ) -> PlannedRoute:
        """Plan the fastest feasible path between two planar coordinates."""
        ok_goal, why_goal = point_allowed_in_zones(goal_xy, self.ceiling_zones, env, margin_m=margin_m)
        if not ok_goal:
            return PlannedRoute("blocked", None, None, (), (), (why_goal,))

        blocked_set = set(blocked_points)
        start_pt = self.nearest_point(start_xy, blocked=blocked_set, env=env, margin_m=margin_m)
        goal_pt = self.nearest_point(goal_xy, blocked=blocked_set, env=env, margin_m=margin_m)
        if start_pt is None or goal_pt is None:
            return PlannedRoute("blocked", None, None, (), (), ("no_anchor_point",))

        start_link = hypot(start_pt.x_m - start_xy[0], start_pt.y_m - start_xy[1])
        goal_link = hypot(goal_pt.x_m - goal_xy[0], goal_pt.y_m - goal_xy[1])
        if direct_same_region and self._can_shortcut(
            start_xy, goal_xy, start_pt, goal_pt, start_link, goal_link, env, margin_m, same_region_max_anchor_m
        ):
            dist = hypot(goal_xy[0] - start_xy[0], goal_xy[1] - start_xy[1])
            return PlannedRoute("reachable", dist, dist / env.speed_mps, (goal_xy,), ())

        best_time: dict[str, float] = {start_pt.node_id: start_link / env.speed_mps}
        best_dist: dict[str, float] = {start_pt.node_id: start_link}
        parent: dict[str, tuple[str, str]] = {}
        reasons: set[str] = set()
        heap: list[tuple[float, str]] = [(best_time[start_pt.node_id], start_pt.node_id)]

        while heap:
            cost_s, cur = heapq.heappop(heap)
            if cost_s > best_time.get(cur, float("inf")) + 1e-12:
                continue
            if cur == goal_pt.node_id:
                break
            for nxt, edge, seg_m in self._adj[cur]:
                if nxt in blocked_set:
                    reasons.add("point_blocked")
                    continue
                ok_n, why_n = node_allowed(self.points[nxt], env, margin_m=margin_m)
                if not ok_n:
                    reasons.add(why_n)
                    continue
                ok, why = edge_allowed(edge, env, margin_m=margin_m)
                if not ok:
                    reasons.add(why)
                    continue
                extra_s = float(edge_penalties_s.get((cur, nxt), 0.0)) if edge_penalties_s else 0.0
                if extra_s >= 1e6:
                    reasons.add("traffic_blocked")
                    continue
                step_s = seg_m / (env.speed_mps * edge.speed_factor) + extra_s
                cand_s = cost_s + step_s
                if cand_s + 1e-12 < best_time.get(nxt, float("inf")):
                    best_time[nxt] = cand_s
                    best_dist[nxt] = best_dist[cur] + seg_m
                    parent[nxt] = (cur, edge.tag)
                    heapq.heappush(heap, (cand_s, nxt))

        if goal_pt.node_id not in best_time:
            return PlannedRoute("blocked", None, None, (), (), tuple(sorted(reasons or {"disconnected"})))

        chain: list[str] = []
        tags: list[str] = []
        cur = goal_pt.node_id
        while cur != start_pt.node_id:
            chain.append(cur)
            prev, tag = parent[cur]
            if tag:
                tags.append(tag)
            cur = prev
        chain.append(start_pt.node_id)
        chain.reverse()
        tags.reverse()

        waypoints = [(self.points[k].x_m, self.points[k].y_m) for k in chain]
        if start_link < 0.05 and len(waypoints) > 1:
            waypoints = waypoints[1:]
        while len(waypoints) >= 2:
            x0, y0 = waypoints[0]
            x1, y1 = waypoints[1]
            sx, sy = x1 - x0, y1 - y0
            rx, ry = start_xy[0] - x0, start_xy[1] - y0
            if sx * sx + sy * sy > 1e-6 and sx * rx + sy * ry > 0.0:
                waypoints = waypoints[1:]
            else:
                break
        if not waypoints or hypot(waypoints[-1][0] - goal_xy[0], waypoints[-1][1] - goal_xy[1]) > 0.03:
            waypoints.append(goal_xy)
        total_m = best_dist[goal_pt.node_id] + goal_link
        total_s = best_time[goal_pt.node_id] + goal_link / env.speed_mps
        return PlannedRoute("reachable", total_m, total_s, tuple(waypoints), tuple(tags))


def load_corridor_graph(value: Mapping) -> CorridorGraph:
    """Build a CorridorGraph from a declarative JSON mapping."""
    if not isinstance(value, Mapping):
        raise ValueError("corridor graph specification must be a mapping")
    points: dict[str, NavNode] = {}
    for row in value.get("nodes", ()):
        node = NavNode(
            node_id=str(row["id"]),
            x_m=float(row["x_m"]),
            y_m=float(row["y_m"]),
            region=str(row.get("region", "")),
            max_height_m=float(row["max_height_m"]) if row.get("max_height_m") is not None else None,
            min_clearance_m=float(row.get("min_clearance_m", 0.0)),
            max_width_m=float(row["max_width_m"]) if row.get("max_width_m") is not None else None,
        )
        points[node.node_id] = node
    edges = [
        NavEdge(
            from_id=str(row["from"]),
            to_id=str(row["to"]),
            max_height_m=float(row["max_height_m"]) if row.get("max_height_m") is not None else None,
            min_clearance_m=float(row.get("min_clearance_m", 0.0)),
            max_width_m=float(row["max_width_m"]) if row.get("max_width_m") is not None else None,
            grade_deg=float(row.get("grade_deg", 0.0)),
            speed_factor=float(row.get("speed_factor", 1.0)),
            bidirectional=bool(row.get("bidirectional", True)),
            tag=str(row.get("tag", "")),
        )
        for row in value.get("edges", ())
    ]
    zones = [
        CeilingZone(
            zone_id=str(row["id"]),
            x_min_m=float(row["x_min_m"]),
            x_max_m=float(row["x_max_m"]),
            y_min_m=float(row["y_min_m"]),
            y_max_m=float(row["y_max_m"]),
            max_height_m=float(row["max_height_m"]),
            max_width_m=float(row["max_width_m"]) if row.get("max_width_m") is not None else None,
        )
        for row in value.get("ceiling_zones", ())
    ]
    return CorridorGraph(points, edges, ceiling_zones=zones)
