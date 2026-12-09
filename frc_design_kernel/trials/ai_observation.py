"""Shared tactical observation builder, pin-clock tracker, and driver-profile bridge.

Used by both ``concept_kinematic.py`` (Tier 1) and ``concept_mujoco.py`` (Tier 2)
so specialized defense, custom behaviors, alliance signals and driver faults behave
identically across both simulation tiers while keeping each solver concise.
"""

from collections.abc import Callable, Mapping, Sequence
from math import cos, hypot, sin
from types import MappingProxyType
from typing import Any

from .concept_field import launch_zone_allows
from .concept_season_env import compute_muzzle_xyz
from .concept_spec import (
    ConceptMatchScenario,
    EndgameTargetSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    corridor_congestion,
    piece_matches,
    solve_ballistic_lead,
)
from .corridor_nav import (
    BotEnvelope,
    CorridorGraph,
    PlannedRoute,
    escape_ceiling_zones,
    segment_crosses_blocked_zone,
)
from .driver_profile import DriverRuntime, apply_driver_execution, filter_observation_for_driver
from .role_ai import match_policy_area, step_role_ai
from .role_types import (
    CorridorOpportunity,
    DefendOpportunity,
    EndgameOpportunity,
    PeerObservation,
    RoleDecision,
    RoleState,
    Route,
    ScoreOpportunity,
    StockOption,
    WorldObservation,
)
from .traffic import AgentState


def plan_route(
    graph: CorridorGraph,
    start_xy: tuple[float, float],
    goal_xy: tuple[float, float],
    env: BotEnvelope,
    edge_pen: dict[tuple[str, str], float],
    in_band: bool,
    margin_m: float = 0.02,
) -> tuple[Route, PlannedRoute]:
    """Plan a corridor-graph route and wrap it into a tactical ``Route`` summary."""
    pr = graph.plan_route(
        (float(start_xy[0]), float(start_xy[1])),
        (float(goal_xy[0]), float(goal_xy[1])),
        env,
        margin_m=margin_m,
        direct_same_region=not in_band,
        edge_penalties_s=edge_pen,
    )
    return (Route("reachable", pr.distance_m, pr.travel_s) if pr.status == "reachable" else Route("blocked")), pr


def update_pin_timers(
    robots: Sequence[RobotEntry],
    positions_xy: Mapping[str, tuple[float, float]],
    dt: float,
    pin_timers: dict[tuple[str, str], float],
    *,
    contact_radius_m: float = 1.20,
    release_radius_m: float = 1.45,
) -> None:
    """Update per-pair opponent proximity pin timers in place."""
    for a in robots:
        ax, ay = positions_xy[a.id]
        for b in robots:
            if a.alliance == b.alliance:
                continue
            bx, by = positions_xy[b.id]
            d = hypot(ax - bx, ay - by)
            key = (a.id, b.id)
            if d <= contact_radius_m:
                pin_timers[key] = pin_timers.get(key, 0.0) + dt
            elif d >= release_radius_m:
                pin_timers[key] = 0.0


def _policy_routing_needs(pol) -> tuple[bool, bool]:
    mod_names = {b.module for b in pol.behaviors}
    has_custom = any(m.startswith("custom:") for m in mod_names)
    return (
        ("corridor_warden" in mod_names) or has_custom,
        bool(mod_names & {"defend_zone", "source_denier", "pin_and_release", "corridor_warden"}) or has_custom,
    )


def _in_legal_defend_zone(peer_xy: tuple[float, float], scenario: ConceptMatchScenario) -> bool:
    x_lo, x_hi, _, _ = scenario.bounds_xy
    return (x_lo + 1.1) <= peer_xy[0] <= (x_hi - 1.1)


def _build_corridors(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    pos: tuple[float, float],
    env: BotEnvelope,
    edge_pen: dict[tuple[str, str], float],
    pos_band: bool,
    agents_now: Mapping[str, AgentState],
    alliances: Mapping[str, str],
) -> tuple[tuple[CorridorOpportunity, ...], dict[str, tuple[float, float]], dict[str, PlannedRoute]]:
    seen: set[tuple[str, str]] = set()
    items: list[CorridorOpportunity] = []
    coords: dict[str, tuple[float, float]] = {}
    planned: dict[str, PlannedRoute] = {}
    for edge in scenario.graph.edges:
        pair = (edge.from_id, edge.to_id)
        rev = (edge.to_id, edge.from_id)
        if pair in seen or (edge.bidirectional and rev in seen):
            continue
        seen.add(pair)
        a, b = scenario.graph.points[edge.from_id], scenario.graph.points[edge.to_id]
        mid = (0.5 * (a.x_m + b.x_m), 0.5 * (a.y_m + b.y_m))
        cid = edge.tag or f"{edge.from_id}->{edge.to_id}"
        r_c, pr_c = plan_route(scenario.graph, pos, mid, env, edge_pen, pos_band, scenario.clearance_margin_m)
        opp_t, ally_t = 0, 0
        for aid, ag in agents_now.items():
            if aid == entry.id:
                continue
            if hypot(ag.x_m - mid[0], ag.y_m - mid[1]) <= 1.8:
                if alliances.get(aid) == entry.alliance:
                    ally_t += 1
                else:
                    opp_t += 1
        items.append(CorridorOpportunity(cid, edge.tag, mid, edge.max_width_m, edge.max_height_m, r_c, opp_t, ally_t))
        coords[cid], planned[cid] = mid, pr_c
    return tuple(items), coords, planned


def _build_peers(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    pos: tuple[float, float],
    env: BotEnvelope,
    edge_pen: dict[tuple[str, str], float],
    pos_band: bool,
    agents_now: Mapping[str, AgentState],
    held_counts: Mapping[str, int],
    active_actions: Mapping[str, str],
    pin_timers: Mapping[tuple[str, str], float],
    t: float,
    auto_end: float,
    plan_routes: bool = True,
) -> tuple[tuple[PeerObservation, ...], DefendOpportunity | None, dict[str, tuple[float, float]], dict[str, PlannedRoute]]:
    peers: list[PeerObservation] = []
    coords: dict[str, tuple[float, float]] = {}
    planned: dict[str, PlannedRoute] = {}
    nearest_opp: tuple[float, RobotEntry, Route] | None = None
    for other in scenario.robots:
        if other.id == entry.id:
            continue
        ag = agents_now[other.id]
        oxy = (ag.x_m, ag.y_m)
        if plan_routes:
            r_p, pr_p = plan_route(scenario.graph, pos, oxy, env, edge_pen, pos_band, scenario.clearance_margin_m)
            coords[other.id], planned[other.id] = oxy, pr_p
        else:
            d_peer = hypot(oxy[0] - pos[0], oxy[1] - pos[1])
            r_p = Route("reachable", d_peer, d_peer / max(0.5, env.speed_mps))
            coords[other.id] = oxy
        legal = _in_legal_defend_zone(oxy, scenario)
        pin_s = pin_timers.get((entry.id, other.id), 0.0)
        peers.append(PeerObservation(
            other.id, other.alliance, other.alliance == entry.alliance, oxy, (ag.vx_mps, ag.vy_mps),
            held_counts.get(other.id, 0), active_actions.get(other.id, "stop"), r_p, legal, pin_s, 3.0,
        ))
        if other.alliance != entry.alliance:
            d = hypot(oxy[0] - pos[0], oxy[1] - pos[1])
            if nearest_opp is None or d < nearest_opp[0]:
                nearest_opp = (d, other, r_p)
    defend_opp = None
    if t >= auto_end and nearest_opp is not None:
        _, opp, r_d = nearest_opp
        ag = agents_now[opp.id]
        defend_opp = DefendOpportunity(opp.id, r_d, _in_legal_defend_zone((ag.x_m, ag.y_m), scenario), pin_timers.get((entry.id, opp.id), 0.0), 3.0)
    return tuple(peers), defend_opp, coords, planned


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
) -> tuple[tuple[float, float], bool, RouteSummary | None, PlannedRoute | None]:
    poses = list(tgt.resolved_poses)
    ordered: list[tuple[float, tuple[float, float], RouteSummary, PlannedRoute]] = []
    min_clear = max(0.75, hypot(entry.spec.bumper_x_m, entry.spec.bumper_y_m) * 0.85)
    for p in poses:
        if out.kind == "ranged":
            muzzle = compute_muzzle_xyz(p, 0.0, entry.spec, out, tgt.center_xyz[:2])
            if solve_ballistic_lead(muzzle, tgt.center_xyz, out) is None:
                continue
        r_s, pr_s = plan_route(scenario.graph, pos, p, env, edge_pen, pos_band, scenario.clearance_margin_m)
        if r_s.status != "reachable":
            continue
        crowded = any(hypot(p[0] - px, p[1] - py) < min_clear for px, py in other_xys)
        ordered.append(((100.0 if crowded else 0.0) + (r_s.travel_s or 0.0), crowded, p, r_s, pr_s))
    if ordered:
        ordered.sort(key=lambda row: row[0])
        _, is_crowded, best_p, r_s, pr_s = ordered[0]
        if not is_crowded:
            return best_p, True, r_s, pr_s
        bx0, bx1, by0, by1 = scenario.bounds_xy
        tx, ty = tgt.center_xyz[0], tgt.center_xyz[1]
        dx, dy = best_p[0] - tx, best_p[1] - ty
        dn = hypot(dx, dy)
        ux, uy = (dx / dn, dy / dn) if dn > 1e-4 else ((-1.0 if entry.alliance == "BLUE" else 1.0), 0.0)
        if out.kind == "ranged":
            lx, ly = -uy, ux
            for off in (0.95, -0.95, 1.45, -1.45):
                cand = (best_p[0] + lx * off, best_p[1] + ly * off)
                if not (bx0 + 0.5 <= cand[0] <= bx1 - 0.5 and by0 + 0.5 <= cand[1] <= by1 - 0.5):
                    continue
                if any(hypot(cand[0] - px, cand[1] - py) < min_clear for px, py in other_xys):
                    continue
                if not launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(cand, 0.0, entry)):
                    continue
                if solve_ballistic_lead(compute_muzzle_xyz(cand, 0.0, entry.spec, out, tgt.center_xyz[:2]), tgt.center_xyz, out) is None:
                    continue
                r_c, pr_c = plan_route(scenario.graph, pos, cand, env, edge_pen, pos_band, scenario.clearance_margin_m)
                if r_c.status == "reachable":
                    return cand, True, r_c, pr_c
        else:
            cand = (best_p[0] + ux * 0.95, best_p[1] + uy * 0.95)
            if bx0 + 0.5 <= cand[0] <= bx1 - 0.5 and by0 + 0.5 <= cand[1] <= by1 - 0.5:
                if not any(hypot(cand[0] - px, cand[1] - py) < min_clear for px, py in other_xys):
                    r_c, pr_c = plan_route(scenario.graph, pos, cand, env, edge_pen, pos_band, scenario.clearance_margin_m)
                    if r_c.status == "reachable":
                        return cand, True, r_c, pr_c
        return best_p, True, r_s, pr_s
    if out.kind == "place":
        return poses[0], False, None, None
    # Search radial fallback poses along the target-to-shoot line inside bounds and launch zones.
    tx, ty = tgt.center_xyz[0], tgt.center_xyz[1]
    bx0, bx1, by0, by1 = scenario.bounds_xy
    dx, dy = tgt.shoot_xy[0] - tx, tgt.shoot_xy[1] - ty
    dn = hypot(dx, dy)
    ux, uy = (dx / dn, dy / dn) if dn > 1e-4 else ((-1.0 if entry.alliance == "BLUE" else 1.0), 0.0)
    for dist in (1.0, 1.5, 2.0, 2.5, 3.0, 3.6, 4.2, 5.0):
        cand = (tx + ux * dist, ty + uy * dist)
        if not (bx0 + 0.4 <= cand[0] <= bx1 - 0.4 and by0 + 0.4 <= cand[1] <= by1 - 0.4):
            continue
        if not launch_zone_allows(launch_guards, entry.alliance, tgt.opening_key, _bumper_parts_at(cand, 0.0, entry)):
            continue
        if solve_ballistic_lead(compute_muzzle_xyz(cand, 0.0, entry.spec, out, tgt.center_xyz[:2]), tgt.center_xyz, out) is None:
            continue
        r_s, pr_s = plan_route(scenario.graph, pos, cand, env, edge_pen, pos_band, scenario.clearance_margin_m)
        if r_s.status == "reachable":
            return cand, True, r_s, pr_s
    r_fb, pr_fb = plan_route(scenario.graph, pos, poses[0], env, edge_pen, pos_band, scenario.clearance_margin_m)
    return poses[0], False, (r_fb if r_fb.status == "reachable" else None), (pr_fb if r_fb.status == "reachable" else None)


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
    partner_xys: Sequence[tuple[float, float]],
    launch_guards: Mapping,
    w_open: bool,
    w_next: float | None,
) -> tuple[ScoreOpportunity | None, ScoringTargetSpec | None, OutputPortSpec | None, tuple[float, float] | None, PlannedRoute | None]:
    targets = scenario.alliance_scoring_targets(entry.alliance)
    best = None
    for tgt in targets:
        if tgt.max_pieces is not None and occupied_targets.get(tgt.resolved_id, 0) >= tgt.max_pieces:
            continue
        if held_kinds and tgt.piece_kinds and not any(piece_matches((pk,), held_kinds[0]) for pk in tgt.piece_kinds):
            continue
        out = _compatible_output(entry, tgt, held_kinds[0] if held_kinds else None)
        if out is None:
            continue
        pose_xy, ok_pose, r_s, pr_s = _find_solvable_pose(
            entry, scenario, pos, env, edge_pen, pos_band, tgt, out, partner_xys, launch_guards
        )
        if r_s is None or r_s.status != "reachable":
            continue
        key = (-tgt.priority, 0 if ok_pose else 1, r_s.travel_s or 999.0, tgt.resolved_id)
        if best is None or key < best[0]:
            best = (key, tgt, out, pose_xy, ok_pose, r_s, pr_s)
    if best is None:
        return None, None, None, None, None
    _, tgt, out, pose_xy, ok_pose, r_s, pr_s = best
    if out.kind == "place":
        at_shoot = hypot(pos[0] - pose_xy[0], pos[1] - pose_xy[1]) < max(0.42, out.stand_off_max_m + 0.25)
    elif out.fires_while_moving:
        muzzle = compute_muzzle_xyz(pos, yaw, entry.spec, out, tgt.center_xyz[:2])
        sol_ok = solve_ballistic_lead(muzzle, tgt.center_xyz, out, vel) is not None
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
            and (not ok_pose or solve_ballistic_lead(muzzle_here, tgt.center_xyz, out) is not None)
        )
    svc_s = out.seconds_per_piece
    if out.kind == "place" and out.lift_rate_mps:
        svc_s += max(0.0, tgt.center_xyz[2] - entry.spec.stowed_height_m) / out.lift_rate_mps
    opp = ScoreOpportunity(tgt.resolved_id, r_s, at_shoot, w_open, w_next, svc_s)
    return opp, tgt, out, pose_xy, pr_s


def _select_endgame_target(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    pos: tuple[float, float],
    env: BotEnvelope,
    edge_pen: dict[tuple[str, str], float],
    pos_band: bool,
    latched: bool,
    partner_xys: Sequence[tuple[float, float]],
) -> tuple[EndgameOpportunity | None, EndgameTargetSpec | None, tuple[float, float] | None, PlannedRoute | None]:
    if not entry.spec.endgame.enabled:
        return None, None, None, None
    targets = scenario.alliance_endgame_targets(entry.alliance)
    best = None
    for eg in targets:
        for pose_xy in eg.resolved_poses:
            crowded = any(hypot(pose_xy[0] - px, pose_xy[1] - py) < 0.42 for px, py in partner_xys)
            r_e, pr_e = plan_route(scenario.graph, pos, pose_xy, env, edge_pen, pos_band, scenario.clearance_margin_m)
            if r_e.status != "reachable":
                continue
            rank = (1 if crowded else 0, r_e.travel_s or 999.0, eg.key)
            if best is None or rank < best[0]:
                best = (rank, eg, pose_xy, r_e, pr_e)
    if best is None:
        return None, None, None, None
    _, eg, pose_xy, r_e, pr_e = best
    opp = EndgameOpportunity(eg.key, r_e, hypot(pos[0] - pose_xy[0], pos[1] - pose_xy[1]) < 0.34, latched, entry.spec.endgame.climb_s)
    return opp, eg, pose_xy, pr_e


def _collect_stock_candidates(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    pos: tuple[float, float],
    stock_xyz: Sequence[tuple[float, float, float]],
    seeds: Sequence,
    held_ids: tuple[str, ...],
    all_held_idx: set[int],
    in_flight_idx: set[int],
    gone: set[int],
    in_band_fn: Callable[[tuple[float, float, float]], bool],
    area_fn: Callable[[tuple[float, float, float], str], str],
) -> tuple[list, tuple[str, ...], Any]:
    spec, pol = entry.spec, entry.policy
    allowed_kinds = {
        pk for tgt in scenario.alliance_scoring_targets(entry.alliance)
        if _compatible_output(entry, tgt) is not None for pk in tgt.piece_kinds
    }
    ferry_tgt = next((t_i for t_i in scenario.alliance_scoring_targets(entry.alliance) if t_i.ferry_xy is not None), None)
    if held_ids:
        held_set = set(held_ids)
        held_kind_map = {s.piece_id: s.kind for s in seeds if s.piece_id in held_set}
        held_kinds = tuple(held_kind_map[h] for h in held_ids if h in held_kind_map)
    else:
        held_kinds = ()
    cands, opp_tag = [], (" red " if entry.alliance == "BLUE" else " blue ")
    kind_ok: dict[str, bool] = {}
    inp_cache: dict[tuple[str, int], Any] = {}
    px, py = pos[0], pos[1]
    has_areas = bool(pol.areas)
    for idx, seed in enumerate(seeds):
        if idx in all_held_idx or idx in in_flight_idx or idx in gone:
            continue
        ok = kind_ok.get(seed.kind)
        if ok is None:
            ok = (
                (not allowed_kinds or ferry_tgt is not None or any(piece_matches((ak,), seed.kind) for ak in allowed_kinds))
                and spec.can_hold_piece(seed.kind, held_kinds)
            )
            kind_ok[seed.kind] = ok
        if not ok:
            continue
        p = stock_xyz[idx]
        if in_band_fn((p[0], p[1], p[2])):
            continue
        ik = (seed.kind, round(p[2] * 200.0))
        if ik in inp_cache:
            inp = inp_cache[ik]
        else:
            inp = spec.matching_input(seed.kind, p[2])
            inp_cache[ik] = inp
        if inp is None:
            continue
        if has_areas:
            area = area_fn((p[0], p[1], p[2]), seed.area)
            if match_policy_area(area, pol.areas, opp_tag) is None:
                continue
        else:
            area = None
        cands.append((hypot(p[0] - px, p[1] - py), seed.piece_id, area, p, seed.area, inp))
    cands.sort(key=lambda r: r[0])
    return cands, held_kinds, ferry_tgt


def build_tactical_observation(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    *,
    t: float,
    auto_end: float,
    match_end: float,
    phase_ctrl: str,
    enabled: bool,
    pos: tuple[float, float],
    vel: tuple[float, float],
    yaw: float,
    odo: float,
    env: BotEnvelope,
    held_ids: tuple[str, ...],
    latched: bool,
    stock_xyz: Sequence[tuple[float, float, float]],
    all_held_idx: set[int],
    in_flight_idx: set[int],
    claimed: set[str],
    agents_now: Mapping[str, AgentState],
    held_counts: Mapping[str, int],
    active_actions: Mapping[str, str],
    pin_timers: Mapping[tuple[str, str], float],
    scores: Mapping[str, float],
    alliance_signals: Mapping[str, Any],
    window_fn: Callable[[str, float], tuple[bool, float | None]],
    occupied_targets: Mapping[str, int] | None = None,
    inactive_idx: set[int] | None = None,
    launch_guards: Mapping | None = None,
    stock_seeds: Sequence | None = None,
) -> tuple[WorldObservation, dict[str, tuple[float, float]], dict[str, PlannedRoute], bool, dict[str, Any]]:
    """Build a complete ``WorldObservation`` including peers, corridors and alliance signals."""
    rid, spec, pol = entry.id, entry.spec, entry.policy
    edge_pen = corridor_congestion(scenario.graph, [a for k, a in agents_now.items() if k != rid])
    in_band_fn = scenario.passage_band_check or (lambda _p: False)
    area_fn = scenario.area_classifier or (lambda _p, src: src)
    pos_band = in_band_fn((pos[0], pos[1], 0.0))
    gone = inactive_idx or set()
    seeds = scenario.stock if stock_seeds is None else stock_seeds
    cands, held_kinds, ferry_tgt = _collect_stock_candidates(
        entry, scenario, pos, stock_xyz, seeds, held_ids, all_held_idx, in_flight_idx, gone, in_band_fn, area_fn,
    )

    stock_opts, coords, planned = [], {}, {}
    for _, pid, area, p, src_area, inp in cands[:12]:
        xy = (p[0], p[1])
        resolved_area = area if area is not None else area_fn((p[0], p[1], p[2]), src_area)
        r, pr = plan_route(scenario.graph, pos, xy, env, edge_pen, pos_band or in_band_fn((xy[0], xy[1], 0.0)), scenario.clearance_margin_m)
        eff_in_s = scenario.rate_limits.effective_intake_s(inp.seconds_per_piece)[0] if scenario.rate_limits else inp.seconds_per_piece
        at_in = hypot(xy[0] - pos[0], xy[1] - pos[1]) < (spec.frame_x_m / 2.0 + inp.extension_m + 0.32)
        stock_opts.append(StockOption(pid, resolved_area, r, at_in, claimed_by_partner=(pid in claimed), score_reserve_s=3.5, service_s=eff_in_s))
        coords[pid], planned[pid] = xy, pr

    partner_xys = [(agents_now[r.id].x_m, agents_now[r.id].y_m) for r in scenario.robots if r.id != rid and r.alliance == entry.alliance]
    other_xys = [(agents_now[r.id].x_m, agents_now[r.id].y_m) for r in scenario.robots if r.id != rid]
    w_open, w_next = window_fn(entry.alliance, t)
    score_opp, sel_tgt, sel_out, sel_pose, pr_s = _select_scoring_target(
        entry, scenario, pos, vel, yaw, env, edge_pen, pos_band, held_kinds,
        occupied_targets or {}, other_xys, launch_guards or {}, w_open, w_next,
    )
    if score_opp is not None and sel_pose is not None and pr_s is not None:
        coords[score_opp.target_id], planned[score_opp.target_id] = sel_pose, pr_s

    ferry_opp = None
    if ferry_tgt is not None and ferry_tgt.ferry_xy is not None:
        r_f, pr_f = plan_route(scenario.graph, pos, ferry_tgt.ferry_xy, env, edge_pen, pos_band, scenario.clearance_margin_m)
        fid = f"ferry:{entry.alliance.lower()}"
        ferry_opp = ScoreOpportunity(fid, r_f, hypot(pos[0] - ferry_tgt.ferry_xy[0], pos[1] - ferry_tgt.ferry_xy[1]) < 1.25, True, 0.0, spec.output.seconds_per_piece)
        coords[fid], planned[fid] = ferry_tgt.ferry_xy, pr_f

    needs_corridors, needs_peer_routes = _policy_routing_needs(pol)
    alliances = {r.id: r.alliance for r in scenario.robots}
    peers, defend_opp, p_coords, p_planned = _build_peers(
        entry, scenario, pos, env, edge_pen, pos_band, agents_now, held_counts, active_actions, pin_timers, t, auto_end, plan_routes=needs_peer_routes,
    )
    coords.update(p_coords); planned.update(p_planned)
    corridors, c_coords, c_planned = _build_corridors(entry, scenario, pos, env, edge_pen, pos_band, agents_now, alliances) if needs_corridors else ((), {}, {})
    coords.update(c_coords); planned.update(c_planned)

    eg_opp, sel_eg, eg_pose, pr_e = _select_endgame_target(entry, scenario, pos, env, edge_pen, pos_band, latched, partner_xys)
    if eg_opp is not None and eg_pose is not None and pr_e is not None:
        coords[eg_opp.target_id], planned[eg_opp.target_id] = eg_pose, pr_e

    opp_a = "RED" if entry.alliance == "BLUE" else "BLUE"
    obs = WorldObservation(
        t, odo, phase_ctrl, enabled, True, max(0.0, match_end - t), held_ids, spec.capacity, False,
        tuple(stock_opts), score_opp, ferry_opp, defend_opp, eg_opp, (), len(cands),
        scores.get(entry.alliance, 0.0) - scores.get(opp_a, 0.0),
        self_id=rid, alliance=entry.alliance, pose_xy=pos, vel_xy=vel, yaw_rad=yaw,
        peers=tuple(peers), corridors=corridors,
        alliance_signals=MappingProxyType(dict(alliance_signals)), seed=scenario.field_seed,
    )
    meta = {"score_target": sel_tgt, "output_port": sel_out, "score_pose": sel_pose, "endgame_target": sel_eg, "endgame_pose": eg_pose}
    return obs, coords, planned, w_open, meta


def step_robot_decision(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    state: RoleState,
    obs: WorldObservation,
    runtime: DriverRuntime,
    partner_claimed: set[str],
    planned: Mapping[str, PlannedRoute],
    env: BotEnvelope,
    agents_now: Mapping[str, AgentState],
    alliance_signals: dict[str, Any],
) -> tuple[RoleState, RoleDecision, list[tuple[float, float]], dict[str, int]]:
    """Run driver filtering -> modular arbiter -> driver execution -> waypoint resolution."""
    esc_xy = escape_ceiling_zones(
        obs.pose_xy, scenario.graph.ceiling_zones, env, margin_m=scenario.clearance_margin_m, bounds_xy=scenario.bounds_xy
    )
    if esc_xy is not None and obs.enabled:
        wake = obs.now_s + entry.policy.decision_interval_s
        dec = RoleDecision(None, "drive_to_point", "running", "ceiling_zone_escape", wake, False, "", (), esc_xy, None, "ceiling-escape")
        return state, dec, [esc_xy], {"double_commit": 0, "hesitation": 0}

    filtered_obs, _ = filter_observation_for_driver(obs, entry.driver, runtime)
    nxt_state, raw_dec = step_role_ai(entry.policy, state, filtered_obs)
    dec, counts = apply_driver_execution(obs, raw_dec, entry.driver, runtime, partner_claimed)
    if dec.signal_out is not None:
        alliance_signals[dec.signal_out[0]] = dec.signal_out[1]

    if dec.target_xy is not None:
        edge_pen = corridor_congestion(scenario.graph, [a for k, a in agents_now.items() if k != entry.id])
        in_band_fn = scenario.passage_band_check or (lambda _p: False)
        _, pr = plan_route(
            scenario.graph, obs.pose_xy, dec.target_xy, env, edge_pen,
            in_band_fn((obs.pose_xy[0], obs.pose_xy[1], 0.0)), scenario.clearance_margin_m,
        )
        if pr.status == "reachable" and pr.waypoints:
            waypoints = list(pr.waypoints)
        elif not segment_crosses_blocked_zone(obs.pose_xy, dec.target_xy, scenario.graph.ceiling_zones, env, scenario.clearance_margin_m)[0]:
            waypoints = [dec.target_xy]
        else:
            waypoints = []
    elif dec.goal_id and dec.goal_id in planned:
        waypoints = list(planned[dec.goal_id].waypoints)
    else:
        waypoints = []
    return nxt_state, dec, waypoints, counts
