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

from .concept_chutes import (
    _closest_edge_pt, _person_feed_thing_ids,
    _append_chute_ramp, _is_in_auto_restricted_apron, _off_field_marking_lines,
    _parent_max_back_s, _slope_xyaxes, build_station_and_chute_mjcf, find_chute_and_auto_lock,
)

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


