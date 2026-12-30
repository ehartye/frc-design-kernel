"""Compiled envelope, geometric clearance predicates, and single-source Dijkstra cache helpers for ``CorridorGraph``.

Pure standard library with zero imports from ``corridor_nav`` so the module graph stays acyclic.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
import heapq
from math import hypot, sqrt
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
    ax, ay = a
    bx, by = b
    cx, cy = c
    dx, dy = d
    if (ax if ax > bx else bx) < (cx if cx < dx else dx) or (cx if cx > dx else dx) < (ax if ax < bx else bx):
        return False
    if (ay if ay > by else by) < (cy if cy < dy else dy) or (cy if cy > dy else dy) < (ay if ay < by else by):
        return False
    o1 = (cy - ay) * (bx - ax) - (by - ay) * (cx - ax)
    o2 = (dy - ay) * (bx - ax) - (by - ay) * (dx - ax)
    if (o1 > 1e-9) == (o2 > 1e-9):
        return False
    o3 = (ay - cy) * (dx - cx) - (dy - cy) * (ax - cx)
    o4 = (by - cy) * (dx - cx) - (dy - cy) * (bx - cx)
    return (o3 > 1e-9) != (o4 > 1e-9)


def _dist_pt_seg_vec_sq(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> tuple[float, float, float]:
    """Return ``(d2, dx, dy)`` from point ``(px, py)`` to closest point on segment ``(ax, ay) -> (bx, by)``."""
    sx, sy = bx - ax, by - ay
    l2 = sx * sx + sy * sy
    if l2 < 1e-12:
        dx, dy = px - ax, py - ay
    else:
        t = ((px - ax) * sx + (py - ay) * sy) / l2
        if t <= 0.0:
            dx, dy = px - ax, py - ay
        elif t >= 1.0:
            dx, dy = px - bx, py - by
        else:
            dx, dy = px - (ax + t * sx), py - (ay + t * sy)
    return dx * dx + dy * dy, dx, dy


def dist_pt_seg(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    """Return shortest 2D Euclidean distance from point ``(px, py)`` to segment ``(ax, ay) -> (bx, by)``."""
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return hypot(px - (ax + t * dx), py - (ay + t * dy))


def segment_hits_box(
    a_xy: tuple[float, float], b_xy: tuple[float, float], x_min: float, x_max: float, y_min: float, y_max: float
) -> bool:
    """Return True when segment ``a_xy -> b_xy`` intersects or grazes an axis-aligned box."""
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


def _obs_bbox(obs: Any) -> tuple[float, float, float, float]:
    """Return ``(min_x, max_x, min_y, max_y)`` for a polygon obstacle, falling back to ``obs.plan`` if unset."""
    bbox = getattr(obs, "bbox", None)
    if bbox is not None and len(bbox) == 4 and bbox != (0.0, 0.0, 0.0, 0.0):
        return bbox
    poly = obs.plan
    if not poly:
        return (0.0, 0.0, 0.0, 0.0)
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
    return (ox0, ox1, oy0, oy1)


def min_distance_to_solid_polygons(
    a: tuple[float, float],
    b: tuple[float, float],
    polygons: Sequence[Any],
    z_low: float,
    z_high: float,
) -> float:
    """Return minimum 2D clearance from segment ``a -> b`` to any solid polygon overlapping ``[z_low, z_high]``."""
    if not polygons:
        return float("inf")
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    sx0 = ax if ax < bx else bx
    sx1 = bx if ax < bx else ax
    sy0 = ay if ay < by else by
    sy1 = by if ay < by else ay
    mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
    best_sq = float("inf")
    win_dx = win_dy = 0.0
    for obs in polygons:
        if obs.z0 >= z_high - 0.01 or obs.z1 <= z_low + 0.01:
            continue
        poly = obs.plan
        n = len(poly)
        if n < 3:
            continue
        ox0, ox1, oy0, oy1 = obs.bbox if (bbox := getattr(obs, "bbox", None)) and bbox != (0.0, 0.0, 0.0, 0.0) else _obs_bbox(obs)
        if best_sq < float("inf"):
            dx = (ox0 - sx1) if ox0 > sx1 else ((sx0 - ox1) if sx0 > ox1 else 0.0)
            dy = (oy0 - sy1) if oy0 > sy1 else ((sy0 - oy1) if sy0 > oy1 else 0.0)
            if dx * dx + dy * dy >= best_sq:
                continue
        bbox_overlap = not (ox1 < sx0 or ox0 > sx1 or oy1 < sy0 or oy0 > sy1)
        if bbox_overlap and (_pt_in_poly(a, poly) or _pt_in_poly(b, poly) or _pt_in_poly((mx, my), poly)):
            return 0.0
        for i in range(n):
            c = poly[i]
            d = poly[i + 1 if i + 1 < n else 0]
            if bbox_overlap and _segs_hit(a, b, c, d):
                return 0.0
            cx, cy = c
            dx_p, dy_p = d
            sx, sy = bx - ax, by - ay
            l2 = sx * sx + sy * sy
            if l2 < 1e-12:
                vx, vy = cx - ax, cy - ay
            else:
                t = ((cx - ax) * sx + (cy - ay) * sy) / l2
                vx, vy = (cx - ax, cy - ay) if t <= 0.0 else ((cx - bx, cy - by) if t >= 1.0 else (cx - (ax + t * sx), cy - (ay + t * sy)))
            d2 = vx * vx + vy * vy
            if d2 < best_sq:
                best_sq, win_dx, win_dy = d2, vx, vy
            esx, esy = dx_p - cx, dy_p - cy
            el2 = esx * esx + esy * esy
            if el2 < 1e-12:
                vx, vy = ax - cx, ay - cy
                d2 = vx * vx + vy * vy
                if d2 < best_sq:
                    best_sq, win_dx, win_dy = d2, vx, vy
                vx, vy = bx - cx, by - cy
                d2 = vx * vx + vy * vy
                if d2 < best_sq:
                    best_sq, win_dx, win_dy = d2, vx, vy
            else:
                inv_el2 = 1.0 / el2
                ta = ((ax - cx) * esx + (ay - cy) * esy) * inv_el2
                vx, vy = (ax - cx, ay - cy) if ta <= 0.0 else ((ax - dx_p, ay - dy_p) if ta >= 1.0 else (ax - (cx + ta * esx), ay - (cy + ta * esy)))
                d2 = vx * vx + vy * vy
                if d2 < best_sq:
                    best_sq, win_dx, win_dy = d2, vx, vy
                tb = ((bx - cx) * esx + (by - cy) * esy) * inv_el2
                vx, vy = (bx - cx, by - cy) if tb <= 0.0 else ((bx - dx_p, by - dy_p) if tb >= 1.0 else (bx - (cx + tb * esx), by - (cy + tb * esy)))
                d2 = vx * vx + vy * vy
                if d2 < best_sq:
                    best_sq, win_dx, win_dy = d2, vx, vy
    return float("inf") if best_sq == float("inf") else hypot(win_dx, win_dy)


def seg_crosses_solid_polygons(
    a: tuple[float, float],
    b: tuple[float, float],
    polygons: Sequence[Any],
    z_low: float,
    z_high: float,
    inflate_m: float = 0.0,
) -> bool:
    """Return True when segment ``a -> b`` intersects or comes within ``inflate_m`` of any solid polygon."""
    if not polygons:
        return False
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    sx0 = (ax if ax < bx else bx) - inflate_m
    sx1 = (bx if ax < bx else ax) + inflate_m
    sy0 = (ay if ay < by else by) - inflate_m
    sy1 = (by if ay < by else ay) + inflate_m
    mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
    for obs in polygons:
        if obs.z0 >= z_high - 0.01 or obs.z1 <= z_low + 0.01:
            continue
        poly = obs.plan
        n = len(poly)
        if n < 3:
            continue
        ox0, ox1, oy0, oy1 = obs.bbox if (bbox := getattr(obs, "bbox", None)) and bbox != (0.0, 0.0, 0.0, 0.0) else _obs_bbox(obs)
        if ox1 < sx0 or ox0 > sx1 or oy1 < sy0 or oy0 > sy1:
            continue
        if _pt_in_poly(a, poly) or _pt_in_poly(b, poly) or _pt_in_poly((mx, my), poly):
            return True
        for i in range(n):
            c, d = poly[i], poly[i + 1 if i + 1 < n else 0]
            if _segs_hit(a, b, c, d):
                return True
            if inflate_m > 1e-6:
                if (
                    dist_pt_seg(c[0], c[1], ax, ay, bx, by) < inflate_m
                    or dist_pt_seg(ax, ay, c[0], c[1], d[0], d[1]) < inflate_m
                    or dist_pt_seg(bx, by, c[0], c[1], d[0], d[1]) < inflate_m
                ):
                    return True
    return False


def _point_to_poly_dist(pt: tuple[float, float], poly: Sequence[tuple[float, float]]) -> float:
    px, py = pt
    n = len(poly)
    return min(dist_pt_seg(px, py, poly[i][0], poly[i][1], poly[(i + 1) % n][0], poly[(i + 1) % n][1]) for i in range(n))


def seg_blocks_shortcut(
    a: tuple[float, float],
    b: tuple[float, float],
    polygons: Sequence[Any],
    z_low: float,
    z_high: float,
    inflate_m: float = 0.0,
) -> bool:
    """Return True if segment ``a -> b`` hits a solid polygon or pinches inside ``inflate_m``.

    Allows a monotonic approach/departure whose closest point lies at ``a`` or ``b``
    (e.g. docking next to a structure) while rejecting shortcuts that pass closer to
    an obstacle mid-segment than either endpoint.
    """
    if not polygons:
        return False
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    sx0 = (ax if ax < bx else bx) - inflate_m
    sx1 = (bx if ax < bx else ax) + inflate_m
    sy0 = (ay if ay < by else by) - inflate_m
    sy1 = (by if ay < by else ay) + inflate_m
    mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
    for obs in polygons:
        if obs.z0 >= z_high - 0.01 or obs.z1 <= z_low + 0.01:
            continue
        poly = obs.plan
        n = len(poly)
        if n < 3:
            continue
        ox0, ox1, oy0, oy1 = obs.bbox if (bbox := getattr(obs, "bbox", None)) and bbox != (0.0, 0.0, 0.0, 0.0) else _obs_bbox(obs)
        if ox1 < sx0 or ox0 > sx1 or oy1 < sy0 or oy0 > sy1:
            continue
        if _pt_in_poly(a, poly) or _pt_in_poly(b, poly) or _pt_in_poly((mx, my), poly):
            return True
        d_seg = float("inf")
        for i in range(n):
            c, d = poly[i], poly[i + 1 if i + 1 < n else 0]
            if _segs_hit(a, b, c, d):
                return True
            d_seg = min(
                d_seg,
                dist_pt_seg(c[0], c[1], ax, ay, bx, by),
                dist_pt_seg(ax, ay, c[0], c[1], d[0], d[1]),
                dist_pt_seg(bx, by, c[0], c[1], d[0], d[1]),
            )
        if d_seg < inflate_m:
            d_end = min(_point_to_poly_dist(a, poly), _point_to_poly_dist(b, poly))
            if d_seg < d_end - 1e-4:
                return True
    return False


def min_distance_to_blocking_zones(
    a: tuple[float, float],
    b: tuple[float, float],
    zones: Collection[Any],
    env: Any,
    margin_m: float,
    zone_blocks_fn,
) -> float:
    """Return minimum 2D clearance from segment ``a -> b`` to any ceiling zone blocking ``env``."""
    best = float("inf")
    for zone in zones:
        if zone_blocks_fn(zone, env, margin_m) is None:
            continue
        if segment_hits_box(a, b, zone.x_min_m, zone.x_max_m, zone.y_min_m, zone.y_max_m):
            return 0.0
        corners = (
            (zone.x_min_m, zone.y_min_m),
            (zone.x_max_m, zone.y_min_m),
            (zone.x_max_m, zone.y_max_m),
            (zone.x_min_m, zone.y_max_m),
        )
        for i in range(4):
            c, d = corners[i], corners[(i + 1) % 4]
            best = min(
                best,
                dist_pt_seg(c[0], c[1], a[0], a[1], b[0], b[1]),
                dist_pt_seg(a[0], a[1], c[0], c[1], d[0], d[1]),
                dist_pt_seg(b[0], b[1], c[0], c[1], d[0], d[1]),
            )
    return best


def compute_ramp_approach_speed_cap(
    points: Mapping[str, Any],
    edges: Sequence[Any],
    xy: tuple[float, float],
    env: Any = None,
    *,
    edge_allowed_fn=None,
    margin_m: float = 0.02,
    lookahead_m: float = 1.25,
) -> float:
    """Return smooth deceleration speed cap (m/s) when on or approaching a sloped/ramp corridor edge."""
    base_speed = float(env.speed_mps) if env is not None else float("inf")
    cap = base_speed
    px, py = float(xy[0]), float(xy[1])
    for edge in edges:
        is_ramp = edge.grade_deg >= 4.0 or "ramp" in (edge.tag or "").lower() or edge.speed_factor < 0.999
        if not is_ramp:
            continue
        if env is not None and edge_allowed_fn is not None and not edge_allowed_fn(edge, env, margin_m=margin_m)[0]:
            continue
        a, b = points[edge.from_id], points[edge.to_id]
        d = dist_pt_seg(px, py, a.x_m, a.y_m, b.x_m, b.y_m)
        if d > lookahead_m:
            continue
        ref_v = base_speed if base_speed < float("inf") else 4.5
        if edge.speed_factor < 0.999:
            v_ramp = ref_v * float(edge.speed_factor)
        else:
            grade_sf = max(0.35, min(0.60, 1.0 - 0.032 * float(edge.grade_deg)))
            v_ramp = ref_v * grade_sf
        if edge.grade_deg >= 5.0:
            v_ramp = min(v_ramp, 2.25)
        if d <= 0.35:
            cap = min(cap, v_ramp)
        else:
            v_brake = sqrt(v_ramp * v_ramp + 2.0 * 3.5 * (d - 0.35))
            cap = min(cap, v_brake)
    return cap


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
            sf = max(0.05, float(edge.speed_factor))
            edge_s = seg_m / (speed * sf)
            if sf < 0.999:
                edge_s += (1.25 / max(0.5, speed)) * (1.0 / sf - 1.0)
            if abs(float(edge.grade_deg)) > 1.0:
                edge_s += 0.035 * abs(float(edge.grade_deg))
            out_edges.append((nxt, edge_s, seg_m, edge.tag))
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
