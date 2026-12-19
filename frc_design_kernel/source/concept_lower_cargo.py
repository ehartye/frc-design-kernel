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
    from ..measure.cargo_probe import pack_bay_centers

    ix0, iy0, iz0, ix1, iy1, iz1 = bay
    inset_bay = [ix0 + 1.5, iy0 + 1.5, iz0, ix1 - 1.5, iy1 - 1.5, iz1]
    centers = pack_bay_centers([inset_bay], None, {}, {}, cargo)
    if len(centers) < capacity:
        full_centers = pack_bay_centers([bay], None, {}, {}, cargo)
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
    from ..trials.concept_hopper import DEFAULT_PIECE_RADIUS_M, compute_concept_hopper_bounds
    from ..trials.concept_spec import concept_to_robot_spec

    picked = _pick_piece(concept.si["storage"]["capacity"], piece_metrics) if piece_metrics is not None else None
    piece_r_m = (0.5 * float(picked[2]["narrowMm"]) / 1000.0) if picked is not None else DEFAULT_PIECE_RADIUS_M
    bounds = compute_concept_hopper_bounds(concept_to_robot_spec(concept), piece_radius_m=piece_r_m)
    wt = bounds["wallTopsM"]
    min_top = _r(z_floor_top + 30.0)
    return {
        "front": _r(max(min_top, min(default_top, float(wt["pos_x"]) * 1000.0))),
        "back": _r(max(min_top, min(default_top, float(wt["neg_x"]) * 1000.0))),
        "left": _r(max(min_top, min(default_top, float(wt["pos_y"]) * 1000.0))),
        "right": _r(max(min_top, min(default_top, float(wt["neg_y"]) * 1000.0))),
    }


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
