"""Pure-stdlib 3D bounding-bay piece dimensions and non-overlapping lattice/HCP packing.

No CAD kernel import; callers with 3D obstacle/cavity solids pass optional point-clearance callbacks.
"""

from __future__ import annotations

from collections.abc import Callable
import math


def resolve_piece_dimensions(cargo: dict) -> tuple[float, float, float, float]:
    """Return (dx, dy, dz, inner_diameter_mm) in mm for pieceShape from pieceDimensionsMm or volume fallback."""
    shape = cargo["pieceShape"]
    narrow = float(cargo["pieceNarrowMm"])
    vol = float(cargo["pieceVolumeMm3"])
    dims = cargo.get("pieceDimensionsMm")
    if isinstance(dims, list) and len(dims) == 3:
        dx, dy, dz = float(dims[0]), float(dims[1]), float(dims[2])
        if shape == "ring":
            vals = sorted((dx, dy, dz))
            return vals[2], vals[2], vals[0], max(0.0, vals[2] - 2.0 * vals[0])
        return dx, dy, dz, 0.0
    if isinstance(dims, dict):
        if shape == "sphere":
            d = float(dims.get("diameterMm", narrow))
            return d, d, d, 0.0
        if shape == "cylinder":
            d = float(dims.get("diameterMm", narrow))
            h = float(dims.get("lengthMm", dims.get("heightMm", narrow)))
            return d, d, h, 0.0
        if shape == "ring":
            od = float(dims.get("diameterMm", dims.get("widthMm", narrow)))
            t = float(dims.get("thicknessMm", dims.get("heightMm", narrow)))
            id_mm = float(dims.get("innerDiameterMm", 0.0))
            return od, od, t, id_mm
        w = float(dims.get("widthMm", narrow))
        d = float(dims.get("depthMm", dims.get("lengthMm", narrow)))
        h = float(dims.get("heightMm", dims.get("thicknessMm", narrow)))
        return w, d, h, 0.0
    if shape == "sphere":
        return narrow, narrow, narrow, 0.0
    if shape == "cylinder":
        area = math.pi * (narrow / 2.0) ** 2
        return narrow, narrow, max(narrow, vol / max(area, 1e-6)), 0.0
    if shape == "ring":
        od = max(narrow, math.sqrt(max(0.0, 4.0 * vol / (math.pi * max(narrow, 1e-6)))))
        return od, od, narrow, 0.0
    return narrow, narrow, max(narrow, vol / max(narrow * narrow, 1e-6)), 0.0


def _pack_axis_aligned(
    bay_boxes: list[list[float]], sx: float, sy: float, sz: float, narrow: float,
    shift_frac: float, point_clear: Callable[[tuple[float, float, float]], bool] | None,
) -> list[tuple[float, float, float]]:
    placed: list[tuple[float, float, float]] = []
    min_d2 = (narrow - 1e-3) ** 2
    for b in bay_boxes:
        if b[3] - b[0] < sx - 1e-3 or b[4] - b[1] < sy - 1e-3 or b[5] - b[2] < sz - 1e-3:
            continue
        nx = max(1, int(math.floor((b[3] - b[0]) / sx)))
        ny = max(1, int(math.floor((b[4] - b[1]) / sy)))
        nz = max(1, int(math.floor((b[5] - b[2]) / sz)))
        if nx * ny * nz > 4000:
            continue
        ox = b[0] + 0.5 * sx + shift_frac * ((b[3] - b[0]) - nx * sx)
        oy = b[1] + 0.5 * sy + shift_frac * ((b[4] - b[1]) - ny * sy)
        oz = b[2] + 0.5 * sz + shift_frac * ((b[5] - b[2]) - nz * sz)
        for iz in range(nz):
            z = oz + iz * sz
            for iy in range(ny):
                y = oy + iy * sy
                for ix in range(nx):
                    x = ox + ix * sx
                    if any(
                        (abs(x - px) < sx - 1e-3 and abs(y - py) < sy - 1e-3 and abs(z - pz) < sz - 1e-3)
                        or ((x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2 < min_d2)
                        for px, py, pz in placed
                    ):
                        continue
                    pt = (x, y, z)
                    if point_clear is None or point_clear(pt):
                        placed.append(pt)
    return placed


def _pack_staggered_spheres(
    bay_boxes: list[list[float]], d: float, *, hcp_z: bool, swap_xy: bool,
    point_clear: Callable[[tuple[float, float, float]], bool] | None,
) -> list[tuple[float, float, float]]:
    r = 0.5 * d
    du = d
    dv = d * math.sqrt(3.0) * 0.5
    dz = d * math.sqrt(2.0 / 3.0) if hcp_z else d
    d2_min = (d - 1e-3) ** 2
    placed: list[tuple[float, float, float]] = []
    for b in bay_boxes:
        x0, x1 = b[0] + r, b[3] - r
        y0, y1 = b[1] + r, b[4] - r
        z0, z1 = b[2] + r, b[5] - r
        if x1 < x0 - 1e-3 or y1 < y0 - 1e-3 or z1 < z0 - 1e-3:
            continue
        u0, u1 = (y0, y1) if swap_xy else (x0, x1)
        v0, v1 = (x0, x1) if swap_xy else (y0, y1)
        nz = max(1, int(math.floor((z1 - z0) / dz)) + 1)
        nv = max(1, int(math.floor((v1 - v0) / dv)) + 1)
        nu = max(1, int(math.floor((u1 - u0) / du)) + 1)
        if nu * nv * nz > 4000:
            continue
        for iz in range(nz):
            z = z0 + iz * dz
            if z > z1 + 1e-6:
                break
            v_layer_shift = (d / (2.0 * math.sqrt(3.0))) if (hcp_z and iz % 2 == 1) else 0.0
            for iv in range(nv):
                v = v0 + v_layer_shift + iv * dv
                if v > v1 + 1e-6:
                    break
                u_shift = 0.5 * du if ((iv + (iz % 2 if hcp_z else 0)) % 2 == 1) else 0.0
                for iu in range(nu):
                    u = u0 + u_shift + iu * du
                    if u > u1 + 1e-6:
                        break
                    pt = (v, u, z) if swap_xy else (u, v, z)
                    if any((pt[0] - px) ** 2 + (pt[1] - py) ** 2 + (pt[2] - pz) ** 2 < d2_min for px, py, pz in placed):
                        continue
                    if point_clear is None or point_clear(pt):
                        placed.append(pt)
    return placed


def _pack_hex_cylinders(
    bay_boxes: list[list[float]], d: float, h: float, narrow: float, axis_idx: int,
    point_clear: Callable[[tuple[float, float, float]], bool] | None,
) -> list[tuple[float, float, float]]:
    dims = [d, d, d]
    dims[axis_idx] = h
    sx, sy, sz = dims
    du, dv = d, d * math.sqrt(3.0) * 0.5
    d2_min = (narrow - 1e-3) ** 2
    other = [i for i in range(3) if i != axis_idx]
    placed: list[tuple[float, float, float]] = []
    for b in bay_boxes:
        lo = [b[0] + 0.5 * sx, b[1] + 0.5 * sy, b[2] + 0.5 * sz]
        hi = [b[3] - 0.5 * sx, b[4] - 0.5 * sy, b[5] - 0.5 * sz]
        if any(hi[k] < lo[k] - 1e-3 for k in range(3)):
            continue
        na = max(1, int(math.floor((hi[axis_idx] - lo[axis_idx]) / h)) + 1)
        nu = max(1, int(math.floor((hi[other[0]] - lo[other[0]]) / du)) + 1)
        nv = max(1, int(math.floor((hi[other[1]] - lo[other[1]]) / dv)) + 1)
        if na * nu * nv > 4000:
            continue
        for ia in range(na):
            wa = lo[axis_idx] + ia * h
            if wa > hi[axis_idx] + 1e-6:
                break
            for iv in range(nv):
                wv = lo[other[1]] + iv * dv
                if wv > hi[other[1]] + 1e-6:
                    break
                u_shift = 0.5 * du if (iv % 2 == 1) else 0.0
                for iu in range(nu):
                    wu = lo[other[0]] + u_shift + iu * du
                    if wu > hi[other[0]] + 1e-6:
                        break
                    coords = [0.0, 0.0, 0.0]
                    coords[axis_idx], coords[other[0]], coords[other[1]] = wa, wu, wv
                    pt = (coords[0], coords[1], coords[2])
                    if any(
                        ((pt[0] - px) ** 2 + (pt[1] - py) ** 2 + (pt[2] - pz) ** 2 < d2_min)
                        or (abs(pt[axis_idx] - (px, py, pz)[axis_idx]) < h - 1e-3
                            and math.hypot(pt[other[0]] - (px, py, pz)[other[0]], pt[other[1]] - (px, py, pz)[other[1]]) < d - 1e-3)
                        for px, py, pz in placed
                    ):
                        continue
                    if point_clear is None or point_clear(pt):
                        placed.append(pt)
    return placed


def pack_bay_centers_pure(
    bay_boxes: list[list[float]],
    cargo: dict,
    *,
    point_clear_factory: Callable[[tuple[float, float, float], float, float, int | None], Callable[[tuple[float, float, float]], bool] | None] | None = None,
) -> list[tuple[float, float, float]]:
    """Evaluate axis-aligned lattice and staggered/HCP 3D packing using only stdlib math (and optional clearance callback)."""
    dx, dy, dz, inner_d = resolve_piece_dimensions(cargo)
    kind = cargo["pieceShape"]
    narrow = float(cargo["pieceNarrowMm"])
    eps = min(0.25, 0.02 * narrow)
    best: list[tuple[float, float, float]] = []

    if kind == "sphere":
        pc = point_clear_factory((dx, dx, dx), eps, inner_d, None) if point_clear_factory else None
        for shift_frac in (0.0, 0.5):
            cand = _pack_axis_aligned(bay_boxes, dx, dx, dx, narrow, shift_frac, pc)
            if len(cand) > len(best):
                best = cand
        for hcp_z in (True, False):
            for swap_xy in (False, True):
                cand = _pack_staggered_spheres(bay_boxes, dx, hcp_z=hcp_z, swap_xy=swap_xy, point_clear=pc)
                if len(cand) > len(best):
                    best = cand
        return best

    perms = sorted({(a, b, c) for a, b, c in (
        (dx, dy, dz), (dx, dz, dy), (dy, dx, dz), (dy, dz, dx), (dz, dx, dy), (dz, dy, dx),
    )})
    for a, b_dim, c in perms:
        pc = point_clear_factory((a, b_dim, c), eps, inner_d, None) if point_clear_factory else None
        for shift_frac in (0.0, 0.5):
            cand = _pack_axis_aligned(bay_boxes, a, b_dim, c, narrow, shift_frac, pc)
            if len(cand) > len(best):
                best = cand
    if kind in ("cylinder", "ring"):
        for axis_idx in (2, 0, 1):
            pc = point_clear_factory((dx, dx, dz), eps, inner_d, axis_idx) if point_clear_factory else None
            cand = _pack_hex_cylinders(bay_boxes, dx, dz, narrow, axis_idx, pc)
            if len(cand) > len(best):
                best = cand
    return best
