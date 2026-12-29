"""Conceptual 3D open-top hopper bounds, stepped firing-sector panels, turret/climber mounts, and HCP slot packing."""

from __future__ import annotations

from math import cos, degrees, floor, hypot, radians, sin, sqrt, tan

from .concept_spec import GRAVITY, ConceptRobotSpec, face_angle, face_normal, muzzle_reach_m

HOPPER_WALL_THICKNESS_M = 0.018
DEFAULT_PIECE_RADIUS_M = 0.075
WHEEL_BASE_Z_M = 0.0513
TURRET_CLEARANCE_M = 0.010
LAUNCH_CLEARANCE_M = 0.012


def sampled_yaw_offsets_rad(spec: ConceptRobotSpec, step_deg: float = 5.0) -> list[float]:
    """Sample relative launcher yaw offsets (rad) across turret range (or aim tolerance for fixed ranged)."""
    out = spec.output
    if out.has_turret:
        lo_d, hi_d = degrees(out.turret_min_rad), degrees(out.turret_max_rad)
        if hi_d < lo_d:
            lo_d, hi_d = hi_d, lo_d
        span = hi_d - lo_d
        if span <= 1e-6:
            return [radians(lo_d)]
        n_steps = max(1, int(floor(span / max(0.5, step_deg))))
        degs = [lo_d + span * k / n_steps for k in range(n_steps + 1)]
        if lo_d < 0.0 < hi_d and all(abs(d) > 1e-6 for d in degs):
            degs.append(0.0)
            degs.sort()
        return [radians(d) for d in degs]
    if out.kind == "ranged":
        tol_d = degrees(max(abs(float(out.aim_tol_rad)), 0.14))
        n_steps = max(2, int(floor((2.0 * tol_d) / max(0.5, step_deg))))
        degs = [-tol_d + (2.0 * tol_d) * k / n_steps for k in range(n_steps + 1)]
        if all(abs(d) > 1e-6 for d in degs):
            degs.append(0.0)
            degs.sort()
        return [radians(d) for d in degs]
    return []


def turret_mount_spec(spec: ConceptRobotSpec) -> dict | None:
    """Return robot-local (floor-referenced) turret/ranged launcher mount and body envelope, or None."""
    out = spec.output
    if not (out.has_turret or out.kind == "ranged"):
        return None
    fx, fy = float(spec.frame_x_m), float(spec.frame_y_m)
    stowed_h = float(spec.stowed_height_m)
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


def climber_mast_box_m(spec: ConceptRobotSpec) -> dict | None:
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
    spec: ConceptRobotSpec,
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


def compute_concept_hopper_bounds(
    spec: ConceptRobotSpec,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    *,
    piece_half_height_m: float | None = None,
) -> dict:
    """Return robot-local (floor-referenced) hopper bounds, stepped panels, turret mount, and climber mast."""
    wall_t = HOPPER_WALL_THICKNESS_M
    half_t = 0.5 * wall_t
    fx, fy = float(spec.frame_x_m), float(spec.frame_y_m)
    hx_in = max(0.05, 0.5 * fx - wall_t)
    hy_in = max(0.05, 0.5 * fy - wall_t)
    gc = float(getattr(spec, "ground_clearance_m", 0.085))
    stowed_h = float(spec.stowed_height_m)
    z1_full = stowed_h - 0.008
    z0 = max(0.12, gc + 0.055)
    if z0 > z1_full - 0.04:
        z0 = max(0.06, z1_full - 0.04)

    mount = turret_mount_spec(spec)
    mast = climber_mast_box_m(spec)
    keep_out = None
    if mount is not None:
        px, py, pz = mount["pivotM"]
        bhx, bhy, bhz = mount["bodyHalfSizeM"]
        kz0 = max(z0 + 0.05, pz - bhz - 0.005)
        if spec.output.has_turret:
            r_s = float(mount["sweepRadiusM"]) + 0.005
            keep_out = {
                "fromM": [round(px - r_s, 6), round(py - r_s, 6), round(kz0, 6)],
                "toM": [round(px + r_s, 6), round(py + r_s, 6), round(z1_full, 6)],
            }
        else:
            onx, _ = face_normal(spec.output.face)
            rx, ry = (bhx + 0.005, bhy + 0.005) if abs(onx) > 0.5 else (bhy + 0.005, bhx + 0.005)
            keep_out = {
                "fromM": [round(px - rx, 6), round(py - ry, 6), round(kz0, 6)],
                "toM": [round(px + rx, 6), round(py + ry, 6), round(z1_full, 6)],
            }

    x0, y0, x1, y1 = -hx_in, -hy_in, hx_in, hy_in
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
    outer_hx = hx_in + wall_t
    outer_hy = hy_in + wall_t
    panels: list[dict] = [{
        "name": "hopper_floor",
        "centerM": [0.0, 0.0, round(z0 - half_t, 6)],
        "halfSizeM": [round(outer_hx, 6), round(outer_hy, 6), round(half_t, 6)],
    }]
    wall_geom = (
        ("hopper_wall_pos_x", "pos_x", x1 + half_t, 0.0, half_t, outer_hy),
        ("hopper_wall_neg_x", "neg_x", x0 - half_t, 0.0, half_t, outer_hy),
        ("hopper_wall_pos_y", "pos_y", 0.0, y1 + half_t, hx_in, half_t),
        ("hopper_wall_neg_y", "neg_y", 0.0, y0 - half_t, hx_in, half_t),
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
        "wallThicknessM": wall_t,
        "wallTopsM": wall_tops,
        "keepOutPocket": keep_out,
        "hopperPanelsM": panels,
        "turretMountM": mount,
        "climberMastM": mast,
    }


def hopper_panel_specs(
    spec: ConceptRobotSpec,
    z_offset_m: float = 0.0,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    *,
    piece_half_height_m: float | None = None,
) -> list[tuple[str, tuple[float, float, float], tuple[float, float, float]]]:
    """Return 5 open-top hopper panel specs: (suffix, center_xyz, half_size_xyz)."""
    b = compute_concept_hopper_bounds(spec, piece_radius_m=piece_radius_m, piece_half_height_m=piece_half_height_m)
    return [
        (
            p["name"],
            (p["centerM"][0], p["centerM"][1], round(p["centerM"][2] + z_offset_m, 6)),
            (p["halfSizeM"][0], p["halfSizeM"][1], p["halfSizeM"][2]),
        )
        for p in b["hopperPanelsM"]
    ]


def _sphere_clears_box(
    pt: tuple[float, float, float], radius: float, box: dict | None, half_height: float | None = None,
) -> bool:
    if box is None:
        return True
    if "fromM" in box:
        b0, b1 = box["fromM"], box["toM"]
    else:
        c, h = box["centerM"], box["halfSizeM"]
        b0 = [c[0] - h[0], c[1] - h[1], c[2] - h[2]]
        b1 = [c[0] + h[0], c[1] + h[1], c[2] + h[2]]
    dx = max(b0[0] - pt[0], 0.0, pt[0] - b1[0])
    dy = max(b0[1] - pt[1], 0.0, pt[1] - b1[1])
    dz = max(b0[2] - pt[2], 0.0, pt[2] - b1[2])
    if half_height is not None and half_height < radius - 1e-6:
        return (dx * dx + dy * dy) >= (radius * radius - 1e-9) or dz >= (half_height - 1e-9)
    return (dx * dx + dy * dy + dz * dz) >= (radius * radius - 1e-9)


def _sphere_clears_turret_sweep(
    pt: tuple[float, float, float],
    radius: float,
    spec: ConceptRobotSpec,
    mount: dict | None,
    half_height: float | None = None,
) -> bool:
    if mount is None:
        return True
    px, py, pz = mount["pivotM"]
    bhx, bhy, bhz = mount["bodyHalfSizeM"]
    kz0 = pz - bhz - 0.005
    hz = radius if half_height is None else max(0.01, float(half_height))
    is_flat = hz < radius - 1e-6
    if pt[2] + hz <= kz0 + 1e-9:
        return True
    ox, oy, _ = mount["bodyOffsetM"]
    base_ang = face_angle(spec.output.face)
    yaws = sampled_yaw_offsets_rad(spec, step_deg=10.0) if spec.output.has_turret else [0.0]
    for rel in yaws:
        ang = base_ang + rel
        c, s = cos(ang), sin(ang)
        dx_w, dy_w = pt[0] - px, pt[1] - py
        lx = c * dx_w + s * dy_w - ox
        ly = -s * dx_w + c * dy_w - oy
        dx = max(-bhx - lx, 0.0, lx - bhx)
        dy = max(-bhy - ly, 0.0, ly - bhy)
        dz = max(kz0 - pt[2], 0.0)
        if is_flat:
            if dx * dx + dy * dy < radius * radius - 1e-9 and dz < hz - 1e-9:
                return False
        elif dx * dx + dy * dy + dz * dz < radius * radius - 1e-9:
            return False
    return True


def _pack_lattice_slots(
    x_min: float, x_max: float, y_min: float, y_max: float, z_min: float, z_max: float,
    radius: float, d: float, spec: ConceptRobotSpec, mount: dict | None,
    mast: dict | None, capacity: int, *, hcp: bool, half_height: float | None = None,
) -> list[tuple[float, float, float]]:
    if x_max < x_min - 1e-9 or y_max < y_min - 1e-9 or z_max < z_min - 1e-9:
        return []
    hz = radius if half_height is None else max(0.01, float(half_height))
    is_flat = hz < radius - 1e-6
    dy_step = d * sqrt(3.0) * 0.5 if hcp else d
    dz_step = (2.0 * hz + 0.002) if is_flat else (d * sqrt(2.0 / 3.0) if hcp else d)
    d2_min = (d - 1e-5) ** 2
    dz_min = 2.0 * hz + 0.001
    n_cols0 = max(1, int(floor((x_max - x_min) / d)) + 1)
    x_origin = x_min + 0.5 * max(0.0, (x_max - x_min) - (n_cols0 - 1) * d)
    n_rows0 = max(1, int(floor((y_max - y_min) / dy_step)) + 1)
    y_origin = y_min + 0.5 * max(0.0, (y_max - y_min) - (n_rows0 - 1) * dy_step)
    n_layers = max(1, int(floor((z_max - z_min) / dz_step)) + 1)
    slots: list[tuple[float, float, float]] = []
    for layer in range(n_layers):
        z = z_min + layer * dz_step
        if z > z_max + 1e-9:
            break
        ly_off = (d / (2.0 * sqrt(3.0))) if (hcp and not is_flat and layer % 2 == 1) else 0.0
        lx_off = (0.5 * d) if (hcp and not is_flat and layer % 2 == 1) else 0.0
        for row in range(-1, n_rows0 + 2):
            y = y_origin + row * dy_step + ly_off
            if y < y_min - 1e-9 or y > y_max + 1e-9:
                continue
            rx_off = (0.5 * d) if (hcp and (row % 2 != 0)) else 0.0
            x_shift = (lx_off + rx_off) % d
            for col in range(-1, n_cols0 + 2):
                x = x_origin + col * d + x_shift
                if x < x_min - 1e-9 or x > x_max + 1e-9:
                    continue
                pt = (round(x, 6), round(y, 6), round(z, 6))
                if not _sphere_clears_turret_sweep(pt, radius, spec, mount, half_height=hz):
                    continue
                if not _sphere_clears_box(pt, radius, mast, half_height=hz):
                    continue
                if is_flat:
                    if any((pt[0] - sx) ** 2 + (pt[1] - sy) ** 2 < d2_min and abs(pt[2] - sz) < dz_min for sx, sy, sz in slots):
                        continue
                elif any((pt[0] - sx) ** 2 + (pt[1] - sy) ** 2 + (pt[2] - sz) ** 2 < d2_min for sx, sy, sz in slots):
                    continue
                slots.append(pt)
                if len(slots) >= capacity:
                    return slots
    return slots


def _pack_hcp_slots(
    x_min: float, x_max: float, y_min: float, y_max: float, z_min: float, z_max: float,
    radius: float, d: float, spec: ConceptRobotSpec, mount: dict | None,
    mast: dict | None, capacity: int, *, half_height: float | None = None,
) -> list[tuple[float, float, float]]:
    hcp_slots = _pack_lattice_slots(
        x_min, x_max, y_min, y_max, z_min, z_max, radius, d, spec, mount, mast, capacity, hcp=True, half_height=half_height,
    )
    if len(hcp_slots) >= capacity:
        return hcp_slots
    cubic_slots = _pack_lattice_slots(
        x_min, x_max, y_min, y_max, z_min, z_max, radius, d, spec, mount, mast, capacity, hcp=False, half_height=half_height,
    )
    return cubic_slots if len(cubic_slots) > len(hcp_slots) else hcp_slots


def _grid_axis(lo: float, hi: float, step: float) -> list[float]:
    if hi < lo - 1e-9:
        return []
    span = max(0.0, hi - lo)
    if span <= 1e-6:
        return [round(0.5 * (lo + hi), 6)]
    n = max(1, int(floor(span / max(0.015, step))))
    return [round(lo + span * k / n, 6) for k in range(n + 1)]


def _pack_mixed_radii_slots(
    x0: float, x1: float, y0: float, y1: float, z0: float, z1: float,
    radii: list[float], spec: ConceptRobotSpec, mount: dict | None, mast: dict | None,
) -> list[tuple[float, float, float]]:
    placed: list[tuple[tuple[float, float, float], float]] = []
    for r in radii:
        x_lo, x_hi = x0 + r, x1 - r
        y_lo, y_hi = y0 + r, y1 - r
        z_lo = z0 + r
        z_hi = min(z1 - r, float(spec.stowed_height_m) - r - 0.004)
        step = min(0.04, max(0.015, 0.5 * r))
        xs = _grid_axis(x_lo, x_hi, step)
        ys = _grid_axis(y_lo, y_hi, step)
        zs = _grid_axis(z_lo, z_hi, step)
        found_pt: tuple[float, float, float] | None = None
        for z in zs:
            for x in xs:
                for y in ys:
                    pt = (x, y, z)
                    if not _sphere_clears_turret_sweep(pt, r, spec, mount):
                        continue
                    if not _sphere_clears_box(pt, r, mast):
                        continue
                    ok = True
                    for (sx, sy, sz), sr in placed:
                        need = r + sr + 0.002 - 1e-6
                        if (x - sx) ** 2 + (y - sy) ** 2 + (z - sz) ** 2 < need * need:
                            ok = False
                            break
                    if ok:
                        found_pt = pt
                        break
                if found_pt is not None:
                    break
            if found_pt is not None:
                break
        if found_pt is None:
            break
        placed.append((found_pt, r))
    return [pt for pt, _ in placed]


def hopper_slots(
    spec: ConceptRobotSpec,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    *,
    piece_radii_m: list[float] | tuple[float, ...] | None = None,
    piece_half_height_m: float | None = None,
) -> list[tuple[float, float, float]]:
    """Pack non-overlapping HCP/staggered piece centers strictly inside the unobstructed hopper bay."""
    capacity = max(0, int(spec.capacity))
    if capacity == 0:
        return []
    b = compute_concept_hopper_bounds(spec, piece_radius_m=piece_radius_m, piece_half_height_m=piece_half_height_m)
    x0, y0, z0 = b["fromM"]
    x1, y1, z1 = b["toM"]
    if piece_radii_m is not None:
        radii = sorted((max(0.01, float(v)) for v in piece_radii_m), reverse=True)[:capacity]
        if not radii:
            return []
        if len({round(v, 6) for v in radii}) > 1:
            return _pack_mixed_radii_slots(x0, x1, y0, y1, z0, z1, radii, spec, b["turretMountM"], b["climberMastM"])
        r = radii[0]
        capacity = len(radii)
    else:
        r = max(0.01, float(piece_radius_m))
    hz = r if piece_half_height_m is None else max(0.01, float(piece_half_height_m))
    d = 2.0 * r + 0.002
    x_min, x_max = x0 + r, x1 - r
    y_min, y_max = y0 + r, y1 - r
    z_min = z0 + hz
    z_max = min(z1 - hz, float(spec.stowed_height_m) - hz - 0.004)
    return _pack_hcp_slots(
        x_min, x_max, y_min, y_max, z_min, z_max, r, d,
        spec, b["turretMountM"], b["climberMastM"], capacity, half_height=hz,
    )
