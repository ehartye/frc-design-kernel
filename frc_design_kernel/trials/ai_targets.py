"""Season-neutral target, pose, endgame docking, and port-heading helpers for tactical AI.

Extracted from ``ai_observation.py`` to keep both modules concise and acyclic while supporting
congestion-aware backup pose/target selection and collision-free outside-face endgame docking.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from math import atan2, cos, hypot, sin

from .concept_collision import PreparedObstacle, obb_overlaps_obstacles
from .concept_field import launch_zone_allows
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
from .corridor_nav import BotEnvelope, CorridorGraph, PlannedRoute
from .role_types import EndgameOpportunity, Route, ScoreOpportunity


def plan_route(
    graph: CorridorGraph,
    start_xy: tuple[float, float],
    goal_xy: tuple[float, float],
    env: BotEnvelope,
    edge_pen: dict[tuple[str, str], float] | None,
    in_band: bool,
    margin_m: float = 0.02,
) -> tuple[Route, PlannedRoute]:
    """Plan one envelope-filtered route and return ``(Route, PlannedRoute)``."""
    pr = graph.plan_route(
        (float(start_xy[0]), float(start_xy[1])),
        (float(goal_xy[0]), float(goal_xy[1])),
        env,
        margin_m=margin_m,
        direct_same_region=not in_band,
        edge_penalties_s=edge_pen,
    )
    return (Route("reachable", pr.distance_m, pr.travel_s) if pr.status == "reachable" else Route("blocked")), pr


def _bumper_parts_at(pos: tuple[float, float], yaw: float, entry: RobotEntry) -> dict[str, dict]:
    hx, hy = entry.spec.frame_x_m / 2.0 + entry.spec.bumper_m, entry.spec.frame_y_m / 2.0 + entry.spec.bumper_m
    c, s, px, py = cos(yaw), sin(yaw), pos[0], pos[1]
    plan = [[px + c * cx - s * cy, py + s * cx + c * cy] for cx, cy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    return {"ROBOT": {"plan": plan}, "BUMPERS": {"plan": plan}}


def _compatible_output(entry: RobotEntry, tgt: ScoringTargetSpec, held_kind: str | None = None) -> OutputPortSpec | None:
    for out in entry.spec.outputs:
        if out.kind != tgt.mode:
            continue
        if out.kind == "place" and not (out.place_height_min_m - 0.03 <= tgt.center_xyz[2] <= out.place_height_max_m + 0.03):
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
) -> float | None:
    """Resolve desired chassis yaw aligning intake, fixed output, or endgame docking face."""
    if dec.target_yaw is not None:
        return dec.target_yaw
    if dec.action in ("drive_to_endgame", "climb") and endgame_yaw is not None:
        return endgame_yaw
    if dec.action in ("drive_to_stock", "collect") and dec.goal_id in coords:
        gx, gy = coords[dec.goal_id]
        if station_yaws and dec.goal_id in station_yaws and hypot(gx - pos[0], gy - pos[1]) <= 1.25:
            want_a = station_yaws[dec.goal_id]
        else:
            want_a = atan2(gy - pos[1], gx - pos[0])
        best_f = min(entry.spec.inputs, key=lambda ip: abs(heading_error(want_a - face_angle(ip.face), yaw)))
        return heading_error(want_a - face_angle(best_f.face), 0.0)
    if dec.action in ("drive_to_score", "deliver", "stage_for_window") and tgt is not None:
        hy = heading_error(atan2(tgt.center_xyz[1] - pos[1], tgt.center_xyz[0] - pos[0]) - face_angle(out_p.face), 0.0)
        if not (out_p.has_turret and abs(heading_error(hy, yaw)) <= max(0.15, out_p.turret_max_rad - 0.22)):
            return hy
    if dec.action in ("drive_to_ferry", "ferry_release") and dec.goal_id in coords:
        fx, fy = coords[dec.goal_id]
        if hypot(fx - pos[0], fy - pos[1]) > 0.20:
            hy = heading_error(atan2(fy - pos[1], fx - pos[0]) - face_angle(out_p.face), 0.0)
            if not (out_p.has_turret and abs(heading_error(hy, yaw)) <= max(0.15, out_p.turret_max_rad - 0.22)):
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
) -> tuple[tuple[float, float], bool, bool, Route | None, PlannedRoute | None]:
    poses = list(tgt.resolved_poses)
    ordered: list[tuple[float, bool, tuple[float, float], Route, PlannedRoute]] = []
    min_clear = max(0.75, hypot(entry.spec.bumper_x_m, entry.spec.bumper_y_m) * 0.85)
    hx, hy = 0.5 * entry.spec.bumper_x_m, 0.5 * entry.spec.bumper_y_m
    w_pen = _weighted_edge_pen(edge_pen)
    tid = tgt.resolved_id
    for p in poses:
        if out.kind == "ranged":
            muzzle = compute_muzzle_xyz(p, 0.0, entry.spec, out, tgt.center_xyz[:2])
            if _solve_tgt_arc(muzzle, tgt, out) is None:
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
            if _pose_bucket_key(tid, cand) in cooling_keys:
                continue
            if any(hypot(cand[0] - px, cand[1] - py) < min_clear for px, py in other_xys):
                continue
            if prepared_obs and obb_overlaps_obstacles(cand, 0.0, hx, hy, entry.spec.ground_clearance_m, entry.spec.stowed_height_m, prepared_obs):
                continue
            if out.kind == "ranged":
                if not launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(cand, 0.0, entry)):
                    continue
                if _solve_tgt_arc(compute_muzzle_xyz(cand, 0.0, entry.spec, out, tgt.center_xyz[:2]), tgt, out) is None:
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
            if prepared_obs and obb_overlaps_obstacles(cand, 0.0, hx, hy, entry.spec.ground_clearance_m, entry.spec.stowed_height_m, prepared_obs):
                continue
            if not launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(cand, 0.0, entry)):
                continue
            if _solve_tgt_arc(compute_muzzle_xyz(cand, 0.0, entry.spec, out, tgt.center_xyz[:2]), tgt, out) is None:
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
) -> tuple[ScoreOpportunity | None, ScoringTargetSpec | None, OutputPortSpec | None, tuple[float, float] | None, PlannedRoute | None]:
    targets = scenario.alliance_scoring_targets(entry.alliance)
    best = None
    for tgt in targets:
        tid = tgt.resolved_id
        if tgt.max_pieces is not None and occupied_targets.get(tid, 0) >= tgt.max_pieces:
            continue
        if held_kinds and tgt.piece_kinds and not any(piece_matches((pk,), held_kinds[0]) for pk in tgt.piece_kinds):
            continue
        out = _compatible_output(entry, tgt, held_kinds[0] if held_kinds else None)
        if out is None:
            continue
        pose_xy, ok_pose, is_crowded, r_s, pr_s = _find_solvable_pose(
            entry, scenario, pos, env, edge_pen, pos_band, tgt, out, other_xys, launch_guards,
            cooling_keys=cooling_keys, prepared_obs=prepared_obs,
        )
        if r_s is None or r_s.status != "reachable":
            continue
        store_delta = float(store_priority_fn(tgt.opening_key, entry.alliance)) if (store_priority_fn and tgt.opening_key) else 0.0
        eff_priority = tgt.priority + store_delta
        single_slot_conflict = tid in partner_goal_ids and (len(tgt.resolved_poses) < 2 or is_crowded)
        key = (
            1 if f"target:{tid}" in cooling_keys else 0,
            1 if is_crowded else 0,
            1 if single_slot_conflict else 0,
            -eff_priority,
            0 if ok_pose else 1,
            r_s.travel_s or 999.0,
            tid,
        )
        if best is None or key < best[0]:
            best = (key, tgt, out, pose_xy, ok_pose, r_s, pr_s)
    if best is None:
        return None, None, None, None, None
    _, tgt, out, pose_xy, ok_pose, r_s, pr_s = best
    if out.kind == "place":
        at_shoot = hypot(pos[0] - pose_xy[0], pos[1] - pose_xy[1]) < max(0.42, out.stand_off_max_m + 0.25)
    elif out.fires_while_moving:
        muzzle = compute_muzzle_xyz(pos, yaw, entry.spec, out, tgt.center_xyz[:2])
        sol_ok = _solve_tgt_arc(muzzle, tgt, out, vel) is not None
        horiz_d = hypot(tgt.center_xyz[0] - pos[0], tgt.center_xyz[1] - pos[1])
        in_x = (horiz_d <= 6.8) if tgt.shoot_zone_min_x_m is None else (
            pos[0] >= tgt.shoot_zone_min_x_m if entry.alliance == "BLUE" else pos[0] <= -tgt.shoot_zone_min_x_m
        )
        in_guard = launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(pos, yaw, entry))
        at_shoot = in_x and in_guard and sol_ok and hypot(*vel) <= out.moving_max_speed_mps + 0.35
    else:
        muzzle_here = compute_muzzle_xyz(pos, yaw, entry.spec, out, tgt.center_xyz[:2])
        at_shoot = (
            hypot(pos[0] - pose_xy[0], pos[1] - pose_xy[1]) < 0.42
            and (not ok_pose or _solve_tgt_arc(muzzle_here, tgt, out) is not None)
        )
    svc_s = out.seconds_per_piece
    if out.kind == "place" and out.lift_rate_mps:
        svc_s += max(0.0, tgt.center_xyz[2] - entry.spec.stowed_height_m) / out.lift_rate_mps
    opp = ScoreOpportunity(tgt.resolved_id, r_s, at_shoot, w_open, w_next, svc_s)
    return opp, tgt, out, pose_xy, pr_s


def resolve_endgame_dock_pose(
    pose_xy: tuple[float, float],
    eg: EndgameTargetSpec,
    spec: ConceptRobotSpec,
    prepared_obs: Sequence[PreparedObstacle] = (),
) -> tuple[tuple[float, float], float]:
    """Compute a collision-free outside-face docking pose and heading for an overhead latch support."""
    if eg.ends_xyz is not None:
        ax, ay = float(eg.ends_xyz[0][0]), float(eg.ends_xyz[0][1])
        bx, by = float(eg.ends_xyz[1][0]), float(eg.ends_xyz[1][1])
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        s = 0.5 if l2 < 1e-9 else max(0.18, min(0.82, ((pose_xy[0] - ax) * dx + (pose_xy[1] - ay) * dy) / l2))
        anchor_xy = (ax + s * dx, ay + s * dy)
    elif isinstance(eg.target_xyz, (list, tuple)) and len(eg.target_xyz) >= 2 and isinstance(eg.target_xyz[0], (int, float)):
        anchor_xy = (float(eg.target_xyz[0]), float(eg.target_xyz[1]))
    elif isinstance(eg.target_xyz, (list, tuple)) and eg.target_xyz and isinstance(eg.target_xyz[0], (list, tuple)) and len(eg.target_xyz[0]) >= 2:
        anchor_xy = (float(eg.target_xyz[0][0]), float(eg.target_xyz[0][1]))
    else:
        anchor_xy = (float(pose_xy[0]), float(pose_xy[1]))
    vx, vy = float(pose_xy[0]) - anchor_xy[0], float(pose_xy[1]) - anchor_xy[1]
    vn = hypot(vx, vy)
    ux, uy = (vx / vn, vy / vn) if vn > 1e-3 else ((-1.0, 0.0) if eg.alliance.upper() == "BLUE" else (1.0, 0.0))
    dock_yaw = atan2(-uy, -ux)
    if not prepared_obs:
        return (float(pose_xy[0]), float(pose_xy[1])), dock_yaw
    hx, hy = 0.5 * spec.bumper_x_m, 0.5 * spec.bumper_y_m
    climb_top = max(spec.stowed_height_m, spec.endgame.reach_height_m) + 0.22
    raw_xy = (float(pose_xy[0]), float(pose_xy[1]))
    if not obb_overlaps_obstacles(raw_xy, dock_yaw, hx, hy, 0.02, climb_top, prepared_obs, tol_m=0.002):
        return raw_xy, dock_yaw
    steps = int(round(0.62 / 0.02)) + 1
    for i in range(steps):
        d = hx + 0.015 + i * 0.02
        cand = (anchor_xy[0] + ux * d, anchor_xy[1] + uy * d)
        if not obb_overlaps_obstacles(cand, dock_yaw, hx, hy, 0.02, climb_top, prepared_obs, tol_m=0.002):
            return cand, dock_yaw
    return raw_xy, dock_yaw


def _select_endgame_target(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    pos: tuple[float, float],
    yaw: float,
    env: BotEnvelope,
    edge_pen: dict[tuple[str, str], float],
    pos_band: bool,
    latched: bool,
    partner_xys: Sequence[tuple[float, float]],
    cooling_keys: Collection[str] = (),
    prepared_obs: Sequence[PreparedObstacle] = (),
    *,
    climbing_active: bool = False,
    busy_partner_xys: Sequence[tuple[float, float]] = (),
) -> tuple[EndgameOpportunity | None, EndgameTargetSpec | None, tuple[float, float] | None, float | None, PlannedRoute | None]:
    if not entry.spec.endgame.enabled:
        return None, None, None, None, None
    targets = scenario.alliance_endgame_targets(entry.alliance)
    best = None
    for eg in targets:
        raw_poses = [(p, False) for p in eg.resolved_poses]
        if len(raw_poses) == 1 and eg.ends_xyz is not None:
            ax, ay = float(eg.ends_xyz[0][0]), float(eg.ends_xyz[0][1])
            bx, by = float(eg.ends_xyz[1][0]), float(eg.ends_xyz[1][1])
            bar_len = hypot(bx - ax, by - ay)
            if bar_len >= 1.06:
                tx, ty = (bx - ax) / bar_len, (by - ay) / bar_len
                off = min(0.43, 0.5 * bar_len - 0.17)
                p0 = raw_poses[0][0]
                raw_poses = [((p0[0] - tx * off, p0[1] - ty * off), False), ((p0[0] + tx * off, p0[1] + ty * off), False), (p0, True)]
        for pose_xy, is_mid in raw_poses:
            dock_xy, dock_yaw = resolve_endgame_dock_pose(pose_xy, eg, entry.spec, prepared_obs)
            slot_taken = any(hypot(dock_xy[0] - px, dock_xy[1] - py) < 0.72 for px, py in busy_partner_xys)
            if slot_taken and not latched and not climbing_active:
                continue
            crowded = slot_taken or any(hypot(dock_xy[0] - px, dock_xy[1] - py) < 0.72 for px, py in partner_xys)
            r_e, pr_e = plan_route(scenario.graph, pos, dock_xy, env, edge_pen, pos_band, scenario.clearance_margin_m)
            if r_e.status != "reachable":
                continue
            rank = (1 if f"endgame:{eg.key}" in cooling_keys else 0, 1 if crowded else 0, 1 if is_mid else 0, r_e.travel_s or 999.0, eg.key)
            if best is None or rank < best[0]:
                best = (rank, eg, dock_xy, dock_yaw, r_e, pr_e)
    if best is None:
        return None, None, None, None, None
    _, eg, dock_xy, dock_yaw, r_e, pr_e = best
    hx, hy = 0.5 * entry.spec.bumper_x_m, 0.5 * entry.spec.bumper_y_m
    climb_top = max(entry.spec.stowed_height_m, entry.spec.endgame.reach_height_m) + 0.22
    clear_for_climb = not prepared_obs or not obb_overlaps_obstacles(pos, yaw, hx, hy, 0.02, climb_top, prepared_obs, tol_m=0.004)
    ready = latched or climbing_active or (hypot(pos[0] - dock_xy[0], pos[1] - dock_xy[1]) < 0.28 and clear_for_climb)
    opp = EndgameOpportunity(eg.key, r_e, ready, latched, entry.spec.endgame.climb_s)
    return opp, eg, dock_xy, dock_yaw, pr_e
