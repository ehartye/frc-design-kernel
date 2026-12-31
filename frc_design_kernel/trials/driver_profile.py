"""Orthogonal human-driver execution profiles separating role intent from execution faults.

A ``DriverProfile`` models reaction lag, mode-switch hesitation, imperfect
partner-claim awareness (double-commits), narrow-corridor yielding etiquette,
waypoint/aim jitter, pin-clock overstay risk, and late endgame transitions.
Every stochastic draw uses ``WorldObservation.draw(tag)`` so runs remain 100%
deterministic for a given seed.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, replace
from math import cos, isfinite, pi, sin
from types import MappingProxyType
from typing import Any

from .role_types import RoleDecision, WorldObservation


def _check_unit(value: float, name: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not isfinite(value) or not (0.0 <= value <= 1.0):
        raise ValueError(f"driver_profile.{name} must be in [0.0, 1.0]")
    return float(value)


def _check_nonneg(value: float, name: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not isfinite(value) or value < 0.0:
        raise ValueError(f"driver_profile.{name} must be a finite nonnegative number")
    return float(value)


@dataclass(frozen=True, slots=True)
class DriverProfile:
    """Immutable human-driver execution parameters attached to one simulated robot."""

    format: int = 1
    id: str = "elite"
    label: str = "Elite drive team"
    reaction_delay_s: float = 0.0
    hesitation_prob: float = 0.0
    hesitation_s: float = 0.45
    ignore_partner_claim_prob: float = 0.0
    corridor_yield: float = 1.0
    waypoint_noise_m: float = 0.0
    aim_jitter_rad: float = 0.0
    pin_overstay_prob: float = 0.0
    endgame_late_s: float = 0.0

    def __post_init__(self):
        if self.format != 1:
            raise ValueError("driver_profile.format must be 1")
        if not self.id or not isinstance(self.id, str):
            raise ValueError("driver_profile.id must be a nonempty string")
        _check_nonneg(self.reaction_delay_s, "reaction_delay_s")
        _check_unit(self.hesitation_prob, "hesitation_prob")
        _check_nonneg(self.hesitation_s, "hesitation_s")
        _check_unit(self.ignore_partner_claim_prob, "ignore_partner_claim_prob")
        _check_unit(self.corridor_yield, "corridor_yield")
        _check_nonneg(self.waypoint_noise_m, "waypoint_noise_m")
        _check_nonneg(self.aim_jitter_rad, "aim_jitter_rad")
        _check_unit(self.pin_overstay_prob, "pin_overstay_prob")
        _check_nonneg(self.endgame_late_s, "endgame_late_s")


PRESET_DRIVERS: Mapping[str, DriverProfile] = MappingProxyType({
    "elite": DriverProfile(
        id="elite",
        label="Elite drive team",
        reaction_delay_s=0.0,
        hesitation_prob=0.0,
        hesitation_s=0.0,
        ignore_partner_claim_prob=0.0,
        corridor_yield=1.0,
        waypoint_noise_m=0.0,
        aim_jitter_rad=0.0,
        pin_overstay_prob=0.0,
        endgame_late_s=0.0,
    ),
    "veteran": DriverProfile(
        id="veteran",
        label="Veteran drive team",
        reaction_delay_s=0.15,
        hesitation_prob=0.03,
        hesitation_s=0.35,
        ignore_partner_claim_prob=0.05,
        corridor_yield=0.85,
        waypoint_noise_m=0.04,
        aim_jitter_rad=0.015,
        pin_overstay_prob=0.02,
        endgame_late_s=1.0,
    ),
    "rookie": DriverProfile(
        id="rookie",
        label="Rookie qualification driver",
        reaction_delay_s=0.40,
        hesitation_prob=0.14,
        hesitation_s=0.65,
        ignore_partner_claim_prob=0.55,
        corridor_yield=0.30,
        waypoint_noise_m=0.14,
        aim_jitter_rad=0.05,
        pin_overstay_prob=0.15,
        endgame_late_s=4.0,
    ),
    "erratic": DriverProfile(
        id="erratic",
        label="Erratic / uncoordinated driver",
        reaction_delay_s=0.50,
        hesitation_prob=0.22,
        hesitation_s=0.80,
        ignore_partner_claim_prob=0.85,
        corridor_yield=0.05,
        waypoint_noise_m=0.22,
        aim_jitter_rad=0.08,
        pin_overstay_prob=0.35,
        endgame_late_s=6.0,
    ),
})

_PROFILE_FIELDS = (
    "id",
    "label",
    "reaction_delay_s",
    "hesitation_prob",
    "hesitation_s",
    "ignore_partner_claim_prob",
    "corridor_yield",
    "waypoint_noise_m",
    "aim_jitter_rad",
    "pin_overstay_prob",
    "endgame_late_s",
)


def load_driver_profile(value: str | Mapping[str, Any] | DriverProfile | None) -> DriverProfile:
    """Load a ``DriverProfile`` from ``None``, a preset name, or a ``format: 1`` JSON mapping."""
    if value is None:
        return PRESET_DRIVERS["elite"]
    if isinstance(value, DriverProfile):
        return value
    if isinstance(value, str):
        key = value.strip().lower()
        if key not in PRESET_DRIVERS:
            known = ", ".join(sorted(PRESET_DRIVERS))
            raise ValueError(f"unknown driver profile preset '{value}'; known: {known}")
        return PRESET_DRIVERS[key]
    if not isinstance(value, Mapping):
        raise ValueError("driver_profile must be a preset string or an object")
    if value.get("format", 1) != 1:
        raise ValueError("driver_profile.format must be 1")
    base_name = value.get("base", "elite")
    if not isinstance(base_name, str) or base_name.strip().lower() not in PRESET_DRIVERS:
        raise ValueError(f"driver_profile.base '{base_name}' is not a known preset")
    base = PRESET_DRIVERS[base_name.strip().lower()]
    kwargs: dict[str, Any] = {name: getattr(base, name) for name in _PROFILE_FIELDS}
    for name in _PROFILE_FIELDS:
        if name in value and value[name] is not None:
            kwargs[name] = value[name]
    if "id" not in value and "base" in value:
        kwargs["id"] = str(base.id)
    return DriverProfile(format=1, **kwargs)


@dataclass(slots=True)
class DriverRuntime:
    """Per-robot mutable runtime buffer for delayed perception and fault tracking."""

    peer_history: list[tuple[float, dict[str, tuple[tuple[float, float], tuple[float, float]]]]] = field(default_factory=list)
    hesitate_until_s: float = 0.0
    last_switch_module: str | None = None
    last_double_commit_goal: str | None = None


def filter_observation_for_driver(
    obs: WorldObservation,
    profile: DriverProfile,
    runtime: DriverRuntime,
) -> tuple[WorldObservation, bool]:
    """Apply reaction lag, imperfect partner-claim awareness and pin-overstay masking."""
    now = obs.now_s
    snapshot = {p.robot_id: (p.xy_m, p.vel_mps) for p in obs.peers}
    runtime.peer_history.append((now, snapshot))
    cutoff = now - max(profile.reaction_delay_s, 0.0) - 2.0
    while len(runtime.peer_history) > 2 and runtime.peer_history[0][0] < cutoff:
        runtime.peer_history.pop(0)

    peers = obs.peers
    if profile.reaction_delay_s > 0.0 and obs.peers:
        target_t = now - profile.reaction_delay_s
        delayed = runtime.peer_history[0][1]
        for hist_t, hist_map in runtime.peer_history:
            if hist_t <= target_t + 1e-9:
                delayed = hist_map
            else:
                break
        peers = tuple(
            replace(p, xy_m=delayed[p.robot_id][0], vel_mps=delayed[p.robot_id][1]) if p.robot_id in delayed else p
            for p in peers
        )

    if profile.pin_overstay_prob > 0.0 and peers:
        masked_peers = []
        for p in peers:
            if p.pin_elapsed_s > 0.0 and obs.draw(f"pin_overstay:{p.robot_id}") < profile.pin_overstay_prob:
                masked_peers.append(replace(p, pin_elapsed_s=0.0))
            else:
                masked_peers.append(p)
        peers = tuple(masked_peers)

    stock = obs.stock
    ignored_any = False
    if profile.ignore_partner_claim_prob > 0.0 and stock:
        new_stock = []
        for item in stock:
            if item.claimed_by_partner and obs.draw(f"claim:{item.target_id}") < profile.ignore_partner_claim_prob:
                new_stock.append(replace(item, claimed_by_partner=False))
                ignored_any = True
            else:
                new_stock.append(item)
        stock = tuple(new_stock)

    endgame = obs.endgame_target
    if (
        str(obs.phase).upper() == "DRIVER_OPERATED"
        and profile.endgame_late_s > 0.0
        and endgame is not None
        and not endgame.latched
    ):
        if obs.remaining_s > max(2.0, endgame.climb_s + 2.0) and obs.remaining_s > 16.0 - profile.endgame_late_s:
            endgame = None

    return replace(obs, peers=peers, stock=stock, endgame_target=endgame), ignored_any


def apply_driver_execution(
    obs: WorldObservation,
    dec: RoleDecision,
    profile: DriverProfile,
    runtime: DriverRuntime,
    partner_claimed_ids: Collection[str],
) -> tuple[RoleDecision, dict[str, int]]:
    """Apply mode-switch hesitation, double-commit tagging and waypoint noise."""
    counts = {"double_commit": 0, "hesitation": 0}
    switched = runtime.last_switch_module is not None and dec.module != runtime.last_switch_module and bool(dec.module)
    if switched and profile.hesitation_prob > 0.0 and profile.hesitation_s > 0.0:
        if obs.draw(f"hes:{dec.module}") < profile.hesitation_prob:
            runtime.hesitate_until_s = obs.now_s + profile.hesitation_s
            counts["hesitation"] = 1
    if dec.module:
        runtime.last_switch_module = dec.module

    if obs.now_s < runtime.hesitate_until_s and obs.enabled:
        dec = replace(
            dec,
            action="stop",
            outcome="waiting",
            reason="driver_hesitation",
            intake_deployed=False,
            fault_tag="hesitation",
        )
        return dec, counts

    if dec.action in ("drive_to_stock", "collect") and dec.goal_id and dec.goal_id in partner_claimed_ids:
        dec = replace(dec, fault_tag=dec.fault_tag or "double-commit")
        if runtime.last_double_commit_goal != dec.goal_id:
            counts["double_commit"] = 1
            runtime.last_double_commit_goal = dec.goal_id
    elif dec.action not in ("drive_to_stock", "collect"):
        runtime.last_double_commit_goal = None

    if dec.target_xy is not None and profile.waypoint_noise_m > 0.0:
        ang = obs.draw("wp_ang") * 2.0 * pi
        mag = obs.draw("wp_mag") * profile.waypoint_noise_m
        dec = replace(dec, target_xy=(dec.target_xy[0] + cos(ang) * mag, dec.target_xy[1] + sin(ang) * mag))

    return dec, counts
