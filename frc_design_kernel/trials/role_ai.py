"""Composable, capability-checked simulation AI modules with a priority arbiter.

Each robot's behavior is assembled from reusable BehaviorSpec modules
(collect_stock, score_target, ferry_stock, defend_zone, corridor_warden,
source_denier, pin_and_release, endgame_climb, or narrow-door ``custom:<name>``
modules) plus a stock_selector (nearest or area-weighted). Required robot
capabilities are validated at load time. Every decision step is pure and
deterministic.
"""

from collections.abc import Collection, Mapping
from dataclasses import replace
from math import hypot
from pathlib import Path
from types import MappingProxyType
from typing import Any

from .custom_behavior import load_custom_behaviors, tick_custom_behavior
from .defense_ai import (
    tick_corridor_warden,
    tick_defend_zone,
    tick_pin_and_release,
    tick_source_denier,
)
from .role_types import (
    AreaPolicy,
    BankingOpportunity,
    BehaviorCondition,
    BehaviorSpec,
    BuiltinModuleName,
    CorridorOpportunity,
    CustomBehaviorDecl,
    DefendOpportunity,
    EndgameOpportunity,
    ModuleName,
    OutletRelease,
    PeerObservation,
    Retrieval,
    RoleAction,
    RoleDecision,
    RoleOutcome,
    RolePolicy,
    RoleState,
    Route,
    ScoreOpportunity,
    StockOption,
    WorldObservation,
    _num,
    _pos_int,
    condition_met as _condition_met,
    in_cluster_exclusion,
    match_policy_area,
    parse_condition as _parse_condition,
    parse_stock_selector as _parse_stock_selector,
    record_collect_failure,
    should_continue_batch_unload,
)

__all__ = [
    "AreaPolicy", "BankingOpportunity", "BehaviorCondition", "BehaviorSpec", "BuiltinModuleName", "CorridorOpportunity",
    "CustomBehaviorDecl", "DefendOpportunity", "EndgameOpportunity", "MODULE_CAPABILITIES", "ModuleName",
    "OutletRelease", "PeerObservation", "Retrieval", "RoleAction", "RoleDecision", "RoleOutcome",
    "RolePolicy", "RoleState", "Route", "ScoreOpportunity", "StockOption", "WorldObservation",
    "load_role_policy", "match_policy_area", "step_role_ai",
]


MODULE_CAPABILITIES: Mapping[str, frozenset[str]] = MappingProxyType({
    "collect_stock": frozenset({"drive", "intake"}),
    "score_target": frozenset({"drive", "output"}),
    "ferry_stock": frozenset({"drive", "output"}),
    "bank_stock": frozenset({"drive", "output"}),
    "defend_zone": frozenset({"drive"}),
    "corridor_warden": frozenset({"drive"}),
    "source_denier": frozenset({"drive"}),
    "pin_and_release": frozenset({"drive"}),
    "endgame_climb": frozenset({"drive", "climber"}),
})


def load_role_policy(
    value: Mapping,
    *,
    native_areas: Collection[str],
    capabilities: Collection[str] = ("drive", "intake", "output", "climber"),
    base_dir: Path | None = None,
) -> RolePolicy:
    """Validate a modular behavior assignment against native areas and bot capabilities."""
    if not isinstance(value, Mapping):
        raise ValueError("role_policy must be an object")
    if value.get("format") != 1:
        raise ValueError("role_policy.format must be 1")
    raw_behaviors = value.get("behaviors")
    if not isinstance(raw_behaviors, (list, tuple)) or not raw_behaviors:
        raise ValueError("role_policy.behaviors must list at least one module")
    cap_set = set(capabilities)
    custom_decls = load_custom_behaviors(value.get("custom"), base_dir=base_dir, cap_set=cap_set)

    specs: list[BehaviorSpec] = []
    uses_collect = False
    for idx, item in enumerate(raw_behaviors):
        if not isinstance(item, Mapping):
            raise ValueError(f"behaviors[{idx}] must be an object")
        mod = item.get("module")
        if isinstance(mod, str) and mod.startswith("custom:"):
            cname = mod.split(":", 1)[1]
            if cname not in custom_decls:
                raise ValueError(f"behaviors[{idx}].module '{mod}' is not declared in role_policy.custom")
        elif mod in MODULE_CAPABILITIES:
            missing = MODULE_CAPABILITIES[mod] - cap_set
            if missing:
                raise ValueError(f"module '{mod}' requires unsupported capabilities: {', '.join(sorted(missing))}")
            if mod == "collect_stock":
                uses_collect = True
        else:
            raise ValueError(f"behaviors[{idx}].module '{mod}' is not in the module catalog")
        prio = _num(item.get("priority", 1.0), f"behaviors[{idx}].priority")
        params = item.get("params") or {}
        if not isinstance(params, Mapping):
            raise ValueError(f"behaviors[{idx}].params must be an object")
        when = _parse_condition(item.get("when"), f"behaviors[{idx}].when")
        specs.append(BehaviorSpec(mod, prio, MappingProxyType(dict(params)), when))

    retrieval, areas = _parse_stock_selector(value.get("stock_selector"), native_areas, uses_collect)
    arb = value.get("arbiter") or {}
    if not isinstance(arb, Mapping):
        raise ValueError("role_policy.arbiter must be an object")
    return RolePolicy(
        label=str(value.get("label", "modular")),
        retrieval=retrieval,
        areas=areas,
        behaviors=tuple(specs),
        decision_interval_s=_num(arb.get("decision_interval_s", 0.25), "arbiter.decision_interval_s", positive=True),
        commitment_s=_num(arb.get("commitment_s", 0.5), "arbiter.commitment_s"),
        confirm_s=_num(arb.get("confirm_s", 1.5), "arbiter.confirm_s", positive=True),
        recovery_s=_num(arb.get("recovery_s", 1.0), "arbiter.recovery_s", positive=True),
        cooldown_s=_num(arb.get("cooldown_s", 2.0), "arbiter.cooldown_s", positive=True),
        custom=custom_decls,
    )


def _clear(state: RoleState) -> RoleState:
    return replace(state, active_module=None, commit_until_s=0.0, pursuit_id=None, pursuit_area=None, confirm_until_s=None, recovery_until_s=None)


def _evaluate_stock(policy: RolePolicy, state: RoleState, obs: WorldObservation):
    cooling = {tid for tid, until in state.cooldowns if obs.now_s < until}
    evaluated, primary_eligible, area_cooled_eligible = [], [], []
    for item in obs.stock:
        limits = match_policy_area(item.area_id, policy.areas)
        if limits is None:
            continue
        if item.target_id in cooling:
            evaluated.append((item.target_id, "cooldown"))
        elif in_cluster_exclusion(item, state, obs.now_s):
            evaluated.append((item.target_id, "cluster_cooldown"))
        elif item.claimed_by_partner:
            evaluated.append((item.target_id, "partner_claimed"))
        elif item.route.status != "reachable":
            evaluated.append((item.target_id, f"route_{item.route.status}"))
        elif item.route.distance_m > limits.max_route_m:
            evaluated.append((item.target_id, "route_budget"))
        elif limits.max_pursuit_s is not None and item.route.travel_s > limits.max_pursuit_s:
            evaluated.append((item.target_id, "pursuit_time"))
        elif item.route.travel_s + item.score_reserve_s > obs.remaining_s:
            evaluated.append((item.target_id, "score_clock"))
        else:
            evaluated.append((item.target_id, "eligible"))
            if f"area:{item.area_id}" in cooling:
                area_cooled_eligible.append((item, limits))
            else:
                primary_eligible.append((item, limits))
    return (primary_eligible if primary_eligible else area_cooled_eligible), tuple(evaluated)


def _pick_stock(policy: RolePolicy, eligible):
    if not eligible:
        return None
    if policy.retrieval == "nearest":
        return min(eligible, key=lambda pair: (pair[0].route.distance_m, pair[0].target_id))[0]
    return min(eligible, key=lambda pair: (-pair[1].priority, pair[0].route.distance_m, pair[0].target_id))[0]


def _tick_endgame(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
    eg = obs.endgame_target
    if eg is None or eg.route.status != "reachable":
        return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(_clear(state), active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s)
    phase_up = str(obs.phase).upper()
    is_auto = phase_up in ("AUTO", "AUTONOMOUS")
    is_teleop = phase_up in ("TELEOP", "DRIVER_OPERATED")
    if eg.latched:
        lp = obs.latched_period or eg.latched_period or "TELEOP"
        unlatch_ok = bool(spec.params.get("unlatch_after_auto", eg.unlatch_after_auto))
        if lp == "AUTO" and is_teleop and unlatch_ok:
            return _clear(state), RoleDecision(eg.target_id, "unlatch", "running", "unlatch_after_auto", wake, False, spec.module)
        return nxt, RoleDecision(eg.target_id, "stop", "latched", "endgame_latched", wake, False, spec.module)
    raw_cfg_period = spec.params.get("period")
    if raw_cfg_period is not None:
        cfg_period = str(raw_cfg_period).strip().upper()
    elif eg.periods:
        cfg_period = "TELEOP"
    else:
        cfg_period = "BOTH"
    if cfg_period == "AUTO" and not is_auto:
        return None
    if cfg_period == "TELEOP" and not is_teleop:
        return None
    if cfg_period == "BOTH" and not (is_auto or is_teleop):
        return None
    norm_phase = "AUTO" if is_auto else "TELEOP"
    if eg.periods and norm_phase not in tuple(p.upper() for p in eg.periods):
        return None
    rem_s = (obs.auto_remaining_s if obs.auto_remaining_s is not None else obs.remaining_s) if is_auto else obs.remaining_s
    start_s = float(spec.params.get("start_remaining_s", 16.0))
    already_climbing = state.active_module == "endgame_climb"
    if not already_climbing:
        if rem_s > start_s or eg.route.travel_s + eg.climb_s > rem_s:
            return None
        exp_eg = float(spec.params.get("expected_points", eg.points))
        exp_cyc = float(spec.params.get("cycle_points", 3.0))
        rem_cycles = max(0.0, (rem_s - eg.climb_s) / max(8.0, eg.climb_s))
        if exp_eg < rem_cycles * exp_cyc:
            return None
    elif not eg.ready and eg.route.travel_s > rem_s:
        return None
    if eg.ready:
        return nxt, RoleDecision(eg.target_id, "climb", "running", "endgame_climb", wake, False, spec.module)
    return nxt, RoleDecision(eg.target_id, "drive_to_endgame", "running", "endgame_approach", wake, False, spec.module)


def _tick_score(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
    target = obs.score_target
    held = len(obs.held)
    if held == 0 or target is None or target.route.status != "reachable":
        return None
    cooling = {tid for tid, until in state.cooldowns if obs.now_s < until}
    if f"target:{target.target_id}" in cooling and not target.ready:
        has_ferry = (
            obs.ferry_target is not None
            and obs.ferry_target.route.status == "reachable"
            and any(b.module == "ferry_stock" for b in policy.behaviors)
        )
        if has_ferry or (held < obs.capacity and _evaluate_stock(policy, state, obs)[0]):
            return None
    min_batch = min(obs.capacity, _pos_int(spec.params.get("min_batch", 1), "score_target.min_batch"))
    default_cong = max(1, min(4, max(1, obs.capacity // 4)))
    cong_batch = min(min_batch, _pos_int(spec.params.get("congestion_min_batch", default_cong), "score_target.congestion_min_batch"))
    when_closed = str(spec.params.get("when_closed", "stage"))
    stage_lead_s = max(0.0, float(spec.params.get("stage_lead_s", 2.5)))
    need_s = (target.route.travel_s or 0.0) + target.service_s * held
    clock_urgent = obs.remaining_s <= need_s + 2.5
    win_urgent = target.window_open and held > 0 and (
        (obs.auto_remaining_s is not None and obs.auto_remaining_s <= need_s + 1.4)
        or (target.window_remaining_s is not None and target.window_remaining_s <= need_s + 1.4)
    )
    already_delivering = state.active_module == "score_target" and held > 0 and target.window_open
    collection_congested = state.stall_count >= 1 or any(k.startswith("area:") for k in cooling)
    if not target.window_open and when_closed == "defer" and not clock_urgent:
        window_imminent = target.next_window_in_s is not None and target.next_window_in_s <= target.route.travel_s + stage_lead_s
        if not window_imminent:
            if held < obs.capacity and _evaluate_stock(policy, state, obs)[0]:
                return None
            if _has_closed_window_fallback(spec, policy, obs, target.next_window_in_s, stage_lead_s, target.route.travel_s or 0.0):
                return None
    if held < min_batch and not clock_urgent and not win_urgent and not already_delivering:
        window_imminent = (
            not target.window_open
            and when_closed == "defer"
            and target.next_window_in_s is not None
            and target.next_window_in_s <= target.route.travel_s + stage_lead_s
        )
        if not window_imminent and not (target.window_open and collection_congested and held >= cong_batch):
            eligible_stock, _ = _evaluate_stock(policy, state, obs)
            if eligible_stock:
                return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(state, active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s, pursuit_id=None, pursuit_area=None, confirm_until_s=None)
    if target.window_open:
        if target.ready:
            return nxt, RoleDecision(target.target_id, "deliver", "running", "window_open_fire", wake, False, spec.module)
        reason = "congestion_score_fallback" if (held < min_batch and collection_congested) else "routing_to_score"
        return nxt, RoleDecision(target.target_id, "drive_to_score", "running", reason, wake, False, spec.module)
    if (
        when_closed == "defer" and not clock_urgent and obs.defend_target is None
        and obs.ferry_target is None and obs.banking_target is None
        and target.next_window_in_s is not None and target.next_window_in_s > (target.route.travel_s or 0.0) + stage_lead_s + 1.0
    ):
        patrol = next((s for s in obs.stock if s.target_id == state.pursuit_id and s.xy_m is not None and s.route.status == "reachable"), None) or next(
            (s for s in obs.stock if s.xy_m is not None and s.route.status == "reachable" and hypot(s.xy_m[0] - obs.pose_xy[0], s.xy_m[1] - obs.pose_xy[1]) > 2.2), None,
        )
        if patrol is not None and hypot(patrol.xy_m[0] - obs.pose_xy[0], patrol.xy_m[1] - obs.pose_xy[1]) > 0.9:
            return replace(nxt, pursuit_id=patrol.target_id), RoleDecision(None, "drive_to_point", "running", "closed_window_patrol", wake, False, spec.module, target_xy=patrol.xy_m)
    if target.ready:
        return nxt, RoleDecision(target.target_id, "stage_for_window", "waiting", "waiting_active_window", wake, False, spec.module)
    return nxt, RoleDecision(target.target_id, "drive_to_score", "running", "staging_for_window", wake, False, spec.module)


def _has_other_closed_fallback(score_spec: BehaviorSpec, policy: RolePolicy, obs: WorldObservation) -> bool:
    for b in policy.behaviors:
        if b.priority >= score_spec.priority or b.module in ("collect_stock", "ferry_stock", "bank_stock") or not _condition_met(b.when, obs):
            continue
        if b.module in ("defend_zone", "pin_and_release") and obs.defend_target is not None and obs.defend_target.route.status == "reachable":
            return True
        if b.module == "source_denier" and any(not p.is_partner and p.route.status == "reachable" for p in obs.peers):
            return True
        if b.module == "corridor_warden" and any(c.route.status == "reachable" for c in obs.corridors):
            return True
        if b.module.startswith("custom:"):
            return True
    return False


def _has_closed_window_fallback(
    score_spec: BehaviorSpec, policy: RolePolicy, obs: WorldObservation, next_window_in_s: float | None,
    stage_lead_s: float = 2.5, score_travel_s: float = 0.0,
) -> bool:
    solo_gap = obs.defend_target is None and not _has_other_closed_fallback(score_spec, policy, obs)
    for b in policy.behaviors:
        if b.priority >= score_spec.priority or b.module == "collect_stock" or not _condition_met(b.when, obs):
            continue
        if b.module == "bank_stock":
            bt = obs.banking_target
            if bt is None or bt.route.status != "reachable" or bt.stored_count >= bt.capacity:
                continue
            min_win = float(b.params.get("min_next_window_s", 0.0))
            if solo_gap:
                if next_window_in_s is not None and next_window_in_s <= score_travel_s + stage_lead_s:
                    continue
            elif min_win > 0.0 and next_window_in_s is not None and next_window_in_s < min_win:
                continue
            return True
        if b.module == "ferry_stock":
            if obs.ferry_target is None or obs.ferry_target.route.status != "reachable":
                continue
            min_win = float(b.params.get("min_next_window_s", 0.0))
            if solo_gap:
                if next_window_in_s is not None and next_window_in_s <= score_travel_s + stage_lead_s:
                    continue
            elif min_win > 0.0 and next_window_in_s is not None and next_window_in_s < min_win:
                continue
            return True
        if b.module in ("defend_zone", "pin_and_release") and obs.defend_target is not None and obs.defend_target.route.status == "reachable":
            return True
        if b.module == "source_denier" and any(not p.is_partner and p.route.status == "reachable" for p in obs.peers):
            return True
        if b.module == "corridor_warden" and any(c.route.status == "reachable" for c in obs.corridors):
            return True
        if b.module.startswith("custom:"):
            return True
    return False


def _tick_ferry(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
    target = obs.ferry_target
    held = len(obs.held)
    if held == 0 or target is None or target.route.status != "reachable":
        return None
    cooling = {tid for tid, until in state.cooldowns if obs.now_s < until}
    score_congested = obs.score_target is not None and f"target:{obs.score_target.target_id}" in cooling
    allow_cong = bool(spec.params.get("allow_on_congestion", True))
    if bool(spec.params.get("only_when_window_closed", True)) and obs.score_target and obs.score_target.window_open:
        if not (allow_cong and score_congested):
            return None
    min_next_win = float(spec.params.get("min_next_window_s", 0.0))
    score_spec = next((b for b in policy.behaviors if b.module == "score_target"), None)
    solo_gap = obs.defend_target is None and (score_spec is None or not _has_other_closed_fallback(score_spec, policy, obs))
    if min_next_win > 0.0 and obs.score_target is not None and not obs.score_target.window_open and obs.score_target.next_window_in_s is not None:
        if solo_gap and score_spec is not None and str(score_spec.params.get("when_closed", "stage")) == "defer":
            lead_s = max(0.0, float(score_spec.params.get("stage_lead_s", 2.5)))
            sc_tr = (obs.score_target.route.travel_s or 0.0) if obs.score_target.route.status == "reachable" else 0.0
            if obs.score_target.next_window_in_s <= sc_tr + lead_s:
                return None
        elif obs.score_target.next_window_in_s < min_next_win:
            return None
    min_batch = min(obs.capacity, _pos_int(spec.params.get("min_batch", 1), "ferry_stock.min_batch"))
    if state.active_module != "ferry_stock" and held < min_batch and not score_congested and _evaluate_stock(policy, state, obs)[0]:
        return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(state, active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s, pursuit_id=None, pursuit_area=None, confirm_until_s=None)
    if target.ready:
        return nxt, RoleDecision(target.target_id, "ferry_release", "running", "ferry_ready", wake, False, spec.module)
    return nxt, RoleDecision(target.target_id, "drive_to_ferry", "running", "routing_to_ferry", wake, False, spec.module)


def _tick_collect(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
    if should_continue_batch_unload(policy, state, obs):
        return None
    fill_target = min(obs.capacity, _pos_int(spec.params.get("fill_target", obs.capacity), "collect_stock.fill_target"))
    if len(obs.held) >= fill_target:
        return None
    eligible, alts = _evaluate_stock(policy, state, obs)
    if not eligible:
        return None
    wake = obs.now_s + policy.decision_interval_s
    active = next((item for item, _ in eligible if item.target_id == state.pursuit_id), None)
    if active is None:
        active = _pick_stock(policy, eligible)
        state = replace(state, pursuit_id=active.target_id, pursuit_area=active.area_id, confirm_until_s=None)
    nxt = replace(state, active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s)
    if active.at_intake:
        eff_confirm_s = max(policy.confirm_s, active.service_s + max(0.6, 2.0 * policy.decision_interval_s))
        due = nxt.confirm_until_s or (obs.now_s + eff_confirm_s)
        nxt = replace(nxt, confirm_until_s=due)
        if obs.now_s >= due:
            fail_xy = active.xy_m if active.xy_m is not None else obs.pose_xy
            cooled, clusters, strikes, a_stalls = record_collect_failure(
                nxt, active.target_id, nxt.pursuit_area, fail_xy, obs.now_s, policy.cooldown_s,
            )
            return replace(
                _clear(nxt), cooldowns=cooled, cluster_exclusions=clusters,
                gid_strikes=strikes, area_stalls=a_stalls, stall_count=nxt.stall_count + 1,
            ), RoleDecision(
                active.target_id, "stop", "abandoned", "confirm_timeout", wake, False, spec.module, alts
            )
        return nxt, RoleDecision(
            active.target_id, "collect", "running", "acquiring_stock", min(wake, due), True, spec.module, alts
        )
    reason = "area_weighted" if policy.retrieval == "area-weighted" else "nearest"
    return nxt, RoleDecision(active.target_id, "drive_to_stock", "running", reason, wake, False, spec.module, alts)


def _tick_bank(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
    target = obs.banking_target
    held = len(obs.held)
    if held == 0 or target is None or target.route.status != "reachable" or target.stored_count >= target.capacity:
        return None
    if bool(spec.params.get("only_when_window_closed", True)) and obs.score_target and obs.score_target.window_open:
        return None
    min_win = float(spec.params.get("min_next_window_s", 0.0))
    score_spec = next((b for b in policy.behaviors if b.module == "score_target"), None)
    solo_gap = obs.defend_target is None and (score_spec is None or not _has_other_closed_fallback(score_spec, policy, obs))
    if min_win > 0.0 and obs.score_target is not None and not obs.score_target.window_open and obs.score_target.next_window_in_s is not None:
        if solo_gap and score_spec is not None and str(score_spec.params.get("when_closed", "stage")) == "defer":
            lead_s = max(0.0, float(score_spec.params.get("stage_lead_s", 2.5)))
            sc_tr = (obs.score_target.route.travel_s or 0.0) if obs.score_target.route.status == "reachable" else 0.0
            if obs.score_target.next_window_in_s <= sc_tr + lead_s:
                return None
        elif obs.score_target.next_window_in_s < min_win:
            return None
    min_batch = min(obs.capacity, _pos_int(spec.params.get("min_batch", 1), "bank_stock.min_batch"))
    if state.active_module != "bank_stock" and held < min_batch and _evaluate_stock(policy, state, obs)[0]:
        return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(state, active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s, pursuit_id=None, pursuit_area=None, confirm_until_s=None)
    if target.ready:
        return nxt, RoleDecision(target.target_id, "bank_release", "running", "bank_ready", wake, False, spec.module)
    return nxt, RoleDecision(target.target_id, "drive_to_bank", "running", "routing_to_bank", wake, False, spec.module)


_TICKERS = {
    "endgame_climb": _tick_endgame,
    "score_target": _tick_score,
    "ferry_stock": _tick_ferry,
    "bank_stock": _tick_bank,
    "collect_stock": _tick_collect,
    "defend_zone": tick_defend_zone,
    "corridor_warden": tick_corridor_warden,
    "source_denier": tick_source_denier,
    "pin_and_release": tick_pin_and_release,
}


def _run_module(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
    if spec.module.startswith("custom:"):
        decl = policy.custom[spec.module.split(":", 1)[1]]
        return tick_custom_behavior(decl, spec, policy, state, obs)
    return _TICKERS[spec.module](spec, policy, state, obs)


def _apply_stall_watchdog(policy: RolePolicy, state: RoleState, obs: WorldObservation) -> RoleState:
    if state.active_module not in ("collect_stock", "score_target", "ferry_stock", "bank_stock", "endgame_climb") or not state.goal_anchor_id:
        return state
    if state.active_module == "collect_stock" and state.confirm_until_s is not None and obs.now_s < state.confirm_until_s:
        return state
    moved = hypot(obs.pose_xy[0] - state.goal_anchor_xy[0], obs.pose_xy[1] - state.goal_anchor_xy[1])
    net_moved = hypot(obs.pose_xy[0] - state.goal_start_xy[0], obs.pose_xy[1] - state.goal_start_xy[1])
    oscillating = (obs.now_s - state.goal_started_s) >= max(4.5, policy.confirm_s * 3.0) and net_moved < 1.50
    if not oscillating and moved >= 0.35:
        return replace(
            state,
            goal_anchor_xy=obs.pose_xy,
            goal_anchor_s=obs.now_s,
            stall_count=(0 if moved >= 0.75 else state.stall_count),
        )
    if not oscillating and obs.now_s - state.goal_anchor_s < max(1.8, policy.confirm_s * 1.4):
        return state
    if (
        state.active_module == "score_target"
        and obs.score_target is not None
        and not obs.score_target.window_open
        and obs.score_target.ready
    ):
        return replace(state, goal_anchor_s=obs.now_s, goal_started_s=obs.now_s, goal_start_xy=obs.pose_xy)
    gid = state.goal_anchor_id
    cd_dur = max(3.5, policy.cooldown_s * 2.0)
    if state.active_module == "collect_stock":
        active_item = next((it for it in obs.stock if it.target_id == gid), None)
        fail_xy = active_item.xy_m if active_item is not None else None
        cooled, clusters, strikes, a_stalls = record_collect_failure(
            state, gid, state.pursuit_area, fail_xy, obs.now_s, max(2.0, policy.cooldown_s),
        )
        return replace(
            _clear(state), cooldowns=cooled, cluster_exclusions=clusters, gid_strikes=strikes,
            area_stalls=a_stalls, goal_anchor_id=None, goal_anchor_xy=obs.pose_xy,
            goal_anchor_s=obs.now_s, goal_start_xy=obs.pose_xy, goal_started_s=obs.now_s,
            stall_count=state.stall_count + 1,
        )
    new_cools: list[tuple[str, float]] = [(gid, obs.now_s + cd_dur)]
    if state.active_module == "score_target":
        new_cools.append((f"pose:{gid}:{round(obs.pose_xy[0])}:{round(obs.pose_xy[1])}", obs.now_s + cd_dur))
        if state.stall_count >= 1:
            new_cools.append((f"target:{gid}", obs.now_s + cd_dur))
    elif state.active_module == "endgame_climb":
        new_cools.append((f"endgame:{gid}", obs.now_s + cd_dur))
    return replace(
        _clear(state), cooldowns=(*state.cooldowns, *new_cools), goal_anchor_id=None,
        goal_anchor_xy=obs.pose_xy, goal_anchor_s=obs.now_s, goal_start_xy=obs.pose_xy,
        goal_started_s=obs.now_s, stall_count=state.stall_count + 1,
    )


def _track_decision_anchor(state: RoleState, dec: RoleDecision, obs: WorldObservation) -> RoleState:
    if dec.action in ("drive_to_stock", "collect", "drive_to_score", "drive_to_ferry", "drive_to_bank", "drive_to_endgame") and dec.goal_id:
        if dec.goal_id != state.goal_anchor_id:
            return replace(
                state, goal_anchor_id=dec.goal_id, goal_anchor_xy=obs.pose_xy,
                goal_anchor_s=obs.now_s, goal_start_xy=obs.pose_xy, goal_started_s=obs.now_s,
            )
        return state
    if dec.action in ("deliver", "ferry_release", "bank_release", "climb", "unlatch") or dec.outcome == "latched":
        return replace(
            state, goal_anchor_id=None, goal_anchor_xy=obs.pose_xy, goal_anchor_s=obs.now_s,
            goal_start_xy=obs.pose_xy, goal_started_s=obs.now_s, stall_count=0,
        )
    return state


def step_role_ai(policy: RolePolicy, state: RoleState, obs: WorldObservation) -> tuple[RoleState, RoleDecision]:
    """Advance one simulated robot via its modular priority arbiter without mutating world state."""
    if obs.now_s < state.last_s or obs.distance_m < state.last_m:
        raise ValueError("observation clock and odometer must be nondecreasing")
    captured = len(obs.held) > state.last_held_count
    a_stalls = tuple((a, c) for a, c in state.area_stalls if a != state.pursuit_area) if captured else state.area_stalls
    state = replace(
        state,
        last_s=obs.now_s,
        last_m=obs.distance_m,
        cooldowns=tuple((k, u) for k, u in state.cooldowns if obs.now_s < u),
        cluster_exclusions=tuple((cx, cy, u) for cx, cy, u in state.cluster_exclusions if obs.now_s < u),
        area_stalls=a_stalls,
        stall_count=(0 if captured else state.stall_count),
        last_held_count=len(obs.held),
    )
    wake = obs.now_s + policy.decision_interval_s
    if not obs.enabled or not obs.safe:
        return _clear(state), RoleDecision(
            None, "stop", "interrupted", "disabled" if not obs.enabled else "unsafe", wake, False
        )
    if obs.remaining_s <= 0:
        return _clear(state), RoleDecision(None, "stop", "interrupted", "clock_expired", wake, False)
    if obs.jammed:
        due = state.recovery_until_s or (obs.now_s + policy.recovery_s)
        if obs.now_s >= due:
            return _clear(state), RoleDecision(state.pursuit_id, "stop", "abandoned", "recovery_timeout", wake, False)
        return replace(state, recovery_until_s=due), RoleDecision(
            state.pursuit_id, "recover", "running", "jam_recovery", min(wake, due), False
        )

    state = _apply_stall_watchdog(policy, state, obs)
    ordered = sorted(enumerate(policy.behaviors), key=lambda pair: (-pair[1].priority, pair[0]))
    if state.active_module and obs.now_s < state.commit_until_s:
        active_spec = next((b for _, b in ordered if b.module == state.active_module and _condition_met(b.when, obs)), None)
        if active_spec is not None:
            for _, spec in ordered:
                if spec.priority <= active_spec.priority:
                    break
                if not _condition_met(spec.when, obs):
                    continue
                res = _run_module(spec, policy, state, obs)
                if res is not None:
                    return _track_decision_anchor(res[0], res[1], obs), res[1]
            res = _run_module(active_spec, policy, state, obs)
            if res is not None:
                return _track_decision_anchor(res[0], res[1], obs), res[1]

    for _, spec in ordered:
        if not _condition_met(spec.when, obs):
            continue
        res = _run_module(spec, policy, state, obs)
        if res is not None:
            return _track_decision_anchor(res[0], res[1], obs), res[1]
    fault = None
    if policy.areas and obs.stock:
        eligible, evaluated = _evaluate_stock(policy, state, obs)
        if not eligible and any(why in ("route_budget", "pursuit_time") for _, why in evaluated):
            fault = "route-limit"
    return _clear(state), RoleDecision(None, "stop", "waiting", "no_eligible_behavior", wake, False, fault_tag=fault)
