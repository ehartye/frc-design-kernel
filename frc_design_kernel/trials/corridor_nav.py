"""Envelope-aware corridor navigation over a static graph of field passages.

Each node or edge may declare a ceiling height, minimum ground clearance,
maximum width, surface grade and speed factor, and rectangular ceiling zones
may screen floor coordinates directly. A robot's current envelope selects
feasible corridors automatically without hardcoding paths per robot variant.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from math import hypot, isfinite
from typing import Literal

from .corridor_cache import CompiledEnvelope, compile_envelope, seg_crosses_solid_polygons, solve_single_source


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


def _segment_hits_box(
    a_xy: tuple[float, float], b_xy: tuple[float, float], x_min: float, x_max: float, y_min: float, y_max: float
) -> bool:
    ax, ay = a_xy
    dx, dy = b_xy[0] - ax, b_xy[1] - ay
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, ax - x_min), (dx, x_max - ax), (-dy, ay - y_min), (dy, y_max - ay)):
        if abs(p) < 1e-12:
            if q < 0.0:
                return False
        else:
            r = q / p
            if p < 0.0:
                if r > t1:
                    return False
                t0 = max(t0, r)
            else:
                if r < t0:
                    return False
                t1 = min(t1, r)
    return t0 <= t1


def _zone_blocks_env(zone: CeilingZone, env: BotEnvelope, margin_m: float) -> str | None:
    if env.upright_height_m + margin_m > zone.max_height_m:
        return "ceiling_zone_blocked"
    if zone.max_width_m is not None and env.width_m + margin_m > zone.max_width_m:
        return "width_zone_blocked"
    return None


def segment_crosses_blocked_zone(
    a_xy: tuple[float, float],
    b_xy: tuple[float, float],
    zones: Collection[CeilingZone],
    env: BotEnvelope,
    margin_m: float = 0.02,
) -> tuple[bool, str]:
    """Return ``(True, reason)`` if segment ``a_xy -> b_xy`` enters a ceiling zone that blocks ``env``."""
    _check_nonneg(margin_m, "margin_m")
    ax, ay = a_xy
    bx, by = b_xy
    for zone in zones:
        why = _zone_blocks_env(zone, env, margin_m)
        if why is None:
            continue
        if not _segment_hits_box(a_xy, b_xy, zone.x_min_m, zone.x_max_m, zone.y_min_m, zone.y_max_m):
            continue
        a_inside = zone.x_min_m <= ax <= zone.x_max_m and zone.y_min_m <= ay <= zone.y_max_m
        b_inside = zone.x_min_m <= bx <= zone.x_max_m and zone.y_min_m <= by <= zone.y_max_m
        if a_inside and not b_inside:
            continue
        return True, why
    return False, "ok"


def escape_ceiling_zones(
    xy: tuple[float, float],
    zones: Collection[CeilingZone],
    env: BotEnvelope,
    margin_m: float = 0.02,
    pad_m: float = 0.22,
    bounds_xy: tuple[float, float, float, float] | None = None,
) -> tuple[float, float] | None:
    """If ``xy`` sits inside a blocked ceiling zone, return the nearest exterior exit point."""
    x, y = xy
    for zone in zones:
        if _zone_blocks_env(zone, env, margin_m) is None:
            continue
        if zone.x_min_m <= x <= zone.x_max_m and zone.y_min_m <= y <= zone.y_max_m:
            options = [
                (abs(x - zone.x_min_m), (zone.x_min_m - pad_m, y)),
                (abs(zone.x_max_m - x), (zone.x_max_m + pad_m, y)),
                (abs(y - zone.y_min_m), (x, zone.y_min_m - pad_m)),
                (abs(zone.y_max_m - y), (x, zone.y_max_m + pad_m)),
            ]
            if bounds_xy is not None:
                bx0, bx1, by0, by1 = bounds_xy
                in_b = [o for o in options if bx0 <= o[1][0] <= bx1 and by0 <= o[1][1] <= by1]
                if in_b:
                    options = in_b
            return min(options, key=lambda o: o[0])[1]
    return None


class CorridorGraph:
    """Static passage graph supporting envelope-filtered Dijkstra routing."""

    def __init__(
        self,
        points: Mapping[str, NavNode],
        edges: Collection[NavEdge],
        *,
        ceiling_zones: Collection[CeilingZone] = (),
        solid_polygons: Collection = (),
    ):
        self.points = dict(points)
        self.edges = tuple(edges)
        self.ceiling_zones = tuple(ceiling_zones)
        self.solid_polygons = tuple(solid_polygons)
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
        self._env_cache: dict[tuple[BotEnvelope, float], CompiledEnvelope] = {}
        self._sssp_cache: dict[tuple, tuple[dict[str, float], dict[str, float], dict[str, tuple[str, str]], frozenset[str]]] = {}
        self._anchor_cache: dict[tuple, NavNode | None] = {}

    def _compiled(self, env: BotEnvelope, margin_m: float) -> CompiledEnvelope:
        key = (env, float(margin_m), len(self.solid_polygons))
        cached = self._env_cache.get(key)
        if cached is None:
            cached = compile_envelope(
                self.points, self._adj, self.ceiling_zones, env, margin_m,
                node_allowed_fn=node_allowed, edge_allowed_fn=edge_allowed,
                zone_blocks_fn=_zone_blocks_env, seg_crosses_fn=segment_crosses_blocked_zone,
                solid_polygons=self.solid_polygons,
            )
            self._env_cache[key] = cached
        return cached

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
        blocked_set = frozenset(blocked)
        if env is not None:
            _check_nonneg(margin_m, "margin_m")
        cache_key = (round(float(xy[0]), 3), round(float(xy[1]), 3), region, blocked_set, env, float(margin_m), len(self.solid_polygons))
        if cache_key in self._anchor_cache:
            return self._anchor_cache[cache_key]
        if env is not None:
            compiled = self._compiled(env, margin_m)
            base_pts = compiled.allowed_node_list
            blocking = tuple(z for z, _ in compiled.blocking_zones)
        else:
            base_pts = tuple(self.points.values())
            blocking = ()
        candidates = [
            pt for pt in base_pts
            if pt.node_id not in blocked_set
            and (region is None or pt.region == region)
        ]
        result: NavNode | None = None
        if candidates:
            candidates.sort(key=lambda pt: (hypot(pt.x_m - xy[0], pt.y_m - xy[1]), pt.node_id))
            result = candidates[0]
            if env is not None and (blocking or self.solid_polygons):
                for pt in candidates:
                    if blocking and segment_crosses_blocked_zone(xy, (pt.x_m, pt.y_m), blocking, env, margin_m=margin_m)[0]:
                        continue
                    if self.solid_polygons and seg_crosses_solid_polygons(
                        xy, (pt.x_m, pt.y_m), self.solid_polygons, max(0.02, env.clearance_m), env.upright_height_m, 0.25 * env.width_m,
                    ):
                        continue
                    result = pt
                    break
        if len(self._anchor_cache) >= 4096:
            self._anchor_cache.clear()
        self._anchor_cache[cache_key] = result
        return result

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
        if segment_crosses_blocked_zone(start_xy, goal_xy, self.ceiling_zones, env, margin_m=margin_m)[0]:
            return False
        if self.solid_polygons and seg_crosses_solid_polygons(
            start_xy, goal_xy, self.solid_polygons, max(0.02, env.clearance_m), env.upright_height_m, 0.35 * env.width_m,
        ):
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
        _check_nonneg(margin_m, "margin_m")
        compiled = self._compiled(env, margin_m)
        blocking = tuple(z for z, _ in compiled.blocking_zones)
        if blocking:
            ok_goal, why_goal = point_allowed_in_zones(goal_xy, blocking, env, margin_m=margin_m)
            if not ok_goal:
                return PlannedRoute("blocked", None, None, (), (), (why_goal,))

        blocked_set = frozenset(blocked_points)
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

        pen_key = tuple(sorted(edge_penalties_s.items())) if edge_penalties_s else ()
        sssp_key = (env, float(margin_m), blocked_set, pen_key, start_pt.node_id, len(self.solid_polygons))
        cached = self._sssp_cache.get(sssp_key)
        if cached is None:
            if len(self._sssp_cache) >= 256:
                self._sssp_cache.clear()
            cached = solve_single_source(compiled, start_pt.node_id, blocked_set, edge_penalties_s)
            self._sssp_cache[sssp_key] = cached
        best_time, best_dist, parent, reasons = cached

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
                if blocking and segment_crosses_blocked_zone(
                    start_xy, (x1, y1), blocking, env, margin_m=margin_m
                )[0]:
                    break
                if self.solid_polygons and seg_crosses_solid_polygons(
                    start_xy, (x1, y1), self.solid_polygons, max(0.02, env.clearance_m), env.upright_height_m + margin_m, 0.28 * env.width_m,
                ):
                    break
                waypoints = waypoints[1:]
            else:
                break
        if not waypoints or hypot(waypoints[-1][0] - goal_xy[0], waypoints[-1][1] - goal_xy[1]) > 0.03:
            waypoints.append(goal_xy)
        total_m = start_link + best_dist[goal_pt.node_id] + goal_link
        total_s = start_link / env.speed_mps + best_time[goal_pt.node_id] + goal_link / env.speed_mps
        return PlannedRoute("reachable", total_m, total_s, tuple(waypoints), tuple(tags))

    def diagnose_refusals(self, env: BotEnvelope, margin_m: float = 0.02) -> list[dict]:
        """List every corridor edge and ceiling zone refused for ``env`` at ``margin_m``."""
        out: list[dict] = []
        seen_edges: set[tuple[str, str]] = set()
        for edge in self.edges:
            key = tuple(sorted((edge.from_id, edge.to_id))) if edge.bidirectional else (edge.from_id, edge.to_id)
            if key in seen_edges:
                continue
            seen_edges.add(key)
            ok, why = edge_allowed(edge, env, margin_m=margin_m)
            if not ok:
                dim_val = env.upright_height_m if why == "height_blocked" else (
                    env.width_m if why == "width_blocked" else (env.clearance_m if why == "clearance_blocked" else env.max_grade_deg)
                )
                lim_val = edge.max_height_m if why == "height_blocked" else (
                    edge.max_width_m if why == "width_blocked" else (edge.min_clearance_m if why == "clearance_blocked" else edge.grade_deg)
                )
                out.append({
                    "kind": "edge", "id": f"{edge.from_id}->{edge.to_id}", "tag": edge.tag, "reason": why,
                    "robotM": round(float(dim_val), 4), "marginM": round(float(margin_m), 4), "limitM": round(float(lim_val), 4),
                })
        for zone in self.ceiling_zones:
            why = _zone_blocks_env(zone, env, margin_m)
            if why is not None:
                dim_val = env.upright_height_m if why == "ceiling_zone_blocked" else env.width_m
                lim_val = zone.max_height_m if why == "ceiling_zone_blocked" else zone.max_width_m
                out.append({
                    "kind": "ceiling_zone", "id": zone.zone_id, "tag": zone.zone_id, "reason": why,
                    "robotM": round(float(dim_val), 4), "marginM": round(float(margin_m), 4), "limitM": round(float(lim_val), 4),
                })
        return out

    def classify_pose_tags(self, xy: tuple[float, float], radius_m: float = 0.55) -> tuple[str, ...]:
        """Return active edge tags and ceiling-zone ids occupied by ``xy``."""
        x, y = xy
        found: list[str] = []
        for zone in self.ceiling_zones:
            if zone.x_min_m <= x <= zone.x_max_m and zone.y_min_m <= y <= zone.y_max_m:
                if zone.zone_id not in found:
                    found.append(zone.zone_id)
        for edge in self.edges:
            if not edge.tag or edge.tag in found:
                continue
            a, b = self.points[edge.from_id], self.points[edge.to_id]
            dx, dy = b.x_m - a.x_m, b.y_m - a.y_m
            seg_sq = dx * dx + dy * dy
            frac = 0.0 if seg_sq <= 1e-9 else max(0.0, min(1.0, ((x - a.x_m) * dx + (y - a.y_m) * dy) / seg_sq))
            if hypot(x - (a.x_m + frac * dx), y - (a.y_m + frac * dy)) <= radius_m:
                found.append(edge.tag)
        return tuple(found)

    def speed_factor_at(
        self,
        xy: tuple[float, float],
        env: BotEnvelope | None = None,
        margin_m: float = 0.02,
        tol_m: float = 0.55,
    ) -> float:
        """Return the active corridor speed factor at ``xy`` (minimum across nearby allowed edges)."""
        px, py = xy
        factor = 1.0
        for edge in self.edges:
            if edge.speed_factor >= 0.999:
                continue
            if env is not None and not edge_allowed(edge, env, margin_m=margin_m)[0]:
                continue
            a, b = self.points[edge.from_id], self.points[edge.to_id]
            dx, dy = b.x_m - a.x_m, b.y_m - a.y_m
            seg_sq = dx * dx + dy * dy
            frac = 0.0 if seg_sq <= 1e-9 else max(0.0, min(1.0, ((px - a.x_m) * dx + (py - a.y_m) * dy) / seg_sq))
            if hypot(px - (a.x_m + frac * dx), py - (a.y_m + frac * dy)) <= tol_m:
                factor = min(factor, float(edge.speed_factor))
        return factor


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
