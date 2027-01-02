"""Season-neutral hollow scoring station slides, human chute ramps, and rule-counted mannequins.

Derives all geometry, slide directions, and active Drive Team / Human Player counts directly from
native ``game_model`` ``OPENING``, ``SHAPE``, ``Route``, ``Limit``, and ``ThingKind.PERSON`` rows.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import atan2, cos, degrees, hypot, sin, sqrt
from xml.etree.ElementTree import Element, SubElement

from game_model.field import Piece, Thing
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route
from game_model.rules import Limit
from game_model.scoring import unwrap
from game_model.vocab import Alliance, Belonging, Measure, ThingKind

from .concept_human_routes import clamp_outside_tape_planes, resolve_person_role_id
from .concept_human_transport import compute_rack_slot_xyz, place_rack_in_zone, step_3d_human_transport
from .concept_metrics import StaffedSupplySpec
from ..geometry.polygons import point_in_polygon as _point_in_poly
from .concept_station_physics import append_bounded_station_interior, append_offfield_containment_mjcf


def _vec(values: Sequence[float]) -> str:
    return " ".join(f"{float(v):.6g}" for v in values)

def _off_field_marking_lines(field, boundary: Sequence[tuple[float, float]], season) -> list[tuple[float, float, float, float, float, float]]:
    if field is None or len(boundary) < 3:
        return []
    marking_ids = {
        th.id for th in season.of_type(Thing) if th.kind is ThingKind.MARKING
    } if (season is not None and hasattr(season, "of_type")) else set()
    lines: list[tuple[float, float, float, float, float, float]] = []
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.SHAPE or it.of.startswith("zone.") or (marking_ids and it.of not in marking_ids):
            continue
        for pc in getattr(it, "pieces", ()):
            if float(pc.band[1]) > 0.03 or len(pc.plan) < 3:
                continue
            xs, ys = [float(p[0]) for p in pc.plan], [float(p[1]) for p in pc.plan]
            mx, my = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
            if max(max(xs) - min(xs), max(ys) - min(ys)) >= 2.2 and not _point_in_poly((mx, my), boundary):
                _, _, d_b = _closest_edge_pt((mx, my), boundary)
                if 0.35 <= d_b <= 1.8:
                    lines.append((mx, my, min(ys), max(ys), d_b, max(abs(min(xs)), abs(max(xs)))))
    return lines


def _is_in_auto_restricted_apron(pts_check: Sequence[tuple[float, float]], field, al_enum, boundary: Sequence[tuple[float, float]], season) -> bool:
    lines = _off_field_marking_lines(field, boundary, season)
    if not lines:
        return False
    for z_it in getattr(field, "items", ()):
        if z_it.kind != GeometryKind.SHAPE or not z_it.of.startswith("zone."):
            continue
        for pc in getattr(z_it, "pieces", ()):
            if len(pc.plan) < 3:
                continue
            xs, ys = [float(p[0]) for p in pc.plan], [float(p[1]) for p in pc.plan]
            zx, zy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
            if _point_in_poly((zx, zy), boundary):
                continue
            _, _, d_z = _closest_edge_pt((zx, zy), boundary)
            if not any(abs(zx - lx) <= 1.0 and d_z < d_l - 0.05 and max(min(ys), ly0) < min(max(ys), ly1) - 0.5 for lx, _, ly0, ly1, d_l, _ in lines):
                continue
            cand_pts = list(pts_check) + [(zx, p[1]) for p in pts_check if p[0] * zx > 0.0]
            if any(_point_in_poly(p, pc.plan) for p in cand_pts):
                return True
    return False


def find_chute_and_auto_lock(field, it, al_enum, boundary, centroid_fn, season=None):
    """Derive off-field rack, upper chute mouth, slide vector, AUTO lock, chute width, and slot count."""
    c = centroid_fn(it)
    if c is None or field is None:
        return None, None, (0.0, 0.0, -1.0), False, 0.84, 1
    feed_ids = _person_feed_thing_ids(season)
    it_pcs = getattr(it, "pieces", ()) if getattr(it, "kind", None) == GeometryKind.SHAPE and str(getattr(it, "of", "")).startswith("thing.") else ()
    it_has_tall = any(float(p.band[0]) < 0.45 and float(p.band[1]) >= 1.2 for p in it_pcs)
    it_has_elev = any(0.45 <= float(p.band[0]) < float(p.band[1]) <= 2.40 and (float(p.band[1]) - float(p.band[0])) >= 0.12 for p in it_pcs)
    if it_has_tall and not it_has_elev:
        return None, None, (0.0, 0.0, -1.0), False, 0.84, 1
    candidates: list[tuple[tuple[int, int, float, float], tuple[list[tuple[float, float]], float, float, tuple[float, float]]]] = []
    for cand in getattr(field, "items", ()):
        if cand.kind != GeometryKind.SHAPE or cand.alliance != al_enum or not getattr(cand, "pieces", ()):
            continue
        if feed_ids and cand.of not in feed_ids:
            continue
        for pc in cand.pieces:
            z0, z1 = float(pc.band[0]), float(pc.band[1])
            if not (0.45 <= z0 < z1 <= 2.40) or (z1 - z0) < 0.12 or len(pc.plan) < 3:
                continue
            pts = [(float(p[0]), float(p[1])) for p in pc.plan]
            mc = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            d = hypot(mc[0] - c[0], mc[1] - c[1])
            if d < 3.5:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                span_x = max(xs) - min(xs)
                span_y = max(ys) - min(ys)
                max_span = max(span_x, span_y)
                area_bbox = span_x * span_y
                sort_key = (0 if cand.of == it.of else 1, 0 if max_span >= 0.45 else 1, round(d, 1), -area_bbox)
                candidates.append((sort_key, (pts, z0, z1, mc)))
    if not candidates:
        return None, None, (0.0, 0.0, -1.0), False, 0.84, 1
    _, (pts, z0, z1, mc) = min(candidates, key=lambda row: row[0])
    b_cx = sum(p[0] for p in boundary) / len(boundary) if boundary else 0.0
    b_cy = sum(p[1] for p in boundary) / len(boundary) if boundary else 0.0
    # Compute chute inward axis toward field interior from its principal/longest-edge axes.
    dx_f, dy_f = b_cx - mc[0], b_cy - mc[1]
    fn = hypot(dx_f, dy_f) or 1.0
    fx_u, fy_u = dx_f / fn, dy_f / fn
    best_edge = (0.0, 0.0, 0.0)
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        elen = hypot(b[0] - a[0], b[1] - a[1])
        if elen > best_edge[0]:
            best_edge = (elen, b[0] - a[0], b[1] - a[1])
    if best_edge[0] > 0.15:
        tx_e, ty_e = best_edge[1] / best_edge[0], best_edge[2] / best_edge[0]
        if fx_u * tx_e + fy_u * ty_e < 0.0:
            tx_e, ty_e = -tx_e, -ty_e
        nx_e, ny_e = -best_edge[2] / best_edge[0], best_edge[1] / best_edge[0]
        if fx_u * nx_e + fy_u * ny_e < 0.0:
            nx_e, ny_e = -nx_e, -ny_e
        dot_t = fx_u * tx_e + fy_u * ty_e
        dot_n = fx_u * nx_e + fy_u * ny_e
        if max(dot_t, dot_n) < 0.50:
            ux, uy = fx_u, fy_u
        elif dot_t > dot_n:
            ux, uy = tx_e, ty_e
        else:
            ux, uy = nx_e, ny_e
    else:
        ux, uy = fx_u, fy_u
    tx, ty = -uy, ux
    projs = [(p[0] - mc[0]) * ux + (p[1] - mc[1]) * uy for p in pts]
    lat_projs = [(p[0] - mc[0]) * tx + (p[1] - mc[1]) * ty for p in pts]
    chute_width_m = round(max(0.55, max(lat_projs) - min(lat_projs)), 3)
    chute_slots = max(1, min(3, round(chute_width_m / 0.63)))
    s_out, s_in = min(projs), max(projs)
    s_span = max(0.25, s_in - s_out)
    top_xy = (mc[0] + ux * s_out, mc[1] + uy * s_out)
    exit_xy = (top_xy[0] + ux * s_span, top_xy[1] + uy * s_span)
    z_top = round(z1 + 0.04, 3)
    ddx, ddy, ddz = exit_xy[0] - top_xy[0], exit_xy[1] - top_xy[1], z0 - z_top
    dn = sqrt(ddx * ddx + ddy * ddy + ddz * ddz) or 1.0
    chute_dir = (round(ddx / dn, 4), round(ddy / dn, 4), round(ddz / dn, 4))
    rack_xyz = place_rack_in_zone(top_xy, ux, uy, it, field, al_enum, boundary)
    chute_top = (round(top_xy[0], 3), round(top_xy[1], 3), z_top)
    stand_xy = (top_xy[0] - ux * 0.45, top_xy[1] - uy * 0.45)
    blocked_auto = _is_in_auto_restricted_apron((mc, top_xy, stand_xy), field, al_enum, boundary, season)
    return rack_xyz, chute_top, chute_dir, blocked_auto, chute_width_m, chute_slots


def _slope_xyaxes(ux: float, uy: float, tx: float, ty: float, pitch_rad: float) -> str:
    """Return MuJoCo ``xyaxes`` with local +X pitched downward by ``pitch_rad`` along ``(ux, uy)``."""
    from math import cos, sin
    cp, sp = cos(pitch_rad), sin(pitch_rad)
    return _vec((ux * cp, uy * cp, -sp, tx, ty, 0.0))


def _parent_max_back_s(field, cx: float, cy: float, ux: float, uy: float, z_lo: float, z_hi: float, alliance) -> float | None:
    best: float | None = None
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.SHAPE or not it.of.startswith("thing.") or it.alliance != alliance:
            continue
        low = it.of.lower()
        if any(tok in low for tok in ("wall", "guardrail", "perimeter", "carpet", "tape", "mark")):
            continue
        for pc in getattr(it, "pieces", ()):
            if not pc.plan or float(pc.band[1]) < z_lo - 0.20 or float(pc.band[0]) > z_hi + 0.30:
                continue
            xs, ys = [float(p[0]) for p in pc.plan], [float(p[1]) for p in pc.plan]
            if hypot(0.5 * (min(xs) + max(xs)) - cx, 0.5 * (min(ys) + max(ys)) - cy) > 2.2:
                continue
            s_max = max((float(p[0]) - cx) * ux + (float(p[1]) - cy) * uy for p in pc.plan)
            if s_max > 0.25 and (best is None or s_max < best):
                best = s_max
    return best


def _append_chute_ramp(world: Element, tag: str, sup: StaffedSupplySpec) -> None:
    top = sup.chute_top_xyz
    if top is None:
        return
    dx, dy, dz = sup.chute_dir_xyz
    hn = hypot(dx, dy) or 1.0
    ux, uy = dx / hn, dy / hn
    tx, ty = -uy, ux
    horiz_dist = max(0.32, min(1.05, hypot(sup.drop_xyz[0] - top[0], sup.drop_xyz[1] - top[1]) * 0.72))
    z_drop = max(0.35, min(top[2] - 0.22, top[2] + (dz / hn) * horiz_dist))
    ramp_len = hypot(horiz_dist, top[2] - z_drop)
    is_steep = (abs(float(dz)) / hn) > 1.90
    pitch_rad = atan2(top[2] - z_drop, horiz_dist)
    axes = _slope_xyaxes(ux, uy, tx, ty, pitch_rad)
    half_w = max(0.42, 0.5 * float(getattr(sup, "chute_width_m", 0.84) or 0.84))
    if is_steep:
        cp, sp = cos(pitch_rad), sin(pitch_rad)
        normal_off = 0.095
        mx = top[0] + ux * (0.5 * horiz_dist) - ux * sp * normal_off
        my = top[1] + uy * (0.5 * horiz_dist) - uy * sp * normal_off
        mz = 0.5 * (top[2] + z_drop) - cp * normal_off
        half_len = 0.5 * ramp_len
        rail_dx, rail_dy, rail_dz = ux * sp * 0.12, uy * sp * 0.12, cp * 0.12
    else:
        mx = top[0] + ux * (0.5 * horiz_dist)
        my = top[1] + uy * (0.5 * horiz_dist)
        mz = 0.5 * (top[2] + z_drop) - 0.035
        half_len = 0.5 * ramp_len + 0.05
        rail_dx, rail_dy, rail_dz = 0.0, 0.0, 0.14
    SubElement(
        world, "geom", name=f"chute_{tag}_floor", type="box",
        pos=_vec((mx, my, mz)), xyaxes=axes,
        size=_vec((half_len, half_w, 0.02)),
        friction="0.14 0.002 0.001", contype="0", conaffinity="1",
    )
    for s_idx, sign in enumerate((-1.0, 1.0)):
        SubElement(
            world, "geom", name=f"chute_{tag}_rail_{s_idx}", type="box",
            pos=_vec((mx + tx * sign * (half_w + 0.02) + rail_dx,
                      my + ty * sign * (half_w + 0.02) + rail_dy,
                      mz + rail_dz)),
            xyaxes=axes,
            size=_vec((half_len, 0.02, 0.14)),
            contype="0", conaffinity="1",
        )


def build_station_and_chute_mjcf(world: Element, field, scenario) -> tuple[set[tuple[int, int]], dict[str, tuple[float, float, float]]]:
    """Emit piece-guided station slide tunnels and human chutes; return robot-only piece indices."""
    boundary = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ()))
    robot_only: set[tuple[int, int]] = append_offfield_containment_mjcf(world, field, scenario, boundary)
    trays: dict[str, tuple[float, float, float]] = {}
    if field is None:
        return robot_only, trays

    target_keys: set[str] = set()
    for al in ("BLUE", "RED"):
        for tgt in scenario.alliance_scoring_targets(al):
            if tgt.opening_key:
                target_keys.add(tgt.opening_key)

    tunnel_boxes: list[tuple[float, float, float, float, float]] = []
    for o_idx, it in enumerate(getattr(field, "items", ())):
        if it.kind != GeometryKind.OPENING or not getattr(it, "outline", ()):
            continue
        side = it.alliance.name.lower() if isinstance(it.alliance, Alliance) else "none"
        key = f"{it.of} {side} {it.copy}"
        if key not in target_keys:
            continue
        thr = getattr(it, "through", (0.0, 0.0, 0.0))
        if len(thr) < 3 or abs(float(thr[2])) > 0.5:
            continue
        pts3 = [(float(p[0]), float(p[1]), float(p[2])) for p in it.outline]
        cx = sum(p[0] for p in pts3) / len(pts3)
        cy = sum(p[1] for p in pts3) / len(pts3)
        z_lo, z_hi = min(p[2] for p in pts3), max(p[2] for p in pts3)
        hn = hypot(float(thr[0]), float(thr[1])) or 1.0
        ux, uy = float(thr[0]) / hn, float(thr[1]) / hn
        max_back_s = _parent_max_back_s(field, cx, cy, ux, uy, z_lo, z_hi, it.alliance)
        trays[key] = append_bounded_station_interior(world, f"op_{o_idx}", pts3, (float(thr[0]), float(thr[1]), float(thr[2])), max_back_s)
        rad = min(1.35, (max_back_s or 1.10) + 0.25)
        tunnel_boxes.append((cx + ux * 0.35, cy + uy * 0.35, 0.0, z_hi + 0.55, rad))

    for c_idx, sup in enumerate(getattr(scenario, "staffed_supplies", ())):
        if sup.chute_top_xyz is not None:
            _append_chute_ramp(world, f"{c_idx}", sup)
            cx = 0.5 * (sup.chute_top_xyz[0] + sup.drop_xyz[0])
            cy = 0.5 * (sup.chute_top_xyz[1] + sup.drop_xyz[1])
            half_w = max(0.42, 0.5 * float(getattr(sup, "chute_width_m", 0.84) or 0.84))
            tunnel_boxes.append((cx, cy, 0.22, sup.chute_top_xyz[2] + 0.45, max(1.35, half_w + 0.78)))

    if tunnel_boxes:
        for idx, item in enumerate(getattr(field, "items", ())):
            if item.kind != GeometryKind.SHAPE or not item.of.startswith("thing."):
                continue
            for p_idx, piece in enumerate(item.pieces):
                z0, z1 = float(piece.band[0]), float(piece.band[1])
                if not piece.plan:
                    continue
                xs, ys = [float(p[0]) for p in piece.plan], [float(p[1]) for p in piece.plan]
                px, py = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
                for tcx, tcy, tz0, tz1, rad in tunnel_boxes:
                    if z1 >= tz0 and z0 <= tz1 and hypot(px - tcx, py - tcy) <= rad + 0.5 * max(max(xs) - min(xs), max(ys) - min(ys)):
                        robot_only.add((idx, p_idx))
                        break
    return robot_only, trays


def _closest_edge_pt(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> tuple[float, float, float]:
    px, py = xy
    best_d2, bx, by = float("inf"), px, py
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        cx, cy = poly[(i + 1) % n]
        dx, dy = cx - ax, cy - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        qx, qy = ax + t * dx, ay + t * dy
        d2 = (px - qx) ** 2 + (py - qy) ** 2
        if d2 < best_d2:
            best_d2, bx, by = d2, qx, qy
    return bx, by, sqrt(best_d2)


def _person_feed_thing_ids(season) -> set[str]:
    ids: set[str] = set()
    if season is None or not hasattr(season, "of_type"):
        return ids
    for rt in season.of_type(Route):
        mover = rt.moved_by
        is_dt_person = (
            (mover.kind is ThingKind.PERSON and getattr(mover, "belongs", None) is not Belonging.SHARED)
            or (mover.kind is ThingKind.GROUPING and any(
                getattr(m, "kind", None) is ThingKind.PERSON and getattr(m, "belongs", None) is not Belonging.SHARED
                for m in getattr(mover, "members", ())
            ))
        )
        if not is_dt_person or not any(isinstance(unwrap(p), Piece) for p in rt.pieces):
            continue
        ids.add(unwrap(rt.from_place).id)
        for thr in rt.through:
            u = unwrap(thr)
            ids.add(u.id)
            for par in getattr(u, "part_of", ()):
                pu = unwrap(par)
                if getattr(pu, "kind", None) is not ThingKind.FIELD and getattr(pu, "belongs", None) is not Belonging.SHARED:
                    ids.add(pu.id)
    for th in season.of_type(Thing):
        if th.kind is ThingKind.FIELD or getattr(th, "belongs", None) is Belonging.SHARED:
            continue
        if any(unwrap(p).id in ids for p in getattr(th, "part_of", ())):
            ids.add(th.id)
    return ids

