"""Season-neutral endgame target discovery, staged climbing progression, and R107-safe port specs."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from math import hypot

from game_model.field import Thing
from game_model.geometry_types import GeometryKind
from game_model.referee_index import role_of
from game_model.quantities import Points
from game_model.scoring import Achievement, Award, InState, InZone, Measured, Observed, Touches, unwrap
from game_model.vocab import Actor, Alliance, Control, ThingKind, ZoneTest

from .concept_prematch_states import detect_prematch_configurable_things, item_pieces
from .placement_rules import (
    expand_descendant_thing_ids as _expand_descendants,
    expand_thing_ids as _expand_thing_ids,
    is_opening_period_award,
    is_perimeter_wall_id,
)


from .concept_endgame_dock import (
    EndgameTargetSpec, normalize_climb_period,
    active_partner_endgame_xys, apply_endgame_rung_collision_masks, build_stepped_platform_spec,
    dock_corridor_clear, dock_steering_agents, endgame_rung_thing_ids, endgame_target_rank,
    primary_item_pieces, resolve_award_id_for_climb, resolve_endgame_dock_clear,
    resolve_start_platform_for_pose, rung_servo_delta, stepped_platform_geom,
)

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


def _shape_item_bounds(item) -> tuple[tuple[float, float, float], tuple[tuple[float, float, float], tuple[float, float, float]], tuple[float, float], bool, tuple[tuple[float, float], ...]] | None:
    pts: list[tuple[float, float]] = []
    z_los: list[float] = []
    z_his: list[float] = []
    for pc in primary_item_pieces(item, item_pieces):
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
    is_hang = (not is_horiz) and z0 >= 0.05 and sz >= 0.25 and max(sx, sy) >= 0.12
    app_poses: tuple[tuple[float, float], ...] = ()
    if sy >= sx:
        ends = ((round(cx, 4), round(y0, 4), round(cz, 4)), (round(cx, 4), round(y1, 4), round(cz, 4)))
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
    return (round(cx, 4), round(cy, 4), round(cz, 4)), ends, app_xy, (is_horiz or is_hang), app_poses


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
        for pc in item_pieces(item):
            z1 = float(pc.band[1])
            if 0.005 <= z1 <= 0.30:
                top = max(top, z1)
    return top


def _walk_climb_conds(obs, support_ids: set[str], excl_ids: set[str], req_zones: list[str], state_ids: set[str], seen: set[str]) -> None:
    if not isinstance(obs, Observed):
        return
    for cond in obs.conditions:
        if isinstance(cond, Touches):
            t_set = support_ids if cond.touching else excl_ids
            for th in cond.things:
                row = unwrap(th)
                if isinstance(row, Thing):
                    _expand_thing_ids(row, t_set)
                elif isinstance(row, Achievement) and cond.touching:
                    state_ids.add(row.id)
                    if isinstance(row.test, Observed):
                        for inv in row.test.involves:
                            _expand_thing_ids(inv, support_ids)
        elif isinstance(cond, InZone) and cond.test in (ZoneTest.ENTIRELY_IN, ZoneTest.PARTLY_IN):
            part = unwrap(cond.part)
            if role_of(part) == "BUMPERS" or (isinstance(part, Thing) and "bumper" in part.id.lower()):
                for z in cond.zones:
                    zr = unwrap(z)
                    if getattr(zr, "id", ""):
                        req_zones.append(zr.id)
        elif isinstance(cond, InState) and cond.holds:
            st = unwrap(getattr(cond, "state", None))
            if isinstance(st, Achievement) and st.id not in seen:
                seen.add(st.id)
                _walk_climb_conds(st.test, support_ids, excl_ids, req_zones, state_ids, seen)
        elif isinstance(cond, Measured):
            subj = unwrap(getattr(cond, "subject", None))
            if isinstance(subj, Achievement) and subj.id not in seen:
                seen.add(subj.id)
                _walk_climb_conds(subj.test, support_ids, excl_ids, req_zones, state_ids, seen)


def _award_periods(aw: Award, obs: Observed) -> tuple[str, ...]:
    found: list[str] = []
    for p in tuple(getattr(aw, "during", ()) or ()) + tuple(getattr(obs, "when", ()) or ()):
        ctrl = getattr(p, "control", None)
        pid = getattr(p, "id", "").lower()
        tag = "AUTO" if (ctrl is Control.AUTONOMOUS or "auto" in pid) else "TELEOP"
        if tag not in found:
            found.append(tag)
    return tuple(found) or ("TELEOP",)


def _collect_climb_awards(season) -> list[tuple[Award, Observed, set[str], set[str], list[str], tuple[str, ...], float]]:
    climb_awards: list[tuple[Award, Observed, set[str], set[str], list[str], tuple[str, ...], float]] = []
    for aw in season.of_type(Award):
        if is_opening_period_award(aw):
            continue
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
        state_ids: set[str] = set()
        _walk_climb_conds(obs, support_ids, excl_ids, req_zones, state_ids, {ach.id})
        if support_ids:
            climb_awards.append((aw, obs, support_ids, excl_ids, req_zones, _award_periods(aw, obs), float(val.si)))
    return climb_awards


def _cluster_rung_stations(rungs: Sequence[tuple], xy_tol_m: float = 0.55) -> list[list[tuple]]:
    """Group co-located vertical ladder rungs (within ``xy_tol_m``) while keeping parallel copies separate."""
    stations: list[list[tuple]] = []
    for row in sorted(rungs, key=lambda r: (r[2][0], r[2][1], r[0], r[1])):
        cx, cy = row[2][0], row[2][1]
        placed = False
        for grp in stations:
            gx, gy = grp[0][2][0], grp[0][2][1]
            if hypot(cx - gx, cy - gy) <= xy_tol_m:
                grp.append(row)
                placed = True
                break
        if not placed:
            stations.append([row])
    for grp in stations:
        grp.sort(key=lambda r: (r[0], r[1]))
    return stations


def _award_allowed_on_station(aw_id: str, rz: float, tid: str, prematch_by_tid: Mapping[str, dict]) -> bool:
    cfg = prematch_by_tid.get(tid)
    if not cfg or not cfg["has_distinct_pts"] or cfg["z_low"] is None or cfg["z_high"] is None:
        return True
    st_high_pts, st_low_pts = cfg["states"][0], cfg["states"][-1]
    in_high_pts = aw_id in st_high_pts["award_ids"]
    in_low_pts = aw_id in st_low_pts["award_ids"]
    if not (in_high_pts ^ in_low_pts):
        return True
    is_high_z = abs(rz - cfg["z_high"]) < abs(rz - cfg["z_low"])
    return in_low_pts if is_high_z else in_high_pts


def _build_ladder_chain_spec(
    al_name: str, station: list[tuple], r_idx: int, slot: dict, rungs: list[tuple],
) -> EndgameTargetSpec:
    rz, rkey, target_xyz, ends_xyz, app_xy, app_poses = station[r_idx]
    req_bb = float(slot["req_bumper_bottom"])
    lift_bottom = 0.12 if req_bb <= 0.15 else round(min(rz - 0.30, max(0.12, req_bb - 0.056 + 0.07)), 4)
    station_prefix = list(station[:r_idx + 1])
    chain_ids = {row[1].split(" ", 1)[0] for row in station_prefix}
    extra_lower = []
    for excl_tid in slot["excl_ids"]:
        if excl_tid in chain_ids:
            continue
        cands = [r for r in rungs if r[1].split(" ", 1)[0] == excl_tid and r[0] < rz - 0.02]
        if cands:
            nearest = min(cands, key=lambda r: hypot(r[2][0] - target_xyz[0], r[2][1] - target_xyz[1]))
            extra_lower.append(nearest)
            chain_ids.add(excl_tid)
    chain = sorted([*station_prefix, *extra_lower], key=lambda r: (r[0], r[1]))
    ladder = tuple(r[1] for r in chain)
    base_reach = round(chain[0][0], 4)
    step_reach = (
        base_reach if len(chain) == 1
        else round(
            max(
                hypot(
                    hypot(chain[k][2][0] - chain[k - 1][2][0], chain[k][2][1] - chain[k - 1][2][1]),
                    chain[k][0] - chain[k - 1][0],
                )
                for k in range(1, len(chain))
            ),
            4,
        )
    )
    return EndgameTargetSpec(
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
        level_rank=len(chain),
    )


def _merge_station_awards(
    field, al_enum: Alliance, station: list[tuple], climb_awards: list[tuple], prematch_by_tid: Mapping[str, dict],
    season=None,
) -> dict[int, dict]:
    merged: dict[int, dict] = {}
    for aw, _obs, sids, excl_ids, req_zones, periods, pts in climb_awards:
        exp_sids = _expand_descendants(season, sids)
        exp_excl = _expand_descendants(season, excl_ids)
        req_z: float | None = None
        for zid in req_zones:
            mz = _zone_min_z(field, zid, al_enum)
            if mz is not None:
                req_z = mz if req_z is None else max(req_z, mz)
        base_clear = _excluded_base_top_z(field, exp_excl, al_enum) + 0.024
        req_bumper_bottom = round(req_z if req_z is not None else max(0.08, base_clear), 4)
        allowed_sids = exp_sids - exp_excl
        eligible_idxs = [
            i for i, row in enumerate(station)
            if row[1].split(" ", 1)[0] in allowed_sids
            and row[0] > req_bumper_bottom + 0.05
            and _award_allowed_on_station(aw.id, row[0], row[1].split(" ", 1)[0], prematch_by_tid)
        ]
        if not eligible_idxs:
            continue
        r_idx = eligible_idxs[0]
        slot = merged.setdefault(r_idx, {
            "award_ids": [], "periods": [], "points_by_period": {},
            "req_bumper_bottom": req_bumper_bottom, "best_pts": -1.0, "excl_ids": set(),
        })
        if aw.id not in slot["award_ids"]:
            slot["award_ids"].append(aw.id)
        if pts >= slot["best_pts"]:
            slot["best_pts"] = pts
            slot["excl_ids"] = set(exp_excl)
        for p in periods:
            if p not in slot["periods"]:
                slot["periods"].append(p)
            slot["points_by_period"][p] = max(float(slot["points_by_period"].get(p, 0.0)), pts)
        slot["req_bumper_bottom"] = max(slot["req_bumper_bottom"], req_bumper_bottom)
    return merged


def _pt_in_poly_xy(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y, inside, n = float(xy[0]), float(xy[1]), False, len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def discover_park_platforms(season, field) -> dict[str, tuple[dict, ...]]:
    """Extract low elevated floor-platform SHAPE solids (``0.01 < z_top <= 0.30 m``) for park awards."""
    if season is None or field is None:
        return {"BLUE": (), "RED": ()}
    climb_awards = _collect_climb_awards(season)
    if not climb_awards:
        return {"BLUE": (), "RED": ()}
    out: dict[str, list[dict]] = {"BLUE": [], "RED": []}
    for aw, _obs, sids, excl_ids, _req_zones, periods, pts in climb_awards:
        allowed = _expand_descendants(season, sids) - _expand_descendants(season, excl_ids)
        for item in getattr(field, "items", ()) or ():
            if item.kind != GeometryKind.SHAPE or item.of not in allowed:
                continue
            al_list = (item.alliance.name,) if isinstance(item.alliance, Alliance) else ("BLUE", "RED")
            side = item.alliance.name.lower() if isinstance(item.alliance, Alliance) else "none"
            key = f"{item.of} {side} {item.copy}"
            for pc in item_pieces(item):
                z_top = float(pc.band[1])
                plan = tuple((float(p[0]), float(p[1])) for p in getattr(pc, "plan", ()))
                if not (0.01 < z_top <= 0.30) or len(plan) < 3:
                    continue
                xs, ys = [p[0] for p in plan], [p[1] for p in plan]
                center_xy = (round(0.5 * (min(xs) + max(xs)), 4), round(0.5 * (min(ys) + max(ys)), 4))
                for al_name in al_list:
                    if not any(d["key"] == key for d in out[al_name]):
                        out[al_name].append({
                            "key": key, "z_top": round(z_top, 4), "plan": plan,
                            "center_xy": center_xy, "award_id": aw.id, "points": pts, "periods": periods,
                        })
    for al_name in ("BLUE", "RED"):
        out[al_name].sort(key=lambda d: (-d["points"], d["key"]))
    return {"BLUE": tuple(out["BLUE"]), "RED": tuple(out["RED"])}


def park_platform_touch_for_pose(
    park_platforms: Mapping[str, Sequence[dict]] | None, alliance: str, pos_xy: tuple[float, float], pz: float,
) -> str | None:
    """Return matching park platform key when an unlatched robot rests near/on it."""
    if not park_platforms:
        return None
    for plat in park_platforms.get(str(alliance).upper(), ()):
        if pz <= float(plat["z_top"]) + 0.15 and _pt_in_poly_xy(pos_xy, plat["plan"]):
            return str(plat["key"])
    return None


def discover_endgame_targets(season, field) -> dict[str, tuple[EndgameTargetSpec, ...]]:
    """Discover ordered, period- and zone-annotated endgame climb targets from ``season`` and ``field``."""
    if season is None or field is None:
        return {"BLUE": (), "RED": ()}
    climb_awards = _collect_climb_awards(season)
    if not climb_awards:
        return {"BLUE": (), "RED": ()}
    prematch_by_tid = {c["thing_id"]: c for c in detect_prematch_configurable_things(season, field)}
    expanded_awards = [
        (aw, obs, _expand_descendants(season, sids) - _expand_descendants(season, excl_ids), _expand_descendants(season, excl_ids), req_zones, periods, pts)
        for aw, obs, sids, excl_ids, req_zones, periods, pts in climb_awards
    ]
    wall_ids = {th.id for th in season.of_type(Thing) if is_perimeter_wall_id(th.id)}
    wall_ids = _expand_descendants(season, wall_ids)
    all_support_ids = set().union(*(_expand_descendants(season, sids) for _, _, sids, _, _, _, _ in climb_awards))
    all_support_ids -= wall_ids

    out: dict[str, tuple[EndgameTargetSpec, ...]] = {}
    for al_name, al_enum in (("BLUE", Alliance.BLUE), ("RED", Alliance.RED)):
        rungs: list[tuple[float, str, tuple[float, float, float], tuple, tuple[float, float], tuple[tuple[float, float], ...]]] = []
        platforms: list[EndgameTargetSpec] = []
        seen_keys: set[str] = set()
        for item in getattr(field, "items", ()) or ():
            if item.kind != GeometryKind.SHAPE or item.of not in all_support_ids or item.alliance is not al_enum:
                continue
            key = f"{item.of} {item.alliance.name.lower()} {item.copy}"
            if key in seen_keys:
                continue
            plat_g = stepped_platform_geom(item, item_pieces)
            if plat_g is not None:
                plat_spec = build_stepped_platform_spec(field, al_name, al_enum, key, item.of, plat_g, expanded_awards, _zone_min_z)
                if plat_spec is not None:
                    seen_keys.add(key)
                    platforms.append(plat_spec)
                    continue
            geom = _shape_item_bounds(item)
            if geom is None or geom[0][2] <= 0.20 or not geom[3]:
                continue
            seen_keys.add(key)
            rungs.append((geom[0][2], key, geom[0], geom[1], geom[2], geom[4]))
        if platforms:
            distinct = sorted({(round(max(sp.points_by_period.values(), default=0.0), 4), round(sp.target_xyz[2], 4)) for sp in platforms})
            rank_map = {k: i + 1 for i, k in enumerate(distinct)}
            platforms = [replace(sp, level_rank=rank_map[(round(max(sp.points_by_period.values(), default=0.0), 4), round(sp.target_xyz[2], 4))]) for sp in platforms]
        specs: list[EndgameTargetSpec] = list(platforms)
        if rungs:
            for station in _cluster_rung_stations(rungs):
                merged = _merge_station_awards(field, al_enum, station, climb_awards, prematch_by_tid, season=season)
                for r_idx in sorted(merged):
                    specs.append(_build_ladder_chain_spec(al_name, station, r_idx, merged[r_idx], rungs))
        specs.sort(key=lambda sp: (sp.level_rank, sp.target_xyz[2], sp.key))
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


