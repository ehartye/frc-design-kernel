"""Pure-stdlib 2D polygon obstacle and closed-loop circuit pathfinder.

No physics, no match phases, no concept spec, and no CAD kernel imports.
Accepts raw polygon dicts or duck-typed field geometry items.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
import heapq
import math
from typing import Any

from .polygons import AABB2D, Point2D, Poly2D, distance_to_polygon, point_in_polygon, polygon_aabb


def _to_poly2d(points: Sequence[Sequence[float]]) -> Poly2D:
    out: list[Point2D] = []
    for pt in points:
        if len(pt) >= 2:
            x, y = float(pt[0]), float(pt[1])
            if math.isfinite(x) and math.isfinite(y):
                out.append((x, y))
    return tuple(out)


def _slug_text(value: str) -> str:
    chars: list[str] = []
    for ch in value.strip().lower():
        if ch.isalnum():
            chars.append(ch)
        elif chars and chars[-1] != "-":
            chars.append("-")
    return "".join(chars).strip("-")


@dataclass(frozen=True, slots=True)
class Obstacle2D:
    """A planar polygon obstacle or traversable ramp with vertical Z bounds."""

    poly: Poly2D
    z_min_m: float = 0.0
    z_max_m: float = 1.0
    tag: str = ""
    traversable: bool = False
    label: str = ""
    aabb: AABB2D = field(init=False)

    def __post_init__(self) -> None:
        normalized = _to_poly2d(self.poly)
        if len(normalized) < 3:
            raise ValueError("Obstacle2D.poly must contain at least 3 finite 2D points")
        object.__setattr__(self, "poly", normalized)
        object.__setattr__(self, "aabb", polygon_aabb(normalized))


def _coerce_obstacle(raw: Obstacle2D | Mapping[str, Any]) -> Obstacle2D:
    if isinstance(raw, Obstacle2D):
        return raw
    return Obstacle2D(
        poly=_to_poly2d(raw["poly"]),
        z_min_m=float(raw.get("z_min_m", 0.0)),
        z_max_m=float(raw.get("z_max_m", 1.0)),
        tag=str(raw.get("tag", "")),
        traversable=bool(raw.get("traversable", False)),
        label=str(raw.get("label", "")),
    )


def _nearest_free_cell(
    free: list[bool], nx: int, ny: int, x0: float, y0: float, step: float, wx: float, wy: float,
) -> tuple[int, int] | None:
    ix0 = max(0, min(nx - 1, int(round((wx - x0) / step))))
    iy0 = max(0, min(ny - 1, int(round((wy - y0) / step))))
    if free[iy0 * nx + ix0]:
        return (ix0, iy0)
    best: tuple[int, int] | None = None
    best_d = float("inf")
    for rad in range(1, 5):
        for dy in range(-rad, rad + 1):
            iy = iy0 + dy
            if iy < 0 or iy >= ny:
                continue
            for dx in range(-rad, rad + 1):
                ix = ix0 + dx
                if ix < 0 or ix >= nx or not free[iy * nx + ix]:
                    continue
                d = math.hypot((x0 + ix * step) - wx, (y0 + iy * step) - wy)
                if d < best_d:
                    best_d = d
                    best = (ix, iy)
        if best is not None:
            return best
    return None


def _astar_grid(
    free: list[bool], nx: int, ny: int, x0: float, y0: float, step: float,
    start_xy: Point2D, goal_xy: Point2D, lateral_bias_y: float,
) -> list[Point2D]:
    sc = _nearest_free_cell(free, nx, ny, x0, y0, step, start_xy[0], start_xy[1])
    gc = _nearest_free_cell(free, nx, ny, x0, y0, step, goal_xy[0], goal_xy[1])
    if sc is None or gc is None:
        return []
    s_idx, g_idx = sc[1] * nx + sc[0], gc[1] * nx + gc[0]
    total = nx * ny
    g_score = [float("inf")] * total
    parent = [-1] * total
    closed = bytearray(total)
    g_score[s_idx] = 0.0
    mid_y = (start_xy[1] + goal_xy[1]) * 0.5 + lateral_bias_y
    use_bias = abs(lateral_bias_y) > 0.01
    gx_w, gy_w = x0 + gc[0] * step, y0 + gc[1] * step
    open_heap: list[tuple[float, int]] = [(math.hypot(gx_w - (x0 + sc[0] * step), gy_w - (y0 + sc[1] * step)), s_idx)]
    diag = step * 1.41421356
    neighbors = ((1, 0, step), (-1, 0, step), (0, 1, step), (0, -1, step), (1, 1, diag), (1, -1, diag), (-1, 1, diag), (-1, -1, diag))
    found = False
    while open_heap:
        _f, cur = heapq.heappop(open_heap)
        if cur == g_idx:
            found = True
            break
        if closed[cur]:
            continue
        closed[cur] = 1
        cx, cy = cur % nx, cur // nx
        cur_g = g_score[cur]
        for dx, dy, move_c in neighbors:
            nxi, nyi = cx + dx, cy + dy
            if nxi < 0 or nxi >= nx or nyi < 0 or nyi >= ny:
                continue
            n_idx = nyi * nx + nxi
            if closed[n_idx] or not free[n_idx]:
                continue
            if dx != 0 and dy != 0 and not (free[cy * nx + nxi] and free[nyi * nx + cx]):
                continue
            bias = (0.045 * step * min(2.0, abs((y0 + nyi * step) - mid_y))) if use_bias else 0.0
            ng = cur_g + move_c + bias
            if ng < g_score[n_idx]:
                g_score[n_idx] = ng
                parent[n_idx] = cur
                h = math.hypot(gx_w - (x0 + nxi * step), gy_w - (y0 + nyi * step))
                heapq.heappush(open_heap, (ng + h, n_idx))
    if not found:
        return []
    raw: list[Point2D] = []
    cur = g_idx
    while cur != -1:
        raw.append((x0 + (cur % nx) * step, y0 + (cur // nx) * step))
        cur = parent[cur]
    raw.reverse()
    raw[0] = (float(start_xy[0]), float(start_xy[1]))
    raw[-1] = (float(goal_xy[0]), float(goal_xy[1]))
    return raw


class ObstacleMap2D:
    """Pure-geometry 2D+Z occupancy grid and A* pathfinder over polygon obstacles."""

    def __init__(
        self,
        playable_polys: Sequence[Sequence[tuple[float, float]]],
        obstacles: Sequence[Obstacle2D] = (),
        ramps: Sequence[Obstacle2D] = (),
        *,
        step_m: float = 0.20,
        has_geometry: bool = True,
    ) -> None:
        if step_m <= 0.0 or not math.isfinite(step_m):
            raise ValueError("step_m must be a finite positive number")
        self.playable_polys: list[Poly2D] = [p for p in (_to_poly2d(poly) for poly in playable_polys) if len(p) >= 3]
        if not self.playable_polys:
            raise ValueError("ObstacleMap2D requires at least one playable polygon with >= 3 points")
        self.obstacles: list[Obstacle2D] = list(obstacles)
        self.ramps: list[Obstacle2D] = list(ramps)
        self.step_m = float(step_m)
        self.has_geometry = bool(has_geometry)
        xs = [p[0] for poly in self.playable_polys for p in poly]
        ys = [p[1] for poly in self.playable_polys for p in poly]
        self.x_min, self.x_max = round(min(xs), 3), round(max(xs), 3)
        self.y_min, self.y_max = round(min(ys), 3), round(max(ys), 3)
        self.bounds = {
            "xMin": round(min(xs), 2), "xMax": round(max(xs), 2),
            "yMin": round(min(ys), 2), "yMax": round(max(ys), 2),
        }
        self._grid_cache: dict[tuple[float, bool, float], tuple[list[bool], int, int, float, float]] = {}

    def is_inside_playable(self, x: float, y: float, margin: float = 0.0) -> bool:
        if x < self.x_min + margin or x > self.x_max - margin or y < self.y_min + margin or y > self.y_max - margin:
            return False
        if not any(point_in_polygon((x, y), poly) for poly in self.playable_polys):
            return False
        if margin > 0.0:
            d = margin * 0.70710678
            for dx, dy in ((margin, 0.0), (-margin, 0.0), (0.0, margin), (0.0, -margin), (d, d), (d, -d), (-d, d), (-d, -d)):
                if not any(point_in_polygon((x + dx, y + dy), poly) for poly in self.playable_polys):
                    return False
        return True

    def is_free(
        self, x: float, y: float, *, clearance_r: float = 0.43, max_height_m: float = 0.50, allow_ramps: bool = False,
    ) -> bool:
        if not self.is_inside_playable(x, y, margin=clearance_r):
            return False
        h_thresh = max_height_m + 0.03
        for obs in self.obstacles:
            if obs.z_min_m < h_thresh:
                a0, a1, b0, b1 = obs.aabb
                if x < a0 - clearance_r or x > a1 + clearance_r or y < b0 - clearance_r or y > b1 + clearance_r:
                    continue
                if distance_to_polygon(x, y, obs.poly) < clearance_r:
                    return False
        if not allow_ramps:
            for ramp in self.ramps:
                a0, a1, b0, b1 = ramp.aabb
                if x < a0 - clearance_r or x > a1 + clearance_r or y < b0 - clearance_r or y > b1 + clearance_r:
                    continue
                if distance_to_polygon(x, y, ramp.poly) < clearance_r:
                    return False
        return True

    def elevation_at(self, x: float, y: float, *, taper_m: float = 0.16) -> float:
        best_z = 0.0
        for ramp in self.ramps:
            a0, a1, b0, b1 = ramp.aabb
            if x < a0 - taper_m or x > a1 + taper_m or y < b0 - taper_m or y > b1 + taper_m:
                continue
            d = distance_to_polygon(x, y, ramp.poly)
            if d == 0.0:
                best_z = max(best_z, ramp.z_max_m)
            elif taper_m > 0.0 and d < taper_m:
                best_z = max(best_z, ramp.z_max_m * (1.0 - d / taper_m))
        return round(best_z, 3)

    def _get_grid(self, max_height_m: float, allow_ramps: bool, clearance_r: float) -> tuple[list[bool], int, int, float, float]:
        key = (round(max_height_m, 3), bool(allow_ramps), round(clearance_r, 3))
        cached = self._grid_cache.get(key)
        if cached is not None:
            return cached
        step = self.step_m
        nx = max(1, int(math.ceil((self.x_max - self.x_min) / step)))
        ny = max(1, int(math.ceil((self.y_max - self.y_min) / step)))
        x0, y0 = self.x_min + step * 0.5, self.y_min + step * 0.5
        free = [False] * (nx * ny)
        for iy in range(ny):
            wy, row = y0 + iy * step, iy * nx
            for ix in range(nx):
                if self.is_free(x0 + ix * step, wy, clearance_r=clearance_r, max_height_m=max_height_m, allow_ramps=allow_ramps):
                    free[row + ix] = True
        res = (free, nx, ny, x0, y0)
        self._grid_cache[key] = res
        return res

    def _segment_free(self, p0: Point2D, p1: Point2D, max_height_m: float, allow_ramps: bool, clearance_r: float) -> bool:
        steps = max(2, int(math.ceil(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 0.10)))
        for k in range(1, steps):
            t = k / float(steps)
            if not self.is_free(p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, clearance_r=clearance_r, max_height_m=max_height_m, allow_ramps=allow_ramps):
                return False
        return True

    def snap_free(
        self, tx: float, ty: float, *, min_d: float = 0.0, max_d: float = 2.2,
        prefer_xy: Point2D | None = None, clearance_r: float = 0.43,
        fallback_clearance_r: float = 0.36, max_height_m: float = 0.50, allow_ramps: bool = False,
    ) -> Point2D:
        radii = (clearance_r, fallback_clearance_r) if clearance_r > fallback_clearance_r else (clearance_r,)
        for cr in radii:
            if min_d <= 0.0 and self.is_free(tx, ty, clearance_r=cr, max_height_m=max_height_m, allow_ramps=allow_ramps):
                return (round(tx, 2), round(ty, 2))
            best_pt, best_score = None, float("inf")
            r_start = max(min_d, 0.15)
            n_rings = max(1, int(math.ceil((max_d - r_start) / 0.18)) + 1)
            for ri in range(n_rings):
                rad = min(max_d, r_start + ri * 0.18)
                for ai in range(24):
                    ang = ai * (2.0 * math.pi / 24.0)
                    cx, cy = tx + math.cos(ang) * rad, ty + math.sin(ang) * rad
                    if not self.is_free(cx, cy, clearance_r=cr, max_height_m=max_height_m, allow_ramps=allow_ramps):
                        continue
                    score = rad + (0.35 * math.hypot(cx - prefer_xy[0], cy - prefer_xy[1]) if prefer_xy else 0.0)
                    if score < best_score:
                        best_score, best_pt = score, (cx, cy)
            if best_pt is not None:
                return (round(best_pt[0], 2), round(best_pt[1], 2))
        margin = max(0.0, min(0.45, 0.5 * min(self.x_max - self.x_min, self.y_max - self.y_min)))
        return (round(max(self.x_min + margin, min(self.x_max - margin, tx)), 2), round(max(self.y_min + margin, min(self.y_max - margin, ty)), 2))

    def _route_once(
        self, start_xy: Point2D, goal_xy: Point2D, *, max_height_m: float, allow_ramps: bool,
        lateral_bias_y: float, clearance_r: float, resample_step_m: float,
    ) -> list[list[float]]:
        free, nx, ny, x0, y0 = self._get_grid(max_height_m, allow_ramps, clearance_r)
        raw = _astar_grid(free, nx, ny, x0, y0, self.step_m, start_xy, goal_xy, lateral_bias_y)
        if not raw:
            return []
        pulled: list[Point2D] = [raw[0]]
        i, max_jump = 0, 10 if abs(lateral_bias_y) > 0.01 else len(raw)
        while i < len(raw) - 1:
            hi, best_j = min(len(raw) - 1, i + max_jump), i + 1
            for j in range(hi, i + 1, -1):
                if self._segment_free(raw[i], raw[j], max_height_m, allow_ramps, clearance_r):
                    best_j = j
                    break
            pulled.append(raw[best_j])
            i = best_j
        dense: list[list[float]] = []
        step_r = max(0.05, float(resample_step_m))
        for idx in range(len(pulled) - 1):
            p0, p1 = pulled[idx], pulled[idx + 1]
            n_sub = max(1, int(math.ceil(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / step_r)))
            for k in range(n_sub):
                t = k / float(n_sub)
                wx, wy = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
                dense.append([round(wx, 3), round(wy, 3), self.elevation_at(wx, wy) if allow_ramps else 0.0])
        gx_f, gy_f = pulled[-1]
        dense.append([round(gx_f, 3), round(gy_f, 3), self.elevation_at(gx_f, gy_f) if allow_ramps else 0.0])
        return dense

    def find_path(
        self, start_xy: Sequence[float], goal_xy: Sequence[float], *,
        clearance_r: float = 0.43, fallback_clearance_r: float = 0.36,
        max_height_m: float = 0.50, allow_ramps: bool = False,
        lateral_bias_y: float = 0.0, resample_step_m: float = 0.22,
    ) -> list[list[float]]:
        """Find a collision-free resampled 3D polyline [x, y, z] between two XY points."""
        s, g = (float(start_xy[0]), float(start_xy[1])), (float(goal_xy[0]), float(goal_xy[1]))
        res = self._route_once(s, g, max_height_m=max_height_m, allow_ramps=allow_ramps, lateral_bias_y=lateral_bias_y, clearance_r=clearance_r, resample_step_m=resample_step_m)
        if not res and clearance_r > fallback_clearance_r:
            res = self._route_once(s, g, max_height_m=max_height_m, allow_ramps=allow_ramps, lateral_bias_y=lateral_bias_y, clearance_r=fallback_clearance_r, resample_step_m=resample_step_m)
        return res

    def find_circuit(
        self, waypoints_xy: Sequence[Sequence[float]], *, closed: bool = True,
        clearance_r: float = 0.43, fallback_clearance_r: float = 0.36,
        max_height_m: float = 0.50, allow_ramps: bool = False,
        lateral_bias_y: float = 0.0, resample_step_m: float = 0.22,
    ) -> list[list[float]]:
        """Route across waypoints in order; when closed=True, include the return leg to waypoint 0."""
        pts = [(float(p[0]), float(p[1])) for p in waypoints_xy]
        if len(pts) < 2:
            return []
        legs = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if closed else [])
        out: list[list[float]] = []
        for idx, (s, g) in enumerate(legs):
            bias = (-lateral_bias_y if closed and idx == len(legs) - 1 else lateral_bias_y)
            seg = self.find_path(
                s, g, clearance_r=clearance_r, fallback_clearance_r=fallback_clearance_r,
                max_height_m=max_height_m, allow_ramps=allow_ramps, lateral_bias_y=bias, resample_step_m=resample_step_m,
            )
            if not seg:
                return []
            out.extend(seg if not out else seg[1:])
        return out

    def ramps_crossed(self, points: Sequence[Sequence[float]], *, margin_m: float = 0.15) -> list[tuple[str, str]]:
        """Return unique (tag, label) tuples for ramps touched by any polyline point."""
        seen: list[tuple[str, str]] = []
        seen_tags: set[str] = set()
        for p in points:
            x, y = float(p[0]), float(p[1])
            for ramp in self.ramps:
                if ramp.tag in seen_tags:
                    continue
                a0, a1, b0, b1 = ramp.aabb
                if a0 - margin_m <= x <= a1 + margin_m and b0 - margin_m <= y <= b1 + margin_m:
                    if distance_to_polygon(x, y, ramp.poly) <= margin_m:
                        seen_tags.add(ramp.tag)
                        seen.append((ramp.tag, ramp.label or ramp.tag))
        return seen

    def overhangs_under(
        self, points: Sequence[Sequence[float]], *, min_height_m: float = 0.50,
        max_ceiling_m: float = 1.25, margin_m: float = 0.45,
    ) -> list[tuple[float, str, str]]:
        """Return sorted (z_min_m, tag, label) tuples for overhead obstacles above min_height_m."""
        hits: dict[str, tuple[float, str, str]] = {}
        z_floor = min_height_m + 0.03
        for p in points:
            x, y = float(p[0]), float(p[1])
            for obs in self.obstacles:
                if not (z_floor <= obs.z_min_m <= max_ceiling_m and obs.z_max_m > obs.z_min_m + 0.02):
                    continue
                a0, a1, b0, b1 = obs.aabb
                if x < a0 - margin_m or x > a1 + margin_m or y < b0 - margin_m or y > b1 + margin_m:
                    continue
                if distance_to_polygon(x, y, obs.poly) <= margin_m:
                    prev = hits.get(obs.tag)
                    if prev is None or obs.z_min_m < prev[0]:
                        hits[obs.tag] = (round(obs.z_min_m, 3), obs.tag, obs.label or obs.tag)
        return sorted(hits.values(), key=lambda item: item[0])


def obstacle_map_from_polygons(
    playable_polys: Sequence[Sequence[tuple[float, float]]],
    obstacles: Sequence[Obstacle2D | Mapping[str, Any]] = (),
    *,
    ramps: Sequence[Obstacle2D | Mapping[str, Any]] = (),
    step_m: float = 0.20,
) -> ObstacleMap2D:
    """Build an ObstacleMap2D directly from pure polygon sequences or dicts."""
    return ObstacleMap2D(
        playable_polys,
        [_coerce_obstacle(o) for o in obstacles],
        [_coerce_obstacle(r) for r in ramps],
        step_m=step_m,
        has_geometry=True,
    )


def _extract_item_polys(item: Any) -> tuple[bool, list[tuple[Poly2D, float, float, bool]]]:
    has_geom = False
    out: list[tuple[Poly2D, float, float, bool]] = []
    pieces = getattr(item, "pieces", ()) or ()
    outline = getattr(item, "outline", ()) or ()
    at = getattr(item, "at", ()) or ()
    if pieces:
        for pc in pieces:
            plan = _to_poly2d(getattr(pc, "plan", ()) or ())
            b = getattr(pc, "band", None)
            z0 = float(b[0]) if (b and len(b) >= 1 and math.isfinite(float(b[0]))) else 0.0
            z1 = float(b[1]) if (b and len(b) >= 2 and math.isfinite(float(b[1]))) else z0
            if len(plan) >= 3:
                has_geom = True
                out.append((plan, z0, z1, bool(getattr(pc, "traversable", False))))
    elif outline:
        plan = _to_poly2d(outline)
        zs = [float(pt[2]) for pt in outline if len(pt) >= 3 and pt[2] is not None and math.isfinite(float(pt[2]))]
        z0, z1 = (min(zs), max(zs)) if zs else (0.0, 0.0)
        if len(plan) >= 3:
            has_geom = True
            out.append((plan, z0, z1, False))
    elif at and len(at) >= 2 and math.isfinite(float(at[0])) and math.isfinite(float(at[1])):
        has_geom = True
    return has_geom, out


def obstacle_map_from_field(
    field: Any, *, field_len_m: float = 16.5, default_half_y_m: float = 4.03, step_m: float = 0.20,
    min_obstacle_height_m: float = 0.065, ramp_max_height_m: float = 0.22,
    ramp_tags: Sequence[str] = (), excluded_ramp_tokens: Sequence[str] = (),
    labels_by_tag: Mapping[str, str] | None = None,
) -> ObstacleMap2D:
    """Build an ObstacleMap2D by duck-typing field.items with no game_model or CAD imports."""
    half_x = round(max(4.0, float(field_len_m) / 2.0), 2)
    labels = labels_by_tag or {}
    ramp_tag_set = {t.lower() for t in ramp_tags}
    excl = tuple(t.lower() for t in excluded_ramp_tokens)
    has_geom = False
    field_space, bumper_zones = [], []
    wall_boxes, rail_boxes = [], []
    obstacles: list[Obstacle2D] = []
    ramps: list[Obstacle2D] = []

    for it in getattr(field, "items", ()) if field is not None else ():
        of_str = str(getattr(it, "of", ""))
        slug = _slug_text(of_str.replace("thing.", "").replace("zone.", ""))
        if not slug:
            continue
        item_geom, item_polys = _extract_item_polys(it)
        has_geom = has_geom or item_geom
        if of_str == "zone.field-space" or (of_str.startswith("zone.") and slug == "field-space"):
            field_space.extend(poly for poly, _z0, _z1, _tr in item_polys)
        elif of_str == "zone.bumper-zone" or (of_str.startswith("zone.") and slug == "bumper-zone"):
            bumper_zones.extend(poly for poly, _z0, _z1, _tr in item_polys)
        if of_str.startswith("thing.") and slug != "carpet":
            it_trav = bool(getattr(it, "traversable", False))
            disp = labels.get(slug) or slug.replace("-", " ").title()
            for poly, z0, z1, pc_trav in item_polys:
                aabb = polygon_aabb(poly)
                if "alliance-wall" in slug:
                    wall_boxes.append(aabb)
                elif "guardrail" in slug:
                    rail_boxes.append(aabb)
                if z1 <= min_obstacle_height_m:
                    continue
                is_excl = any(tok in slug for tok in excl)
                if z0 <= 0.05 and min_obstacle_height_m < z1 <= ramp_max_height_m and not is_excl and (it_trav or pc_trav or slug in ramp_tag_set):
                    ramps.append(Obstacle2D(poly=poly, z_min_m=z0, z_max_m=z1, tag=slug, traversable=True, label=disp))
                else:
                    obstacles.append(Obstacle2D(poly=poly, z_min_m=z0, z_max_m=z1, tag=slug, traversable=False, label=disp))

    playable = field_space or bumper_zones
    if not playable:
        x_min, x_max, y_min, y_max = -half_x, half_x, -float(default_half_y_m), float(default_half_y_m)
        if wall_boxes or rail_boxes:
            neg_x = [b[1] for b in wall_boxes if (b[0] + b[1]) * 0.5 < -1.0]
            pos_x = [b[0] for b in wall_boxes if (b[0] + b[1]) * 0.5 > 1.0]
            neg_y = [b[3] for b in rail_boxes if (b[2] + b[3]) * 0.5 < -1.0]
            pos_y = [b[2] for b in rail_boxes if (b[2] + b[3]) * 0.5 > 1.0]
            x_min = max(neg_x) if neg_x else x_min
            x_max = min(pos_x) if pos_x else x_max
            y_min = max(neg_y) if neg_y else y_min
            y_max = min(pos_y) if pos_y else y_max
            if x_max <= x_min + 2.0:
                x_min, x_max = -half_x, half_x
            if y_max <= y_min + 2.0:
                y_min, y_max = -float(default_half_y_m), float(default_half_y_m)
        playable = [((x_min, y_min), (x_max, y_min), (x_max, y_max), (x_min, y_max))]
    return ObstacleMap2D(playable, obstacles, ramps, step_m=step_m, has_geometry=has_geom)


def find_path_2d(
    start_xy: Sequence[float], goal_xy: Sequence[float], obstacle_map: ObstacleMap2D, **kwargs: Any,
) -> list[list[float]]:
    """Convenience wrapper around ObstacleMap2D.find_path."""
    return obstacle_map.find_path(start_xy, goal_xy, **kwargs)


def find_circuit_2d(
    waypoints_xy: Sequence[Sequence[float]], obstacle_map: ObstacleMap2D, *, closed: bool = True, **kwargs: Any,
) -> list[list[float]]:
    """Convenience wrapper around ObstacleMap2D.find_circuit."""
    return obstacle_map.find_circuit(waypoints_xy, closed=closed, **kwargs)
