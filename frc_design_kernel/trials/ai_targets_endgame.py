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



def resolve_endgame_dock_pose(
    pose_xy: tuple[float, float],
    eg: EndgameTargetSpec,
    spec: ConceptRobotSpec,
    prepared_obs: Sequence[PreparedObstacle] = (),
) -> tuple[tuple[float, float], float]:
    """Compute a collision-free outside-face docking pose and heading for an overhead latch support."""
    dock_xy, dock_yaw, _ = _resolve_endgame_dock_clear(pose_xy, eg, spec, prepared_obs, overlap_fn=obb_overlaps_obstacles)
    return dock_xy, dock_yaw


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
    phase: str = "TELEOP",
    latched_period: str | None = None,
    latched_key: str | None = None,
    park_platforms: Mapping[str, Sequence[dict]] | None = None,
) -> tuple[EndgameOpportunity | None, EndgameTargetSpec | None, tuple[float, float] | None, float | None, PlannedRoute | None]:
    all_targets = scenario.alliance_endgame_targets(entry.alliance)
    if entry.spec.endgame.enabled:
        if latched and latched_key:
            targets = tuple(t for t in all_targets if t.key == latched_key) or all_targets
        else:
            targets = tuple(t for t in all_targets if target_matches_robot(t, entry.spec.endgame, phase, entry.spec.max_height_m))
    else:
        targets = ()
    if not targets and park_platforms:
        plats = park_platforms.get(entry.alliance.upper(), ())
        if plats:
            pl = plats[0]
            px, py = float(pl["center_xy"][0]), float(pl["center_xy"][1])
            r_p, pr_p = plan_route(scenario.graph, pos, (px, py), env, edge_pen, pos_band, scenario.clearance_margin_m)
            if r_p.status == "reachable":
                eg_p = EndgameTargetSpec(
                    alliance=entry.alliance.upper(), key=str(pl["key"]), approach_xy=(px, py),
                    target_xyz=(px, py, float(pl["z_top"])), award_ids=(str(pl["award_id"]),),
                    periods=tuple(pl["periods"]), points_by_period={p: float(pl["points"]) for p in pl["periods"]},
                )
                ready_p = hypot(pos[0] - px, pos[1] - py) <= 0.35
                opp_p = EndgameOpportunity(eg_p.key, r_p, ready_p, False, 0.0, periods=eg_p.periods, points=float(pl["points"]), level_rank=0)
                return opp_p, eg_p, (px, py), 0.0, pr_p
        return None, None, None, None, None
    if not targets:
        return None, None, None, None, None
    best_clear = None
    best_fallback = None
    pref_key = entry.spec.endgame.target_key
    for eg in targets:
        n_res = len(eg.resolved_poses)
        raw_poses = [(p, n_res > 1 and hypot(p[0] - eg.approach_xy[0], p[1] - eg.approach_xy[1]) < 0.05) for p in eg.resolved_poses]
        if len(raw_poses) == 1 and eg.ends_xyz is not None:
            ax, ay = float(eg.ends_xyz[0][0]), float(eg.ends_xyz[0][1])
            bx, by = float(eg.ends_xyz[1][0]), float(eg.ends_xyz[1][1])
            bar_len = hypot(bx - ax, by - ay)
            if bar_len >= 1.06:
                tx, ty = (bx - ax) / bar_len, (by - ay) / bar_len
                max_off = min(0.43, 0.5 * bar_len - 0.17)
                p0 = raw_poses[0][0]
                if not prepared_obs:
                    raw_poses = [((p0[0] - tx * max_off, p0[1] - ty * max_off), False), ((p0[0] + tx * max_off, p0[1] + ty * max_off), False), (p0, True)]
                else:
                    side_poses: list[tuple[tuple[float, float], bool]] = []
                    steps = max(0, int(round((max_off - 0.16) / 0.03))) + 1
                    for sgn in (-1.0, 1.0):
                        for k in range(steps):
                            off = max_off - k * 0.03
                            if off < 0.159:
                                break
                            cand = (p0[0] + sgn * tx * off, p0[1] + sgn * ty * off)
                            if _resolve_endgame_dock_clear(cand, eg, entry.spec, prepared_obs, overlap_fn=obb_overlaps_obstacles)[2]:
                                side_poses.append((cand, False))
                                break
                    raw_poses = [*side_poses, (p0, True)]
        for pose_xy, is_mid in raw_poses:
            dock_xy, dock_yaw, is_clear = _resolve_endgame_dock_clear(pose_xy, eg, entry.spec, prepared_obs, overlap_fn=obb_overlaps_obstacles)
            slot_taken = any(hypot(dock_xy[0] - px, dock_xy[1] - py) < 0.62 for px, py in busy_partner_xys)
            if slot_taken and not latched and not climbing_active:
                continue
            crowded = slot_taken or any(hypot(dock_xy[0] - px, dock_xy[1] - py) < 0.62 for px, py in partner_xys)
            r_e, pr_e = plan_route(scenario.graph, pos, dock_xy, env, edge_pen, pos_band, scenario.clearance_margin_m)
            if r_e.status != "reachable":
                continue
            rank = endgame_target_rank(eg, pref_key, phase, r_e.travel_s or 999.0, crowded, cooling_keys, is_mid)
            cand_best = (rank, eg, dock_xy, dock_yaw, r_e, pr_e)
            if is_clear:
                if best_clear is None or rank < best_clear[0]:
                    best_clear = cand_best
            elif best_fallback is None or rank < best_fallback[0]:
                best_fallback = cand_best
    best = best_clear if best_clear is not None else best_fallback
    if best is None:
        return None, None, None, None, None
    _, eg, dock_xy, dock_yaw, r_e, pr_e = best
    hx, hy = 0.5 * entry.spec.bumper_x_m, 0.5 * entry.spec.bumper_y_m
    climb_top = max(entry.spec.stowed_height_m, entry.spec.endgame.reach_height_m) + 0.22
    clear_for_climb = not prepared_obs or not obb_overlaps_obstacles(pos, yaw, hx, hy, 0.08, climb_top, prepared_obs, tol_m=0.004)
    yaw_ok = abs(heading_error(yaw, dock_yaw)) <= 0.35
    ready = latched or climbing_active or (hypot(pos[0] - dock_xy[0], pos[1] - dock_xy[1]) < 0.22 and yaw_ok and clear_for_climb)
    norm_p = normalize_climb_period(phase)
    pts = float(eg.points_by_period.get(norm_p, max(eg.points_by_period.values(), default=10.0)))
    n_st = max(1, len(eg.ladder_keys)) if (entry.spec.endgame.multi_stage and eg.ladder_keys) else 1
    eff_climb_s = effective_climb_duration_s(entry.spec.endgame, n_st)
    opp = EndgameOpportunity(
        eg.key, r_e, ready, latched, eff_climb_s,
        periods=eg.periods, points=pts, unlatch_after_auto=entry.spec.endgame.unlatch_after_auto,
        level_rank=eg.level_rank, latched_period=latched_period,
    )
    return opp, eg, dock_xy, dock_yaw, pr_e


def _select_banking_target(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    pos: tuple[float, float],
    env: BotEnvelope,
    edge_pen: dict[tuple[str, str], float],
    pos_band: bool,
    buffer_pool=None,
    phase: str = "TELEOP",
):
    targets = scenario.alliance_banking_targets(entry.alliance) if hasattr(scenario, "alliance_banking_targets") else ()
    if not targets:
        return None, None, None, None, None
    norm_p = normalize_climb_period(phase)
    best = None
    out_p = entry.spec.output
    for bt in targets:
        if bt.during_periods and not any(norm_p in str(p).upper() for p in bt.during_periods):
            continue
        stored = buffer_pool.count(entry.alliance, bt.key) if buffer_pool is not None else 0
        if stored >= bt.capacity_pieces:
            continue
        r_b, pr_b = plan_route(scenario.graph, pos, bt.approach_xy, env, edge_pen, pos_band, scenario.clearance_margin_m)
        if r_b.status != "reachable":
            continue
        rank = (r_b.travel_s or 999.0, bt.route_id, bt.key)
        if best is None or rank < best[0]:
            best = (rank, bt, r_b, pr_b, stored)
    if best is None:
        return None, None, None, None, None
    _, bt, r_b, pr_b, stored = best
    ready = hypot(pos[0] - bt.approach_xy[0], pos[1] - bt.approach_xy[1]) <= 0.45
    bank_yaw = heading_error(atan2(bt.drop_xyz[1] - bt.approach_xy[1], bt.drop_xyz[0] - bt.approach_xy[0]) - face_angle(out_p.face), 0.0)
    bid = f"bank:{bt.route_id or bt.key}"
    return BankingOpportunity(bid, r_b, ready, stored, bt.capacity_pieces, out_p.seconds_per_piece, bt.route_id), bt, bt.approach_xy, bank_yaw, pr_b


def follow_waypoints_safe(
    self_agent: AgentState,
    current_yaw: float,
    waypoints: Sequence[tuple[float, float]],
    desired_yaw: float | None,
    speed_limit: float,
    neighbors: Sequence[AgentState],
    now_s: float,
    stuck: StuckState,
    obstacles: Sequence[StaticObstacle] = (),
    bounds_xy: tuple[float, float, float, float] = (-8.0, 8.0, -3.8, 3.8),
    *,
    graph: CorridorGraph | None = None,
    env: BotEnvelope | None = None,
    clearance_margin_m: float = 0.02,
    terminal_deadband_m: float = 0.05,
    nonholonomic_stage_m: float = 0.0,
    dock_yaw: float | None = None,
) -> tuple[tuple[float, float], float, float, StuckState, bool]:
    """Steer toward the active waypoint with ramp approach deceleration, staging, and escape."""
    if not waypoints:
        return (0.0, 0.0), (current_yaw if desired_yaw is None else desired_yaw), 0.0, stuck, False
    tx, ty = waypoints[0]
    if nonholonomic_stage_m > 0.0 and dock_yaw is not None and len(waypoints) == 1:
        nx, ny = cos(dock_yaw), sin(dock_yaw)
        gx, gy = waypoints[-1]
        dx_g, dy_g = gx - self_agent.x_m, gy - self_agent.y_m
        d_goal = hypot(dx_g, dy_g)
        along = nx * dx_g + ny * dy_g
        cross = abs(-ny * dx_g + nx * dy_g)
        sx, sy = gx - nx * nonholonomic_stage_m, gy - ny * nonholonomic_stage_m
        stage_in_bounds = (
            bounds_xy[0] + 0.45 <= sx <= bounds_xy[1] - 0.45
            and bounds_xy[2] + 0.45 <= sy <= bounds_xy[3] - 0.45
        )
        d_stage = hypot(sx - self_agent.x_m, sy - self_agent.y_m)
        at_stage = d_stage <= 0.34 or (0.05 < along <= nonholonomic_stage_m + 0.25 and cross <= 0.34)
        yaw_aligned = abs(heading_error(current_yaw, dock_yaw)) <= 0.22
        need_stage = stage_in_bounds and not at_stage and (cross > 0.26 if yaw_aligned else cross > 0.12) and along > -0.30
        if need_stage:
            tx, ty = sx, sy
            desired_yaw = None
        elif at_stage and cross <= 0.34 and along > 0.05 and not yaw_aligned and d_goal > 0.20:
            return (0.0, 0.0), dock_yaw, d_goal, StuckState(self_agent.x_m, self_agent.y_m, now_s), False
        elif d_goal > 0.20:
            tx, ty = gx, gy
            desired_yaw = None
    dx, dy = tx - self_agent.x_m, ty - self_agent.y_m
    dist = hypot(dx, dy)
    if len(waypoints) == 1 and (tx, ty) == waypoints[0] and dist < terminal_deadband_m:
        return (0.0, 0.0), (current_yaw if desired_yaw is None else desired_yaw), dist, StuckState(self_agent.x_m, self_agent.y_m, now_s), False
    if dist < 1e-4:
        return (0.0, 0.0), (current_yaw if desired_yaw is None else desired_yaw), 0.0, stuck, False
    eff_limit = speed_limit
    if graph is not None:
        eff_limit = min(eff_limit, ramp_approach_speed_cap(graph, (self_agent.x_m, self_agent.y_m), env, margin_m=clearance_margin_m))
    if len(waypoints) > 1:
        speed = min(eff_limit, max(0.85, dist * 2.6))
    else:
        speed = min(eff_limit, dist * 2.4 if dist < 0.18 else max(0.30, dist * 2.4))
    polys = graph.solid_polygons if graph is not None else ()
    sv, next_stuck, escaped = steer_around_traffic(
        self_agent, (dx / dist, dy / dist), speed, neighbors, obstacles, bounds_xy, now_s, stuck, solid_polygons=polys,
    )
    return sv, (atan2(dy, dx) if desired_yaw is None else desired_yaw), dist, next_stuck, escaped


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

