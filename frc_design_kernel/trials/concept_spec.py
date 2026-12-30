"""Season-neutral SI-unit concept robot specs, scenario types, ballistics and time budgets.

Pure standard library plus ``corridor_nav``, ``role_ai`` and ``traffic`` (no NumPy or MuJoCo).
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from math import atan2, cos, hypot, isfinite, pi, sin, sqrt, tan

from .concept_endgame import EndgamePortSpec, EndgameTargetSpec, endgame_port_from_si
from .concept_metrics import TIME_BUCKETS, RateLimits, StaffedSupplySpec, TimeBuckets, summarize_match_outcome
from .corridor_nav import BotEnvelope, CorridorGraph
from .driver_profile import PRESET_DRIVERS, DriverProfile
from .role_types import RolePolicy
from .traffic import AgentState, StaticObstacle, StuckState, steer_around_traffic

GRAVITY = 9.81


def heading_error(a: float, b: float) -> float:
    """Wrapped signed angle difference ``a - b`` in ``(-pi, pi]``."""
    return atan2(sin(a - b), cos(a - b))


def face_angle(face: str) -> float:
    """Body-frame yaw angle (rad) of a cardinal robot face."""
    angles = {"front": 0.0, "back": pi, "left": pi / 2.0, "right": -pi / 2.0}
    if face not in angles:
        raise ValueError(f"unsupported robot face: {face!r}")
    return angles[face]


def face_normal(face: str) -> tuple[float, float]:
    """Unit planar outward normal ``(nx, ny)`` of a cardinal robot face."""
    normals = {"front": (1.0, 0.0), "back": (-1.0, 0.0), "left": (0.0, 1.0), "right": (0.0, -1.0)}
    if face not in normals:
        raise ValueError(f"unsupported robot face: {face!r}")
    return normals[face]


def muzzle_reach_m(spec: "ConceptRobotSpec") -> float:
    """Centralized horizontal release-muzzle offset from robot center (shared by planner, hopper, and MuJoCo)."""
    return 0.34 * max(spec.frame_x_m, spec.frame_y_m)


def _check_pos(value: float, name: str) -> float:
    if not isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be finite and positive")
    return float(value)


def _check_nonneg(value: float, name: str) -> float:
    if not isfinite(value) or value < 0.0:
        raise ValueError(f"{name} must be finite and nonnegative")
    return float(value)


@lru_cache(maxsize=256)
def normalize_piece_token(name: str) -> str:
    """Normalize a piece kind or shorthand token (e.g. ``'piece.item'`` -> ``'item'``)."""
    return str(name).strip().lower().removeprefix("piece.")


@lru_cache(maxsize=512)
def _tuple_piece_matches(port_pieces: tuple[str, ...], piece_kind: str) -> bool:
    tok = normalize_piece_token(piece_kind)
    return any(normalize_piece_token(p) == tok for p in port_pieces)


@lru_cache(maxsize=256)
def _normalized_cap_map(cap_pairs: tuple[tuple[str, int], ...]) -> dict[str, int]:
    return {normalize_piece_token(k): c for k, c in cap_pairs}


def piece_matches(port_pieces: Sequence[str], piece_kind: str) -> bool:
    """Return True when ``port_pieces`` is empty (unrestricted) or matches ``piece_kind``."""
    if not port_pieces:
        return True
    pts = port_pieces if isinstance(port_pieces, tuple) else tuple(port_pieces)
    return _tuple_piece_matches(pts, piece_kind)


@dataclass(frozen=True, slots=True)
class IntakePortSpec:
    """One robot intake port in SI units."""

    id: str
    face: str
    width_m: float
    extension_m: float
    heading_tol_rad: float
    seconds_per_piece: float
    requires_stop: bool = False
    acquire_min_m: float = 0.0
    acquire_max_m: float = 0.25
    pieces: tuple[str, ...] = ()

    def __post_init__(self):
        face_normal(self.face)
        _check_pos(self.width_m, "intake.width_m")
        _check_nonneg(self.extension_m, "intake.extension_m")
        _check_pos(self.seconds_per_piece, "intake.seconds_per_piece")


@dataclass(frozen=True, slots=True)
class OutputPortSpec:
    """One robot scoring or passing output port in SI units."""

    id: str
    face: str
    kind: str
    seconds_per_piece: float
    requires_stop: bool = True
    success_fraction: float = 0.92
    release_height_m: float = 0.50
    launch_speed_min_mps: float = 5.5
    launch_speed_max_mps: float = 9.0
    elev_min_rad: float = 0.80
    elev_max_rad: float = 1.20
    elev_slew_rad_s: float = 1.57
    aim_tol_rad: float = 0.10
    has_turret: bool = False
    turret_min_rad: float = 0.0
    turret_max_rad: float = 0.0
    turret_slew_rad_s: float = 6.283185
    fires_while_moving: bool = False
    moving_max_speed_mps: float = 0.0
    moving_success_fraction: float = 0.70
    stand_off_min_m: float = 0.05
    stand_off_max_m: float = 0.25
    place_heading_tol_rad: float = 0.20
    place_height_min_m: float = 0.20
    place_height_max_m: float = 1.00
    pieces: tuple[str, ...] = ()
    lift_rate_mps: float | None = None

    def __post_init__(self):
        face_normal(self.face)
        if self.kind not in ("ranged", "place"):
            raise ValueError(f"unsupported output kind: {self.kind!r}")
        _check_pos(self.seconds_per_piece, "output.seconds_per_piece")


@dataclass(frozen=True, slots=True)
class ConceptRobotSpec:
    """SI-unit concept robot body, drivetrain mobility, storage and ports."""

    id: str
    name: str
    frame_x_m: float
    frame_y_m: float
    bumper_m: float
    stowed_height_m: float
    max_height_m: float
    max_reach_m: float
    mass_kg: float
    top_speed_mps: float
    accel_mps2: float
    rot_rad_s: float
    capacity: int
    transfer_s: float
    inputs: tuple[IntakePortSpec, ...]
    outputs: tuple[OutputPortSpec, ...]
    endgame: EndgamePortSpec = EndgamePortSpec()
    intake_while_scoring: bool = False
    ground_clearance_m: float = 0.0508
    capacity_by_piece: tuple[tuple[str, int], ...] = ()
    drive_type: str = "swerve"
    strafe_speed_mps: float | None = None

    def __post_init__(self):
        if not self.inputs:
            raise ValueError("ConceptRobotSpec requires at least one input port")
        if not self.outputs:
            raise ValueError("ConceptRobotSpec requires at least one output port")
        if self.drive_type not in ("swerve", "differential", "tank", "mecanum", "other"):
            raise ValueError(f"unsupported drive_type: {self.drive_type!r}")
        if self.strafe_speed_mps is not None:
            _check_pos(self.strafe_speed_mps, "strafe_speed_mps")
        _check_pos(self.frame_x_m, "frame_x_m")
        _check_pos(self.frame_y_m, "frame_y_m")
        _check_nonneg(self.bumper_m, "bumper_m")
        _check_pos(self.stowed_height_m, "stowed_height_m")
        _check_pos(self.mass_kg, "mass_kg")
        _check_pos(self.top_speed_mps, "top_speed_mps")
        _check_pos(self.accel_mps2, "accel_mps2")
        if self.capacity < 1:
            raise ValueError("capacity must be at least 1")

    @property
    def canonical_drive_type(self) -> str:
        return "differential" if self.drive_type == "tank" else self.drive_type

    @property
    def effective_strafe_speed_mps(self) -> float:
        dt = self.canonical_drive_type
        if dt == "differential":
            return 0.0
        if dt == "mecanum":
            return self.strafe_speed_mps if self.strafe_speed_mps is not None else 0.80 * self.top_speed_mps
        return self.top_speed_mps

    @property
    def intake(self) -> IntakePortSpec:
        return self.inputs[0]

    @property
    def output(self) -> OutputPortSpec:
        return self.outputs[0]

    @property
    def bumper_x_m(self) -> float:
        return self.frame_x_m + 2.0 * self.bumper_m

    @property
    def bumper_y_m(self) -> float:
        return self.frame_y_m + 2.0 * self.bumper_m

    def to_envelope(self, max_grade_deg: float = 20.0) -> BotEnvelope:
        return BotEnvelope(
            width_m=max(self.bumper_x_m, self.bumper_y_m),
            upright_height_m=self.stowed_height_m,
            clearance_m=self.ground_clearance_m,
            max_grade_deg=max_grade_deg,
            speed_mps=self.top_speed_mps,
        )

    def matching_input(self, piece_kind: str, z_m: float | None = None, z_tol_m: float = 0.06) -> IntakePortSpec | None:
        """Return the first input port accepting ``piece_kind`` (and ``z_m`` when given)."""
        for inp in self.inputs:
            if not piece_matches(inp.pieces, piece_kind):
                continue
            if z_m is not None:
                lo = max(0.0, inp.acquire_min_m - z_tol_m)
                hi = inp.acquire_max_m + z_tol_m
                if not (lo <= z_m <= hi):
                    continue
            return inp
        return None

    def can_hold_piece(self, piece_kind: str, held_kinds: Sequence[str]) -> bool:
        """Return True when total capacity, input ports, and per-kind capacity allow another ``piece_kind``."""
        if len(held_kinds) >= self.capacity:
            return False
        if self.matching_input(piece_kind, None) is None:
            return False
        if self.capacity_by_piece:
            cap_map = _normalized_cap_map(self.capacity_by_piece)
            tok = normalize_piece_token(piece_kind)
            if tok not in cap_map:
                return False
            if sum(1 for hk in held_kinds if normalize_piece_token(hk) == tok) >= cap_map[tok]:
                return False
        return True

    def can_output_piece(self, piece_kind: str) -> bool:
        """Return True when at least one output port can score or release ``piece_kind``."""
        return any(piece_matches(out.pieces, piece_kind) for out in self.outputs)


@dataclass(frozen=True, slots=True)
class StockSeed:
    """Initial placement and native area key of one field game piece."""

    piece_id: str
    kind: str
    at_xyz: tuple[float, float, float]
    area: str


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
    muzzle_xyz: Sequence[float], target_xyz: Sequence[float], output: OutputPortSpec,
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


def concept_to_robot_spec(concept) -> ConceptRobotSpec:
    """Convert a validated frc-design-kernel/concept@1 Concept into a SI ConceptRobotSpec."""
    si = concept.si
    body = si["body"]
    drive = si["drive"]
    deg2rad = pi / 180.0
    inputs = tuple(
        IntakePortSpec(
            id=inp["id"],
            face=inp["face"],
            width_m=inp["width"].value,
            extension_m=inp["extension"].value,
            heading_tol_rad=inp["headingTolerance"].value * deg2rad,
            seconds_per_piece=inp["secondsPerPiece"].value,
            requires_stop=inp["requiresStop"],
            acquire_min_m=inp["acquireHeight"].low,
            acquire_max_m=inp["acquireHeight"].high,
            pieces=tuple(inp.get("pieces") or ()),
        )
        for inp in si["inputs"]
    )
    outputs = []
    for out in si["outputs"]:
        if out["kind"] == "ranged":
            r = out["ranged"]
            turret = r.get("turret")
            fwm = r.get("firesWhileMoving")
            outputs.append(OutputPortSpec(
                id=out["id"],
                face=out["face"],
                kind="ranged",
                seconds_per_piece=out["secondsPerPiece"].value,
                requires_stop=out["requiresStop"],
                success_fraction=out["successFraction"].value,
                release_height_m=r["releaseHeight"].value,
                launch_speed_min_mps=r["launchSpeed"].low,
                launch_speed_max_mps=r["launchSpeed"].high,
                elev_min_rad=r["elevation"].low * deg2rad,
                elev_max_rad=r["elevation"].high * deg2rad,
                elev_slew_rad_s=(r["elevationSlew"].value if "elevationSlew" in r else 90.0) * deg2rad,
                aim_tol_rad=r["aimTolerance"].value * deg2rad,
                has_turret=turret is not None,
                turret_min_rad=turret.low * deg2rad if turret else 0.0,
                turret_max_rad=turret.high * deg2rad if turret else 0.0,
                turret_slew_rad_s=(r["turretSlew"].value if "turretSlew" in r else 360.0) * deg2rad,
                fires_while_moving=fwm is not None,
                moving_max_speed_mps=fwm["maxRobotSpeed"].value if fwm else 0.0,
                moving_success_fraction=fwm["successFraction"].value if fwm else 0.0,
                pieces=tuple(out.get("pieces") or ()),
            ))
        else:
            p = out["place"]
            outputs.append(OutputPortSpec(
                id=out["id"],
                face=out["face"],
                kind="place",
                seconds_per_piece=out["secondsPerPiece"].value,
                requires_stop=out["requiresStop"],
                success_fraction=out["successFraction"].value,
                stand_off_min_m=p["standOff"].low,
                stand_off_max_m=p["standOff"].high,
                place_heading_tol_rad=p["headingTolerance"].value * deg2rad,
                place_height_min_m=p["releaseHeight"].low,
                place_height_max_m=p["releaseHeight"].high,
                pieces=tuple(out.get("pieces") or ()),
                lift_rate_mps=p["liftRate"].value if "liftRate" in p else None,
            ))
    endgame = endgame_port_from_si(si.get("endgame"))
    cap_by_piece = tuple(
        (normalize_piece_token(k), max(0, int(round(q.value))))
        for k, q in si["storage"]["capacity"].items()
    )
    cap_total = max(1, int(round(sum(q.value for q in si["storage"]["capacity"].values()))))
    mass_kg = si["mass"].value if si["mass"] is not None else 45.0
    gc_m = body["groundClearance"].value if "groundClearance" in body else 0.0508
    return ConceptRobotSpec(
        id=concept.id,
        name=concept.name,
        frame_x_m=body["frameLength"].value,
        frame_y_m=body["frameWidth"].value,
        bumper_m=body["bumper"].value,
        stowed_height_m=body["stowedHeight"].value,
        max_height_m=body["maxHeight"].value,
        max_reach_m=body["maxReach"].value,
        mass_kg=mass_kg,
        top_speed_mps=drive["topSpeed"].value,
        accel_mps2=drive["accel"].value,
        rot_rad_s=drive["rotation"].value * deg2rad,
        capacity=cap_total,
        transfer_s=si["storage"]["transferTime"].value,
        inputs=inputs,
        outputs=tuple(outputs),
        endgame=endgame,
        intake_while_scoring=si["concurrency"]["intakeWhileScoring"],
        ground_clearance_m=gc_m,
        capacity_by_piece=cap_by_piece,
        drive_type=drive.get("type", "swerve"),
        strafe_speed_mps=drive["strafeSpeed"].value if "strafeSpeed" in drive else None,
    )
