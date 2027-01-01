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
        if seed.alliance is not None and seed.alliance != entry.alliance:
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
        if has_areas and match_policy_area(area, pol.areas, "" if seed.alliance == entry.alliance else opp_tag) is None:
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
        and (seeds[i].alliance is None or seeds[i].alliance == entry.alliance)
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
    ferry_tgt, coords: dict, planned: dict, park_platforms: Mapping | None = None,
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
        park_platforms=park_platforms,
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

