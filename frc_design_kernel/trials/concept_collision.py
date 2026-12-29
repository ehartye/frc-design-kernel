"""Season-neutral 2D SAT rotated-OBB collision resolution and 3D ramp geometry helpers.

Pure standard library (no NumPy or MuJoCo). Used by both the fast kinematic
simulator (robot-vs-robot, robot-vs-field-polygon, and boundary OBB resolution
plus 3D ramp poses) and the MuJoCo XML builder (double-sloped convex ramp meshes).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import atan2, cos, hypot, sin

from .concept_geometry import PolygonObstacle, ear_clip_triangulate, point_in_polygon
from .concept_season_env import build_ramp_mjcf_vertices


@dataclass(frozen=True, slots=True)
class PreparedObstacle:
    """Precomputed AABB and convex polygon parts for fast exact 2D SAT queries."""

    key: str
    z0: float
    z1: float
    aabb: tuple[float, float, float, float]
    parts: tuple[tuple[tuple[float, float], ...], ...]


def _is_convex_ccw(plan: Sequence[tuple[float, float]]) -> bool:
    n = len(plan)
    if n < 3:
        return False
    for i in range(n):
        ax, ay = plan[i]
        bx, by = plan[(i + 1) % n]
        cx, cy = plan[(i + 2) % n]
        if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) < -1e-9:
            return False
    return True


def prepare_polygon_obstacles(polygons: Sequence[PolygonObstacle]) -> tuple[PreparedObstacle, ...]:
    """Precompute AABBs and convex decompositions for polygon obstacles."""
    out: list[PreparedObstacle] = []
    for obs in polygons:
        if len(obs.plan) < 3:
            continue
        xs = [p[0] for p in obs.plan]
        ys = [p[1] for p in obs.plan]
        aabb = (min(xs), max(xs), min(ys), max(ys))
        if _is_convex_ccw(obs.plan):
            parts: tuple[tuple[tuple[float, float], ...], ...] = (tuple(obs.plan),)
        else:
            tris = ear_clip_triangulate(obs.plan)
            if not tris:
                continue
            parts = tuple(tris)
        out.append(PreparedObstacle(obs.key, obs.z0, obs.z1, aabb, parts))
    return tuple(out)


def obb_corners(pos: tuple[float, float], yaw: float, hx: float, hy: float) -> tuple[tuple[float, float], ...]:
    """Return the 4 CCW world-space corners of a rotated bumper OBB."""
    px, py = float(pos[0]), float(pos[1])
    c, s = cos(yaw), sin(yaw)
    cx, sx = c * hx, s * hx
    cy, sy = c * hy, s * hy
    return (
        (px - cx + sy, py - sx - cy),
        (px + cx + sy, py + sx - cy),
        (px + cx - sy, py + sx + cy),
        (px - cx - sy, py - sx + cy),
    )


def _project_poly(poly: Sequence[tuple[float, float]], ax: float, ay: float) -> tuple[float, float]:
    lo = hi = poly[0][0] * ax + poly[0][1] * ay
    for px, py in poly[1:]:
        v = px * ax + py * ay
        if v < lo:
            lo = v
        elif v > hi:
            hi = v
    return lo, hi


def sat_convex_mtv(
    poly_a: Sequence[tuple[float, float]],
    poly_b: Sequence[tuple[float, float]],
) -> tuple[float, float, float] | None:
    """Return ``(nx, ny, depth)`` pushing ``poly_a`` out of ``poly_b``, or ``None`` if separated."""
    min_ov = float("inf")
    best_nx, best_ny = 0.0, 0.0
    for poly in (poly_a, poly_b):
        n = len(poly)
        for i in range(n):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % n]
            ex, ey = x1 - x0, y1 - y0
            el = hypot(ex, ey)
            if el <= 1e-9:
                continue
            nx, ny = ey / el, -ex / el
            lo_a, hi_a = _project_poly(poly_a, nx, ny)
            lo_b, hi_b = _project_poly(poly_b, nx, ny)
            ov = min(hi_a, hi_b) - max(lo_a, lo_b)
            if ov <= 1e-9:
                return None
            if ov < min_ov:
                min_ov, best_nx, best_ny = ov, nx, ny
    ca_x = sum(p[0] for p in poly_a) / len(poly_a)
    ca_y = sum(p[1] for p in poly_a) / len(poly_a)
    cb_x = sum(p[0] for p in poly_b) / len(poly_b)
    cb_y = sum(p[1] for p in poly_b) / len(poly_b)
    if (ca_x - cb_x) * best_nx + (ca_y - cb_y) * best_ny < 0.0:
        best_nx, best_ny = -best_nx, -best_ny
    return (best_nx, best_ny, min_ov)


def obb_overlaps_obstacles(
    pos: tuple[float, float],
    yaw: float,
    hx: float,
    hy: float,
    z_low: float,
    z_high: float,
    prepared_obs: Sequence[PreparedObstacle],
    tol_m: float = 0.008,
) -> bool:
    """Return True when a robot's rotated bumper OBB overlaps any height-banded obstacle."""
    if not prepared_obs:
        return False
    px, py = float(pos[0]), float(pos[1])
    c, s = abs(cos(yaw)), abs(sin(yaw))
    ext_x, ext_y = c * hx + s * hy, s * hx + c * hy
    obb = obb_corners(pos, yaw, hx, hy)
    for obs in prepared_obs:
        if obs.z0 >= z_high - 0.01 or obs.z1 <= z_low + 0.01:
            continue
        x0, x1, y0, y1 = obs.aabb
        if px + ext_x < x0 or px - ext_x > x1 or py + ext_y < y0 or py - ext_y > y1:
            continue
        for part in obs.parts:
            mtv = sat_convex_mtv(obb, part)
            if mtv is not None and mtv[2] > tol_m:
                return True
    return False


def robots_overlap_obb(
    pos_a: tuple[float, float],
    yaw_a: float,
    hx_a: float,
    hy_a: float,
    pos_b: tuple[float, float],
    yaw_b: float,
    hx_b: float,
    hy_b: float,
    tol_m: float = 0.008,
) -> bool:
    """Return True when two robots' rotated bumper OBBs overlap by more than ``tol_m``."""
    if hypot(pos_a[0] - pos_b[0], pos_a[1] - pos_b[1]) >= hypot(hx_a, hy_a) + hypot(hx_b, hy_b):
        return False
    mtv = sat_convex_mtv(obb_corners(pos_a, yaw_a, hx_a, hy_a), obb_corners(pos_b, yaw_b, hx_b, hy_b))
    return mtv is not None and mtv[2] > tol_m


def _damp_inward_vel(vel: tuple[float, float], nx: float, ny: float) -> tuple[float, float]:
    vn = vel[0] * nx + vel[1] * ny
    if vn < 0.0:
        return (vel[0] - vn * nx, vel[1] - vn * ny)
    return vel


def _clamp_obb_to_boundary(
    pos: tuple[float, float],
    yaw: float,
    hx: float,
    hy: float,
    bounds_xy: tuple[float, float, float, float],
    boundary_xy: Sequence[tuple[float, float]],
) -> tuple[float, float]:
    x_lo, x_hi, y_lo, y_hi = bounds_xy
    c, s = abs(cos(yaw)), abs(sin(yaw))
    ext_x, ext_y = c * hx + s * hy, s * hx + c * hy
    nx = max(x_lo + ext_x, min(x_hi - ext_x, float(pos[0])))
    ny = max(y_lo + ext_y, min(y_hi - ext_y, float(pos[1])))
    if len(boundary_xy) >= 3:
        for corner in obb_corners((nx, ny), yaw, hx, hy):
            if point_in_polygon(corner, boundary_xy):
                continue
            best_d2, bx, by = float("inf"), corner[0], corner[1]
            n = len(boundary_xy)
            for i in range(n):
                ax, ay = boundary_xy[i]
                cx, cy = boundary_xy[(i + 1) % n]
                dx, dy = cx - ax, cy - ay
                l2 = dx * dx + dy * dy
                t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((corner[0] - ax) * dx + (corner[1] - ay) * dy) / l2))
                qx, qy = ax + t * dx, ay + t * dy
                d2 = (corner[0] - qx) ** 2 + (corner[1] - qy) ** 2
                if d2 < best_d2:
                    best_d2, bx, by = d2, qx, qy
            nx += bx - corner[0]
            ny += by - corner[1]
    return (nx, ny)


def _push_robot_from_obstacles(
    rid: str,
    spec,
    st: dict,
    hx: float,
    hy: float,
    prepared_obs: Sequence[PreparedObstacle],
    static_obstacles: Sequence,
) -> None:
    pos, yaw = st["pos"][rid], st["yaw"][rid]
    z_base = float(st.get("z_off", {}).get(rid, 0.0))
    z_low = z_base + spec.ground_clearance_m
    z_high = z_base + spec.stowed_height_m + st["lift_ext"][rid]
    rad = hypot(hx, hy)
    if prepared_obs:
        px, py = pos
        for obs in prepared_obs:
            if obs.z0 >= z_high - 0.01 or obs.z1 <= z_low + 0.01:
                continue
            x0, x1, y0, y1 = obs.aabb
            if px + rad < x0 or px - rad > x1 or py + rad < y0 or py - rad > y1:
                continue
            for part in obs.parts:
                mtv = sat_convex_mtv(obb_corners((px, py), yaw, hx, hy), part)
                if mtv is not None and mtv[2] > 1e-4:
                    nx, ny, depth = mtv
                    px += nx * (depth + 0.002)
                    py += ny * (depth + 0.002)
                    st["vel"][rid] = _damp_inward_vel(st["vel"][rid], nx, ny)
        st["pos"][rid] = (px, py)
    elif static_obstacles:
        px, py = pos
        for obs in static_obstacles:
            dx, dy = px - obs.x_m, py - obs.y_m
            d = hypot(dx, dy)
            min_d = rad + obs.radius_m
            if 1e-6 < d < min_d:
                ux, uy = dx / d, dy / d
                px, py = obs.x_m + ux * (min_d + 0.002), obs.y_m + uy * (min_d + 0.002)
                st["vel"][rid] = _damp_inward_vel(st["vel"][rid], ux, uy)
        st["pos"][rid] = (px, py)


def resolve_kinematic_collisions(
    robots: Sequence,
    st: dict,
    bounds_xy: tuple[float, float, float, float],
    prepared_obs: Sequence[PreparedObstacle],
    boundary_xy: Sequence[tuple[float, float]],
    static_obstacles: Sequence = (),
    *,
    passes: int = 8,
    tol_m: float = 0.008,
    prev_pos: dict[str, tuple[float, float]] | None = None,
    prev_yaw: dict[str, float] | None = None,
) -> tuple[set[str], set[str]]:
    """Coupled multi-pass OBB separation for robot-vs-robot, field polygons, and boundary."""
    dims = {e.id: (0.5 * e.spec.bumper_x_m, 0.5 * e.spec.bumper_y_m) for e in robots}
    radii = {rid: hypot(hx, hy) for rid, (hx, hy) in dims.items()}
    weights: dict[str, float] = {}
    for e in robots:
        rid = e.id
        if st["latched"][rid] is not None:
            weights[rid] = 0.0
        else:
            dec = st["ai_dec"][rid]
            stationary = dec is not None and dec.action in ("stop", "deliver", "climb", "stage_for_window", "ferry_release")
            weights[rid] = (0.25 if stationary else 1.0) / max(15.0, float(e.spec.mass_kg))
    n = len(robots)

    def _run_passes(count: int) -> None:
        for _ in range(max(1, count)):
            for i in range(n):
                ri = robots[i].id
                hxi, hyi = dims[ri]
                for j in range(i + 1, n):
                    rj = robots[j].id
                    hxj, hyj = dims[rj]
                    pi, pj = st["pos"][ri], st["pos"][rj]
                    if hypot(pi[0] - pj[0], pi[1] - pj[1]) >= radii[ri] + radii[rj]:
                        continue
                    mtv = sat_convex_mtv(obb_corners(pi, st["yaw"][ri], hxi, hyi), obb_corners(pj, st["yaw"][rj], hxj, hyj))
                    if mtv is None or mtv[2] <= 1e-4:
                        continue
                    nx, ny, depth = mtv
                    wi, wj = weights[ri], weights[rj]
                    wsum = wi + wj
                    if wsum <= 1e-12:
                        continue
                    push = depth + 0.002
                    si, sj = wi / wsum, wj / wsum
                    st["pos"][ri] = (pi[0] + nx * push * si, pi[1] + ny * push * si)
                    st["pos"][rj] = (pj[0] - nx * push * sj, pj[1] - ny * push * sj)
                    if si > 0.0:
                        st["vel"][ri] = _damp_inward_vel(st["vel"][ri], nx, ny)
                    if sj > 0.0:
                        st["vel"][rj] = _damp_inward_vel(st["vel"][rj], -nx, -ny)
            for e in robots:
                rid = e.id
                hx, hy = dims[rid]
                _push_robot_from_obstacles(rid, e.spec, st, hx, hy, prepared_obs, static_obstacles)
                st["pos"][rid] = _clamp_obb_to_boundary(st["pos"][rid], st["yaw"][rid], hx, hy, bounds_xy, boundary_xy)

    _run_passes(passes)
    if prev_pos is not None and prev_yaw is not None:
        reverted = False
        for e in robots:
            rid = e.id
            hx, hy = dims[rid]
            z_base = float(st.get("z_off", {}).get(rid, 0.0))
            if obb_overlaps_obstacles(st["pos"][rid], st["yaw"][rid], hx, hy, z_base + e.spec.ground_clearance_m, z_base + e.spec.stowed_height_m + st["lift_ext"][rid], prepared_obs, tol_m):
                st["pos"][rid] = prev_pos[rid]
                st["yaw"][rid] = prev_yaw[rid]
                st["vel"][rid] = (0.0, 0.0)
                reverted = True
        if reverted:
            _run_passes(4)
    for e in robots:
        rid = e.id
        px, py = st["pos"][rid]
        for h_i, idx in enumerate(st["held"][rid]):
            st["stock_pos"][idx] = [px, py, 0.25 + 0.06 * (h_i % 4)]
    robot_ov: set[str] = set()
    for i in range(n):
        ri = robots[i].id
        hxi, hyi = dims[ri]
        for j in range(i + 1, n):
            rj = robots[j].id
            hxj, hyj = dims[rj]
            if robots_overlap_obb(st["pos"][ri], st["yaw"][ri], hxi, hyi, st["pos"][rj], st["yaw"][rj], hxj, hyj, tol_m):
                robot_ov.add(ri)
                robot_ov.add(rj)
    obs_ov: set[str] = set()
    for e in robots:
        rid = e.id
        hx, hy = dims[rid]
        z_base = float(st.get("z_off", {}).get(rid, 0.0))
        if obb_overlaps_obstacles(st["pos"][rid], st["yaw"][rid], hx, hy, z_base + e.spec.ground_clearance_m, z_base + e.spec.stowed_height_m + st["lift_ext"][rid], prepared_obs, tol_m):
            obs_ov.add(rid)
    return robot_ov, obs_ov


def _quat_mul(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def _max_ramp_z_at(xy: tuple[float, float], ramps: Sequence, clearance_m: float) -> float:
    best_z = 0.0
    for ramp in ramps:
        if clearance_m < ramp.min_clearance_m or not point_in_polygon(xy, ramp.plan):
            continue
        xs = [p[0] for p in ramp.plan]
        ys = [p[1] for p in ramp.plan]
        sx, sy = max(xs) - min(xs), max(ys) - min(ys)
        if sx <= sy and sx > 1e-4:
            cx, half = 0.5 * (min(xs) + max(xs)), 0.5 * sx
            z_r = max(0.0, ramp.height_m * (1.0 - abs(xy[0] - cx) / half))
        elif sy > 1e-4:
            cy, half = 0.5 * (min(ys) + max(ys)), 0.5 * sy
            z_r = max(0.0, ramp.height_m * (1.0 - abs(xy[1] - cy) / half))
        else:
            z_r = 0.0
        if z_r > best_z:
            best_z = z_r
    return best_z


def ramp_pose_3d(
    xy: tuple[float, float],
    yaw: float,
    ramps: Sequence,
    clearance_m: float = 0.05,
    wheelbase_m: float = 0.56,
    track_m: float = 0.56,
) -> tuple[float, tuple[float, float, float, float]]:
    """Return ``(z_offset_m, (qw, qx, qy, qz))`` for a two-axle robot riding overlapping ramps."""
    q_yaw = (cos(yaw * 0.5), 0.0, 0.0, sin(yaw * 0.5))
    if not ramps:
        return 0.0, q_yaw
    c, s = cos(yaw), sin(yaw)
    hw, ht = 0.5 * max(0.1, wheelbase_m), 0.5 * max(0.1, track_m)
    z_c = _max_ramp_z_at(xy, ramps, clearance_m)
    z_f = _max_ramp_z_at((xy[0] + c * hw, xy[1] + s * hw), ramps, clearance_m)
    z_r = _max_ramp_z_at((xy[0] - c * hw, xy[1] - s * hw), ramps, clearance_m)
    z_l = _max_ramp_z_at((xy[0] - s * ht, xy[1] + c * ht), ramps, clearance_m)
    z_ri = _max_ramp_z_at((xy[0] + s * ht, xy[1] - c * ht), ramps, clearance_m)
    z_off = max(z_c, 0.5 * (z_f + z_r), 0.5 * (z_l + z_ri))
    if z_off <= 1e-6:
        return 0.0, q_yaw
    pitch = -atan2(z_f - z_r, 2.0 * hw)
    roll = atan2(z_l - z_ri, 2.0 * ht)
    q_pitch = (cos(pitch * 0.5), 0.0, sin(pitch * 0.5), 0.0)
    q_roll = (cos(roll * 0.5), sin(roll * 0.5), 0.0, 0.0)
    return z_off, _quat_mul(q_yaw, _quat_mul(q_pitch, q_roll))
