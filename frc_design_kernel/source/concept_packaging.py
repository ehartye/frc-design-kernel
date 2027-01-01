"""Pure-stdlib packaging geometry helpers for between-modules belly channels and bumper containment.

Extracted from ``concept_lower.py`` and ``concept_hopper.py`` to keep both modules concise and acyclic.
"""

from __future__ import annotations

SWERVE_MODULE_SIZE_M = 0.145
SWERVE_MODULE_HEIGHT_M = 0.115
BELLY_CHANNEL_FLOOR_OFFSET_M = 0.018
BELLY_TURRET_PIVOT_OFFSET_M = 0.105
MIN_BETWEEN_MODULES_FRAME_M = 0.50
BUMPER_SPLIT_GAP_M = 0.004


def _r(val: float) -> float:
    return round(float(val), 2)


def chamfer_xy_m(hx: float, hy: float, profile: dict | None) -> tuple[float, float]:
    """Return ``(cx, cy)`` rear-chamfer cut lengths in the same units as ``hx, hy``."""
    if profile and profile.get("kind") == "rear-chamfer":
        fracs = profile.get("shortSideFractions", [0.1, 0.1])
        return min(hx * 0.4, 2.0 * hx * float(fracs[0])), min(hy * 0.4, 2.0 * hy * float(fracs[1]))
    return 0.0, 0.0


def point_inside_frame_outline(
    x: float, y: float, hx_out: float, hy_out: float, profile: dict | None, *, radius: float = 0.0,
) -> bool:
    """Return True when ``(x, y)`` (expanded by ``radius``) clears rear-chamfer corner cuts."""
    cx, cy = chamfer_xy_m(hx_out, hy_out, profile)
    if cx <= 1e-9 or cy <= 1e-9:
        return True
    if x - radius >= -hx_out + cx:
        return True
    ay = abs(y) + radius
    if ay <= hy_out - cy:
        return True
    # Rear corner cut line passes through (-hx_out, hy_out - cy) and (-hx_out + cx, hy_out).
    rx = (x - radius) - (-hx_out)
    ry = hy_out - ay
    return (rx / cx + ry / cy) >= 1.0 - 1e-9


def swerve_module_keepouts_m(
    frame_x_m: float, frame_y_m: float, gc_m: float, profile: dict | None = None,
) -> list[dict]:
    """Return 4 corner swerve-module keep-out AABBs (``0.145 x 0.145 m`` up to ``gc + 0.115 m``)."""
    hx, hy = 0.5 * float(frame_x_m), 0.5 * float(frame_y_m)
    cx, cy = chamfer_xy_m(hx, hy, profile)
    sz = SWERVE_MODULE_SIZE_M
    hy_rear = max(sz, hy - cy) if (cx > 0.0 and cy > 0.0) else hy
    z0 = max(0.0, float(gc_m))
    z1 = z0 + SWERVE_MODULE_HEIGHT_M
    return [
        {"name": "swerve_keepout_fl", "fromM": [round(hx - sz, 6), round(hy - sz, 6), round(z0, 6)], "toM": [round(hx, 6), round(hy, 6), round(z1, 6)]},
        {"name": "swerve_keepout_fr", "fromM": [round(hx - sz, 6), round(-hy, 6), round(z0, 6)], "toM": [round(hx, 6), round(-hy + sz, 6), round(z1, 6)]},
        {"name": "swerve_keepout_bl", "fromM": [round(-hx, 6), round(hy_rear - sz, 6), round(z0, 6)], "toM": [round(-hx + sz, 6), round(hy_rear, 6), round(z1, 6)]},
        {"name": "swerve_keepout_br", "fromM": [round(-hx, 6), round(-hy_rear, 6), round(z0, 6)], "toM": [round(-hx + sz, 6), round(-hy_rear + sz, 6), round(z1, 6)]},
    ]


def bumper_top_floor_m(spec: object) -> float:
    """Return floor-referenced bumper top (or rail top when bumper is zero)."""
    gc = float(getattr(spec, "ground_clearance_m", 0.0508))
    stowed_h = float(spec.stowed_height_m)
    bm = float(spec.bumper_m)
    if bm > 1e-6:
        return min(stowed_h - 0.035, gc + 0.127)
    rail_h = min(0.0508, max(0.020, (stowed_h - gc) * 0.25))
    return gc + rail_h


def upper_tray_bounds_m(
    spec: object, wall_t: float, z1_full: float, *, expanded: bool = False,
) -> dict | None:
    """Return stepped upper-tray hopper bounds above the bumper plane, or None when disabled."""
    if not getattr(spec, "bumper_containment", False):
        return None
    overhang = max(0.0, float(spec.bumper_m) - float(wall_t))
    if overhang <= 1e-6:
        return None
    b_top = bumper_top_floor_m(spec)
    split_z = b_top + BUMPER_SPLIT_GAP_M
    if z1_full <= split_z + 0.02:
        return None
    fx, fy = float(spec.frame_x_m), float(spec.frame_y_m)
    hx_in = max(0.05, 0.5 * fx - wall_t)
    hy_in = max(0.05, 0.5 * fy - wall_t)
    ux0, uy0, ux1, uy1 = -hx_in - overhang, -hy_in - overhang, hx_in + overhang, hy_in + overhang
    exp_r = max(0.0, float(getattr(spec, "expanded_reach_m", 0.0) or 0.0))
    if expanded and exp_r > 1e-6 and getattr(spec, "inputs", ()):
        in_face = spec.inputs[0].face
        if in_face == "front":
            ux1 += exp_r
        elif in_face == "back":
            ux0 -= exp_r
        elif in_face == "left":
            uy1 += exp_r
        elif in_face == "right":
            uy0 -= exp_r
    profile = getattr(spec, "frame_profile", None)
    cx, cy = chamfer_xy_m(0.5 * fx + overhang, 0.5 * fy + overhang, profile)
    return {
        "fromM": [round(ux0, 6), round(uy0, 6), round(split_z, 6)],
        "toM": [round(ux1, 6), round(uy1, 6), round(z1_full, 6)],
        "splitZM": round(split_z, 6),
        "bumperTopM": round(b_top, 6),
        "overhangM": round(overhang, 6),
        "chamferXYM": [round(cx, 6), round(cy, 6)],
        "outerHalfM": [round(0.5 * fx + overhang, 6), round(0.5 * fy + overhang, 6)],
        "frameProfile": dict(profile) if isinstance(profile, dict) else None,
    }


def _box_overlaps_any(box: tuple[float, float, float, float, float, float], obs: list[tuple[float, float, float, float, float, float]]) -> bool:
    x0, y0, z0, x1, y1, z1 = box
    for ox0, oy0, oz0, ox1, oy1, oz1 in obs:
        if x1 > ox0 + 0.2 and x0 < ox1 - 0.2 and y1 > oy0 + 0.2 and y0 < oy1 - 0.2 and z1 > oz0 + 0.2 and z0 < oz1 - 0.2:
            return True
    return False


def build_bumper_containment_tray_solids(
    hx: float, hy: float, bt: float, cx: float, cy: float,
    hx0: float, hy0: float, hx1: float, hy1: float,
    split_z_mm: float, upper_top_mm: float, wall_t: float,
    obstacles: list[tuple[float, float, float, float, float, float]],
) -> tuple[list[dict], list[dict], list[float]]:
    """Build connected upper-tray hopper ledges and walls above ``split_z_mm`` with zero overlaps."""
    overhang = max(0.0, bt - wall_t)
    ledge_t = 10.0
    z_wall_bot = _r(split_z_mm + ledge_t)
    if overhang <= 1.0 or upper_top_mm <= z_wall_bot + 10.0:
        return [], [], []
    ux0 = _r(hx0 - overhang) if not _box_overlaps_any((hx0 - overhang, hy0, split_z_mm, hx0 - 0.2, hy1, upper_top_mm), obstacles) else hx0
    ux1 = _r(hx1 + overhang) if not _box_overlaps_any((hx1 + 0.2, hy0, split_z_mm, hx1 + overhang, hy1, upper_top_mm), obstacles) else hx1
    uy0 = _r(hy0 - overhang) if not _box_overlaps_any((hx0, hy0 - overhang, split_z_mm, hx1, hy0 - 0.2, upper_top_mm), obstacles) else hy0
    uy1 = _r(hy1 + overhang) if not _box_overlaps_any((hx0, hy1 + 0.2, split_z_mm, hx1, hy1 + overhang, upper_top_mm), obstacles) else hy1
    # Respect rear-chamfer corner cuts on expanding sides.
    if cx > 0.0 and cy > 0.0:
        ux0 = max(ux0, _r(-hx + cx))
    if ux0 >= hx0 - 0.5 and ux1 <= hx1 + 0.5 and uy0 >= hy0 - 0.5 and uy1 <= hy1 + 0.5:
        return [], [], []
    solids: list[dict] = []
    contacts: list[dict] = []
    # 4 partitioned ledges sit flush on top of lower hopper walls (z = split_z_mm).
    ledge_defs = (
        ("hopper_tray_ledge_front", [hx1 - wall_t, uy0, split_z_mm], [ux1, uy1, z_wall_bot], "hopper_wall_front"),
        ("hopper_tray_ledge_back", [ux0, uy0, split_z_mm], [hx0 + wall_t, uy1, z_wall_bot], "hopper_wall_back"),
        ("hopper_tray_ledge_left", [hx0 + wall_t, hy1 - wall_t, split_z_mm], [hx1 - wall_t, uy1, z_wall_bot], "hopper_wall_left"),
        ("hopper_tray_ledge_right", [hx0 + wall_t, uy0, split_z_mm], [hx1 - wall_t, hy0 + wall_t, z_wall_bot], "hopper_wall_right"),
    )
    for name, f_mm, t_mm, base_wall in ledge_defs:
        box = (f_mm[0], f_mm[1], f_mm[2], t_mm[0], t_mm[1], t_mm[2])
        if t_mm[0] - f_mm[0] > 1.0 and t_mm[1] - f_mm[1] > 1.0 and not _box_overlaps_any(box, obstacles):
            solids.append({"name": name, "group": "storage", "shape": {"kind": "box", "fromMm": [_r(v) for v in f_mm], "toMm": [_r(v) for v in t_mm]}})
            contacts.append({"pair": [name, base_wall]})
    ledge_names = {s["name"] for s in solids}
    wall_defs = (
        ("hopper_tray_wall_front", [ux1 - wall_t, uy0, z_wall_bot], [ux1, uy1, upper_top_mm], "hopper_tray_ledge_front"),
        ("hopper_tray_wall_back", [ux0, uy0, z_wall_bot], [ux0 + wall_t, uy1, upper_top_mm], "hopper_tray_ledge_back"),
        ("hopper_tray_wall_left", [ux0 + wall_t, uy1 - wall_t, z_wall_bot], [ux1 - wall_t, uy1, upper_top_mm], "hopper_tray_ledge_left"),
        ("hopper_tray_wall_right", [ux0 + wall_t, uy0, z_wall_bot], [ux1 - wall_t, uy0 + wall_t, upper_top_mm], "hopper_tray_ledge_right"),
    )
    for name, f_mm, t_mm, base_ledge in wall_defs:
        if base_ledge not in ledge_names:
            continue
        box = (f_mm[0], f_mm[1], f_mm[2], t_mm[0], t_mm[1], t_mm[2])
        if t_mm[0] - f_mm[0] > 1.0 and t_mm[1] - f_mm[1] > 1.0 and not _box_overlaps_any(box, obstacles):
            solids.append({"name": name, "group": "storage", "shape": {"kind": "box", "fromMm": [_r(v) for v in f_mm], "toMm": [_r(v) for v in t_mm]}})
            contacts.append({"pair": [name, base_ledge]})
    tray_inner = [_r(ux0 + wall_t), _r(uy0 + wall_t), z_wall_bot, _r(ux1 - wall_t), _r(uy1 - wall_t), _r(upper_top_mm)]
    return solids, contacts, tray_inner


def solid_bounds_mm(solid: dict) -> tuple[float, float, float, float, float, float] | None:
    """Return AABB ``(x0, y0, z0, x1, y1, z1)`` for a box solid, or None."""
    sh = solid.get("shape") or {}
    if sh.get("kind") != "box":
        return None
    f_mm, t_mm = sh["fromMm"], sh["toMm"]
    return (
        min(float(f_mm[0]), float(t_mm[0])), min(float(f_mm[1]), float(t_mm[1])), min(float(f_mm[2]), float(t_mm[2])),
        max(float(f_mm[0]), float(t_mm[0])), max(float(f_mm[1]), float(t_mm[1])), max(float(f_mm[2]), float(t_mm[2])),
    )


def packaging_rail_top_mm(belly_packaging: str, gc: float, stowed_h: float, default_rail_h: float) -> float:
    """Return ``frame_base`` top height (mm) for standard or ``between-modules`` packaging."""
    if belly_packaging == "between-modules":
        return _r(gc + BELLY_CHANNEL_FLOOR_OFFSET_M * 1000.0)
    rail_h = min(default_rail_h, max(20.0, (stowed_h - gc) * 0.25))
    return _r(gc + rail_h)


def build_bumper_solids_mm(
    hx: float, hy: float, bt: float, z0: float, z1: float, profile: dict | None,
) -> tuple[list[dict], list[dict]]:
    """Build perimeter bumper box solids and touching contacts respecting rear chamfers."""
    cx_raw, cy_raw = chamfer_xy_m(hx, hy, profile)
    cx, cy = _r(cx_raw), _r(cy_raw)
    if bt <= 0.0:
        solid = {"name": "bumper_guard", "group": "bumper", "shape": {
            "kind": "box", "fromMm": [_r(hx - 10.0), _r(-hy * 0.4), _r(z0)], "toMm": [_r(hx), _r(hy * 0.4), _r(z1)],
        }}
        return [solid], [{"pair": ["bumper_guard", "frame_base"]}]
    solids = [
        {"name": "bumper_front", "group": "bumper", "shape": {
            "kind": "box", "fromMm": [_r(hx), _r(-hy - bt), _r(z0)], "toMm": [_r(hx + bt), _r(hy + bt), _r(z1)],
        }},
        {"name": "bumper_back", "group": "bumper", "shape": {
            "kind": "box", "fromMm": [_r(-hx - bt), _r(-hy + cy), _r(z0)], "toMm": [_r(-hx), _r(hy - cy), _r(z1)],
        }},
        {"name": "bumper_left", "group": "bumper", "shape": {
            "kind": "box", "fromMm": [_r(-hx + cx), _r(hy), _r(z0)], "toMm": [_r(hx), _r(hy + bt), _r(z1)],
        }},
        {"name": "bumper_right", "group": "bumper", "shape": {
            "kind": "box", "fromMm": [_r(-hx + cx), _r(-hy - bt), _r(z0)], "toMm": [_r(hx), _r(-hy), _r(z1)],
        }},
    ]
    contacts = [
        {"pair": ["bumper_front", "frame_base"]},
        {"pair": ["bumper_back", "frame_base"]},
        {"pair": ["bumper_left", "frame_base"]},
        {"pair": ["bumper_right", "frame_base"]},
        {"pair": ["bumper_front", "bumper_left"]},
        {"pair": ["bumper_front", "bumper_right"]},
    ]
    if cx == 0.0 and cy == 0.0:
        contacts.extend([
            {"pair": ["bumper_back", "bumper_left"]},
            {"pair": ["bumper_back", "bumper_right"]},
        ])
    return solids, contacts


def apply_bumper_containment_tray(
    solids: list[dict], contacts: list[dict],
    hx: float, hy: float, bt: float, cx: float, cy: float,
    bumper_top: float, hopper_top: float,
) -> None:
    """Attach connected bumper-band upper tray solids above ``bumper_top + 4 mm`` when clear."""
    if bt <= 10.0:
        return
    split_z_mm = _r(bumper_top + 4.0)
    if hopper_top <= split_z_mm + 25.0:
        return
    floor_s = next(s for s in solids if s["name"] == "hopper_floor")
    hx0_m, hy0_m = float(floor_s["shape"]["fromMm"][0]), float(floor_s["shape"]["fromMm"][1])
    hx1_m, hy1_m = float(floor_s["shape"]["toMm"][0]), float(floor_s["shape"]["toMm"][1])
    obs_boxes = [
        b for s in solids
        if not s["name"].startswith("hopper_") and not s["name"].startswith("bumper_") and s["name"] != "sample_piece"
        if (b := solid_bounds_mm(s)) is not None
    ]
    tray_s, tray_c, _ = build_bumper_containment_tray_solids(
        hx, hy, bt, cx, cy, hx0_m, hy0_m, hx1_m, hy1_m, split_z_mm, hopper_top, 10.0, obs_boxes,
    )
    if tray_s:
        for ws in solids:
            if ws["name"] in ("hopper_wall_front", "hopper_wall_back", "hopper_wall_left", "hopper_wall_right"):
                ws["shape"]["toMm"][2] = _r(min(float(ws["shape"]["toMm"][2]), split_z_mm))
        solids.extend(tray_s)
        contacts.extend(tray_c)
