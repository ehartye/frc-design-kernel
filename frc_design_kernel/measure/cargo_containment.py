"""Physical bay floor and lateral perimeter wall containment checks for 3D OCP cargo measurement."""

from __future__ import annotations

import math

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.gp import gp_Pnt

from ..kernel.between import distance
from .pairs import box_gap

FLOOR_COVERAGE_MIN = 0.50
WALL_COVERAGE_MIN = 0.60


def _point_to_segment_dist(
    pt: tuple[float, float, float],
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
) -> float:
    vx, vy, vz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    wx, wy, wz = pt[0] - p0[0], pt[1] - p0[1], pt[2] - p0[2]
    l2 = vx * vx + vy * vy + vz * vz
    t = 0.0 if l2 <= 1e-12 else max(0.0, min(1.0, (wx * vx + wy * vy + wz * vz) / l2))
    qx, qy, qz = p0[0] + t * vx, p0[1] + t * vy, p0[2] + t * vz
    return math.dist(pt, (qx, qy, qz))


def _passage_segments(passages: list[dict]) -> list[tuple[tuple[float, float, float], tuple[float, float, float]]]:
    segs: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
    for p in passages or ():
        wps = p.get("waypointsMm") or ()
        for idx in range(len(wps) - 1):
            a, b = wps[idx], wps[idx + 1]
            segs.append(((float(a[0]), float(a[1]), float(a[2])), (float(b[0]), float(b[1]), float(b[2]))))
    return segs


def _is_passage_exempt(
    pt: tuple[float, float, float],
    segments: list[tuple[tuple[float, float, float], tuple[float, float, float]]],
    exempt_radius: float,
) -> bool:
    return any(_point_to_segment_dist(pt, p0, p1) <= exempt_radius for p0, p1 in segments)


def _segment_hits_any(
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    candidates: list[tuple[str, object, list[float]]],
) -> bool:
    seg_box = [
        min(p0[0], p1[0]), min(p0[1], p1[1]), min(p0[2], p1[2]),
        max(p0[0], p1[0]), max(p0[1], p1[1]), max(p0[2], p1[2]),
    ]
    near = [obs for _, obs, ob in candidates if box_gap(seg_box, ob) <= 1e-3]
    if not near:
        return False
    edge = BRepBuilderAPI_MakeEdge(gp_Pnt(*p0), gp_Pnt(*p1)).Edge()
    return any(distance(edge, obs) <= 1e-3 for obs in near)


def _probe_floor(
    b: list[float],
    piece_narrow_mm: float,
    obstacle_shapes: dict,
    obstacle_boxes: dict,
) -> tuple[float, int, int]:
    bx0, by0, bz0, bx1, by1, _ = b
    floor_tol = max(25.0, 0.35 * piece_narrow_mm)
    slab_box = [bx0, by0, bz0 - floor_tol, bx1, by1, bz0 + 5.0]
    cands = [(n, obs, obstacle_boxes[n]) for n, obs in obstacle_shapes.items() if box_gap(obstacle_boxes[n], slab_box) <= 1e-3]
    step = max(piece_narrow_mm * 0.5, 40.0)
    nx = max(5, min(10, math.ceil((bx1 - bx0) / step)))
    ny = max(5, min(10, math.ceil((by1 - by0) / step)))
    hits = 0
    total = nx * ny
    for i in range(nx):
        x = bx0 + (bx1 - bx0) * (i + 0.5) / nx
        for j in range(ny):
            y = by0 + (by1 - by0) * (j + 0.5) / ny
            if _segment_hits_any((x, y, bz0 - floor_tol), (x, y, bz0 + 5.0), cands):
                hits += 1
    return (hits / total if total else 0.0), hits, total


def _probe_face_band(
    face: str,
    b: list[float],
    z_lo: float,
    z_hi: float,
    nz: int,
    piece_narrow_mm: float,
    segments: list[tuple[tuple[float, float, float], tuple[float, float, float]]],
    candidates: list[tuple[str, object, list[float]]],
) -> tuple[float, int, int]:
    bx0, by0, _, bx1, by1, _ = b
    wall_tol = max(35.0, 0.35 * piece_narrow_mm)
    inward = min(5.0, 0.1 * min(bx1 - bx0, by1 - by0))
    exempt_r = 0.85 * piece_narrow_mm
    is_x = face in ("+X", "-X")
    u0, u1 = (by0, by1) if is_x else (bx0, bx1)
    nu = max(5, min(12, math.ceil((u1 - u0) / max(piece_narrow_mm * 0.4, 35.0))))
    hits, checked = 0, 0
    for i in range(nu):
        u = u0 + (u1 - u0) * (i + 0.5) / nu
        for k in range(nz):
            z = z_lo + (z_hi - z_lo) * (k + 0.5) / nz
            if face == "+X":
                pt = (bx1, u, z)
                p0, p1 = (bx1 - inward, u, z), (bx1 + wall_tol, u, z)
            elif face == "-X":
                pt = (bx0, u, z)
                p0, p1 = (bx0 + inward, u, z), (bx0 - wall_tol, u, z)
            elif face == "+Y":
                pt = (u, by1, z)
                p0, p1 = (u, by1 - inward, z), (u, by1 + wall_tol, z)
            else:
                pt = (u, by0, z)
                p0, p1 = (u, by0 + inward, z), (u, by0 - wall_tol, z)
            if _is_passage_exempt(pt, segments, exempt_r):
                continue
            checked += 1
            if _segment_hits_any(p0, p1, candidates):
                hits += 1
    cov = (hits / checked) if checked > 0 else 1.0
    return cov, hits, checked


def _probe_one_bay(
    bay_name: str,
    b: list[float],
    piece_narrow_mm: float,
    segments: list[tuple[tuple[float, float, float], tuple[float, float, float]]],
    obstacle_shapes: dict,
    obstacle_boxes: dict,
) -> tuple[dict, list[str]]:
    bx0, by0, bz0, bx1, by1, bz1 = b
    failures: list[str] = []
    floor_cov, floor_hits, floor_total = _probe_floor(b, piece_narrow_mm, obstacle_shapes, obstacle_boxes)
    floor_ok = floor_cov >= FLOOR_COVERAGE_MIN
    if not floor_ok:
        failures.append(
            f"bay '{bay_name}' floor support coverage {floor_cov:.2f} < {FLOOR_COVERAGE_MIN:.2f} near Z={bz0:.1f} mm"
        )

    wall_tol = max(35.0, 0.35 * piece_narrow_mm)
    z_wall_top = bz1 - 0.55 * piece_narrow_mm
    if z_wall_top <= bz0 + 1.0:
        z_wall_top = bz0 + 0.5 * max(1.0, bz1 - bz0)
    z_mid = 0.5 * (bz0 + z_wall_top)
    expanded = [bx0 - wall_tol, by0 - wall_tol, bz0 - 5.0, bx1 + wall_tol, by1 + wall_tol, z_wall_top + 5.0]
    wall_cands = [
        (n, obs, obstacle_boxes[n])
        for n, obs in obstacle_shapes.items()
        if box_gap(obstacle_boxes[n], expanded) <= 1e-3
    ]

    faces_report: dict[str, dict] = {}
    for face in ("+X", "-X", "+Y", "-Y"):
        lo_cov, lo_hits, lo_chk = _probe_face_band(face, b, bz0, z_mid, 3, piece_narrow_mm, segments, wall_cands)
        hi_cov, hi_hits, hi_chk = _probe_face_band(face, b, z_mid, z_wall_top, 4, piece_narrow_mm, segments, wall_cands)
        lo_ok = lo_cov >= WALL_COVERAGE_MIN
        hi_ok = hi_cov >= WALL_COVERAGE_MIN
        faces_report[face] = {
            "lowerCoverage": round(lo_cov, 4),
            "upperCoverage": round(hi_cov, 4),
            "lowerChecked": lo_chk,
            "upperChecked": hi_chk,
            "ok": lo_ok and hi_ok,
        }
        if not lo_ok:
            failures.append(
                f"bay '{bay_name}' {face} lower wall coverage {lo_cov:.2f} < {WALL_COVERAGE_MIN:.2f} ({lo_hits}/{lo_chk})"
            )
        if not hi_ok:
            failures.append(
                f"bay '{bay_name}' {face} upper wall coverage {hi_cov:.2f} < {WALL_COVERAGE_MIN:.2f} up to Z={z_wall_top:.1f} mm ({hi_hits}/{hi_chk})"
            )

    report = {
        "bay": bay_name,
        "floorCoverage": round(floor_cov, 4),
        "floorHits": floor_hits,
        "floorSamples": floor_total,
        "floorOk": floor_ok,
        "wallCheckTopZMm": round(z_wall_top, 3),
        "faces": faces_report,
        "ok": len(failures) == 0,
    }
    return report, failures


def probe_bay_containment(
    clipped_entries: list[tuple[str, list[float]]],
    piece_narrow_mm: float,
    passages: list[dict],
    obstacle_shapes: dict,
    obstacle_boxes: dict,
) -> dict:
    """Verify every declared bay has physical non-payload floor support and lower+upper lateral wall containment."""
    segments = _passage_segments(passages)
    bays: list[dict] = []
    failures: list[str] = []
    for bay_name, box in clipped_entries:
        rep, bay_fails = _probe_one_bay(bay_name, box, piece_narrow_mm, segments, obstacle_shapes, obstacle_boxes)
        bays.append(rep)
        failures.extend(bay_fails)
    return {"ok": len(failures) == 0, "bays": bays, "failures": failures}
