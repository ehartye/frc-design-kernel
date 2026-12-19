"""Lower a validated frc-design-kernel/concept@1 into a starter frc-design-kernel/design@1 blockout.

The lowered design is deterministic, uses mm and kg, has zero floating solids (every solid chains
to the floor through declared touching contacts), satisfies all preliminary-design role/mount/cycle
invariants, matches the concept's stowed/max heights and frame/bumper footprint in 3D, and
distributes the concept's mass range across its groups.
Pure standard library — no CAD kernel or NumPy.
"""
from .concept import Concept
from .concept_lower_cargo import apply_cargo_scaffolding, stepped_hopper_wall_tops_mm

MM = 1000.0
DEFAULT_GROUND_CLEARANCE_MM = 50.8
DEFAULT_RAIL_HEIGHT_MM = 50.8
DEFAULT_MASS_KG = (45.0, 40.0, 50.0)


def _r(val: float) -> float:
    return round(float(val), 2)


def _sourced_mass(nom: float, low: float, high: float) -> dict | float:
    if abs(low - high) < 1e-6:
        return _r(nom)
    return {"value": _r(nom), "assumed": [_r(low), _r(high)]}


def _chamfer_xy(hx: float, hy: float, profile: dict | None) -> tuple[float, float]:
    if profile and profile.get("kind") == "rear-chamfer":
        fx, fy = profile.get("shortSideFractions", [0.1, 0.1])
        return _r(min(hx * 0.4, 2.0 * hx * float(fx))), _r(min(hy * 0.4, 2.0 * hy * float(fy)))
    return 0.0, 0.0


def _frame_shape(hx: float, hy: float, z0: float, z1: float, profile: dict | None) -> dict:
    cx, cy = _chamfer_xy(hx, hy, profile)
    if cx > 0.0 or cy > 0.0:
        outline = [
            [_r(hx), _r(-hy)],
            [_r(hx), _r(hy)],
            [_r(-hx + cx), _r(hy)],
            [_r(-hx), _r(hy - cy)],
            [_r(-hx), _r(-hy + cy)],
            [_r(-hx + cx), _r(-hy)],
        ]
        return {"kind": "prism", "plane": "xy", "outlineMm": outline, "fromMm": _r(z0), "toMm": _r(z1)}
    return {"kind": "box", "fromMm": [_r(-hx), _r(-hy), _r(z0)], "toMm": [_r(hx), _r(hy), _r(z1)]}


def _bumper_solids(hx: float, hy: float, bt: float, z0: float, z1: float,
                   profile: dict | None) -> tuple[list[dict], list[dict]]:
    cx, cy = _chamfer_xy(hx, hy, profile)
    if bt <= 0.0:
        # Thin internal rub-rail so the "bumper" role is always populated without inflating footprint.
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


def _drivetrain_solids(hx: float, hy: float, gc: float, profile: dict | None) -> tuple[list[dict], list[dict]]:
    mod_w = min(90.0, hx * 0.35, hy * 0.35)
    cx, cy = _chamfer_xy(hx, hy, profile)
    x_pos = max(mod_w * 0.6, hx - mod_w * 0.7 - 15.0)
    x_neg = -max(mod_w * 0.6, hx - cx - mod_w * 0.7 - 15.0)
    y_pos = max(mod_w * 0.6, hy - cy - mod_w * 0.7 - 15.0)
    corners = (
        ("module_fl", x_pos, y_pos),
        ("module_fr", x_pos, -y_pos),
        ("module_bl", x_neg, y_pos),
        ("module_br", x_neg, -y_pos),
    )
    half = mod_w / 2.0
    solids, contacts = [], []
    for name, mx, my in corners:
        solids.append({
            "name": name,
            "group": "drive",
            "shape": {
                "kind": "box",
                "fromMm": [_r(mx - half), _r(my - half), 0.0],
                "toMm": [_r(mx + half), _r(my + half), _r(gc)],
            },
        })
        contacts.append({"pair": [name, "frame_base"]})
    return solids, contacts


def _intake_geometry(hx: float, hy: float, rail_top: float, bumper_top: float, stowed_h: float,
                     inp: dict) -> tuple[list[dict], list[dict], dict, list[float], bool]:
    face = inp["face"]
    ext = max(0.0, inp["extension"].value * MM)
    width = min(inp["width"].value * MM, (2.0 * hy if face in ("front", "back") else 2.0 * hx) - 40.0)
    width = max(80.0, width)
    depth = 50.0
    bar_h = min(45.0, max(20.0, stowed_h - bumper_top - 12.0))
    z_mount_top = min(stowed_h - bar_h, max(rail_top + 12.0, bumper_top + 10.0))
    z_bar_top = z_mount_top + bar_h
    has_ext = ext > 0.0
    slide = ext if has_ext else 15.0
    if face == "front":
        m_from, m_to = [hx - depth - 15.0, -width * 0.35, rail_top], [hx - 15.0, width * 0.35, z_mount_top]
        b_from, b_to = [hx - depth - 15.0, -width * 0.5, z_mount_top], [hx - 15.0, width * 0.5, z_bar_top]
        travel = [_r(slide), 0.0, 0.0] if has_ext else [_r(-slide), 0.0, 0.0]
        mount_at = [_r(hx - depth * 0.5 - 15.0), 0.0, _r(z_mount_top)]
    elif face == "back":
        m_from, m_to = [-hx + 15.0, -width * 0.35, rail_top], [-hx + depth + 15.0, width * 0.35, z_mount_top]
        b_from, b_to = [-hx + 15.0, -width * 0.5, z_mount_top], [-hx + depth + 15.0, width * 0.5, z_bar_top]
        travel = [_r(-slide), 0.0, 0.0] if has_ext else [_r(slide), 0.0, 0.0]
        mount_at = [_r(-hx + depth * 0.5 + 15.0), 0.0, _r(z_mount_top)]
    elif face == "left":
        m_from, m_to = [-width * 0.35, hy - depth - 15.0, rail_top], [width * 0.35, hy - 15.0, z_mount_top]
        b_from, b_to = [-width * 0.5, hy - depth - 15.0, z_mount_top], [width * 0.5, hy - 15.0, z_bar_top]
        travel = [0.0, _r(slide), 0.0] if has_ext else [0.0, _r(-slide), 0.0]
        mount_at = [0.0, _r(hy - depth * 0.5 - 15.0), _r(z_mount_top)]
    else:
        m_from, m_to = [-width * 0.35, -hy + 15.0, rail_top], [width * 0.35, -hy + depth + 15.0, z_mount_top]
        b_from, b_to = [-width * 0.5, -hy + 15.0, z_mount_top], [width * 0.5, -hy + depth + 15.0, z_bar_top]
        travel = [0.0, _r(-slide), 0.0] if has_ext else [0.0, _r(slide), 0.0]
        mount_at = [0.0, _r(-hy + depth * 0.5 + 15.0), _r(z_mount_top)]
    solids = [
        {"name": "intake_mount", "group": "structure", "shape": {
            "kind": "box", "fromMm": [_r(v) for v in m_from], "toMm": [_r(v) for v in m_to],
        }},
        {"name": "intake_roller", "group": "intake", "shape": {
            "kind": "box", "fromMm": [_r(v) for v in b_from], "toMm": [_r(v) for v in b_to],
        }},
    ]
    contacts = [
        {"pair": ["intake_mount", "frame_base"]},
        {"pair": ["intake_roller", "intake_mount"]},
    ]
    mount = {"group": "intake", "member": "intake_roller", "on": "intake_mount", "atMm": mount_at}
    return solids, contacts, mount, travel, has_ext


def _build_groups(m_nom: float, m_low: float, m_high: float, basis_note: str,
                  payload_carried_by: str = "output") -> dict:
    shares = {
        "structure": (0.32, "structure"),
        "drive": (0.24, "drive"),
        "storage": (0.12, "mechanism"),
        "intake": (0.08, "mechanism"),
        "output": (0.08, "mechanism"),
        "payload": (0.01, "payload"),
        "battery": (0.10, "battery"),
        "bumper": (0.05, "bumper"),
    }
    groups = {}
    for name, (share, role) in shares.items():
        entry = {
            "role": role,
            "massKg": _sourced_mass(m_nom * share, m_low * share, m_high * share),
            "note": basis_note,
        }
        if name == "payload":
            entry["carriedBy"] = payload_carried_by
        groups[name] = entry
    return groups


def _sourced_duration(val: float, low: float, high: float, floor: float = 0.05) -> dict | float:
    v = _r(max(floor, val))
    lo = _r(max(floor, low))
    hi = _r(max(floor, high))
    if abs(lo - hi) < 1e-6:
        return v
    return {"value": v, "assumed": [min(lo, v, hi), max(lo, v, hi)]}


def _place_motor_solids(
    hx: float, hy: float, cx: float, cy: float, rail_top: float, stowed_h: float,
    occupied_xy: list[tuple[float, float, float, float]], specs: list[tuple[str, str]],
) -> tuple[list[dict], list[dict]]:
    motor_h = _r(min(18.0, max(8.0, stowed_h - rail_top - 12.0)))
    hs = 10.0
    x_min = -hx + max(cx, 12.0) + hs
    x_max = hx - 12.0 - hs
    y_min = -hy + max(cy, 12.0) + hs
    y_max = hy - 12.0 - hs
    xs = [x_min + (x_max - x_min) * i / 8.0 for i in range(9)] if x_max > x_min else [0.0]
    ys = [y_min + (y_max - y_min) * j / 8.0 for j in range(9)] if y_max > y_min else [0.0]
    placed_xy = list(occupied_xy)
    solids, contacts = [], []
    for name, group in specs:
        chosen = None
        for px in xs:
            for py in ys:
                x0, y0, x1, y1 = px - hs, py - hs, px + hs, py + hs
                if all(x1 <= bx0 - 10.0 or x0 >= bx1 + 10.0 or y1 <= by0 - 10.0 or y0 >= by1 + 10.0
                       for bx0, by0, bx1, by1 in placed_xy):
                    chosen = (x0, y0, x1, y1)
                    break
            if chosen is not None:
                break
        if chosen is None:
            chosen = (_r(-hx + cx + 14.0), _r(-hy + cy + 14.0), _r(-hx + cx + 34.0), _r(-hy + cy + 34.0))
        placed_xy.append(chosen)
        solids.append({
            "name": name, "group": group,
            "shape": {"kind": "box", "fromMm": [_r(chosen[0]), _r(chosen[1]), rail_top],
                      "toMm": [_r(chosen[2]), _r(chosen[3]), _r(rail_top + motor_h)]},
        })
        contacts.append({"pair": [name, "frame_base"]})
    return solids, contacts


def _build_motors_and_drives(
    si: dict, m_nom: float, m_low: float, m_high: float,
    deploy_vec: list[float], has_ext: bool, lift_mm: float, basis_note: str,
) -> tuple[dict, dict]:
    motors = {
        "brushless_12v": {
            "ktNmPerA": {"value": 0.0185, "assumed": [0.017, 0.020]},
            "ohm": {"value": 0.045, "assumed": [0.040, 0.055]},
            "keVsPerRad": {"value": 0.0190, "assumed": [0.0175, 0.0205]},
            "note": basis_note,
        },
    }
    drive_key = "swerve_drive" if si["drive"]["type"] == "swerve" else "drivetrain"
    drives = {
        drive_key: {
            "motor": "brushless_12v",
            "motorSolid": "drive_motor",
            "count": 4,
            "gear": 6.75,
            "efficiency": {"value": 0.90, "assumed": [0.85, 0.94]},
            "radiusMm": 50.8,
            "movingKg": _sourced_mass(m_nom, m_low, m_high),
            "statorLimitA": 60.0,
            "turns": [
                {"solid": n, "axis": [0.0, 1.0, 0.0]}
                for n in ("module_fl", "module_fr", "module_bl", "module_br")
            ],
            "note": basis_note,
        },
    }
    face = si["inputs"][0]["face"]
    if has_ext:
        ext_mm = max(abs(deploy_vec[0]), abs(deploy_vec[1]))
        in_axis = [round(v / ext_mm, 6) for v in deploy_vec]
        drives["intake_drive"] = {
            "motor": "brushless_12v",
            "motorSolid": "intake_motor",
            "gear": 5.0,
            "efficiency": {"value": 0.88, "assumed": [0.82, 0.92]},
            "statorLimitA": 30.0,
            "joint": {
                "group": "intake", "kind": "slide", "axis": in_axis,
                "perOutputTurn": 100.0, "travel": [0.0, _r(ext_mm)],
            },
            "note": basis_note,
        }
    else:
        roller_axis = [0.0, 1.0, 0.0] if face in ("front", "back") else [1.0, 0.0, 0.0]
        drives["intake_drive"] = {
            "motor": "brushless_12v",
            "motorSolid": "intake_motor",
            "gear": 3.0,
            "efficiency": {"value": 0.88, "assumed": [0.82, 0.92]},
            "radiusMm": 25.0,
            "inertiaKgM2": {"value": 0.0005, "assumed": [0.0002, 0.001]},
            "statorLimitA": 30.0,
            "turns": [{"solid": "intake_roller", "axis": roller_axis}],
            "note": basis_note,
        }
    if lift_mm > 0.0:
        drives["output_drive"] = {
            "motor": "brushless_12v",
            "motorSolid": "output_motor",
            "gear": 10.0,
            "efficiency": {"value": 0.88, "assumed": [0.82, 0.92]},
            "statorLimitA": 40.0,
            "joint": {
                "group": "output", "kind": "slide", "axis": [0.0, 0.0, 1.0],
                "perOutputTurn": 100.0, "travel": [0.0, _r(lift_mm)],
            },
            "note": basis_note,
        }
    else:
        drives["output_drive"] = {
            "motor": "brushless_12v",
            "motorSolid": "output_motor",
            "gear": 1.0,
            "efficiency": {"value": 0.92, "assumed": [0.88, 0.95]},
            "radiusMm": 50.8,
            "inertiaKgM2": {"value": 0.0015, "assumed": [0.0008, 0.003]},
            "statorLimitA": 40.0,
            "turns": [{"solid": "output_carriage", "axis": [0.0, 1.0, 0.0]}],
            "note": basis_note,
        }
    return motors, drives


def _build_poses_and_motions(si: dict, stowed_h: float, max_h: float, deploy_vec: list[float],
                             has_ext: bool, basis_note: str) -> tuple[dict, dict]:
    lift_mm = _r(max(0.0, max_h - stowed_h))
    deliver_vec = [0.0, 0.0, lift_mm] if lift_mm > 0.0 else [0.0, 0.0, 0.0]
    poses = {"stowed": {}}
    if has_ext:
        poses["intake_deployed"] = {"intake": [{"kind": "translation", "travelMm": deploy_vec}]}
    if lift_mm > 0.0:
        poses["raised"] = {"output": [{"kind": "translation", "travelMm": deliver_vec}]}

    in_q = si["inputs"][0]["secondsPerPiece"]
    xfer_q = si["storage"]["transferTime"]
    out_q = si["outputs"][0]["secondsPerPiece"]
    in_dur = _sourced_duration(in_q.value, in_q.low, in_q.high)
    xfer_dur = _sourced_duration(xfer_q.value, xfer_q.low, xfer_q.high)
    out_dur = _sourced_duration(out_q.value, out_q.low, out_q.high)
    cycle_deliver = deliver_vec if lift_mm > 0.0 else [0.0, -15.0, 0.0]

    if has_ext:
        ext_mm = _r(max(abs(deploy_vec[0]), abs(deploy_vec[1])))
        acquire = {"from": "stowed", "to": "intake_deployed", "drive": {"intake_drive": {"to": ext_mm}},
                   "durationS": in_dur, "note": basis_note}
        transfer = {"from": {"after": "acquire"}, "drive": {"intake_drive": {"to": 0.0}},
                    "durationS": xfer_dur, "note": basis_note}
    else:
        acquire = {"from": "stowed", "by": "spring", "moves": {"intake": [{"kind": "translation", "travelMm": deploy_vec}]},
                   "alsoRunning": [{"drive": "intake_drive", "currentA": {"value": 10.0, "assumed": [6.0, 15.0]}}],
                   "durationS": in_dur, "note": basis_note}
        transfer = {"from": {"after": "acquire"}, "by": "spring",
                    "moves": {"intake": [{"kind": "translation", "travelMm": [-v for v in deploy_vec]}]},
                    "alsoRunning": [{"drive": "intake_drive", "currentA": {"value": 10.0, "assumed": [6.0, 15.0]}}],
                    "durationS": xfer_dur, "note": basis_note}

    if lift_mm > 0.0:
        deliver = {"from": {"after": "transfer"}, "to": "raised", "drive": {"output_drive": {"to": lift_mm}},
                   "durationS": out_dur, "note": basis_note}
        park = {"from": {"after": "deliver"}, "drive": {"output_drive": {"to": 0.0}},
                "durationS": out_dur, "note": basis_note}
    else:
        deliver = {"from": {"after": "transfer"}, "by": "hand",
                   "moves": {"output": [{"kind": "translation", "travelMm": cycle_deliver}]},
                   "alsoRunning": [{"drive": "output_drive", "currentA": {"value": 16.0, "assumed": [10.0, 24.0]}}],
                   "durationS": out_dur, "note": basis_note}
        park = {"from": {"after": "deliver"}, "by": "hand",
                "moves": {"output": [{"kind": "translation", "travelMm": [-v for v in cycle_deliver]}]},
                "alsoRunning": [{"drive": "output_drive", "currentA": {"value": 8.0, "assumed": [4.0, 14.0]}}],
                "durationS": out_dur, "note": basis_note}

    motions = {
        "acquire": acquire,
        "transfer": transfer,
        "deliver": deliver,
        "park": park,
        "service_output": {
            "from": "stowed", "by": "hand",
            "moves": {"output": [{"kind": "translation", "travelMm": [0.0, 0.0, _r(stowed_h + 150.0)]}]},
            "note": "Pit extraction of output carriage.",
        },
    }
    return poses, motions


def _hopper_and_output_geometry(
    hx: float, hy: float, cx: float, cy: float, rail_top: float, stowed_h: float,
    bat_x0: float, bat_x1: float, face: str, has_ext: bool,
    wall_tops_mm: dict[str, float] | None = None,
) -> tuple[list[dict], list[dict], list[dict], list[float], list[tuple[float, float, float, float]]]:
    wall_t = 10.0
    floor_t = 10.0
    in_inset = 75.0 if has_ext else 90.0
    hopper_top = _r(max(rail_top + floor_t + 30.0, stowed_h - 5.0))
    hx0 = _r(max(bat_x1 + 15.0, -hx + (in_inset if face == "back" else cx + 15.0)))
    hx1 = _r(hx - (in_inset if face == "front" else 15.0))
    hy0 = _r(-hy + (in_inset if face == "right" else cy + 15.0))
    hy1 = _r(hy - (in_inset if face == "left" else cy + 15.0))
    if hx1 - hx0 < 60.0:
        hx0, hx1 = _r(-30.0), _r(30.0)
    if hy1 - hy0 < 60.0:
        hy0, hy1 = _r(-30.0), _r(30.0)
    z_floor_top = _r(rail_top + floor_t)
    wt = wall_tops_mm or {"front": hopper_top, "back": hopper_top, "left": hopper_top, "right": hopper_top}
    solids = [
        {"name": "hopper_floor", "group": "storage", "shape": {
            "kind": "box", "fromMm": [hx0, hy0, rail_top], "toMm": [hx1, hy1, z_floor_top],
        }},
        {"name": "hopper_wall_front", "group": "storage", "shape": {
            "kind": "box", "fromMm": [_r(hx1 - wall_t), hy0, z_floor_top], "toMm": [hx1, hy1, wt["front"]],
        }},
        {"name": "hopper_wall_back", "group": "storage", "shape": {
            "kind": "box", "fromMm": [hx0, hy0, z_floor_top], "toMm": [_r(hx0 + wall_t), hy1, wt["back"]],
        }},
        {"name": "hopper_wall_left", "group": "storage", "shape": {
            "kind": "box", "fromMm": [_r(hx0 + wall_t), _r(hy1 - wall_t), z_floor_top], "toMm": [_r(hx1 - wall_t), hy1, wt["left"]],
        }},
        {"name": "hopper_wall_right", "group": "storage", "shape": {
            "kind": "box", "fromMm": [_r(hx0 + wall_t), hy0, z_floor_top], "toMm": [_r(hx1 - wall_t), _r(hy0 + wall_t), wt["right"]],
        }},
    ]
    contacts = [
        {"pair": ["hopper_floor", "frame_base"]},
        {"pair": ["hopper_wall_front", "hopper_floor"]},
        {"pair": ["hopper_wall_back", "hopper_floor"]},
        {"pair": ["hopper_wall_left", "hopper_floor"]},
        {"pair": ["hopper_wall_right", "hopper_floor"]},
        {"pair": ["hopper_wall_left", "hopper_wall_front"]},
        {"pair": ["hopper_wall_left", "hopper_wall_back"]},
        {"pair": ["hopper_wall_right", "hopper_wall_front"]},
        {"pair": ["hopper_wall_right", "hopper_wall_back"]},
    ]
    out_y0 = 55.0
    out_y1 = _r(min(115.0, hy - (75.0 if face == "left" else cy + 15.0)))
    if out_y1 - out_y0 < 20.0:
        out_y0, out_y1 = _r(-hy + cy + 15.0), _r(-hy + cy + 55.0)
    solids.append({"name": "output_carriage", "group": "output", "shape": {
        "kind": "box", "fromMm": [bat_x0, out_y0, rail_top], "toMm": [bat_x1, out_y1, stowed_h],
    }})
    contacts.append({"pair": ["output_carriage", "frame_base"]})

    hcx, hcy = _r(0.5 * (hx0 + hx1)), _r(0.5 * (hy0 + hy1))
    pay_z1 = _r(min(hopper_top - 2.0, z_floor_top + 24.0))
    solids.append({"name": "sample_piece", "group": "payload", "shape": {
        "kind": "box", "fromMm": [_r(hcx - 12.0), _r(hcy - 12.0), z_floor_top],
        "toMm": [_r(hcx + 12.0), _r(hcy + 12.0), pay_z1],
    }})
    contacts.append({"pair": ["sample_piece", "hopper_floor"]})

    mounts = [
        {"group": "storage", "member": "hopper_floor", "on": "frame_base", "atMm": [hcx, hcy, rail_top]},
        {"group": "output", "member": "output_carriage", "on": "frame_base",
         "atMm": [_r(0.5 * (bat_x0 + bat_x1)), _r(0.5 * (out_y0 + out_y1)), rail_top]},
    ]
    inner_box = [_r(hx0 + wall_t), _r(hy0 + wall_t), z_floor_top, _r(hx1 - wall_t), _r(hy1 - wall_t), hopper_top]
    occupied_xy = [(hx0, hy0, hx1, hy1), (bat_x0, _r(out_y0 - 15.0), bat_x1, out_y1)]
    return solids, contacts, mounts, inner_box, occupied_xy


def _motor_solids_for_concept(
    hx: float, hy: float, cx: float, cy: float, rail_top: float, stowed_h: float,
    bat_x0: float, bat_x1: float, extra_occupied: list[tuple[float, float, float, float]],
    in_solids: list[dict], deploy_vec: list[float],
) -> tuple[list[dict], list[dict]]:
    in_mount_box = (
        min(in_solids[0]["shape"]["fromMm"][0], in_solids[0]["shape"]["toMm"][0]),
        min(in_solids[0]["shape"]["fromMm"][1], in_solids[0]["shape"]["toMm"][1]),
        max(in_solids[0]["shape"]["fromMm"][0], in_solids[0]["shape"]["toMm"][0]),
        max(in_solids[0]["shape"]["fromMm"][1], in_solids[0]["shape"]["toMm"][1]),
    )
    ir = in_solids[1]["shape"]
    ir_sweep_box = (
        min(ir["fromMm"][0], ir["fromMm"][0] + deploy_vec[0], ir["toMm"][0], ir["toMm"][0] + deploy_vec[0]),
        min(ir["fromMm"][1], ir["fromMm"][1] + deploy_vec[1], ir["toMm"][1], ir["toMm"][1] + deploy_vec[1]),
        max(ir["fromMm"][0], ir["fromMm"][0] + deploy_vec[0], ir["toMm"][0], ir["toMm"][0] + deploy_vec[0]),
        max(ir["fromMm"][1], ir["fromMm"][1] + deploy_vec[1], ir["toMm"][1], ir["toMm"][1] + deploy_vec[1]),
    )
    occupied_xy = [
        (bat_x0, -35.0, bat_x1, 35.0),
        *extra_occupied,
        in_mount_box,
        ir_sweep_box,
    ]
    return _place_motor_solids(
        hx, hy, cx, cy, rail_top, stowed_h, occupied_xy,
        [("drive_motor", "drive"), ("intake_motor", "structure"), ("output_motor", "structure")],
    )


def lower_concept_to_design(concept: Concept, piece_metrics=None) -> dict:
    """Deterministically lower a validated Concept into a runnable frc-design-kernel/design@1 dict."""
    si = concept.si
    body = si["body"]
    frame_x = _r(body["frameLength"].value * MM)
    frame_y = _r(body["frameWidth"].value * MM)
    hx, hy = frame_x / 2.0, frame_y / 2.0
    bt = _r(body["bumper"].value * MM)
    gc = _r(body["groundClearance"].value * MM) if "groundClearance" in body else DEFAULT_GROUND_CLEARANCE_MM
    rail_h = min(DEFAULT_RAIL_HEIGHT_MM, max(20.0, (body["stowedHeight"].value * MM - gc) * 0.25))
    rail_top = _r(gc + rail_h)
    stowed_h = _r(body["stowedHeight"].value * MM)
    max_h = _r(body["maxHeight"].value * MM)
    bumper_top = _r(min(stowed_h - 35.0, gc + 127.0)) if bt > 0.0 else rail_top
    profile = body.get("frameProfile")
    cx, cy = _chamfer_xy(hx, hy, profile)

    mass_q = si["mass"]
    m_nom, m_low, m_high = (mass_q.value, mass_q.low, mass_q.high) if mass_q else DEFAULT_MASS_KG
    basis_note = f"Lowered from concept '{concept.id}' ({concept.name})."
    has_cap = any(q.value > 0 for q in si["storage"].get("capacity", {}).values())
    groups = _build_groups(m_nom, m_low, m_high, basis_note, payload_carried_by=("storage" if has_cap else "output"))

    solids = [{"name": "frame_base", "group": "structure", "shape": _frame_shape(hx, hy, gc, rail_top, profile)}]
    contacts = []

    dt_solids, dt_contacts = _drivetrain_solids(hx, hy, gc, profile)
    solids.extend(dt_solids)
    contacts.extend(dt_contacts)

    bmp_solids, bmp_contacts = _bumper_solids(hx, hy, bt, gc, bumper_top, profile)
    solids.extend(bmp_solids)
    contacts.extend(bmp_contacts)

    bat_x0 = _r(-hx + cx + 15.0)
    bat_x1 = _r(min(-hx + cx + 75.0, -70.0))
    bat_h = min(80.0, max(25.0, stowed_h - rail_top - 20.0))
    solids.append({"name": "battery_pack", "group": "battery", "shape": {
        "kind": "box", "fromMm": [bat_x0, -35.0, rail_top], "toMm": [bat_x1, 35.0, _r(rail_top + bat_h)],
    }})
    contacts.append({"pair": ["battery_pack", "frame_base"]})

    in_solids, in_contacts, in_mount, deploy_vec, has_ext = _intake_geometry(
        hx, hy, rail_top, bumper_top, stowed_h, si["inputs"][0],
    )
    solids.extend(in_solids)
    contacts.extend(in_contacts)

    hopper_top = _r(max(rail_top + 40.0, stowed_h - 5.0))
    wall_tops_mm = stepped_hopper_wall_tops_mm(concept, piece_metrics, _r(rail_top + 10.0), hopper_top)
    hop_solids, hop_contacts, hop_mounts, hopper_inner_box, hop_occ = _hopper_and_output_geometry(
        hx, hy, cx, cy, rail_top, stowed_h, bat_x0, bat_x1, si["inputs"][0]["face"], has_ext, wall_tops_mm,
    )
    solids.extend(hop_solids)
    contacts.extend(hop_contacts)

    m_solids, m_contacts = _motor_solids_for_concept(
        hx, hy, cx, cy, rail_top, stowed_h, bat_x0, bat_x1, hop_occ, in_solids, deploy_vec,
    )
    solids.extend(m_solids)
    contacts.extend(m_contacts)

    lift_mm = _r(max(0.0, max_h - stowed_h))
    motors, drives = _build_motors_and_drives(si, m_nom, m_low, m_high, deploy_vec, has_ext, lift_mm, basis_note)
    mounts = [hop_mounts[0], in_mount, hop_mounts[1]]
    poses, motions = _build_poses_and_motions(si, stowed_h, max_h, deploy_vec, has_ext, basis_note)

    design = {
        "schema": "frc-design-kernel/design@1",
        "name": f"{concept.name} (preliminary blockout)",
        "units": {"length": "mm", "mass": "kg"},
        "frame": "Origin on floor at robot center; +X forward, +Y left, +Z up.",
        "groups": groups,
        "solids": solids,
        "mounts": mounts,
        "contacts": contacts,
        "motors": motors,
        "drives": drives,
        "battery": {
            "openCircuitV": {"value": 12.6, "assumed": [12.2, 12.9]},
            "resistanceOhm": {"value": 0.02, "assumed": [0.015, 0.03]},
            "note": basis_note,
        },
        "poses": poses,
        "motions": motions,
    }
    if piece_metrics is not None:
        apply_cargo_scaffolding(design, concept, piece_metrics, hopper_inner_box=hopper_inner_box)
    return design
