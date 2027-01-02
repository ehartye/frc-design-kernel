"""Shared tactical observation builder, pin-clock tracker, and driver-profile bridge.

Used by both ``concept_kinematic.py`` (Tier 1) and ``concept_mujoco.py`` (Tier 2)
so specialized defense, custom behaviors, alliance signals and driver faults behave
identically across both simulation tiers while keeping each solver concise.
"""

from collections.abc import Callable, Collection, Mapping, Sequence
from math import atan2, hypot
from types import MappingProxyType
from typing import Any

from .ai_targets import (
    _bumper_parts_at,
    _compatible_output,
    _find_solvable_pose,
    _select_banking_target,
    _select_endgame_target,
    _select_scoring_target,
    plan_route,
)
from .concept_endgame_dock import has_elevated_only_place_port
from .concept_metrics import resolve_chute_slots_xy
from .concept_spec import (
    ConceptMatchScenario,
    RobotEntry,
    corridor_congestion,
    piece_matches,
)
from .corridor_nav import (
    BotEnvelope,
    PlannedRoute,
    escape_ceiling_zones,
    segment_crosses_blocked_zone,
)
from .corridor_nav_helpers import preserve_forward_path
from .driver_profile import DriverRuntime, apply_driver_execution, filter_observation_for_driver
from .phase_zones import active_forbidden_rules, point_in_forbidden_zone
from .role_ai import match_policy_area, step_role_ai
from .stock_sweep import compute_sweep_bonus_and_chord, retain_pursuit_candidate
from .role_types import (
    CorridorOpportunity,
    DefendOpportunity,
    PeerObservation,
    RoleDecision,
    RoleState,
    Route,
    ScoreOpportunity,
    StockOption,
    WorldObservation,
)
from .traffic import AgentState


from .ai_observation_stock import (
    _append_station_slot_options, _append_target_coords, _build_floor_stock_options,
    _collect_stock_candidates, _select_stratified_candidates,
)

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
        bool(mod_names & {"defend_zone", "source_denier", "pin_and_release", "corridor_warden", "shot_blocker"}) or has_custom,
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


def _build_tactical_peer_and_corridor_obs(
    entry, scenario, pos, env, edge_pen, pos_band, agents_now, held_counts, active_actions, pin_timers, t, auto_end, coords, planned,
):
    rid, pol = entry.id, entry.policy
    needs_corridors, needs_peer_routes = _policy_routing_needs(pol)
    alliances = {r.id: r.alliance for r in scenario.robots}
    peers, defend_opp, p_coords, p_planned = _build_peers(
        entry, scenario, pos, env, edge_pen, pos_band, agents_now, held_counts, active_actions, pin_timers, t, auto_end, plan_routes=needs_peer_routes,
    )
    coords.update(p_coords)
    planned.update(p_planned)
    corridors, c_coords, c_planned = _build_corridors(entry, scenario, pos, env, edge_pen, pos_band, agents_now, alliances) if needs_corridors else ((), {}, {})
    coords.update(c_coords)
    planned.update(c_planned)
    return peers, defend_opp, corridors


def _should_reserve_post_climb_piece(
    spec, pol, eg_opp, latched: bool, phase_ctrl: str, rem_match_s: float, sel_out,
) -> bool:
    if not (spec.endgame.enabled and has_elevated_only_place_port(spec) and eg_opp is not None and not latched):
        return False
    eg_beh = next((b for b in pol.behaviors if b.module == "endgame_climb"), None)
    if eg_beh is None or phase_ctrl not in ("TELEOP", "DRIVER_OPERATED"):
        return False
    eg_cfg_p = str(eg_beh.params.get("period", "TELEOP")).strip().upper()
    eg_start_s = float(eg_beh.params.get("start_remaining_s", 16.0))
    return eg_cfg_p in ("TELEOP", "BOTH") and rem_match_s <= eg_start_s + 4.0 and (sel_out is None or sel_out.kind == "ranged")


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
    cooling_keys: Collection[str] = (), partner_goals: Collection[str] = (), prepared_obs: Sequence = (),
    store_priority_fn=None, supply_queues: Mapping[str, Sequence[int]] | None = None,
    climbing_active: bool = False, latched_ids: Collection[str] = (),
    buffer_pool=None, latched_period: str | None = None, latched_key: str | None = None,
    partner_endgame_xys: Sequence[tuple[float, float]] = (),
    prev_goal_id: str | None = None, force_graph_route: bool = False,
    forbidden_zones: Mapping | None = None,
    ballistic_cache: dict | None = None,
    park_platforms: Mapping | None = None,
    bay_saturated_fn: Callable[..., bool] | None = None,
) -> tuple[WorldObservation, dict[str, tuple[float, float]], dict[str, PlannedRoute], bool, dict[str, Any]]:
    """Build a complete ``WorldObservation`` including peers, corridors and alliance signals."""
    rid, spec, pol = entry.id, entry.spec, entry.policy
    active_fzones = active_forbidden_rules(forbidden_zones, entry.alliance, phase_ctrl)
    edge_pen = corridor_congestion(scenario.graph, [a for k, a in agents_now.items() if k != rid])
    in_band_fn = scenario.passage_band_check or (lambda _p: False)
    area_fn = scenario.area_classifier or (lambda _p, src: src)
    pos_band = in_band_fn((pos[0], pos[1], 0.0)) or force_graph_route
    gone = inactive_idx or set()
    seeds = scenario.stock if stock_seeds is None else stock_seeds
    w_res = window_fn(entry.alliance, t)
    w_open, w_next = w_res[0], w_res[1]
    w_rem = w_res[2] if len(w_res) >= 3 else None
    cands, held_kinds, ferry_tgt = _collect_stock_candidates(
        entry, scenario, pos, stock_xyz, seeds, held_ids, all_held_idx, in_flight_idx, gone, in_band_fn, area_fn,
        w_open=w_open, cooling_keys=cooling_keys, forbidden_rules=active_fzones,
    )

    station_yaws: dict[str, float] = {}
    stock_opts, coords, planned = _build_floor_stock_options(
        entry, scenario, pos, yaw, env, edge_pen, pos_band, cands, held_ids, claimed,
        partner_goals, cooling_keys, prev_goal_id, in_band_fn, area_fn, forbidden_rules=active_fzones,
    )

    partner_xys = [(agents_now[r.id].x_m, agents_now[r.id].y_m) for r in scenario.robots if r.id != rid and r.alliance == entry.alliance]
    _append_station_slot_options(
        entry, scenario, pos, env, edge_pen, pos_band, phase_ctrl, held_kinds, ferry_tgt,
        seeds, stock_xyz, all_held_idx, in_flight_idx, gone, in_band_fn, claimed,
        partner_goals, partner_xys, supply_queues, stock_opts, coords, planned, station_yaws, prev_goal_id,
    )
    stock_opts.sort(key=lambda o: (0 if o.route.status == "reachable" else 1, o.route.travel_s if o.route.travel_s is not None else 1e9, o.target_id))

    other_xys = [(agents_now[r.id].x_m, agents_now[r.id].y_m) for r in scenario.robots if r.id != rid]
    score_opp, sel_tgt, sel_out, sel_pose, pr_s = _select_scoring_target(
        entry, scenario, pos, vel, yaw, env, edge_pen, pos_band, held_kinds,
        occupied_targets or {}, other_xys, launch_guards or {}, w_open, w_next,
        cooling_keys=cooling_keys, partner_goal_ids=partner_goals, prepared_obs=prepared_obs,
        store_priority_fn=store_priority_fn, w_rem=w_rem, prev_goal_id=prev_goal_id,
        ballistic_cache=ballistic_cache, bay_saturated_fn=bay_saturated_fn,
    )
    if score_opp is not None and sel_pose is not None and pr_s is not None:
        coords[score_opp.target_id], planned[score_opp.target_id] = sel_pose, pr_s

    peers, defend_opp, corridors = _build_tactical_peer_and_corridor_obs(
        entry, scenario, pos, env, edge_pen, pos_band, agents_now, held_counts, active_actions, pin_timers, t, auto_end, coords, planned,
    )

    busy_partner_xys = tuple(partner_endgame_xys) or tuple(
        (agents_now[r.id].x_m, agents_now[r.id].y_m) for r in scenario.robots
        if r.id != rid and r.alliance == entry.alliance and (r.id in latched_ids or active_actions.get(r.id) == "climb")
    )
    ferry_opp, eg_opp, sel_eg, eg_pose, eg_yaw, bank_opp, sel_bank, bank_yaw = _append_target_coords(
        entry, scenario, pos, yaw, env, edge_pen, pos_band, latched, partner_xys, cooling_keys,
        prepared_obs, climbing_active, busy_partner_xys, phase_ctrl, latched_period, latched_key,
        buffer_pool, ferry_tgt, coords, planned, park_platforms=park_platforms,
    )

    opp_a = "RED" if entry.alliance == "BLUE" else "BLUE"
    auto_rem = max(0.0, auto_end - t) if phase_ctrl == "AUTONOMOUS" else None
    rem_match_s = max(0.0, match_end - t)
    reserve_pc = _should_reserve_post_climb_piece(spec, pol, eg_opp, latched, phase_ctrl, rem_match_s, sel_out)
    obs = WorldObservation(
        t, odo, phase_ctrl, enabled, True, rem_match_s, held_ids, spec.capacity, False,
        tuple(stock_opts), score_opp, ferry_opp, defend_opp, eg_opp, (), len(cands),
        scores.get(entry.alliance, 0.0) - scores.get(opp_a, 0.0),
        self_id=rid, alliance=entry.alliance, pose_xy=pos, vel_xy=vel, yaw_rad=yaw,
        peers=tuple(peers), corridors=corridors,
        alliance_signals=MappingProxyType(dict(alliance_signals)), seed=scenario.field_seed,
        auto_remaining_s=auto_rem, banking_target=bank_opp, latched_period=latched_period,
        reserve_post_climb_piece=reserve_pc,
    )
    meta = {"score_target": sel_tgt, "output_port": sel_out, "score_pose": sel_pose, "endgame_target": sel_eg,
            "endgame_pose": eg_pose, "endgame_yaw": eg_yaw, "station_yaws": station_yaws,
            "bank_target": sel_bank, "bank_yaw": bank_yaw, "reserve_post_climb_piece": reserve_pc}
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
    *,
    prev_goal_id: str | None = None,
    prev_path: Sequence[tuple[float, float]] = (),
    force_replan: bool = False,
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
            in_band_fn((obs.pose_xy[0], obs.pose_xy[1], 0.0)) or state.stall_count >= 1, scenario.clearance_margin_m,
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
    waypoints = preserve_forward_path(prev_goal_id, dec.goal_id, prev_path, waypoints, force_replan=force_replan)
    return nxt_state, dec, waypoints, counts
