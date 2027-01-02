"""Scenario dataclasses, ballistic lead solver, and corridor waypoint helpers for concept@1."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from math import atan2, cos, hypot, isfinite, pi, sin, sqrt, tan

from ..source.concept_geometry_spec import GRAVITY
from .concept_endgame import EndgameTargetSpec
from .concept_metrics import StaffedSupplySpec
from .concept_preloads import InitialPlacementSpec
from .corridor_nav import CorridorGraph
from .driver_profile import PRESET_DRIVERS, DriverProfile
from .role_types import RolePolicy
from .traffic import AgentState, StaticObstacle, StuckState, steer_around_traffic


def _check_pos(value: float, name: str) -> float:
    if not isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be finite and positive, got {value}")
    return float(value)


def _check_nonneg(value: float, name: str) -> float:
    if not isfinite(value) or value < 0.0:
        raise ValueError(f"{name} must be finite and non-negative, got {value}")
    return float(value)


def _heading_error(a: float, b: float) -> float:
    return atan2(sin(a - b), cos(a - b))


@dataclass(frozen=True, slots=True)
class StockSeed:
    """Initial placement and native area key of one field game piece."""

    piece_id: str
    kind: str
    at_xyz: tuple[float, float, float]
    area: str
    alliance: str | None = None

    def __post_init__(self) -> None:
        if self.alliance is None:
            return
        norm = str(self.alliance).strip().upper()
        if norm in ("", "NONE"):
            object.__setattr__(self, "alliance", None)
        elif norm in ("BLUE", "RED"):
            object.__setattr__(self, "alliance", norm)
        else:
            raise ValueError(f"StockSeed.alliance must be 'BLUE', 'RED', or None, got {self.alliance!r}")


def snapshot_piece_dict(seed: StockSeed, at: list[float], **extra) -> dict:
    """Build a Referee ``PieceFacts`` dict, omitting ``alliance`` when unowned (``None``)."""
    out: dict = {"kind": seed.kind, "at": at}
    if seed.alliance is not None:
        out["alliance"] = seed.alliance
    if extra:
        out.update(extra)
    return out


@dataclass(frozen=True, slots=True)
class ScoringTargetSpec:
    """Season-neutral scoring target geometry and passage/support keys for one alliance."""

    alliance: str
    opening_key: str
    center_xyz: tuple[float, float, float]
    shoot_xy: tuple[float, float]
    sensor_key: str = ""
    ferry_xy: tuple[float, float] | None = None
    return_x_m: float = 0.0
    shoot_zone_min_x_m: float | None = None
    mode: str = "ranged"
    support_key: str = ""
    zone_key: str = ""
    piece_kinds: tuple[str, ...] = ()
    shoot_poses_xy: tuple[tuple[float, float], ...] = ()
    after_score: str = ""
    return_y_band_m: tuple[float, float] = (-1.1, 1.1)
    max_pieces: int | None = None
    priority: float = 1.0
    target_id: str = ""
    opening_normal: tuple[float, float, float] | None = None
    opening_radius_m: float = 0.0
    rim_outer_radius_m: float = 0.0
    rim_clearance_m: float = 0.0

    @property
    def resolved_id(self) -> str:
        return self.target_id or self.opening_key or self.support_key or f"{self.alliance.lower()}-target"

    @property
    def resolved_poses(self) -> tuple[tuple[float, float], ...]:
        return self.shoot_poses_xy if self.shoot_poses_xy else (self.shoot_xy,)

    @property
    def resolved_after_score(self) -> str:
        if self.after_score:
            return self.after_score
        return "rest" if self.mode == "place" else "return"


@dataclass(frozen=True, slots=True)
class RobotEntry:
    """One robot participating in a concept match scenario."""

    id: str
    alliance: str
    slot: int
    spec: ConceptRobotSpec
    policy: RolePolicy
    start_xy: tuple[float, float]
    start_yaw_rad: float
    driver: DriverProfile = PRESET_DRIVERS["elite"]
    preload_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ConceptMatchScenario:
    """Complete season-neutral scenario for kinematic or 3D MuJoCo concept match trials."""

    id: str
    title: str
    scope: str
    robots: tuple[RobotEntry, ...]
    stock: tuple[StockSeed, ...]
    piece_radius_m: float
    piece_mass_kg: float
    graph: CorridorGraph
    scoring_targets: Mapping[str, ScoringTargetSpec | Sequence[ScoringTargetSpec]]
    endgame_targets: Mapping[str, EndgameTargetSpec | Sequence[EndgameTargetSpec]] = field(default_factory=dict)
    static_obstacles: tuple[StaticObstacle, ...] = ()
    bounds_xy: tuple[float, float, float, float] = (-8.0, 8.0, -3.8, 3.8)
    match_level: str = "QUALIFICATION"
    physical_events: tuple[str, ...] = ()
    field_seed: int = 1
    accuracy_scale: float = 1.0
    force_illegal_extension: bool = False
    area_classifier: Callable[[tuple[float, float, float], str], str] | None = None
    surface_profile: Callable[[float, float], tuple[float, float]] | None = None
    passage_band_check: Callable[[tuple[float, float, float]], bool] | None = None
    piece_specs: Mapping[str, tuple[float, float]] = field(default_factory=dict)
    staffed_supplies: tuple[StaffedSupplySpec, ...] = ()
    clearance_margin_m: float = 0.02
    rate_limits: RateLimits | None = None
    use_field_obstacles: bool = True
    banking_targets: Mapping[str, object] = field(default_factory=dict)
    initial_placements: tuple[InitialPlacementSpec, ...] = ()

    def alliance_scoring_targets(self, alliance: str) -> tuple[ScoringTargetSpec, ...]:
        raw = self.scoring_targets.get(alliance.upper())
        if raw is None:
            return ()
        return (raw,) if isinstance(raw, ScoringTargetSpec) else tuple(raw)

    def alliance_endgame_targets(self, alliance: str) -> tuple[EndgameTargetSpec, ...]:
        raw = self.endgame_targets.get(alliance.upper())
        if raw is None:
            return ()
        return (raw,) if isinstance(raw, EndgameTargetSpec) else tuple(raw)

    def alliance_banking_targets(self, alliance: str) -> tuple:
        raw = self.banking_targets.get(alliance.upper())
        if raw is None:
            return ()
        return tuple(raw) if isinstance(raw, (list, tuple)) else (raw,)


_ELEV_FRACS_TOP = (0.85, 0.80, 0.90, 0.75, 0.95, 0.70, 1.00, 0.65, 0.60, 0.55, 0.50, 0.45, 0.40, 0.35, 0.30, 0.25, 0.20, 0.15, 0.10, 0.05, 0.00)
_ELEV_FRACS_LINE = tuple(k / 20.0 for k in range(21))


def solve_ballistic_lead(
    muzzle_xyz: Sequence[float], target_xyz: Sequence[float], output: object,
    chassis_vel_xy: Sequence[float] | None = None, *,
    opening_normal: tuple[float, float, float] | None = None,
    rim_outer_radius_m: float = 0.0, rim_clearance_m: float = 0.0,
) -> tuple[tuple[float, float, float], float] | None:
    """Solve 3D launch velocity ``(vx, vy, vz)`` (m/s) and flight time (s) with optional lead and rim clearance.

    Approximation: ``v_min_eff = min(output.launch_speed_min_mps, 1.8)`` models close-range roller RPM throttling
    into low vertical wall pockets (Limits: applies only to horizontal-normal pockets below 1.35 m within 1.25 m).
    """
    dx, dy, dz = float(target_xyz[0]) - float(muzzle_xyz[0]), float(target_xyz[1]) - float(muzzle_xyz[1]), float(target_xyz[2]) - float(muzzle_xyz[2])
    d = hypot(dx, dy)
    is_top = opening_normal is not None and opening_normal[2] < -0.5
    hn = hypot(float(opening_normal[0]), float(opening_normal[1])) if opening_normal is not None else 0.0
    is_low_slot = bool(opening_normal is not None and hn > 0.5 and abs(float(opening_normal[2])) < 0.12 and float(target_xyz[2]) < 1.35)
    if d < (0.08 if is_low_slot else 0.25) or (is_top and rim_outer_radius_m > 0.0 and d <= rim_outer_radius_m + 0.15):
        return None
    ux, uy = dx / d, dy / d
    if opening_normal is not None and hn > 0.5:
        cos_front = (ux * float(opening_normal[0]) + uy * float(opening_normal[1])) / hn
        if cos_front < (0.72 if is_low_slot else 0.38) or (is_low_slot and d > 1.25):
            return None
    vx_c = float(chassis_vel_xy[0]) if chassis_vel_xy is not None else 0.0
    vy_c = float(chassis_vel_xy[1]) if chassis_vel_xy is not None else 0.0
    mz, tz = float(muzzle_xyz[2]), float(target_xyz[2])
    fracs = _ELEV_FRACS_TOP if is_top else _ELEV_FRACS_LINE
    min_drop = 0.08 if is_top else (0.015 if is_low_slot else 0.035)
    is_underside = opening_normal is not None and -0.5 <= opening_normal[2] < -0.05
    v_min_eff = min(output.launch_speed_min_mps, 1.8) if is_low_slot else output.launch_speed_min_mps
    for frac in fracs:
        theta = output.elev_min_rad + frac * (output.elev_max_rad - output.elev_min_rad)
        denom = d * tan(theta) - dz
        if denom <= min_drop:
            continue
        c_th = cos(theta)
        v2 = GRAVITY * d * d / (2.0 * c_th * c_th * denom)
        if v2 <= 0.0:
            continue
        v = sqrt(v2)
        vh = v * c_th
        vwx, vwy, vwz = ux * vh, uy * vh, v * sin(theta)
        v_rel = sqrt((vwx - vx_c) ** 2 + (vwy - vy_c) ** 2 + vwz * vwz)
        if not (v_min_eff <= v_rel <= output.launch_speed_max_mps):
            continue
        fl_s = d / max(vh, 1e-6)
        if opening_normal is not None:
            vz_arr = vwz - GRAVITY * fl_s
            if vwx * opening_normal[0] + vwy * opening_normal[1] + vz_arr * opening_normal[2] <= 0.05:
                continue
            if is_top and rim_outer_radius_m > 0.0:
                t_lip = (d - rim_outer_radius_m) / max(vh, 1e-6)
                if vz_arr >= -0.15 or (mz + vwz * t_lip - 0.5 * GRAVITY * t_lip * t_lip < tz + rim_clearance_m):
                    continue
            elif is_underside:
                if vz_arr < -0.25:
                    continue
                if rim_outer_radius_m > 0.0 and d > rim_outer_radius_m + 0.08:
                    t_front = (d - rim_outer_radius_m) / max(vh, 1e-6)
                    if mz + vwz * t_front - 0.5 * GRAVITY * t_front * t_front > tz + 0.09:
                        continue
        return (vwx, vwy, vwz), fl_s
    return None


def sample_ballistic_arc(muzzle_xyz: Sequence[float], vel_xyz: Sequence[float], flight_s: float, n: int = 14) -> list[list[float]]:
    """Sample ``n + 1`` points along a ballistic parabola in metres."""
    mx, my, mz = float(muzzle_xyz[0]), float(muzzle_xyz[1]), float(muzzle_xyz[2])
    vx, vy, vz = float(vel_xyz[0]), float(vel_xyz[1]), float(vel_xyz[2])
    return [[round(mx + vx * (t := flight_s * k / max(n, 1)), 3), round(my + vy * t, 3), round(mz + vz * t - 0.5 * GRAVITY * t * t, 3)] for k in range(n + 1)]


def corridor_congestion(graph: CorridorGraph, other_agents: Sequence[AgentState], penalty_s: float = 1.35) -> dict[tuple[str, str], float]:
    """Return dynamic edge travel-time penalties for edges crowded by other robots."""
    penalties: dict[tuple[str, str], float] = {}
    if not other_agents:
        return penalties
    for edge in graph.edges:
        a, b = graph.points[edge.from_id], graph.points[edge.to_id]
        mx, my = 0.5 * (a.x_m + b.x_m), 0.5 * (a.y_m + b.y_m)
        span = max(0.75, 0.5 * hypot(b.x_m - a.x_m, b.y_m - a.y_m) + 0.45)
        count = sum(1 for ag in other_agents if hypot(ag.x_m - mx, ag.y_m - my) <= span)
        if count > 0:
            pen = count * penalty_s
            penalties[(edge.from_id, edge.to_id)] = pen
            if edge.bidirectional:
                penalties[(edge.to_id, edge.from_id)] = pen
    return penalties


def follow_corridor_waypoints(
    self_agent: AgentState,
    current_yaw: float,
    waypoints: Sequence[tuple[float, float]],
    desired_yaw: float | None,
    speed_limit: float,
    neighbors: Sequence[AgentState],
    now_s: float,
    stuck: StuckState,
    obstacles: Sequence[StaticObstacle] = (),
    bounds_xy: tuple[float, float, float, float] = (-8.0, 8.0, -3.8, 3.8),
) -> tuple[tuple[float, float], float, float, StuckState, bool]:
    """Steer toward the active waypoint with multi-agent traffic and anti-wedge escape."""
    if not waypoints:
        return (0.0, 0.0), (current_yaw if desired_yaw is None else desired_yaw), 0.0, stuck, False
    tx, ty = waypoints[0]
    dx, dy = tx - self_agent.x_m, ty - self_agent.y_m
    dist = hypot(dx, dy)
    if dist < 1e-4:
        return (0.0, 0.0), (current_yaw if desired_yaw is None else desired_yaw), 0.0, stuck, False
    speed = min(speed_limit, max(0.35, dist * 2.4))
    sv, next_stuck, escaped = steer_around_traffic(
        self_agent, (dx / dist, dy / dist), speed, neighbors, obstacles, bounds_xy, now_s, stuck
    )
    return sv, (atan2(dy, dx) if desired_yaw is None else desired_yaw), dist, next_stuck, escaped

