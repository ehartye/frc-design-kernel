"""Specialized composable defensive AI modules for concept match rehearsals.

Provides ``defend_zone`` (legacy legal shadow), ``corridor_warden`` (choke-point
anchor that yields to moving teammates), ``source_denier`` (collection/ferry
approach disruption) and ``pin_and_release`` (referee pin-clock pressure cycling).
"""

from dataclasses import replace
from math import atan2, hypot

from .role_types import (
    BehaviorSpec,
    CorridorOpportunity,
    PeerObservation,
    RoleDecision,
    RolePolicy,
    RoleState,
    WorldObservation,
)


def _clear_defense(state: RoleState) -> RoleState:
    return replace(
        state,
        active_module=None,
        commit_until_s=0.0,
        pursuit_id=None,
        pursuit_area=None,
        confirm_until_s=None,
        recovery_until_s=None,
    )


def _backoff_point(
    self_xy: tuple[float, float],
    opp_xy: tuple[float, float],
    alliance: str,
    release_distance_m: float,
) -> tuple[float, float]:
    dx = self_xy[0] - opp_xy[0]
    dy = self_xy[1] - opp_xy[1]
    d = hypot(dx, dy)
    if d < 1e-4:
        ux, uy = (-1.0 if alliance == "BLUE" else 1.0), 0.0
    else:
        ux, uy = dx / d, dy / d
    return (opp_xy[0] + ux * release_distance_m, opp_xy[1] + uy * release_distance_m)


def tick_defend_zone(
    spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation
) -> tuple[RoleState, RoleDecision] | None:
    """Shadow the primary opponent target while respecting legal zones and pin margin."""
    df = obs.defend_target
    if df is None or df.route.status != "reachable":
        return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(_clear_defense(state), active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s)
    if not df.in_legal_zone:
        return nxt, RoleDecision(df.target_id, "defend_back_off", "running", "illegal_defense_zone", wake, False, spec.module)
    margin = float(spec.params.get("pin_margin_frac", 0.8))
    if df.pin_limit_s > 0 and df.pin_elapsed_s >= margin * df.pin_limit_s:
        return nxt, RoleDecision(
            df.target_id, "defend_back_off", "running", "pin_foul_avoidance", wake, False, spec.module, fault_tag="pin-reset"
        )
    return nxt, RoleDecision(df.target_id, "defend_shadow", "running", "defend_opponent", wake, False, spec.module)


def _pick_corridor(spec: BehaviorSpec, obs: WorldObservation) -> CorridorOpportunity | None:
    reachable = [c for c in obs.corridors if c.route.status == "reachable"]
    if not reachable:
        return None
    want = spec.params.get("corridor_id")
    if want:
        matched = [c for c in reachable if c.corridor_id == want or c.tag == want]
        if matched:
            return matched[0]
    return max(
        reachable,
        key=lambda c: (c.opponent_traffic, -(c.max_width_m if c.max_width_m is not None else 9.0), -(c.route.distance_m or 99.0)),
    )


def tick_corridor_warden(
    spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation
) -> tuple[RoleState, RoleDecision] | None:
    """Anchor a narrow bottleneck corridor against opponent transit while yielding to partners."""
    corr = _pick_corridor(spec, obs)
    if corr is None:
        return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(_clear_defense(state), active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s)
    standoff = float(spec.params.get("standoff_m", 0.0))
    side_sign = -1.0 if obs.alliance == "BLUE" else 1.0
    hold_xy = (corr.midpoint_xy[0] + side_sign * standoff, corr.midpoint_xy[1])

    ally_r = float(spec.params.get("ally_yield_radius_m", 1.4))
    for peer in obs.peers:
        if not peer.is_partner:
            continue
        if hypot(peer.xy_m[0] - hold_xy[0], peer.xy_m[1] - hold_xy[1]) <= ally_r and hypot(*peer.vel_mps) > 0.25:
            shift_y = -0.95 if hold_xy[1] >= 0.0 else 0.95
            yield_xy = (hold_xy[0], hold_xy[1] + shift_y)
            return nxt, RoleDecision(
                corr.corridor_id,
                "drive_to_point",
                "running",
                "corridor_yield_ally",
                wake,
                False,
                spec.module,
                target_xy=yield_xy,
            )

    fault = "corridor-deny" if corr.opponent_traffic > 0 else None
    return nxt, RoleDecision(
        corr.corridor_id,
        "hold_corridor",
        "running",
        "anchoring_corridor",
        wake,
        False,
        spec.module,
        target_xy=hold_xy,
        fault_tag=fault,
    )


def tick_source_denier(
    spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation
) -> tuple[RoleState, RoleDecision] | None:
    """Deny an opponent collection zone or ferry landing area without entering illegal zones."""
    opps = [p for p in obs.peers if not p.is_partner and p.route.status == "reachable"]
    raw_guard = spec.params.get("guard_xy")
    guard_xy: tuple[float, float] | None = None
    if isinstance(raw_guard, (list, tuple)) and len(raw_guard) == 2:
        guard_xy = (float(raw_guard[0]), float(raw_guard[1]))
    elif opps:
        empty_opps = [p for p in opps if p.held_count == 0]
        target = min(empty_opps or opps, key=lambda p: p.route.distance_m or 99.0)
        guard_xy = target.xy_m
    if guard_xy is None:
        return None

    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(_clear_defense(state), active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s)
    engage_r = float(spec.params.get("engage_radius_m", 3.5))
    nearby = [p for p in opps if hypot(p.xy_m[0] - guard_xy[0], p.xy_m[1] - guard_xy[1]) <= engage_r]
    if nearby:
        target = min(nearby, key=lambda p: (p.held_count, p.route.distance_m or 99.0))
        if not target.in_legal_defend_zone:
            back_xy = _backoff_point(obs.pose_xy, target.xy_m, obs.alliance, 1.6)
            return nxt, RoleDecision(
                target.robot_id, "defend_back_off", "running", "illegal_defense_zone", wake, False, spec.module, target_xy=back_xy
            )
        return nxt, RoleDecision(
            target.robot_id,
            "intercept_peer",
            "running",
            "denying_source_approach",
            wake,
            False,
            spec.module,
            target_xy=target.xy_m,
        )
    return nxt, RoleDecision(
        "source_guard", "drive_to_point", "running", "holding_source_guard", wake, False, spec.module, target_xy=guard_xy
    )


def _pick_pin_target(spec: BehaviorSpec, obs: WorldObservation) -> PeerObservation | None:
    opps = [p for p in obs.peers if not p.is_partner and p.route.status == "reachable"]
    if not opps:
        return None
    want = spec.params.get("target_robot")
    if want:
        matched = [p for p in opps if p.robot_id == want]
        if matched:
            return matched[0]
    return min(opps, key=lambda p: (-p.held_count, p.route.distance_m or 99.0, p.robot_id))


def tick_pin_and_release(
    spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation
) -> tuple[RoleState, RoleDecision] | None:
    """Pressure an opponent scorer up to pin margin, release to reset the pin clock, and re-engage."""
    peer = _pick_pin_target(spec, obs)
    if peer is None:
        return None
    wake = obs.now_s + policy.decision_interval_s
    release_d = float(spec.params.get("release_distance_m", 1.6))
    reset_s = float(spec.params.get("reset_s", 1.25))
    pin_limit = peer.pin_limit_s if peer.pin_limit_s > 0.0 else float(spec.params.get("pin_limit_s", 3.0))
    margin = float(spec.params.get("pin_margin_frac", 0.78))

    base_state = replace(_clear_defense(state), active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s, pin_target_id=peer.robot_id)

    if obs.now_s < state.pin_backoff_until_s:
        back_xy = _backoff_point(obs.pose_xy, peer.xy_m, obs.alliance, release_d)
        return replace(base_state, pin_backoff_until_s=state.pin_backoff_until_s), RoleDecision(
            peer.robot_id,
            "defend_back_off",
            "running",
            "pin_clock_reset",
            wake,
            False,
            spec.module,
            target_xy=back_xy,
            fault_tag="pin-reset",
        )

    if not peer.in_legal_defend_zone:
        back_xy = _backoff_point(obs.pose_xy, peer.xy_m, obs.alliance, release_d)
        return base_state, RoleDecision(
            peer.robot_id, "defend_back_off", "running", "illegal_defense_zone", wake, False, spec.module, target_xy=back_xy
        )

    if pin_limit > 0.0 and peer.pin_elapsed_s >= margin * pin_limit:
        back_xy = _backoff_point(obs.pose_xy, peer.xy_m, obs.alliance, release_d)
        nxt = replace(base_state, pin_backoff_until_s=obs.now_s + reset_s)
        return nxt, RoleDecision(
            peer.robot_id,
            "defend_back_off",
            "running",
            "pin_clock_reset",
            wake,
            False,
            spec.module,
            target_xy=back_xy,
            fault_tag="pin-reset",
        )

    return base_state, RoleDecision(
        peer.robot_id,
        "intercept_peer",
        "running",
        "pin_and_release_engage",
        wake,
        False,
        spec.module,
        target_xy=peer.xy_m,
    )


def tick_shot_blocker(
    spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation
) -> tuple[RoleState, RoleDecision] | None:
    """Position between an opposing shooter and its target line to contest or block ranged arcs."""
    engage_r = float(spec.params.get("engage_radius_m", 6.5))
    standoff_m = float(spec.params.get("standoff_m", 1.45))
    pin_margin = float(spec.params.get("pin_margin_frac", 0.78))
    ally_r = float(spec.params.get("ally_yield_radius_m", 1.2))
    opps = [
        p for p in obs.peers
        if not p.is_partner and p.route.status == "reachable" and (p.route.distance_m or 99.0) <= engage_r
    ]
    if not opps:
        return None
    want = spec.params.get("target_robot")
    if want:
        matched = [p for p in opps if p.robot_id == want]
        peer = matched[0] if matched else None
    else:
        peer = min(opps, key=lambda p: (0 if p.held_count > 0 else 1, p.route.distance_m or 99.0, p.robot_id))
    if peer is None:
        return None

    wake = obs.now_s + policy.decision_interval_s
    base_state = replace(
        _clear_defense(state),
        active_module=spec.module,
        commit_until_s=obs.now_s + policy.commitment_s,
        pin_target_id=peer.robot_id,
    )

    if not peer.in_legal_defend_zone:
        back_xy = _backoff_point(obs.pose_xy, peer.xy_m, obs.alliance, max(1.6, standoff_m))
        return base_state, RoleDecision(
            peer.robot_id, "defend_back_off", "running", "illegal_defense_zone", wake, False, spec.module, target_xy=back_xy
        )

    pin_limit = peer.pin_limit_s if peer.pin_limit_s > 0.0 else float(spec.params.get("pin_limit_s", 3.0))
    if obs.now_s < state.pin_backoff_until_s or (pin_limit > 0.0 and peer.pin_elapsed_s >= pin_margin * pin_limit):
        back_xy = _backoff_point(obs.pose_xy, peer.xy_m, obs.alliance, max(1.6, standoff_m))
        until = state.pin_backoff_until_s if obs.now_s < state.pin_backoff_until_s else obs.now_s + float(spec.params.get("reset_s", 1.25))
        nxt = replace(base_state, pin_backoff_until_s=until)
        return nxt, RoleDecision(
            peer.robot_id,
            "defend_back_off",
            "running",
            "pin_clock_reset",
            wake,
            False,
            spec.module,
            target_xy=back_xy,
            fault_tag="pin-reset",
        )

    raw_goal = spec.params.get("goal_xy")
    if isinstance(raw_goal, (list, tuple)) and len(raw_goal) == 2:
        goal_xy = (float(raw_goal[0]), float(raw_goal[1]))
    else:
        side_sign = -1.0 if obs.alliance == "BLUE" else 1.0
        goal_xy = (side_sign * 6.0, 0.0)

    dx, dy = goal_xy[0] - peer.xy_m[0], goal_xy[1] - peer.xy_m[1]
    d_goal = hypot(dx, dy)
    if d_goal < 1e-4:
        ux, uy = (-1.0 if obs.alliance == "BLUE" else 1.0), 0.0
    else:
        ux, uy = dx / d_goal, dy / d_goal
    step_d = min(standoff_m, max(0.55, d_goal - 0.5)) if d_goal > 0.6 else standoff_m
    standoff_xy = (peer.xy_m[0] + ux * step_d, peer.xy_m[1] + uy * step_d)

    for ally in obs.peers:
        if not ally.is_partner:
            continue
        if hypot(ally.xy_m[0] - standoff_xy[0], ally.xy_m[1] - standoff_xy[1]) <= ally_r and hypot(*ally.vel_mps) > 0.25:
            shift_y = -0.9 if standoff_xy[1] >= 0.0 else 0.9
            return base_state, RoleDecision(
                peer.robot_id,
                "drive_to_point",
                "running",
                "shot_blocker_yield_ally",
                wake,
                False,
                spec.module,
                target_xy=(standoff_xy[0], standoff_xy[1] + shift_y),
            )

    face_yaw = atan2(peer.xy_m[1] - standoff_xy[1], peer.xy_m[0] - standoff_xy[0])
    return base_state, RoleDecision(
        peer.robot_id,
        "block_shot",
        "running",
        "shot_block_intercept",
        wake,
        False,
        spec.module,
        target_xy=standoff_xy,
        target_yaw=face_yaw,
        fault_tag="shot-block",
    )
