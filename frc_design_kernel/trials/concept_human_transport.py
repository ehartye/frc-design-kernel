"""Real-time off-field staged rack placement and human carry/walk transport for MuJoCo concept matches."""

from __future__ import annotations

from collections.abc import Sequence
from math import atan2, cos, hypot, sin, sqrt

from game_model.field import Piece, Thing
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route
from game_model.scoring import unwrap
from game_model.vocab import Belonging, ThingKind

from .concept_human_routes import _pt_in_poly, emit_human_delivery, solve_over_barrier_arc
from .concept_metrics import StaffedSupplySpec, chute_slot_lateral_offsets, resolve_chute_slots_xy


from .concept_human_poses import (
    _dispatch_staffed_carries, _enqueue_route_carry, _match_person_id,
    _record_human_delivery_artifacts, _release_carried_piece, _resolve_throw_target,
    _step_tray_clears, compute_human_frame_poses, find_waiting_slot_request, step_3d_human_transport,
)

def _poly_edge_dist(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> float:
    px, py, best_d2, n = xy[0], xy[1], float("inf"), len(poly)
    for i in range(n):
        ax, ay = poly[i]
        cx, cy = poly[(i + 1) % n]
        dx, dy = cx - ax, cy - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        d2 = (px - (ax + t * dx)) ** 2 + (py - (ay + t * dy)) ** 2
        if d2 < best_d2:
            best_d2 = d2
    return sqrt(best_d2)


def place_rack_in_zone(
    top_xy: tuple[float, float], ux: float, uy: float, it, field, al_enum, boundary: Sequence[tuple[float, float]],
) -> tuple[float, float, float]:
    """Place an off-field chute supply rack 1.45..1.85 m from ``top_xy`` inside its enclosing off-field zone."""
    stand_xy = (top_xy[0] - ux * 0.45, top_xy[1] - uy * 0.45)
    zone_poly: tuple[tuple[float, float], ...] | None = None
    cands = ([it] if getattr(it, "of", "").startswith("zone.") else []) + [
        z for z in getattr(field, "items", ()) if z is not it and z.kind == GeometryKind.SHAPE and z.of.startswith("zone.")
    ]
    cands.sort(key=lambda z: 0 if z.alliance == al_enum else 1)
    for z in cands:
        for pc in getattr(z, "pieces", ()):
            if len(pc.plan) < 3:
                continue
            poly = tuple((float(p[0]), float(p[1])) for p in pc.plan)
            zc = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
            if boundary and _pt_in_poly(zc, boundary):
                continue
            if z is it or _pt_in_poly(stand_xy, poly):
                zone_poly = poly
                break
        if zone_poly is not None:
            break
    tx, ty = -uy, ux
    if zone_poly is not None:
        xs, ys = [p[0] for p in zone_poly], [p[1] for p in zone_poly]
        far_x = min(xs) if abs(min(xs)) > abs(max(xs)) else max(xs)
        mid_y = 0.5 * (min(ys) + max(ys))
        anchors = (
            (far_x, mid_y), (0.35 * top_xy[0] + 0.65 * far_x, mid_y),
            (sum(xs) / len(xs), sum(ys) / len(ys)), (0.5 * (min(xs) + max(xs)), mid_y),
            (top_xy[0] - ux, top_xy[1] - uy), (top_xy[0] - ux + 0.6 * tx, top_xy[1] - uy + 0.6 * ty),
            (top_xy[0] - ux - 0.6 * tx, top_xy[1] - uy - 0.6 * ty),
        )
        dirs = [((ax - top_xy[0]) / dn, (ay - top_xy[1]) / dn) for ax, ay in anchors if (dn := hypot(ax - top_xy[0], ay - top_xy[1])) > 1e-4]
        for w_margin in (0.25, 0.12):
            for dist in (1.65, 1.75, 1.55, 1.85, 1.45, 1.25):
                for dx, dy in dirs:
                    rx, ry = top_xy[0] + dx * dist, top_xy[1] + dy * dist
                    if not _pt_in_poly((rx, ry), zone_poly) or _poly_edge_dist((rx, ry), zone_poly) < 0.35:
                        continue
                    if all(
                        _pt_in_poly((w := (rx - ux * 0.42 + tx * lat, ry - uy * 0.42 + ty * lat)), zone_poly)
                        and _poly_edge_dist(w, zone_poly) >= w_margin
                        for lat in (-0.28, 0.0, 0.28)
                    ):
                        return (round(rx, 3), round(ry, 3), 0.06)
    return (round(top_xy[0] - ux * 0.72, 3), round(top_xy[1] - uy * 0.72, 3), 0.06)


def _place_is_on_field(place, field, boundary: Sequence[tuple[float, float]]) -> bool:
    if getattr(place, "kind", None) is ThingKind.FIELD:
        return True
    if field is None or len(boundary) < 3:
        return False
    bxs = [float(p[0]) for p in boundary]
    bys = [float(p[1]) for p in boundary]
    bx0, bx1, by0, by1 = min(bxs) - 0.20, max(bxs) + 0.20, min(bys) - 0.20, max(bys) + 0.20
    pid = getattr(place, "id", "")
    found_any = False
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.SHAPE or it.of != pid:
            continue
        for pc in getattr(it, "pieces", ()):
            if len(pc.plan) < 3:
                continue
            found_any = True
            xs = [float(p[0]) for p in pc.plan]
            ys = [float(p[1]) for p in pc.plan]
            if not (min(xs) >= bx0 and max(xs) <= bx1 and min(ys) >= by0 and max(ys) <= by1):
                return False
            if not _pt_in_poly((sum(xs) / len(xs), sum(ys) / len(ys)), boundary):
                return False
    return found_any


def intuit_after_score_by_opening(
    season, field, staffed_supplies: Sequence[StaffedSupplySpec],
) -> dict[tuple[str, str], str]:
    """Derive ``afterScore`` (``return`` / ``supply:...`` / ``leave``) from ``Route`` topology and ``field.boundary``."""
    if season is None or not hasattr(season, "of_type"):
        return {}
    boundary = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ())) if field is not None else ()
    person_origins: set[str] = set()
    for rt in season.of_type(Route):
        mover = rt.moved_by
        is_dt_person = (
            (mover.kind is ThingKind.PERSON and getattr(mover, "belongs", None) is not Belonging.SHARED)
            or (mover.kind is ThingKind.GROUPING and any(
                getattr(m, "kind", None) is ThingKind.PERSON and getattr(m, "belongs", None) is not Belonging.SHARED
                for m in getattr(mover, "members", ())
            ))
        )
        if is_dt_person and any(isinstance(unwrap(p), Piece) for p in rt.pieces):
            person_origins.add(unwrap(rt.from_place).id)
            for thr in rt.through:
                person_origins.add(unwrap(thr).id)
    struct_dest: dict[str, object] = {}
    for rt in season.of_type(Route):
        to_p = unwrap(rt.to_place)
        for thr in rt.through:
            struct_dest[unwrap(thr).id] = to_p
        from_p = unwrap(rt.from_place)
        mover = unwrap(rt.moved_by)
        if (
            isinstance(from_p, Thing)
            and from_p.kind in (ThingKind.FIXED_STRUCTURE, ThingKind.MOVING_STRUCTURE)
            and getattr(mover, "kind", None) in (ThingKind.FIXED_STRUCTURE, ThingKind.MOVING_STRUCTURE)
            and from_p.id not in struct_dest
        ):
            struct_dest[from_p.id] = to_p
    for _ in range(2):
        for th in season.of_type(Thing):
            if th.id not in struct_dest:
                for par in getattr(th, "part_of", ()):
                    pid = unwrap(par).id
                    if pid in struct_dest:
                        struct_dest[th.id] = struct_dest[pid]
                        break
    out: dict[tuple[str, str], str] = {}
    for tid, to_p in struct_dest.items():
        if _place_is_on_field(to_p, field, boundary):
            for al in ("BLUE", "RED", "NONE"):
                out[(tid, al)] = "return"
            continue
        recirc = to_p.id in person_origins
        for al in ("BLUE", "RED", "NONE"):
            if recirc:
                sup = next((s for s in staffed_supplies if s.alliance == al), None)
                if sup is not None:
                    out[(tid, al)] = f"supply:{sup.supply_id}"
                    continue
            out[(tid, al)] = "leave"
    return out


def compute_rack_slot_xyz(
    sup: StaffedSupplySpec, k: int, piece_radius_m: float, piece_height_m: float,
) -> tuple[float, float, float]:
    """Place reserve piece ``k`` into a neat off-field vertical stack at ``sup.rack_xyz``."""
    rx, ry, rz = sup.rack_xyz or sup.drop_xyz
    dx, dy = float(sup.chute_dir_xyz[0]), float(sup.chute_dir_xyz[1])
    dn = hypot(dx, dy) or 1.0
    ux, uy = dx / dn, dy / dn
    tx, ty = -uy, ux
    cols, rows, per_stack = 3, 2, 10
    stack_id = k // per_stack
    layer = k % per_stack
    col = (stack_id % cols) - 1
    row = (stack_id // cols) % rows
    step_xy = max(0.22, 2.15 * piece_radius_m)
    step_z = max(0.055, piece_height_m * 1.05)
    px = rx + tx * (col * step_xy) - ux * (row * step_xy)
    py = ry + ty * (col * step_xy) - uy * (row * step_xy)
    pz = max(0.05, rz) + layer * step_z
    return (round(px, 4), round(py, 4), round(pz, 4))

















