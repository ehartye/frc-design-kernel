"""Lower a validated frc-design-kernel/concept@1 into a starter frc-design-kernel/design@1 blockout.

The lowered design is deterministic, uses mm and kg, has zero floating solids (every solid chains
to the floor through declared touching contacts), satisfies all preliminary-design role/mount/cycle
invariants, matches the concept's stowed/max heights and frame/bumper footprint in 3D, and
distributes the concept's mass range across its groups.
Pure standard library — no CAD kernel or NumPy.
"""
from .concept import Concept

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


def _build_groups(m_nom: float, m_low: float, m_high: float, basis_note: str) -> dict:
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
            entry["carriedBy"] = "output"
        groups[name] = entry
    return groups


def _build_poses_and_motions(si: dict, stowed_h: float, max_h: float, deploy_vec: list[float],
                             has_ext: bool, basis_note: str) -> tuple[dict, dict]:
    lift_mm = _r(max(0.0, max_h - stowed_h))
    deliver_vec = [0.0, 0.0, lift_mm] if lift_mm > 0.0 else [0.0, 0.0, 0.0]
    poses = {"stowed": {}}
    if has_ext:
        poses["intake_deployed"] = {"intake": [{"kind": "translation", "travelMm": deploy_vec}]}
    if lift_mm > 0.0:
        poses["raised"] = {"output": [{"kind": "translation", "travelMm": deliver_vec}]}

    in_s = _r(si["inputs"][0]["secondsPerPiece"].value)
    xfer_s = _r(max(0.05, si["storage"]["transferTime"].value))
    out_s = _r(si["outputs"][0]["secondsPerPiece"].value)
    cycle_deliver = deliver_vec if lift_mm > 0.0 else [0.0, -15.0, 0.0]
    motions = {
        "acquire": {
            "from": "stowed", "by": "spring",
            "moves": {"intake": [{"kind": "translation", "travelMm": deploy_vec}]},
            "durationS": in_s, "note": basis_note,
        },
        "transfer": {
            "from": {"after": "acquire"}, "by": "spring",
            "moves": {"intake": [{"kind": "translation", "travelMm": [-v for v in deploy_vec]}]},
            "durationS": xfer_s, "note": basis_note,
        },
        "deliver": {
            "from": {"after": "transfer"}, "by": "hand",
            "moves": {"output": [{"kind": "translation", "travelMm": cycle_deliver}]},
            "durationS": out_s, "note": basis_note,
        },
        "park": {
            "from": {"after": "deliver"}, "by": "hand",
            "moves": {"output": [{"kind": "translation", "travelMm": [-v for v in cycle_deliver]}]},
            "durationS": out_s, "note": basis_note,
        },
        "service_output": {
            "from": "stowed", "by": "hand",
            "moves": {"output": [{"kind": "translation", "travelMm": [0.0, 0.0, _r(stowed_h + 150.0)]}]},
            "note": "Pit extraction of output carriage.",
        },
    }
    return poses, motions


def lower_concept_to_design(concept: Concept) -> dict:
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
    cx, _ = _chamfer_xy(hx, hy, profile)

    mass_q = si["mass"]
    m_nom, m_low, m_high = (mass_q.value, mass_q.low, mass_q.high) if mass_q else DEFAULT_MASS_KG
    basis_note = f"Lowered from concept '{concept.id}' ({concept.name})."
    groups = _build_groups(m_nom, m_low, m_high, basis_note)

    solids = [{"name": "frame_base", "group": "structure", "shape": _frame_shape(hx, hy, gc, rail_top, profile)}]
    contacts = []

    dt_solids, dt_contacts = _drivetrain_solids(hx, hy, gc, profile)
    solids.extend(dt_solids)
    contacts.extend(dt_contacts)

    bmp_solids, bmp_contacts = _bumper_solids(hx, hy, bt, gc, bumper_top, profile)
    solids.extend(bmp_solids)
    contacts.extend(bmp_contacts)

    # Battery pack near rear-left/center of frame, well clear of central storage bay.
    bat_x0 = _r(-hx + cx + 15.0)
    bat_x1 = _r(min(-hx + cx + 75.0, -70.0))
    bat_h = min(80.0, max(25.0, stowed_h - rail_top - 20.0))
    solids.append({"name": "battery_pack", "group": "battery", "shape": {
        "kind": "box", "fromMm": [bat_x0, -35.0, rail_top], "toMm": [bat_x1, 35.0, _r(rail_top + bat_h)],
    }})
    contacts.append({"pair": ["battery_pack", "frame_base"]})

    # Storage & output stack centered inside frame, clear of battery and intake edge.
    core_hx = min(55.0, max(30.0, hx - 110.0))
    core_hy = min(55.0, max(30.0, hy - 110.0))
    storage_top = _r(rail_top + max(40.0, (stowed_h - rail_top) * 0.45))
    solids.append({"name": "storage_bay", "group": "storage", "shape": {
        "kind": "box", "fromMm": [_r(-core_hx), _r(-core_hy), rail_top], "toMm": [_r(core_hx), _r(core_hy), storage_top],
    }})
    contacts.append({"pair": ["storage_bay", "frame_base"]})

    out_hx, out_hy = _r(core_hx * 0.75), _r(core_hy * 0.75)
    solids.append({"name": "output_carriage", "group": "output", "shape": {
        "kind": "box", "fromMm": [-out_hx, -out_hy, storage_top], "toMm": [out_hx, out_hy, stowed_h],
    }})
    contacts.append({"pair": ["output_carriage", "storage_bay"]})

    # Payload carried rigidly by output, touching its +Y side face, >= 10 mm above storage_bay.
    pay_z0 = _r(min(stowed_h - 20.0, storage_top + 10.0))
    pay_z1 = _r(min(stowed_h - 2.0, pay_z0 + 25.0))
    solids.append({"name": "sample_piece", "group": "payload", "shape": {
        "kind": "box", "fromMm": [-12.0, out_hy, pay_z0], "toMm": [12.0, _r(out_hy + 22.0), pay_z1],
    }})
    contacts.append({"pair": ["sample_piece", "output_carriage"]})

    in_solids, in_contacts, in_mount, deploy_vec, has_ext = _intake_geometry(
        hx, hy, rail_top, bumper_top, stowed_h, si["inputs"][0],
    )
    solids.extend(in_solids)
    contacts.extend(in_contacts)

    mounts = [
        {"group": "storage", "member": "storage_bay", "on": "frame_base", "atMm": [0.0, 0.0, rail_top]},
        in_mount,
        {"group": "output", "member": "output_carriage", "on": "storage_bay", "atMm": [0.0, 0.0, storage_top]},
    ]
    poses, motions = _build_poses_and_motions(si, stowed_h, max_h, deploy_vec, has_ext, basis_note)

    return {
        "schema": "frc-design-kernel/design@1",
        "name": f"{concept.name} (preliminary blockout)",
        "units": {"length": "mm", "mass": "kg"},
        "frame": "Origin on floor at robot center; +X forward, +Y left, +Z up.",
        "groups": groups,
        "solids": solids,
        "mounts": mounts,
        "contacts": contacts,
        "battery": {
            "openCircuitV": {"value": 12.6, "assumed": [12.2, 12.9]},
            "resistanceOhm": {"value": 0.02, "assumed": [0.015, 0.03]},
            "note": basis_note,
        },
        "poses": poses,
        "motions": motions,
    }
