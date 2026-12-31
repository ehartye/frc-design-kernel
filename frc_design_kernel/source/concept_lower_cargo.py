"""Cargo scaffolding helper for concept_lower: builds design@1 cargo block, packed payload solids, and mass."""

from __future__ import annotations

import math

SHAPE_MAP = {
    "BALL": "sphere",
    "SPHERE": "sphere",
    "CYLINDER": "cylinder",
    "RING": "ring",
    "TORUS": "ring",
    "BOX": "box",
    "PRISM": "box",
    "CUBE": "box",
    "CONE": "cylinder",
}


def _norm(token: str) -> str:
    return str(token).strip().lower().removeprefix("piece.").replace("_", " ")


def _r(val: float) -> float:
    return round(float(val), 2)


def _extract_metrics(item) -> dict | None:
    if item is None:
        return None
    if hasattr(item, "to_dict"):
        return item.to_dict()
    if isinstance(item, dict) and ("solidVolumeM3" in item or "solid_volume_m3" in item):
        vol_m3 = item.get("solidVolumeM3", item.get("solid_volume_m3"))
        narrow = item.get("narrowMm", item.get("narrow_mm"))
        dims = item.get("dimensionsMm", item.get("dimensions_mm", [narrow, narrow, narrow]))
        return {
            "term": item.get("term", "piece"),
            "shape": item.get("shape", "BALL"),
            "narrowMm": float(narrow),
            "dimensionsMm": [float(v) for v in dims],
            "innerDiameterMm": item.get("innerDiameterMm", item.get("inner_diameter_mm")),
            "solidVolumeMm3": float(vol_m3) * 1e9,
            "massKg": item.get("massKg", item.get("mass_kg")),
            "massRangeKg": item.get("massRangeKg", item.get("mass_range_kg")),
        }
    return None


def _pick_piece(capacity_map: dict, piece_metrics) -> tuple[str, int, dict] | None:
    single = _extract_metrics(piece_metrics)
    for key, cap_q in capacity_map.items():
        cap = max(1, int(round(cap_q.value)))
        if single is not None:
            if len(capacity_map) == 1 or _norm(single["term"]) == _norm(key):
                return key, cap, single
        elif isinstance(piece_metrics, dict):
            norm_k = _norm(key)
            for mk, mv in piece_metrics.items():
                if _norm(mk) == norm_k:
                    parsed = _extract_metrics(mv)
                    if parsed is not None:
                        return key, cap, parsed
    return None


def _passage_waypoints(bay: list[float], dims: list[float], narrow_mm: float, face: str) -> list[list[float]]:
    ix0, iy0, iz0, ix1, iy1, iz1 = bay
    half_n = 0.5 * narrow_mm
    half_wide = 0.5 * max(float(v) for v in dims)
    cx = 0.5 * (ix0 + ix1)
    cy = 0.5 * (iy0 + iy1)
    z_mid = _r(min(iz1 - half_n - 2.0, iz0 + half_n + 4.0))
    z_mid = max(_r(iz0 + half_n + 1.0), z_mid)
    if face in ("left", "right"):
        y_lo = iy0 + half_wide + 4.0
        y_hi = iy1 - half_wide - 4.0
        if y_hi <= y_lo:
            y_lo, y_hi = cy - 5.0, cy + 5.0
        return [[_r(cx), _r(y_lo), z_mid], [_r(cx), _r(y_hi), z_mid]]
    x_lo = ix0 + half_wide + 4.0
    x_hi = ix1 - half_wide - 4.0
    if x_hi <= x_lo:
        x_lo, x_hi = cx - 5.0, cx + 5.0
    return [[_r(x_lo), _r(cy), z_mid], [_r(x_hi), _r(cy), z_mid]]


def _piece_shape_dict(shape_kind: str, center: tuple[float, float, float], dims: list[float], narrow_mm: float) -> tuple[dict, tuple[float, float, float]]:
    px, py, pz = center
    if shape_kind == "sphere":
        rad = 0.5 * narrow_mm
        return {"kind": "sphere", "centerMm": [_r(px), _r(py), _r(pz)], "radiusMm": _r(rad)}, (rad, rad, rad)
    if shape_kind in ("cylinder", "ring"):
        rad = 0.5 * float(dims[0])
        hh = 0.5 * float(dims[2])
        return {
            "kind": "cylinder",
            "fromMm": [_r(px), _r(py), _r(pz - hh)],
            "toMm": [_r(px), _r(py), _r(pz + hh)],
            "radiusMm": _r(rad),
        }, (rad, rad, hh)
    hx, hy, hz = 0.5 * float(dims[0]), 0.5 * float(dims[1]), 0.5 * float(dims[2])
    return {
        "kind": "box",
        "fromMm": [_r(px - hx), _r(py - hy), _r(pz - hz)],
        "toMm": [_r(px + hx), _r(py + hy), _r(pz + hz)],
    }, (hx, hy, hz)


def _place_packed_payload_solids(
    design: dict, cargo: dict, bay: list[float], dims: list[float], capacity: int,
) -> None:
    from ..geometry.packing import pack_bay_centers_pure

    ix0, iy0, iz0, ix1, iy1, iz1 = bay
    inset_bay = [ix0 + 1.5, iy0 + 1.5, iz0, ix1 - 1.5, iy1 - 1.5, iz1]
    centers = pack_bay_centers_pure([inset_bay], cargo)
    if len(centers) < capacity:
        full_centers = pack_bay_centers_pure([bay], cargo)
        if len(full_centers) > len(centers):
            centers = full_centers
    centers = sorted(centers, key=lambda p: (round(p[2], 3), round(p[0], 3), round(p[1], 3)))[:capacity]
    if not centers:
        return

    design["solids"] = [s for s in design["solids"] if s["name"] != "sample_piece"]
    design["contacts"] = [c for c in design["contacts"] if "sample_piece" not in c["pair"]]
    shape_kind = cargo["pieceShape"]
    narrow_mm = float(cargo["pieceNarrowMm"])
    placed_meta: list[tuple[str, tuple[float, float, float]]] = []
    for idx, center in enumerate(centers, 1):
        name = f"payload_piece_{idx}"
        shape_dict, (rx, ry, rz) = _piece_shape_dict(shape_kind, center, dims, narrow_mm)
        design["solids"].append({"name": name, "group": "payload", "shape": shape_dict})
        if center[2] - rz <= iz0 + 2.0:
            design["contacts"].append({"pair": [name, "hopper_floor"]})
        elif placed_meta:
            lower = min(placed_meta, key=lambda item: math.dist(center, item[1]))
            design["contacts"].append({"pair": [name, lower[0]]})
        if center[0] + rx >= ix1 - 1.5:
            design["contacts"].append({"pair": [name, "hopper_wall_front"]})
        if center[0] - rx <= ix0 + 1.5:
            design["contacts"].append({"pair": [name, "hopper_wall_back"]})
        if center[1] + ry >= iy1 - 1.5:
            design["contacts"].append({"pair": [name, "hopper_wall_left"]})
        if center[1] - ry <= iy0 + 1.5:
            design["contacts"].append({"pair": [name, "hopper_wall_right"]})
        placed_meta.append((name, center))


def stepped_hopper_wall_tops_mm(
    concept,
    piece_metrics,
    z_floor_top: float,
    default_top: float,
) -> dict[str, float]:
    """Compute stepped firing-sector hopper wall tops (mm) for ranged/turret concepts."""
    from .concept_hopper import DEFAULT_PIECE_RADIUS_M, compute_concept_hopper_bounds
    from .concept_geometry_spec import concept_to_hopper_spec

    picked = _pick_piece(concept.si["storage"]["capacity"], piece_metrics) if piece_metrics is not None else None
    piece_r_m = (0.5 * float(picked[2]["narrowMm"]) / 1000.0) if picked is not None else DEFAULT_PIECE_RADIUS_M
    h_spec = concept_to_hopper_spec(concept)
    bounds = compute_concept_hopper_bounds(h_spec, piece_radius_m=piece_r_m, expanded=h_spec.is_expandable)
    wt = bounds["wallTopsM"]
    min_top = _r(z_floor_top + 30.0)
    return {
        "front": _r(max(min_top, min(default_top, float(wt["pos_x"]) * 1000.0))),
        "back": _r(max(min_top, min(default_top, float(wt["neg_x"]) * 1000.0))),
        "left": _r(max(min_top, min(default_top, float(wt["pos_y"]) * 1000.0))),
        "right": _r(max(min_top, min(default_top, float(wt["neg_y"]) * 1000.0))),
    }


FACE_YAW_DEG = {"front": 0.0, "left": 90.0, "back": 180.0, "right": -90.0}


def _face_inset_xy_mm(concept, face: str, inset_m: float = 0.09) -> tuple[float, float]:
    hx = 0.5 * float(concept.si["body"]["frameLength"].value)
    hy = 0.5 * float(concept.si["body"]["frameWidth"].value)
    if face == "front":
        return _r(max(0.0, hx - inset_m) * 1000.0), 0.0
    if face == "back":
        return _r(-max(0.0, hx - inset_m) * 1000.0), 0.0
    if face == "left":
        return 0.0, _r(max(0.0, hy - inset_m) * 1000.0)
    return 0.0, _r(-max(0.0, hy - inset_m) * 1000.0)


def _build_launch_ports(concept, piece_metrics) -> list[dict]:
    from .concept_geometry_spec import concept_to_hopper_spec
    from .concept_hopper import DEFAULT_PIECE_RADIUS_M, compute_concept_hopper_bounds

    ranged_outputs = [
        out for out in concept.si.get("outputs", ())
        if out.get("kind") == "ranged" and isinstance(out.get("ranged"), dict)
    ]
    if not ranged_outputs:
        return []
    picked = _pick_piece(concept.si["storage"]["capacity"], piece_metrics) if piece_metrics is not None else None
    piece_r_m = (0.5 * float(picked[2]["narrowMm"]) / 1000.0) if picked is not None else DEFAULT_PIECE_RADIUS_M
    h_spec = concept_to_hopper_spec(concept)
    bounds = compute_concept_hopper_bounds(h_spec, piece_radius_m=piece_r_m, expanded=h_spec.is_expandable)
    mount = bounds.get("turretMountM")

    ports: list[dict] = []
    for out in ranged_outputs:
        ranged = out["ranged"]
        face = out.get("face", "front")
        turret_q = ranged.get("turret")
        is_turreted = turret_q is not None
        if is_turreted and mount is not None:
            px_mm = _r(float(mount["pivotM"][0]) * 1000.0)
            py_mm = _r(float(mount["pivotM"][1]) * 1000.0)
            muzzle_fwd_mm = _r(float(mount["muzzleReachM"]) * 1000.0)
        else:
            px_mm, py_mm = _face_inset_xy_mm(concept, face)
            muzzle_fwd_mm = 0.0
        pz_mm = _r(float(ranged["releaseHeight"].value) * 1000.0)
        yaw_range = [_r(turret_q.low), _r(turret_q.high)] if is_turreted else [0.0, 0.0]
        el_q = ranged["elevation"]
        el_lo = max(0.0, min(90.0, float(el_q.low)))
        el_hi = max(el_lo, min(90.0, float(el_q.high)))
        ports.append({
            "name": str(out["id"]),
            "pivotMm": [px_mm, py_mm, pz_mm],
            "muzzleForwardMm": muzzle_fwd_mm,
            "baseYawDeg": FACE_YAW_DEG.get(face, 0.0),
            "yawRangeDeg": yaw_range,
            "elevationRangeDeg": [_r(el_lo), _r(el_hi)],
            "launchSpeedMps": _r(float(ranged["launchSpeed"].low)),
            "ignoreGroups": ["output"],
        })
    return ports


def _step_lowered_hopper_walls(design: dict, launch_ports: list[dict], dims: list[float], narrow_mm: float, z_floor_top: float) -> None:
    """Step lowered hopper wall tops to clear actual emitted launchPorts with margin."""
    if not launch_ports:
        return
    r_half = 0.5 * narrow_mm
    ext_xy = 0.5 * max(float(v) for v in dims)
    margin = 16.0
    wall_names = ("hopper_wall_front", "hopper_wall_back", "hopper_wall_left", "hopper_wall_right")
    for solid in design["solids"]:
        if solid["name"] not in wall_names or solid["shape"].get("kind") != "box":
            continue
        f_mm, t_mm = solid["shape"]["fromMm"], solid["shape"]["toMm"]
        wx0, wy0 = min(f_mm[0], t_mm[0]), min(f_mm[1], t_mm[1])
        wx1, wy1 = max(f_mm[0], t_mm[0]), max(f_mm[1], t_mm[1])
        z_top = float(t_mm[2])
        for port in launch_ports:
            px, py, pz = (float(v) for v in port["pivotMm"])
            mf = float(port.get("muzzleForwardMm", 0.0))
            base = float(port.get("baseYawDeg", 0.0))
            y_lo, y_hi = float(port["yawRangeDeg"][0]), float(port["yawRangeDeg"][1])
            el_lo = math.radians(float(port["elevationRangeDeg"][0]))
            v_min = max(1000.0, float(port.get("launchSpeedMps", 5.0)) * 1000.0)
            n_y = max(1, math.ceil((y_hi - y_lo) / 5.0))
            for k in range(n_y + 1):
                yaw = math.radians(base + y_lo + (y_hi - y_lo) * k / n_y)
                ct, st = math.cos(yaw), math.sin(yaw)
                cp, sp = math.cos(el_lo), math.sin(el_lo)
                mx, my = px + mf * ct, py + mf * st
                for s_idx in range(0, 61):
                    s = s_idx * 12.0
                    bx, by = mx + s * cp * ct, my + s * cp * st
                    dx = max(wx0 - bx, 0.0, bx - wx1)
                    dy = max(wy0 - by, 0.0, by - wy1)
                    if math.hypot(dx, dy) < ext_xy + margin:
                        t_s = s / v_min
                        z_c = pz + s * sp - 0.5 * 9806.65 * t_s * t_s
                        z_top = min(z_top, z_c - r_half - margin)
        t_mm[2] = _r(max(z_floor_top + 30.0, z_top))


def apply_cargo_scaffolding(
    design: dict,
    concept,
    piece_metrics,
    *,
    hopper_inner_box: list[float],
) -> dict:
    """Attach a design@1 cargo block, discrete packed payload solids, and full-load payload mass."""
    picked = _pick_piece(concept.si["storage"]["capacity"], piece_metrics)
    if picked is None:
        return design
    piece_key, capacity, metrics = picked
    shape_kind = SHAPE_MAP.get(str(metrics["shape"]).upper(), "box")
    narrow_mm = float(metrics["narrowMm"])
    dims = [float(v) for v in metrics["dimensionsMm"]]
    bay = [_r(v) for v in hopper_inner_box]
    cargo = {
        "group": "payload",
        "capacity": capacity,
        "pieceShape": shape_kind,
        "pieceNarrowMm": round(narrow_mm, 3),
        "pieceVolumeMm3": round(float(metrics["solidVolumeMm3"]), 3),
        "bays": [{
            "name": "main_hopper",
            "fromMm": bay[:3],
            "toMm": bay[3:],
        }],
        "packingFactor": 0.55,
        "passages": [{
            "name": f"{piece_key}_transit",
            "waypointsMm": _passage_waypoints(bay, dims, narrow_mm, concept.si["inputs"][0]["face"]),
        }],
    }
    launch_ports = _build_launch_ports(concept, piece_metrics)
    if launch_ports:
        cargo["launchPorts"] = launch_ports
        _step_lowered_hopper_walls(design, launch_ports, dims, narrow_mm, bay[2])
    if shape_kind == "ring":
        cargo["pieceDimensionsMm"] = {
            "diameterMm": round(dims[0], 3),
            "thicknessMm": round(dims[2], 3),
            **({"innerDiameterMm": round(float(metrics["innerDiameterMm"]), 3)} if metrics.get("innerDiameterMm") else {}),
        }
    elif shape_kind != "sphere":
        cargo["pieceDimensionsMm"] = [round(v, 3) for v in dims]

    m_kg = metrics.get("massKg")
    m_rng = metrics.get("massRangeKg")
    if m_kg is not None:
        if m_rng and abs(m_rng[1] - m_rng[0]) > 1e-6:
            cargo["pieceMassKg"] = {
                "value": round(float(m_kg), 6),
                "assumed": [round(float(m_rng[0]), 6), round(float(m_rng[1]), 6)],
            }
            if "payload" in design["groups"]:
                design["groups"]["payload"]["massKg"] = {
                    "value": round(capacity * float(m_kg), 4),
                    "assumed": [round(capacity * float(m_rng[0]), 4), round(capacity * float(m_rng[1]), 4)],
                }
        else:
            cargo["pieceMassKg"] = round(float(m_kg), 6)
            if "payload" in design["groups"]:
                design["groups"]["payload"]["massKg"] = round(capacity * float(m_kg), 4)
    if "payload" in design["groups"]:
        design["groups"]["payload"]["carriedBy"] = "storage"
    _place_packed_payload_solids(design, cargo, bay, dims, capacity)
    design["cargo"] = cargo
    return design
