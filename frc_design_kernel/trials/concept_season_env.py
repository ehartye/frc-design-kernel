"""Season-neutral field bounds, traversable ramps, obstacle segments, supply staging and initial state helpers."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from math import atan2, ceil, cos, hypot, pi, sin, sqrt

from game_model.field import Piece
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route
from game_model.scoring import unwrap
from game_model.vocab import Alliance, Belonging, Blank, ThingKind

LOW_FLOOR_RAIL_MAX_Z_M = 0.038


def is_platform_fascia_piece(item, piece) -> bool:
    """Return True for thin vertical trim/fascia strips attached to a horizontal stepped platform."""
    pcs = getattr(item, "pieces", ())
    if len(pcs) <= 1 or not getattr(piece, "plan", ()):
        return False
    p_xs = [float(p[0]) for p in piece.plan]
    p_ys = [float(p[1]) for p in piece.plan]
    if min(max(p_xs) - min(p_xs), max(p_ys) - min(p_ys)) > 0.025:
        return False
    best_area = -1.0
    best_pc = None
    for other in pcs:
        plan = getattr(other, "plan", ())
        if len(plan) < 3:
            continue
        xs = [float(p[0]) for p in plan]
        ys = [float(p[1]) for p in plan]
        area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        if area > best_area:
            best_area, best_pc = area, other
    if best_pc is None or best_pc is piece:
        return False
    z0, z1 = float(best_pc.band[0]), float(best_pc.band[1])
    bxs = [float(p[0]) for p in best_pc.plan]
    bys = [float(p[1]) for p in best_pc.plan]
    return (
        z0 <= 0.025
        and 0.04 <= z1 <= 0.75
        and min(max(bxs) - min(bxs), max(bys) - min(bys)) >= 0.45
        and max(max(bxs) - min(bxs), max(bys) - min(bys)) <= 4.5
    )


def resolve_person_route_through_items(season, at_id: str, pid: str, items_by_of: dict[str, list]) -> list:
    """Resolve an off-field/station Supply to field ``Route.through`` items when a person route carries ``pid``."""
    found: list = []
    seen: set[tuple[str, str, int]] = set()
    for rt in season.of_type(Route):
        mover = rt.moved_by
        is_person = mover.kind is ThingKind.PERSON or (
            mover.kind is ThingKind.GROUPING and any(getattr(m, "kind", None) is ThingKind.PERSON for m in getattr(mover, "members", ()))
        )
        if not is_person or unwrap(rt.from_place).id != at_id:
            continue
        to_row = unwrap(rt.to_place)
        if getattr(to_row, "kind", None) is not ThingKind.FIELD and "field" not in getattr(to_row, "id", ""):
            continue
        carries = False
        for pr in rt.pieces:
            up = unwrap(pr)
            if isinstance(up, Piece) and up.id == pid:
                carries = True
                break
            if getattr(up, "kind", None) is ThingKind.GROUPING and any(getattr(m, "id", None) == pid for m in getattr(up, "members", ())):
                carries = True
                break
        if not carries or not rt.through:
            continue
        for thr in rt.through:
            tid = unwrap(thr).id
            if tid == at_id:
                continue
            for it in items_by_of.get(tid, ()):
                if it.kind != GeometryKind.SHAPE or it.of.startswith("zone."):
                    continue
                side = it.alliance.name if isinstance(it.alliance, Alliance) else "NONE"
                key = (it.of, side, int(it.copy))
                if key not in seen:
                    seen.add(key)
                    found.append(it)
    return found

from .concept_human_transport import intuit_after_score_by_opening
from .concept_metrics import StaffedSupplySpec, chute_slot_lateral_offsets
from .concept_prematch_states import (
    initial_fms_assertions as initial_element_and_fms_assertions,
    resolve_prematch_endgame_setup,
)
from .concept_spec import ConceptRobotSpec, OutputPortSpec, StockSeed, face_angle, heading_error, muzzle_reach_m


@dataclass(frozen=True, slots=True)
class TraversableRamp:
    """Interior low-height ramp or bump that a robot with sufficient ground clearance may traverse."""

    key: str
    plan: tuple[tuple[float, float], ...]
    height_m: float
    slope_deg: float = 15.0
    min_clearance_m: float = 0.025
    speed_factor: float = 0.58


def derive_field_bounds_xy(field, fallback: tuple[float, float, float, float] = (-8.0, 8.0, -3.8, 3.8)) -> tuple[float, float, float, float]:
    """Derive planar field bounds from ``field.boundary`` when present."""
    pts = getattr(field, "boundary", ()) if field is not None else ()
    if len(pts) < 3:
        return fallback
    xs = [float(p[0]) for p in pts]
    ys = [float(p[1]) for p in pts]
    if max(xs) - min(xs) < 1.0 or max(ys) - min(ys) < 1.0:
        return fallback
    return (round(min(xs), 4), round(max(xs), 4), round(min(ys), 4), round(max(ys), 4))


def _poly_centroid(plan: Sequence[tuple[float, float]]) -> tuple[float, float]:
    return (sum(p[0] for p in plan) / len(plan), sum(p[1] for p in plan) / len(plan))


def _point_in_poly(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y, inside, n = xy[0], xy[1], False, len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def _dist_pt_seg(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return hypot(px - (ax + t * dx), py - (ay + t * dy))


def _segs_intersect(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float], d: tuple[float, float]) -> bool:
    def _ccw(p, q, r):
        return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])

    o1, o2, o3, o4 = _ccw(a, b, c), _ccw(a, b, d), _ccw(c, d, a), _ccw(c, d, b)
    if (o1 > 1e-9) != (o2 > 1e-9) and (o3 > 1e-9) != (o4 > 1e-9):
        return True
    return False


def is_traversable_ramp_piece(
    item_of: str,
    plan: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    boundary_xy: Sequence[tuple[float, float]] = (),
) -> bool:
    """Return True for interior low-height floor ramps (0.04..0.19 m) that robots can drive over."""
    if z0 > 0.025 or not (0.04 <= z1 <= 0.19) or len(plan) < 3:
        return False
    low = item_of.lower()
    if any(tok in low for tok in ("wall", "guardrail", "perimeter", "station", "carpet", "tape", "mark", "chute", "barrier", "curb")):
        return False
    xs, ys = [p[0] for p in plan], [p[1] for p in plan]
    span_x, span_y = max(xs) - min(xs), max(ys) - min(ys)
    if min(span_x, span_y) < 0.40 or max(span_x, span_y) > 4.5:
        return False
    if len(boundary_xy) >= 3:
        cx, cy = _poly_centroid(plan)
        if not _point_in_poly((cx, cy), boundary_xy):
            return False
        bx = [p[0] for p in boundary_xy]
        by = [p[1] for p in boundary_xy]
        if min(abs(cx - min(bx)), abs(max(bx) - cx)) < 0.35 or min(abs(cy - min(by)), abs(max(by) - cy)) < 0.35:
            return False
    return True


def extract_traversable_ramps(field) -> tuple[TraversableRamp, ...]:
    """Extract interior traversable low ramps from ``field`` geometry."""
    if field is None:
        return ()
    boundary = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ()))
    out: list[TraversableRamp] = []
    for item in getattr(field, "items", ()):
        if item.kind != GeometryKind.SHAPE or not item.of.startswith("thing."):
            continue
        side = item.alliance.name.lower() if isinstance(item.alliance, Alliance) else "none"
        key = f"{item.of} {side} {item.copy}"
        for piece in item.pieces:
            z0, z1 = float(piece.band[0]), float(piece.band[1])
            plan = tuple((float(p[0]), float(p[1])) for p in piece.plan)
            if is_traversable_ramp_piece(item.of, plan, z0, z1, boundary):
                out.append(TraversableRamp(key, plan, z1))
    return tuple(out)


def ramp_surface_at(
    xy: tuple[float, float],
    ramps: Sequence[TraversableRamp],
    clearance_m: float = 0.05,
) -> tuple[float, float, float]:
    """Return ``(z_offset_m, pitch_deg, speed_factor)`` if ``xy`` lies on a traversable ramp."""
    for ramp in ramps:
        if clearance_m < ramp.min_clearance_m:
            continue
        if _point_in_poly(xy, ramp.plan):
            return (ramp.height_m * 0.65, ramp.slope_deg, ramp.speed_factor)
    return (0.0, 0.0, 1.0)


def build_ramp_mjcf_vertices(plan: Sequence[tuple[float, float]], z0: float, z1: float) -> str:
    """Return a 12-vertex crowned convex prism vertex string for a MuJoCo ramp mesh."""
    xs = [float(p[0]) for p in plan]
    ys = [float(p[1]) for p in plan]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    zm = z0 + 0.66 * (z1 - z0)
    if (x1 - x0) <= (y1 - y0):
        cx, hx = 0.5 * (x0 + x1), 0.5 * (x1 - x0)
        prof = ((x0, z0), (cx - 0.46 * hx, zm), (cx - 0.14 * hx, z1), (cx + 0.14 * hx, z1), (cx + 0.46 * hx, zm), (x1, z0))
        verts = [(px, py, pz) for py in (y0, y1) for px, pz in prof]
    else:
        cy, hy = 0.5 * (y0 + y1), 0.5 * (y1 - y0)
        prof = ((y0, z0), (cy - 0.46 * hy, zm), (cy - 0.14 * hy, z1), (cy + 0.14 * hy, z1), (cy + 0.46 * hy, zm), (y1, z0))
        verts = [(px, py, pz) for px in (x0, x1) for py, pz in prof]
    return " ".join(f"{v[0]:.5f} {v[1]:.5f} {v[2]:.5f}" for v in verts)


def segment_crosses_polygons(
    a: tuple[float, float],
    b: tuple[float, float],
    polygons: Sequence,
    z_low: float,
    z_high: float,
    inflate_m: float = 0.0,
) -> bool:
    """Return True when straight segment ``a -> b`` intersects any blocking polygon in XY and Z."""
    for obs in polygons:
        if obs.z0 >= z_high - 0.01 or obs.z1 <= z_low + 0.01:
            continue
        poly = obs.plan
        n = len(poly)
        if n < 3:
            continue
        if _point_in_poly(a, poly) or _point_in_poly(b, poly):
            return True
        mx, my = 0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])
        if _point_in_poly((mx, my), poly):
            return True
        for i in range(n):
            c, d = poly[i], poly[(i + 1) % n]
            if _segs_intersect(a, b, c, d):
                return True
            if inflate_m > 1e-6 and _dist_pt_seg(c[0], c[1], a[0], a[1], b[0], b[1]) < inflate_m:
                return True
    return False


def compute_muzzle_xyz(
    pos: tuple[float, float],
    yaw: float,
    spec: ConceptRobotSpec,
    out: OutputPortSpec,
    target_xy: tuple[float, float] | None = None,
) -> tuple[float, float, float]:
    """Offset release muzzle horizontally by ``muzzle_reach_m(spec)`` along aim direction."""
    if out.has_turret and target_xy is not None:
        ang = atan2(target_xy[1] - pos[1], target_xy[0] - pos[0])
    elif target_xy is not None and not out.fires_while_moving:
        ang = atan2(target_xy[1] - pos[1], target_xy[0] - pos[0])
    else:
        faces = getattr(out, "faces", None) or (out.face,)
        if len(faces) > 1 and target_xy is not None:
            bearing = atan2(target_xy[1] - pos[1], target_xy[0] - pos[0])
            best_f = min(faces, key=lambda f: abs(heading_error(bearing - face_angle(f), yaw)))
        else:
            best_f = faces[0]
        ang = yaw + face_angle(best_f)
    reach = muzzle_reach_m(spec)
    return (pos[0] + reach * cos(ang), pos[1] + reach * sin(ang), out.release_height_m)


def build_staffed_station_specs(
    sup_id: str,
    pid: str,
    count_per: int,
    matched: Sequence,
    field,
    boundary: Sequence[tuple[float, float]],
    polygons: Sequence,
    centroid_fn,
    enclosing_zone_fn,
    push_out_fn,
    season=None,
    route_modes: Sequence[str] | str | None = None,
) -> list[StaffedSupplySpec]:
    """Emit one staffed supply drop per matching station copy, pushed clear of boundary and obstacles."""
    from .concept_stations import find_chute_and_auto_lock

    by_al: dict[str, list] = {}
    for it in matched:
        al = it.alliance.name if isinstance(it.alliance, Alliance) else "BLUE"
        by_al.setdefault(al, []).append(it)
    out: list[StaffedSupplySpec] = []
    base = sup_id.split(".", 1)[-1]
    for al, group in sorted(by_al.items()):
        per_station = max(1, min(60, ceil(count_per / max(1, len(group)))))
        al_enum = Alliance[al] if al in Alliance.__members__ else None
        st_humans = 2 if len(group) == 1 else 1
        for st_idx, it in enumerate(group):
            c = centroid_fn(it)
            if c is None:
                continue
            rack_xyz, chute_top, chute_dir, blocked_auto, chute_width_m, chute_slots = find_chute_and_auto_lock(
                field, it, al_enum, boundary, centroid_fn, season=season,
            )
            slot_drops_xy: tuple[tuple[float, float], ...] = ()
            if chute_top is not None:
                hn = hypot(chute_dir[0], chute_dir[1]) or 1.0
                ux, uy = chute_dir[0] / hn, chute_dir[1] / hn
                tx, ty = -uy, ux
                drop_xy = (chute_top[0] + ux * 0.62, chute_top[1] + uy * 0.62)
                drop_xy, _ = push_out_fn(drop_xy, 0.44, 0.05, 0.75, polygons, boundary)
                slot_pts: list[tuple[float, float]] = []
                for lat in chute_slot_lateral_offsets(chute_width_m, chute_slots):
                    raw_s = (chute_top[0] + ux * 0.62 + tx * lat, chute_top[1] + uy * 0.62 + ty * lat)
                    pushed_s, _ = push_out_fn(raw_s, 0.46, 0.05, 0.75, polygons, boundary)
                    slot_pts.append((round(pushed_s[0], 3), round(pushed_s[1], 3)))
                slot_drops_xy = tuple(slot_pts)
            else:
                if len(boundary) >= 3:
                    best_d, nx, ny = float("inf"), 0.0, 0.0
                    n_b = len(boundary)
                    for i_b in range(n_b):
                        ax, ay = boundary[i_b]
                        bx, by = boundary[(i_b + 1) % n_b]
                        ex, ey = bx - ax, by - ay
                        el2 = ex * ex + ey * ey
                        t_b = 0.0 if el2 < 1e-12 else max(0.0, min(1.0, ((c[0] - ax) * ex + (c[1] - ay) * ey) / el2))
                        qx, qy = ax + t_b * ex, ay + t_b * ey
                        d_b = hypot(c[0] - qx, c[1] - qy)
                        if d_b < best_d:
                            best_d = d_b
                            if d_b > 1e-4:
                                sgn = 1.0 if _point_in_poly(c, boundary) else -1.0
                                nx, ny = sgn * (c[0] - qx) / d_b, sgn * (c[1] - qy) / d_b
                    if hypot(nx, ny) > 0.5:
                        dx, dy = nx, ny
                    else:
                        dx, dy = -c[0], -c[1]
                else:
                    dx, dy = -c[0], -c[1]
                d = hypot(dx, dy) or 1.0
                drop_xy = (c[0] + (dx / d) * 0.55, c[1] + (dy / d) * 0.55)
                drop_xy, _ = push_out_fn(drop_xy, 0.54, 0.05, 0.75, polygons, boundary)
            area = enclosing_zone_fn(field, drop_xy)
            own_tag = f" {al.lower()} "
            opp_tag = " red " if al == "BLUE" else " blue "
            if opp_tag in f" {area} ":
                resolved_area = ""
                for frac in (0.15, 0.30, 0.45, 0.60, 0.75):
                    cand_xy = (drop_xy[0] + (c[0] - drop_xy[0]) * frac, drop_xy[1] + (c[1] - drop_xy[1]) * frac)
                    cand_area = enclosing_zone_fn(field, cand_xy)
                    if own_tag in f" {cand_area} ":
                        resolved_area = cand_area
                        break
                if not resolved_area:
                    for ox, oy in ((0.0, 0.35), (0.0, -0.35), (0.35, 0.0), (-0.35, 0.0)):
                        cand_area = enclosing_zone_fn(field, (drop_xy[0] + ox, drop_xy[1] + oy))
                        if own_tag in f" {cand_area} ":
                            resolved_area = cand_area
                            break
                if not resolved_area:
                    resolved_area = "zone.field none 1"
                area = resolved_area
            sid = f"{base}-{al.lower()}" if len(group) == 1 else f"{base}-{al.lower()}-{st_idx + 1}"
            out.append(StaffedSupplySpec(
                supply_id=sid,
                alliance=al,
                kind=pid,
                count=per_station,
                drop_xyz=(round(drop_xy[0], 3), round(drop_xy[1], 3), 0.12),
                area=area,
                interval_s=(1.65 if st_humans >= 2 else 2.10),
                max_uncollected=3,
                rack_xyz=rack_xyz,
                chute_top_xyz=chute_top,
                chute_dir_xyz=chute_dir,
                blocked_in_auto=blocked_auto,
                station_humans=st_humans,
                chute_width_m=chute_width_m,
                chute_slots=chute_slots,
                slot_drops_xy=slot_drops_xy,
            ))
    if season is not None and field is not None:
        from .concept_human_routes import merge_route_supplies

        return merge_route_supplies(out, season, field, route_modes, polygons, boundary)
    return out


def build_parent_grouped_stock(
    sup_id: str,
    pid: str,
    count_per: int,
    child_items: Sequence,
    field,
    enclosing_zone_fn,
    *,
    owned_piece: bool = False,
) -> list[StockSeed]:
    """Stage pieces around perimeter faces of parent-grouped field structures at elevated child bands."""
    by_al: dict[str, list] = {}
    for it in child_items:
        al = it.alliance.name if isinstance(it.alliance, Alliance) else "NONE"
        by_al.setdefault(al, []).append(it)
    out: list[StockSeed] = []
    base = sup_id.split(".", 1)[-1]
    for al, group in sorted(by_al.items()):
        xs: list[float] = []
        ys: list[float] = []
        elev_zs: list[float] = []
        for it in group:
            for pc in getattr(it, "pieces", ()):
                for pt in pc.plan:
                    xs.append(float(pt[0]))
                    ys.append(float(pt[1]))
                z0, z1 = float(pc.band[0]), float(pc.band[1])
                if 0.85 <= z1 <= 1.45:
                    elev_zs.append(round(0.5 * (max(z0, 0.85) + z1), 3))
        if not xs:
            continue
        cx, cy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
        rad = max(0.45, 0.5 * max(max(xs) - min(xs), max(ys) - min(ys))) + 0.14
        z_levels = sorted({round(z, 2) for z in elev_zs})
        if len(z_levels) >= 2:
            heights = (z_levels[0], z_levels[-1])
        elif len(z_levels) == 1:
            heights = (z_levels[0],)
        else:
            heights = (0.91, 1.31)
        side_tag = al.lower()
        n = max(1, count_per)
        for k in range(n):
            ang = (2.0 * pi * k) / n
            px, py = cx + rad * cos(ang), cy + rad * sin(ang)
            pz = heights[k % len(heights)]
            out.append(StockSeed(
                f"st-{base}-{side_tag}-{k + 1}", pid,
                (round(px, 4), round(py, 4), round(pz, 3)),
                enclosing_zone_fn(field, (px, py)),
                alliance=(al if owned_piece and al in ("BLUE", "RED") else None),
            ))
    return out


def _dist_pt_seg_3d(
    p: tuple[float, float, float],
    a: tuple[float, float, float],
    b: tuple[float, float, float],
) -> float:
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    l2 = dx * dx + dy * dy + dz * dz
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy + (p[2] - a[2]) * dz) / l2))
    return sqrt((p[0] - (a[0] + t * dx)) ** 2 + (p[1] - (a[1] + t * dy)) ** 2 + (p[2] - (a[2] + t * dz)) ** 2)


def _hydrate_one_target_opening(field, tgt, piece_radius_m: float, intuited_after: dict[tuple[str, str], str]):
    if not tgt.opening_key or tgt.opening_normal is not None:
        return tgt, False
    parts = tgt.opening_key.split()
    if not parts:
        return tgt, False
    al_enum = (
        Alliance[parts[1].upper()]
        if len(parts) > 1 and parts[1].upper() in Alliance.__members__
        else Blank.NOT_APPLICABLE
    )
    copy = int(parts[2]) if len(parts) > 2 else 1
    try:
        geo = field.item(parts[0], al_enum, copy)
    except Exception:
        return tgt, False
    thr = getattr(geo, "through", None)
    outline = getattr(geo, "outline", ())
    if not thr or len(thr) < 3 or len(outline) < 3:
        return tgt, False
    tn = sqrt(float(thr[0]) ** 2 + float(thr[1]) ** 2 + float(thr[2]) ** 2)
    if tn < 1e-9:
        return tgt, False
    n_vec = (float(thr[0]) / tn, float(thr[1]) / tn, float(thr[2]) / tn)
    pts3 = [(float(p[0]), float(p[1]), float(p[2])) for p in outline]
    n_pts = len(pts3)
    cx = sum(p[0] for p in pts3) / n_pts
    cy = sum(p[1] for p in pts3) / n_pts
    cz = sum(p[2] for p in pts3) / n_pts
    al_key = tgt.alliance.upper() if tgt.alliance else "NONE"
    after_sc = tgt.after_score or (intuited_after.get((parts[0], al_key), "") if tgt.mode == "ranged" else "")
    if n_vec[2] < -0.5:
        r_in = min(_dist_pt_seg(cx, cy, pts3[i][0], pts3[i][1], pts3[(i + 1) % n_pts][0], pts3[(i + 1) % n_pts][1]) for i in range(n_pts))
        r_out = max(hypot(p[0] - cx, p[1] - cy) for p in pts3)
        return replace(
            tgt,
            opening_normal=n_vec,
            opening_radius_m=round(r_in, 4),
            rim_outer_radius_m=round(r_out + 0.055, 4),
            rim_clearance_m=round(piece_radius_m + 0.085, 4),
            after_score=after_sc,
        ), True
    r_in = max(0.18, min(_dist_pt_seg_3d((cx, cy, cz), pts3[i], pts3[(i + 1) % n_pts]) for i in range(n_pts)))
    hn = hypot(n_vec[0], n_vec[1]) or 1.0
    ux, uy = n_vec[0] / hn, n_vec[1] / hn
    projs = [(p[0] - cx) * ux + (p[1] - cy) * uy for p in pts3]
    half_depth = 0.5 * (max(projs) - min(projs))
    return replace(
        tgt, opening_normal=n_vec, opening_radius_m=round(r_in, 4),
        rim_outer_radius_m=round(half_depth, 4), after_score=after_sc,
    ), True


def hydrate_scoring_target_openings(field, scenario, season=None):
    """Hydrate native ``game_model`` opening normals, rim/aperture radii, and Route-intuited afterScore."""
    if field is None or not scenario.scoring_targets:
        return scenario
    intuited_after = intuit_after_score_by_opening(season, field, getattr(scenario, "staffed_supplies", ()))
    changed = False
    new_map = {}
    for al, raw in scenario.scoring_targets.items():
        if isinstance(raw, (list, tuple)):
            lst = []
            for tgt in raw:
                nt, ch = _hydrate_one_target_opening(field, tgt, scenario.piece_radius_m, intuited_after)
                lst.append(nt)
                changed |= ch
            new_map[al] = tuple(lst)
        else:
            nt, ch = _hydrate_one_target_opening(field, raw, scenario.piece_radius_m, intuited_after)
            new_map[al] = nt
            changed |= ch
    return replace(scenario, scoring_targets=new_map) if changed else scenario
