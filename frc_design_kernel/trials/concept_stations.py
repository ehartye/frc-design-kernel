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
from .concept_station_physics import append_bounded_station_interior, append_offfield_containment_mjcf


def _vec(values: Sequence[float]) -> str:
    return " ".join(f"{float(v):.6g}" for v in values)


def _point_in_poly(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y = xy
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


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


def _shape_centroid_and_outward(item, boundary: Sequence[tuple[float, float]]) -> tuple[tuple[float, float], tuple[float, float]] | None:
    pts = [(float(p[0]), float(p[1])) for pc in getattr(item, "pieces", ()) for p in pc.plan]
    if not pts:
        return None
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    if len(boundary) >= 3:
        bx, by, _ = _closest_edge_pt((cx, cy), boundary)
        ox, oy = cx - bx, cy - by
        if _point_in_poly((cx, cy), boundary):
            ox, oy = -ox, -oy
        d = hypot(ox, oy)
        if d > 1e-4:
            return (cx, cy), (ox / d, oy / d)
    d = hypot(cx, cy) or 1.0
    return (cx, cy), (cx / d, cy / d)


def _route_person_mover_ids(season) -> set[str]:
    ids: set[str] = set()
    if season is None or not hasattr(season, "of_type"):
        return ids
    for rt in season.of_type(Route):
        mover = rt.moved_by
        if mover.kind is ThingKind.PERSON and getattr(mover, "belongs", None) is not Belonging.SHARED:
            ids.add(mover.id)
        elif mover.kind is ThingKind.GROUPING:
            for m in getattr(mover, "members", ()):
                if getattr(m, "kind", None) is ThingKind.PERSON and getattr(m, "belongs", None) is not Belonging.SHARED:
                    ids.add(m.id)
    return ids


def _person_limits_per_team(season) -> tuple[int, int]:
    coach_max, dhp_max = 1, 3
    if season is None or not hasattr(season, "of_type"):
        return coach_max, dhp_max
    active_movers = _route_person_mover_ids(season)
    group_caps: list[tuple[int, int]] = []
    single_caps: list[int] = []
    for lim in season.of_type(Limit):
        if getattr(lim, "measure", None) is not Measure.COUNT:
            continue
        subj = unwrap(getattr(lim, "subject", None))
        if not isinstance(subj, Thing) or getattr(subj, "belongs", None) is not Belonging.EACH_TEAM:
            continue
        most = getattr(getattr(lim, "most", None), "si", None)
        if most is None or float(most) <= 0:
            continue
        val = int(round(float(most)))
        if subj.kind is ThingKind.PERSON and subj.id not in active_movers:
            single_caps.append(val)
        elif subj.kind is ThingKind.GROUPING:
            mems = [m for m in getattr(subj, "members", ()) if getattr(m, "kind", None) is ThingKind.PERSON]
            m_ids = {m.id for m in mems}
            if mems and (not active_movers or (m_ids & active_movers)) and len(mems) <= 3:
                group_caps.append((len(mems), val))
    if single_caps:
        coach_max = min(single_caps)
    if group_caps:
        group_caps.sort(key=lambda r: (r[0], r[1]))
        dhp_max = group_caps[0][1]
    return max(1, coach_max), max(1, dhp_max)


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


def _item_max_span_m(item) -> float:
    pts = [(float(p[0]), float(p[1])) for pc in getattr(item, "pieces", ()) for p in pc.plan]
    if not pts:
        return 0.0
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return max(max(xs) - min(xs), max(ys) - min(ys))


def _is_perimeter_or_off_field(item, boundary: Sequence[tuple[float, float]]) -> bool:
    if len(boundary) < 3:
        return True
    pts = [(float(p[0]), float(p[1])) for pc in getattr(item, "pieces", ()) for p in pc.plan]
    if not pts:
        return False
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    if not _point_in_poly((cx, cy), boundary):
        return True
    return _closest_edge_pt((cx, cy), boundary)[2] <= 0.45


def _discover_human_station_items(season, field, alliance: Alliance, boundary: Sequence[tuple[float, float]]) -> tuple[list, list]:
    primary_ids = _person_feed_thing_ids(season)
    ds_ids = _driver_station_thing_ids(season)
    off_field_zones = {
        it.of for it in getattr(field, "items", ())
        if it.kind == GeometryKind.SHAPE and it.of.startswith("zone.") and it.alliance == alliance
        and any(len(pc.plan) >= 3 and (not boundary or not _point_in_poly(
            (sum(p[0] for p in pc.plan) / len(pc.plan), sum(p[1] for p in pc.plan) / len(pc.plan)), boundary
        )) for pc in getattr(it, "pieces", ()))
    }
    secondary_ids: set[str] = set()
    if season is not None and hasattr(season, "of_type"):
        for rt in season.of_type(Route):
            if rt.moved_by.kind is ThingKind.ROBOT and any(isinstance(unwrap(p), Piece) for p in rt.pieces):
                if unwrap(rt.to_place).id in off_field_zones:
                    for thr in rt.through:
                        secondary_ids.add(unwrap(thr).id)
    primary, secondary = [], []
    seen_p: set[tuple[str, int]] = set()
    seen_s: set[tuple[str, int]] = set()
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.SHAPE or it.alliance != alliance or not getattr(it, "pieces", ()):
            continue
        if it.of in ds_ids or not _is_perimeter_or_off_field(it, boundary):
            continue
        if not any((float(pc.band[1]) - float(pc.band[0])) >= 0.12 for pc in it.pieces):
            continue
        key = (it.of, int(it.copy))
        if it.of in primary_ids and not it.of.startswith("zone.") and key not in seen_p:
            seen_p.add(key)
            primary.append(it)
        elif it.of in secondary_ids and key not in seen_s:
            seen_s.add(key)
            secondary.append(it)
    dedicated = [it for it in primary if _item_max_span_m(it) <= 5.0]
    if dedicated:
        primary = dedicated
    # Deduplicate overlapping parent/child shapes at the same station copy centroid
    dedup_p: list = []
    for it in primary:
        info = _shape_centroid_and_outward(it, boundary)
        if info is None:
            continue
        if any(
            (o := _shape_centroid_and_outward(prev, boundary)) is not None
            and hypot(info[0][0] - o[0][0], info[0][1] - o[0][1]) < 1.2
            for prev in dedup_p
        ):
            continue
        dedup_p.append(it)
    return dedup_p, secondary


def _driver_station_thing_ids(season) -> set[str]:
    if season is None or not hasattr(season, "of_type"):
        return {"thing.driver-station"}
    ids = {
        th.id for th in season.of_type(Thing)
        if th.kind is ThingKind.FIXED_STRUCTURE and getattr(th, "belongs", None) is Belonging.EACH_TEAM
    }
    return ids or {"thing.driver-station"}


def _station_piece_kind(season, station_of: str) -> str | None:
    if season is None or not hasattr(season, "of_type"):
        return None
    for rt in season.of_type(Route):
        places = {unwrap(rt.from_place).id} | {unwrap(t).id for t in rt.through}
        for t in rt.through:
            for par in getattr(unwrap(t), "part_of", ()):
                places.add(unwrap(par).id)
        if station_of in places:
            for p in rt.pieces:
                up = unwrap(p)
                if isinstance(up, Piece):
                    return up.id
    first_p = next(iter(season.of_type(Piece)), None)
    return first_p.id if first_p is not None else None


def extract_human_mannequins(season, field, robots: Sequence = ()) -> list[dict]:
    """Derive rule-counted static Drive Team & Human Player mannequins from native ``game_model``."""
    if field is None:
        return []
    boundary = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ()))
    coach_max, dhp_max = _person_limits_per_team(season)
    hp_role = resolve_person_role_id(season)
    ds_ids = _driver_station_thing_ids(season)
    mark_lines = _off_field_marking_lines(field, boundary, season)
    out: list[dict] = []

    has_robots = bool(robots)
    for al_name, al_enum in (("BLUE", Alliance.BLUE), ("RED", Alliance.RED)):
        al_cnt = sum(1 for r in robots if str(getattr(r, "alliance", "")).upper() == al_name)
        if has_robots and al_cnt == 0:
            continue
        n_teams = al_cnt or 3
        ds_items = sorted(
            [it for it in getattr(field, "items", ()) if it.kind == GeometryKind.SHAPE and it.alliance == al_enum and it.of in ds_ids],
            key=lambda it: int(it.copy),
        )[:n_teams]
        drivers_per_station = min(2, max(1, dhp_max - 1))
        for ds in ds_items:
            info = _shape_centroid_and_outward(ds, boundary)
            if info is None:
                continue
            (cx, cy), (ox, oy) = info
            tx, ty = -oy, ox
            yaw = round(atan2(-oy, -ox), 4)
            lat_offs = (-0.34, 0.34) if drivers_per_station == 2 else (0.0,)
            for d_i, lat in enumerate(lat_offs):
                px, py = cx + ox * 0.56 + tx * lat, cy + oy * 0.56 + ty * lat
                out.append({
                    "id": f"driver-{al_name.lower()}-{ds.copy}-{d_i + 1}",
                    "alliance": al_name, "role": "driver", "station": f"{ds.of} {al_name.lower()} {ds.copy}",
                    "pos": [round(px, 3), round(py, 3), 0.0], "yawRad": yaw, "heightM": 1.72,
                })
            if coach_max >= 1:
                px, py = cx + ox * 1.02, cy + oy * 1.02
                out.append({
                    "id": f"coach-{al_name.lower()}-{ds.copy}",
                    "alliance": al_name, "role": "coach", "station": f"{ds.of} {al_name.lower()} {ds.copy}",
                    "pos": [round(px, 3), round(py, 3), 0.0], "yawRad": yaw, "heightM": 1.74,
                })

        hp_budget = max(1, n_teams * max(1, dhp_max - drivers_per_station))
        primary, secondary = _discover_human_station_items(season, field, al_enum, boundary)
        stations = primary + secondary
        if not stations:
            continue
        alloc = [0] * len(stations)
        for k in range(hp_budget):
            if k < len(stations):
                alloc[k] += 1
            else:
                alloc[k % max(1, len(primary) or len(stations))] += 1
        hp_idx = 0
        for st_item, count in zip(stations, alloc):
            if count <= 0:
                continue
            info = _shape_centroid_and_outward(st_item, boundary)
            if info is None:
                continue
            (cx, cy), (ox, oy) = info
            tx, ty = -oy, ox
            pts = [(float(p[0]), float(p[1])) for pc in st_item.pieces for p in pc.plan]
            max_out = max((p[0] - cx) * ox + (p[1] - cy) * oy for p in pts)
            stand_out = max_out + 0.42
            yaw = round(atan2(-oy, -ox), 4)
            lats = [((i - 0.5 * (count - 1)) * 0.56) for i in range(count)]
            for lat in lats:
                step_out = stand_out
                px, py = cx + ox * step_out + tx * lat, cy + oy * step_out + ty * lat
                for _ in range(6):
                    if len(boundary) < 3 or not _point_in_poly((px, py), boundary):
                        break
                    step_out += 0.35
                    px, py = cx + ox * step_out + tx * lat, cy + oy * step_out + ty * lat
                if len(boundary) >= 3 and _point_in_poly((px, py), boundary):
                    continue
                if season is not None:
                    px, py = clamp_outside_tape_planes((px, py), field, season, al_enum)
                hp_idx += 1
                hold_xs = [outer_x + 0.18 for lx, _, ly0, ly1, _, outer_x in mark_lines if px * lx > 0.0 and ly0 - 0.5 <= py <= ly1 + 0.5]
                rec = {
                    "id": f"hp-{al_name.lower()}-{hp_idx}",
                    "alliance": al_name, "role": "human_player", "station": f"{st_item.of} {al_name.lower()} {st_item.copy}",
                    "pos": [round(px, 3), round(py, 3), 0.0], "yawRad": yaw, "heightM": 1.72,
                }
                if hp_role:
                    rec["personRole"] = hp_role
                pk = _station_piece_kind(season, st_item.of)
                if pk:
                    rec["pieceKind"] = pk
                if hold_xs:
                    rec["autoHoldX"] = round(max(hold_xs), 3)
                out.append(rec)
    return out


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
    best_chute, best_d = None, 3.5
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
            if d < best_d:
                best_d, best_chute = d, (pts, z0, z1, mc)
    if best_chute is None:
        return None, None, (0.0, 0.0, -1.0), False, 0.84, 1
    pts, z0, z1, mc = best_chute
    b_cx = sum(p[0] for p in boundary) / len(boundary) if boundary else 0.0
    b_cy = sum(p[1] for p in boundary) / len(boundary) if boundary else 0.0
    # Compute chute inward normal perpendicular to its longest wall edge, pointing toward field interior.
    best_edge = (0.0, 0.0, 0.0)
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        elen = hypot(b[0] - a[0], b[1] - a[1])
        if elen > best_edge[0]:
            best_edge = (elen, b[0] - a[0], b[1] - a[1])
    if best_edge[0] > 0.15:
        nx, ny = -best_edge[2] / best_edge[0], best_edge[1] / best_edge[0]
        if (b_cx - mc[0]) * nx + (b_cy - mc[1]) * ny < 0.0:
            nx, ny = -nx, -ny
        ux, uy = nx, ny
    else:
        dx, dy = b_cx - mc[0], b_cy - mc[1]
        hn = hypot(dx, dy) or 1.0
        ux, uy = dx / hn, dy / hn
    tx, ty = -uy, ux
    projs = [(p[0] - mc[0]) * ux + (p[1] - mc[1]) * uy for p in pts]
    lat_projs = [(p[0] - mc[0]) * tx + (p[1] - mc[1]) * ty for p in pts]
    chute_width_m = round(max(0.55, max(lat_projs) - min(lat_projs)), 3)
    chute_slots = max(1, min(3, round(chute_width_m / 0.63)))
    s_out, s_in = min(projs), max(projs)
    top_xy = (mc[0] + ux * (s_out + 0.06), mc[1] + uy * (s_out + 0.06))
    exit_xy = (mc[0] + ux * s_in, mc[1] + uy * s_in)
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
        friction="0.14 0.002 0.001", contype="1", conaffinity="1",
    )
    for s_idx, sign in enumerate((-1.0, 1.0)):
        SubElement(
            world, "geom", name=f"chute_{tag}_rail_{s_idx}", type="box",
            pos=_vec((mx + tx * sign * (half_w + 0.02) + rail_dx,
                      my + ty * sign * (half_w + 0.02) + rail_dy,
                      mz + rail_dz)),
            xyaxes=axes,
            size=_vec((half_len, 0.02, 0.14)),
            contype="1", conaffinity="1",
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
