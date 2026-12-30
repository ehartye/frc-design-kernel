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
    w_open: bool = True,
    cooling_keys: Collection[str] = (),
    forbidden_rules: Sequence = (),
) -> tuple[list, tuple[str, ...], Any]:
    spec, pol = entry.spec, entry.policy
    allowed_kinds = {
        pk for tgt in scenario.alliance_scoring_targets(entry.alliance)
        if _compatible_output(entry, tgt) is not None for pk in tgt.piece_kinds
    }
    ferry_tgt = next((t_i for t_i in scenario.alliance_scoring_targets(entry.alliance) if t_i.ferry_xy is not None), None)
    skip_ferry_xy = (
        ferry_tgt.ferry_xy
        if (not w_open and ferry_tgt is not None and ferry_tgt.ferry_xy is not None and any(b.module == "ferry_stock" for b in pol.behaviors))
        else None
    )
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
    cooled = set(cooling_keys)
    bumper_r = hypot(spec.frame_x_m / 2.0 + spec.bumper_m, spec.frame_y_m / 2.0 + spec.bumper_m)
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
        if forbidden_rules and point_in_forbidden_zone((p[0], p[1]), forbidden_rules, bumper_r, margin_m=0.12):
            continue
        if in_band_fn((p[0], p[1], p[2])):
            continue
        if skip_ferry_xy is not None and hypot(p[0] - skip_ferry_xy[0], p[1] - skip_ferry_xy[1]) <= 1.90:
            continue
        ik = (seed.kind, round(p[2] * 200.0))
        if ik in inp_cache:
            inp = inp_cache[ik]
        else:
            inp = spec.matching_input(seed.kind, p[2])
            inp_cache[ik] = inp
        if inp is None:
            continue
        area = area_fn((p[0], p[1], p[2]), seed.area)
        if has_areas and match_policy_area(area, pol.areas, opp_tag) is None:
            continue
        cands.append((hypot(p[0] - px, p[1] - py), seed.piece_id, area, p, seed.area, inp))
    cands.sort(key=lambda r: (1 if r[1] in cooled else 0, r[0], r[1]))
    return cands, held_kinds, ferry_tgt


def _select_stratified_candidates(cands: Sequence, pol, cooling_keys: Collection[str], cap: int = 18) -> list:
    if len(cands) <= cap:
        return list(cands)
    cooled = set(cooling_keys)
    buckets: dict[str, list] = {}
    for row in cands:
        key = row[2] or row[4] or ""
        buckets.setdefault(key, []).append(row)

    def _bucket_rank(item):
        area_key, rows = item
        ap = match_policy_area(area_key, pol.areas) if pol.areas else None
        prio = ap.priority if ap is not None else 1.0
        return (1 if f"area:{area_key}" in cooled else 0, -prio, rows[0][0], area_key)

    ordered_buckets = [rows for _, rows in sorted(buckets.items(), key=_bucket_rank)]
    chosen: list = []
    seen_ids: set[str] = set()
    round_idx = 0
    while len(chosen) < cap:
        progressed = False
        for rows in ordered_buckets:
            if round_idx < len(rows):
                row = rows[round_idx]
                if row[1] not in seen_ids:
                    chosen.append(row)
                    seen_ids.add(row[1])
                    if len(chosen) >= cap:
                        break
                progressed = True
        if not progressed:
            break
        round_idx += 1
    return chosen


def _append_station_slot_options(
    entry: RobotEntry, scenario: ConceptMatchScenario, pos: tuple[float, float], env: BotEnvelope,
    edge_pen, pos_band: bool, phase_ctrl: str, held_kinds: tuple[str, ...], ferry_tgt,
    seeds: Sequence, stock_xyz: Sequence[tuple[float, float, float]],
    all_held_idx: set[int], in_flight_idx: set[int], gone: set[int],
    in_band_fn, claimed: set[str], partner_goals: Collection[str], partner_xys: Sequence[tuple[float, float]],
    supply_queues: Mapping[str, Sequence[int]] | None,
    stock_opts: list, coords: dict, planned: dict, station_yaws: dict[str, float],
    prev_goal_id: str | None = None,
) -> None:
    if not scenario.staffed_supplies:
        return
    spec, pol = entry.spec, entry.policy
    allowed_kinds = {
        pk for tgt in scenario.alliance_scoring_targets(entry.alliance)
        if _compatible_output(entry, tgt) is not None for pk in tgt.piece_kinds
    }
    opp_tag = " red " if entry.alliance == "BLUE" else " blue "
    bx0, bx1, by0, by1 = scenario.bounds_xy
    active_pts = [
        (seeds[i].kind, stock_xyz[i][0], stock_xyz[i][1])
        for i in range(len(seeds))
        if i not in all_held_idx and i not in in_flight_idx and i not in gone
        and bx0 <= stock_xyz[i][0] <= bx1 and by0 <= stock_xyz[i][1] <= by1
        and spec.matching_input(seeds[i].kind, stock_xyz[i][2]) is not None
    ]
    for sup in scenario.staffed_supplies:
        if sup.alliance.upper() != entry.alliance.upper():
            continue
        if (sup.blocked_in_auto and phase_ctrl == "AUTONOMOUS") or (supply_queues is not None and not supply_queues.get(sup.supply_id)):
            continue
        if not ((not allowed_kinds or ferry_tgt is not None or any(piece_matches((ak,), sup.kind) for ak in allowed_kinds)) and spec.can_hold_piece(sup.kind, held_kinds)):
            continue
        inp = spec.matching_input(sup.kind, min(0.025, scenario.piece_radius_m)) or spec.matching_input(sup.kind, sup.drop_xyz[2])
        if inp is None or (pol.areas and match_policy_area(sup.area, pol.areas, opp_tag) is None):
            continue
        slots_xy = resolve_chute_slots_xy(sup)
        slot_face = atan2(-float(sup.chute_dir_xyz[1]), -float(sup.chute_dir_xyz[0])) if sup.chute_top_xyz is not None else None
        base_in_s = scenario.rate_limits.effective_intake_s(inp.seconds_per_piece)[0] if scenario.rate_limits else inp.seconds_per_piece
        eff_slot_s = base_in_s + (2.2 if sup.chute_top_xyz is not None else sup.interval_s)
        for s_idx, s_xy in enumerate(slots_xy):
            slot_id = f"station:{sup.supply_id}:slot-{s_idx + 1}"
            suppress_r = 1.50 if prev_goal_id == slot_id else 1.95
            if any(pk == sup.kind and hypot(px - s_xy[0], py - s_xy[1]) <= suppress_r for pk, px, py in active_pts):
                continue
            my_d = hypot(pos[0] - s_xy[0], pos[1] - s_xy[1])
            partner_near = any(
                (d_p := hypot(px - s_xy[0], py - s_xy[1])) <= 0.92 and (d_p < my_d - 0.05 or d_p <= 0.60)
                for px, py in partner_xys
            )
            r, pr = plan_route(scenario.graph, pos, s_xy, env, edge_pen, pos_band or in_band_fn((s_xy[0], s_xy[1], 0.0)), scenario.clearance_margin_m)
            at_in = hypot(s_xy[0] - pos[0], s_xy[1] - pos[1]) < max(0.55, spec.frame_x_m / 2.0 + inp.extension_m + 0.25)
            stock_opts.append(StockOption(
                slot_id, sup.area, r, at_in,
                claimed_by_partner=(slot_id in claimed or slot_id in partner_goals or partner_near),
                score_reserve_s=3.5, service_s=eff_slot_s, xy_m=s_xy,
            ))
            coords[slot_id], planned[slot_id] = s_xy, pr
            if slot_face is not None:
                station_yaws[slot_id] = slot_face


def _append_target_coords(
    entry: RobotEntry, scenario: ConceptMatchScenario, pos: tuple[float, float], yaw: float,
    env: BotEnvelope, edge_pen: dict[tuple[str, str], float], pos_band: bool, latched: bool,
    partner_xys: Sequence[tuple[float, float]], cooling_keys: Collection[str],
    prepared_obs: Sequence, climbing_active: bool, busy_partner_xys: Sequence[tuple[float, float]],
    phase_ctrl: str, latched_period: str | None, latched_key: str | None, buffer_pool,
    ferry_tgt, coords: dict, planned: dict,
):
    ferry_opp = None
    if ferry_tgt is not None and ferry_tgt.ferry_xy is not None:
        r_f, pr_f = plan_route(scenario.graph, pos, ferry_tgt.ferry_xy, env, edge_pen, pos_band, scenario.clearance_margin_m)
        fid = f"ferry:{entry.alliance.lower()}"
        ferry_opp = ScoreOpportunity(fid, r_f, hypot(pos[0] - ferry_tgt.ferry_xy[0], pos[1] - ferry_tgt.ferry_xy[1]) < 1.25, True, 0.0, entry.spec.output.seconds_per_piece)
        coords[fid], planned[fid] = ferry_tgt.ferry_xy, pr_f
    eg_opp, sel_eg, eg_pose, eg_yaw, pr_e = _select_endgame_target(
        entry, scenario, pos, yaw, env, edge_pen, pos_band, latched, partner_xys,
        cooling_keys=cooling_keys, prepared_obs=prepared_obs, climbing_active=climbing_active,
        busy_partner_xys=busy_partner_xys, phase=phase_ctrl, latched_period=latched_period, latched_key=latched_key,
    )
    if eg_opp is not None and eg_pose is not None and pr_e is not None:
        coords[eg_opp.target_id], planned[eg_opp.target_id] = eg_pose, pr_e
    bank_opp, sel_bank, bank_pose, bank_yaw, pr_b = _select_banking_target(
        entry, scenario, pos, env, edge_pen, pos_band, buffer_pool=buffer_pool, phase=phase_ctrl,
    )
    if bank_opp is not None and bank_pose is not None and pr_b is not None:
        coords[bank_opp.target_id], planned[bank_opp.target_id] = bank_pose, pr_b
    return ferry_opp, eg_opp, sel_eg, eg_pose, eg_yaw, bank_opp, sel_bank, bank_yaw


def _build_floor_stock_options(
    entry: RobotEntry, scenario: ConceptMatchScenario, pos: tuple[float, float], yaw: float, env: BotEnvelope,
    edge_pen, pos_band: bool, cands: Sequence, held_ids: tuple[str, ...], claimed: set[str],
    partner_goals: Collection[str], cooling_keys: Collection[str], prev_goal_id: str | None, in_band_fn, area_fn,
    forbidden_rules: Sequence = (),
) -> tuple[list, dict, dict]:
    spec, pol = entry.spec, entry.policy
    area_pts: dict[str, list[tuple[float, float]]] = {}
    for row in cands:
        area_pts.setdefault(row[2] or row[4] or "", []).append((row[3][0], row[3][1]))
    rem_cap = max(0, spec.capacity - len(held_ids))
    bumper_r = hypot(spec.frame_x_m / 2.0 + spec.bumper_m, spec.frame_y_m / 2.0 + spec.bumper_m)
    selected = retain_pursuit_candidate(_select_stratified_candidates(cands, pol, cooling_keys), cands, prev_goal_id)
    stock_opts, coords, planned = [], {}, {}
    for _, pid, area, p, src_area, inp in selected:
        xy = (p[0], p[1])
        resolved_area = area if area is not None else area_fn((p[0], p[1], p[2]), src_area)
        r, pr = plan_route(scenario.graph, pos, xy, env, edge_pen, pos_band or in_band_fn((xy[0], xy[1], 0.0)), scenario.clearance_margin_m)
        bonus_m, sweep_xy = compute_sweep_bonus_and_chord(
            pos, yaw, xy, area_pts.get(area or src_area or "", ()), inp.width_m, scenario.piece_radius_m,
            bumper_r, rem_cap, scenario.bounds_xy, scenario.graph.solid_polygons, in_band_fn, spec.stowed_height_m,
            forbidden_rules=forbidden_rules, max_chord_dist_m=2.6,
        )
        if sweep_xy is not None and pr.status == "reachable" and hypot(xy[0] - pos[0], xy[1] - pos[1]) <= 2.6:
            pr = PlannedRoute(pr.status, pr.distance_m, pr.travel_s, (*pr.waypoints, sweep_xy), pr.edge_tags, pr.blocked_reasons)
        eff_in_s = scenario.rate_limits.effective_intake_s(inp.seconds_per_piece)[0] if scenario.rate_limits else inp.seconds_per_piece
        at_in = hypot(xy[0] - pos[0], xy[1] - pos[1]) < (spec.frame_x_m / 2.0 + inp.extension_m + 0.32)
        stock_opts.append(StockOption(
            pid, resolved_area, r, at_in, claimed_by_partner=(pid in claimed or pid in partner_goals),
            score_reserve_s=3.5, service_s=eff_in_s, xy_m=xy, sweep_bonus_m=bonus_m,
        ))
        coords[pid], planned[pid] = xy, pr
    return stock_opts, coords, planned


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
        ballistic_cache=ballistic_cache,
    )
    if score_opp is not None and sel_pose is not None and pr_s is not None:
        coords[score_opp.target_id], planned[score_opp.target_id] = sel_pose, pr_s

    needs_corridors, needs_peer_routes = _policy_routing_needs(pol)
    alliances = {r.id: r.alliance for r in scenario.robots}
    peers, defend_opp, p_coords, p_planned = _build_peers(
        entry, scenario, pos, env, edge_pen, pos_band, agents_now, held_counts, active_actions, pin_timers, t, auto_end, plan_routes=needs_peer_routes,
    )
    coords.update(p_coords); planned.update(p_planned)
    corridors, c_coords, c_planned = _build_corridors(entry, scenario, pos, env, edge_pen, pos_band, agents_now, alliances) if needs_corridors else ((), {}, {})
    coords.update(c_coords); planned.update(c_planned)

    busy_partner_xys = tuple(partner_endgame_xys) or tuple(
        (agents_now[r.id].x_m, agents_now[r.id].y_m) for r in scenario.robots
        if r.id != rid and r.alliance == entry.alliance and (r.id in latched_ids or active_actions.get(r.id) == "climb")
    )
    ferry_opp, eg_opp, sel_eg, eg_pose, eg_yaw, bank_opp, sel_bank, bank_yaw = _append_target_coords(
        entry, scenario, pos, yaw, env, edge_pen, pos_band, latched, partner_xys, cooling_keys,
        prepared_obs, climbing_active, busy_partner_xys, phase_ctrl, latched_period, latched_key,
        buffer_pool, ferry_tgt, coords, planned,
    )

    opp_a = "RED" if entry.alliance == "BLUE" else "BLUE"
    auto_rem = max(0.0, auto_end - t) if phase_ctrl == "AUTONOMOUS" else None
    obs = WorldObservation(
        t, odo, phase_ctrl, enabled, True, max(0.0, match_end - t), held_ids, spec.capacity, False,
        tuple(stock_opts), score_opp, ferry_opp, defend_opp, eg_opp, (), len(cands),
        scores.get(entry.alliance, 0.0) - scores.get(opp_a, 0.0),
        self_id=rid, alliance=entry.alliance, pose_xy=pos, vel_xy=vel, yaw_rad=yaw,
        peers=tuple(peers), corridors=corridors,
        alliance_signals=MappingProxyType(dict(alliance_signals)), seed=scenario.field_seed,
        auto_remaining_s=auto_rem, banking_target=bank_opp, latched_period=latched_period,
    )
    meta = {"score_target": sel_tgt, "output_port": sel_out, "score_pose": sel_pose, "endgame_target": sel_eg,
            "endgame_pose": eg_pose, "endgame_yaw": eg_yaw, "station_yaws": station_yaws,
            "bank_target": sel_bank, "bank_yaw": bank_yaw}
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
