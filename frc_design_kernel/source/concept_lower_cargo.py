"""Cargo scaffolding helper for concept_lower: builds design@1 cargo block and payload mass from piece metrics."""

from __future__ import annotations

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


def _passage_waypoints(hx: float, hy: float, cx: float, cy: float, rail_top: float, stowed_h: float,
                       core_hx: float, core_hy: float, dims: list[float], narrow_mm: float, face: str) -> list[list[float]]:
    half_n = 0.5 * narrow_mm
    half_wide = 0.5 * max(float(v) for v in dims)
    z_mid = _r(min(stowed_h - half_n - 2.0, rail_top + half_n + 22.0))
    z_mid = max(_r(rail_top + half_n + 2.0), z_mid)
    y_lane = _r(min(hy - cy - half_wide - 8.0, core_hy + half_wide + 10.0))
    if face in ("left", "right"):
        x_lane = _r(min(hx - cx - half_wide - 8.0, core_hx + half_wide + 10.0))
        y_lo = -hy + (68.0 if face == "right" else cy + 15.0) + half_wide + 4.0
        y_hi = hy - (68.0 if face == "left" else 15.0) - half_wide - 4.0
        if y_hi <= y_lo:
            y_lo, y_hi = -10.0, 10.0
        return [[x_lane, _r(y_lo), z_mid], [x_lane, _r(y_hi), z_mid]]
    x_lo = -hx + (68.0 if face == "back" else cx + 15.0) + half_wide + 4.0
    x_hi = hx - (68.0 if face == "front" else 15.0) - half_wide - 4.0
    if x_hi <= x_lo:
        x_lo, x_hi = -10.0, 10.0
    return [[_r(x_lo), y_lane, z_mid], [_r(x_hi), y_lane, z_mid]]


def apply_cargo_scaffolding(
    design: dict,
    concept,
    piece_metrics,
    *,
    hx: float,
    hy: float,
    cx: float,
    cy: float,
    rail_top: float,
    stowed_h: float,
    core_hx: float,
    core_hy: float,
) -> dict:
    """Attach a design@1 cargo block (and update payload group mass when piece mass is known)."""
    picked = _pick_piece(concept.si["storage"]["capacity"], piece_metrics)
    if picked is None:
        return design
    piece_key, capacity, metrics = picked
    shape_kind = SHAPE_MAP.get(str(metrics["shape"]).upper(), "box")
    narrow_mm = float(metrics["narrowMm"])
    dims = metrics["dimensionsMm"]
    cargo = {
        "group": "payload",
        "capacity": capacity,
        "pieceShape": shape_kind,
        "pieceNarrowMm": round(narrow_mm, 3),
        "pieceVolumeMm3": round(float(metrics["solidVolumeMm3"]), 3),
        "bays": [{
            "name": "main_hopper",
            "fromMm": [_r(-hx + cx + 15.0), _r(-hy + cy + 15.0), _r(rail_top)],
            "toMm": [_r(hx - 15.0), _r(hy - 15.0), _r(stowed_h)],
        }],
        "packingFactor": 0.55,
        "passages": [{
            "name": f"{piece_key}_transit",
            "waypointsMm": _passage_waypoints(
                hx, hy, cx, cy, rail_top, stowed_h, core_hx, core_hy, dims, narrow_mm, concept.si["inputs"][0]["face"],
            ),
        }],
    }
    if shape_kind == "ring":
        cargo["pieceDimensionsMm"] = {
            "diameterMm": round(dims[0], 3),
            "thicknessMm": round(dims[2], 3),
            **({"innerDiameterMm": round(float(metrics["innerDiameterMm"]), 3)} if metrics.get("innerDiameterMm") else {}),
        }
    elif shape_kind != "sphere":
        cargo["pieceDimensionsMm"] = [round(float(v), 3) for v in dims]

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
    design["cargo"] = cargo
    return design
