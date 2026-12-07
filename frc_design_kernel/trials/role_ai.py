"""Composable, capability-checked simulation AI modules with a priority arbiter.

Each robot's behavior is assembled from a list of reusable BehaviorSpec modules
(collect_stock, score_target, ferry_stock, defend_zone, endgame_climb) plus a
pluggable stock_selector (nearest or area-weighted). Required robot capabilities
are validated at load time. Every decision step is pure and deterministic.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from math import isfinite
from types import MappingProxyType
from typing import Any, Literal


type Retrieval = Literal["nearest", "area-weighted"]
type ModuleName = Literal["collect_stock", "score_target", "ferry_stock", "defend_zone", "endgame_climb"]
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
]
type RoleOutcome = Literal["running", "waiting", "abandoned", "interrupted", "release_observed", "latched"]


MODULE_CAPABILITIES: Mapping[str, frozenset[str]] = MappingProxyType({
    "collect_stock": frozenset({"drive", "intake"}),
    "score_target": frozenset({"drive", "output"}),
    "ferry_stock": frozenset({"drive", "output"}),
    "defend_zone": frozenset({"drive"}),
    "endgame_climb": frozenset({"drive", "climber"}),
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


def _parse_condition(raw: Any, path: str) -> BehaviorCondition:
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


def _condition_met(cond: BehaviorCondition, obs: "WorldObservation") -> bool:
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


def load_role_policy(
    value: Mapping,
    *,
    native_areas: Collection[str],
    capabilities: Collection[str] = ("drive", "intake", "output", "climber"),
) -> RolePolicy:
    """Validate a modular behavior assignment against native areas and bot capabilities."""
    if not isinstance(value, Mapping):
        raise ValueError("role_policy must be an object")
    if value.get("format") != 1:
        raise ValueError("role_policy.format must be 1")
    selector = value.get("stock_selector")
    if not isinstance(selector, Mapping):
        raise ValueError("role_policy.stock_selector must be an object")
    retrieval = selector.get("module")
    if retrieval not in ("nearest", "area-weighted"):
        raise ValueError("stock_selector.module must be nearest or area-weighted")
    raw_areas = selector.get("areas")
    if not isinstance(raw_areas, Mapping) or not raw_areas:
        raise ValueError("stock_selector.areas must name at least one native area")
    areas = {}
    for area_id, raw in raw_areas.items():
        if area_id not in native_areas:
            raise ValueError(f"stock_selector.areas.{area_id} is not a native area")
        if not isinstance(raw, Mapping):
            raise ValueError(f"stock_selector.areas.{area_id} must be an object")
        max_s = _num(raw["max_pursuit_s"], f"areas.{area_id}.max_pursuit_s") if raw.get("max_pursuit_s") is not None else None
        areas[area_id] = AreaPolicy(
            _num(raw["priority"], f"areas.{area_id}.priority"),
            _num(raw["max_route_m"], f"areas.{area_id}.max_route_m"),
            max_s,
        )
    raw_behaviors = value.get("behaviors")
    if not isinstance(raw_behaviors, (list, tuple)) or not raw_behaviors:
        raise ValueError("role_policy.behaviors must list at least one module")
    cap_set = set(capabilities)
    specs: list[BehaviorSpec] = []
    for idx, item in enumerate(raw_behaviors):
        if not isinstance(item, Mapping):
            raise ValueError(f"behaviors[{idx}] must be an object")
        mod = item.get("module")
        if mod not in MODULE_CAPABILITIES:
            raise ValueError(f"behaviors[{idx}].module '{mod}' is not in the module catalog")
        missing = MODULE_CAPABILITIES[mod] - cap_set
        if missing:
            raise ValueError(f"module '{mod}' requires unsupported capabilities: {', '.join(sorted(missing))}")
        prio = _num(item.get("priority", 1.0), f"behaviors[{idx}].priority")
        params = item.get("params") or {}
        if not isinstance(params, Mapping):
            raise ValueError(f"behaviors[{idx}].params must be an object")
        when = _parse_condition(item.get("when"), f"behaviors[{idx}].when")
        specs.append(BehaviorSpec(mod, prio, MappingProxyType(dict(params)), when))
    arb = value.get("arbiter") or {}
    if not isinstance(arb, Mapping):
        raise ValueError("role_policy.arbiter must be an object")
    return RolePolicy(
        label=str(value.get("label", "modular")),
        retrieval=retrieval,
        areas=MappingProxyType(areas),
        behaviors=tuple(specs),
        decision_interval_s=_num(arb.get("decision_interval_s", 0.25), "arbiter.decision_interval_s", positive=True),
        commitment_s=_num(arb.get("commitment_s", 0.5), "arbiter.commitment_s"),
        confirm_s=_num(arb.get("confirm_s", 1.5), "arbiter.confirm_s", positive=True),
        recovery_s=_num(arb.get("recovery_s", 1.0), "arbiter.recovery_s", positive=True),
        cooldown_s=_num(arb.get("cooldown_s", 2.0), "arbiter.cooldown_s", positive=True),
    )


@dataclass(frozen=True, slots=True)
class StockOption:
    target_id: str
    area_id: str
    route: Route
    at_intake: bool
    claimed_by_partner: bool = False
    score_reserve_s: float = 0.0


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


def _clear(state: RoleState) -> RoleState:
    return replace(state, active_module=None, commit_until_s=0.0, pursuit_id=None, pursuit_area=None,
                   confirm_until_s=None, recovery_until_s=None)


def _evaluate_stock(policy: RolePolicy, state: RoleState, obs: WorldObservation):
    cooling = {tid for tid, until in state.cooldowns if obs.now_s < until}
    evaluated, eligible = [], []
    for item in obs.stock:
        if item.area_id not in policy.areas:
            continue
        limits = policy.areas[item.area_id]
        if item.target_id in cooling:
            evaluated.append((item.target_id, "cooldown"))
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
            eligible.append((item, limits))
    return eligible, tuple(evaluated)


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
    start_s = float(spec.params.get("start_remaining_s", 16.0))
    already_climbing = state.active_module == "endgame_climb"
    if not eg.latched:
        if not already_climbing:
            if obs.remaining_s > start_s or eg.route.travel_s + eg.climb_s > obs.remaining_s:
                return None
            exp_eg = float(spec.params.get("expected_points", 10.0))
            exp_cyc = float(spec.params.get("cycle_points", 3.0))
            rem_cycles = max(0.0, (obs.remaining_s - eg.climb_s) / max(8.0, eg.climb_s))
            if exp_eg < rem_cycles * exp_cyc:
                return None
        elif not eg.ready and eg.route.travel_s > obs.remaining_s:
            return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(_clear(state), active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s)
    if eg.latched:
        return nxt, RoleDecision(eg.target_id, "stop", "latched", "endgame_latched", wake, False, spec.module)
    if eg.ready:
        return nxt, RoleDecision(eg.target_id, "climb", "running", "endgame_climb", wake, False, spec.module)
    return nxt, RoleDecision(eg.target_id, "drive_to_endgame", "running", "endgame_approach", wake, False, spec.module)


def _tick_score(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
    target = obs.score_target
    held = len(obs.held)
    if held == 0 or target is None or target.route.status != "reachable":
        return None
    min_batch = min(obs.capacity, _pos_int(spec.params.get("min_batch", 1), "score_target.min_batch"))
    when_closed = str(spec.params.get("when_closed", "stage"))
    clock_urgent = obs.remaining_s <= target.route.travel_s + target.service_s * held + 2.5
    already_delivering = state.active_module == "score_target" and held > 0
    if not target.window_open and when_closed == "defer" and held < obs.capacity and not clock_urgent:
        return None
    if held < min_batch and not clock_urgent and not already_delivering:
        eligible_stock, _ = _evaluate_stock(policy, state, obs)
        if eligible_stock:
            return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(state, active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s,
                  pursuit_id=None, pursuit_area=None, confirm_until_s=None)
    if target.window_open:
        if target.ready:
            return nxt, RoleDecision(target.target_id, "deliver", "running", "window_open_fire", wake, False, spec.module)
        return nxt, RoleDecision(target.target_id, "drive_to_score", "running", "routing_to_score", wake, False, spec.module)
    if target.ready:
        return nxt, RoleDecision(target.target_id, "stage_for_window", "waiting", "waiting_active_window", wake, False, spec.module)
    return nxt, RoleDecision(target.target_id, "drive_to_score", "running", "staging_for_window", wake, False, spec.module)


def _tick_ferry(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
    target = obs.ferry_target
    held = len(obs.held)
    if held == 0 or target is None or target.route.status != "reachable":
        return None
    if bool(spec.params.get("only_when_window_closed", True)) and obs.score_target and obs.score_target.window_open:
        return None
    min_batch = min(obs.capacity, _pos_int(spec.params.get("min_batch", 1), "ferry_stock.min_batch"))
    if held < min_batch and _evaluate_stock(policy, state, obs)[0]:
        return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(state, active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s,
                  pursuit_id=None, pursuit_area=None, confirm_until_s=None)
    if target.ready:
        return nxt, RoleDecision(target.target_id, "ferry_release", "running", "ferry_ready", wake, False, spec.module)
    return nxt, RoleDecision(target.target_id, "drive_to_ferry", "running", "routing_to_ferry", wake, False, spec.module)


def _tick_collect(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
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
        due = nxt.confirm_until_s or (obs.now_s + policy.confirm_s)
        nxt = replace(nxt, confirm_until_s=due)
        if obs.now_s >= due:
            cooled = (*nxt.cooldowns, (active.target_id, obs.now_s + policy.cooldown_s))
            return replace(_clear(nxt), cooldowns=cooled), RoleDecision(
                active.target_id, "stop", "abandoned", "confirm_timeout", wake, False, spec.module, alts
            )
        return nxt, RoleDecision(active.target_id, "collect", "running", "acquiring_stock",
                                 min(wake, due), True, spec.module, alts)
    reason = "area_weighted" if policy.retrieval == "area-weighted" else "nearest"
    return nxt, RoleDecision(active.target_id, "drive_to_stock", "running", reason, wake, False, spec.module, alts)


def _tick_defend(spec: BehaviorSpec, policy: RolePolicy, state: RoleState, obs: WorldObservation):
    df = obs.defend_target
    if df is None or df.route.status != "reachable":
        return None
    wake = obs.now_s + policy.decision_interval_s
    nxt = replace(_clear(state), active_module=spec.module, commit_until_s=obs.now_s + policy.commitment_s)
    if not df.in_legal_zone:
        return nxt, RoleDecision(df.target_id, "defend_back_off", "running", "illegal_defense_zone", wake, False, spec.module)
    margin = float(spec.params.get("pin_margin_frac", 0.8))
    if df.pin_limit_s > 0 and df.pin_elapsed_s >= margin * df.pin_limit_s:
        return nxt, RoleDecision(df.target_id, "defend_back_off", "running", "pin_foul_avoidance", wake, False, spec.module)
    return nxt, RoleDecision(df.target_id, "defend_shadow", "running", "defend_opponent", wake, False, spec.module)


_TICKERS = {
    "endgame_climb": _tick_endgame,
    "score_target": _tick_score,
    "ferry_stock": _tick_ferry,
    "collect_stock": _tick_collect,
    "defend_zone": _tick_defend,
}


def step_role_ai(policy: RolePolicy, state: RoleState, obs: WorldObservation) -> tuple[RoleState, RoleDecision]:
    """Advance one simulated robot via its modular priority arbiter without mutating world state."""
    if obs.now_s < state.last_s or obs.distance_m < state.last_m:
        raise ValueError("observation clock and odometer must be nondecreasing")
    state = replace(state, last_s=obs.now_s, last_m=obs.distance_m,
                    cooldowns=tuple((k, u) for k, u in state.cooldowns if obs.now_s < u))
    wake = obs.now_s + policy.decision_interval_s
    if not obs.enabled or not obs.safe:
        return _clear(state), RoleDecision(None, "stop", "interrupted",
                                           "disabled" if not obs.enabled else "unsafe", wake, False)
    if obs.remaining_s <= 0:
        return _clear(state), RoleDecision(None, "stop", "interrupted", "clock_expired", wake, False)
    if obs.jammed:
        due = state.recovery_until_s or (obs.now_s + policy.recovery_s)
        if obs.now_s >= due:
            return _clear(state), RoleDecision(state.pursuit_id, "stop", "abandoned", "recovery_timeout", wake, False)
        return replace(state, recovery_until_s=due), RoleDecision(
            state.pursuit_id, "recover", "running", "jam_recovery", min(wake, due), False
        )

    ordered = sorted(enumerate(policy.behaviors), key=lambda pair: (-pair[1].priority, pair[0]))
    # Honor active module commitment unless a strictly higher-priority module is ready to preempt
    if state.active_module and obs.now_s < state.commit_until_s:
        active_spec = next((b for _, b in ordered if b.module == state.active_module and _condition_met(b.when, obs)), None)
        if active_spec is not None:
            for _, spec in ordered:
                if spec.priority <= active_spec.priority:
                    break
                if not _condition_met(spec.when, obs):
                    continue
                res = _TICKERS[spec.module](spec, policy, state, obs)
                if res is not None:
                    return res
            res = _TICKERS[active_spec.module](active_spec, policy, state, obs)
            if res is not None:
                return res

    for _, spec in ordered:
        if not _condition_met(spec.when, obs):
            continue
        res = _TICKERS[spec.module](spec, policy, state, obs)
        if res is not None:
            return res
    return _clear(state), RoleDecision(None, "stop", "waiting", "no_eligible_behavior", wake, False)
