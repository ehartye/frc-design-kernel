"""Season-neutral endgame target discovery, staged climbing progression, and R107-safe port specs."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from math import hypot

from game_model.field import Thing
from game_model.geometry_types import GeometryKind
from game_model.referee_index import role_of
from game_model.quantities import Points
from game_model.scoring import Award, InZone, Observed, Touches, unwrap
from game_model.vocab import Actor, Alliance, Control, ThingKind, ZoneTest


@dataclass(frozen=True, slots=True)
class EndgameTargetSpec:
    """Season-neutral endgame latch target geometry and award metadata for one alliance."""

    alliance: str
    key: str
    approach_xy: tuple[float, float]
    target_xyz: tuple[float, float, float]
    ends_xyz: tuple[tuple[float, float, float], tuple[float, float, float]] | None = None
    approach_poses_xy: tuple[tuple[float, float], ...] = ()
    award_ids: tuple[str, ...] = ()
    periods: tuple[str, ...] = ()
    points_by_period: dict[str, float] = field(default_factory=dict)
    min_reach_height_m: float = 0.0
    step_reach_m: float = 0.0
    ladder_keys: tuple[str, ...] = ()
    required_bumper_bottom_m: float = 0.07
    lift_body_bottom_m: float = 0.12
    level_rank: int = 1

    @property
    def resolved_poses(self) -> tuple[tuple[float, float], ...]:
        return self.approach_poses_xy if self.approach_poses_xy else (self.approach_xy,)


def normalize_climb_period(phase: str) -> str:
    """Map simulation phase/control names to ``'AUTO'`` or ``'TELEOP'``."""
    up = str(phase or "TELEOP").strip().upper()
    if up in ("AUTO", "AUTONOMOUS"):
        return "AUTO"
    return "TELEOP"



def resolve_award_id_for_climb(target: EndgameTargetSpec | None, period: str) -> str | None:
    """Resolve the matching native ``Award`` id on ``target`` for ``period``."""
    if target is None or not target.award_ids:
        return None
    if len(target.award_ids) == 1:
        return target.award_ids[0]
    norm = normalize_climb_period(period).lower()
    for aid in target.award_ids:
        if norm in aid.lower():
            return aid
    return target.award_ids[0]


def endgame_rung_thing_ids(scenario) -> set[str]:
    """Return all native ``Thing`` id prefixes used as elevated climb rungs in ``scenario``."""
    ids: set[str] = set()
    for al in ("BLUE", "RED"):
        for eg in scenario.alliance_endgame_targets(al):
            if eg.key:
                ids.add(eg.key.split(" ", 1)[0])
            for lk in getattr(eg, "ladder_keys", ()) or ():
                if lk:
                    ids.add(lk.split(" ", 1)[0])
    return ids


def apply_endgame_rung_collision_masks(model, field, scenario) -> None:
    """Disable robot-vs-rung contact on elevated climb rungs so vertical hoisting does not snag."""
    if field is None or model is None:
        return
    rung_ids = endgame_rung_thing_ids(scenario)
    if not rung_ids:
        return
    for idx, item in enumerate(getattr(field, "items", ()) or ()):
        if item.kind != GeometryKind.SHAPE or item.of not in rung_ids:
            continue
        for p_idx, piece in enumerate(getattr(item, "pieces", ()) or ()):
            if float(piece.band[0]) <= 0.25:
                continue
            gname = f"field_{idx}_{p_idx}"
            try:
                gid = model.geom(gname).id
            except KeyError:
                continue
            model.geom_contype[gid] = 0
            model.geom_conaffinity[gid] = 0


def active_partner_endgame_xys(
    rid: str,
    alliance: str,
    robots: Sequence,
    meta: Mapping[str, Mapping],
    active_actions: Mapping[str, str],
    latched_ids: set[str],
    agents_now: Mapping,
) -> tuple[tuple[float, float], ...]:
    """Return claimed/approaching teammate dock poses so two robots pick distinct wide-rung slots."""
    out: list[tuple[float, float]] = []
    for r in robots:
        if r.id == rid or r.alliance != alliance:
            continue
        act = active_actions.get(r.id, "")
        if r.id in latched_ids or act == "climb":
            ag = agents_now.get(r.id)
            if ag is not None:
                out.append((float(ag.x_m), float(ag.y_m)))
        elif act == "drive_to_endgame" and r.id < rid:
            pose = (meta.get(r.id) or {}).get("endgame_pose")
            if pose is not None:
                out.append((float(pose[0]), float(pose[1])))
    return tuple(out)


def dock_steering_agents(rid: str, pos: tuple[float, float], dec, coords: Mapping[str, tuple[float, float]], agents_now: Mapping) -> tuple[object, list]:
    """Tighten traffic repulsion radius during final endgame docking into adjacent wide-rung slots."""
    me = agents_now[rid]
    others = [a for k, a in agents_now.items() if k != rid]
    if getattr(dec, "action", "") == "drive_to_endgame" and getattr(dec, "goal_id", None) in coords:
        gx, gy = coords[dec.goal_id]
        if hypot(gx - pos[0], gy - pos[1]) <= 1.8:
            me = replace(me, radius_m=min(me.radius_m, 0.28))
            others = [replace(a, radius_m=min(a.radius_m, 0.28)) for a in others]
    return me, others


def dock_corridor_clear(cand_xy: tuple[float, float], dock_yaw: float, anchor_xy: tuple[float, float], eg: EndgameTargetSpec, spec, prepared_obs: Sequence, overlap_fn=None) -> bool:
    """Return True when ``cand_xy`` and its hook corridor clear vertical obstacles above floor plates."""
    if not prepared_obs or overlap_fn is None:
        return True
    hx, hy, top = 0.5 * spec.bumper_x_m, 0.5 * spec.bumper_y_m, max(spec.stowed_height_m, spec.endgame.reach_height_m) + 0.22
    if overlap_fn(cand_xy, dock_yaw, hx + 0.008, hy + 0.008, 0.08, top, prepared_obs, tol_m=0.002):
        return False
    dist = hypot(anchor_xy[0] - cand_xy[0], anchor_xy[1] - cand_xy[1])
    if dist > 0.06:
        mid = (0.5 * (cand_xy[0] + anchor_xy[0]), 0.5 * (cand_xy[1] + anchor_xy[1]))
        corridor_obs = tuple(o for o in prepared_obs if getattr(o, "key", "") != eg.key) if eg.ends_xyz is None else prepared_obs
        if corridor_obs and overlap_fn(mid, dock_yaw, max(0.08, 0.45 * dist), min(hy + 0.04, 0.28), 0.08, 0.45, corridor_obs, tol_m=0.002):
            return False
    return True


def resolve_endgame_dock_clear(pose_xy: tuple[float, float], eg: EndgameTargetSpec, spec, prepared_obs: Sequence = (), overlap_fn=None) -> tuple[tuple[float, float], float, bool]:
    """Find a collision-free rung docking pose within physical hook reach (d <= hx + 0.30 m)."""
    from math import atan2

    if eg.ends_xyz is not None:
        ax, ay, bx, by = float(eg.ends_xyz[0][0]), float(eg.ends_xyz[0][1]), float(eg.ends_xyz[1][0]), float(eg.ends_xyz[1][1])
        dx, dy, l2 = bx - ax, by - ay, (bx - ax) ** 2 + (by - ay) ** 2
        s = 0.5 if l2 < 1e-9 else max(0.18, min(0.82, ((pose_xy[0] - ax) * dx + (pose_xy[1] - ay) * dy) / l2))
        anchor_xy = (ax + s * dx, ay + s * dy)
    elif isinstance(eg.target_xyz, (list, tuple)) and len(eg.target_xyz) >= 2 and isinstance(eg.target_xyz[0], (int, float)):
        anchor_xy = (float(eg.target_xyz[0]), float(eg.target_xyz[1]))
    else:
        anchor_xy = (float(pose_xy[0]), float(pose_xy[1]))
    vx, vy = float(pose_xy[0]) - anchor_xy[0], float(pose_xy[1]) - anchor_xy[1]
    vn = hypot(vx, vy)
    ux, uy = (vx / vn, vy / vn) if vn > 1e-3 else ((-1.0, 0.0) if eg.alliance.upper() == "BLUE" else (1.0, 0.0))
    dock_yaw, hx, raw_xy = atan2(-uy, -ux), 0.5 * spec.bumper_x_m, (float(pose_xy[0]), float(pose_xy[1]))
    if (eg.ends_xyz is None or hypot(raw_xy[0] - anchor_xy[0], raw_xy[1] - anchor_xy[1]) <= hx + 0.30) and dock_corridor_clear(raw_xy, dock_yaw, anchor_xy, eg, spec, prepared_obs, overlap_fn):
        return raw_xy, dock_yaw, True
    if eg.ends_xyz is None:
        for step in range(1, 20):
            cand = (raw_xy[0] + ux * (step * 0.02), raw_xy[1] + uy * (step * 0.02))
            if dock_corridor_clear(cand, dock_yaw, anchor_xy, eg, spec, prepared_obs, overlap_fn):
                return cand, dock_yaw, True
        return raw_xy, dock_yaw, False
    anchors = [anchor_xy] + ([(ax + t * dx, ay + t * dy) for t in (0.50, 0.35, 0.65, 0.25, 0.75)] if eg.ends_xyz is not None else [])
    for sgn in (1.0, -1.0):
        dux, duy = ux * sgn, uy * sgn
        dyaw = atan2(-duy, -dux)
        for anc in anchors:
            for i in range(15):
                d = hx + 0.02 + i * 0.02
                cand = (anc[0] + dux * d, anc[1] + duy * d)
                if dock_corridor_clear(cand, dyaw, anc, eg, spec, prepared_obs, overlap_fn):
                    return cand, dyaw, True
    return (anchor_xy[0] + ux * (hx + 0.14), anchor_xy[1] + uy * (hx + 0.14)), dock_yaw, False


def rung_servo_delta(root_xy: tuple[float, float], ends, bumper_x_m: float) -> tuple[float, float]:
    """Compute bounded XY nudge toward physical rung-engagement stand-off while snapping."""
    ax, ay, bx, by = float(ends[0][0]), float(ends[0][1]), float(ends[1][0]), float(ends[1][1])
    dx, dy, l2 = bx - ax, by - ay, (bx - ax) ** 2 + (by - ay) ** 2
    s0 = 0.5 if l2 < 1e-9 else max(0.18, min(0.82, ((root_xy[0] - ax) * dx + (root_xy[1] - ay) * dy) / l2))
    vx, vy = root_xy[0] - (ax + s0 * dx), root_xy[1] - (ay + s0 * dy)
    d_r, want = hypot(vx, vy), 0.5 * bumper_x_m + 0.12
    if want + 0.02 < d_r < 1.05:
        step = min(0.08, d_r - want)
        return -(vx / d_r) * step, -(vy / d_r) * step
    return 0.0, 0.0


def endgame_target_rank(
    eg: EndgameTargetSpec,
    preferred_key: str,
    phase: str,
    travel_s: float,
    crowded: bool,
    cooling_keys: Sequence[str] = (),
    is_mid: bool = False,
) -> tuple:
    """Rank an eligible endgame target preferring ``preferred_key`` else highest points for ``phase``."""
    norm = normalize_climb_period(phase)
    pts = float(eg.points_by_period.get(norm, max(eg.points_by_period.values(), default=10.0)))
    pref_miss = 0 if (not preferred_key or eg.key == preferred_key) else 1
    return (
        1 if f"endgame:{eg.key}" in cooling_keys else 0,
        pref_miss,
        1 if crowded else 0,
        1 if is_mid else 0,
        -pts,
        travel_s,
        eg.key,
    )


def elevated_lift_for_target(spec, eg_tgt) -> float:
    """Return vertical chassis lift available for co-located ``place`` while latched on ``eg_tgt``."""
    lift_bot = float(getattr(eg_tgt, "lift_body_bottom_m", 0.0) or 0.0)
    reach = float(getattr(getattr(spec, "endgame", None), "reach_height_m", 0.0) or 0.0)
    return max(lift_bot, reach * 0.75)


def has_elevated_only_place_port(spec) -> bool:
    """Return True when any ``place`` port reaches above floor-reachable ``spec.max_height_m + 0.18``."""
    max_h = float(getattr(spec, "max_height_m", 0.0) or 0.0)
    return any(
        getattr(o, "kind", None) == "place" and float(getattr(o, "place_height_max_m", 0.0)) > max_h + 0.18
        for o in getattr(spec, "outputs", ())
    )


def find_post_climb_place_target(
    entry,
    scenario,
    pos_xy: tuple[float, float],
    elevated_lift_m: float,
    placements,
    held_kind: str | None,
    compatible_fn,
):
    """Return nearest available co-located ``(target, output_port)`` reachable while latched."""
    rx, ry = float(pos_xy[0]), float(pos_xy[1])
    occupied = getattr(placements, "occupied", {}) if placements is not None else {}
    occ_supports = set(getattr(placements, "piece_support", {}).values()) if placements is not None else set()
    valid_supports = (
        getattr(placements, "shape_keys", None)
        if (placements is not None and getattr(placements, "field", None) is not None)
        else None
    )
    best = None
    for tgt in scenario.alliance_scoring_targets(entry.alliance):
        if tgt.mode != "place":
            continue
        tid = tgt.resolved_id
        if tgt.max_pieces is not None and occupied.get(tid, 0) >= tgt.max_pieces:
            continue
        sup_key = getattr(tgt, "support_key", "")
        if sup_key:
            if sup_key in occ_supports:
                continue
            if valid_supports is not None and sup_key not in valid_supports:
                continue
        out = compatible_fn(entry, tgt, held_kind, elevated_lift_m=elevated_lift_m)
        if out is None:
            continue
        dist = hypot(float(tgt.center_xyz[0]) - rx, float(tgt.center_xyz[1]) - ry)
        standoff = float(getattr(out, "stand_off_max_m", 0.25))
        max_reach = max(0.90, float(entry.spec.frame_x_m) * 0.5 + standoff + 0.50)
        if dist > max_reach:
            continue
        key = (dist, -float(tgt.priority), tid)
        if best is None or key < best[0]:
            best = (key, tgt, out)
    return (best[1], best[2]) if best is not None else None


def _pt_in_poly_xy_dock(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y, inside, n = float(xy[0]), float(xy[1]), False, len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def primary_item_pieces(item, item_pieces_fn) -> tuple:
    """Return the largest-plan-area piece when a multi-piece ``SHAPE`` includes thin fascia trim."""
    pcs = list(item_pieces_fn(item))
    if len(pcs) <= 1:
        return tuple(pcs)
    best, best_area = None, -1.0
    for pc in pcs:
        plan = getattr(pc, "plan", None)
        if not plan or len(plan) < 3:
            continue
        xs, ys = [float(p[0]) for p in plan], [float(p[1]) for p in plan]
        area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        if area > best_area:
            best, best_area = pc, area
    return (best,) if best is not None else tuple(pcs)


def stepped_platform_geom(item, item_pieces_fn) -> tuple[tuple[float, float, float], tuple[float, float], tuple[tuple[float, float], ...], float] | None:
    """Return ``(center_xyz, approach_xy, approach_poses, z_top)`` for a horizontal floor-step platform."""
    pcs = primary_item_pieces(item, item_pieces_fn)
    if not pcs:
        return None
    pc = pcs[0]
    plan = tuple((float(p[0]), float(p[1])) for p in getattr(pc, "plan", ()) or ())
    if len(plan) < 3:
        return None
    z0, z1 = float(pc.band[0]), float(pc.band[1])
    xs, ys = [p[0] for p in plan], [p[1] for p in plan]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    sx, sy = x1 - x0, y1 - y0
    if z0 > 0.025 or not (0.04 <= z1 <= 0.75) or min(sx, sy) < 0.45 or max(sx, sy) > 4.5:
        return None
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    nx = -1.0 if cx >= 0.0 else 1.0
    app_xy = (round((x0 + nx * 0.45) if nx < 0.0 else (x1 + nx * 0.45), 4), round(cy, 4))
    return (round(cx, 4), round(cy, 4), round(z1, 4)), app_xy, (app_xy,), round(z1, 4)


def zone_contains_xy(field, zone_id: str, alliance: Alliance, xy: tuple[float, float]) -> bool:
    """Return True when ``xy`` lies inside any planar piece of ``zone_id`` for ``alliance``."""
    if field is None:
        return False
    for item in getattr(field, "items", ()) or ():
        if item.of != zone_id:
            continue
        if isinstance(item.alliance, Alliance) and item.alliance is not alliance:
            continue
        for pc in getattr(item, "pieces", ()) or ():
            plan = tuple((float(p[0]), float(p[1])) for p in getattr(pc, "plan", ()) or ())
            if len(plan) >= 3 and _pt_in_poly_xy_dock(xy, plan):
                return True
    return False


def resolve_start_platform_for_pose(
    park_platforms: Mapping[str, Sequence[dict]] | None,
    alliance: str,
    pos_xy: tuple[float, float],
) -> tuple[str, float] | None:
    """Return ``(platform_key, z_top_m)`` when ``pos_xy`` starts on an elevated platform."""
    if not park_platforms:
        return None
    hits = [
        (float(p["z_top"]), str(p["key"]))
        for p in park_platforms.get(str(alliance).upper(), ())
        if float(p["z_top"]) >= 0.03 and _pt_in_poly_xy_dock(pos_xy, p["plan"])
    ]
    if not hits:
        return None
    hits.sort(reverse=True)
    return hits[0][1], hits[0][0]


def _contiguous_exit_span_x(
    plats: Sequence[dict],
    start_plat: dict,
    dir_x: float,
) -> tuple[float, float, float, float]:
    """Expand ``start_plat`` along ``dir_x`` across connected lower stepped aprons."""
    s_xs = [float(p[0]) for p in start_plat["plan"]]
    s_ys = [float(p[1]) for p in start_plat["plan"]]
    x_lo, x_hi = min(s_xs), max(s_xs)
    sy0, sy1 = min(s_ys), max(s_ys)
    ap_y0, ap_y1 = sy0, sy1
    s_top = float(start_plat["z_top"])
    used = {str(start_plat.get("key", ""))}
    changed = True
    while changed:
        changed = False
        for other in plats:
            ok = str(other.get("key", ""))
            if ok in used:
                continue
            oz = float(other["z_top"])
            if not (0.02 <= oz <= s_top + 0.01):
                continue
            oxs = [float(p[0]) for p in other["plan"]]
            oys = [float(p[1]) for p in other["plan"]]
            ox0, ox1, oy0, oy1 = min(oxs), max(oxs), min(oys), max(oys)
            if oy0 > sy1 + 0.02 or oy1 < sy0 - 0.02:
                continue
            if ox0 <= x_hi + 0.15 and ox1 >= x_lo - 0.15:
                x_lo, x_hi = min(x_lo, ox0), max(x_hi, ox1)
                ap_y0, ap_y1 = min(ap_y0, oy0), max(ap_y1, oy1)
                used.add(ok)
                changed = True
    return (x_lo, x_hi, ap_y0, ap_y1) if dir_x < 0.0 else (x_hi, x_lo, ap_y0, ap_y1)


def elevated_start_exit_xy(
    park_platforms: Mapping[str, Sequence[dict]] | None,
    alliance: str,
    start_xy: tuple[float, float],
    pos_xy: tuple[float, float],
    *,
    exit_margin_m: float = 0.55,
) -> tuple[float, float] | None:
    """Return a straight-ahead exit point until a robot clears an elevated start deck and any connected lower apron."""
    if not park_platforms:
        return None
    plats = park_platforms.get(str(alliance).upper(), ())
    starts = [
        p for p in plats
        if float(p["z_top"]) >= 0.10 and _pt_in_poly_xy_dock(start_xy, p["plan"])
    ]
    if not starts:
        return None
    plat = max(starts, key=lambda p: float(p["z_top"]))
    xs = [float(p[0]) for p in plat["plan"]]
    cx = 0.5 * (min(xs) + max(xs))
    dir_x = -1.0 if cx >= 0.0 else 1.0
    x_front, x_back, ap_y0, ap_y1 = _contiguous_exit_span_x(plats, plat, dir_x)
    margin = max(0.15, float(exit_margin_m))
    in_y = ap_y0 - 0.05 <= pos_xy[1] <= ap_y1 + 0.05
    if dir_x < 0.0:
        if x_front - margin <= pos_xy[0] <= x_back + 0.15 and in_y:
            return (x_front - margin - 0.35, float(plat["center_xy"][1]))
    elif x_back - 0.15 <= pos_xy[0] <= x_front + margin and in_y:
        return (x_front + margin + 0.35, float(plat["center_xy"][1]))
    return None


def consume_start_exit_xy(
    done_ids: set[str],
    rid: str,
    park_platforms: Mapping[str, Sequence[dict]] | None,
    alliance: str,
    start_xy: tuple[float, float],
    pos_xy: tuple[float, float],
    *,
    exit_margin_m: float = 0.55,
    action: str = "",
) -> tuple[float, float] | None:
    """Return one-shot straight-ahead elevated-start exit guidance until cleared once."""
    if rid in done_ids or action in ("drive_to_endgame", "climb"):
        done_ids.add(rid)
        return None
    ex_xy = elevated_start_exit_xy(park_platforms, alliance, start_xy, pos_xy, exit_margin_m=exit_margin_m)
    if ex_xy is None:
        done_ids.add(rid)
    return ex_xy


def build_stepped_platform_spec(field, al_name: str, al_enum: Alliance, key: str, item_of: str, plat_g, expanded_awards, zone_min_z_fn) -> EndgameTargetSpec | None:
    """Build an ``EndgameTargetSpec`` for a zoned stepped platform, or None if no award zone matches."""
    c_xyz, app_xy, app_poses, z_top = plat_g
    z_matches = [
        (aw, periods, pts, req_zones)
        for aw, _obs, allowed_sids, _excl, req_zones, periods, pts in expanded_awards
        if item_of in allowed_sids and req_zones
        and all(zone_contains_xy(field, zid, al_enum, (c_xyz[0], c_xyz[1])) for zid in req_zones)
    ]
    if not z_matches:
        return None
    z_matches.sort(key=lambda m: (-m[2], m[0].id))
    aw_ids = tuple(dict.fromkeys(m[0].id for m in z_matches))
    p_list = tuple(dict.fromkeys(p for m in z_matches for p in m[1]))
    pts_map: dict[str, float] = {}
    req_bb = z_top + 0.056
    for _, pers, pts, rzs in z_matches:
        for p in pers:
            pts_map[p] = max(float(pts_map.get(p, 0.0)), pts)
        for zid in rzs:
            mz = zone_min_z_fn(field, zid, al_enum)
            if mz is not None:
                req_bb = max(req_bb, mz)
    return EndgameTargetSpec(
        alliance=al_name, key=key, approach_xy=app_xy, target_xyz=c_xyz,
        ends_xyz=None, approach_poses_xy=app_poses, award_ids=aw_ids,
        periods=p_list, points_by_period=pts_map,
        min_reach_height_m=round(z_top, 4), step_reach_m=round(z_top, 4),
        ladder_keys=(key,), required_bumper_bottom_m=round(req_bb, 4),
        lift_body_bottom_m=round(z_top, 4), level_rank=1,
    )
