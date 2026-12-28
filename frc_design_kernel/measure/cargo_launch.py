"""Projectile launch-cone self-clearance sweep for design@1 cargo launchPorts.

All OCP imports live inside functions so importing this module stays pure standard library.
"""

from __future__ import annotations

import math

from ..errors import DesignError
from ..source.sourced import span

GRAVITY_MM_S2 = 9806.65
DEFAULT_ALLOWED_IGNORE_ROLES = frozenset({"mechanism"})
MAX_ANGLE_STEP_DEG = 5.0
MAX_RAY_STEP_MM = 15.0


def _sample_degrees(lo: float, hi: float, *, max_step: float = MAX_ANGLE_STEP_DEG,
                    include_zero: bool = False) -> list[float]:
    if hi < lo:
        lo, hi = hi, lo
    span_deg = hi - lo
    if span_deg <= 1e-9:
        return [float(lo)]
    n_steps = max(1, math.ceil(span_deg / max_step))
    vals = [lo + span_deg * k / n_steps for k in range(n_steps + 1)]
    if include_zero and lo < 0.0 < hi and all(abs(v) > 1e-6 for v in vals):
        vals.append(0.0)
        vals.sort()
    return [float(v) for v in vals]


def _extract_min_speed_mps(port: dict) -> float | None:
    raw = port.get("launchSpeedMps")
    if raw is None:
        return None
    v_min = min(float(raw[0]), float(raw[1])) if isinstance(raw, (list, tuple)) else min(span(raw)[1:])
    if v_min <= 0.0:
        raise DesignError(f'cargo.launchPorts "{port["name"]}".launchSpeedMps',
                          "must be greater than 0", "Give a positive speed in m/s")
    return v_min


def _audit_port_ignores(
    assembly, port: dict, obs_names: list[str], allowed_roles: frozenset[str],
) -> tuple[set[str], list[dict]]:
    groups, pname = assembly.data["groups"], port["name"]
    ignored: set[str] = set()
    unauthorized: list[dict] = []
    for g_name in port.get("ignoreGroups", ()):
        if g_name not in groups:
            unauthorized.append({"launchPort": pname, "group": g_name, "role": "unknown"})
        elif (role := groups[g_name]["role"]) not in allowed_roles:
            unauthorized.append({"launchPort": pname, "group": g_name, "role": role})
        else:
            ignored.update(n for n in obs_names if assembly.solids[n].group == g_name)
    for s_name in port.get("ignoreSolids", ()):
        if s_name not in assembly.solids:
            unauthorized.append({"launchPort": pname, "solid": s_name, "role": "unknown"})
        elif (role := groups[assembly.solids[s_name].group]["role"]) not in allowed_roles:
            unauthorized.append({"launchPort": pname, "solid": s_name, "role": role})
        else:
            ignored.add(s_name)
    return ignored, unauthorized


def _union_bounds(boxes: list[list[float]]) -> list[float]:
    return [min(b[i] for b in boxes) for i in range(3)] + [max(b[i] for b in boxes) for i in range(3, 6)]


def _probe_sphere_at(
    pt: tuple[float, float, float], radius: float,
    obs_shapes: dict, obs_boxes: dict, cutoff_dist: float,
) -> tuple[float, str | None]:
    from ..kernel.between import distance, vertex
    from .pairs import box_gap

    p_box = [pt[0], pt[1], pt[2], pt[0], pt[1], pt[2]]
    best_dist, worst_solid, vtx = cutoff_dist, None, None
    for name, obs in obs_shapes.items():
        if box_gap(p_box, obs_boxes[name]) >= best_dist:
            continue
        if vtx is None:
            vtx = vertex(pt)
        d = distance(vtx, obs)
        if d < best_dist:
            best_dist, worst_solid = d, name
    return (math.inf, None) if worst_solid is None else (best_dist - radius, worst_solid)


def _solid_clearance_with_cutoff(
    local_piece, local_box: list[float], pt: tuple[float, float, float],
    half_narrow: float, obs_shapes: dict, obs_boxes: dict, min_clr: float,
) -> tuple[float, str | None]:
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Pnt, gp_Trsf
    from ..kernel.between import distance, gap_and_overlap
    from ..kernel.transform import moved
    from ..motion import matrix as mx
    from .pairs import box_gap

    o_box = [pt[0] + local_box[0], pt[1] + local_box[1], pt[2] + local_box[2],
             pt[0] + local_box[3], pt[1] + local_box[4], pt[2] + local_box[5]]
    finite_cut = math.isfinite(min_clr)
    near_names = [n for n in obs_shapes if not finite_cut or box_gap(o_box, obs_boxes[n]) < max(min_clr, 1e-3)]
    if not near_names:
        return math.inf, None

    placed = moved(local_piece, mx.translation(pt))
    best_gap, worst_solid, overlapping = math.inf, None, []
    for name in near_names:
        if best_gap < math.inf and box_gap(o_box, obs_boxes[name]) > max(best_gap, 1e-3):
            continue
        gap, overlap = gap_and_overlap(placed, obs_shapes[name])
        if overlap > 1e-4:
            overlapping.append((name, obs_shapes[name]))
        elif gap < best_gap:
            best_gap, worst_solid = gap, name
    if not overlapping:
        return best_gap, worst_solid

    worst_neg, worst_name, center_pt = 0.0, overlapping[0][0], gp_Pnt(*pt)
    for name, obs in overlapping:
        lo, hi = 0.0, 1.0
        for _ in range(6):
            mid = 0.5 * (lo + hi)
            tr = gp_Trsf()
            tr.SetScale(center_pt, max(mid, 1e-3))
            if distance(BRepBuilderAPI_Transform(placed, tr, True).Shape(), obs) > 1e-4:
                lo = mid
            else:
                hi = mid
        pen = -(1.0 - lo) * half_narrow
        if pen < worst_neg or worst_neg == 0.0:
            worst_neg, worst_name = min(pen, -1e-3), name
    return worst_neg, worst_name


def _non_sphere_clearance_at(
    pt: tuple[float, float, float], orients: list[tuple[object, list[float]]],
    half_narrow: float, obs_shapes: dict, obs_boxes: dict, min_clr: float,
) -> tuple[float, str | None]:
    from .pairs import box_gap

    obs_box_list = list(obs_boxes.values())
    scored = sorted(
        ((min((box_gap([pt[0] + b[0], pt[1] + b[1], pt[2] + b[2],
                        pt[0] + b[3], pt[1] + b[4], pt[2] + b[5]], ob) for ob in obs_box_list), default=math.inf),
          orient, b) for orient, b in orients),
        key=lambda item: item[0], reverse=True,
    )
    finite_cut = math.isfinite(min_clr)
    cut = max(min_clr, 1e-3) if finite_cut else math.inf
    if finite_cut and scored and scored[0][0] >= cut:
        return math.inf, None
    best_clr, best_solid = -math.inf, None
    for min_bg, orient, local_box in scored:
        if finite_cut and min_bg >= cut:
            return math.inf, None
        clr, s_name = _solid_clearance_with_cutoff(orient, local_box, pt, half_narrow, obs_shapes, obs_boxes, min_clr)
        if finite_cut and clr >= min_clr:
            return math.inf, None
        if clr > best_clr:
            best_clr, best_solid = clr, s_name
    return (math.inf, None) if best_solid is None else (best_clr, best_solid)


def _ray_points(
    mx: float, my: float, mz: float, ct: float, st: float, cp: float, sp: float,
    v_mm_s: float | None, step_mm: float, max_s: float, bbox: list[float], exit_margin: float,
) -> list[tuple[float, float, float]]:
    ox0, oy0, oz0, ox1, oy1, oz1 = bbox
    pts: list[tuple[float, float, float]] = []
    n_steps = max(1, math.ceil(max_s / max(step_mm, 1e-3)))
    for k in range(n_steps + 1):
        s = max_s * k / n_steps
        x, y = mx + s * cp * ct, my + s * cp * st
        if v_mm_s is not None:
            t = s / v_mm_s
            z, vz = mz + s * sp - 0.5 * GRAVITY_MM_S2 * t * t, sp - GRAVITY_MM_S2 * t / v_mm_s
        else:
            z, vz = mz + s * sp, sp
        pts.append((x, y, z))
        if s > 0.0:
            exited_xy = (
                (x < ox0 - exit_margin and cp * ct < -1e-6) or (x > ox1 + exit_margin and cp * ct > 1e-6)
                or (y < oy0 - exit_margin and cp * st < -1e-6) or (y > oy1 + exit_margin and cp * st > 1e-6)
            )
            exited_z = (z < oz0 - exit_margin and vz <= 0.0) or (v_mm_s is None and z > oz1 + exit_margin and sp > 1e-6)
            if exited_xy or exited_z:
                break
    return pts


def _probe_single_port(port: dict, cargo: dict, obs_shapes: dict, obs_boxes: dict) -> dict:
    from ..kernel import props
    from .cargo_probe import _orientations_for_segment, resolve_piece_dimensions

    pname, min_limit = port["name"], float(port.get("minClearanceMm", 0.0))
    if not obs_shapes:
        return {"name": pname, "ok": True, "minClearanceMm": None, "worstSolid": None,
                "worstYawDeg": None, "worstElevationDeg": None, "worstPointMm": None,
                "minClearanceLimitMm": round(min_limit, 2), "raysChecked": 0, "samplesChecked": 0}
    px, py, pz = (float(v) for v in port["pivotMm"])
    muzzle_fwd, base_yaw = float(port.get("muzzleForwardMm", 0.0)), float(port.get("baseYawDeg", 0.0))
    yaws = _sample_degrees(float(port["yawRangeDeg"][0]), float(port["yawRangeDeg"][1]), include_zero=True)
    elevs = _sample_degrees(float(port["elevationRangeDeg"][0]), float(port["elevationRangeDeg"][1]))
    v_min_mps = _extract_min_speed_mps(port)
    v_mm_s = (v_min_mps * 1000.0) if v_min_mps is not None else None
    narrow, kind = float(cargo["pieceNarrowMm"]), cargo["pieceShape"]
    half_narrow = 0.5 * narrow
    dx, dy, dz, _ = resolve_piece_dimensions(cargo)
    piece_extent = max(dx, dy, dz, narrow)
    step_mm = min(MAX_RAY_STEP_MM, max(1.0, 0.2 * narrow))
    bbox = _union_bounds(list(obs_boxes.values()))
    diag = math.sqrt((bbox[3] - bbox[0]) ** 2 + (bbox[4] - bbox[1]) ** 2 + (bbox[5] - bbox[2]) ** 2)
    max_s, exit_margin = max(1200.0, diag + 2.0 * piece_extent), 0.5 * piece_extent + 20.0
    min_clr, worst_solid, rays, samples = math.inf, None, 0, 0
    worst_yaw, worst_elev, worst_pt = yaws[0], elevs[0], (px, py, pz)
    for yaw_deg in yaws:
        theta = math.radians(base_yaw + yaw_deg)
        ct, st = math.cos(theta), math.sin(theta)
        mx, my, mz = px + muzzle_fwd * ct, py + muzzle_fwd * st, pz
        for elev_deg in elevs:
            phi = math.radians(elev_deg)
            cp, sp = math.cos(phi), math.sin(phi)
            rays += 1
            pts = _ray_points(mx, my, mz, ct, st, cp, sp, v_mm_s, step_mm, max_s, bbox, exit_margin)
            orients = None if kind == "sphere" else [
                (o, props.bounds(o)) for o in _orientations_for_segment(cargo, (cp * ct, cp * st, sp))
            ]
            for pt in pts:
                samples += 1
                if kind == "sphere":
                    cutoff = (min_clr + half_narrow) if math.isfinite(min_clr) else math.inf
                    clr, s_name = _probe_sphere_at(pt, half_narrow, obs_shapes, obs_boxes, cutoff)
                else:
                    clr, s_name = _non_sphere_clearance_at(pt, orients, half_narrow, obs_shapes, obs_boxes, min_clr)
                if s_name is not None and clr < min_clr:
                    min_clr, worst_solid, worst_yaw, worst_elev, worst_pt = clr, s_name, yaw_deg, elev_deg, pt
    ok = bool(min_clr >= min_limit - 1e-6) if math.isfinite(min_clr) else True
    return {
        "name": pname, "ok": ok,
        "minClearanceMm": round(float(min_clr), 2) if math.isfinite(min_clr) else None,
        "worstSolid": worst_solid, "worstYawDeg": round(float(worst_yaw), 2),
        "worstElevationDeg": round(float(worst_elev), 2),
        "worstPointMm": [round(float(v), 2) for v in worst_pt],
        "minClearanceLimitMm": round(min_limit, 2), "raysChecked": rays, "samplesChecked": samples,
    }


def measure_launch_ports(
    assembly, cargo: dict, obs_names: list[str], obs_shapes: dict, obs_boxes: dict,
    *, allowed_ignore_roles: frozenset[str] = DEFAULT_ALLOWED_IGNORE_ROLES,
) -> tuple[bool, float | None, list[dict], list[str], list[dict]]:
    """Audit ignore lists and sweep every cargo.launchPorts entry against non-payload robot obstacles."""
    ports = list(cargo.get("launchPorts") or ())
    if not ports:
        return True, None, [], [], []
    reports, failures, extra_unauthorized, global_min = [], [], [], None
    for port in ports:
        ignored, unauthorized = _audit_port_ignores(assembly, port, obs_names, allowed_ignore_roles)
        extra_unauthorized.extend(unauthorized)
        p_shapes = {n: obs_shapes[n] for n in obs_names if n not in ignored}
        p_boxes = {n: obs_boxes[n] for n in obs_names if n not in ignored}
        report = _probe_single_port(port, cargo, p_shapes, p_boxes)
        reports.append(report)
        clr = report["minClearanceMm"]
        if clr is not None and (global_min is None or clr < global_min):
            global_min = clr
        if not report["ok"]:
            failures.append(
                f"launch port '{report['name']}' min clearance {report['minClearanceMm']:.2f} mm "
                f"< {report['minClearanceLimitMm']:.2f} mm (against {report['worstSolid']} at "
                f"yaw={report['worstYawDeg']} deg, elev={report['worstElevationDeg']} deg)"
            )
    return (
        all(r["ok"] for r in reports),
        round(float(global_min), 2) if global_min is not None else None,
        reports, failures, extra_unauthorized,
    )
