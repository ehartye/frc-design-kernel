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
        if overlap_fn(mid, dock_yaw, max(0.08, 0.45 * dist), min(hy + 0.04, 0.28), 0.08, 0.45, prepared_obs, tol_m=0.002):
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
