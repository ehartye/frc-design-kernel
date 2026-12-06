"""Compose deterministic robot behaviors over observations from a match runner.

Store a format 1 assignment with each project's simulated bot. The area keys
are native field references. Nearest ranks by feasible route length.
Area-weighted ranks by descending priority, then by feasible route length.
The observed target ID breaks a tie in either selector.

Begin with a fresh BehaviorState for each bot. The runner can supply a new
observation at any time and must reevaluate an intent by its wake time. One
intent owns the bot's controls at a time. The runner chooses paths, applies
actuation and observes custody and outlet events. The referee owns scoring.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from math import isfinite
from types import MappingProxyType
from typing import Literal


type Retrieval = Literal["nearest", "area-weighted"]
type Action = Literal["stop", "drive_to_stock", "collect", "drive_to_delivery", "deliver", "recover"]
type Outcome = Literal["running", "waiting", "abandoned", "interrupted", "release_observed"]


@dataclass(frozen=True, slots=True)
class AreaPolicy:
    priority: float
    max_route_m: float
    max_pursuit_s: float | None


@dataclass(frozen=True, slots=True)
class Behavior:
    retrieval: Retrieval
    areas: Mapping[str, AreaPolicy]
    decision_interval_s: float
    confirm_s: float
    recovery_s: float
    cooldown_s: float


def _table(value, expected, optional=(), *, path):
    if not isinstance(value, Mapping):
        raise ValueError(f"{path} must be an object")
    extra = value.keys() - (set(expected) | set(optional))
    if extra:
        raise ValueError(f"{path} has unknown fields: {', '.join(sorted(map(str, extra)))}")
    missing = set(expected) - value.keys()
    if missing:
        raise ValueError(f"{path} is missing: {', '.join(sorted(missing))}")
    return value


def _number(value, path, *, positive=False):
    try:
        valid = type(value) in (int, float) and isfinite(value) and value >= 0
    except OverflowError:
        valid = False
    if not valid or (positive and value == 0):
        bound = "positive" if positive else "nonnegative"
        raise ValueError(f"{path} must be a finite {bound} number")
    return value


def load_behavior(value: Mapping, *, native_areas: Collection[str], capabilities: Collection[str]) -> Behavior:
    """Read one project-owned bot assignment written in behavior format 1."""
    times = ("decision_interval_s", "confirm_s", "recovery_s", "cooldown_s")
    row = _table(value, ("format", "retrieval", "areas", *times), path="behavior")
    if type(row["format"]) is not int or row["format"] != 1:
        raise ValueError("behavior.format must be 1")
    if row["retrieval"] not in ("nearest", "area-weighted"):
        raise ValueError("behavior.retrieval must be nearest or area-weighted")
    missing = {"drive", "collect", "deliver", "recover"} - set(capabilities)
    if missing:
        raise ValueError(f"unsupported behavior capabilities: {', '.join(sorted(missing))}")
    raw_areas = row["areas"]
    if not isinstance(raw_areas, Mapping) or not raw_areas:
        raise ValueError("behavior.areas must name at least one native area")
    areas = {}
    for area_id, raw in raw_areas.items():
        path = f"behavior.areas.{area_id}"
        if area_id not in native_areas:
            raise ValueError(f"{path} is not a native area")
        area = _table(raw, ("priority", "max_route_m"), ("max_pursuit_s",), path=path)
        limit = _number(area["max_pursuit_s"], f"{path}.max_pursuit_s") if "max_pursuit_s" in area else None
        areas[area_id] = AreaPolicy(_number(area["priority"], f"{path}.priority"),
                                   _number(area["max_route_m"], f"{path}.max_route_m"), limit)
    return Behavior(row["retrieval"], MappingProxyType(areas),
                    *(_number(row[name], f"behavior.{name}", positive=True) for name in times))


@dataclass(frozen=True, slots=True)
class Route:
    """The most recent feasible route estimate supplied to the bot."""

    status: Literal["reachable", "blocked", "unknown"]
    distance_m: float | None = None
    travel_s: float | None = None

    def __post_init__(self):
        if self.status == "reachable":
            _number(self.distance_m, "route.distance_m")
            _number(self.travel_s, "route.travel_s")
        elif self.status not in ("blocked", "unknown") or self.distance_m is not None or self.travel_s is not None:
            raise ValueError("blocked or unknown routes have no distance or travel estimate")


@dataclass(frozen=True, slots=True)
class Stock:
    target_id: str
    area_id: str
    available: bool | None
    route: Route
    score_reserve_s: float | None
    at_intake: bool

    def __post_init__(self):
        if self.score_reserve_s is not None:
            _number(self.score_reserve_s, "stock.score_reserve_s")


@dataclass(frozen=True, slots=True)
class Delivery:
    target_id: str
    route: Route
    ready: bool | None
    service_s: float | None

    def __post_init__(self):
        if self.service_s is not None:
            _number(self.service_s, "delivery.service_s")


@dataclass(frozen=True, slots=True)
class OutletRelease:
    """A received observation of a particular piece physically leaving through the outlet."""

    target_id: str
    at_s: float

    def __post_init__(self):
        _number(self.at_s, "outlet_release.at_s")


@dataclass(frozen=True, slots=True)
class Observation:
    """One bot's received information. Use None for missing values and an empty tuple for observed empty stock or hold."""

    now_s: float
    distance_m: float
    phase: str | None
    enabled: bool | None
    safe: bool | None
    remaining_s: float | None
    held: tuple[str, ...] | None
    jammed: bool | None
    stock: tuple[Stock, ...] | None
    delivery: Delivery | None
    releases: tuple[OutletRelease, ...] = ()

    def __post_init__(self):
        _number(self.now_s, "observation.now_s")
        _number(self.distance_m, "observation.distance_m")
        if self.remaining_s is not None:
            _number(self.remaining_s, "observation.remaining_s")
        if self.stock and len({row.target_id for row in self.stock}) != len(self.stock):
            raise ValueError("observation contains duplicate stock target IDs")
        if any(row.at_s > self.now_s for row in self.releases):
            raise ValueError("outlet event must occur by the observation time")


@dataclass(frozen=True, slots=True)
class Pursuit:
    target_id: str
    area_id: str
    limits: AreaPolicy
    start_s: float
    start_m: float
    confirm_until_s: float | None = None
    unknown_until_s: float | None = None


@dataclass(frozen=True, slots=True)
class ReleaseRequest:
    issued_s: float
    due_s: float
    target_ids: tuple[str, ...]
    witnessed: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BehaviorState:
    """Create one fresh value per bot and per run. Every update returns a new value."""

    pursuit: Pursuit | None = None
    delivery_id: str | None = None
    release: ReleaseRequest | None = None
    recovery_until_s: float | None = None
    recovery_used: bool = False
    recovery_reason: str = ""
    cooldowns: tuple[tuple[str, float], ...] = ()
    delivery_cooldowns: tuple[tuple[str, float], ...] = ()
    next_choice_s: float = 0.0
    last_s: float = 0.0
    last_m: float = 0.0


@dataclass(frozen=True, slots=True)
class Evaluation:
    target_id: str
    area_id: str
    reason: str
    route: Route
    limits: AreaPolicy
    score_reserve_s: float | None
    spent_m: float
    spent_s: float


@dataclass(frozen=True, slots=True)
class Decision:
    goal: str | None
    action: Action
    outcome: Outcome
    reason: str
    wake_s: float
    alternatives: tuple[Evaluation, ...] = ()
    observed_released: tuple[str, ...] = ()


def _emit(state, deadline, action, reason, *, outcome="running", alternatives=(), released=()):
    goal = state.pursuit.target_id if state.pursuit else state.delivery_id
    return state, Decision(goal, action, outcome, reason, deadline, alternatives, released)


def _clear(state):
    return replace(state, pursuit=None, delivery_id=None, release=None,
                   recovery_until_s=None, recovery_used=False, recovery_reason="")


def _abandon(config, state, obs, reason, alternatives=()):
    next_choice = obs.now_s + config.decision_interval_s
    parked = replace(_clear(state), next_choice_s=next_choice)
    cooldown_until = obs.now_s + config.cooldown_s
    if state.pursuit:
        parked = replace(parked, cooldowns=(*state.cooldowns, (state.pursuit.target_id, cooldown_until)))
    elif state.delivery_id is not None and reason != "delivery_changed":
        parked = replace(parked, delivery_cooldowns=(*state.delivery_cooldowns, (state.delivery_id, cooldown_until)))
    _, decision = _emit(state, next_choice, "stop", reason, outcome="abandoned", alternatives=alternatives)
    return parked, decision


def _eligible(stock, limits, remaining_s, spent_m, spent_s):
    if stock.available is not True:
        return "stock_unavailable" if stock.available is False else "stock_unknown"
    route = stock.route
    if route.status != "reachable":
        return f"route_{route.status}"
    if spent_m + route.distance_m > limits.max_route_m:
        return "route_budget"
    if limits.max_pursuit_s is not None and spent_s + route.travel_s > limits.max_pursuit_s:
        return "pursuit_time"
    if stock.score_reserve_s is None:
        return "score_unknown"
    if route.travel_s + stock.score_reserve_s > remaining_s:
        return "score_clock"
    return "eligible"


def _evaluate(stock, limits, obs, *, spent_m=0.0, spent_s=0.0, cooling_down=False):
    reason = "cooldown" if cooling_down else _eligible(stock, limits, obs.remaining_s, spent_m, spent_s)
    return Evaluation(stock.target_id, stock.area_id, reason, stock.route, limits,
                      stock.score_reserve_s, spent_m, spent_s)


def _rank_nearest(entry):
    return entry.route.distance_m, entry.target_id


def _rank_area(entry):
    return -entry.limits.priority, entry.route.distance_m, entry.target_id


def _choose(config, state, obs):
    wake = obs.now_s + config.decision_interval_s
    if obs.now_s < state.next_choice_s:
        return _emit(state, state.next_choice_s, "stop", "waiting_to_choose", outcome="waiting")
    if obs.stock is None:
        return _emit(replace(state, next_choice_s=wake), wake, "stop", "stock_unknown", outcome="waiting")
    cooling = {target for target, _ in state.cooldowns}
    options = {stock.target_id: stock for stock in obs.stock if stock.area_id in config.areas}
    evaluated = tuple(_evaluate(stock, config.areas[stock.area_id], obs, cooling_down=target_id in cooling)
                      for target_id, stock in sorted(options.items()))
    rank = _rank_nearest if config.retrieval == "nearest" else _rank_area
    chosen = min((entry for entry in evaluated if entry.reason == "eligible"), key=rank, default=None)
    if chosen is None:
        return _emit(replace(state, next_choice_s=wake), wake, "stop", "no_eligible_stock",
                     outcome="waiting", alternatives=evaluated)
    pursuit = Pursuit(chosen.target_id, chosen.area_id, chosen.limits, obs.now_s, obs.distance_m)
    reason = "nearest" if config.retrieval == "nearest" else "area_weighted"
    return _collect(config, replace(state, pursuit=pursuit), obs, options[chosen.target_id], reason, evaluated)


def _recover(config, state, obs, reason):
    wake = obs.now_s + config.decision_interval_s
    if state.pursuit is None and state.delivery_id is None:
        return _emit(state, wake, "stop", reason, outcome="waiting")
    deadline = state.recovery_until_s
    if deadline is None:
        if state.recovery_used:
            return _abandon(config, state, obs, "recovery_exhausted")
        deadline = obs.now_s + config.recovery_s
        state = replace(state, recovery_until_s=deadline, recovery_used=True, recovery_reason=reason)
    if obs.now_s >= deadline:
        return _abandon(config, state, obs, "recovery_timeout")
    return _emit(state, min(wake, deadline), "recover", state.recovery_reason)


def _collect(config, state, obs, stock, reason, alternatives):
    wake = obs.now_s + config.decision_interval_s
    pursuit = state.pursuit
    if not stock.at_intake:
        return _emit(state, wake, "drive_to_stock", reason, alternatives=alternatives)
    deadline = pursuit.confirm_until_s
    if deadline is None:
        deadline = obs.now_s + config.confirm_s
        pursuit = replace(pursuit, confirm_until_s=deadline)
        state = replace(state, pursuit=pursuit)
    if obs.now_s >= deadline:
        return _recover(config, state, obs, "confirm_timeout")
    return _emit(state, min(wake, deadline), "collect", reason, alternatives=alternatives)


def _continue_pursuit(config, state, obs):
    pursuit = state.pursuit
    stock = next((row for row in obs.stock or ()
                  if row.target_id == pursuit.target_id and row.area_id == pursuit.area_id), None)
    evaluation = None if stock is None else _evaluate(stock, pursuit.limits, obs,
                                                      spent_m=obs.distance_m - pursuit.start_m,
                                                      spent_s=obs.now_s - pursuit.start_s)
    reason = evaluation.reason if evaluation else "stock_unknown"
    alternatives = (evaluation,) if evaluation else ()
    if reason in ("stock_unknown", "route_unknown", "score_unknown"):
        deadline = pursuit.unknown_until_s or obs.now_s + config.decision_interval_s
        if obs.now_s < deadline:
            waiting = replace(state, pursuit=replace(pursuit, unknown_until_s=deadline))
            return _emit(waiting, deadline, "stop", reason, outcome="waiting", alternatives=alternatives)
    if reason != "eligible":
        return _abandon(config, state, obs, reason, alternatives)
    resumed = replace(state, pursuit=replace(pursuit, unknown_until_s=None))
    return _collect(config, resumed, obs, stock, "pursuing", alternatives)


def _deliver(config, state, obs):
    wake = obs.now_s + config.decision_interval_s
    if not obs.held:
        return _abandon(config, state, obs, "custody_lost")
    delivery = obs.delivery
    if delivery is None:
        return _emit(state, wake, "stop", "delivery_unknown", outcome="waiting")
    if state.delivery_id and delivery.target_id != state.delivery_id:
        return _abandon(config, state, obs, "delivery_changed")
    cooldown_until = next((until for target_id, until in state.delivery_cooldowns
                           if target_id == delivery.target_id), None)
    if cooldown_until is not None:
        return _emit(state, min(wake, cooldown_until), "stop", "delivery_cooldown", outcome="waiting")
    if delivery.route.status != "reachable":
        return _emit(state, wake, "stop", f"delivery_route_{delivery.route.status}", outcome="waiting")
    if delivery.service_s is None:
        return _emit(state, wake, "stop", "service_unknown", outcome="waiting")
    if delivery.route.travel_s + delivery.service_s > obs.remaining_s:
        return _emit(state, wake, "stop", "score_clock", outcome="waiting")
    state = replace(state, delivery_id=delivery.target_id)
    if delivery.ready is None:
        return _emit(state, wake, "stop", "delivery_readiness_unknown", outcome="waiting")
    if not delivery.ready:
        return _emit(state, wake, "drive_to_delivery", "routing_to_delivery")
    release = state.release
    if release is None:
        release = ReleaseRequest(obs.now_s, obs.now_s + config.confirm_s, obs.held)
        state = replace(state, release=release)
    if obs.now_s >= release.due_s:
        return _recover(config, state, obs, "release_timeout")
    return _emit(state, min(wake, release.due_s), "deliver", "delivery_ready")


def _observe_release(config, state, obs):
    release = state.release
    pending = set(release.target_ids)
    witnessed = set(release.witnessed)
    witnessed.update(row.target_id for row in obs.releases
                     if row.target_id in pending and release.issued_s < row.at_s <= release.due_s)
    missing = pending - set(obs.held)
    confirmed = missing & witnessed
    if confirmed:
        wake = obs.now_s + config.decision_interval_s
        _, receipt = _emit(state, wake, "stop", "outlet_witness", outcome="release_observed",
                           released=tuple(sorted(confirmed)))
        pending -= confirmed
        if pending:
            updated = replace(release, target_ids=tuple(sorted(pending)), witnessed=tuple(sorted(witnessed - confirmed)))
            return replace(state, release=updated), receipt
        if obs.held:
            return replace(state, release=None), receipt
        return replace(_clear(state), next_choice_s=wake), receipt
    if missing or witnessed:
        if obs.now_s >= release.due_s:
            return _abandon(config, state, obs, "custody_lost" if missing else "custody_conflict")
        waiting = replace(state, release=replace(release, witnessed=tuple(sorted(witnessed))))
        reason = "outlet_witness_pending" if missing else "custody_update_pending"
        return _emit(waiting, release.due_s, "stop", reason, outcome="waiting")
    return None


def decide(config: Behavior, state: BehaviorState, obs: Observation) -> tuple[BehaviorState, Decision]:
    """Advance one bot without mutating physical state. Apply a new observation before its next scheduled wake."""
    if obs.now_s < state.last_s or obs.distance_m < state.last_m:
        raise ValueError("observation clock and odometer must be nondecreasing within a run")
    state = replace(state, last_s=obs.now_s, last_m=obs.distance_m,
                    cooldowns=tuple(row for row in state.cooldowns if obs.now_s < row[1]),
                    delivery_cooldowns=tuple(row for row in state.delivery_cooldowns if obs.now_s < row[1]))
    wake = obs.now_s + config.decision_interval_s
    if obs.enabled is False or obs.safe is False:
        reason = "disabled" if obs.enabled is False else "unsafe"
        return _emit(_clear(state), wake, "stop", reason, outcome="interrupted")
    if (obs.enabled is None or obs.safe is None or obs.phase is None or obs.remaining_s is None
            or obs.held is None or obs.jammed is None):
        return _emit(state, wake, "stop", "observation_unknown", outcome="waiting")
    if state.release and (received := _observe_release(config, state, obs)) is not None:
        return received
    if obs.remaining_s == 0:
        return _emit(_clear(state), wake, "stop", "clock_expired", outcome="interrupted")
    timed_recovery = state.recovery_until_s is not None and (
        state.recovery_reason == "release_timeout" or (state.recovery_reason == "confirm_timeout" and not obs.held)
    )
    if obs.jammed or timed_recovery:
        return _recover(config, state, obs, "jam")
    if state.recovery_until_s is not None:
        pursuit = replace(state.pursuit, confirm_until_s=None) if state.pursuit else None
        state = replace(state, pursuit=pursuit, recovery_until_s=None, recovery_reason="")
    if obs.held or state.delivery_id is not None:
        if state.pursuit:
            state = _clear(state)
        if state.delivery_id is None and obs.now_s < state.next_choice_s:
            return _emit(state, state.next_choice_s, "stop", "waiting_to_choose", outcome="waiting")
        return _deliver(config, state, obs)
    if state.pursuit:
        return _continue_pursuit(config, state, obs)
    return _choose(config, state, obs)
