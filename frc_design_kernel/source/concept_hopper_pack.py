"""Pure-stdlib HCP/staggered and mixed-radii slot packing helpers for conceptual hoppers.

Extracted from ``concept_hopper.py`` to keep both modules concise and acyclic.
"""

from __future__ import annotations

from math import cos, floor, sin, sqrt

from .concept_geometry_spec import face_angle
from .concept_packaging import point_inside_frame_outline

DEFAULT_PIECE_RADIUS_M = 0.075


def _sampled_yaw_offsets_rad(spec: object, step_deg: float = 5.0) -> list[float]:
    from math import degrees, radians

    out = spec.output
    if out.has_turret:
        lo_d, hi_d = degrees(out.turret_min_rad), degrees(out.turret_max_rad)
        if hi_d < lo_d:
            lo_d, hi_d = hi_d, lo_d
        span = hi_d - lo_d
        if span <= 1e-6:
            return [radians(lo_d)]
        n_steps = max(1, int(floor(span / max(0.5, step_deg))))
        degs = [lo_d + span * k / n_steps for k in range(n_steps + 1)]
        if lo_d < 0.0 < hi_d and all(abs(d) > 1e-6 for d in degs):
            degs.append(0.0)
            degs.sort()
        return [radians(d) for d in degs]
    if out.kind == "ranged":
        tol_d = degrees(max(abs(float(out.aim_tol_rad)), 0.14))
        n_steps = max(2, int(floor((2.0 * tol_d) / max(0.5, step_deg))))
        degs = [-tol_d + (2.0 * tol_d) * k / n_steps for k in range(n_steps + 1)]
        if all(abs(d) > 1e-6 for d in degs):
            degs.append(0.0)
            degs.sort()
        return [radians(d) for d in degs]
    return []


def _sphere_clears_box(
    pt: tuple[float, float, float], radius: float, box: dict | None, half_height: float | None = None,
) -> bool:
    if box is None:
        return True
    if "fromM" in box:
        b0, b1 = box["fromM"], box["toM"]
    else:
        c, h = box["centerM"], box["halfSizeM"]
        b0 = [c[0] - h[0], c[1] - h[1], c[2] - h[2]]
        b1 = [c[0] + h[0], c[1] + h[1], c[2] + h[2]]
    dx = max(b0[0] - pt[0], 0.0, pt[0] - b1[0])
    dy = max(b0[1] - pt[1], 0.0, pt[1] - b1[1])
    dz = max(b0[2] - pt[2], 0.0, pt[2] - b1[2])
    if half_height is not None and half_height < radius - 1e-6:
        return (dx * dx + dy * dy) >= (radius * radius - 1e-9) or dz >= (half_height - 1e-9)
    return (dx * dx + dy * dy + dz * dz) >= (radius * radius - 1e-9)


def _sphere_clears_turret_sweep(
    pt: tuple[float, float, float],
    radius: float,
    spec: object,
    mount: dict | None,
    half_height: float | None = None,
) -> bool:
    if mount is None:
        return True
    px, py, pz = mount["pivotM"]
    bhx, bhy, bhz = mount["bodyHalfSizeM"]
    kz0 = pz - bhz - 0.005
    hz = radius if half_height is None else max(0.01, float(half_height))
    is_flat = hz < radius - 1e-6
    if pt[2] + hz <= kz0 + 1e-9:
        return True
    ox, oy, _ = mount["bodyOffsetM"]
    base_ang = face_angle(spec.output.face)
    yaws = _sampled_yaw_offsets_rad(spec, step_deg=10.0) if spec.output.has_turret else [0.0]
    for rel in yaws:
        ang = base_ang + rel
        c, s = cos(ang), sin(ang)
        dx_w, dy_w = pt[0] - px, pt[1] - py
        lx = c * dx_w + s * dy_w - ox
        ly = -s * dx_w + c * dy_w - oy
        dx = max(-bhx - lx, 0.0, lx - bhx)
        dy = max(-bhy - ly, 0.0, ly - bhy)
        dz = max(kz0 - pt[2], 0.0)
        if is_flat:
            if dx * dx + dy * dy < radius * radius - 1e-9 and dz < hz - 1e-9:
                return False
        elif dx * dx + dy * dy + dz * dz < radius * radius - 1e-9:
            return False
    return True


def _pack_lattice_slots(
    x_min: float, x_max: float, y_min: float, y_max: float, z_min: float, z_max: float,
    radius: float, d: float, spec: object, mount: dict | None,
    mast: dict | None, capacity: int, *, hcp: bool, half_height: float | None = None,
    keepouts: list[dict] | tuple[dict, ...] = (), xy_filter=None,
    seed_slots: list[tuple[float, float, float]] | None = None,
) -> list[tuple[float, float, float]]:
    if x_max < x_min - 1e-9 or y_max < y_min - 1e-9 or z_max < z_min - 1e-9:
        return list(seed_slots) if seed_slots else []
    hz = radius if half_height is None else max(0.01, float(half_height))
    is_flat = hz < radius - 1e-6
    dy_step = d * sqrt(3.0) * 0.5 if hcp else d
    dz_step = (2.0 * hz + 0.002) if is_flat else (d * sqrt(2.0 / 3.0) if hcp else d)
    d2_min = (d - 1e-5) ** 2
    dz_min = 2.0 * hz + 0.001
    n_cols0 = max(1, int(floor((x_max - x_min) / d)) + 1)
    x_origin = x_min + 0.5 * max(0.0, (x_max - x_min) - (n_cols0 - 1) * d)
    n_rows0 = max(1, int(floor((y_max - y_min) / dy_step)) + 1)
    y_origin = y_min + 0.5 * max(0.0, (y_max - y_min) - (n_rows0 - 1) * dy_step)
    n_layers = max(1, int(floor((z_max - z_min) / dz_step)) + 1)
    slots: list[tuple[float, float, float]] = list(seed_slots) if seed_slots else []
    if len(slots) >= capacity:
        return slots[:capacity]
    for layer in range(n_layers):
        z = z_min + layer * dz_step
        if z > z_max + 1e-9:
            break
        ly_off = (d / (2.0 * sqrt(3.0))) if (hcp and not is_flat and layer % 2 == 1) else 0.0
        lx_off = (0.5 * d) if (hcp and not is_flat and layer % 2 == 1) else 0.0
        for row in range(-1, n_rows0 + 2):
            y = y_origin + row * dy_step + ly_off
            if y < y_min - 1e-9 or y > y_max + 1e-9:
                continue
            rx_off = (0.5 * d) if (hcp and (row % 2 != 0)) else 0.0
            x_shift = (lx_off + rx_off) % d
            for col in range(-1, n_cols0 + 2):
                x = x_origin + col * d + x_shift
                if x < x_min - 1e-9 or x > x_max + 1e-9:
                    continue
                if xy_filter is not None and not xy_filter(x, y):
                    continue
                pt = (round(x, 6), round(y, 6), round(z, 6))
                if not _sphere_clears_turret_sweep(pt, radius, spec, mount, half_height=hz):
                    continue
                if not _sphere_clears_box(pt, radius, mast, half_height=hz):
                    continue
                if keepouts and not all(_sphere_clears_box(pt, radius, ko, half_height=hz) for ko in keepouts):
                    continue
                if is_flat:
                    if any((pt[0] - sx) ** 2 + (pt[1] - sy) ** 2 < d2_min and abs(pt[2] - sz) < dz_min for sx, sy, sz in slots):
                        continue
                elif any((pt[0] - sx) ** 2 + (pt[1] - sy) ** 2 + (pt[2] - sz) ** 2 < d2_min for sx, sy, sz in slots):
                    continue
                slots.append(pt)
                if len(slots) >= capacity:
                    return slots
    return slots


def _pack_hcp_slots(
    x_min: float, x_max: float, y_min: float, y_max: float, z_min: float, z_max: float,
    radius: float, d: float, spec: object, mount: dict | None,
    mast: dict | None, capacity: int, *, half_height: float | None = None,
    keepouts: list[dict] | tuple[dict, ...] = (), xy_filter=None,
    seed_slots: list[tuple[float, float, float]] | None = None,
) -> list[tuple[float, float, float]]:
    hcp_slots = _pack_lattice_slots(
        x_min, x_max, y_min, y_max, z_min, z_max, radius, d, spec, mount, mast, capacity,
        hcp=True, half_height=half_height, keepouts=keepouts, xy_filter=xy_filter, seed_slots=seed_slots,
    )
    if len(hcp_slots) >= capacity:
        return hcp_slots
    cubic_slots = _pack_lattice_slots(
        x_min, x_max, y_min, y_max, z_min, z_max, radius, d, spec, mount, mast, capacity,
        hcp=False, half_height=half_height, keepouts=keepouts, xy_filter=xy_filter, seed_slots=seed_slots,
    )
    return cubic_slots if len(cubic_slots) > len(hcp_slots) else hcp_slots


def _grid_axis(lo: float, hi: float, step: float) -> list[float]:
    if hi < lo - 1e-9:
        return []
    span = max(0.0, hi - lo)
    if span <= 1e-6:
        return [round(0.5 * (lo + hi), 6)]
    n = max(1, int(floor(span / max(0.015, step))))
    return [round(lo + span * k / n, 6) for k in range(n + 1)]


def _pack_mixed_radii_slots(
    x0: float, x1: float, y0: float, y1: float, z0: float, z1: float,
    radii: list[float], spec: object, mount: dict | None, mast: dict | None,
    *, ceiling_m: float | None = None,
) -> list[tuple[float, float, float]]:
    top_m = float(spec.stowed_height_m) if ceiling_m is None else float(ceiling_m)
    placed: list[tuple[tuple[float, float, float], float]] = []
    for r in radii:
        x_lo, x_hi = x0 + r, x1 - r
        y_lo, y_hi = y0 + r, y1 - r
        z_lo = z0 + r
        z_hi = min(z1 - r, top_m - r - 0.004)
        step = min(0.04, max(0.015, 0.5 * r))
        xs = _grid_axis(x_lo, x_hi, step)
        ys = _grid_axis(y_lo, y_hi, step)
        zs = _grid_axis(z_lo, z_hi, step)
        found_pt: tuple[float, float, float] | None = None
        for z in zs:
            for x in xs:
                for y in ys:
                    pt = (x, y, z)
                    if not _sphere_clears_turret_sweep(pt, r, spec, mount):
                        continue
                    if not _sphere_clears_box(pt, r, mast):
                        continue
                    ok = True
                    for (sx, sy, sz), sr in placed:
                        need = r + sr + 0.002 - 1e-6
                        if (x - sx) ** 2 + (y - sy) ** 2 + (z - sz) ** 2 < need * need:
                            ok = False
                            break
                    if ok:
                        found_pt = pt
                        break
                if found_pt is not None:
                    break
            if found_pt is not None:
                break
        if found_pt is None:
            break
        placed.append((found_pt, r))
    return [pt for pt, _ in placed]


def pack_slots_in_bounds(
    spec: object,
    bounds: dict,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    *,
    piece_radii_m: list[float] | tuple[float, ...] | None = None,
    piece_half_height_m: float | None = None,
    ceiling_m: float | None = None,
) -> list[tuple[float, float, float]]:
    """Pack non-overlapping HCP/staggered piece centers inside the given hopper bounds dict."""
    capacity = max(0, int(spec.capacity))
    if capacity == 0:
        return []
    x0, y0, z0 = bounds["fromM"]
    x1, y1, z1 = bounds["toM"]
    top_m = float(bounds.get("effectiveTopM", spec.stowed_height_m)) if ceiling_m is None else float(ceiling_m)
    if piece_radii_m is not None:
        radii = sorted((max(0.01, float(v)) for v in piece_radii_m), reverse=True)[:capacity]
        if not radii:
            return []
        if len({round(v, 6) for v in radii}) > 1:
            return _pack_mixed_radii_slots(
                x0, x1, y0, y1, z0, z1, radii, spec, bounds["turretMountM"], bounds["climberMastM"], ceiling_m=top_m,
            )
        r = radii[0]
        capacity = len(radii)
    else:
        r = max(0.01, float(piece_radius_m))
    hz = r if piece_half_height_m is None else max(0.01, float(piece_half_height_m))
    d = 2.0 * r + 0.002
    x_min, x_max = x0 + r, x1 - r
    y_min, y_max = y0 + r, y1 - r
    z_min = z0 + hz
    z_max = min(z1 - hz, top_m - hz - 0.004)
    keepouts = bounds.get("cornerKeepOuts") or ()
    upper = bounds.get("upperTrayBounds")
    if not upper:
        return _pack_hcp_slots(
            x_min, x_max, y_min, y_max, z_min, z_max, r, d,
            spec, bounds["turretMountM"], bounds["climberMastM"], capacity,
            half_height=hz, keepouts=keepouts,
        )
    split_z = float(upper["splitZM"])
    low_slots = _pack_hcp_slots(
        x_min, x_max, y_min, y_max, z_min, min(z_max, split_z - hz - 0.002), r, d,
        spec, bounds["turretMountM"], bounds["climberMastM"], capacity,
        half_height=hz, keepouts=keepouts,
    )
    if len(low_slots) >= capacity:
        return low_slots
    ux0, uy0, _ = upper["fromM"]
    ux1, uy1, uz1 = upper["toM"]
    out_hx, out_hy = upper.get("outerHalfM", [0.5 * float(spec.frame_x_m), 0.5 * float(spec.frame_y_m)])
    prof = upper.get("frameProfile")
    xy_ok = (lambda px, py: point_inside_frame_outline(px, py, float(out_hx), float(out_hy), prof, radius=r)) if prof else None
    return _pack_hcp_slots(
        ux0 + r, ux1 - r, uy0 + r, uy1 - r, max(z_min, split_z + hz + 0.002), min(z_max, uz1 - hz),
        r, d, spec, bounds["turretMountM"], bounds["climberMastM"], capacity,
        half_height=hz, keepouts=keepouts, xy_filter=xy_ok, seed_slots=low_slots,
    )
