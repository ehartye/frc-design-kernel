"""Hysteresis, deadband, stock-selection, and stall-watchdog helpers for ``role_ai``."""

from __future__ import annotations

from dataclasses import replace
from math import hypot

from .role_types import (
    BehaviorSpec,
    RoleDecision,
    RolePolicy,
    RoleState,
    WorldObservation,
    _pos_int,
    condition_met as _condition_met,
    in_cluster_exclusion,
    match_policy_area,
    record_collect_failure,
)
from .stock_sweep import should_extend_collection_sweep


def evaluate_stock(policy: RolePolicy, state: RoleState, obs: WorldObservation):
    """Screen stock and station-slot options against cooldowns, partner claims, and route budgets."""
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


def pick_stock(policy: RolePolicy, eligible, *, prev_pursuit_id: str | None = None, pose_xy: tuple[float, float] | None = None):
    """Select the next stock target with sweep-density weighting, priority tie-breaking, and stickiness hysteresis."""
    if not eligible:
        return None
    if policy.retrieval == "nearest":
        best = min(eligible, key=lambda pair: (pair[0].route.distance_m - getattr(pair[0], "sweep_bonus_m", 0.0), pair[0].target_id))[0]
    else:
        best = min(eligible, key=lambda pair: (-pair[1].priority, pair[0].route.distance_m - getattr(pair[0], "sweep_bonus_m", 0.0), pair[0].target_id))[0]
    if prev_pursuit_id and best.target_id != prev_pursuit_id:
        prev_pair = next((pair for pair in eligible if pair[0].target_id == prev_pursuit_id), None)
        if prev_pair is not None:
            prev_item, prev_lim = prev_pair
            best_lim = next((lim for it, lim in eligible if it.target_id == best.target_id), prev_lim)
            same_prio = policy.retrieval == "nearest" or abs(prev_lim.priority - best_lim.priority) < 1e-6
            if same_prio:
                stick_m = 0.65
                if pose_xy is not None and prev_item.xy_m is not None and best.xy_m is not None:
                    vpx, vpy = prev_item.xy_m[0] - pose_xy[0], prev_item.xy_m[1] - pose_xy[1]
                    vbx, vby = best.xy_m[0] - pose_xy[0], best.xy_m[1] - pose_xy[1]
                    dp, db = hypot(vpx, vpy), hypot(vbx, vby)
                    delta = dp - db
                    if dp > 0.25 and db > 0.25:
                        cos_dir = (vpx * vbx + vpy * vby) / (dp * db)
                        if cos_dir < -0.25 and hypot(best.xy_m[0] - prev_item.xy_m[0], best.xy_m[1] - prev_item.xy_m[1]) > 2.0:
                            stick_m = 1.65
                else:
                    delta = prev_item.route.distance_m - best.route.distance_m
                if delta < stick_m:
                    return prev_item
    return best


def should_yield_to_sweep(
    spec: BehaviorSpec,
    policy: RolePolicy,
    state: RoleState,
    obs: WorldObservation,
    *,
    score_spec: BehaviorSpec | None = None,
    check_closed_margin: bool = False,
) -> bool:
    """Return True when ``collect_stock`` should extend an active pile sweep past ``min_batch``."""
    collect_spec = next((b for b in policy.behaviors if b.module == "collect_stock" and _condition_met(b.when, obs)), None)
    if collect_spec is None:
        return False
    if check_closed_margin:
        sc = obs.score_target
        if sc is not None and not sc.window_open and sc.next_window_in_s is not None:
            lead_s = max(0.0, float(score_spec.params.get("stage_lead_s", 2.5))) if score_spec is not None else 2.5
            sc_tr = (sc.route.travel_s or 0.0) if sc.route.status == "reachable" else 0.0
            if sc.next_window_in_s <= sc_tr + lead_s + 2.0:
                return False
    fill_target = min(obs.capacity, _pos_int(collect_spec.params.get("fill_target", obs.capacity), "collect_stock.fill_target"))
    ext_r = float(spec.params.get("sweep_extend_radius_m", collect_spec.params.get("sweep_extend_radius_m", 1.35)))
    min_nb = int(spec.params.get("min_nearby_to_stay", collect_spec.params.get("min_nearby_to_stay", 2)))
    eligible, _ = evaluate_stock(policy, state, obs)
    return should_extend_collection_sweep(
        len(obs.held), fill_target, obs.pose_xy, obs.yaw_rad, [it for it, _ in eligible],
        extend_radius_m=ext_r, min_nearby=min_nb,
    )


def has_other_closed_fallback(score_spec: BehaviorSpec, policy: RolePolicy, obs: WorldObservation) -> bool:
    """Return True when a non-ferry/non-bank defensive or custom fallback is eligible during closed windows."""
    for b in policy.behaviors:
        if b.priority >= score_spec.priority or b.module in ("collect_stock", "ferry_stock", "bank_stock") or not _condition_met(b.when, obs):
            continue
        if b.module in ("defend_zone", "pin_and_release") and obs.defend_target is not None and obs.defend_target.route.status == "reachable":
            return True
        if b.module in ("source_denier", "shot_blocker") and any(not p.is_partner and p.route.status == "reachable" for p in obs.peers):
            return True
        if b.module == "corridor_warden" and any(c.route.status == "reachable" for c in obs.corridors):
            return True
        if b.module.startswith("custom:"):
            return True
    return False


def closed_window_margin_ok(
    spec: BehaviorSpec,
    score_spec: BehaviorSpec | None,
    state: RoleState,
    obs: WorldObservation,
    *,
    solo_gap: bool,
) -> bool:
    """Check whether remaining closed-window time clears travel + stage lead with anti-thrash hysteresis."""
    sc = obs.score_target
    if sc is None or sc.window_open or sc.next_window_in_s is None:
        return True
    min_win = float(spec.params.get("min_next_window_s", 0.0))
    if solo_gap and score_spec is not None and str(score_spec.params.get("when_closed", "stage")) == "defer":
        lead_s = max(0.0, float(score_spec.params.get("stage_lead_s", 2.5)))
        sc_tr = (sc.route.travel_s or 0.0) if sc.route.status == "reachable" else 0.0
        # Deadband: -0.50s to abort an active ferry/bank, +0.50s to start a new one.
        hyst = -0.50 if state.active_module == spec.module else 0.50
        return sc.next_window_in_s > sc_tr + lead_s + hyst
    if min_win > 0.0:
        hyst = -0.50 if state.active_module == spec.module else 0.0
        return sc.next_window_in_s >= min_win + hyst
    return True


def has_closed_window_fallback(
    score_spec: BehaviorSpec,
    policy: RolePolicy,
    state: RoleState,
    obs: WorldObservation,
    next_window_in_s: float | None,
    stage_lead_s: float = 2.5,
    score_travel_s: float = 0.0,
) -> bool:
    """Return True when a lower-priority closed-window behavior should run instead of staging."""
    solo_gap = obs.defend_target is None and not has_other_closed_fallback(score_spec, policy, obs)
    for b in policy.behaviors:
        if b.priority >= score_spec.priority or b.module == "collect_stock" or not _condition_met(b.when, obs):
            continue
        if b.module == "bank_stock":
            bt = obs.banking_target
            if bt is None or bt.route.status != "reachable" or bt.stored_count >= bt.capacity:
                continue
            if not closed_window_margin_ok(b, score_spec, state, obs, solo_gap=solo_gap):
                continue
            return True
        if b.module == "ferry_stock":
            if obs.ferry_target is None or obs.ferry_target.route.status != "reachable":
                continue
            if not closed_window_margin_ok(b, score_spec, state, obs, solo_gap=solo_gap):
                continue
            return True
        if b.module in ("defend_zone", "pin_and_release") and obs.defend_target is not None and obs.defend_target.route.status == "reachable":
            return True
        if b.module in ("source_denier", "shot_blocker") and any(not p.is_partner and p.route.status == "reachable" for p in obs.peers):
            return True
        if b.module == "corridor_warden" and any(c.route.status == "reachable" for c in obs.corridors):
            return True
        if b.module.startswith("custom:"):
            return True
    return False


def pick_closed_window_patrol(
    spec: BehaviorSpec,
    state: RoleState,
    obs: WorldObservation,
    target,
    stage_lead_s: float,
    wake: float,
    nxt: RoleState,
):
    """Patrol toward distant stock during long solo closed windows with deadband hold at arrival."""
    if target.next_window_in_s is None:
        return None
    travel_s = target.route.travel_s or 0.0
    already_patrol = state.active_module == spec.module and state.pursuit_id is not None
    thresh = travel_s + stage_lead_s + (0.6 if already_patrol else 1.0)
    if target.next_window_in_s <= thresh:
        return None
    patrol = next(
        (s for s in obs.stock if s.target_id == state.pursuit_id and s.xy_m is not None and s.route.status == "reachable"),
        None,
    ) or next(
        (s for s in obs.stock if s.xy_m is not None and s.route.status == "reachable" and hypot(s.xy_m[0] - obs.pose_xy[0], s.xy_m[1] - obs.pose_xy[1]) > 2.2),
        None,
    )
    if patrol is None:
        return None
    dist = hypot(patrol.xy_m[0] - obs.pose_xy[0], patrol.xy_m[1] - obs.pose_xy[1])
    if dist > 0.9:
        return replace(nxt, pursuit_id=patrol.target_id), RoleDecision(
            None, "drive_to_point", "running", "closed_window_patrol", wake, False, spec.module, target_xy=patrol.xy_m,
        )
    if already_patrol:
        # Hold at the patrol point until within stage_lead_s instead of bouncing back and forth.
        return replace(nxt, pursuit_id=patrol.target_id), RoleDecision(
            target.target_id, "stage_for_window", "waiting", "waiting_patrol", wake, False, spec.module,
        )
    return None


def apply_stall_watchdog(policy: RolePolicy, state: RoleState, obs: WorldObservation) -> RoleState:
    """Detect spatial stalls or zero-progress oscillation and cool down the stuck goal/area."""
    if state.active_module not in ("collect_stock", "score_target", "ferry_stock", "bank_stock", "endgame_climb") or not state.goal_anchor_id:
        return state
    if state.active_module == "collect_stock" and state.confirm_until_s is not None and obs.now_s < state.confirm_until_s:
        return state
    moved = hypot(obs.pose_xy[0] - state.goal_anchor_xy[0], obs.pose_xy[1] - state.goal_anchor_xy[1])
    net_moved = hypot(obs.pose_xy[0] - state.goal_start_xy[0], obs.pose_xy[1] - state.goal_start_xy[1])
    osc_net_min = 0.65 if state.active_module == "endgame_climb" else 1.50
    osc_dur_min = max(8.5, policy.confirm_s * 5.0) if state.active_module == "endgame_climb" else max(4.5, policy.confirm_s * 3.0)
    oscillating = (obs.now_s - state.goal_started_s) >= osc_dur_min and net_moved < osc_net_min
    if not oscillating and moved >= 0.35:
        return replace(
            state,
            goal_anchor_xy=obs.pose_xy,
            goal_anchor_s=obs.now_s,
            stall_count=(0 if moved >= 0.75 else state.stall_count),
        )
    stall_wait_s = max(6.0, policy.confirm_s * 4.0) if state.active_module == "endgame_climb" else max(1.8, policy.confirm_s * 1.4)
    if not oscillating and obs.now_s - state.goal_anchor_s < stall_wait_s:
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
    cleared = replace(
        state, active_module=None, commit_until_s=0.0, pursuit_id=None,
        pursuit_area=None, confirm_until_s=None, recovery_until_s=None,
    )
    if state.active_module == "collect_stock":
        active_item = next((it for it in obs.stock if it.target_id == gid), None)
        fail_xy = active_item.xy_m if active_item is not None else None
        cooled, clusters, strikes, a_stalls = record_collect_failure(
            state, gid, state.pursuit_area, fail_xy, obs.now_s, max(2.0, policy.cooldown_s),
        )
        if (
            (fail_xy is None or hypot(fail_xy[0] - obs.pose_xy[0], fail_xy[1] - obs.pose_xy[1]) > 0.95)
            and state.stall_count >= 1
            and state.pursuit_area
        ):
            cooled = (*cooled, (f"area:{state.pursuit_area}", obs.now_s + max(2.5, policy.cooldown_s)))
        return replace(
            cleared, cooldowns=cooled, cluster_exclusions=clusters, gid_strikes=strikes,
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
        cleared, cooldowns=(*state.cooldowns, *new_cools), goal_anchor_id=None,
        goal_anchor_xy=obs.pose_xy, goal_anchor_s=obs.now_s, goal_start_xy=obs.pose_xy,
        goal_started_s=obs.now_s, stall_count=state.stall_count + 1,
    )


def track_decision_anchor(state: RoleState, dec: RoleDecision, obs: WorldObservation) -> RoleState:
    """Update spatial goal-anchor tracking whenever the commanded drive/collect goal changes."""
    if dec.action in ("drive_to_stock", "collect", "drive_to_score", "drive_to_ferry", "drive_to_bank", "drive_to_endgame") and dec.goal_id:
        if dec.goal_id != state.goal_anchor_id:
            if state.active_module == "collect_stock" and dec.action in ("drive_to_stock", "collect") and state.goal_anchor_id:
                old_xy = next((s.xy_m for s in obs.stock if s.target_id == state.goal_anchor_id), None)
                new_xy = next((s.xy_m for s in obs.stock if s.target_id == dec.goal_id), None)
                if old_xy is not None and new_xy is not None and hypot(new_xy[0] - old_xy[0], new_xy[1] - old_xy[1]) <= 1.50:
                    return replace(state, goal_anchor_id=dec.goal_id)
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
