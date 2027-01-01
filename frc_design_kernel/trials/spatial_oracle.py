"""Season-neutral 3D ballistic occlusion oracle, pose sampler, and scoring-target discovery.

Sits above leaf ``concept_spec.py`` (never imported by ``concept_spec``) so the
module graph remains strictly acyclic. Supports both full ``FieldGeometry``
and duck-typed partial ``FakeField`` fixtures.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from math import atan2, cos, hypot, isfinite, pi, sin
from typing import Any

from game_model.field import Piece, Thing
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route
from game_model.scoring import Achievement, Award, Measured, Observed, PiecePassage, Touches, unwrap
from game_model.vocab import Actor, Alliance, ThingKind
from .concept_collision import obb_overlaps_obstacles, prepare_polygon_obstacles
from .concept_field import PlacementLedger, extract_launch_zone_guards
from .concept_geometry import PolygonObstacle, extract_polygon_obstacles
from .concept_human_transport import intuit_after_score_by_opening
from .concept_season_env import _hydrate_one_target_opening, compute_muzzle_xyz, derive_field_bounds_xy, extract_traversable_ramps, ramp_surface_at
from .concept_spec import GRAVITY, ConceptRobotSpec, IntakePortSpec, OutputPortSpec, ScoringTargetSpec, face_angle, heading_error, piece_matches, solve_ballistic_lead
from .corridor_cache import _obs_bbox, _pt_in_poly, min_distance_to_solid_polygons
from .corridor_nav import BotEnvelope, CorridorGraph, point_allowed_in_zones

@dataclass(frozen=True, slots=True)
class BallisticClearanceResult:
    """Outcome of a 3D obstacle-, aperture-, dispersion-, and yaw-checked ballistic query."""
    feasible: bool
    reason: str
    min_obstacle_clearance_m: float
    solution: dict | None

def _normalize_obstacles(field_obstacles: Sequence[Any]) -> tuple[PolygonObstacle, ...]:
    if not field_obstacles:
        return ()
    if type(field_obstacles) is tuple and all(type(o) is PolygonObstacle for o in field_obstacles):
        return field_obstacles
    out: list[PolygonObstacle] = []
    for i, o in enumerate(field_obstacles):
        if type(o) is PolygonObstacle:
            out.append(o)
        elif hasattr(o, "plan") and hasattr(o, "z0") and hasattr(o, "z1"):
            out.append(PolygonObstacle(str(getattr(o, "key", f"obs_{i}")), tuple((float(p[0]), float(p[1])) for p in o.plan), float(o.z0), float(o.z1)))
        elif hasattr(o, "aabb") and hasattr(o, "z0") and hasattr(o, "z1"):
            x0, x1, y0, y1 = o.aabb
            out.append(PolygonObstacle(str(getattr(o, "key", f"obs_{i}")), ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), float(o.z0), float(o.z1)))
        elif isinstance(o, dict) and all(k in o for k in ("x0", "x1", "y0", "y1", "z0", "z1")):
            out.append(PolygonObstacle(str(o.get("key", f"obs_{i}")), ((float(o["x0"]), float(o["y0"])), (float(o["x1"]), float(o["y0"])), (float(o["x1"]), float(o["y1"])), (float(o["x0"]), float(o["y1"]))), float(o["z0"]), float(o["z1"])))
    return tuple(out)


def _point_in_any_zone(xy: tuple[float, float], zones: Sequence[Any]) -> bool:
    return any(_pt_in_poly(xy, p) for z in zones if isinstance((p := getattr(z, "ring", getattr(z, "plan", z))), Sequence) and len(p) >= 3)


def _in_target_interior(
    pt: tuple[float, float, float], target_xyz: tuple[float, float, float], piece_radius_m: float,
    rim_outer_radius_m: float | None, aperture_half_extents_m: tuple[float, float, float] | None,
    opening_normal: tuple[float, float, float] | None = None, seg_dir_xy: tuple[float, float] | None = None,
) -> bool:
    if opening_normal is not None and opening_normal[2] >= -0.5 and (hn := hypot(float(opening_normal[0]), float(opening_normal[1]))) > 0.35:
        ux, uy = float(opening_normal[0]) / hn, float(opening_normal[1]) / hn
        if seg_dir_xy is not None and (seg_dir_xy[0] * ux + seg_dir_xy[1] * uy) <= 0.0:
            return False
        vx, vy = pt[0] - target_xyz[0], pt[1] - target_xyz[1]
        s_along, lat = vx * ux + vy * uy, abs(-vx * uy + vy * ux)
        throat = max(0.50, float(rim_outer_radius_m or 0.22) + 0.30)
        lat_lim = float(aperture_half_extents_m[1]) if aperture_half_extents_m is not None else max(0.24, float(rim_outer_radius_m or 0.22))
        return (-throat <= s_along <= 0.18) and (lat <= lat_lim) and (target_xyz[2] - 0.36 <= pt[2] <= target_xyz[2] + 0.36)
    if pt[2] < target_xyz[2] - piece_radius_m:
        return False
    dx, dy = abs(pt[0] - target_xyz[0]), abs(pt[1] - target_xyz[1])
    if aperture_half_extents_m is not None:
        return dx <= float(aperture_half_extents_m[0]) and dy <= float(aperture_half_extents_m[1])
    inner_r = max(0.05, float(rim_outer_radius_m) - 0.06) if (rim_outer_radius_m and rim_outer_radius_m > 0.08) else max(0.22, 2.5 * piece_radius_m)
    return hypot(dx, dy) <= inner_r


def _segment_prism_distance(p0: tuple[float, float, float], p1: tuple[float, float, float], obs: PolygonObstacle) -> float:
    z_lo, z_hi = (p0[2], p1[2]) if p0[2] <= p1[2] else (p1[2], p0[2])
    if z_hi <= obs.z0 or z_lo >= obs.z1:
        dz = (obs.z0 - z_hi) if z_hi <= obs.z0 else (z_lo - obs.z1)
        return hypot(min_distance_to_solid_polygons((p0[0], p0[1]), (p1[0], p1[1]), (obs,), obs.z0 - 1.0, obs.z1 + 1.0), dz)
    dz_seg, t0, t1 = p1[2] - p0[2], 0.0, 1.0
    if abs(dz_seg) > 1e-9:
        ta, tb = (obs.z0 - p0[2]) / dz_seg, (obs.z1 - p0[2]) / dz_seg
        t0, t1 = max(0.0, min(ta, tb)), min(1.0, max(ta, tb))
    if t0 > t1:
        return float("inf")
    return min_distance_to_solid_polygons((p0[0] + t0 * (p1[0] - p0[0]), p0[1] + t0 * (p1[1] - p0[1])), (p0[0] + t1 * (p1[0] - p0[0]), p0[1] + t1 * (p1[1] - p0[1])), (obs,), obs.z0 - 1.0, obs.z1 + 1.0)


def _trajectory_obstacle_clearance(
    pts: Sequence[tuple[float, float, float]], obstacles: Sequence[PolygonObstacle], target_xyz: tuple[float, float, float],
    piece_radius_m: float, target_thing_id: str | None, rim_outer_radius_m: float | None,
    aperture_half_extents_m: tuple[float, float, float] | None, opening_normal: tuple[float, float, float] | None = None,
) -> float:
    if not obstacles:
        return float("inf")
    min_clr, min_clr_sq, t_xy = float("inf"), float("inf"), (target_xyz[0], target_xyz[1])
    base_tid = target_thing_id.split(" ", 1)[0].removesuffix("-opening") if target_thing_id else ""
    top_entry = opening_normal is not None and opening_normal[2] < -0.5
    front_entry = opening_normal is not None and opening_normal[2] >= -0.5 and hypot(float(opening_normal[0]), float(opening_normal[1])) > 0.35
    pxs, pys, pzs = [p[0] for p in pts], [p[1] for p in pts], [p[2] for p in pts]
    ax0, ax1, ay0, ay1, az0, az1 = min(pxs) - 0.5, max(pxs) + 0.5, min(pys) - 0.5, max(pys) + 0.5, min(pzs) - 0.5, max(pzs) + 0.5
    cx, cy = 0.5 * (ax0 + ax1), 0.5 * (ay0 + ay1)
    candidates: list[tuple[float, PolygonObstacle, float, float, float, float]] = []
    for obs in obstacles:
        if obs.z1 < az0 or obs.z0 > az1:
            continue
        ox0, ox1, oy0, oy1 = obs.bbox if type(obs) is PolygonObstacle else _obs_bbox(obs)
        if ox1 < ax0 or ox0 > ax1 or oy1 < ay0 or oy0 > ay1:
            continue
        cdx = (ox0 - cx) if cx < ox0 else ((cx - ox1) if cx > ox1 else 0.0)
        cdy = (oy0 - cy) if cy < oy0 else ((cy - oy1) if cy > oy1 else 0.0)
        candidates.append((cdx * cdx + cdy * cdy, obs, ox0, ox1, oy0, oy1))
    candidates.sort(key=lambda item: item[0])
    n_seg = len(pts) - 1
    for _, obs, ox0, ox1, oy0, oy1 in candidates:
        oz0, oz1 = obs.z0, obs.z1
        key_owns = bool(target_thing_id and (obs.key == target_thing_id or obs.key == base_tid or obs.key.startswith(base_tid + " ")))
        in_plan = _pt_in_poly(t_xy, obs.plan)
        owns = (
            in_plan
            or (key_owns and (oz0 >= target_xyz[2] - 0.25 or (top_entry and target_xyz[2] - 0.15 <= oz1 <= target_xyz[2] + 0.25)))
        ) and (not front_entry or oz0 >= target_xyz[2] - 0.25 or oz1 >= target_xyz[2])
        for k in range(n_seg):
            p0, p1 = pts[k], pts[k + 1]
            if min_clr_sq < float("inf"):
                sx0, sx1 = (p0[0], p1[0]) if p0[0] <= p1[0] else (p1[0], p0[0])
                sy0, sy1 = (p0[1], p1[1]) if p0[1] <= p1[1] else (p1[1], p0[1])
                sz0, sz1 = (p0[2], p1[2]) if p0[2] <= p1[2] else (p1[2], p0[2])
                dx = (ox0 - sx1) if ox0 > sx1 else ((sx0 - ox1) if sx0 > ox1 else 0.0)
                dy = (oy0 - sy1) if oy0 > sy1 else ((sy0 - oy1) if sy0 > oy1 else 0.0)
                dz = (oz0 - sz1) if oz0 > sz1 else ((sz0 - oz1) if sz0 > oz1 else 0.0)
                if dx * dx + dy * dy + dz * dz >= min_clr_sq:
                    continue
            if owns:
                mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]), 0.5 * (p0[2] + p1[2]))
                if _in_target_interior(mid, target_xyz, piece_radius_m, rim_outer_radius_m, aperture_half_extents_m, opening_normal, (p1[0] - p0[0], p1[1] - p0[1])):
                    continue
            d = _segment_prism_distance(p0, p1, obs)
            if d < min_clr:
                min_clr = d
                if d == 0.0:
                    return 0.0
                min_clr_sq = d * d
    return min_clr


def _check_aperture_dispersion(
    m_xyz: tuple[float, float, float], t_xyz: tuple[float, float, float], vel_xyz: tuple[float, float, float],
    piece_radius_m: float, sigma_m: float, opening_normal: tuple[float, float, float] | None,
    rim_outer_radius_m: float | None, aperture_half_extents_m: tuple[float, float, float] | None,
) -> bool:
    if sigma_m <= 0.0:
        return True
    if aperture_half_extents_m is not None and min(float(aperture_half_extents_m[0]), float(aperture_half_extents_m[1])) < piece_radius_m + sigma_m:
        return False
    if aperture_half_extents_m is None and rim_outer_radius_m and rim_outer_radius_m > 0.0 and max(0.05, float(rim_outer_radius_m) - 0.055) < piece_radius_m + sigma_m:
        return False
    if opening_normal is not None and opening_normal[2] < -0.5 and rim_outer_radius_m and rim_outer_radius_m > 0.0:
        d_short = hypot(t_xyz[0] - m_xyz[0], t_xyz[1] - m_xyz[1]) - sigma_m
        if d_short <= rim_outer_radius_m + 0.05:
            return False
        t_lip = (d_short - rim_outer_radius_m) / max(hypot(vel_xyz[0], vel_xyz[1]), 1e-6)
        if m_xyz[2] + vel_xyz[2] * t_lip - 0.5 * GRAVITY * t_lip * t_lip < t_xyz[2] + piece_radius_m:
            return False
    return True


def check_ballistic_clearance(
    muzzle_xyz: Sequence[float], target_xyz: Sequence[float], out_port: OutputPortSpec, *,
    piece_radius_m: float = 0.075, field_obstacles: Sequence[Any] = (), target_thing_id: str | None = None,
    opening_normal: tuple[float, float, float] | None = None, rim_outer_radius_m: float | None = None,
    aperture_half_extents_m: tuple[float, float, float] | None = None, robot_yaw_rad: float = 0.0,
    dispersion_sigma_m: float = 0.08, allowed_launch_zones: Sequence[Any] = (),
    chassis_vel_xy: Sequence[float] | None = None, rim_clearance_m: float | None = None, check_yaw: bool = True,
) -> BallisticClearanceResult:
    """Check 3D ballistic feasibility including obstacles, rim/aperture dispersion, turret yaw, and launch zones."""
    m_xyz = (float(muzzle_xyz[0]), float(muzzle_xyz[1]), float(muzzle_xyz[2]))
    t_xyz = (float(target_xyz[0]), float(target_xyz[1]), float(target_xyz[2]))
    if allowed_launch_zones and not _point_in_any_zone((m_xyz[0], m_xyz[1]), allowed_launch_zones):
        return BallisticClearanceResult(False, "launch_zone_blocked", 0.0, None)
    dx, dy = t_xyz[0] - m_xyz[0], t_xyz[1] - m_xyz[1]
    d = hypot(dx, dy)
    if opening_normal is not None:
        hn = hypot(float(opening_normal[0]), float(opening_normal[1]))
        is_low_slot = hn > 0.5 and abs(float(opening_normal[2])) < 0.12 and t_xyz[2] < 1.35
        if hn > 0.5 and d > 1e-6 and (dx * float(opening_normal[0]) + dy * float(opening_normal[1])) / (d * hn) < (0.72 if is_low_slot else 0.38):
            return BallisticClearanceResult(False, "aperture_angle", 0.0, None)
    eff_rim_r = float(rim_outer_radius_m or 0.0)
    eff_rim_clr = float(rim_clearance_m) if rim_clearance_m is not None else (piece_radius_m + 0.085 if eff_rim_r > 0.0 else 0.0)
    obs_list, req_clr, tol, best_fail = _normalize_obstacles(field_obstacles), piece_radius_m + max(0.0, dispersion_sigma_m), max(out_port.aim_tol_rad, 0.14), None

    def _eval_sol(vel_xyz: tuple[float, float, float], fl_s: float) -> BallisticClearanceResult | None:
        nonlocal best_fail
        shot_yaw = atan2(vel_xyz[1], vel_xyz[0])
        faces = getattr(out_port, "faces", None) or (out_port.face,)
        rel = min((heading_error(shot_yaw, robot_yaw_rad + face_angle(f)) for f in faces), key=abs)
        yaw_ok = ((out_port.turret_min_rad - tol) <= rel <= (out_port.turret_max_rad + tol)) if out_port.has_turret else (abs(rel) <= tol)
        if check_yaw and not yaw_ok:
            best_fail = best_fail or BallisticClearanceResult(False, "turret_limit", 0.0, None)
            return None
        arc_pts = [(m_xyz[0] + vel_xyz[0] * (t := fl_s * k / 20), m_xyz[1] + vel_xyz[1] * t, m_xyz[2] + vel_xyz[2] * t - 0.5 * GRAVITY * t * t) for k in range(21)]
        min_clr = _trajectory_obstacle_clearance(arc_pts, obs_list, t_xyz, piece_radius_m, target_thing_id, rim_outer_radius_m, aperture_half_extents_m, opening_normal)
        if min_clr < req_clr:
            if best_fail is None or best_fail.reason == "turret_limit":
                best_fail = BallisticClearanceResult(False, "obstacle_occluded", round(min_clr, 4), None)
            return None
        if not _check_aperture_dispersion(m_xyz, t_xyz, vel_xyz, piece_radius_m, dispersion_sigma_m, opening_normal, rim_outer_radius_m, aperture_half_extents_m):
            best_fail = BallisticClearanceResult(False, "dispersion_clipped", round(min_clr, 4), None)
            return None
        sol_dict = {"vel_xyz": vel_xyz, "flight_s": fl_s, "elev_rad": atan2(vel_xyz[2], max(1e-6, hypot(vel_xyz[0], vel_xyz[1]))), "shot_yaw_rad": shot_yaw, "arc_xyz": [[round(p[0], 3), round(p[1], 3), round(p[2], 3)] for p in arc_pts]}
        return BallisticClearanceResult(True, "ok", round(min_clr if isfinite(min_clr) else 10.0, 4), sol_dict)

    sols_found = False
    if (primary := solve_ballistic_lead(m_xyz, t_xyz, out_port, chassis_vel_xy, opening_normal=opening_normal, rim_outer_radius_m=eff_rim_r, rim_clearance_m=eff_rim_clr)) is not None:
        sols_found = True
        if (hit := _eval_sol(*primary)) is not None:
            return hit
    for k in range(11):
        th = out_port.elev_min_rad + (k / 10.0) * (out_port.elev_max_rad - out_port.elev_min_rad)
        if (sub := solve_ballistic_lead(m_xyz, t_xyz, replace(out_port, elev_min_rad=th, elev_max_rad=th), chassis_vel_xy, opening_normal=opening_normal, rim_outer_radius_m=eff_rim_r, rim_clearance_m=eff_rim_clr)) is not None:
            sols_found = True
            if (hit := _eval_sol(*sub)) is not None:
                return hit
    return best_fail or BallisticClearanceResult(False, ("aperture_angle" if (not sols_found and opening_normal is not None and solve_ballistic_lead(m_xyz, t_xyz, out_port, chassis_vel_xy) is not None) else "no_arc"), 0.0, None)


def _select_out_port(bot_spec: ConceptRobotSpec, target_spec: ScoringTargetSpec) -> OutputPortSpec:
    for out in bot_spec.outputs:
        if out.kind == target_spec.mode and (not target_spec.piece_kinds or not out.pieces or any(piece_matches(out.pieces, pk) for pk in target_spec.piece_kinds)):
            return out
    return bot_spec.output


def _prepare_field_ctx(field_geometry: Any, bot_spec: ConceptRobotSpec, target_spec: ScoringTargetSpec) -> tuple:
    bounds_xy = derive_field_bounds_xy(field_geometry)
    boundary = tuple((float(p[0]), float(p[1])) for p in getattr(field_geometry, "boundary", ())) if field_geometry is not None else ()
    polygons = extract_polygon_obstacles(field_geometry) if field_geometry is not None else ()
    ramps = extract_traversable_ramps(field_geometry) if field_geometry is not None else ()
    return bounds_xy, boundary, polygons, prepare_polygon_obstacles(polygons), ramps, _select_out_port(bot_spec, target_spec), bot_spec.to_envelope()


def _pose_is_feasible(
    xy: tuple[float, float], target_spec: ScoringTargetSpec, bot_spec: ConceptRobotSpec, ctx: tuple,
    graph: CorridorGraph | None, allowed_launch_zones: Sequence[Any], clearance_margin_m: float, dispersion_sigma_m: float, piece_radius_m: float,
) -> tuple[bool, float, float]:
    (bx0, bx1, by0, by1), boundary, polygons, prepared_obs, ramps, out_port, env = ctx
    half_r = 0.5 * max(bot_spec.bumper_x_m, bot_spec.bumper_y_m) + clearance_margin_m
    x, y = xy
    if not (bx0 + half_r <= x <= bx1 - half_r and by0 + half_r <= y <= by1 - half_r):
        return False, 0.0, 0.0
    if (len(boundary) >= 3 and not _pt_in_poly(xy, boundary)) or (ramps and ramp_surface_at(xy, ramps, bot_spec.ground_clearance_m)[0] > 0.0):
        return False, 0.0, 0.0
    if graph is not None and graph.ceiling_zones and not point_allowed_in_zones(xy, graph.ceiling_zones, env, margin_m=clearance_margin_m)[0]:
        return False, 0.0, 0.0
    if allowed_launch_zones and not _point_in_any_zone(xy, allowed_launch_zones):
        return False, 0.0, 0.0
    tx, ty, tz = target_spec.center_xyz
    t_mid = 0.5 * (out_port.turret_min_rad + out_port.turret_max_rad) if out_port.has_turret else 0.0
    base_yaw = heading_error(atan2(ty - y, tx - x) - face_angle(out_port.face) - t_mid, 0.0)
    span = 0.5 * max(0.0, out_port.turret_max_rad - out_port.turret_min_rad) if out_port.has_turret else 0.0
    yaws = (base_yaw,) if span < 0.25 else (base_yaw, heading_error(base_yaw + 0.5 * span, 0.0), heading_error(base_yaw - 0.5 * span, 0.0))
    hx, hy = 0.5 * bot_spec.bumper_x_m + clearance_margin_m, 0.5 * bot_spec.bumper_y_m + clearance_margin_m
    yaw_rad = next((yw for yw in yaws if not (prepared_obs and obb_overlaps_obstacles(xy, yw, hx, hy, bot_spec.ground_clearance_m, bot_spec.stowed_height_m, prepared_obs))), None)
    if yaw_rad is None:
        return False, base_yaw, 0.0
    if out_port.kind == "place":
        dist = hypot(tx - x, ty - y)
        return (0.30 <= dist <= 1.55) and (out_port.place_height_min_m - 0.05 <= tz <= out_port.place_height_max_m + 0.05), yaw_rad, min(dist, 1.0)
    muzzle = compute_muzzle_xyz(xy, yaw_rad, bot_spec, out_port, (tx, ty))
    res = check_ballistic_clearance(
        muzzle, target_spec.center_xyz, out_port, piece_radius_m=piece_radius_m, field_obstacles=polygons,
        target_thing_id=target_spec.opening_key.split(" ", 1)[0] if target_spec.opening_key else None,
        opening_normal=target_spec.opening_normal, rim_outer_radius_m=target_spec.rim_outer_radius_m or None,
        robot_yaw_rad=yaw_rad, dispersion_sigma_m=dispersion_sigma_m, allowed_launch_zones=allowed_launch_zones, rim_clearance_m=target_spec.rim_clearance_m or None,
    )
    return res.feasible, yaw_rad, res.min_obstacle_clearance_m


def sample_feasible_launch_poses(
    target_spec: ScoringTargetSpec, bot_spec: ConceptRobotSpec, field_geometry: Any, graph: CorridorGraph | None, *,
    allowed_launch_zones: Sequence[Any] = (), max_poses: int = 8, clearance_margin_m: float = 0.04,
    dispersion_sigma_m: float = 0.08, piece_radius_m: float = 0.075, _ctx: tuple | None = None,
) -> list[tuple[float, float, float]]:
    """Sample collision-free, ballistically clear ``(x, y, yaw_rad)`` launch poses."""
    ctx = _ctx or _prepare_field_ctx(field_geometry, bot_spec, target_spec)
    out_port, env = ctx[5], ctx[6]
    tx, ty, _ = target_spec.center_xyz
    radii = (0.65, 0.80, 0.95, 1.15) if out_port.kind == "place" else (1.25, 1.75, 2.25, 2.75, 3.35, 4.05, 4.85)
    n_vec = target_spec.opening_normal
    angles = ([atan2(-n_vec[1], -n_vec[0]) + (k - 4) * (pi / 12.0) for k in range(9)]
              if (n_vec is not None and hypot(n_vec[0], n_vec[1]) > 0.35) else [k * (pi / 6.0) for k in range(12)])
    cand_pts = [*target_spec.resolved_poses, *((tx + r * cos(a), ty + r * sin(a)) for r in radii for a in angles)]
    ref_node = next(iter(graph.points.values()), None) if graph is not None else None
    feasible = []
    for pt in cand_pts:
        ok, yaw_rad, clr = _pose_is_feasible(pt, target_spec, bot_spec, ctx, graph, allowed_launch_zones, clearance_margin_m, dispersion_sigma_m, piece_radius_m)
        if ok:
            reach = 0 if (graph is None or ref_node is None or graph.plan_route((ref_node.x_m, ref_node.y_m), pt, env, margin_m=clearance_margin_m).status == "reachable") else 1
            feasible.append((reach, -min(clr, 2.5), abs(hypot(pt[0] - tx, pt[1] - ty) - (0.80 if out_port.kind == "place" else 2.40)), round(pt[0], 3), round(pt[1], 3), round(yaw_rad, 4)))
    feasible.sort()
    picked: list[tuple[float, float, float]] = []
    # Stratify across lateral Y bands so outer underpass-aligned launch poses are represented alongside center poses.
    y_bands: dict[int, list[tuple[float, float, float]]] = {}
    for _, _, _, px, py, pyaw in feasible:
        dy = py - ty
        band = (0 if abs(dy) < 1.0 else (1 if dy >= 1.0 and dy < 2.1 else (2 if dy <= -1.0 and dy > -2.1 else (3 if dy >= 2.1 else 4))))
        y_bands.setdefault(band, []).append((px, py, pyaw))
    for band in (0, 3, 4, 1, 2):
        for cand in y_bands.get(band, ()):
            if all(hypot(cand[0] - qx, cand[1] - qy) >= 0.72 for qx, qy, _ in picked):
                picked.append(cand)
                break
        if len(picked) >= max_poses:
            return picked
    for _, _, _, px, py, pyaw in feasible:
        if all(hypot(px - qx, py - qy) >= 0.72 for qx, qy, _ in picked):
            picked.append((px, py, pyaw))
            if len(picked) >= max_poses:
                return picked
    for _, _, _, px, py, pyaw in feasible:
        if (px, py, pyaw) not in picked and len(picked) < max_poses:
            picked.append((px, py, pyaw))
    return picked


def compute_feasible_scoring_footprint(
    target_spec: ScoringTargetSpec, bot_spec: ConceptRobotSpec, field_geometry: Any, graph: CorridorGraph | None = None, *,
    allowed_launch_zones: Sequence[Any] = (), grid_step_m: float = 0.50, clearance_margin_m: float = 0.04,
    dispersion_sigma_m: float = 0.08, piece_radius_m: float = 0.075,
) -> list[list[tuple[float, float]]]:
    """Generate 2D polygon rings of feasible launch positions for ``target_spec``."""
    ctx = _prepare_field_ctx(field_geometry, bot_spec, target_spec)
    bx0, bx1, by0, by1 = ctx[0]
    tx, ty, _ = target_spec.center_xyz
    max_r = 1.6 if ctx[5].kind == "place" else 5.5
    x_lo, x_hi, y_lo, y_hi = max(bx0, tx - max_r), min(bx1, tx + max_r), max(by0, ty - max_r), min(by1, ty + max_r)
    nx, ny = max(1, int((x_hi - x_lo) / grid_step_m)), max(1, int((y_hi - y_lo) / grid_step_m))
    cells = {(ix, iy) for ix in range(nx) for iy in range(ny)
             if _pose_is_feasible((x_lo + (ix + 0.5) * grid_step_m, y_lo + (iy + 0.5) * grid_step_m),
                                  target_spec, bot_spec, ctx, graph, allowed_launch_zones, clearance_margin_m, dispersion_sigma_m, piece_radius_m)[0]}
    edges: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for ix, iy in cells:
        for chk, a, b in (((ix, iy - 1), (ix, iy), (ix + 1, iy)), ((ix + 1, iy), (ix + 1, iy), (ix + 1, iy + 1)),
                          ((ix, iy + 1), (ix + 1, iy + 1), (ix, iy + 1)), ((ix - 1, iy), (ix, iy + 1), (ix, iy))):
            if chk not in cells:
                edges.setdefault(a, []).append(b)
    def _pop_edge(u: tuple[int, int]) -> tuple[int, int]:
        v = edges[u].pop(0)
        if not edges[u]:
            edges.pop(u)
        return v

    rings: list[list[tuple[float, float]]] = []
    while edges:
        start = min(edges)
        cur, loop = _pop_edge(start), [start]
        while cur != start and cur in edges:
            loop.append(cur)
            cur = _pop_edge(cur)
        if len(loop) >= 4:
            rings.append([(round(x_lo + gx * grid_step_m, 3), round(y_lo + gy * grid_step_m, 3)) for gx, gy in loop])
    return rings


def _collect_piece_scoring_rules(season: Any) -> dict[str, tuple[float, tuple[str, ...]]]:
    if season is None or not hasattr(season, "of_type"):
        return {}, set()
    rules: dict[str, tuple[float, set[str]]] = {}

    def _walk(obj: Any, t_ids: set[str], p_ids: set[str], seen: set[int]) -> bool:
        if obj is None or id(obj) in seen:
            return False
        seen.add(id(obj))
        if isinstance(obj, Achievement):
            if obj.actor is Actor.ROBOT:
                return True
            if obj.actor is Actor.PIECE:
                p_ids.update(unwrap(x).id for x in getattr(obj.test, "involves", ()) if isinstance(unwrap(x), Piece))
            return _walk(getattr(obj, "test", None), t_ids, p_ids, seen)
        if isinstance(obj, Observed):
            if isinstance(getattr(obj, "passage", None), PiecePassage):
                t_ids.add(unwrap(obj.passage.entry).id)
            has_r = False
            for x in getattr(obj, "involves", ()):
                u = unwrap(x)
                if isinstance(u, Piece):
                    p_ids.add(u.id)
                elif isinstance(u, Thing) and u.id.startswith("thing."):
                    t_ids.add(u.id)
                elif isinstance(u, Achievement):
                    has_r |= _walk(u, t_ids, p_ids, seen)
            return has_r or any(_walk(c, t_ids, p_ids, seen) for c in getattr(obj, "conditions", ()))
        if isinstance(obj, Measured):
            return _walk(unwrap(getattr(obj, "subject", None)), t_ids, p_ids, seen)
        if isinstance(obj, Touches):
            return any((isinstance(unwrap(x), Thing) and unwrap(x).id.startswith("thing.") and bool(t_ids.add(unwrap(x).id)))
                       or (isinstance(unwrap(x), Achievement) and _walk(unwrap(x), t_ids, p_ids, seen)) for x in getattr(obj, "things", ()))
        return False

    for aw in season.of_type(Award):
        ach = unwrap(aw.achievement)
        if getattr(ach, "actor", None) is not Actor.ALLIANCE:
            continue
        pts = float(aw.value.si) if hasattr(getattr(aw, "value", None), "si") else 1.0
        t_ids, p_ids = set(), set()
        if not _walk(ach, t_ids, p_ids, set()) and p_ids:
            for tid in t_ids:
                prev = rules.get(tid, (0.0, set()))
                rules[tid] = (max(prev[0], max(0.5, pts)), prev[1] | p_ids)
    from .balance_ownership import discover_balance_and_route_rules

    extra, route_ids = discover_balance_and_route_rules(season)
    for k, (pts, pset) in extra.items():
        prev = rules.get(k, (0.0, set()))
        rules[k] = (max(prev[0], pts), prev[1] | pset)
    return {k: (v[0], tuple(sorted(v[1]))) for k, v in rules.items()}, route_ids


def _item_center_xyz(it: Any) -> tuple[float, float, float] | None:
    if (pts := list(getattr(it, "outline", ()))) and len(pts[0]) >= 3:
        vals = [(float(p[0]), float(p[1]), float(p[2])) for p in pts]
        return (sum(p[0] for p in vals) / len(vals), sum(p[1] for p in vals) / len(vals), sum(p[2] for p in vals) / len(vals)) if all(isfinite(v) for p in vals for v in p) else None
    if getattr(it, "center", None) is not None and len(it.center) >= 3:
        c = tuple(float(v) for v in it.center[:3])
        return c if all(isfinite(v) for v in c) else None
    if (pcs := list(getattr(it, "pieces", ()))):
        pts_xy, z_vals = [pt for pc in pcs for pt in getattr(pc, "plan", ())], [float(pc.band[1]) for pc in pcs if isfinite(float(pc.band[1]))]
        return (sum(float(p[0]) for p in pts_xy) / len(pts_xy), sum(float(p[1]) for p in pts_xy) / len(pts_xy), max(z_vals)) if (pts_xy and z_vals) else None
    return None


def _validate_support_ok(placements: PlacementLedger | None, sup_key: str) -> bool:
    try:
        if placements is not None:
            placements.validate_support(sup_key)
        return True
    except ValueError:
        return False


def _collect_supply_things(season: Any) -> set[str]:
    if season is None or not hasattr(season, "of_type"):
        return set()
    return {
        dst.id for r in season.of_type(Route)
        for src, dst in ((unwrap(getattr(r, "from_", None)), unwrap(getattr(r, "into", None))),)
        if isinstance(dst, Thing) and (getattr(src, "kind", None) is ThingKind.PERSON or str(getattr(src, "id", "")).startswith("zone."))
    }


def _infer_blue_sign(items: Sequence[Any], cx: float) -> float:
    """Infer whether ``Alliance.BLUE`` lies on the ``-x`` (``-1.0``) or ``+x`` (``+1.0``) side of ``cx``."""
    prefixes = ("zone.alliance-", "zone.tarmac-", "zone.robot-starting-", "zone.wing")
    xs: list[float] = []
    for it in items:
        if getattr(it, "alliance", None) is not Alliance.BLUE:
            continue
        if not str(getattr(it, "of", "")).startswith(prefixes):
            continue
        outline = getattr(it, "outline", ())
        if outline:
            xs.append(sum(float(p[0]) for p in outline) / len(outline))
        elif getattr(it, "center", None):
            xs.append(float(it.center[0]))
        else:
            for pc in getattr(it, "pieces", ()):
                plan = getattr(pc, "plan", ())
                if plan:
                    xs.append(sum(float(p[0]) for p in plan) / len(plan))
    if not xs:
        return -1.0
    return -1.0 if (sum(xs) / len(xs)) <= cx else 1.0


def discover_scoring_targets_from_field(
    season: Any, field_geometry: Any, bot_spec: ConceptRobotSpec | None = None, graph: CorridorGraph | None = None,
) -> list[ScoringTargetSpec]:
    """Discover season-neutral ranged and placement ``ScoringTargetSpec``s from native rules and geometry."""
    if field_geometry is None:
        return []
    (rules, route_ids), supply_things = _collect_piece_scoring_rules(season), _collect_supply_things(season)
    ref_bot = bot_spec or ConceptRobotSpec(
        "ref", "Ref", 0.68, 0.68, 0.08, 0.55, 2.0, 0.35, 45.0, 4.5, 4.5, 5.0, 4, 0.1,
        (IntakePortSpec("in", "front", 0.50, 0.15, 0.6, 0.3),),
        (OutputPortSpec("out_r", "front", "ranged", 0.3, release_height_m=0.50, launch_speed_min_mps=4.5, launch_speed_max_mps=12.5, elev_min_rad=0.45, elev_max_rad=1.28),
         OutputPortSpec("out_p", "front", "place", 0.4, place_height_min_m=0.20, place_height_max_m=1.95)),
    )
    items = list(getattr(field_geometry, "items", ()))
    intuited = intuit_after_score_by_opening(season, field_geometry, ()) if season is not None else {}
    placements = PlacementLedger(season, field_geometry) if (season is not None and hasattr(season, "of_type")) else None
    guards = extract_launch_zone_guards(season, field_geometry) if (season is not None and hasattr(season, "of_type")) else {}
    bounds_xy = derive_field_bounds_xy(field_geometry)
    bx0, bx1, by0, by1 = bounds_xy
    cx = 0.5 * (bx0 + bx1)
    blue_sign = _infer_blue_sign(items, cx)
    claimed, targets = set(), []
    row_fn = (lambda tid: season.rows.get(tid)) if (season is not None and hasattr(season, "rows")) else (lambda _t: None)
    children_of: dict[str, set[str]] = {}
    if season is not None and hasattr(season, "of_type"):
        for th in season.of_type(Thing):
            for par in getattr(th, "part_of", ()) or ():
                children_of.setdefault(unwrap(par).id, set()).add(th.id)

    def _rule_for(tid: str):
        if tid in rules:
            return (*rules[tid], {tid})
        for par in getattr(row_fn(tid), "part_of", ()) or ():
            pid = unwrap(par).id
            if pid in rules:
                return (*rules[pid], {pid})
        return None

    def _inside_pad(ox: float, oy: float, pad: float = 0.60) -> bool:
        return (bx0 - pad) <= ox <= (bx1 + pad) and (by0 - pad) <= oy <= (by1 + pad)

    ctx_r = _prepare_field_ctx(field_geometry, ref_bot, ScoringTargetSpec("BLUE", "", (0, 0, 1), (0, 0), mode="ranged"))
    ctx_p = (*ctx_r[:5], _select_out_port(ref_bot, ScoringTargetSpec("BLUE", "", (0, 0, 1), (0, 0), mode="place")), ctx_r[6])
    for it in items:
        if getattr(it, "kind", None) != GeometryKind.OPENING or not str(getattr(it, "of", "")).startswith("thing."):
            continue
        raw_al = getattr(it, "alliance", None)
        is_alliance = isinstance(raw_al, Alliance)
        emit_als = (raw_al.name,) if is_alliance else ("BLUE", "RED")
        key_al = raw_al.name.lower() if is_alliance else "none"
        if (center := _item_center_xyz(it)) is None or not _inside_pad(center[0], center[1]):
            continue
        match = _rule_for(it.of)
        if rules:
            if match is None:
                continue
            prio, p_kinds, parents = match
            claimed.update(parents)
        elif it.of in supply_things or center[2] < 0.15:
            continue
        else:
            prio, p_kinds = 1.0, ()
        ox, oy, oz = center
        nz = float(it.through[2]) if len(getattr(it, "through", ())) >= 3 else 0.0
        mode = "ranged" if (oz >= 0.70 or nz < -0.5) else "place"
        if bot_spec is not None:
            has_r = any(o.kind == "ranged" and (not p_kinds or not o.pieces or any(piece_matches(o.pieces, pk) for pk in p_kinds)) for o in bot_spec.outputs)
            has_p = any(o.kind == "place" and o.place_height_min_m - 0.03 <= oz <= o.place_height_max_m + 0.03 and (not p_kinds or not o.pieces or any(piece_matches(o.pieces, pk) for pk in p_kinds)) for o in bot_spec.outputs)
            if oz < 1.20 and abs(nz) <= 0.5 and has_p and not has_r:
                mode = "place"
            elif (mode == "ranged" and not has_r) or (mode == "place" and not has_p):
                continue
        for al in emit_als:
            base = ScoringTargetSpec(al, f"{it.of} {key_al} {it.copy}", (round(ox, 3), round(oy, 3), round(max(0.25, oz), 3)), (round(ox, 3), round(oy, 3)), mode=mode, piece_kinds=p_kinds, priority=round(prio, 2))
            hydrated, _ = _hydrate_one_target_opening(field_geometry, base, 0.075, intuited)
            is_central = abs(ox - cx) < 0.5
            poses = sample_feasible_launch_poses(hydrated, ref_bot, field_geometry, graph, allowed_launch_zones=[zp for _, polys in guards.get((al, it.of), ()) for zp in polys], max_poses=(12 if is_central else 4), _ctx=(ctx_r if mode == "ranged" else ctx_p))
            al_sign = blue_sign if al == "BLUE" else -blue_sign
            if poses and is_central:
                poses.sort(key=lambda p: 0 if (p[0] - cx) * al_sign > 0.1 else (1 if (p[0] - cx) * al_sign >= -0.1 else 2))
                poses = poses[:4]
            fb_dx = (1.8 * al_sign) if is_central else (1.8 if ox < cx else -1.8)
            s_xys = tuple((p[0], p[1]) for p in poses) if poses else ((round(ox + fb_dx, 3), round(oy, 3)),)
            targets.append(replace(hydrated, shoot_xy=s_xys[0], shoot_poses_xy=s_xys))
    for it in items:
        if getattr(it, "kind", None) != GeometryKind.SHAPE or not str(getattr(it, "of", "")).startswith("thing.") or not rules or it.of in claimed:
            continue
        match = _rule_for(it.of)
        if match is None or bool(match[2] & claimed) or (center := _item_center_xyz(it)) is None or not _inside_pad(center[0], center[1]):
            continue
        raw_al = getattr(it, "alliance", None)
        is_al = isinstance(raw_al, Alliance)
        key_al = raw_al.name.lower() if is_al else "none"
        th_row = row_fn(it.of)
        is_two_copy_plate = (
            getattr(th_row, "kind", None) is ThingKind.MOVING_STRUCTURE
            and hasattr(getattr(th_row, "copies", None), "si")
            and int(th_row.copies.si) == 2
        )
        emit_als = ((("BLUE" if it.copy == 1 else "RED"),) if is_two_copy_plate else ((raw_al.name,) if is_al else ("BLUE", "RED")))
        ox, oy, oz = center
        is_route_bank = it.of in route_ids
        if is_route_bank:
            oz = min(oz, 0.25)
        prio, p_kinds = match[0], match[1]
        sup_key = f"{it.of} {key_al} {it.copy}"
        if not _validate_support_ok(placements, sup_key):
            continue
        if bot_spec is not None and not any(o.kind == "place" and o.place_height_min_m - 0.03 <= oz <= o.place_height_max_m + 0.03 and oz <= bot_spec.max_height_m + 0.10 for o in bot_spec.outputs):
            continue
        for al in emit_als:
            cand = ScoringTargetSpec(al, "", (round(ox, 3), round(oy, 3), round(max(0.20, oz), 3)), (round(ox, 3), round(oy, 3)), mode="place", support_key=sup_key, piece_kinds=p_kinds, after_score=("leave" if is_route_bank else "rest"), priority=round(prio, 2))
            poses = sample_feasible_launch_poses(cand, ref_bot, field_geometry, graph, max_poses=3, _ctx=ctx_p)
            s_xys = tuple((p[0], p[1]) for p in poses) if poses else ((round(ox + (0.72 if ox < cx else -0.72), 3), round(oy, 3)),)
            targets.append(replace(cand, shoot_xy=s_xys[0], shoot_poses_xy=s_xys))
    targets.sort(key=lambda t: (-t.priority, t.alliance, t.resolved_id))
    return targets
