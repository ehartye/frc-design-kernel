"""Pure data types for composable simulation AI policies, observations and decisions.

Kept separate from ``role_ai.py`` so sibling modules (``driver_profile``,
``defense_ai``, ``custom_behavior``, ``concept_spec``) share immutable types
without circular imports.
"""

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
from math import isfinite
from types import MappingProxyType
from typing import Any, Literal


type Retrieval = Literal["nearest", "area-weighted"]
type BuiltinModuleName = Literal[
    "collect_stock",
    "score_target",
    "ferry_stock",
    "defend_zone",
    "corridor_warden",
    "source_denier",
    "pin_and_release",
    "endgame_climb",
]
type ModuleName = str
type RoleAction = Literal[
    "stop",
    "drive_to_stock",
    "collect",
    "drive_to_score",
    "stage_for_window",
    "deliver",
    "drive_to_ferry",
    "ferry_release",
    "defend_shadow",
    "defend_back_off",
    "drive_to_endgame",
    "climb",
    "recover",
    "drive_to_point",
    "hold_corridor",
    "intercept_peer",
]
type RoleOutcome = Literal["running", "waiting", "abandoned", "interrupted", "release_observed", "latched"]

VALID_ACTIONS: frozenset[str] = frozenset({
    "stop",
    "drive_to_stock",
    "collect",
    "drive_to_score",
    "stage_for_window",
    "deliver",
    "drive_to_ferry",
    "ferry_release",
    "defend_shadow",
    "defend_back_off",
    "drive_to_endgame",
    "climb",
    "recover",
    "drive_to_point",
    "hold_corridor",
    "intercept_peer",
})

VALID_OUTCOMES: frozenset[str] = frozenset({
    "running",
    "waiting",
    "abandoned",
    "interrupted",
    "release_observed",
    "latched",
})


def _num(value, path: str, *, positive: bool = False) -> float:
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) and value >= 0
    if not ok or (positive and value == 0):
        raise ValueError(f"{path} must be a finite {'positive' if positive else 'nonnegative'} number")
    return float(value)


def _pos_int(value, path: str) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"{path} must be a positive integer")
    return value


@dataclass(frozen=True, slots=True)
class AreaPolicy:
    priority: float
    max_route_m: float
    max_pursuit_s: float | None


@dataclass(frozen=True, slots=True)
class Route:
    """The most recent feasible route estimate supplied to the bot."""

    status: Literal["reachable", "blocked", "unknown"]
    distance_m: float | None = None
    travel_s: float | None = None

    def __post_init__(self):
        if self.status == "reachable":
            _num(self.distance_m, "route.distance_m")
            _num(self.travel_s, "route.travel_s")
        elif self.status not in ("blocked", "unknown") or self.distance_m is not None or self.travel_s is not None:
            raise ValueError("blocked or unknown routes have no distance or travel estimate")


@dataclass(frozen=True, slots=True)
class OutletRelease:
    """A received observation of a particular piece physically leaving through the outlet."""

    target_id: str
    at_s: float

    def __post_init__(self):
        _num(self.at_s, "outlet_release.at_s")


@dataclass(frozen=True, slots=True)
class BehaviorCondition:
    """Optional phase, clock, stock or score-margin gate for a behavior module."""

    phases: tuple[str, ...] = ()
    min_remaining_s: float | None = None
    max_remaining_s: float | None = None
    min_field_stock: int | None = None
    max_field_stock: int | None = None
    min_score_margin: float | None = None
    max_score_margin: float | None = None
    window_open: bool | None = None


@dataclass(frozen=True, slots=True)
class BehaviorSpec:
    """One configured behavior module attached to a robot's arbiter stack."""

    module: ModuleName
    priority: float
    params: Mapping[str, Any]
    when: BehaviorCondition = BehaviorCondition()


@dataclass(frozen=True, slots=True)
class CustomBehaviorDecl:
    """Validated narrow-door custom behavior entry loaded from ``custom_behaviors/``."""

    name: str
    file: str
    reason: str
    limits: str
    capabilities: frozenset[str]
    fn: Any
    sha256: str
    lines: int


@dataclass(frozen=True, slots=True)
class RolePolicy:
    """Immutable per-bot modular AI assignment loaded from project settings."""

    label: str
    retrieval: Retrieval
    areas: Mapping[str, AreaPolicy]
    behaviors: tuple[BehaviorSpec, ...]
    decision_interval_s: float
    commitment_s: float
    confirm_s: float
    recovery_s: float
    cooldown_s: float
    custom: Mapping[str, CustomBehaviorDecl] = MappingProxyType({})


@dataclass(frozen=True, slots=True)
class StockOption:
    target_id: str
    area_id: str
    route: Route
    at_intake: bool
    claimed_by_partner: bool = False
    score_reserve_s: float = 0.0
    service_s: float = 0.0


@dataclass(frozen=True, slots=True)
class ScoreOpportunity:
    target_id: str
    route: Route
    ready: bool
    window_open: bool
    next_window_in_s: float | None
    service_s: float


@dataclass(frozen=True, slots=True)
class DefendOpportunity:
    target_id: str
    route: Route
    in_legal_zone: bool
    pin_elapsed_s: float
    pin_limit_s: float


@dataclass(frozen=True, slots=True)
class EndgameOpportunity:
    target_id: str
    route: Route
    ready: bool
    latched: bool
    climb_s: float


@dataclass(frozen=True, slots=True)
class PeerObservation:
    """Read-only tactical snapshot of another robot on the field."""

    robot_id: str
    alliance: str
    is_partner: bool
    xy_m: tuple[float, float]
    vel_mps: tuple[float, float]
    held_count: int
    active_action: str
    route: Route
    in_legal_defend_zone: bool = True
    pin_elapsed_s: float = 0.0
    pin_limit_s: float = 3.0


@dataclass(frozen=True, slots=True)
class CorridorOpportunity:
    """Read-only tactical summary of a named corridor passage on the field graph."""

    corridor_id: str
    tag: str
    midpoint_xy: tuple[float, float]
    max_width_m: float | None
    max_height_m: float | None
    route: Route
    opponent_traffic: int = 0
    partner_traffic: int = 0


@dataclass(frozen=True, slots=True)
class WorldObservation:
    """One bot's bounded tactical snapshot at the current simulation clock."""

    now_s: float
    distance_m: float
    phase: str
    enabled: bool
    safe: bool
    remaining_s: float
    held: tuple[str, ...]
    capacity: int
    jammed: bool
    stock: tuple[StockOption, ...]
    score_target: ScoreOpportunity | None = None
    ferry_target: ScoreOpportunity | None = None
    defend_target: DefendOpportunity | None = None
    endgame_target: EndgameOpportunity | None = None
    releases: tuple[OutletRelease, ...] = ()
    field_stock_count: int = 0
    score_margin: float = 0.0
    self_id: str = ""
    alliance: str = "BLUE"
    pose_xy: tuple[float, float] = (0.0, 0.0)
    vel_xy: tuple[float, float] = (0.0, 0.0)
    yaw_rad: float = 0.0
    peers: tuple[PeerObservation, ...] = ()
    corridors: tuple[CorridorOpportunity, ...] = ()
    alliance_signals: Mapping[str, Any] = MappingProxyType({})
    seed: int = 1

    def draw(self, tag: str = "") -> float:
        """Deterministic uniform float in ``[0.0, 1.0)`` keyed by seed, bot, clock and tag."""
        key = f"{self.seed}:{self.self_id}:{round(self.now_s, 4)}:{tag}".encode("utf-8")
        digest = hashlib.blake2b(key, digest_size=8).digest()
        return int.from_bytes(digest, "big") / float(1 << 64)


@dataclass(frozen=True, slots=True)
class RoleState:
    """Mutable-by-replacement state kept per simulated robot."""

    active_module: str | None = None
    commit_until_s: float = 0.0
    pursuit_id: str | None = None
    pursuit_area: str | None = None
    confirm_until_s: float | None = None
    recovery_until_s: float | None = None
    cooldowns: tuple[tuple[str, float], ...] = ()
    last_s: float = 0.0
    last_m: float = 0.0
    pin_target_id: str | None = None
    pin_started_s: float | None = None
    pin_backoff_until_s: float = 0.0
    custom_memory: Mapping[str, Any] = MappingProxyType({})
    goal_anchor_id: str | None = None
    goal_anchor_xy: tuple[float, float] = (0.0, 0.0)
    goal_anchor_s: float = 0.0
    goal_start_xy: tuple[float, float] = (0.0, 0.0)
    goal_started_s: float = 0.0
    stall_count: int = 0


@dataclass(frozen=True, slots=True)
class RoleDecision:
    """Single-owner tactical command emitted by step_role_ai."""

    goal_id: str | None
    action: RoleAction
    outcome: RoleOutcome
    reason: str
    wake_s: float
    intake_deployed: bool
    module: str = ""
    alternatives: tuple[tuple[str, str], ...] = ()
    target_xy: tuple[float, float] | None = None
    target_yaw: float | None = None
    fault_tag: str | None = None
    signal_out: tuple[str, Any] | None = None
