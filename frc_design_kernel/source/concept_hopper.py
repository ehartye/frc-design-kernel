"""Conceptual 3D open-top hopper bounds, stepped firing-sector panels, turret/climber mounts, and HCP slot packing."""

from __future__ import annotations

from math import cos, degrees, floor, hypot, radians, sin, sqrt, tan

from .concept_geometry_spec import GRAVITY, face_angle, face_normal, muzzle_reach_m
from .concept_packaging import (
    BELLY_CHANNEL_FLOOR_OFFSET_M,
    BELLY_TURRET_PIVOT_OFFSET_M,
    swerve_module_keepouts_m,
    upper_tray_bounds_m,
)
from .concept_hopper_pack import (
    DEFAULT_PIECE_RADIUS_M,
    _grid_axis,
    _pack_hcp_slots,
    _pack_lattice_slots,
    _pack_mixed_radii_slots,
    _sampled_yaw_offsets_rad as sampled_yaw_offsets_rad,
    _sphere_clears_box,
    _sphere_clears_turret_sweep,
    pack_slots_in_bounds,
)

HOPPER_WALL_THICKNESS_M = 0.018
WHEEL_BASE_Z_M = 0.0513
TURRET_CLEARANCE_M = 0.010
LAUNCH_CLEARANCE_M = 0.012


def turret_mount_spec(spec: object) -> dict | None:
    """Return robot-local (floor-referenced) turret/ranged launcher mount and body envelope, or None."""
    out = spec.output
    if not (out.has_turret or out.kind == "ranged"):
        return None
    fx, fy = float(spec.frame_x_m), float(spec.frame_y_m)
    stowed_h = float(spec.stowed_height_m)
    gc = float(getattr(spec, "ground_clearance_m", 0.0508))
    if getattr(spec, "belly_packaging", "standard") == "between-modules":
        min_pivot_z = gc + BELLY_TURRET_PIVOT_OFFSET_M
        top_floor = max(min_pivot_z + 0.045, stowed_h)
        pivot_z = min(top_floor - 0.035, max(min_pivot_z, float(out.release_height_m) - 0.04))
    else:
        top_floor = max(0.24 + WHEEL_BASE_Z_M, stowed_h)
        pivot_z = min(top_floor - 0.035, max(0.24 + WHEEL_BASE_Z_M, float(out.release_height_m) - 0.05))
    reach = muzzle_reach_m(spec)
    if out.has_turret:
        px, py = 0.0, 0.0
        body_offset = [0.08, 0.0, 0.0]
        body_half = [0.11, 0.10, 0.052]
        sweep_r = hypot(body_offset[0] + body_half[0], body_half[1])
        yaw_min_d = degrees(out.turret_min_rad)
        yaw_max_d = degrees(out.turret_max_rad)
        kind = "turret"
    else:
        onx, ony = face_normal(out.face)
        px = onx * (0.5 * fx - 0.09)
        py = ony * (0.5 * fy - 0.09)
        body_offset = [0.0, 0.0, 0.0]
        body_half = [0.08, 0.11, 0.055]
        sweep_r = hypot(body_half[0], body_half[1])
        yaw_min_d = 0.0
        yaw_max_d = 0.0
        kind = "fixed_ranged"
    return {
        "kind": kind,
        "face": out.face,
        "faceAngleDeg": round(degrees(face_angle(out.face)), 3),
        "pivotM": [round(px, 6), round(py, 6), round(pivot_z, 6)],
        "bodyOffsetM": body_offset,
        "bodyHalfSizeM": body_half,
        "sweepRadiusM": round(sweep_r, 6),
        "yawMinDeg": round(yaw_min_d, 3),
        "yawMaxDeg": round(yaw_max_d, 3),
        "releaseHeightM": round(float(out.release_height_m), 6),
        "muzzleReachM": round(reach, 6),
        "elevMinDeg": round(degrees(out.elev_min_rad), 3),
        "elevMaxDeg": round(degrees(out.elev_max_rad), 3),
    }


def climber_mast_box_m(spec: object) -> dict | None:
    """Return robot-local (floor-referenced) stowed climber mast/hook box and MuJoCo pose, or None."""
    if not spec.endgame.enabled:
        return None
    fx, fy = float(spec.frame_x_m), float(spec.frame_y_m)
    gc = float(getattr(spec, "ground_clearance_m", 0.085))
    stowed_h = float(spec.stowed_height_m)
    z0 = max(0.12, gc + 0.055)
    mast_z_local = min(0.50, max(0.32, stowed_h - 0.04))
    mast_z_floor = min(stowed_h - 0.012, mast_z_local + WHEEL_BASE_Z_M)
    out = spec.output
    if out.has_turret or out.kind == "ranged":
        onx, ony = face_normal(out.face)
        mx = -onx * max(0.12, 0.5 * fx - 0.062)
        my = -ony * max(0.12, 0.5 * fy - 0.062)
    else:
        mx, my = 0.18, 0.0
    hx, hy = 0.068, 0.140
    z_top = mast_z_floor + 0.020
    z_bot = mast_z_floor - 0.030
    mount = turret_mount_spec(spec)
    if mount is not None and out.has_turret:
        px, py, pz = mount["pivotM"]
        ox, oy, _ = mount["bodyOffsetM"]
        bhx, bhy, bhz = mount["bodyHalfSizeM"]
        base_ang = face_angle(out.face)
        mast_rect = (mx + 0.010 - hx, my - hy, mx + 0.010 + hx, my + hy)
        min_xy = min(
            _rect_rect_dist_xy(_rotated_box_aabb_xy(px, py, ox, oy, bhx, bhy, base_ang + rel), mast_rect)
            for rel in sampled_yaw_offsets_rad(spec, step_deg=5.0)
        )
        if min_xy < TURRET_CLEARANCE_M + 0.004:
            clear_top = pz - bhz - TURRET_CLEARANCE_M - 0.004
            if clear_top >= gc + 0.090:
                z_top = min(z_top, clear_top)
                z_bot = max(gc + 0.055, min(z_bot, z_top - 0.040))
    mast_z_local = max(0.08, z_top - 0.020 - WHEEL_BASE_Z_M)
    cz = 0.5 * (z_bot + z_top)
    hz = 0.5 * (z_top - z_bot)
    reach_travel = round(max(0.35, 0.53 - mx), 4)
    return {
        "name": "climber_mast",
        "centerM": [round(mx + 0.010, 6), round(my, 6), round(cz, 6)],
        "halfSizeM": [hx, hy, round(hz, 6)],
        "mastPosLocalM": [round(mx, 6), round(my, 6), round(mast_z_local, 6)],
        "reachTravelM": reach_travel,
    }


def _rect_point_dist_xy(px: float, py: float, rect: tuple[float, float, float, float]) -> float:
    x0, y0, x1, y1 = rect
    dx = max(x0 - px, 0.0, px - x1)
    dy = max(y0 - py, 0.0, py - y1)
    return hypot(dx, dy)


def _rotated_box_aabb_xy(
    px: float, py: float, offset_x: float, offset_y: float, hx: float, hy: float, ang: float,
) -> tuple[float, float, float, float]:
    c, s = cos(ang), sin(ang)
    cx = px + c * offset_x - s * offset_y
    cy = py + s * offset_x + c * offset_y
    ex = abs(c) * hx + abs(s) * hy
    ey = abs(s) * hx + abs(c) * hy
    return (cx - ex, cy - ey, cx + ex, cy + ey)


def _rect_rect_dist_xy(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    dx = max(a[0] - b[2], 0.0, b[0] - a[2])
    dy = max(a[1] - b[3], 0.0, b[1] - a[3])
    return hypot(dx, dy)


def _firing_wall_top_m(
    spec: object,
    wall_xy: tuple[float, float, float, float],
    z0: float,
    z1_full: float,
    piece_radius_m: float,
    mount: dict | None,
    *,
    piece_half_height_m: float | None = None,
) -> float:
    if mount is None:
        return z1_full
    out = spec.output
    base_ang = face_angle(out.face)
    rel_yaws = sampled_yaw_offsets_rad(spec, step_deg=5.0)
    reach = float(mount["muzzleReachM"])
    z_m = float(out.release_height_m)
    theta = float(out.elev_min_rad)
    c_th = max(0.05, cos(theta))
    t_th = tan(theta)
    v_min = max(2.0, float(out.launch_speed_min_mps))
    r_raw = max(0.01, float(piece_radius_m))
    r_eff = r_raw + LAUNCH_CLEARANCE_M
    hz_raw = r_raw if piece_half_height_m is None else max(0.01, float(piece_half_height_m))
    is_flat = hz_raw < r_raw - 1e-6
    hz_clear = hz_raw + LAUNCH_CLEARANCE_M + 0.012
    z_top = z1_full
    max_s = max(float(spec.frame_x_m), float(spec.frame_y_m)) + 0.15
    steps = max(20, int(max_s / 0.01))
    for rel in rel_yaws:
        ang = base_ang + rel
        ux, uy = cos(ang), sin(ang)
        mx, my = reach * ux, reach * uy
        for k in range(steps + 1):
            s = max_s * k / steps
            bx, by = mx + s * ux, my + s * uy
            d_xy = _rect_point_dist_xy(bx, by, wall_xy)
            if d_xy < r_eff:
                t_s = s / max(0.5, v_min * c_th)
                z_c = z_m + s * t_th - 0.5 * GRAVITY * t_s * t_s
                z_clear = (z_c - hz_clear) if is_flat else (z_c - sqrt(max(0.0, r_eff * r_eff - d_xy * d_xy)))
                if z_clear < z_top:
                    z_top = z_clear
    if mount is not None:
        px, py, pz = mount["pivotM"]
        ox, oy, _ = mount["bodyOffsetM"]
        bhx, bhy, bhz = mount["bodyHalfSizeM"]
        t_bot = pz - bhz
        body_yaws = rel_yaws if out.has_turret else [0.0]
        for rel in body_yaws:
            box_xy = _rotated_box_aabb_xy(px, py, ox, oy, bhx, bhy, base_ang + rel)
            if _rect_rect_dist_xy(box_xy, wall_xy) < TURRET_CLEARANCE_M + 0.002:
                z_top = min(z_top, t_bot - TURRET_CLEARANCE_M - 0.002)
    return round(max(z0 + 0.04, min(z1_full, z_top)), 6)


def _hopper_keep_out_box(spec: object, mount: dict | None, z0: float, z1_full: float) -> dict | None:
    if mount is None:
        return None
    px, py, pz = mount["pivotM"]
    bhx, bhy, bhz = mount["bodyHalfSizeM"]
    kz0 = max(z0 + 0.05, pz - bhz - 0.005)
    if spec.output.has_turret:
        r_s = float(mount["sweepRadiusM"]) + 0.005
        return {
            "fromM": [round(px - r_s, 6), round(py - r_s, 6), round(kz0, 6)],
            "toM": [round(px + r_s, 6), round(py + r_s, 6), round(z1_full, 6)],
        }
    onx, _ = face_normal(spec.output.face)
    rx, ry = (bhx + 0.005, bhy + 0.005) if abs(onx) > 0.5 else (bhy + 0.005, bhx + 0.005)
    return {
        "fromM": [round(px - rx, 6), round(py - ry, 6), round(kz0, 6)],
        "toM": [round(px + rx, 6), round(py + ry, 6), round(z1_full, 6)],
    }


def compute_concept_hopper_bounds(
    spec: object,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    *,
    piece_half_height_m: float | None = None,
    expanded: bool = False,
) -> dict:
    """Return robot-local (floor-referenced) hopper bounds, stepped panels, turret mount, and climber mast."""
    wall_t = HOPPER_WALL_THICKNESS_M
    half_t = 0.5 * wall_t
    fx, fy = float(spec.frame_x_m), float(spec.frame_y_m)
    hx_in = max(0.05, 0.5 * fx - wall_t)
    hy_in = max(0.05, 0.5 * fy - wall_t)
    gc = float(getattr(spec, "ground_clearance_m", 0.085))
    stowed_h = float(spec.stowed_height_m)
    exp_h_raw = getattr(spec, "expanded_height_m", None)
    exp_r = max(0.0, float(getattr(spec, "expanded_reach_m", 0.0) or 0.0))
    eff_top = max(stowed_h, float(exp_h_raw)) if (expanded and exp_h_raw is not None) else stowed_h
    is_expanded = bool(expanded and (eff_top > stowed_h + 1e-6 or exp_r > 1e-6))
    z1_full = eff_top - 0.008
    belly_pkg = str(getattr(spec, "belly_packaging", "standard"))
    if belly_pkg == "between-modules":
        z0 = max(0.04, gc + BELLY_CHANNEL_FLOOR_OFFSET_M)
        if z0 > z1_full - 0.04:
            z0 = max(0.04, z1_full - 0.04)
        corner_keepouts = swerve_module_keepouts_m(fx, fy, gc, profile=getattr(spec, "frame_profile", None))
    else:
        z0 = max(0.12, gc + 0.055)
        if z0 > z1_full - 0.04:
            z0 = max(0.06, z1_full - 0.04)
        corner_keepouts = []
    upper_tray = upper_tray_bounds_m(spec, wall_t, z1_full, expanded=expanded)

    mount = turret_mount_spec(spec)
    mast = climber_mast_box_m(spec)
    keep_out = _hopper_keep_out_box(spec, mount, z0, z1_full)

    x0, y0, x1, y1 = -hx_in, -hy_in, hx_in, hy_in
    if expanded and exp_r > 1e-6:
        in_face = spec.inputs[0].face if getattr(spec, "inputs", ()) else "front"
        if in_face == "front":
            x1 += exp_r
        elif in_face == "back":
            x0 -= exp_r
        elif in_face == "left":
            y1 += exp_r
        elif in_face == "right":
            y0 -= exp_r
    wall_rects = {
        "pos_x": (x1, y0 - wall_t, x1 + wall_t, y1 + wall_t),
        "neg_x": (x0 - wall_t, y0 - wall_t, x0, y1 + wall_t),
        "pos_y": (x0, y1, x1, y1 + wall_t),
        "neg_y": (x0, y0 - wall_t, x1, y0),
    }
    wall_tops = {
        k: _firing_wall_top_m(spec, rect, z0, z1_full, piece_radius_m, mount, piece_half_height_m=piece_half_height_m)
        for k, rect in wall_rects.items()
    }
    mid_x, mid_y = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    span_hx, span_hy = 0.5 * (x1 - x0), 0.5 * (y1 - y0)
    outer_hx, outer_hy = span_hx + wall_t, span_hy + wall_t
    panels: list[dict] = [{
        "name": "hopper_floor",
        "centerM": [round(mid_x, 6), round(mid_y, 6), round(z0 - half_t, 6)],
        "halfSizeM": [round(outer_hx, 6), round(outer_hy, 6), round(half_t, 6)],
    }]
    wall_geom = (
        ("hopper_wall_pos_x", "pos_x", x1 + half_t, mid_y, half_t, outer_hy),
        ("hopper_wall_neg_x", "neg_x", x0 - half_t, mid_y, half_t, outer_hy),
        ("hopper_wall_pos_y", "pos_y", mid_x, y1 + half_t, span_hx, half_t),
        ("hopper_wall_neg_y", "neg_y", mid_x, y0 - half_t, span_hx, half_t),
    )
    for name, key, cx, cy, phx, phy in wall_geom:
        zt = wall_tops[key]
        hz = max(0.02, 0.5 * (zt - z0))
        cz = z0 + hz
        panels.append({
            "name": name,
            "centerM": [round(cx, 6), round(cy, 6), round(cz, 6)],
            "halfSizeM": [round(phx, 6), round(phy, 6), round(hz, 6)],
        })

    return {
        "fromM": [round(x0, 6), round(y0, 6), round(z0, 6)],
        "toM": [round(x1, 6), round(y1, 6), round(z1_full, 6)],
        "effectiveTopM": round(eff_top, 6),
        "isExpanded": is_expanded,
        "wallThicknessM": wall_t,
        "wallTopsM": wall_tops,
        "keepOutPocket": keep_out,
        "hopperPanelsM": panels,
        "turretMountM": mount,
        "climberMastM": mast,
        "bellyPackaging": belly_pkg,
        "cornerKeepOuts": corner_keepouts,
        "upperTrayBounds": upper_tray,
    }


def hopper_panel_specs(
    spec: object,
    z_offset_m: float = 0.0,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    *,
    piece_half_height_m: float | None = None,
    expanded: bool = False,
) -> list[tuple[str, tuple[float, float, float], tuple[float, float, float]]]:
    """Return 5 open-top hopper panel specs: (suffix, center_xyz, half_size_xyz)."""
    b = compute_concept_hopper_bounds(
        spec, piece_radius_m=piece_radius_m, piece_half_height_m=piece_half_height_m, expanded=expanded,
    )
    return [
        (
            p["name"],
            (p["centerM"][0], p["centerM"][1], round(p["centerM"][2] + z_offset_m, 6)),
            (p["halfSizeM"][0], p["halfSizeM"][1], p["halfSizeM"][2]),
        )
        for p in b["hopperPanelsM"]
    ]


def hopper_slots(
    spec: object,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    *,
    piece_radii_m: list[float] | tuple[float, ...] | None = None,
    piece_half_height_m: float | None = None,
    expanded: bool = True,
) -> list[tuple[float, float, float]]:
    """Pack non-overlapping HCP/staggered piece centers strictly inside the unobstructed hopper bay."""
    b = compute_concept_hopper_bounds(
        spec, piece_radius_m=piece_radius_m, piece_half_height_m=piece_half_height_m, expanded=expanded,
    )
    return pack_slots_in_bounds(
        spec, b, piece_radius_m=piece_radius_m,
        piece_radii_m=piece_radii_m, piece_half_height_m=piece_half_height_m,
        ceiling_m=b["effectiveTopM"],
    )


def stowed_and_expanded_hopper_slots(
    spec: object,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    *,
    piece_radii_m: list[float] | tuple[float, ...] | None = None,
    piece_half_height_m: float | None = None,
) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]]]:
    """Return ``(stowed_slots, expanded_slots)`` for a concept robot spec."""
    stowed = hopper_slots(
        spec, piece_radius_m=piece_radius_m,
        piece_radii_m=piece_radii_m, piece_half_height_m=piece_half_height_m, expanded=False,
    )
    exp_h = getattr(spec, "expanded_height_m", None)
    exp_r = float(getattr(spec, "expanded_reach_m", 0.0) or 0.0)
    is_exp = (exp_h is not None and float(exp_h) > float(spec.stowed_height_m) + 1e-6) or exp_r > 1e-6
    if not is_exp:
        return stowed, stowed
    expanded = hopper_slots(
        spec, piece_radius_m=piece_radius_m,
        piece_radii_m=piece_radii_m, piece_half_height_m=piece_half_height_m, expanded=True,
    )
    return stowed, expanded
