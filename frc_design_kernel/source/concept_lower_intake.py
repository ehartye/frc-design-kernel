"""Intake and expandable hopper collar geometry helpers for concept_lower.

Extracted from ``concept_lower.py`` to keep both modules concise and acyclic.
Pure standard library — no CAD kernel or NumPy.
"""

from __future__ import annotations

MM = 1000.0


def _r(val: float) -> float:
    return round(float(val), 2)


def _axis_box(face: str, along_lo: float, along_hi: float, lat_half: float, z0: float, z1: float) -> tuple[list[float], list[float]]:
    if face == "front":
        return [_r(along_lo), _r(-lat_half), _r(z0)], [_r(along_hi), _r(lat_half), _r(z1)]
    if face == "back":
        return [_r(-along_hi), _r(-lat_half), _r(z0)], [_r(-along_lo), _r(lat_half), _r(z1)]
    if face == "left":
        return [_r(-lat_half), _r(along_lo), _r(z0)], [_r(lat_half), _r(along_hi), _r(z1)]
    return [_r(-lat_half), _r(-along_hi), _r(z0)], [_r(lat_half), _r(-along_lo), _r(z1)]


def _axis_vec(face: str, mag: float) -> list[float]:
    v = _r(mag)
    if face == "front":
        return [v, 0.0, 0.0]
    if face == "back":
        return [-v, 0.0, 0.0]
    if face == "left":
        return [0.0, v, 0.0]
    return [0.0, -v, 0.0]


def intake_geometry(
    hx: float,
    hy: float,
    gc: float,
    rail_top: float,
    bumper_top: float,
    stowed_h: float,
    bt: float,
    inp: dict,
) -> tuple[list[dict], list[dict], dict, list[float], bool]:
    """Build intake_mount and intake_roller solids, contacts, mount, deploy vector, and has_ext flag."""
    face = inp["face"]
    ext = max(0.0, inp["extension"].value * MM)
    mount_kind = str(inp.get("mount", "under-bumper" if ext <= 1e-6 else "over-bumper"))
    width = min(inp["width"].value * MM, (2.0 * hy if face in ("front", "back") else 2.0 * hx) - 40.0)
    width = max(80.0, width)
    depth = 50.0
    has_ext = ext > 0.0
    slide = ext if has_ext else 15.0
    edge = hx if face in ("front", "back") else hy

    if mount_kind == "under-bumper":
        lip_reach = min(bt, 40.0) if not has_ext else max(0.0, bt - ext)
        if gc >= 18.0:
            z0 = _r(max(5.0, gc - min(30.0, gc - 5.0)))
            z1 = _r(gc)
            rz1 = _r(gc - 2.0)
            r_hi = _r(edge + lip_reach)
        else:
            z0 = _r(rail_top)
            z1 = _r(min(bumper_top, max(rail_top + 20.0, stowed_h - 12.0)))
            rz1 = z1
            r_hi = _r(edge - 15.0)
        m_lo, m_hi = _r(edge - depth - 15.0), _r(edge - 15.0)
        m_from, m_to = _axis_box(face, m_lo, m_hi, width * 0.35, z0, z1)
        b_from, b_to = _axis_box(face, m_hi, max(m_hi + 15.0, r_hi), width * 0.5, z0, rz1)
        travel = _axis_vec(face, slide if has_ext else -min(slide, 10.0))
        mount_at = _axis_vec(face, 0.5 * (m_lo + m_hi))
        mount_at[2] = _r(z1)
    else:
        bar_h = min(45.0, max(20.0, stowed_h - bumper_top - 12.0))
        z_mount_top = min(stowed_h - bar_h, max(rail_top + 12.0, bumper_top + 10.0))
        z_bar_top = z_mount_top + bar_h
        m_lo, m_hi = _r(edge - depth - 15.0), _r(edge - 15.0)
        m_from, m_to = _axis_box(face, m_lo, m_hi, width * 0.35, rail_top, z_mount_top)
        b_from, b_to = _axis_box(face, m_lo, m_hi, width * 0.5, z_mount_top, z_bar_top)
        travel = _axis_vec(face, slide if has_ext else -slide)
        mount_at = _axis_vec(face, 0.5 * (m_lo + m_hi))
        mount_at[2] = _r(z_mount_top)

    solids = [
        {"name": "intake_mount", "group": "structure", "shape": {"kind": "box", "fromMm": m_from, "toMm": m_to}},
        {"name": "intake_roller", "group": "intake", "shape": {"kind": "box", "fromMm": b_from, "toMm": b_to}},
    ]
    contacts = [
        {"pair": ["intake_mount", "frame_base"]},
        {"pair": ["intake_roller", "intake_mount"]},
    ]
    mount = {"group": "intake", "member": "intake_roller", "on": "intake_mount", "atMm": mount_at}
    return solids, contacts, mount, travel, has_ext


def expansion_collar_solids(
    hx0: float,
    hx1: float,
    hy0: float,
    hy1: float,
    stowed_top: float,
    exp_top: float,
    wall_t: float,
    wall_tops_mm: dict[str, float],
) -> tuple[list[dict], list[dict]]:
    """Build lightweight connected expansion corner posts and top collar rails when expanded."""
    if exp_top <= stowed_top + 1.0:
        return [], []
    rail_h = 12.0
    z_rail_bot = _r(max(stowed_top + 1.0, exp_top - rail_h))
    post_w = wall_t
    corners = (
        ("hopper_exp_post_fl", hx1 - post_w, hx1, hy1 - post_w, hy1, "hopper_wall_front"),
        ("hopper_exp_post_fr", hx1 - post_w, hx1, hy0, hy0 + post_w, "hopper_wall_front"),
        ("hopper_exp_post_bl", hx0, hx0 + post_w, hy1 - post_w, hy1, "hopper_wall_back"),
        ("hopper_exp_post_br", hx0, hx0 + post_w, hy0, hy0 + post_w, "hopper_wall_back"),
    )
    solids: list[dict] = []
    contacts: list[dict] = []
    for name, px0, px1, py0, py1, base_wall in corners:
        w_key = "front" if "front" in base_wall else "back"
        z_bot = _r(min(wall_tops_mm.get(w_key, stowed_top), stowed_top))
        if exp_top <= z_bot + 1.0:
            continue
        solids.append({
            "name": name,
            "group": "storage",
            "shape": {"kind": "box", "fromMm": [_r(px0), _r(py0), z_bot], "toMm": [_r(px1), _r(py1), _r(exp_top)]},
        })
        contacts.append({"pair": [name, base_wall]})
    if not solids:
        return [], []
    rx0, rx1 = _r(hx0 + post_w), _r(hx1 - post_w)
    if rx1 > rx0 + 1.0:
        collar_defs = (
            ("hopper_exp_rail_left", [rx0, _r(hy1 - wall_t), z_rail_bot], [rx1, _r(hy1), _r(exp_top)],
             ["hopper_exp_post_fl", "hopper_exp_post_bl"]),
            ("hopper_exp_rail_right", [rx0, _r(hy0), z_rail_bot], [rx1, _r(hy0 + wall_t), _r(exp_top)],
             ["hopper_exp_post_fr", "hopper_exp_post_br"]),
        )
        for name, f_mm, t_mm, links in collar_defs:
            solids.append({"name": name, "group": "storage", "shape": {"kind": "box", "fromMm": f_mm, "toMm": t_mm}})
            for link in links:
                if any(s["name"] == link for s in solids):
                    contacts.append({"pair": [name, link]})
    return solids, contacts
