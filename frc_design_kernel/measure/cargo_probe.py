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


def lattice_pack_count(bay_boxes: list[list[float]], clear_shape, obstacle_shapes: dict,
                       obstacle_boxes: dict, cargo: dict) -> int:
    """Conservative 3D lattice placement count of discrete non-overlapping pieces inside clipped clear bays."""
    if clear_shape is None or not props.solids(clear_shape):
        return 0
    dx, dy, dz, inner_d = resolve_piece_dimensions(cargo)
    kind = cargo["pieceShape"]
    narrow = float(cargo["pieceNarrowMm"])
    eps = min(0.25, 0.02 * narrow)
    if kind == "sphere":
        configs = [((dx, dx, dx), shapes.sphere([0.0, 0.0, 0.0], 0.5 * dx - eps))]
    else:
        perms = sorted({(a, b, c) for a, b, c in (
            (dx, dy, dz), (dx, dz, dy), (dy, dx, dz), (dy, dz, dx), (dz, dx, dy), (dz, dy, dx),
        )})
        configs = [
            ((a, b, c), shapes.box([-0.5 * a + eps, -0.5 * b + eps, -0.5 * c + eps],
                                   [0.5 * a - eps, 0.5 * b - eps, 0.5 * c - eps]))
            for a, b, c in perms
        ]

    best_total = 0
    for (sx, sy, sz), local_solid in configs:
        for shift_frac in (0.0, 0.5):
            placed: list[tuple[float, float, float]] = []
            for b in bay_boxes:
                if b[3] - b[0] < sx - 1e-3 or b[4] - b[1] < sy - 1e-3 or b[5] - b[2] < sz - 1e-3:
                    continue
                nx = max(1, int(math.floor((b[3] - b[0]) / sx)))
                ny = max(1, int(math.floor((b[4] - b[1]) / sy)))
                nz = max(1, int(math.floor((b[5] - b[2]) / sz)))
                if nx * ny * nz > 4000:
                    continue
                rem_x = (b[3] - b[0]) - nx * sx
                rem_y = (b[4] - b[1]) - ny * sy
                rem_z = (b[5] - b[2]) - nz * sz
                ox = b[0] + 0.5 * sx + shift_frac * rem_x
                oy = b[1] + 0.5 * sy + shift_frac * rem_y
                oz = b[2] + 0.5 * sz + shift_frac * rem_z
                for ix in range(nx):
                    x = ox + ix * sx
                    for iy in range(ny):
                        y = oy + iy * sy
                        for iz in range(nz):
                            z = oz + iz * sz
                            if any(abs(x - px) < sx - 1e-3 and abs(y - py) < sy - 1e-3 and abs(z - pz) < sz - 1e-3
                                   for px, py, pz in placed):
                                continue
                            clf = BRepClass3d_SolidClassifier(clear_shape, gp_Pnt(x, y, z), 1e-6)
                            if clf.State() != TopAbs_IN:
                                continue
                            p_box = [x - 0.5 * sx + eps, y - 0.5 * sy + eps, z - 0.5 * sz + eps,
                                     x + 0.5 * sx - eps, y + 0.5 * sy - eps, z + 0.5 * sz - eps]
                            moved_p = moved(local_solid, mx.translation((x, y, z)))
                            if all(box_gap(p_box, obstacle_boxes[n]) > 1e-4 or distance(moved_p, obs) > 1e-4
                                   for n, obs in obstacle_shapes.items()):
                                placed.append((x, y, z))
            if len(placed) > best_total:
                best_total = len(placed)
    return best_total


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
