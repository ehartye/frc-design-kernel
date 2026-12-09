"""Compiled envelope and single-source Dijkstra cache helpers for ``CorridorGraph``.

Pure standard library with zero imports from ``corridor_nav`` so the module graph stays acyclic.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import heapq
from math import hypot
from typing import Any


def _pt_in_poly(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y, inside, n = xy[0], xy[1], False, len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def _segs_hit(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float], d: tuple[float, float]) -> bool:
    def _ccw(p, q, r):
        return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])

    return ((_ccw(a, b, c) > 1e-9) != (_ccw(a, b, d) > 1e-9)) and ((_ccw(c, d, a) > 1e-9) != (_ccw(c, d, b) > 1e-9))


def seg_crosses_solid_polygons(
    a: tuple[float, float],
    b: tuple[float, float],
    polygons: Sequence[Any],
    z_low: float,
    z_high: float,
    inflate_m: float = 0.0,
) -> bool:
    """Return True when segment ``a -> b`` intersects any solid polygon whose height overlaps ``[z_low, z_high]``."""
    if not polygons:
        return False
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    sx0 = (ax if ax < bx else bx) - inflate_m
    sx1 = (bx if ax < bx else ax) + inflate_m
    sy0 = (ay if ay < by else by) - inflate_m
    sy1 = (by if ay < by else ay) + inflate_m
    mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    for obs in polygons:
        if obs.z0 >= z_high - 0.01 or obs.z1 <= z_low + 0.01:
            continue
        poly = obs.plan
        n = len(poly)
        if n < 3:
            continue
        ox0 = ox1 = poly[0][0]
        oy0 = oy1 = poly[0][1]
        for px, py in poly[1:]:
            if px < ox0:
                ox0 = px
            elif px > ox1:
                ox1 = px
            if py < oy0:
                oy0 = py
            elif py > oy1:
                oy1 = py
        if ox1 < sx0 or ox0 > sx1 or oy1 < sy0 or oy0 > sy1:
            continue
        if _pt_in_poly(a, poly) or _pt_in_poly(b, poly) or _pt_in_poly((mx, my), poly):
            return True
        for i in range(n):
            c, d = poly[i], poly[(i + 1) % n]
            if _segs_hit(a, b, c, d):
                return True
            if inflate_m > 1e-6:
                t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((c[0] - ax) * dx + (c[1] - ay) * dy) / l2))
                if hypot(c[0] - (ax + t * dx), c[1] - (ay + t * dy)) < inflate_m:
                    return True
    return False


@dataclass(frozen=True, slots=True)
class CompiledEnvelope:
    """Envelope-filtered static graph tables precomputed once per ``(env, margin_m)``."""

    allowed_nodes: frozenset[str]
    allowed_node_list: tuple[Any, ...]
    adj: dict[str, tuple[tuple[str, float, float, str], ...]]
    static_refusals: dict[str, frozenset[str]]
    blocking_zones: tuple[tuple[Any, str], ...]


def compile_envelope(
    points: Mapping[str, Any],
    raw_adj: Mapping[str, Sequence[tuple[str, Any, float]]],
    ceiling_zones: Sequence[Any],
    env: Any,
    margin_m: float,
    *,
    node_allowed_fn,
    edge_allowed_fn,
    zone_blocks_fn,
    seg_crosses_fn,
    solid_polygons: Sequence[Any] = (),
) -> CompiledEnvelope:
    """Compile allowed nodes, allowed edges with base travel times, and static refusal reasons."""
    blocking_zones = tuple(
        (z, why) for z in ceiling_zones if (why := zone_blocks_fn(z, env, margin_m)) is not None
    )
    blocking_only = tuple(z for z, _ in blocking_zones)
    allowed_list: list[Any] = []
    node_why: dict[str, str] = {}
    for key, pt in points.items():
        ok, why = node_allowed_fn(pt, env, margin_m=margin_m)
        if ok:
            allowed_list.append(pt)
        else:
            node_why[key] = why
    allowed_nodes = frozenset(pt.node_id for pt in allowed_list)

    adj: dict[str, tuple[tuple[str, float, float, str], ...]] = {}
    static_refusals: dict[str, frozenset[str]] = {}
    speed = env.speed_mps
    for cur, entries in raw_adj.items():
        if cur not in allowed_nodes:
            adj[cur] = ()
            static_refusals[cur] = frozenset()
            continue
        cur_pt = points[cur]
        cur_xy = (cur_pt.x_m, cur_pt.y_m)
        out_edges: list[tuple[str, float, float, str]] = []
        refusals: set[str] = set()
        for nxt, edge, seg_m in entries:
            if nxt not in allowed_nodes:
                refusals.add(node_why[nxt])
                continue
            ok_e, why_e = edge_allowed_fn(edge, env, margin_m=margin_m)
            if not ok_e:
                refusals.add(why_e)
                continue
            nxt_pt = points[nxt]
            nxt_xy = (nxt_pt.x_m, nxt_pt.y_m)
            if blocking_only:
                hit_z, why_z = seg_crosses_fn(cur_xy, nxt_xy, blocking_only, env, margin_m=margin_m)
                if hit_z:
                    refusals.add(why_z)
                    continue
            if solid_polygons and seg_crosses_solid_polygons(
                cur_xy, nxt_xy, solid_polygons, max(0.02, env.clearance_m), env.upright_height_m + margin_m, 0.28 * env.width_m,
            ):
                refusals.add("obstacle_blocked")
                continue
            out_edges.append((nxt, seg_m / (speed * edge.speed_factor), seg_m, edge.tag))
        adj[cur] = tuple(out_edges)
        static_refusals[cur] = frozenset(refusals)
    return CompiledEnvelope(allowed_nodes, tuple(allowed_list), adj, static_refusals, blocking_zones)


def solve_single_source(
    compiled: CompiledEnvelope,
    start_id: str,
    blocked_set: frozenset[str],
    edge_penalties_s: Mapping[tuple[str, str], float] | None,
) -> tuple[dict[str, float], dict[str, float], dict[str, tuple[str, str]], frozenset[str]]:
    """Run single-source Dijkstra from ``start_id`` over ``compiled.adj``."""
    best_time: dict[str, float] = {start_id: 0.0}
    best_dist: dict[str, float] = {start_id: 0.0}
    parent: dict[str, tuple[str, str]] = {}
    reasons: set[str] = set()
    heap: list[tuple[float, str]] = [(0.0, start_id)]
    adj = compiled.adj
    static_ref = compiled.static_refusals
    has_blocked = bool(blocked_set)
    has_pen = bool(edge_penalties_s)

    while heap:
        cost_s, cur = heapq.heappop(heap)
        if cost_s > best_time.get(cur, float("inf")) + 1e-12:
            continue
        if static_ref[cur]:
            reasons.update(static_ref[cur])
        cur_dist = best_dist[cur]
        for nxt, base_s, seg_m, tag in adj[cur]:
            if has_blocked and nxt in blocked_set:
                reasons.add("point_blocked")
                continue
            if has_pen:
                extra_s = float(edge_penalties_s.get((cur, nxt), 0.0))
                if extra_s >= 1e6:
                    reasons.add("traffic_blocked")
                    continue
                cand_s = cost_s + base_s + extra_s
            else:
                cand_s = cost_s + base_s
            if cand_s + 1e-12 < best_time.get(nxt, float("inf")):
                best_time[nxt] = cand_s
                best_dist[nxt] = cur_dist + seg_m
                parent[nxt] = (cur, tag)
                heapq.heappush(heap, (cand_s, nxt))

    return best_time, best_dist, parent, frozenset(reasons)
