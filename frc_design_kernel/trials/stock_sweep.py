"""Pursuit-target retention, dense-pile sweep-through chords, and collection-extension heuristics.

Pure standard library plus ``corridor_cache`` solid-polygon intersection check so the
trial module graph stays acyclic and free of optional physics dependencies.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from math import atan2, cos, hypot, pi, radians, sin
from typing import Any

from .corridor_cache import seg_crosses_solid_polygons
from .phase_zones import point_in_forbidden_zone


def _heading_error(a: float, b: float) -> float:
    return atan2(sin(a - b), cos(a - b))


def retain_pursuit_candidate(chosen: list, all_cands: Sequence, prev_goal_id: str | None) -> list:
    """Keep ``prev_goal_id`` in ``chosen`` when it exists in ``all_cands`` so cap pruning never evicts an active target."""
    out = list(chosen)
    if not prev_goal_id or not out:
        return out
    if any(row[1] == prev_goal_id for row in out):
        return out
    match = next((row for row in all_cands if row[1] == prev_goal_id), None)
    if match is not None:
        out[-1] = match
    return out


def _clamp_sweep_exit(
    seed_xy: tuple[float, float],
    raw_xy: tuple[float, float],
    unit_xy: tuple[float, float],
    bounds_xy: tuple[float, float, float, float],
    bumper_radius_m: float,
    solid_polygons: Sequence[Any],
    passage_band_fn: Callable[[tuple[float, float, float]], bool] | None,
    stowed_h_m: float,
    forbidden_rules: Sequence = (),
) -> tuple[float, float] | None:
    x0, x1, y0, y1 = bounds_xy
    pad = bumper_radius_m + 0.10
    cx = min(x1 - pad, max(x0 + pad, raw_xy[0])) if x1 - pad >= x0 + pad else 0.5 * (x0 + x1)
    cy = min(y1 - pad, max(y0 + pad, raw_xy[1])) if y1 - pad >= y0 + pad else 0.5 * (y0 + y1)
    dx, dy = cx - seed_xy[0], cy - seed_xy[1]
    if hypot(dx, dy) < 0.30 or (dx * unit_xy[0] + dy * unit_xy[1]) <= 0.20:
        return None
    if forbidden_rules and (
        point_in_forbidden_zone((cx, cy), forbidden_rules, bumper_radius_m, margin_m=0.35)
        or point_in_forbidden_zone((0.5 * (seed_xy[0] + cx), 0.5 * (seed_xy[1] + cy)), forbidden_rules, bumper_radius_m, margin_m=0.35)
    ):
        return None
    if solid_polygons and seg_crosses_solid_polygons(
        seed_xy, (cx, cy), solid_polygons, 0.0, max(0.30, stowed_h_m), inflate_m=bumper_radius_m + 0.05,
    ):
        return None
    if passage_band_fn is not None:
        mid = (0.5 * (seed_xy[0] + cx), 0.5 * (seed_xy[1] + cy), 0.0)
        if passage_band_fn((cx, cy, 0.0)) or passage_band_fn(mid):
            return None
    return (cx, cy)


def compute_sweep_bonus_and_chord(
    pos_xy: tuple[float, float],
    yaw: float,
    seed_xy: tuple[float, float],
    area_peer_xys: Sequence[tuple[float, float]],
    intake_width_m: float,
    piece_radius_m: float,
    bumper_radius_m: float,
    remaining_cap: int,
    bounds_xy: tuple[float, float, float, float],
    solid_polygons: Sequence[Any] = (),
    passage_band_fn: Callable[[tuple[float, float, float]], bool] | None = None,
    stowed_h_m: float = 0.0,
    *,
    forbidden_rules: Sequence = (),
    max_chord_dist_m: float | None = None,
) -> tuple[float, tuple[float, float] | None]:
    """Score a floor piece's forward pile density and optionally project a safe sweep-through exit waypoint."""
    sx, sy = seed_xy
    dx, dy = sx - pos_xy[0], sy - pos_xy[1]
    dist = hypot(dx, dy)
    if dist > 0.45:
        ux, uy = dx / dist, dy / dist
        approach_yaw = atan2(uy, ux)
    else:
        # Use robot heading close to the seed so passing beside a piece never flips the chord 180 deg.
        ux, uy = cos(yaw), sin(yaw)
        approach_yaw = yaw
    nx, ny = -uy, ux
    half_w = 0.5 * intake_width_m + piece_radius_m + 0.14
    cluster_count = 0
    forward_cone: list[tuple[float, float]] = []
    for px, py in area_peer_xys:
        rx, ry = px - sx, py - sy
        d_peer = hypot(rx, ry)
        if d_peer <= 1e-6:
            continue
        if d_peer <= 1.20:
            cluster_count += 1
        along = rx * ux + ry * uy
        lat = rx * nx + ry * ny
        if 0.15 <= along <= 1.50 and abs(lat) <= half_w:
            forward_cone.append((along, lat))

    density_bonus_m = (
        min(1.35, 0.28 * len(forward_cone) + 0.10 * cluster_count)
        - 0.18 * (abs(_heading_error(approach_yaw, yaw)) / pi)
    )
    if remaining_cap < 2 or not forward_cone or (max_chord_dist_m is not None and dist > max_chord_dist_m):
        return density_bonus_m, None
    max_along = max(a for a, _ in forward_cone)
    mean_lat = sum(lat for _, lat in forward_cone) / len(forward_cone)
    ext = max(0.55, min(1.20, max_along))
    raw_xy = (sx + ux * ext + nx * mean_lat, sy + uy * ext + ny * mean_lat)
    sweep_xy = _clamp_sweep_exit(
        seed_xy, raw_xy, (ux, uy), bounds_xy, bumper_radius_m, solid_polygons, passage_band_fn, stowed_h_m,
        forbidden_rules=forbidden_rules,
    )
    return density_bonus_m, sweep_xy


def should_extend_collection_sweep(
    held: int,
    fill_target: int,
    pose_xy: tuple[float, float],
    yaw: float,
    eligible_stock: Sequence[Any],
    *,
    extend_radius_m: float = 1.35,
    min_nearby: int = 2,
) -> bool:
    """Return True to stay in ``collect_stock`` while more unclaimed floor pieces sit within sweep reach."""
    if not (0 < held < fill_target):
        return False
    px, py = pose_xy
    front_half_rad = radians(75.0)
    nearby = 0
    for item in eligible_stock:
        if item.claimed_by_partner or item.target_id.startswith("station:") or item.xy_m is None:
            continue
        dx, dy = item.xy_m[0] - px, item.xy_m[1] - py
        dist = hypot(dx, dy)
        if dist <= extend_radius_m:
            nearby += 1
            if nearby >= min_nearby:
                return True
        if dist <= 0.85 and abs(_heading_error(atan2(dy, dx), yaw)) <= front_half_rad:
            return True
    return False
