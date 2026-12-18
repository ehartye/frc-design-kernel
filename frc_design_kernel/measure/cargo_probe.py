"""OCP 3D geometry probes for cargo clear volume, lattice packing, swept passages, and bay blockages."""

from __future__ import annotations

from collections import deque
import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_Transform
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.gp import gp_Pnt, gp_Trsf
from OCP.TopAbs import TopAbs_EDGE, TopAbs_IN
from OCP.TopExp import TopExp_Explorer

from ..kernel import booleans, props, shapes
from ..kernel.between import distance, gap_and_overlap, vertex
from ..kernel.transform import moved
from ..motion import matrix as mx
from .cargo_containment import probe_bay_containment
from .pairs import box_gap


def clear_bays_shape(bay_boxes: list[list[float]], obstacle_shapes: dict, obstacle_boxes: dict):
    """Build union of clipped bay boxes, boolean-cut intersecting obstacles, and return (shape, volume_mm3)."""
    valid = [b for b in bay_boxes if b[3] > b[0] + 1e-6 and b[4] > b[1] + 1e-6 and b[5] > b[2] + 1e-6]
    if not valid:
        return None, 0.0
    bay_solids = [shapes.box(b[:3], b[3:]) for b in valid]
    current = bay_solids[0] if len(bay_solids) == 1 else booleans.union(bay_solids)
    union_box = [
        min(b[0] for b in valid), min(b[1] for b in valid), min(b[2] for b in valid),
        max(b[3] for b in valid), max(b[4] for b in valid), max(b[5] for b in valid),
    ]
    for name, obs in obstacle_shapes.items():
        if box_gap(obstacle_boxes[name], union_box) > 1e-3:
            continue
        cut = BRepAlgoAPI_Cut(current, obs)
        if cut.IsDone() and not cut.Shape().IsNull():
            current = cut.Shape()
            if not props.solids(current):
                return current, 0.0
    vol = sum(props.volume(s) for s in props.solids(current))
    return current, max(0.0, float(vol))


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


def _piece_solid_along(shape_kind: str, dx: float, dy: float, dz: float, inner_d: float,
                       axis: tuple[float, float, float], scale: float = 1.0):
    ax = mx.unit(axis)
    if shape_kind == "sphere":
        return shapes.sphere([0.0, 0.0, 0.0], 0.5 * dx * scale)
    if shape_kind == "cylinder":
        half_h = 0.5 * dz * scale
        start = [-half_h * c for c in ax]
        end = [half_h * c for c in ax]
        return shapes.cylinder(start, end, 0.5 * dx * scale)
    if shape_kind == "ring":
        half_t = 0.5 * dz * scale
        start = [-half_t * c for c in ax]
        end = [half_t * c for c in ax]
        outer = shapes.cylinder(start, end, 0.5 * dx * scale)
        if inner_d > 1e-3:
            inner = shapes.cylinder(start, end, 0.5 * inner_d * scale)
            return booleans.difference(outer, [inner])
        return outer
    raw = shapes.box([-0.5 * dx * scale, -0.5 * dy * scale, -0.5 * dz * scale],
                     [0.5 * dx * scale, 0.5 * dy * scale, 0.5 * dz * scale])
    return raw


def _unique_axes(candidates: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    out = []
    for raw in candidates:
        if mx.length(raw) <= 1e-6:
            continue
        u = mx.unit(raw)
        if not any(abs(mx.dot(u, prev)) > 0.999 for prev in out):
            out.append(u)
    return out


def _box_orientations(dx: float, dy: float, dz: float, u: tuple[float, float, float]) -> list[object]:
    perms = sorted({(a, b, c) for a, b, c in (
        (dx, dy, dz), (dx, dz, dy), (dy, dx, dz), (dy, dz, dx), (dz, dx, dy), (dz, dy, dx),
    )})
    solids = [shapes.box([-0.5 * a, -0.5 * b, -0.5 * c], [0.5 * a, 0.5 * b, 0.5 * c]) for a, b, c in perms]
    if abs(u[0]) < 0.99 and abs(u[1]) < 0.99 and abs(u[2]) < 0.99:
        horiz = mx.unit((-u[1], u[0], 0.0)) if math.hypot(u[0], u[1]) > 1e-6 else (0.0, 1.0, 0.0)
        up = mx.unit(mx.cross(u, horiz))
        rot = [
            u[0], horiz[0], up[0], 0.0,
            u[1], horiz[1], up[1], 0.0,
            u[2], horiz[2], up[2], 0.0,
        ]
        for a, b, c in perms[:3]:
            solids.append(moved(shapes.box([-0.5 * a, -0.5 * b, -0.5 * c], [0.5 * a, 0.5 * b, 0.5 * c]), rot))
    return solids


def _orientations_for_segment(cargo: dict, u: tuple[float, float, float]) -> list[object]:
    dx, dy, dz, inner_d = resolve_piece_dimensions(cargo)
    kind = cargo["pieceShape"]
    horiz = mx.unit((-u[1], u[0], 0.0)) if math.hypot(u[0], u[1]) > 1e-6 else (0.0, 1.0, 0.0)
    if kind == "cylinder":
        axes = _unique_axes([u, (0.0, 0.0, 1.0), horiz, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)])
        return [_piece_solid_along("cylinder", dx, dy, dz, 0.0, ax) for ax in axes]
    if kind == "ring":
        axes = _unique_axes([(0.0, 0.0, 1.0), u, horiz, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)])
        return [_piece_solid_along("ring", dx, dy, dz, inner_d, ax) for ax in axes]
    return _box_orientations(dx, dy, dz, u)


def _signed_solid_clearance(local_piece, point: tuple[float, float, float], half_narrow: float,
                            obstacle_shapes: dict, obstacle_boxes: dict) -> tuple[float, str | None]:
    placed = moved(local_piece, mx.translation(point))
    p_box = props.bounds(placed)
    best_gap = math.inf
    worst_solid = None
    overlapping = []
    for name, obs in obstacle_shapes.items():
        if box_gap(p_box, obstacle_boxes[name]) > max(best_gap, 1e-3) and best_gap < math.inf:
            continue
        gap, overlap = gap_and_overlap(placed, obs)
        if overlap > 1e-4:
            overlapping.append((name, obs))
        elif gap < best_gap:
            best_gap = gap
            worst_solid = name
    if not overlapping:
        return best_gap, worst_solid

    worst_neg = 0.0
    worst_name = overlapping[0][0]
    center_pt = gp_Pnt(*point)
    for name, obs in overlapping:
        lo, hi = 0.0, 1.0
        for _ in range(6):
            mid = 0.5 * (lo + hi)
            tr = gp_Trsf()
            tr.SetScale(center_pt, max(mid, 1e-3))
            scaled = BRepBuilderAPI_Transform(placed, tr, True).Shape()
            if distance(scaled, obs) > 1e-4:
                lo = mid
            else:
                hi = mid
        pen = -(1.0 - lo) * half_narrow
        if pen < worst_neg or worst_neg == 0.0:
            worst_neg = min(pen, -1e-3)
            worst_name = name
    return worst_neg, worst_name


def _probe_sphere_point(point: tuple[float, float, float], radius: float,
                        obstacle_shapes: dict, obstacle_boxes: dict) -> tuple[float, str | None]:
    vtx = vertex(point)
    p_box = [*point, *point]
    min_dist = math.inf
    worst_solid = None
    for name, obs in obstacle_shapes.items():
        if box_gap(p_box, obstacle_boxes[name]) >= min_dist:
            continue
        d = distance(vtx, obs)
        if d < min_dist:
            min_dist = d
            worst_solid = name
    return min_dist - radius, worst_solid


def _sample_segment_points(p0: list[float], p1: list[float], max_step: float) -> list[tuple[float, float, float]]:
    dist = math.dist(p0, p1)
    n = max(1, math.ceil(dist / max(max_step, 1e-3)))
    return [
        (p0[0] + (p1[0] - p0[0]) * (k / n), p0[1] + (p1[1] - p0[1]) * (k / n), p0[2] + (p1[2] - p0[2]) * (k / n))
        for k in range(n + 1)
    ]


def probe_passage(passage: dict, cargo: dict, obstacle_shapes: dict, obstacle_boxes: dict) -> dict:
    """Densely sweep piece envelope along passage.waypointsMm and return clearance summary."""
    wps = passage["waypointsMm"]
    narrow = float(cargo["pieceNarrowMm"])
    half_narrow = 0.5 * narrow
    max_step = narrow / 4.0
    kind = cargo["pieceShape"]

    min_clear = math.inf
    worst_pt = list(wps[0])
    worst_solid = None
    samples_checked = 0

    for idx in range(len(wps) - 1):
        p0, p1 = wps[idx], wps[idx + 1]
        pts = _sample_segment_points(p0, p1, max_step)
        seg_vec = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        u = mx.unit(seg_vec) if mx.length(seg_vec) > 1e-6 else (1.0, 0.0, 0.0)
        orients = None if kind == "sphere" else _orientations_for_segment(cargo, u)
        for pt in pts:
            samples_checked += 1
            if kind == "sphere":
                clr, solid_name = _probe_sphere_point(pt, half_narrow, obstacle_shapes, obstacle_boxes)
            else:
                best_clr = -math.inf
                best_solid = None
                for orient in orients:
                    c_val, s_name = _signed_solid_clearance(orient, pt, half_narrow, obstacle_shapes, obstacle_boxes)
                    if c_val > best_clr:
                        best_clr = c_val
                        best_solid = s_name
                clr, solid_name = best_clr, best_solid
            if clr < min_clear:
                min_clear = clr
                worst_pt = [round(v, 3) for v in pt]
                worst_solid = solid_name

    if min_clear is math.inf:
        min_clear = 0.0
    return {
        "name": passage["name"],
        "samplesChecked": samples_checked,
        "minClearanceMm": round(float(min_clear), 3),
        "worstPointMm": worst_pt,
        "worstSolid": worst_solid,
        "ok": bool(min_clear >= -1e-6),
    }


def _point_clear_in_bay(
    pt: tuple[float, float, float],
    sx: float, sy: float, sz: float, eps: float,
    kind: str, local_solid,
    clear_shape, obstacle_shapes: dict, obstacle_boxes: dict,
) -> bool:
    if clear_shape is not None:
        clf = BRepClass3d_SolidClassifier(clear_shape, gp_Pnt(pt[0], pt[1], pt[2]), 1e-6)
        if clf.State() != TopAbs_IN:
            return False
    if not obstacle_shapes:
        return True
    if kind == "sphere":
        clr, _ = _probe_sphere_point(pt, 0.5 * sx - eps, obstacle_shapes, obstacle_boxes)
        return clr >= -1e-4
    p_box = [
        pt[0] - 0.5 * sx + eps, pt[1] - 0.5 * sy + eps, pt[2] - 0.5 * sz + eps,
        pt[0] + 0.5 * sx - eps, pt[1] + 0.5 * sy - eps, pt[2] + 0.5 * sz - eps,
    ]
    moved_p = moved(local_solid, mx.translation(pt))
    return all(
        box_gap(p_box, obstacle_boxes[n]) > 1e-4 or distance(moved_p, obs) > 1e-4
        for n, obs in obstacle_shapes.items()
    )


def _pack_axis_aligned(
    bay_boxes: list[list[float]], sx: float, sy: float, sz: float, eps: float, narrow: float,
    kind: str, local_solid, clear_shape, obstacle_shapes: dict, obstacle_boxes: dict,
    shift_frac: float,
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
                    if _point_clear_in_bay((x, y, z), sx, sy, sz, eps, kind, local_solid, clear_shape, obstacle_shapes, obstacle_boxes):
                        placed.append((x, y, z))
    return placed


def _pack_staggered_spheres(
    bay_boxes: list[list[float]], d: float, eps: float,
    clear_shape, obstacle_shapes: dict, obstacle_boxes: dict,
    *, hcp_z: bool, swap_xy: bool,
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
        if nx_est := (nu * nv * nz) > 4000:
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
                    if _point_clear_in_bay(pt, d, d, d, eps, "sphere", None, clear_shape, obstacle_shapes, obstacle_boxes):
                        placed.append(pt)
    return placed


def _pack_hex_cylinders(
    bay_boxes: list[list[float]], d: float, h: float, eps: float, narrow: float,
    kind: str, inner_d: float, axis_idx: int,
    clear_shape, obstacle_shapes: dict, obstacle_boxes: dict,
) -> list[tuple[float, float, float]]:
    axis_vec = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))[axis_idx]
    local_solid = _piece_solid_along(kind, d, d, h, inner_d, axis_vec, scale=max(0.01, (d - 2.0 * eps) / max(d, 1e-6))) if obstacle_shapes else None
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
                    if _point_clear_in_bay(pt, sx, sy, sz, eps, kind, local_solid, clear_shape, obstacle_shapes, obstacle_boxes):
                        placed.append(pt)
    return placed


def pack_bay_centers(
    bay_boxes: list[list[float]],
    clear_shape,
    obstacle_shapes: dict,
    obstacle_boxes: dict,
    cargo: dict,
) -> list[tuple[float, float, float]]:
    """Evaluate axis-aligned lattice and staggered/HCP 3D packing; return best non-overlapping piece centers (mm)."""
    if clear_shape is not None and not props.solids(clear_shape):
        return []
    dx, dy, dz, inner_d = resolve_piece_dimensions(cargo)
    kind = cargo["pieceShape"]
    narrow = float(cargo["pieceNarrowMm"])
    eps = min(0.25, 0.02 * narrow)
    best: list[tuple[float, float, float]] = []

    if kind == "sphere":
        for shift_frac in (0.0, 0.5):
            cand = _pack_axis_aligned(bay_boxes, dx, dx, dx, eps, narrow, kind, None, clear_shape, obstacle_shapes, obstacle_boxes, shift_frac)
            if len(cand) > len(best):
                best = cand
        for hcp_z in (True, False):
            for swap_xy in (False, True):
                cand = _pack_staggered_spheres(bay_boxes, dx, eps, clear_shape, obstacle_shapes, obstacle_boxes, hcp_z=hcp_z, swap_xy=swap_xy)
                if len(cand) > len(best):
                    best = cand
        return best

    perms = sorted({(a, b, c) for a, b, c in (
        (dx, dy, dz), (dx, dz, dy), (dy, dx, dz), (dy, dz, dx), (dz, dx, dy), (dz, dy, dx),
    )})
    for a, b_dim, c in perms:
        local_solid = shapes.box(
            [-0.5 * a + eps, -0.5 * b_dim + eps, -0.5 * c + eps],
            [0.5 * a - eps, 0.5 * b_dim - eps, 0.5 * c - eps],
        ) if obstacle_shapes else None
        for shift_frac in (0.0, 0.5):
            cand = _pack_axis_aligned(bay_boxes, a, b_dim, c, eps, narrow, kind, local_solid, clear_shape, obstacle_shapes, obstacle_boxes, shift_frac)
            if len(cand) > len(best):
                best = cand
    if kind in ("cylinder", "ring"):
        for axis_idx in (2, 0, 1):
            cand = _pack_hex_cylinders(bay_boxes, dx, dz, eps, narrow, kind, inner_d, axis_idx, clear_shape, obstacle_shapes, obstacle_boxes)
            if len(cand) > len(best):
                best = cand
    return best


def lattice_pack_count(bay_boxes: list[list[float]], clear_shape, obstacle_shapes: dict,
                       obstacle_boxes: dict, cargo: dict) -> int:
    """Discrete non-overlapping 3D piece count inside clipped clear bays (max of axis-aligned and HCP/staggered)."""
    return len(pack_bay_centers(bay_boxes, clear_shape, obstacle_shapes, obstacle_boxes, cargo))


def _column_intervals(x: float, y: float, bz0: float, bz1: float, candidates: list[tuple[str, object]]) -> list[tuple[float, float, str]]:
    edge = BRepBuilderAPI_MakeEdge(gp_Pnt(x, y, bz0), gp_Pnt(x, y, bz1)).Edge()
    raw = []
    for name, obs in candidates:
        common = BRepAlgoAPI_Common(edge, obs)
        if not common.IsDone() or common.Shape().IsNull():
            continue
        exp = TopExp_Explorer(common.Shape(), TopAbs_EDGE)
        while exp.More():
            bd = props.bounds(exp.Current())
            if bd[5] - bd[2] > 1e-3:
                raw.append((bd[2], bd[5], name))
            exp.Next()
    raw.sort(key=lambda item: (item[0], item[1]))
    return raw


def _merge_intervals(raw: list[tuple[float, float, str]]) -> list[tuple[float, float, list[str]]]:
    merged: list[tuple[float, float, list[str]]] = []
    for za, zb, name in raw:
        if not merged or za > merged[-1][1] + 1e-3:
            merged.append((za, zb, [name]))
        else:
            prev_a, prev_b, names = merged[-1]
            if name not in names:
                names.append(name)
            merged[-1] = (prev_a, max(prev_b, zb), names)
    return merged


def _passable_components(passable: list[list[bool]]) -> list[list[tuple[int, int]]]:
    nx, ny = len(passable), len(passable[0]) if passable else 0
    seen = [[False] * ny for _ in range(nx)]
    comps = []
    for i in range(nx):
        for j in range(ny):
            if not passable[i][j] or seen[i][j]:
                continue
            q = deque([(i, j)])
            seen[i][j] = True
            comp = []
            while q:
                ci, cj = q.popleft()
                comp.append((ci, cj))
                for ni, nj in ((ci + 1, cj), (ci - 1, cj), (ci, cj + 1), (ci, cj - 1)):
                    if 0 <= ni < nx and 0 <= nj < ny and passable[ni][nj] and not seen[ni][nj]:
                        seen[ni][nj] = True
                        q.append((ni, nj))
            comps.append(comp)
    return comps


def _scan_one_bay(bay_name: str, b: list[float], piece_narrow_mm: float,
                  obstacle_shapes: dict, obstacle_boxes: dict) -> dict | None:
    bx0, by0, bz0, bx1, by1, bz1 = b
    if bz1 - bz0 <= 1e-3 or bx1 - bx0 <= 1e-3 or by1 - by0 <= 1e-3:
        return None
    step = min(piece_narrow_mm / 2.5, 25.0)
    nx = max(5, min(32, math.ceil((bx1 - bx0) / max(step, 1.0)) + 1))
    ny = max(5, min(32, math.ceil((by1 - by0) / max(step, 1.0)) + 1))
    xs = [bx0 + (bx1 - bx0) * (i + 0.5) / nx for i in range(nx)]
    ys = [by0 + (by1 - by0) * (j + 0.5) / ny for j in range(ny)]
    in_bay = [(n, obs) for n, obs in obstacle_shapes.items() if box_gap(obstacle_boxes[n], b) <= 1e-3]

    passable = [[True] * ny for _ in range(nx)]
    overhead_blocked = [[False] * ny for _ in range(nx)]
    min_dz = math.inf
    blockers: set[str] = set()

    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            col_cands = [
                (n, obs) for n, obs in in_bay
                if obstacle_boxes[n][0] - 1e-4 <= x <= obstacle_boxes[n][3] + 1e-4
                and obstacle_boxes[n][1] - 1e-4 <= y <= obstacle_boxes[n][4] + 1e-4
            ]
            merged = _merge_intervals(_column_intervals(x, y, bz0, bz1, col_cands))
            z_floor = merged[0][1] if merged and merged[0][0] <= bz0 + 1e-3 else bz0
            above = [m for m in merged if m[0] > z_floor + 1e-3]
            if above:
                dz = above[0][0] - z_floor
                if dz < piece_narrow_mm - 1e-3:
                    overhead_blocked[i][j] = True
                    passable[i][j] = False
                    min_dz = min(min_dz, dz)
                    blockers.update(above[0][2])
            elif bz1 - z_floor < piece_narrow_mm - 1e-3:
                passable[i][j] = False

    if not any(overhead_blocked[i][j] for i in range(nx) for j in range(ny)):
        return None

    comps = _passable_components(passable)
    active_js = [j for j in range(ny) if any(passable[i][j] or overhead_blocked[i][j] for i in range(nx))]
    active_is = [i for i in range(nx) if any(passable[i][j] or overhead_blocked[i][j] for j in range(ny))]
    full_y_slice = bool(active_js) and any(all(overhead_blocked[i][j] for j in active_js) for i in range(nx))
    full_x_slice = bool(active_is) and any(all(overhead_blocked[i][j] for i in active_is) for j in range(ny))
    if len(comps) >= 2 or len(comps) == 0 or full_y_slice or full_x_slice:
        return {
            "bay": bay_name,
            "minClearDzMm": round(float(min_dz), 3),
            "blockingSolids": sorted(blockers),
            "reason": f"overhead barrier ({round(float(min_dz), 3)} mm < {piece_narrow_mm:.3f} mm) blocks contiguous paths across bay '{bay_name}'",
        }
    return None


def scan_bay_blockages(bay_entries: list[tuple[str, list[float]]], piece_narrow_mm: float,
                       obstacle_shapes: dict, obstacle_boxes: dict) -> list[dict]:
    """Scan each clipped bay across (x, y) columns for full-width overhead barriers."""
    findings = []
    for bay_name, box in bay_entries:
        found = _scan_one_bay(bay_name, box, piece_narrow_mm, obstacle_shapes, obstacle_boxes)
        if found is not None:
            findings.append(found)
    return findings
