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
class EndgamePortSpec:
    """Optional endgame climb/latch capability in SI units."""

    enabled: bool = False
    target_key: str = ""
    climb_s: float = 3.0
    reach_height_m: float = 0.74
    climb_periods: tuple[str, ...] = ()
    lift_height_m: float | None = None
    unlatch_after_auto: bool = True
    multi_stage: bool = False
    max_stages: int = 1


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


def endgame_port_from_si(eg: Mapping | None) -> EndgamePortSpec:
    """Build an ``EndgamePortSpec`` from normalized ``Concept.si['endgame']``."""
    if not eg:
        return EndgamePortSpec()
    raw_p = eg.get("periods") or ("TELEOP",)
    periods: list[str] = []
    for p in raw_p:
        up = str(p).strip().upper()
        if up == "BOTH":
            for item in ("AUTO", "TELEOP"):
                if item not in periods:
                    periods.append(item)
        elif up in ("AUTO", "TELEOP") and up not in periods:
            periods.append(up)
    lift_q = eg.get("liftHeight")
    return EndgamePortSpec(
        enabled=True,
        target_key=eg.get("targetKey") or "",
        climb_s=eg["climbTime"].value,
        reach_height_m=eg["reachHeight"].value if eg.get("reachHeight") else 0.74,
        climb_periods=tuple(periods) or ("TELEOP",),
        lift_height_m=float(lift_q.value) if lift_q is not None else None,
        unlatch_after_auto=bool(eg.get("unlatchAfterAuto", True)),
        multi_stage=bool(eg.get("multiStage", False)),
        max_stages=max(1, int(eg.get("maxStages", 1))),
    )


def _expand_thing_ids(row, seen: set[str] | None = None) -> set[str]:
    out = set() if seen is None else seen
    row = unwrap(row)
    if not isinstance(row, Thing) or row.id in out:
        return out
    out.add(row.id)
    if row.kind is ThingKind.GROUPING:
        for mem in getattr(row, "members", ()) or ():
            _expand_thing_ids(mem, out)
    return out


def _award_periods(aw: Award, obs: Observed) -> tuple[str, ...]:
    found: list[str] = []
    for p in tuple(getattr(aw, "during", ()) or ()) + tuple(getattr(obs, "when", ()) or ()):
        ctrl = getattr(p, "control", None)
        pid = getattr(p, "id", "").lower()
        tag = "AUTO" if (ctrl is Control.AUTONOMOUS or "auto" in pid) else "TELEOP"
        if tag not in found:
            found.append(tag)
    return tuple(found) or ("TELEOP",)


def _shape_item_bounds(item) -> tuple[tuple[float, float, float], tuple[tuple[float, float, float], tuple[float, float, float]], tuple[float, float], bool, tuple[tuple[float, float], ...]] | None:
    pts: list[tuple[float, float]] = []
    z_los: list[float] = []
    z_his: list[float] = []
    for pc in getattr(item, "pieces", ()) or ():
        if not getattr(pc, "plan", None):
            continue
        for p in pc.plan:
            pts.append((float(p[0]), float(p[1])))
        z_los.append(float(pc.band[0]))
        z_his.append(float(pc.band[1]))
    if not pts:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    z0, z1 = min(z_los), max(z_his)
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    is_horiz = max(sx, sy) >= 0.30 and max(sx, sy) > 2.0 * max(0.02, sz)
    app_poses: tuple[tuple[float, float], ...] = ()
    if sy >= sx:
        ends = ((round(cx, 4), round(y0, 4), round(cz, 4)), (round(cx, 4), round(y1, 4), round(cz, 4)))
        # Outward fieldward normal perpendicular to the Y bar points toward field center (0, 0).
        nx = -1.0 if cx >= 0.0 else 1.0
        app_xy = (round(cx + nx * 0.55, 4), round(cy, 4))
        if sy >= 0.70:
            lo_y, hi_y = y0 + 0.25, y1 - 0.25
            ys_p = (max(lo_y, min(hi_y, cy - 0.34)), cy, max(lo_y, min(hi_y, cy + 0.34)))
            app_poses = tuple(dict.fromkeys((app_xy[0], round(yv, 4)) for yv in ys_p))
    else:
        ends = ((round(x0, 4), round(cy, 4), round(cz, 4)), (round(x1, 4), round(cy, 4), round(cz, 4)))
        ny = -1.0 if cy >= 0.0 else 1.0
        app_xy = (round(cx, 4), round(cy + ny * 0.55, 4))
        if sx >= 0.70:
            lo_x, hi_x = x0 + 0.25, x1 - 0.25
            xs_p = (max(lo_x, min(hi_x, cx - 0.34)), cx, max(lo_x, min(hi_x, cx + 0.34)))
            app_poses = tuple(dict.fromkeys((round(xv, 4), app_xy[1]) for xv in xs_p))
    return (round(cx, 4), round(cy, 4), round(cz, 4)), ends, app_xy, is_horiz, app_poses


def _zone_min_z(field, zone_id: str, alliance: Alliance) -> float | None:
    if field is None:
        return None
    best: float | None = None
    for item in getattr(field, "items", ()) or ():
        if item.of != zone_id:
            continue
        if isinstance(item.alliance, Alliance) and item.alliance is not alliance:
            continue
        for pc in getattr(item, "pieces", ()) or ():
            z0 = float(pc.band[0])
            if best is None or z0 > best:
                best = z0
    return best


def _excluded_base_top_z(field, thing_ids: set[str], alliance: Alliance) -> float:
    if field is None or not thing_ids:
        return 0.056
    top = 0.056
    for item in getattr(field, "items", ()) or ():
        if item.kind != GeometryKind.SHAPE or item.of not in thing_ids:
            continue
        if isinstance(item.alliance, Alliance) and item.alliance is not alliance:
            continue
        for pc in getattr(item, "pieces", ()) or ():
            z1 = float(pc.band[1])
            if 0.005 <= z1 <= 0.30:
                top = max(top, z1)
    return top


def discover_endgame_targets(season, field) -> dict[str, tuple[EndgameTargetSpec, ...]]:
    """Discover ordered, period- and zone-annotated endgame climb targets from ``season`` and ``field``."""
    if season is None or field is None:
        return {"BLUE": (), "RED": ()}
    climb_awards: list[tuple[Award, Observed, set[str], set[str], list[str], tuple[str, ...], float]] = []
    for aw in season.of_type(Award):
        ach = unwrap(getattr(aw, "achievement", None))
        obs = getattr(ach, "test", None)
        val = getattr(aw, "value", None)
        if not isinstance(obs, Observed) or getattr(ach, "actor", None) is not Actor.ROBOT:
            continue
        if not isinstance(val, Points) or float(val.si) <= 0.0:
            continue
        support_ids: set[str] = set()
        excl_ids: set[str] = set()
        req_zones: list[str] = []
        for cond in obs.conditions:
            if isinstance(cond, Touches):
                t_set = support_ids if cond.touching else excl_ids
                for th in cond.things:
                    _expand_thing_ids(th, t_set)
            elif isinstance(cond, InZone) and cond.test in (ZoneTest.ENTIRELY_IN, ZoneTest.PARTLY_IN):
                part = unwrap(cond.part)
                if role_of(part) == "BUMPERS" or (isinstance(part, Thing) and "bumper" in part.id.lower()):
                    for z in cond.zones:
                        zr = unwrap(z)
                        if getattr(zr, "id", ""):
                            req_zones.append(zr.id)
        if not support_ids:
            continue
        climb_awards.append((aw, obs, support_ids, excl_ids, req_zones, _award_periods(aw, obs), float(val.si)))
    if not climb_awards:
        return {"BLUE": (), "RED": ()}

    out: dict[str, tuple[EndgameTargetSpec, ...]] = {}
    for al_name, al_enum in (("BLUE", Alliance.BLUE), ("RED", Alliance.RED)):
        all_support_ids = {tid for _, _, sids, _, _, _, _ in climb_awards for tid in sids}
        rungs: list[tuple[float, str, tuple[float, float, float], tuple, tuple[float, float], tuple[tuple[float, float], ...]]] = []
        seen_keys: set[str] = set()
        for item in getattr(field, "items", ()) or ():
            if item.kind != GeometryKind.SHAPE or item.of not in all_support_ids:
                continue
            if item.alliance is not al_enum:
                continue
            side = item.alliance.name.lower()
            key = f"{item.of} {side} {item.copy}"
            if key in seen_keys:
                continue
            geom = _shape_item_bounds(item)
            if geom is None or geom[0][2] <= 0.20 or not geom[3]:
                continue
            seen_keys.add(key)
            rungs.append((geom[0][2], key, geom[0], geom[1], geom[2], geom[4]))
        rungs.sort(key=lambda r: (r[0], r[1]))
        if not rungs:
            out[al_name] = ()
            continue

        merged: dict[int, dict] = {}
        for aw, _obs, sids, excl_ids, req_zones, periods, pts in climb_awards:
            req_z: float | None = None
            for zid in req_zones:
                mz = _zone_min_z(field, zid, al_enum)
                if mz is not None:
                    req_z = mz if req_z is None else max(req_z, mz)
            base_clear = _excluded_base_top_z(field, excl_ids, al_enum) + 0.024
            req_bumper_bottom = round(req_z if req_z is not None else max(0.08, base_clear), 4)
            eligible_idxs = [
                i for i, row in enumerate(rungs)
                if row[1].split(" ", 1)[0] in sids and row[0] > req_bumper_bottom + 0.05
            ]
            if not eligible_idxs:
                continue
            r_idx = eligible_idxs[0]
            slot = merged.setdefault(r_idx, {
                "award_ids": [], "periods": [], "points_by_period": {},
                "req_bumper_bottom": req_bumper_bottom,
            })
            if aw.id not in slot["award_ids"]:
                slot["award_ids"].append(aw.id)
            for p in periods:
                if p not in slot["periods"]:
                    slot["periods"].append(p)
                slot["points_by_period"][p] = max(float(slot["points_by_period"].get(p, 0.0)), pts)
            slot["req_bumper_bottom"] = max(slot["req_bumper_bottom"], req_bumper_bottom)

        specs: list[EndgameTargetSpec] = []
        base_reach = round(rungs[0][0], 4)
        for r_idx in sorted(merged):
            rz, rkey, target_xyz, ends_xyz, app_xy, app_poses = rungs[r_idx]
            slot = merged[r_idx]
            req_bb = float(slot["req_bumper_bottom"])
            lift_bottom = 0.12 if req_bb <= 0.15 else round(min(rz - 0.30, max(0.12, req_bb - 0.056 + 0.07)), 4)
            ladder = tuple(rungs[k][1] for k in range(r_idx + 1))
            if r_idx == 0:
                step_reach = base_reach
            else:
                step_reach = round(max(rungs[k][0] - rungs[k - 1][0] for k in range(1, r_idx + 1)), 4)
            specs.append(EndgameTargetSpec(
                alliance=al_name,
                key=rkey,
                approach_xy=app_xy,
                target_xyz=target_xyz,
                ends_xyz=ends_xyz,
                approach_poses_xy=app_poses,
                award_ids=tuple(slot["award_ids"]),
                periods=tuple(slot["periods"]),
                points_by_period=dict(slot["points_by_period"]),
                min_reach_height_m=base_reach,
                step_reach_m=step_reach,
                ladder_keys=ladder,
                required_bumper_bottom_m=req_bb,
                lift_body_bottom_m=lift_bottom,
                level_rank=r_idx + 1,
            ))
        out[al_name] = tuple(specs)
    return out


def target_matches_robot(
    eg: EndgameTargetSpec,
    endgame_spec: EndgamePortSpec,
    phase: str,
    max_height_m: float,
) -> bool:
    """Return True when ``eg`` is eligible for ``endgame_spec`` in ``phase`` under R107 reach caps."""
    if not endgame_spec.enabled:
        return False
    norm_phase = normalize_climb_period(phase)
    if eg.periods:
        eg_periods = tuple(normalize_climb_period(p) for p in eg.periods)
        if norm_phase not in eg_periods:
            return False
    elif eg.award_ids:
        return False
    if endgame_spec.climb_periods:
        port_periods = tuple(str(p).upper() for p in endgame_spec.climb_periods)
        if "BOTH" not in port_periods and norm_phase not in port_periods:
            return False
    n_stages = max(1, len(eg.ladder_keys))
    cap_stages = endgame_spec.max_stages if endgame_spec.multi_stage else 1
    if n_stages > cap_stages:
        return False
    reach_cap = min(max_height_m, endgame_spec.reach_height_m)
    if eg.min_reach_height_m > 0.0 and eg.min_reach_height_m > reach_cap + 1e-6:
        return False
    if eg.step_reach_m > 0.0 and eg.step_reach_m > reach_cap + 1e-6:
        return False
    return True


def effective_climb_duration_s(endgame_spec: EndgamePortSpec, n_stages: int) -> float:
    """Scale total ``climb_s`` proportionally when climbing fewer stages than ``max_stages``."""
    base = max(0.15, float(endgame_spec.climb_s))
    if endgame_spec.multi_stage and endgame_spec.max_stages > 1 and n_stages < endgame_spec.max_stages:
        return max(0.6, base * (max(1, n_stages) / float(endgame_spec.max_stages)))
    return base


def _target_z(target: EndgameTargetSpec) -> float:
    tz = target.target_xyz
    if isinstance(tz, (list, tuple)):
        if len(tz) >= 3 and isinstance(tz[2], (int, float)):
            return float(tz[2])
        if tz and isinstance(tz[0], (list, tuple)) and len(tz[0]) >= 3:
            zs = [float(p[2]) for p in tz if isinstance(p, (list, tuple)) and len(p) >= 3]
            if zs:
                return sum(zs) / len(zs)
    if target.ends_xyz is not None:
        return 0.5 * (float(target.ends_xyz[0][2]) + float(target.ends_xyz[1][2]))
    return 0.72


def resolve_target_ladder(
    target: EndgameTargetSpec,
    all_targets: Sequence[EndgameTargetSpec],
    endgame_spec: EndgamePortSpec,
    max_height_m: float,
) -> tuple[tuple[str, ...], tuple[tuple[tuple[float, float, float], tuple[float, float, float]] | None, ...], tuple[float, ...], tuple[float, ...]]:
    """Build per-stage ``(keys, ends_xyz, rung_zs, hoist_zs)`` preserving ``upright_height_m <= max_height_m``."""
    by_key = {t.key: t for t in all_targets}
    final_hoist = float(endgame_spec.lift_height_m) if endgame_spec.lift_height_m is not None else float(target.lift_body_bottom_m)
    raw_keys = target.ladder_keys if (endgame_spec.multi_stage and len(target.ladder_keys) > 1) else (target.key,)
    keys: list[str] = []
    ends_list: list[tuple[tuple[float, float, float], tuple[float, float, float]] | None] = []
    rung_zs: list[float] = []
    for k in raw_keys:
        t_obj = by_key.get(k)
        if t_obj is None and k == target.key:
            t_obj = target
        keys.append(k)
        if t_obj is not None:
            ends_list.append(t_obj.ends_xyz)
            rung_zs.append(_target_z(t_obj))
        else:
            ends_list.append(target.ends_xyz)
            rung_zs.append(_target_z(target))
    reach_h = min(float(max_height_m), float(endgame_spec.reach_height_m))
    hoist_zs: list[float] = []
    n = len(keys)
    for i in range(n):
        if i == n - 1:
            hoist_zs.append(final_hoist)
        else:
            needed = round(max(0.12, rung_zs[i + 1] - reach_h + 0.06), 4)
            hoist_zs.append(min(final_hoist, needed) if i == n - 2 else needed)
    return tuple(keys), tuple(ends_list), tuple(rung_zs), tuple(hoist_zs)


def compute_climb_stage_progress(
    elapsed_s: float,
    total_climb_s: float,
    stowed_height_m: float,
    max_height_m: float,
    reach_height_m: float,
    rung_zs: Sequence[float],
    hoist_zs: Sequence[float],
) -> tuple[int, float, float, bool]:
    """Compute ``(stage_idx, lift_ext_m, z_off_m, finished)`` for a staged R107-safe climb."""
    n = max(1, len(rung_zs))
    dur = max(0.15, float(total_climb_s))
    stage_dur = dur / n
    raw_idx = min(n - 1, max(0, int(elapsed_s / stage_dur)))
    local_u = min(1.0, max(0.0, (elapsed_s - raw_idx * stage_dur) / stage_dur))
    base_z = 0.0 if raw_idx == 0 else float(hoist_zs[raw_idx - 1])
    goal_z = float(hoist_zs[raw_idx])
    rung_z = float(rung_zs[raw_idx])
    max_lift = max(0.0, min(float(max_height_m), float(reach_height_m)) - float(stowed_height_m))
    req_lift = max(0.0, min(max_lift, rung_z - base_z - float(stowed_height_m) + 0.04))
    if local_u < 0.35:
        lift_ext = req_lift * (local_u / 0.35)
        z_off = base_z
    elif local_u < 0.80:
        f = (local_u - 0.35) / 0.45
        z_off = base_z + (goal_z - base_z) * f
        lift_ext = max(0.0, min(max_lift, req_lift * (1.0 - 0.65 * f)))
    else:
        f = (local_u - 0.80) / 0.20
        z_off = goal_z
        lift_ext = max(0.0, min(max_lift, req_lift * 0.35 * (1.0 - f)))
    return raw_idx, lift_ext, z_off, elapsed_s >= dur - 1e-9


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
    for anc in anchors:
        for i in range(15):
            d = hx + 0.02 + i * 0.02
            cand = (anc[0] + ux * d, anc[1] + uy * d)
            if dock_corridor_clear(cand, dock_yaw, anc, eg, spec, prepared_obs, overlap_fn):
                return cand, dock_yaw, True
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
