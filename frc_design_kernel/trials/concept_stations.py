"""Season-neutral hollow scoring station slides, human chute ramps, and rule-counted mannequins.

Derives all geometry, slide directions, and active Drive Team / Human Player counts directly from
native ``game_model`` ``OPENING``, ``SHAPE``, ``Route``, ``Limit``, and ``ThingKind.PERSON`` rows.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import atan2, degrees, hypot, sqrt
from xml.etree.ElementTree import Element, SubElement

from game_model.field import Piece, Thing
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route
from game_model.rules import Limit
from game_model.scoring import unwrap
from game_model.vocab import Alliance, ThingKind

from .concept_metrics import StaffedSupplySpec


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


def _person_limits_per_team(season) -> tuple[int, int]:
    coach_max, dhp_max = 1, 3
    if season is None or not hasattr(season, "of_type"):
        return coach_max, dhp_max
    for lim in season.of_type(Limit):
        subj = unwrap(getattr(lim, "subject", None))
        if not isinstance(subj, Thing):
            continue
        most = getattr(getattr(lim, "most", None), "si", None)
        if most is None or float(most) <= 0:
            continue
        val = int(round(float(most)))
        if subj.kind is ThingKind.PERSON and "coach" in subj.id:
            coach_max = min(coach_max, val)
        elif subj.kind is ThingKind.GROUPING and any(getattr(m, "kind", None) is ThingKind.PERSON for m in getattr(subj, "members", ())):
            m_ids = {getattr(m, "id", "") for m in getattr(subj, "members", ())}
            if any("driver" in m for m in m_ids) and any("human" in m for m in m_ids) and not any("coach" in m or "technician" in m for m in m_ids):
                dhp_max = min(dhp_max, val)
    return max(1, coach_max), max(1, dhp_max)


def _discover_human_station_items(season, field, alliance: Alliance) -> tuple[list, list]:
    primary_ids: set[str] = set()
    secondary_ids: set[str] = set()
    if season is not None and hasattr(season, "of_type"):
        for rt in season.of_type(Route):
            mover = rt.moved_by
            is_person = mover.kind is ThingKind.PERSON or (
                mover.kind is ThingKind.GROUPING and any(getattr(m, "kind", None) is ThingKind.PERSON for m in getattr(mover, "members", ()))
            )
            has_piece = any(isinstance(unwrap(p), Piece) for p in rt.pieces)
            if is_person and has_piece and rt.through:
                for thr in rt.through:
                    primary_ids.add(unwrap(thr).id)
            elif mover.kind is ThingKind.ROBOT and has_piece:
                to_id = unwrap(rt.to_place).id
                if "alliance-area" in to_id or "processor-area" in to_id:
                    for thr in rt.through:
                        secondary_ids.add(unwrap(thr).id)
    primary, secondary = [], []
    seen_p: set[tuple[str, int]] = set()
    seen_s: set[tuple[str, int]] = set()
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.SHAPE or it.alliance != alliance or not getattr(it, "pieces", ()):
            continue
        key = (it.of, int(it.copy))
        if it.of in primary_ids and key not in seen_p:
            seen_p.add(key)
            primary.append(it)
        elif it.of in secondary_ids and key not in seen_s:
            seen_s.add(key)
            secondary.append(it)
    if not primary:
        for it in getattr(field, "items", ()):
            if it.kind == GeometryKind.SHAPE and it.alliance == alliance and getattr(it, "pieces", ()):
                if any(tok in it.of for tok in ("chute", "coral-station", "outpost")) and "tape" not in it.of:
                    key = (it.of, int(it.copy))
                    if key not in seen_p:
                        seen_p.add(key)
                        primary.append(it)
    return primary, secondary


def extract_human_mannequins(season, field, robots: Sequence = ()) -> list[dict]:
    """Derive rule-counted static Drive Team & Human Player mannequins from native ``game_model``."""
    if field is None:
        return []
    boundary = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ()))
    coach_max, dhp_max = _person_limits_per_team(season)
    out: list[dict] = []

    for al_name, al_enum in (("BLUE", Alliance.BLUE), ("RED", Alliance.RED)):
        n_teams = sum(1 for r in robots if str(getattr(r, "alliance", "")).upper() == al_name) or 3
        ds_items = sorted(
            [it for it in getattr(field, "items", ()) if it.kind == GeometryKind.SHAPE and it.alliance == al_enum and it.of == "thing.driver-station"],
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
        primary, secondary = _discover_human_station_items(season, field, al_enum)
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
                hp_idx += 1
                px, py = cx + ox * stand_out + tx * lat, cy + oy * stand_out + ty * lat
                if len(boundary) >= 3 and _point_in_poly((px, py), boundary):
                    px, py = cx + ox * (stand_out + 0.45) + tx * lat, cy + oy * (stand_out + 0.45) + ty * lat
                out.append({
                    "id": f"hp-{al_name.lower()}-{hp_idx}",
                    "alliance": al_name, "role": "human_player", "station": f"{st_item.of} {al_name.lower()} {st_item.copy}",
                    "pos": [round(px, 3), round(py, 3), 0.0], "yawRad": yaw, "heightM": 1.72,
                })
    return out


def find_chute_and_auto_lock(field, it, al_enum, boundary, centroid_fn):
    """Derive off-field rack, upper chute mouth, slide vector, and AUTO starting-line block."""
    c = centroid_fn(it)
    if c is None or field is None:
        return None, None, (0.0, 0.0, -1.0), False
    best_chute, best_d = None, 3.5
    for cand in getattr(field, "items", ()):
        if cand.kind != GeometryKind.SHAPE or cand.alliance != al_enum or not getattr(cand, "pieces", ()):
            continue
        if not any(tok in cand.of for tok in ("chute", "coral-station", "outpost")) or "tape" in cand.of:
            continue
        for pc in cand.pieces:
            z0, z1 = float(pc.band[0]), float(pc.band[1])
            if not (0.55 <= z0 < z1 <= 2.15) or len(pc.plan) < 3:
                continue
            pts = [(float(p[0]), float(p[1])) for p in pc.plan]
            mc = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            d = hypot(mc[0] - c[0], mc[1] - c[1])
            if d < best_d:
                best_d, best_chute = d, (pts, z0, z1, mc)
    if best_chute is None:
        return None, None, (0.0, 0.0, -1.0), False
    pts, z0, z1, mc = best_chute
    b_cx = sum(p[0] for p in boundary) / len(boundary) if boundary else 0.0
    b_cy = sum(p[1] for p in boundary) / len(boundary) if boundary else 0.0
    if len(boundary) >= 3:
        best_in = min(pts, key=lambda p: hypot(p[0] - b_cx, p[1] - b_cy))
        best_out = max(pts, key=lambda p: hypot(p[0] - b_cx, p[1] - b_cy))
        dx, dy = best_in[0] - best_out[0], best_in[1] - best_out[1]
    else:
        dx, dy = -mc[0], -mc[1]
    hn = hypot(dx, dy) or 1.0
    ux, uy = dx / hn, dy / hn
    projs = [(p[0] - mc[0]) * ux + (p[1] - mc[1]) * uy for p in pts]
    s_out, s_in = min(projs), max(projs)
    top_xy = (mc[0] + ux * (s_out + 0.06), mc[1] + uy * (s_out + 0.06))
    exit_xy = (mc[0] + ux * s_in, mc[1] + uy * s_in)
    z_top = round(z1 + 0.04, 3)
    ddx, ddy, ddz = exit_xy[0] - top_xy[0], exit_xy[1] - top_xy[1], z0 - z_top
    dn = sqrt(ddx * ddx + ddy * ddy + ddz * ddz) or 1.0
    chute_dir = (round(ddx / dn, 4), round(ddy / dn, 4), round(ddz / dn, 4))
    rack_xyz = (round(top_xy[0] - ux * 0.72, 3), round(top_xy[1] - uy * 0.72, 3), 0.06)
    chute_top = (round(top_xy[0], 3), round(top_xy[1], 3), z_top)
    blocked_auto = False
    for z_it in getattr(field, "items", ()):
        if z_it.kind != GeometryKind.SHAPE or not z_it.of.startswith("zone.") or "starting-line" not in z_it.of or "front" not in z_it.of:
            continue
        if any(len(pc.plan) >= 3 and (_point_in_poly(mc, pc.plan) or _point_in_poly(top_xy, pc.plan)) for pc in getattr(z_it, "pieces", ())):
            blocked_auto = True
            break
    return rack_xyz, chute_top, chute_dir, blocked_auto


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


def _slope_xyaxes(ux: float, uy: float, tx: float, ty: float, pitch_rad: float) -> str:
    """Return MuJoCo ``xyaxes`` with local +X pitched downward by ``pitch_rad`` along ``(ux, uy)``."""
    from math import cos, sin
    cp, sp = cos(pitch_rad), sin(pitch_rad)
    return _vec((ux * cp, uy * cp, -sp, tx, ty, 0.0))


def _append_opening_slide_tunnel(
    world: Element, tag: str, pts3: Sequence[tuple[float, float, float]], thr: tuple[float, float, float],
    depth_m: float,
) -> tuple[float, float, float]:
    n_pts = len(pts3)
    cx = sum(p[0] for p in pts3) / n_pts
    cy = sum(p[1] for p in pts3) / n_pts
    z_lo = min(p[2] for p in pts3)
    z_hi = max(p[2] for p in pts3)
    hn = hypot(thr[0], thr[1]) or 1.0
    ux, uy = thr[0] / hn, thr[1] / hn
    tx, ty = -uy, ux
    lat_vals = [(p[0] - cx) * tx + (p[1] - cy) * ty for p in pts3]
    fwd_vals = [(p[0] - cx) * ux + (p[1] - cy) * uy for p in pts3]
    half_w = max(0.28, 0.5 * (max(lat_vals) - min(lat_vals)))
    fwd_min, fwd_max = min(fwd_vals), max(fwd_vals)
    run = max(0.50, min(1.35, depth_m))
    z_start = max(0.20, z_lo - 0.14)
    z_tray = max(0.18, z_start - 0.52 * run)
    ramp_len = hypot(run, z_start - z_tray)
    pitch_rad = atan2(z_start - z_tray, run)
    rm_s = fwd_max + 0.5 * run
    rm_z = 0.5 * (z_start + z_tray)
    flat_axes = _slope_xyaxes(ux, uy, tx, ty, 0.0)
    # Sloped internal collector ramp behind the opening mouth (piece-only contype=1)
    SubElement(
        world, "geom", name=f"st_{tag}_ramp", type="box",
        pos=_vec((cx + ux * rm_s, cy + uy * rm_s, rm_z)),
        xyaxes=_slope_xyaxes(ux, uy, tx, ty, pitch_rad),
        size=_vec((0.5 * ramp_len, half_w + 0.06, 0.02)),
        friction="0.14 0.002 0.001", contype="1", conaffinity="1",
    )
    # Upper hood deflector roof with real internal headroom (+0.38m) plus front top cap sealing z_hi..z_hi+0.38
    roof_len = run + max(0.0, fwd_max - fwd_min) + 0.22
    roof_s = fwd_min + 0.5 * roof_len - 0.04
    SubElement(
        world, "geom", name=f"st_{tag}_roof", type="box",
        pos=_vec((cx + ux * roof_s, cy + uy * roof_s, z_hi + 0.36)),
        xyaxes=_slope_xyaxes(ux, uy, tx, ty, 0.20),
        size=_vec((0.5 * roof_len, half_w + 0.14, 0.035)),
        friction="0.16 0.002 0.001", contype="1", conaffinity="1",
    )
    SubElement(
        world, "geom", name=f"st_{tag}_header", type="box",
        pos=_vec((cx + ux * (fwd_min - 0.02), cy + uy * (fwd_min - 0.02), z_hi + 0.22)),
        xyaxes=flat_axes,
        size=_vec((0.03, half_w + 0.14, 0.17)),
        contype="1", conaffinity="1",
    )
    # Left & right side guide walls
    side_z = 0.5 * (z_tray + z_hi + 0.36)
    side_hz = max(0.20, 0.5 * ((z_hi + 0.36) - z_tray))
    for s_idx, sign in enumerate((-1.0, 1.0)):
        SubElement(
            world, "geom", name=f"st_{tag}_side_{s_idx}", type="box",
            pos=_vec((cx + ux * rm_s + tx * sign * (half_w + 0.07), cy + uy * rm_s + ty * sign * (half_w + 0.07), side_z)),
            xyaxes=flat_axes,
            size=_vec((0.5 * (run + max(0.0, fwd_max - fwd_min) + 0.20), 0.025, side_hz)),
            friction="0.16 0.002 0.001", contype="1", conaffinity="1",
        )
    # Rear collector backstop + horizontal tray floor
    back_s = fwd_max + run + 0.18
    SubElement(
        world, "geom", name=f"st_{tag}_tray", type="box",
        pos=_vec((cx + ux * (back_s - 0.09), cy + uy * (back_s - 0.09), z_tray - 0.02)),
        xyaxes=flat_axes,
        size=_vec((0.20, half_w + 0.08, 0.02)),
        friction="0.45 0.005 0.002", contype="1", conaffinity="1",
    )
    SubElement(
        world, "geom", name=f"st_{tag}_back", type="box",
        pos=_vec((cx + ux * (back_s + 0.10), cy + uy * (back_s + 0.10), z_tray + 0.26)),
        xyaxes=flat_axes,
        size=_vec((0.025, half_w + 0.08, 0.32)),
        contype="1", conaffinity="1",
    )
    return (round(cx + ux * (back_s - 0.08), 4), round(cy + uy * (back_s - 0.08), 4), round(z_tray + 0.06, 4))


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
    pitch_rad = atan2(top[2] - z_drop, horiz_dist)
    mx = top[0] + ux * (0.5 * horiz_dist)
    my = top[1] + uy * (0.5 * horiz_dist)
    mz = 0.5 * (top[2] + z_drop) - 0.035
    axes = _slope_xyaxes(ux, uy, tx, ty, pitch_rad)
    SubElement(
        world, "geom", name=f"chute_{tag}_floor", type="box",
        pos=_vec((mx, my, mz)), xyaxes=axes,
        size=_vec((0.5 * ramp_len + 0.05, 0.42, 0.02)),
        friction="0.14 0.002 0.001", contype="1", conaffinity="1",
    )
    for s_idx, sign in enumerate((-1.0, 1.0)):
        SubElement(
            world, "geom", name=f"chute_{tag}_rail_{s_idx}", type="box",
            pos=_vec((mx + tx * sign * 0.43, my + ty * sign * 0.43, mz + 0.14)),
            xyaxes=axes,
            size=_vec((0.5 * ramp_len + 0.05, 0.02, 0.14)),
            contype="1", conaffinity="1",
        )


def build_station_and_chute_mjcf(world: Element, field, scenario) -> tuple[set[tuple[int, int]], dict[str, tuple[float, float, float]]]:
    """Emit piece-guided station slide tunnels and human chutes; return robot-only piece indices."""
    robot_only: set[tuple[int, int]] = set()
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
        depth_m = 1.20 if z_lo >= 1.5 else 0.55
        trays[key] = _append_opening_slide_tunnel(world, f"op_{o_idx}", pts3, (float(thr[0]), float(thr[1]), float(thr[2])), depth_m)
        tunnel_boxes.append((cx, cy, max(0.15, z_lo - 0.85), z_hi + 0.55, depth_m + 0.55))

    for c_idx, sup in enumerate(getattr(scenario, "staffed_supplies", ())):
        if sup.chute_top_xyz is not None:
            _append_chute_ramp(world, f"{c_idx}", sup)
            cx = 0.5 * (sup.chute_top_xyz[0] + sup.drop_xyz[0])
            cy = 0.5 * (sup.chute_top_xyz[1] + sup.drop_xyz[1])
            tunnel_boxes.append((cx, cy, 0.45, sup.chute_top_xyz[2] + 0.45, 1.35))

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


def step_3d_human_transport(
    scenario, model, data, ctx: dict, stock_bids: list[int], t: float, enabled: bool, phase_ctrl: str,
) -> None:
    """Advance real-time human carries from off-field racks/trays into sloped chutes and walks between stations."""
    rack_poses = ctx.setdefault("rack_poses", {})
    walks = ctx.setdefault("human_walks", [])
    if walks:
        rem_w = []
        for w in walks:
            idx, bid = w["idx"], stock_bids[w["idx"]]
            u = (t - w["t0"]) / max(1e-6, w["t1"] - w["t0"])
            if u >= 1.0:
                rack_poses[idx] = w["p1"]
                q = ctx.get("supply_queues", {}).get(w["sup_id"])
                if q is not None:
                    q.append(idx)
            else:
                p0, p1 = w["p0"], w["p1"]
                rack_poses[idx] = (
                    p0[0] + (p1[0] - p0[0]) * u,
                    p0[1] + (p1[1] - p0[1]) * u,
                    max(0.85, p0[2] + (p1[2] - p0[2]) * u),
                )
                rem_w.append(w)
        walks[:] = rem_w

    carries = ctx.setdefault("human_carries", [])
    if carries:
        rem_c = []
        for c in carries:
            idx, bid = c["idx"], stock_bids[c["idx"]]
            u = (t - c["t0"]) / max(1e-6, c["t1"] - c["t0"])
            if u >= 1.0:
                ctx["inactive_idx"].discard(idx)
                rack_poses.pop(idx, None)
                gid = model.body_geomadr[bid]
                model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
                jnt = model.body_jntadr[bid]
                qadr, dadr = model.jnt_qposadr[jnt], model.jnt_dofadr[jnt]
                p1 = c["p1"]
                dx, dy, dz = c["dir_xyz"]
                lat = ctx["rng"].uniform(-0.14, 0.14)
                hn = hypot(dx, dy) or 1.0
                tx, ty = -dy / hn, dx / hn
                data.qpos[qadr:qadr + 3] = [p1[0] + tx * lat, p1[1] + ty * lat, p1[2]]
                data.qpos[qadr + 3:qadr + 7] = [1.0, 0.0, 0.0, 0.0]
                data.qvel[dadr:dadr + 3] = [1.15 * dx, 1.15 * dy, 1.15 * dz]
                data.qvel[dadr + 3:dadr + 6] = 0.0
            else:
                p0, p1 = c["p0"], c["p1"]
                z_arc = p0[2] + (p1[2] - p0[2]) * u + 0.16 * 4.0 * u * (1.0 - u)
                rack_poses[idx] = (
                    p0[0] + (p1[0] - p0[0]) * u,
                    p0[1] + (p1[1] - p0[1]) * u,
                    z_arc,
                )
                rem_c.append(c)
        carries[:] = rem_c

    if not enabled or not scenario.staffed_supplies:
        return
    all_held = {b for d in ctx["drivers"].values() for b in d.held}
    for sup in scenario.staffed_supplies:
        if sup.blocked_in_auto and phase_ctrl == "AUTONOMOUS":
            continue
        q = ctx["supply_queues"].get(sup.supply_id)
        if not q or t + 1e-9 < ctx["supply_next"][sup.supply_id]:
            continue
        active_here = sum(1 for c in carries if c["sup_id"] == sup.supply_id)
        if active_here >= max(1, sup.station_humans):
            continue
        dx, dy, dz = sup.drop_xyz
        waiting = sum(
            1 for idx, seed in enumerate(ctx["all_stock"])
            if idx not in ctx["inactive_idx"] and stock_bids[idx] not in all_held
            and seed.kind == sup.kind and hypot(float(data.xpos[stock_bids[idx]][0]) - dx, float(data.xpos[stock_bids[idx]][1]) - dy) <= 1.05
        )
        if waiting + active_here >= sup.max_uncollected:
            continue
        idx = q.pop() if sup.rack_xyz is not None else q.pop(0)
        bid = stock_bids[idx]
        if sup.chute_top_xyz is not None:
            p0 = rack_poses.get(idx) or sup.rack_xyz or sup.chute_top_xyz
            p1 = sup.chute_top_xyz
            dist = sqrt((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2 + (p1[2] - p0[2]) ** 2)
            carry_s = max(0.55, dist / 1.35)
            carries.append({
                "idx": idx, "sup_id": sup.supply_id, "p0": p0, "p1": p1,
                "t0": t, "t1": t + carry_s, "dir_xyz": sup.chute_dir_xyz,
            })
            ctx["supply_next"][sup.supply_id] = t + max(sup.interval_s / max(1, sup.station_humans), carry_s + 0.55 / max(1, sup.station_humans))
        else:
            ctx["inactive_idx"].discard(idx)
            rack_poses.pop(idx, None)
            gid = model.body_geomadr[bid]
            model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
            qadr = model.jnt_qposadr[model.body_jntadr[bid]]
            dadr = model.jnt_dofadr[model.body_jntadr[bid]]
            data.qpos[qadr:qadr + 3] = [dx + ctx["rng"].uniform(-0.10, 0.10), dy + ctx["rng"].uniform(-0.10, 0.10), dz]
            data.qvel[dadr:dadr + 6] = 0.0
            ctx["supply_next"][sup.supply_id] = t + sup.interval_s
