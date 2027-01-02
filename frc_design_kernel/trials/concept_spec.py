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

from ..source.concept_geometry_spec import GRAVITY, face_angle, face_normal, muzzle_reach_m
from .concept_spec_scenario import (
    ConceptMatchScenario, RobotEntry, ScoringTargetSpec, StockSeed,
    corridor_congestion, follow_corridor_waypoints, sample_ballistic_arc, solve_ballistic_lead,
)

def heading_error(a: float, b: float) -> float:
    """Wrapped signed angle difference ``a - b`` in ``(-pi, pi]``."""
    return atan2(sin(a - b), cos(a - b))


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
    """Normalize a piece id, term, or shorthand token into a lowercase hyphenated slug."""
    raw = str(name).strip().lower().removeprefix("piece.")
    return "-".join(raw.replace("_", " ").split())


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
    mount: str = "over-bumper"

    def __post_init__(self):
        face_normal(self.face)
        if self.mount not in ("over-bumper", "under-bumper"):
            raise ValueError(f"unsupported intake mount: {self.mount!r}")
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
    faces: tuple[str, ...] = ()

    def __post_init__(self):
        face_normal(self.face)
        if not self.faces:
            object.__setattr__(self, "faces", (self.face,))
        if len(self.faces) not in (1, 2) or len(set(self.faces)) != len(self.faces):
            raise ValueError(f"output.faces must contain 1 or 2 distinct faces, got {self.faces!r}")
        for f in self.faces:
            face_normal(f)
        if self.faces[0] != self.face:
            raise ValueError(f"output.face ({self.face!r}) must match output.faces[0] ({self.faces[0]!r})")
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
    expanded_height_m: float = 0.0
    expanded_reach_m: float = 0.0
    stowed_capacity: int = 0
    belly_packaging: str = "standard"
    bumper_containment: bool = False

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
        _check_nonneg(self.expanded_height_m, "expanded_height_m")
        _check_nonneg(self.expanded_reach_m, "expanded_reach_m")
        _check_pos(self.mass_kg, "mass_kg")
        _check_pos(self.top_speed_mps, "top_speed_mps")
        _check_pos(self.accel_mps2, "accel_mps2")
        if self.capacity < 1:
            raise ValueError("capacity must be at least 1")
        is_exp = (self.expanded_height_m > self.stowed_height_m + 1e-6) or (self.expanded_reach_m > 1e-6)
        if not is_exp and self.stowed_capacity <= 0:
            object.__setattr__(self, "stowed_capacity", self.capacity)

    @property
    def canonical_drive_type(self) -> str:
        return "differential" if self.drive_type == "tank" else self.drive_type

    @property
    def is_holonomic(self) -> bool:
        return self.canonical_drive_type in ("swerve", "mecanum", "other")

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

    def effective_upright_height_m(self, held_count: int = 0, active_height_m: float | None = None) -> float:
        """Current robot upright height accounting for expandable storage and active lift/blocker."""
        base = (
            self.stowed_height_m
            if held_count <= self.stowed_capacity
            else max(self.stowed_height_m, self.expanded_height_m)
        )
        if active_height_m is not None:
            base = max(base, min(self.max_height_m, float(active_height_m)))
        return base

    def to_envelope(
        self,
        held_count: int = 0,
        active_height_m: float | None = None,
        *,
        max_grade_deg: float = 20.0,
    ) -> BotEnvelope:
        return BotEnvelope(
            width_m=max(self.bumper_x_m, self.bumper_y_m),
            upright_height_m=self.effective_upright_height_m(held_count, active_height_m),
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



def _output_port_from_si(out: dict, deg2rad: float) -> OutputPortSpec:
    faces = tuple(out.get("faces") or (out["face"],))
    if out["kind"] == "ranged":
        r = out["ranged"]
        turret = r.get("turret")
        fwm = r.get("firesWhileMoving")
        return OutputPortSpec(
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
            faces=faces,
        )
    p = out["place"]
    return OutputPortSpec(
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
        faces=faces,
    )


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
            mount=str(inp.get("mount", "under-bumper" if inp["extension"].value <= 1e-9 else "over-bumper")),
        )
        for inp in si["inputs"]
    )
    outputs = [_output_port_from_si(out, deg2rad) for out in si["outputs"]]
    endgame = endgame_port_from_si(si.get("endgame"))
    cap_by_piece = tuple(
        (normalize_piece_token(k), max(0, int(round(q.value))))
        for k, q in si["storage"]["capacity"].items()
    )
    cap_total = max(1, int(round(sum(q.value for q in si["storage"]["capacity"].values()))))
    mass_kg = si["mass"].value if si["mass"] is not None else 45.0
    gc_m = body["groundClearance"].value if "groundClearance" in body else 0.0508
    exp_h_q = si["storage"].get("expandedHeight")
    exp_r_q = si["storage"].get("expandedReach")
    exp_h_m = float(exp_h_q.value) if exp_h_q is not None else 0.0
    exp_r_m = float(exp_r_q.value) if exp_r_q is not None else 0.0
    is_exp = (exp_h_m > body["stowedHeight"].value + 1e-6) or (exp_r_m > 1e-6)
    if is_exp:
        from ..source.concept_geometry_spec import concept_to_hopper_spec
        from ..source.concept_hopper import hopper_slots
        stowed_cap = min(cap_total, len(hopper_slots(concept_to_hopper_spec(concept), expanded=False)))
    else:
        stowed_cap = cap_total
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
        expanded_height_m=exp_h_m,
        expanded_reach_m=exp_r_m,
        stowed_capacity=stowed_cap,
        belly_packaging=str(body.get("bellyPackaging", "standard")),
        bumper_containment=bool(si["storage"].get("bumperContainment", False)),
    )
