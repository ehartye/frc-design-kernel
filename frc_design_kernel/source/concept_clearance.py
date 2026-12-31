"""First-class conceptual self-clearance check for turret rotation, launch arc, and unobstructed hopper capacity.

Pure standard library — no CAD kernel, NumPy, or MuJoCo.
"""

from __future__ import annotations

from math import cos, degrees, floor, hypot, radians, sin, tan

from .concept_geometry_spec import GRAVITY, HopperRobotSpec, concept_to_hopper_spec, face_angle, face_normal
from .concept_hopper import (
    DEFAULT_PIECE_RADIUS_M,
    TURRET_CLEARANCE_M,
    WHEEL_BASE_Z_M,
    compute_concept_hopper_bounds,
    stowed_and_expanded_hopper_slots,
)
from .concept import Concept, parse_concept


def _coerce_spec(concept_or_spec):
    if isinstance(concept_or_spec, HopperRobotSpec):
        return concept_or_spec
    if hasattr(concept_or_spec, "frame_x_m") and hasattr(concept_or_spec, "output"):
        return concept_or_spec
    if isinstance(concept_or_spec, Concept):
        return concept_to_hopper_spec(concept_or_spec)
    if isinstance(concept_or_spec, dict):
        return concept_to_hopper_spec(parse_concept(concept_or_spec))
    raise TypeError(f"expected robot spec, Concept, or concept@1 dict, got {type(concept_or_spec).__name__}")


def _aabb_from_box(box: dict) -> tuple[float, float, float, float, float, float]:
    c, h = box["centerM"], box["halfSizeM"]
    return (c[0] - h[0], c[1] - h[1], c[2] - h[2], c[0] + h[0], c[1] + h[1], c[2] + h[2])


def _point_to_aabb_dist(
    pt: tuple[float, float, float],
    aabb: tuple[float, float, float, float, float, float],
) -> float:
    dx = max(aabb[0] - pt[0], 0.0, pt[0] - aabb[3])
    dy = max(aabb[1] - pt[1], 0.0, pt[1] - aabb[4])
    dz = max(aabb[2] - pt[2], 0.0, pt[2] - aabb[5])
    return hypot(hypot(dx, dy), dz)


def _obb_aabb_dist_xy(
    cx: float, cy: float, hx: float, hy: float, ang: float,
    aabb: tuple[float, float, float, float, float, float],
) -> float:
    """Exact 2D Euclidean distance between a Z-rotated OBB and an AABB in XY."""
    x0, y0, _, x1, y1, _ = aabb
    c, s = cos(ang), sin(ang)
    acx, acy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    ahx, ahy = 0.5 * (x1 - x0), 0.5 * (y1 - y0)
    dx_c, dy_c = acx - cx, acy - cy
    # Separating Axis Theorem on 4 axes: world X, world Y, OBB X, OBB Y.
    r_obb_x = abs(c) * hx + abs(s) * hy
    r_obb_y = abs(s) * hx + abs(c) * hy
    sep_x = abs(dx_c) - (r_obb_x + ahx)
    sep_y = abs(dy_c) - (r_obb_y + ahy)
    lx_c = c * dx_c + s * dy_c
    ly_c = -s * dx_c + c * dy_c
    r_aabb_u = abs(c) * ahx + abs(s) * ahy
    r_aabb_v = abs(s) * ahx + abs(c) * ahy
    sep_u = abs(lx_c) - (hx + r_aabb_u)
    sep_v = abs(ly_c) - (hy + r_aabb_v)
    if sep_x <= 0.0 and sep_y <= 0.0 and sep_u <= 0.0 and sep_v <= 0.0:
        return 0.0
    best = float("inf")
    # OBB corners to AABB.
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px = cx + c * (sx * hx) - s * (sy * hy)
            py = cy + s * (sx * hx) + c * (sy * hy)
            d = hypot(max(x0 - px, 0.0, px - x1), max(y0 - py, 0.0, py - y1))
            if d < best:
                best = d
    # AABB corners to OBB (in OBB local frame).
    for qx in (x0, x1):
        for qy in (y0, y1):
            rx, ry = qx - cx, qy - cy
            lu = c * rx + s * ry
            lv = -s * rx + c * ry
            d = hypot(max(-hx - lu, 0.0, lu - hx), max(-hy - lv, 0.0, lv - hy))
            if d < best:
                best = d
    return best


def _obb_aabb_dist_3d(
    cx: float, cy: float, cz: float, hx: float, hy: float, hz: float, ang: float,
    aabb: tuple[float, float, float, float, float, float],
) -> float:
    d_xy = _obb_aabb_dist_xy(cx, cy, hx, hy, ang, aabb)
    dz = max(aabb[2] - (cz + hz), 0.0, (cz - hz) - aabb[5])
    return hypot(d_xy, dz)


def _robot_structure_boxes(spec) -> tuple[list[dict], list[dict]]:
    """Return (chassis_and_bumper_boxes, intake_boxes) in floor-referenced meters."""
    fx, fy, bm = float(spec.frame_x_m), float(spec.frame_y_m), float(spec.bumper_m)
    gc = float(getattr(spec, "ground_clearance_m", 0.085))
    clr_local = max(0.008, min(0.10, gc - 0.0508))
    chas_z = max(0.120, clr_local + 0.058) + WHEEL_BASE_Z_M
    base_boxes: list[dict] = [{
        "name": "chassis",
        "centerM": [0.0, 0.0, round(chas_z, 6)],
        "halfSizeM": [round(0.5 * fx, 6), round(0.5 * fy, 6), 0.058],
    }]
    if bm > 1e-4:
        b_z0 = clr_local + WHEEL_BASE_Z_M
        b_z1 = b_z0 + 0.100
        b_cz = 0.5 * (b_z0 + b_z1)
        b_hz = 0.5 * (b_z1 - b_z0)
        base_boxes.extend([
            {"name": "bumper_pos_x", "centerM": [0.5 * fx + 0.5 * bm, 0.0, b_cz], "halfSizeM": [0.5 * bm, 0.5 * fy + bm, b_hz]},
            {"name": "bumper_neg_x", "centerM": [-0.5 * fx - 0.5 * bm, 0.0, b_cz], "halfSizeM": [0.5 * bm, 0.5 * fy + bm, b_hz]},
            {"name": "bumper_pos_y", "centerM": [0.0, 0.5 * fy + 0.5 * bm, b_cz], "halfSizeM": [0.5 * fx, 0.5 * bm, b_hz]},
            {"name": "bumper_neg_y", "centerM": [0.0, -0.5 * fy - 0.5 * bm, b_cz], "halfSizeM": [0.5 * fx, 0.5 * bm, b_hz]},
        ])
    intake_boxes: list[dict] = []
    b_z0 = clr_local + WHEEL_BASE_Z_M
    b_z1 = b_z0 + 0.100
    for idx, inp in enumerate(spec.inputs):
        nx, ny = face_normal(inp.face)
        in_w = min(float(inp.width_m), (fy - 0.04) if abs(nx) > 0.5 else (fx - 0.04))
        is_under = getattr(inp, "mount", "over-bumper") == "under-bumper"
        if is_under:
            z_lo = max(0.01, gc)
            z_hi = max(z_lo + 0.02, b_z1)
            cz = 0.5 * (z_lo + z_hi)
            hz_i = min(0.042, 0.5 * (z_hi - z_lo))
            reach_off = 0.5 * (fx if abs(nx) > 0.5 else fy) + min(bm, float(inp.extension_m)) - 0.025
            cx, cy = nx * max(0.0, reach_off), ny * max(0.0, reach_off)
        else:
            cx = nx * (0.5 * fx - 0.0395)
            cy = ny * (0.5 * fy - 0.0395)
            cz = 0.125 + WHEEL_BASE_Z_M
            hz_i = 0.042
        hx_i, hy_i = (0.042, max(0.042, 0.5 * in_w)) if abs(nx) > 0.5 else (max(0.042, 0.5 * in_w), 0.042)
        suf = "" if idx == 0 else f"_{idx}"
        intake_boxes.append({
            "name": f"intake{suf}",
            "mount": "under-bumper" if is_under else "over-bumper",
            "centerM": [round(cx, 6), round(cy, 6), round(cz, 6)],
            "halfSizeM": [round(hx_i, 6), round(hy_i, 6), round(hz_i, 6)],
        })
    return base_boxes, intake_boxes


def _sample_deg_range(lo_deg: float, hi_deg: float, step_deg: float = 5.0) -> list[float]:
    if hi_deg < lo_deg:
        lo_deg, hi_deg = hi_deg, lo_deg
    span = hi_deg - lo_deg
    if span <= 1e-6:
        return [round(lo_deg, 3)]
    n_steps = max(1, int(floor(span / max(0.5, step_deg))))
    vals = [round(lo_deg + span * k / n_steps, 3) for k in range(n_steps + 1)]
    if lo_deg < 0.0 < hi_deg and all(abs(v) > 1e-6 for v in vals):
        vals.append(0.0)
        vals.sort()
    return vals


def _group_blocked_ranges(yaws_deg: list[float], blocked_mask: list[bool]) -> list[list[float]]:
    ranges: list[list[float]] = []
    start: float | None = None
    prev: float | None = None
    for y_deg, blocked in zip(yaws_deg, blocked_mask):
        if blocked:
            if start is None:
                start = y_deg
            prev = y_deg
        elif start is not None:
            ranges.append([round(start, 3), round(prev, 3)])
            start = None
            prev = None
    if start is not None and prev is not None:
        ranges.append([round(start, 3), round(prev, 3)])
    return ranges


def _check_turret_rotation(
    mount: dict,
    yaws_deg: list[float],
    obstacles: list[tuple[str, tuple[float, float, float, float, float, float]]],
) -> tuple[bool, float, list[str]]:
    px, py, pz = mount["pivotM"]
    ox, oy, oz = mount["bodyOffsetM"]
    bhx, bhy, bhz = mount["bodyHalfSizeM"]
    base_rad = radians(float(mount["faceAngleDeg"]))
    min_clr = float("inf")
    hits: set[str] = set()
    for y_deg in yaws_deg:
        ang = base_rad + radians(y_deg)
        c, s = cos(ang), sin(ang)
        cx = px + c * ox - s * oy
        cy = py + s * ox + c * oy
        cz = pz + oz
        for name, aabb in obstacles:
            d = _obb_aabb_dist_3d(cx, cy, cz, bhx, bhy, bhz, ang, aabb)
            if d < min_clr:
                min_clr = d
            if d < TURRET_CLEARANCE_M - 1e-6:
                hits.add(name)
    if min_clr == float("inf"):
        min_clr = 1.0
    return (len(hits) == 0), round(min_clr, 6), sorted(hits)


def _check_launch_arc(
    spec,
    mount: dict,
    yaws_deg: list[float],
    piece_radius_m: float,
    obstacles: list[tuple[str, tuple[float, float, float, float, float, float]]],
) -> tuple[bool, float, list[list[float]], list[str]]:
    base_rad = radians(float(mount["faceAngleDeg"]))
    reach = float(mount["muzzleReachM"])
    z_m = float(mount["releaseHeightM"])
    el_lo = float(mount["elevMinDeg"])
    el_hi = float(mount["elevMaxDeg"])
    elevs_deg = [el_lo] if abs(el_hi - el_lo) <= 1e-6 else [el_lo + (el_hi - el_lo) * k / 4.0 for k in range(5)]
    v_min = max(2.0, float(spec.output.launch_speed_min_mps))
    r = max(0.01, float(piece_radius_m))
    max_s = max(float(spec.frame_x_m), float(spec.frame_y_m)) + 0.5
    steps = max(24, int(max_s / 0.015))
    min_clr = float("inf")
    hits: set[str] = set()
    blocked_mask: list[bool] = []
    for y_deg in yaws_deg:
        ang = base_rad + radians(y_deg)
        ux, uy = cos(ang), sin(ang)
        mx, my = reach * ux, reach * uy
        yaw_blocked = False
        for el_d in elevs_deg:
            th = radians(el_d)
            c_th = max(0.05, cos(th))
            t_th = tan(th)
            for k in range(steps + 1):
                s = max_s * k / steps
                t_s = s / max(0.5, v_min * c_th)
                pt = (mx + s * ux, my + s * uy, z_m + s * t_th - 0.5 * GRAVITY * t_s * t_s)
                for name, aabb in obstacles:
                    clr = _point_to_aabb_dist(pt, aabb) - r
                    if clr < min_clr:
                        min_clr = clr
                    if clr < -1e-4:
                        yaw_blocked = True
                        hits.add(name)
        blocked_mask.append(yaw_blocked)
    if min_clr == float("inf"):
        min_clr = 1.0
    return (len(hits) == 0), round(min_clr, 6), _group_blocked_ranges(yaws_deg, blocked_mask), sorted(hits)


def check_concept_launcher_clearance(
    concept_or_spec,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    *,
    piece_radii_m: list[float] | tuple[float, ...] | None = None,
    hopper_panels_m: list[dict] | None = None,
    turret_mount_m: dict | None = None,
    climber_mast_m: dict | None = None,
) -> dict:
    """Verify turret rotation clearance, swept projectile launch clearance, and unobstructed hopper capacity."""
    spec = _coerce_spec(concept_or_spec)
    r = max(0.01, float(piece_radius_m))
    is_expandable = bool(
        (getattr(spec, "expanded_height_m", None) is not None and float(spec.expanded_height_m) > float(spec.stowed_height_m) + 1e-6)
        or float(getattr(spec, "expanded_reach_m", 0.0) or 0.0) > 1e-6
    )
    bounds = compute_concept_hopper_bounds(spec, piece_radius_m=r, expanded=is_expandable)
    panels = list(bounds["hopperPanelsM"]) if hopper_panels_m is None else list(hopper_panels_m)
    mount = bounds["turretMountM"] if turret_mount_m is None else turret_mount_m
    mast = bounds["climberMastM"] if climber_mast_m is None else climber_mast_m
    base_boxes, intake_boxes = _robot_structure_boxes(spec)

    rot_obs = [(p["name"], _aabb_from_box(p)) for p in panels]
    rot_obs.extend((b["name"], _aabb_from_box(b)) for b in intake_boxes)
    if mast is not None:
        rot_obs.append((mast.get("name", "climber_mast"), _aabb_from_box(mast)))

    launch_obs = list(rot_obs) + [(b["name"], _aabb_from_box(b)) for b in base_boxes]

    if mount is not None:
        yaws_deg = _sample_deg_range(float(mount["yawMinDeg"]), float(mount["yawMaxDeg"]), step_deg=5.0)
        rot_ok, min_rot_clr, rot_hits = _check_turret_rotation(mount, yaws_deg, rot_obs)
        launch_ok, min_launch_clr, blocked_ranges, launch_hits = _check_launch_arc(spec, mount, yaws_deg, r, launch_obs)
    else:
        rot_ok, min_rot_clr, rot_hits = True, 1.0, []
        launch_ok, min_launch_clr, blocked_ranges, launch_hits = True, 1.0, [], []

    stowed_slots, slots = stowed_and_expanded_hopper_slots(spec, piece_radius_m=r, piece_radii_m=piece_radii_m)
    cap_ok = len(slots) >= int(spec.capacity)
    all_hits = sorted(set(rot_hits) | set(launch_hits))
    failures: list[str] = []
    if is_expandable:
        max_h = getattr(spec, "max_height_m", None)
        max_r = getattr(spec, "max_reach_m", None)
        exp_h = getattr(spec, "expanded_height_m", None)
        exp_r = float(getattr(spec, "expanded_reach_m", 0.0) or 0.0)
        if exp_h is not None and max_h is not None and float(exp_h) > float(max_h) + 1e-6:
            failures.append(f"expanded hopper height {float(exp_h):.4f} m exceeds max height {float(max_h):.4f} m")
        if max_r is not None and exp_r > float(max_r) + 1e-6:
            failures.append(f"expanded hopper reach {exp_r:.4f} m exceeds max reach {float(max_r):.4f} m")
    if not rot_ok:
        failures.append(
            f"turret rotation clearance {min_rot_clr:.4f} m < {TURRET_CLEARANCE_M:.3f} m against {', '.join(rot_hits)}"
        )
    if not launch_ok:
        failures.append(
            f"launch arc obstructed by {', '.join(launch_hits)} over yaw ranges {blocked_ranges}"
        )
    if not cap_ok:
        failures.append(
            f"unobstructed hopper holds {len(slots)} piece(s) < required capacity {spec.capacity}"
        )

    return {
        "ok": bool(rot_ok and launch_ok and cap_ok and not failures),
        "applicable": mount is not None,
        "pieceRadiusM": round(r, 6),
        "turretRotationClearOk": rot_ok,
        "minTurretClearanceM": min_rot_clr,
        "turretObstructingStructures": rot_hits,
        "launchClearanceOk": launch_ok,
        "minLaunchClearanceM": min_launch_clr,
        "blockedYawRangesDeg": blocked_ranges,
        "launchObstructingStructures": launch_hits,
        "obstructingStructures": all_hits,
        "unobstructedCapacityOk": cap_ok,
        "isExpandable": is_expandable,
        "stowedSlotCount": len(stowed_slots),
        "packedSlotCount": len(slots),
        "requiredCapacity": int(spec.capacity),
        "hopperBoundsM": {
            "fromM": bounds["fromM"],
            "toM": bounds["toM"],
            "wallThicknessM": bounds["wallThicknessM"],
            "wallTopsM": bounds["wallTopsM"],
            "keepOutPocket": bounds["keepOutPocket"],
        },
        "hopperPanelsM": panels,
        "turretMountM": mount,
        "climberMastM": mast,
        "failures": failures,
    }
