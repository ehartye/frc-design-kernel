"""Pure data types for composable simulation AI policies, observations and decisions.

Kept separate from ``role_ai.py`` so sibling modules (``driver_profile``,
``defense_ai``, ``custom_behavior``, ``concept_spec``) share immutable types
without circular imports.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
import hashlib
from math import hypot, isfinite
from types import MappingProxyType
from typing import Any, Literal


type Retrieval = Literal["nearest", "area-weighted"]
type BuiltinModuleName = Literal[
    "collect_stock",
    "score_target",
    "ferry_stock",
    "bank_stock",
    "defend_zone",
    "corridor_warden",
    "source_denier",
    "pin_and_release",
    "shot_blocker",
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
    "drive_to_bank",
    "bank_release",
    "defend_shadow",
    "defend_back_off",
    "drive_to_endgame",
    "climb",
    "unlatch",
    "recover",
    "drive_to_point",
    "hold_corridor",
    "intercept_peer",
    "block_shot",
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
    "drive_to_bank",
    "bank_release",
    "defend_shadow",
    "defend_back_off",
    "drive_to_endgame",
    "climb",
    "unlatch",
    "recover",
    "drive_to_point",
    "hold_corridor",
    "intercept_peer",
    "block_shot",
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
    xy_m: tuple[float, float] | None = None
    sweep_bonus_m: float = 0.0


@dataclass(frozen=True, slots=True)
class ScoreOpportunity:
    target_id: str
    route: Route
    ready: bool
    window_open: bool
    next_window_in_s: float | None
    service_s: float
    window_remaining_s: float | None = None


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
    periods: tuple[str, ...] = ()
    points: float = 10.0
    unlatch_after_auto: bool = True
    level_rank: int = 1
    latched_period: str | None = None


@dataclass(frozen=True, slots=True)
class BankingOpportunity:
    target_id: str
    route: Route
    ready: bool
    stored_count: int
    capacity: int
    service_s: float
    route_id: str = ""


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
    auto_remaining_s: float | None = None
    banking_target: BankingOpportunity | None = None
    latched_period: str | None = None
    reserve_post_climb_piece: bool = False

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
    cluster_exclusions: tuple[tuple[float, float, float], ...] = ()
    gid_strikes: tuple[tuple[str, int], ...] = ()
    area_stalls: tuple[tuple[str, int], ...] = ()
    last_held_count: int = 0


def match_policy_area(area_id: str, areas_map: Mapping[str, AreaPolicy], opp_tag: str = "") -> AreaPolicy | None:
    """Match an exact copy-qualified area key, its bare zone prefix, or its parent gameplay zone."""
    if not area_id:
        return None
    if opp_tag and opp_tag in f" {area_id} ":
        return None
    if area_id in areas_map:
        return areas_map[area_id]
    base = area_id.split(" ", 1)[0]
    if base in areas_map:
        return areas_map[base]
    if "staging" in base.lower() and "-" in base:
        rest = area_id[len(base):]
        cur = base
        while "-" in cur:
            cur = cur.rsplit("-", 1)[0]
            if "." not in cur:
                break
            if rest and f"{cur}{rest}" in areas_map:
                return areas_map[f"{cur}{rest}"]
            if cur in areas_map:
                return areas_map[cur]
    return None


def parse_condition(raw: Any, path: str) -> BehaviorCondition:
    if raw is None:
        return BehaviorCondition()
    if not isinstance(raw, Mapping):
        raise ValueError(f"{path} must be an object")
    phases = tuple(str(p) for p in raw.get("phases", ()))

    def _opt_float(key: str) -> float | None:
        val = raw.get(key)
        if val is None:
            return None
        if not isinstance(val, (int, float)) or isinstance(val, bool) or not isfinite(val):
            raise ValueError(f"{path}.{key} must be a finite number")
        return float(val)

    def _opt_int(key: str) -> int | None:
        val = raw.get(key)
        if val is None:
            return None
        if type(val) is not int or val < 0:
            raise ValueError(f"{path}.{key} must be a nonnegative integer")
        return val

    w_open = raw.get("window_open")
    if w_open is not None and not isinstance(w_open, bool):
        raise ValueError(f"{path}.window_open must be a boolean")
    return BehaviorCondition(
        phases=phases,
        min_remaining_s=_opt_float("min_remaining_s"),
        max_remaining_s=_opt_float("max_remaining_s"),
        min_field_stock=_opt_int("min_field_stock"),
        max_field_stock=_opt_int("max_field_stock"),
        min_score_margin=_opt_float("min_score_margin"),
        max_score_margin=_opt_float("max_score_margin"),
        window_open=w_open,
    )


def condition_met(cond: BehaviorCondition, obs: WorldObservation) -> bool:
    if cond.phases and obs.phase not in cond.phases:
        return False
    if cond.min_remaining_s is not None and obs.remaining_s < cond.min_remaining_s:
        return False
    if cond.max_remaining_s is not None and obs.remaining_s > cond.max_remaining_s:
        return False
    if cond.min_field_stock is not None and obs.field_stock_count < cond.min_field_stock:
        return False
    if cond.max_field_stock is not None and obs.field_stock_count > cond.max_field_stock:
        return False
    if cond.min_score_margin is not None and obs.score_margin < cond.min_score_margin:
        return False
    if cond.max_score_margin is not None and obs.score_margin > cond.max_score_margin:
        return False
    if cond.window_open is not None and obs.score_target is not None:
        if obs.score_target.window_open != cond.window_open:
            return False
    return True


def parse_stock_selector(
    selector: Any, native_areas: Collection[str], requires_selector: bool
) -> tuple[Retrieval, Mapping[str, AreaPolicy]]:
    if selector is None and not requires_selector:
        return "nearest", MappingProxyType({})
    if not isinstance(selector, Mapping):
        raise ValueError("role_policy.stock_selector must be an object")
    retrieval = selector.get("module")
    if retrieval not in ("nearest", "area-weighted"):
        raise ValueError("stock_selector.module must be nearest or area-weighted")
    raw_areas = selector.get("areas")
    if not isinstance(raw_areas, Mapping) or not raw_areas:
        raise ValueError("stock_selector.areas must name at least one native area")
    areas: dict[str, AreaPolicy] = {}
    native_set = set(native_areas)
    native_bases = {a.split(" ", 1)[0] for a in native_set}
    for area_id, raw in raw_areas.items():
        if area_id not in native_set and area_id not in native_bases:
            raise ValueError(f"stock_selector.areas.{area_id} is not a native area")
        if not isinstance(raw, Mapping):
            raise ValueError(f"stock_selector.areas.{area_id} must be an object")
        raw_s = raw.get("max_route_s") if raw.get("max_route_s") is not None else raw.get("max_pursuit_s")
        max_s = _num(raw_s, f"areas.{area_id}.max_route_s") if raw_s is not None else None
        raw_m = raw.get("max_route_m")
        if raw_m is None and max_s is not None:
            max_m = float("inf")
        else:
            max_m = _num(raw_m, f"areas.{area_id}.max_route_m")
        areas[area_id] = AreaPolicy(_num(raw["priority"], f"areas.{area_id}.priority"), max_m, max_s)
    return retrieval, MappingProxyType(areas)


def in_cluster_exclusion(item: StockOption, state: RoleState, now_s: float, radius_m: float = 0.60) -> bool:
    """Return True when ``item`` lies within ``radius_m`` of an active failed-pickup cluster."""
    if item.xy_m is None or not state.cluster_exclusions:
        return False
    ix, iy = item.xy_m
    return any(now_s < until and hypot(ix - cx, iy - cy) <= radius_m for cx, cy, until in state.cluster_exclusions)


def record_collect_failure(
    state: RoleState,
    gid: str,
    area_id: str | None,
    xy: tuple[float, float] | None,
    now_s: float,
    base_cd: float,
) -> tuple[tuple[tuple[str, float], ...], tuple[tuple[float, float, float], ...], tuple[tuple[str, int], ...], tuple[tuple[str, int], ...]]:
    """Apply exponential backoff to ``gid``, add 0.6 m cluster exclusion, and cool area on >= 2 stalls."""
    strikes = dict(state.gid_strikes)
    s_cnt = strikes.get(gid, 0) + 1
    strikes[gid] = s_cnt
    cd_gid = min(18.0, base_cd * (2.0 ** min(3, s_cnt - 1)))
    new_cools: list[tuple[str, float]] = [(gid, now_s + cd_gid)]
    clusters = [(cx, cy, u) for cx, cy, u in state.cluster_exclusions if now_s < u]
    if xy is not None:
        clusters.append((float(xy[0]), float(xy[1]), now_s + cd_gid))
    a_stalls = dict(state.area_stalls)
    if area_id:
        ac = a_stalls.get(area_id, 0) + 1
        a_stalls[area_id] = ac
        if ac >= 2:
            cd_area = min(20.0, max(4.5, base_cd * (2.0 ** min(3, ac - 1))))
            new_cools.append((f"area:{area_id}", now_s + cd_area))
    return (*state.cooldowns, *new_cools), tuple(clusters), tuple(sorted(strikes.items())), tuple(sorted(a_stalls.items()))


def should_continue_batch_unload(policy: RolePolicy, state: RoleState, obs: WorldObservation) -> bool:
    """Keep draining an active ferry/bank batch to zero instead of ping-ponging 1 piece with collect_stock."""
    if state.active_module not in ("ferry_stock", "bank_stock") or not obs.held:
        return False
    spec = next((b for b in policy.behaviors if b.module == state.active_module), None)
    if spec is None:
        return False
    sc = obs.score_target
    if sc is not None and sc.window_open and bool(spec.params.get("only_when_window_closed", True)):
        cooling = {tid for tid, until in state.cooldowns if obs.now_s < until}
        if not (state.active_module == "ferry_stock" and bool(spec.params.get("allow_on_congestion", True)) and f"target:{sc.target_id}" in cooling):
            return False
    score_spec = next((b for b in policy.behaviors if b.module == "score_target"), None)
    if sc is not None and not sc.window_open and sc.next_window_in_s is not None and score_spec is not None:
        lead_s = max(0.0, float(score_spec.params.get("stage_lead_s", 2.5)))
        sc_tr = (sc.route.travel_s or 0.0) if sc.route.status == "reachable" else 0.0
        if sc.next_window_in_s <= sc_tr + lead_s:
            return False
    if state.active_module == "ferry_stock":
        return obs.ferry_target is not None and obs.ferry_target.route.status == "reachable"
    bt = obs.banking_target
    return bt is not None and bt.route.status == "reachable" and bt.stored_count < bt.capacity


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
