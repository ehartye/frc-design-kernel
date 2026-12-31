"""3D parabolic projectile occlusion, high-arc re-solve, and close-contact aim perturbation.

Pure standard library — keeps ``concept_kinematic.py`` and ``concept_kinematic_ports.py`` concise.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import cos, degrees, hypot, sin, sqrt, tan

from .concept_spec import GRAVITY, solve_ballistic_lead


def check_projectile_occlusion(
    muzzle_xyz: Sequence[float],
    vel_xyz: Sequence[float],
    flight_s: float,
    opponents: Sequence[tuple[str, tuple[float, float], float, float, float, float]],
    *,
    piece_radius_m: float = 0.075,
    n_samples: int = 24,
) -> dict | None:
    """Sample parabolic flight against opponent footprints and live heights.

    Each opponent entry is ``(robot_id, (x, y), yaw_rad, half_x_m, half_y_m, top_z_m)``.
    Returns hit metadata dict if intercepted, or ``None`` when clear.
    """
    if not opponents or flight_s <= 0.0:
        return None
    mx, my, mz = float(muzzle_xyz[0]), float(muzzle_xyz[1]), float(muzzle_xyz[2])
    vx, vy, vz = float(vel_xyz[0]), float(vel_xyz[1]), float(vel_xyz[2])
    r = max(0.0, float(piece_radius_m))
    steps = max(8, int(n_samples))
    for k in range(1, steps + 1):
        tau = flight_s * (k / steps)
        px = mx + vx * tau
        py = my + vy * tau
        pz = mz + vz * tau - 0.5 * GRAVITY * tau * tau
        for opp_id, (ox, oy), yaw, hx, hy, top_z in opponents:
            if pz > float(top_z) + r:
                continue
            dx, dy = px - float(ox), py - float(oy)
            c, s = cos(yaw), sin(yaw)
            lx = c * dx + s * dy
            ly = -s * dx + c * dy
            if abs(lx) <= float(hx) + r and abs(ly) <= float(hy) + r:
                return {
                    "blocker_id": opp_id,
                    "t": tau,
                    "hit_xyz": (px, py, max(r, pz)),
                }
    return None


def _try_high_arc_solution(
    muzzle_xyz: Sequence[float],
    target_xyz: Sequence[float],
    output: object,
    opponents: Sequence[tuple[str, tuple[float, float], float, float, float, float]],
    chassis_vel_xy: Sequence[float] | None,
    *,
    piece_radius_m: float,
    opening_normal: tuple[float, float, float] | None,
    rim_outer_radius_m: float,
    rim_clearance_m: float,
) -> tuple[tuple[float, float, float], float] | None:
    dx = float(target_xyz[0]) - float(muzzle_xyz[0])
    dy = float(target_xyz[1]) - float(muzzle_xyz[1])
    dz = float(target_xyz[2]) - float(muzzle_xyz[2])
    d = hypot(dx, dy)
    if d < 0.25:
        return None
    ux, uy = dx / d, dy / d
    vx_c = float(chassis_vel_xy[0]) if chassis_vel_xy is not None else 0.0
    vy_c = float(chassis_vel_xy[1]) if chassis_vel_xy is not None else 0.0
    mz, tz = float(muzzle_xyz[2]), float(target_xyz[2])
    is_top = opening_normal is not None and opening_normal[2] < -0.5
    min_drop = 0.08 if is_top else 0.035
    el_lo, el_hi = float(output.elev_min_rad), float(output.elev_max_rad)
    for k in range(24, -1, -1):
        theta = el_lo + (k / 24.0) * (el_hi - el_lo)
        denom = d * tan(theta) - dz
        if denom <= min_drop:
            continue
        c_th = cos(theta)
        v2 = GRAVITY * d * d / (2.0 * c_th * c_th * denom)
        if v2 <= 0.0:
            continue
        v = sqrt(v2)
        vh = v * c_th
        vwx, vwy, vwz = ux * vh, uy * vh, v * sin(theta)
        v_rel = sqrt((vwx - vx_c) ** 2 + (vwy - vy_c) ** 2 + vwz * vwz)
        if not (output.launch_speed_min_mps <= v_rel <= output.launch_speed_max_mps):
            continue
        fl_s = d / max(vh, 1e-6)
        if opening_normal is not None:
            vz_arr = vwz - GRAVITY * fl_s
            if vwx * opening_normal[0] + vwy * opening_normal[1] + vz_arr * opening_normal[2] <= 0.05:
                continue
            if is_top and rim_outer_radius_m > 0.0:
                t_lip = (d - rim_outer_radius_m) / max(vh, 1e-6)
                if vz_arr >= -0.15 or (mz + vwz * t_lip - 0.5 * GRAVITY * t_lip * t_lip < tz + rim_clearance_m):
                    continue
        vel = (vwx, vwy, vwz)
        if check_projectile_occlusion(muzzle_xyz, vel, fl_s, opponents, piece_radius_m=piece_radius_m) is None:
            return vel, fl_s
    return None


def solve_unobstructed_ballistic_lead(
    muzzle_xyz: Sequence[float],
    target_xyz: Sequence[float],
    output: object,
    opponents: Sequence[tuple[str, tuple[float, float], float, float, float, float]],
    chassis_vel_xy: Sequence[float] | None = None,
    *,
    piece_radius_m: float = 0.075,
    opening_normal: tuple[float, float, float] | None = None,
    rim_outer_radius_m: float = 0.0,
    rim_clearance_m: float = 0.0,
) -> tuple[tuple[float, float, float], float, dict | None] | None:
    """Solve ballistic launch, trying higher elevation or turret pan if an opponent occludes the arc.

    Returns ``(vel_xyz, flight_s, occlusion_hit)`` where ``occlusion_hit`` is ``None`` when clear,
    or ``None`` when no nominal ballistic solution exists.
    """
    base = solve_ballistic_lead(
        muzzle_xyz, target_xyz, output, chassis_vel_xy,
        opening_normal=opening_normal, rim_outer_radius_m=rim_outer_radius_m, rim_clearance_m=rim_clearance_m,
    )
    if base is None:
        return None
    vel, fl_s = base
    hit = check_projectile_occlusion(muzzle_xyz, vel, fl_s, opponents, piece_radius_m=piece_radius_m)
    if hit is None:
        return vel, fl_s, None
    can_adjust_elev = degrees(float(output.elev_max_rad) - float(output.elev_min_rad)) > 8.0
    can_pan_turret = bool(output.has_turret and (float(output.turret_max_rad) - float(output.turret_min_rad)) > 1e-6)
    if can_adjust_elev or can_pan_turret:
        alt = _try_high_arc_solution(
            muzzle_xyz, target_xyz, output, opponents, chassis_vel_xy,
            piece_radius_m=piece_radius_m, opening_normal=opening_normal,
            rim_outer_radius_m=rim_outer_radius_m, rim_clearance_m=rim_clearance_m,
        )
        if alt is not None:
            return alt[0], alt[1], None
    return vel, fl_s, hit


def contact_perturbation_rad(
    self_xy: tuple[float, float],
    self_radius_m: float,
    opponents: Sequence[tuple[str, tuple[float, float], float, float, float, float]],
    out_port: object,
    *,
    base_rad: float = 0.06,
    contact_margin_m: float = 0.12,
) -> float:
    """Return angular aim perturbation (rad) under close bumper contact, attenuated by 0.35x on turrets."""
    sx, sy = float(self_xy[0]), float(self_xy[1])
    for _, (ox, oy), _, hx, hy, _ in opponents:
        opp_r = hypot(float(hx), float(hy))
        if hypot(sx - float(ox), sy - float(oy)) <= float(self_radius_m) + opp_r + contact_margin_m:
            has_span = bool(out_port.has_turret and (float(out_port.turret_max_rad) - float(out_port.turret_min_rad)) > 1e-6)
            return float(base_rad) * (0.35 if has_span else 1.0)
    return 0.0


def live_opponents_for_shooter(
    entry: object,
    scenario: object,
    st: dict,
) -> list[tuple[str, tuple[float, float], float, float, float, float]]:
    """Build opposing robot footprint/height tuples from live kinematic state."""
    out: list[tuple[str, tuple[float, float], float, float, float, float]] = []
    for r in scenario.robots:
        if r.alliance == entry.alliance or r.id == entry.id:
            continue
        spec_r = r.spec
        lift_r = float(st["lift_ext"].get(r.id, 0.0))
        top_z = spec_r.effective_upright_height_m(
            held_count=len(st["held"][r.id]),
            active_height_m=(spec_r.stowed_height_m + lift_r if lift_r > 0.0 else None),
        )
        out.append((
            r.id,
            st["pos"][r.id],
            float(st["yaw"][r.id]),
            0.5 * spec_r.bumper_x_m,
            0.5 * spec_r.bumper_y_m,
            top_z,
        ))
    return out
