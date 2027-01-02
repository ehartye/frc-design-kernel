"""Season-neutral target, pose, endgame docking, and port-heading helpers for tactical AI.

Extracted from ``ai_observation.py`` to keep both modules concise and acyclic while supporting
congestion-aware backup pose/target selection and collision-free outside-face endgame docking.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from math import atan2, cos, hypot, sin

from .concept_collision import PreparedObstacle, obb_overlaps_obstacles
from .concept_field import launch_zone_allows
from .concept_endgame import (
    effective_climb_duration_s,
    endgame_target_rank,
    normalize_climb_period,
    resolve_endgame_dock_clear as _resolve_endgame_dock_clear,
    target_matches_robot,
)
from .concept_lead_aim import best_output_face, lead_aim_azimuth
from .concept_season_env import compute_muzzle_xyz
from .concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgameTargetSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    face_angle,
    heading_error,
    piece_matches,
    solve_ballistic_lead,
)
from .corridor_nav import BotEnvelope, CorridorGraph, PlannedRoute, ramp_approach_speed_cap
from .role_types import BankingOpportunity, EndgameOpportunity, Route, ScoreOpportunity
from .spatial_oracle import check_ballistic_clearance
from .traffic import AgentState, StaticObstacle, StuckState, steer_around_traffic


from .ai_targets_endgame import _select_banking_target, _select_endgame_target, follow_waypoints_safe, plan_route, resolve_endgame_dock_pose





def _bumper_parts_at(pos: tuple[float, float], yaw: float, entry: RobotEntry) -> dict[str, dict]:
    hx, hy = entry.spec.frame_x_m / 2.0 + entry.spec.bumper_m, entry.spec.frame_y_m / 2.0 + entry.spec.bumper_m
    c, s, px, py = cos(yaw), sin(yaw), pos[0], pos[1]
    plan = [[px + c * cx - s * cy, py + s * cx + c * cy] for cx, cy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    return {"ROBOT": {"plan": plan}, "BUMPERS": {"plan": plan}}


def _compatible_output(
    entry: RobotEntry,
    tgt: ScoringTargetSpec,
    held_kind: str | None = None,
    elevated_lift_m: float = 0.0,
) -> OutputPortSpec | None:
    for out in entry.spec.outputs:
        if out.kind != tgt.mode:
            continue
        if out.kind == "place":
            if not (out.place_height_min_m - 0.03 <= tgt.center_xyz[2] <= out.place_height_max_m + 0.03):
                continue
            if tgt.center_xyz[2] > entry.spec.max_height_m + max(0.0, float(elevated_lift_m)) + 0.18:
                continue
        if tgt.piece_kinds and out.pieces and not any(piece_matches(out.pieces, pk) for pk in tgt.piece_kinds):
            continue
        if held_kind is not None and not piece_matches(out.pieces, held_kind):
            continue
        return out
    return None


def desired_port_yaw(
    entry: RobotEntry,
    pos: tuple[float, float],
    yaw: float,
    dec,
    coords: Mapping[str, tuple[float, float]],
    tgt: ScoringTargetSpec | None,
    out_p: OutputPortSpec,
    endgame_yaw: float | None = None,
    station_yaws: Mapping[str, float] | None = None,
    bank_yaw: float | None = None,
    *,
    preferred_intake_face: str | None = None,
    vel_xy: Sequence[float] | None = None,
) -> float | None:
    """Resolve desired chassis yaw aligning intake, fixed output, or endgame docking face."""
    if dec.target_yaw is not None:
        return dec.target_yaw
    if dec.action in ("drive_to_endgame", "climb") and endgame_yaw is not None:
        if (
            dec.action == "drive_to_endgame"
            and not entry.spec.is_holonomic
            and dec.goal_id in coords
        ):
            gx, gy = coords[dec.goal_id]
            dx, dy = gx - pos[0], gy - pos[1]
            dist = hypot(dx, dy)
            cross = abs(-sin(endgame_yaw) * dx + cos(endgame_yaw) * dy)
            if dist > 0.22 and cross > 0.12:
                return None
        return endgame_yaw
    if dec.action in ("drive_to_bank", "bank_release") and bank_yaw is not None:
        return bank_yaw
    if dec.action in ("drive_to_stock", "collect") and dec.goal_id in coords:
        gx, gy = coords[dec.goal_id]
        d_goal = hypot(gx - pos[0], gy - pos[1])
        if d_goal <= 0.24:
            return yaw
        if station_yaws and dec.goal_id in station_yaws and d_goal <= 1.25:
            want_a = station_yaws[dec.goal_id]
        else:
            want_a = atan2(gy - pos[1], gx - pos[0])
        sticky_face = preferred_intake_face if preferred_intake_face is not None else entry.spec.inputs[0].face
        best_f = min(
            entry.spec.inputs,
            key=lambda ip: abs(heading_error(want_a - face_angle(ip.face), yaw)) - (0.18 if ip.face == sticky_face else 0.0),
        )
        return heading_error(want_a - face_angle(best_f.face), 0.0)
    if dec.action in ("drive_to_score", "deliver", "stage_for_window") and tgt is not None:
        if (
            entry.spec.is_holonomic
            and out_p.kind == "ranged"
            and out_p.fires_while_moving
            and not out_p.has_turret
            and dec.action in ("drive_to_score", "deliver")
        ):
            lead_az, best_f = lead_aim_azimuth(pos, yaw, vel_xy, entry.spec, tgt, out_p)
            return heading_error(lead_az - face_angle(best_f), 0.0)
        bearing = atan2(tgt.center_xyz[1] - pos[1], tgt.center_xyz[0] - pos[0])
        best_f = best_output_face(out_p, bearing, yaw)
        hy = heading_error(bearing - face_angle(best_f), 0.0)
        t_margin = min(abs(out_p.turret_min_rad), abs(out_p.turret_max_rad)) - 0.22
        if not (out_p.has_turret and t_margin > 0.05 and abs(heading_error(hy, yaw)) <= t_margin):
            return hy
    if dec.action in ("drive_to_ferry", "ferry_release") and dec.goal_id in coords:
        fx, fy = coords[dec.goal_id]
        if hypot(fx - pos[0], fy - pos[1]) > 0.20:
            bearing = atan2(fy - pos[1], fx - pos[0])
            best_f = best_output_face(out_p, bearing, yaw)
            hy = heading_error(bearing - face_angle(best_f), 0.0)
            t_margin = min(abs(out_p.turret_min_rad), abs(out_p.turret_max_rad)) - 0.22
            if not (out_p.has_turret and t_margin > 0.05 and abs(heading_error(hy, yaw)) <= t_margin):
                return hy
    return None


def _pose_bucket_key(target_id: str, xy: tuple[float, float]) -> str:
    return f"pose:{target_id}:{round(xy[0])}:{round(xy[1])}"


def _weighted_edge_pen(edge_pen: dict[tuple[str, str], float] | None, scale: float = 2.5) -> dict[tuple[str, str], float] | None:
    if not edge_pen:
        return edge_pen
    return {k: v * scale for k, v in edge_pen.items()}


def _solve_tgt_arc(muzzle, tgt: ScoringTargetSpec, out: OutputPortSpec, vel=None):
    return solve_ballistic_lead(
        muzzle, tgt.center_xyz, out, vel,
        opening_normal=tgt.opening_normal,
        rim_outer_radius_m=tgt.rim_outer_radius_m,
        rim_clearance_m=tgt.rim_clearance_m,
    )


def _aim_yaw_for_port(xy: tuple[float, float], target_xyz: Sequence[float], out: OutputPortSpec, cur_yaw: float = 0.0) -> float:
    bearing = atan2(float(target_xyz[1]) - xy[1], float(target_xyz[0]) - xy[0])
    best_f = best_output_face(out, bearing, cur_yaw)
    yaw = heading_error(bearing - face_angle(best_f), 0.0)
    if out.has_turret and not (out.turret_min_rad <= 0.0 <= out.turret_max_rad):
        yaw = heading_error(yaw - 0.5 * (out.turret_min_rad + out.turret_max_rad), 0.0)
    return yaw


def _pose_ballistic_ok(
    pose_xy: tuple[float, float],
    cand_yaw: float,
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    tgt: ScoringTargetSpec,
    out: OutputPortSpec,
    field_obs: Sequence,
    *,
    check_yaw: bool = True,
    vel: Sequence[float] | None = None,
    ballistic_cache: dict | None = None,
) -> bool:
    cache_key = None
    if ballistic_cache is not None and vel is None:
        cache_key = (
            id(field_obs),
            entry.id,
            tgt.resolved_id,
            out.id,
            round(float(pose_xy[0]), 3),
            round(float(pose_xy[1]), 3),
            round(float(cand_yaw), 3),
            bool(check_yaw),
        )
        hit = ballistic_cache.get(cache_key)
        if hit is not None:
            return hit
    muzzle = compute_muzzle_xyz(pose_xy, cand_yaw, entry.spec, out, tgt.center_xyz[:2])
    is_top = tgt.opening_normal is not None and tgt.opening_normal[2] < -0.5
    sigma_m = 0.04 if (is_top and (not tgt.rim_outer_radius_m or tgt.rim_outer_radius_m > scenario.piece_radius_m + 0.12)) else 0.0
    res = check_ballistic_clearance(
        muzzle,
        tgt.center_xyz,
        out,
        piece_radius_m=scenario.piece_radius_m,
        field_obstacles=field_obs,
        target_thing_id=tgt.opening_key.split(" ", 1)[0] if tgt.opening_key else None,
        opening_normal=tgt.opening_normal,
        rim_outer_radius_m=tgt.rim_outer_radius_m or None,
        robot_yaw_rad=cand_yaw,
        dispersion_sigma_m=sigma_m,
        chassis_vel_xy=vel,
        rim_clearance_m=tgt.rim_clearance_m or None,
        check_yaw=check_yaw,
    )
    ok = res.feasible
    if cache_key is not None and ballistic_cache is not None:
        ballistic_cache[cache_key] = ok
    return ok


def _find_solvable_pose(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    pos: tuple[float, float],
    env: BotEnvelope,
    edge_pen: dict[tuple[str, str], float],
    pos_band: bool,
    tgt: ScoringTargetSpec,
    out: OutputPortSpec,
    other_xys: Sequence[tuple[float, float]],
    launch_guards: Mapping,
    cooling_keys: Collection[str] = (),
    prepared_obs: Sequence[PreparedObstacle] = (),
    ballistic_cache: dict | None = None,
) -> tuple[tuple[float, float], bool, bool, Route | None, PlannedRoute | None]:
    poses = list(tgt.resolved_poses)
    ordered: list[tuple[float, bool, tuple[float, float], Route, PlannedRoute]] = []
    min_clear = max(0.75, hypot(entry.spec.bumper_x_m, entry.spec.bumper_y_m) * 0.85)
    hx, hy = 0.5 * entry.spec.bumper_x_m, 0.5 * entry.spec.bumper_y_m
    w_pen = _weighted_edge_pen(edge_pen)
    tid = tgt.resolved_id
    field_obs = scenario.graph.solid_polygons or prepared_obs
    for p in poses:
        cand_yaw = _aim_yaw_for_port(p, tgt.center_xyz, out)
        if prepared_obs and obb_overlaps_obstacles(p, cand_yaw, hx, hy, entry.spec.ground_clearance_m, entry.spec.stowed_height_m, prepared_obs):
            continue
        if out.kind == "ranged":
            if launch_guards and not launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(p, cand_yaw, entry)):
                continue
            if not _pose_ballistic_ok(p, cand_yaw, entry, scenario, tgt, out, field_obs, ballistic_cache=ballistic_cache):
                continue
        r_s, pr_s = plan_route(scenario.graph, pos, p, env, w_pen, pos_band, scenario.clearance_margin_m)
        if r_s.status != "reachable":
            continue
        crowded = any(hypot(p[0] - px, p[1] - py) < min_clear for px, py in other_xys) or (_pose_bucket_key(tid, p) in cooling_keys)
        ordered.append(((100.0 if crowded else 0.0) + (r_s.travel_s or 0.0), crowded, p, r_s, pr_s))
    if ordered:
        ordered.sort(key=lambda row: row[0])
        _, is_crowded, best_p, r_s, pr_s = ordered[0]
        if not is_crowded:
            return best_p, True, False, r_s, pr_s
        bx0, bx1, by0, by1 = scenario.bounds_xy
        tx, ty = tgt.center_xyz[0], tgt.center_xyz[1]
        dx, dy = best_p[0] - tx, best_p[1] - ty
        dn = hypot(dx, dy)
        ux, uy = (dx / dn, dy / dn) if dn > 1e-4 else ((-1.0 if entry.alliance == "BLUE" else 1.0), 0.0)
        lx, ly = -uy, ux
        offsets = (
            [(0.0, 0.70), (0.0, 1.30), *[(lat, rad) for rad in (0.0, 0.70, -0.50) for lat in (0.95, -0.95, 1.55, -1.55, 2.20, -2.20)]]
            if out.kind == "ranged"
            else [(0.0, 0.95), (0.65, 0.0), (-0.65, 0.0), (1.15, 0.25), (-1.15, 0.25)]
        )
        for lat, rad in offsets:
            cand = (best_p[0] + lx * lat + ux * rad, best_p[1] + ly * lat + uy * rad)
            if not (bx0 + 0.5 <= cand[0] <= bx1 - 0.5 and by0 + 0.5 <= cand[1] <= by1 - 0.5):
                continue
            if _pose_bucket_key(tid, cand) in cooling_keys or any(hypot(cand[0] - px, cand[1] - py) < min_clear for px, py in other_xys):
                continue
            cand_yaw = _aim_yaw_for_port(cand, tgt.center_xyz, out)
            if prepared_obs and obb_overlaps_obstacles(cand, cand_yaw, hx, hy, entry.spec.ground_clearance_m, entry.spec.stowed_height_m, prepared_obs):
                continue
            if out.kind == "ranged":
                if not launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(cand, cand_yaw, entry)):
                    continue
                if not _pose_ballistic_ok(cand, cand_yaw, entry, scenario, tgt, out, field_obs, ballistic_cache=ballistic_cache):
                    continue
            r_c, pr_c = plan_route(scenario.graph, pos, cand, env, w_pen, pos_band, scenario.clearance_margin_m)
            if r_c.status == "reachable":
                return cand, True, False, r_c, pr_c
        return best_p, True, True, r_s, pr_s
    if out.kind == "place":
        return poses[0], False, True, None, None
    tx, ty = tgt.center_xyz[0], tgt.center_xyz[1]
    bx0, bx1, by0, by1 = scenario.bounds_xy
    dx, dy = tgt.shoot_xy[0] - tx, tgt.shoot_xy[1] - ty
    dn = hypot(dx, dy)
    ux, uy = (dx / dn, dy / dn) if dn > 1e-4 else ((-1.0 if entry.alliance == "BLUE" else 1.0), 0.0)
    lx, ly = -uy, ux
    radial_cands = []
    for dist in (1.25, 1.7, 2.15, 2.6, 3.05, 3.6, 4.3):
        for lat in (0.0, 1.15, -1.15, 1.85, -1.85):
            cand = (tx + ux * dist + lx * lat, ty + uy * dist + ly * lat)
            if not (bx0 + 0.4 <= cand[0] <= bx1 - 0.4 and by0 + 0.4 <= cand[1] <= by1 - 0.4):
                continue
            cand_yaw = _aim_yaw_for_port(cand, tgt.center_xyz, out)
            if prepared_obs and obb_overlaps_obstacles(cand, cand_yaw, hx, hy, entry.spec.ground_clearance_m, entry.spec.stowed_height_m, prepared_obs):
                continue
            if not launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(cand, cand_yaw, entry)):
                continue
            if not _pose_ballistic_ok(cand, cand_yaw, entry, scenario, tgt, out, field_obs, ballistic_cache=ballistic_cache):
                continue
            r_s, pr_s = plan_route(scenario.graph, pos, cand, env, w_pen, pos_band, scenario.clearance_margin_m)
            if r_s.status == "reachable":
                crowded = any(hypot(cand[0] - px, cand[1] - py) < min_clear for px, py in other_xys)
                radial_cands.append(((100.0 if crowded else 0.0) + (r_s.travel_s or 0.0), cand, crowded, r_s, pr_s))
    if radial_cands:
        radial_cands.sort(key=lambda row: row[0])
        _, cand, crowded, r_s, pr_s = radial_cands[0]
        return cand, True, crowded, r_s, pr_s
    r_fb, pr_fb = plan_route(scenario.graph, pos, poses[0], env, w_pen, pos_band, scenario.clearance_margin_m)
    return poses[0], False, True, (r_fb if r_fb.status == "reachable" else None), (pr_fb if r_fb.status == "reachable" else None)


def _select_scoring_target(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    pos: tuple[float, float],
    vel: tuple[float, float],
    yaw: float,
    env: BotEnvelope,
    edge_pen: dict[tuple[str, str], float],
    pos_band: bool,
    held_kinds: tuple[str, ...],
    occupied_targets: Mapping[str, int],
    other_xys: Sequence[tuple[float, float]],
    launch_guards: Mapping,
    w_open: bool,
    w_next: float | None,
    cooling_keys: Collection[str] = (),
    partner_goal_ids: Collection[str] = (),
    prepared_obs: Sequence[PreparedObstacle] = (),
    store_priority_fn=None,
    w_rem: float | None = None,
    prev_goal_id: str | None = None,
    ballistic_cache: dict | None = None,
    bay_saturated_fn=None,
) -> tuple[ScoreOpportunity | None, ScoringTargetSpec | None, OutputPortSpec | None, tuple[float, float] | None, PlannedRoute | None]:
    targets = scenario.alliance_scoring_targets(entry.alliance)
    best = None
    for tgt in targets:
        tid = tgt.resolved_id
        if tgt.max_pieces is not None and occupied_targets.get(tid, 0) >= tgt.max_pieces:
            continue
        if bay_saturated_fn is not None and bay_saturated_fn(tgt, held_kinds):
            continue
        if held_kinds and tgt.piece_kinds and not any(piece_matches((pk,), held_kinds[0]) for pk in tgt.piece_kinds):
            continue
        out = _compatible_output(entry, tgt, held_kinds[0] if held_kinds else None)
        if out is None:
            continue
        pose_xy, ok_pose, is_crowded, r_s, pr_s = _find_solvable_pose(
            entry, scenario, pos, env, edge_pen, pos_band, tgt, out, other_xys, launch_guards,
            cooling_keys=cooling_keys, prepared_obs=prepared_obs, ballistic_cache=ballistic_cache,
        )
        if r_s is None or r_s.status != "reachable":
            continue
        store_delta = float(store_priority_fn(tgt.opening_key, entry.alliance)) if (store_priority_fn and tgt.opening_key) else 0.0
        eff_priority = tgt.priority + store_delta
        single_slot_conflict = tid in partner_goal_ids and (len(tgt.resolved_poses) < 2 or is_crowded)
        sticky = bool(prev_goal_id and tid == prev_goal_id and not is_crowded and not single_slot_conflict and f"target:{tid}" not in cooling_keys)
        eff_prio_hyst = eff_priority + (0.05 if sticky else 0.0)
        eff_travel_hyst = max(0.0, (r_s.travel_s or 999.0) - (0.55 if sticky else 0.0))
        key = (
            1 if f"target:{tid}" in cooling_keys else 0,
            1 if is_crowded else 0,
            1 if single_slot_conflict else 0,
            -eff_prio_hyst,
            0 if ok_pose else 1,
            eff_travel_hyst,
            tid,
        )
        if best is None or key < best[0]:
            best = (key, tgt, out, pose_xy, ok_pose, r_s, pr_s)
    if best is None:
        return None, None, None, None, None
    _, tgt, out, pose_xy, ok_pose, r_s, pr_s = best
    field_obs = scenario.graph.solid_polygons or prepared_obs
    if out.kind == "place":
        at_shoot = hypot(pos[0] - pose_xy[0], pos[1] - pose_xy[1]) < max(0.42, out.stand_off_max_m + 0.25)
    elif out.fires_while_moving:
        sol_ok = _pose_ballistic_ok(pos, yaw, entry, scenario, tgt, out, field_obs, check_yaw=True, vel=vel)
        horiz_d = hypot(tgt.center_xyz[0] - pos[0], tgt.center_xyz[1] - pos[1])
        in_x = (horiz_d <= 6.8) if tgt.shoot_zone_min_x_m is None else (
            pos[0] >= tgt.shoot_zone_min_x_m if entry.alliance == "BLUE" else pos[0] <= -tgt.shoot_zone_min_x_m
        )
        in_guard = launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(pos, yaw, entry))
        at_shoot = in_x and in_guard and sol_ok and hypot(*vel) <= out.moving_max_speed_mps + 0.35
    else:
        aim_yaw = _aim_yaw_for_port(pos, tgt.center_xyz, out)
        in_guard = (
            launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(pos, yaw, entry))
            and launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(pos, aim_yaw, entry))
        )
        at_shoot = (
            in_guard
            and hypot(pos[0] - pose_xy[0], pos[1] - pose_xy[1]) < 0.42
            and (not ok_pose or _pose_ballistic_ok(pos, aim_yaw, entry, scenario, tgt, out, field_obs, check_yaw=False, ballistic_cache=ballistic_cache))
        )
    svc_s = out.seconds_per_piece
    if out.kind == "place" and out.lift_rate_mps:
        svc_s += max(0.0, tgt.center_xyz[2] - entry.spec.stowed_height_m) / out.lift_rate_mps
    opp = ScoreOpportunity(tgt.resolved_id, r_s, at_shoot, w_open, w_next, svc_s, window_remaining_s=w_rem)
    return opp, tgt, out, pose_xy, pr_s


