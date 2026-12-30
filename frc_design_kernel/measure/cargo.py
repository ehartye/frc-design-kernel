"""Volumetric cargo capacity screening (concept) and 3D OCP cargo packing, clearance & payload checks."""

from __future__ import annotations

import math

from ..errors import DesignError
from ..source.concept import Concept, parse_concept
from ..source.sourced import span
from . import cargo_launch, cargo_probe, mass, scene as scenes
from .piece_geometry import PieceMetrics, lookup_piece_metrics, normalize_piece_token

DEFAULT_GROUND_CLEARANCE_M = 0.0508
ALLOWED_IGNORE_ROLES = frozenset({"mechanism"})
KEPLER_FRACTION = {
    "sphere": math.pi / (3.0 * math.sqrt(2.0)),
    "cylinder": math.pi / 4.0,
    "ring": math.pi / 4.0,
    "box": 1.0,
}


def _ranged(triple: tuple[float, float, float]) -> dict:
    nom, low, high = triple
    return {"value": round(float(nom), 6), "range": [round(float(min(low, high)), 6), round(float(max(low, high)), 6)]}


def _qty_value(entry) -> float:
    if hasattr(entry, "value"):
        return float(entry.value)
    if isinstance(entry, dict):
        if "value" in entry:
            return float(entry["value"])
        if "min" in entry and "max" in entry:
            return 0.5 * (float(entry["min"]) + float(entry["max"]))
    return float(entry)


def _coerce_metrics(item) -> PieceMetrics | None:
    if isinstance(item, PieceMetrics):
        return item
    if not isinstance(item, dict):
        return None
    vol_m3 = item.get("solidVolumeM3", item.get("solid_volume_m3"))
    narrow = item.get("narrowMm", item.get("narrow_mm"))
    kepler = item.get("theoreticalPackingFraction", item.get("theoretical_packing_fraction"))
    if vol_m3 is None or narrow is None or kepler is None:
        return None
    dims = tuple(float(v) for v in (item.get("dimensionsMm") or item.get("dimensions_mm") or (narrow, narrow, narrow)))
    return PieceMetrics(
        term=str(item.get("term", "piece")),
        shape=str(item.get("shape", "BALL")).upper(),
        narrow_mm=float(narrow),
        dimensions_mm=(dims[0], dims[1], dims[2]),
        solid_volume_m3=float(vol_m3),
        theoretical_packing_fraction=float(kepler),
        inner_diameter_mm=item.get("innerDiameterMm", item.get("inner_diameter_mm")),
        mass_kg=item.get("massKg", item.get("mass_kg")),
        mass_range_kg=tuple(item["massRangeKg"]) if item.get("massRangeKg") is not None else item.get("mass_range_kg"),
    )


def _resolve_concept_si(concept) -> dict:
    if isinstance(concept, Concept):
        return concept.si
    if isinstance(concept, dict) and concept.get("schema") == "frc-design-kernel/concept@1":
        return parse_concept(concept).si
    if isinstance(concept, dict) and "body" in concept and "storage" in concept:
        return concept
    raise DesignError("concept", "expected a Concept or concept@1 dict", "Load the concept with load_concept()")


def _concept_envelope_m3(body: dict) -> tuple[float, float, float]:
    length_m = _qty_value(body["frameLength"])
    width_m = _qty_value(body["frameWidth"])
    area_m2 = length_m * width_m
    profile = body.get("frameProfile")
    if isinstance(profile, dict) and profile.get("kind") == "rear-chamfer":
        fx, fy = profile.get("shortSideFractions", [0.1, 0.1])
        hx, hy = 0.5 * length_m, 0.5 * width_m
        cx = min(hx * 0.4, 2.0 * hx * float(fx))
        cy = min(hy * 0.4, 2.0 * hy * float(fy))
        area_m2 = max(0.0, area_m2 - cx * cy)
    gc_m = _qty_value(body["groundClearance"]) if "groundClearance" in body else DEFAULT_GROUND_CLEARANCE_M
    stowed_m = _qty_value(body["stowedHeight"])
    h_clear_m = max(0.0, stowed_m - gc_m)
    return area_m2, h_clear_m, area_m2 * h_clear_m


def concept_envelope_capacity_check(
    concept,
    piece_metrics,
    *,
    max_usable_fraction: float = 0.45,
    bulk_packing_fraction: float = 0.55,
) -> dict:
    """Screen claimed concept.storage.capacity against stowed frame envelope volume and piece narrow dimension."""
    si = _resolve_concept_si(concept)
    area_m2, h_clear_m, vol_m3 = _concept_envelope_m3(si["body"])
    h_clear_mm = h_clear_m * 1000.0
    single = _coerce_metrics(piece_metrics)

    checks = []
    for piece_key, cap_q in si["storage"]["capacity"].items():
        metrics = single
        if metrics is None and isinstance(piece_metrics, dict):
            found = lookup_piece_metrics(piece_metrics, piece_key)
            metrics = _coerce_metrics(found)
        if metrics is None:
            continue
        if single is not None and len(si["storage"]["capacity"]) > 1:
            if normalize_piece_token(metrics.term) != normalize_piece_token(piece_key):
                continue
        claimed = int(round(_qty_value(cap_q)))
        theo_max = math.floor(vol_m3 * metrics.theoretical_packing_fraction / metrics.solid_volume_m3)
        real_max = math.floor(vol_m3 * max_usable_fraction * bulk_packing_fraction / metrics.solid_volume_m3)
        reasons = []
        if h_clear_mm < metrics.narrow_mm:
            reasons.append(f"clear height {h_clear_mm:.1f} mm < piece narrow dimension {metrics.narrow_mm:.1f} mm")
        if claimed > theo_max:
            reasons.append(f"claimed capacity {claimed} > theoretical packing bound {theo_max}")
        if claimed > real_max:
            reasons.append(f"claimed capacity {claimed} > realistic usable envelope bound {real_max}")
        checks.append({
            "piece": piece_key,
            "claimed": claimed,
            "theoreticalMax": theo_max,
            "realisticMax": real_max,
            "envelopeVolumeM3": round(vol_m3, 6),
            "pieceVolumeM3": round(metrics.solid_volume_m3, 8),
            "narrowMm": round(metrics.narrow_mm, 3),
            "clearHeightMm": round(h_clear_mm, 3),
            "status": "fail" if reasons else "pass",
            "reason": "; ".join(reasons) if reasons else None,
        })

    return {
        "feasible": all(row["status"] == "pass" for row in checks),
        "envelopeAreaM2": round(area_m2, 6),
        "clearHeightM": round(h_clear_m, 6),
        "envelopeVolumeM3": round(vol_m3, 6),
        "maxUsableFraction": float(max_usable_fraction),
        "bulkPackingFraction": float(bulk_packing_fraction),
        "checks": checks,
    }


def _union_boxes(boxes: list[list[float]]) -> list[float]:
    if not boxes:
        return [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    return [
        min(b[0] for b in boxes), min(b[1] for b in boxes), min(b[2] for b in boxes),
        max(b[3] for b in boxes), max(b[4] for b in boxes), max(b[5] for b in boxes),
    ]


def _declared_bays(cargo: dict) -> list[tuple[str, list[float]]]:
    entries = list(cargo.get("bays") or [])
    if "bayBoxMm" in cargo:
        entries.append(cargo["bayBoxMm"])
    out = []
    for idx, bay in enumerate(entries):
        f, t = bay["fromMm"], bay["toMm"]
        box = [min(f[0], t[0]), min(f[1], t[1]), min(f[2], t[2]),
               max(f[0], t[0]), max(f[1], t[1]), max(f[2], t[2])]
        out.append((bay.get("name") or f"bay_{idx}", box))
    return out


def _clip_bays(bays: list[tuple[str, list[float]]], env: list[float]) -> tuple[list[dict], list[tuple[str, list[float]]], list[dict]]:
    rows, clipped_entries, violations = [], [], []
    for name, b in bays:
        exceeds = (
            b[0] < env[0] - 1.0 or b[1] < env[1] - 1.0 or b[2] < env[2] - 1.0
            or b[3] > env[3] + 1.0 or b[4] > env[4] + 1.0 or b[5] > env[5] + 1.0
        )
        c = [max(b[0], env[0]), max(b[1], env[1]), max(b[2], env[2]),
             min(b[3], env[3]), min(b[4], env[4]), min(b[5], env[5])]
        valid = c[3] > c[0] + 1e-3 and c[4] > c[1] + 1e-3 and c[5] > c[2] + 1e-3
        rows.append({
            "name": name,
            "declaredBoundsMm": [round(v, 3) for v in b],
            "clippedBoundsMm": [round(v, 3) for v in c] if valid else None,
            "exceedsEnvelope": exceeds,
        })
        if exceeds:
            violations.append({"bay": name, "declaredBoundsMm": rows[-1]["declaredBoundsMm"],
                               "stowedEnvelopeBoundsMm": [round(v, 3) for v in env]})
        if valid:
            clipped_entries.append((name, c))
    return rows, clipped_entries, violations


def _audit_ignored(assembly, passages: list[dict]) -> tuple[list[str], list[dict], dict[str, set[str]]]:
    groups = assembly.data["groups"]
    valid_all: set[str] = set()
    invalid: list[dict] = []
    per_passage: dict[str, set[str]] = {}
    for passage in passages:
        p_valid: set[str] = set()
        for s_name in passage.get("ignoreSolids", ()):
            role = groups[assembly.solids[s_name].group]["role"]
            if role in ALLOWED_IGNORE_ROLES:
                valid_all.add(s_name)
                p_valid.add(s_name)
            else:
                invalid.append({"passage": passage["name"], "solid": s_name, "role": role})
        per_passage[passage["name"]] = p_valid
    return sorted(valid_all), invalid, per_passage


def _payload_mass_summary(assembly, cargo: dict, absent) -> tuple[dict, dict, dict | None, dict, bool]:
    found = mass.weights(assembly, absent)
    groups = assembly.data["groups"]
    dry_groups = [g for g, entry in groups.items() if entry["role"] not in ("payload", "service", "fixture")]
    dry_triple = mass.add(*(found[g].total for g in dry_groups if g in found))
    pay_triple = found[cargo["group"]].total if cargo["group"] in found else (0.0, 0.0, 0.0)
    cap = int(cargo["capacity"])
    if "pieceMassKg" in cargo:
        pm = span(cargo["pieceMassKg"])
        exp_triple = (cap * pm[0], cap * pm[1], cap * pm[2])
        loaded_triple = mass.add(dry_triple, exp_triple)
        ok = pay_triple[0] >= 0.99 * exp_triple[1]
        exp_out = _ranged(exp_triple)
    else:
        exp_out = None
        loaded_triple = mass.add(dry_triple, pay_triple)
        ok = True
    return _ranged(dry_triple), _ranged(pay_triple), exp_out, _ranged(loaded_triple), ok


def _collect_cargo_failures(
    *, bay_env_ok: bool, bay_violations: list[dict], bay_containment_failures: list[str],
    clear_vol_m3: float, capacity: int, theo_max: int, packed_est: int, packed_grid: int,
    ignore_audit_ok: bool, invalid_ignored: list[dict], passage_rows: list[dict],
    bay_blockages: list[dict], payload_mass_ok: bool, pay_mass: dict, exp_mass: dict | None,
    launch_ok: bool = True, launch_failures: list[str] = (),
) -> list[str]:
    failures = []
    if not bay_env_ok:
        failures.append(f"declared bay exceeds stowed robot envelope ({len(bay_violations)} violation(s))")
    failures.extend(bay_containment_failures)
    if clear_vol_m3 <= 0.0:
        failures.append("clear cargo bay volume is 0 m^3")
    if capacity > theo_max:
        failures.append(f"capacity {capacity} exceeds theoretical max {theo_max}")
    if capacity > packed_est:
        failures.append(f"capacity {capacity} exceeds packed estimate {packed_est}")
    if packed_grid < capacity:
        failures.append(f"discrete packed count {packed_grid} < claimed capacity {capacity}")
    if not ignore_audit_ok:
        bad = ", ".join(
            f"{r['solid']} ({r['role']})" if "solid" in r else f"group {r['group']} ({r['role']})"
            for r in invalid_ignored
        )
        failures.append(f"non-mechanism solid(s) or group(s) in ignore list: {bad}")
    for r in passage_rows:
        if not r["ok"]:
            failures.append(f"passage '{r['name']}' min clearance {r['minClearanceMm']} mm < 0 (against {r['worstSolid']})")
    if not launch_ok:
        failures.extend(launch_failures)
    for b in bay_blockages:
        failures.append(b["reason"])
    if not payload_mass_ok:
        failures.append(f"modeled payload mass {pay_mass['value']:.3f} kg < 0.99 * expected low {exp_mass['range'][0]:.3f} kg")
    return failures


def _run_passage_and_bay_probes(assembly, cargo, obs_names, obs_shapes, obs_boxes, clipped_entries):
    ignored_solids, invalid_ignored, per_passage_ignored = _audit_ignored(assembly, cargo["passages"])
    if cargo.get("launchPorts"):
        launch_ok, min_launch_clr, launch_ports, launch_failures, extra_unauthorized = cargo_launch.measure_launch_ports(
            assembly, cargo, obs_names, obs_shapes, obs_boxes, allowed_ignore_roles=ALLOWED_IGNORE_ROLES,
        )
        invalid_ignored.extend(extra_unauthorized)
    else:
        launch_ok, min_launch_clr, launch_ports, launch_failures = True, None, [], []
    ignore_audit_ok = len(invalid_ignored) == 0
    passage_rows = [
        cargo_probe.probe_passage(
            passage, cargo,
            {n: obs_shapes[n] for n in obs_names if n not in per_passage_ignored[passage["name"]]},
            {n: obs_boxes[n] for n in obs_names if n not in per_passage_ignored[passage["name"]]},
        )
        for passage in cargo["passages"]
    ]
    min_passage_clr = min((r["minClearanceMm"] for r in passage_rows), default=None)
    ignored_set = set(ignored_solids)
    bay_blockages = cargo_probe.scan_bay_blockages(
        clipped_entries, float(cargo["pieceNarrowMm"]),
        {n: obs_shapes[n] for n in obs_names if n not in ignored_set},
        {n: obs_boxes[n] for n in obs_names if n not in ignored_set},
    )
    return (
        ignored_solids, invalid_ignored, ignore_audit_ok, passage_rows, min_passage_clr,
        bay_blockages, launch_ok, min_launch_clr, launch_ports, launch_failures,
    )


def measure_cargo(assembly, pose=None, absent=()) -> dict:
    """Measure clear cargo bay volume, packing bounds, swept passage clearances, bay blockages, and payload mass."""
    cargo = assembly.data.get("cargo")
    if cargo is None:
        raise DesignError("cargo", 'design has no "cargo" declaration', 'Add a "cargo" section to the design source')
    poses = assembly.data.get("poses", {})
    stowed_pose = pose if pose is not None else ("stowed" if "stowed" in poses else None)
    scene = scenes.for_pose(assembly, stowed_pose, absent)
    groups = assembly.data["groups"]
    obs_names = [
        n for n in scene.names
        if not assembly.solids[n].fixture and groups[assembly.solids[n].group]["role"] != "payload"
    ]
    obs_shapes = {n: scene.start[n] for n in obs_names}
    obs_boxes = {n: scene.boxes[n] for n in obs_names}
    env_bounds = _union_boxes(list(obs_boxes.values()))
    bay_rows, clipped_entries, bay_violations = _clip_bays(_declared_bays(cargo), env_bounds)
    clipped_boxes = [box for _, box in clipped_entries]
    clear_shape, clear_vol_mm3 = cargo_probe.clear_bays_shape(clipped_boxes, obs_shapes, obs_boxes)
    clear_vol_m3 = clear_vol_mm3 * 1e-9
    kepler = KEPLER_FRACTION[cargo["pieceShape"]]
    piece_vol_m3 = float(cargo["pieceVolumeMm3"]) * 1e-9
    packing_factor = float(cargo.get("packingFactor", 0.55))
    capacity = int(cargo["capacity"])
    theo_max = math.floor(clear_vol_m3 * kepler / piece_vol_m3)
    packed_est = math.floor(clear_vol_m3 * packing_factor / piece_vol_m3)
    packed_grid = cargo_probe.lattice_pack_count(clipped_boxes, clear_shape, obs_shapes, obs_boxes, cargo)
    bay_containment = cargo_probe.probe_bay_containment(
        clipped_entries, float(cargo["pieceNarrowMm"]), cargo["passages"], obs_shapes, obs_boxes,
    )
    bay_containment_ok = bool(bay_containment["ok"])
    bay_containment_failures = list(bay_containment["failures"])
    bay_env_ok = len(bay_violations) == 0
    capacity_ok = (
        clear_vol_m3 > 0.0 and capacity <= theo_max and capacity <= packed_est
        and packed_grid >= capacity and bay_env_ok and bay_containment_ok
    )
    (
        ignored_solids, invalid_ignored, ignore_audit_ok, passage_rows, min_passage_clr,
        bay_blockages, launch_ok, min_launch_clr, launch_ports, launch_failures,
    ) = _run_passage_and_bay_probes(assembly, cargo, obs_names, obs_shapes, obs_boxes, clipped_entries)
    bay_blocked = len(bay_blockages) > 0
    passages_ok = ignore_audit_ok and all(r["ok"] for r in passage_rows) and not bay_blocked
    dry_mass, pay_mass, exp_mass, loaded_mass, payload_mass_ok = _payload_mass_summary(assembly, cargo, absent)
    failures = _collect_cargo_failures(
        bay_env_ok=bay_env_ok, bay_violations=bay_violations, bay_containment_failures=bay_containment_failures,
        clear_vol_m3=clear_vol_m3, capacity=capacity, theo_max=theo_max, packed_est=packed_est,
        packed_grid=packed_grid, ignore_audit_ok=ignore_audit_ok, invalid_ignored=invalid_ignored,
        passage_rows=passage_rows, bay_blockages=bay_blockages, payload_mass_ok=payload_mass_ok,
        pay_mass=pay_mass, exp_mass=exp_mass, launch_ok=launch_ok, launch_failures=launch_failures,
    )
    return {
        "pose": stowed_pose, "group": cargo["group"], "capacity": capacity,
        "pieceShape": cargo["pieceShape"], "pieceNarrowMm": float(cargo["pieceNarrowMm"]),
        "pieceVolumeM3": round(piece_vol_m3, 8), "packingFactor": packing_factor,
        "theoreticalPackingFraction": kepler,
        "stowedEnvelopeBoundsMm": [round(v, 3) for v in env_bounds],
        "bays": bay_rows, "bayEnvelopeOk": bay_env_ok, "bayEnvelopeViolations": bay_violations,
        "bayContainmentOk": bay_containment_ok, "bayContainmentFailures": bay_containment_failures,
        "bayContainment": bay_containment["bays"], "clearVolumeM3": round(clear_vol_m3, 6),
        "theoreticalMaxCount": theo_max, "packedCapacityEstimate": packed_est,
        "packedGridCount": packed_grid, "capacityOk": capacity_ok,
        "ignoredSolids": ignored_solids, "invalidIgnoredSolids": invalid_ignored,
        "ignoreAuditOk": ignore_audit_ok, "passages": passage_rows,
        "minPassageClearanceMm": min_passage_clr, "passagesOk": passages_ok,
        "launchClearanceOk": launch_ok, "minLaunchClearanceMm": min_launch_clr,
        "launchPorts": launch_ports, "launchClearanceFailures": launch_failures,
        "bayBlocked": bay_blocked, "bayBlockages": bay_blockages,
        "dryInspectionMassKg": dry_mass, "modeledPayloadMassKg": pay_mass,
        "expectedFullLoadKg": exp_mass, "loadedOperatingMassKg": loaded_mass,
        "payloadMassOk": payload_mass_ok,
        "ok": capacity_ok and passages_ok and launch_ok and payload_mass_ok,
        "failures": failures,
    }
