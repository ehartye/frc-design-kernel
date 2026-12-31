"""Pure-stdlib SI concept geometry helpers shared between source/ and trials/.

No CAD kernel, NumPy, MuJoCo, measure, or trials imports.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import pi

GRAVITY = 9.81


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


def muzzle_reach_m(spec) -> float:
    """Centralized horizontal release-muzzle offset from robot center (shared by planner, hopper, and MuJoCo)."""
    return 0.34 * max(spec.frame_x_m, spec.frame_y_m)


@dataclass(frozen=True)
class HopperInputSpec:
    """Minimal intake envelope needed for self-clearance checks."""

    id: str
    face: str
    width_m: float
    extension_m: float
    mount: str = "over-bumper"


@dataclass(frozen=True)
class HopperOutputSpec:
    """Minimal output launcher geometry needed for hopper stepping and clearance."""

    id: str
    face: str
    kind: str
    release_height_m: float
    launch_speed_min_mps: float
    elev_min_rad: float
    elev_max_rad: float
    aim_tol_rad: float = 0.0
    has_turret: bool = False
    turret_min_rad: float = 0.0
    turret_max_rad: float = 0.0
    faces: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.faces:
            object.__setattr__(self, "faces", (self.face,))


@dataclass(frozen=True)
class HopperEndgameSpec:
    """Minimal endgame toggle needed to size a stowed climber mast."""

    enabled: bool = False
    reach_height_m: float = 0.0


@dataclass(frozen=True)
class HopperRobotSpec:
    """Lightweight SI geometry view of a concept@1 robot (no trials dependencies)."""

    frame_x_m: float
    frame_y_m: float
    bumper_m: float
    stowed_height_m: float
    ground_clearance_m: float
    capacity: int
    inputs: tuple[HopperInputSpec, ...]
    outputs: tuple[HopperOutputSpec, ...]
    endgame: HopperEndgameSpec
    expanded_height_m: float | None = None
    expanded_reach_m: float = 0.0
    max_height_m: float | None = None
    max_reach_m: float | None = None
    belly_packaging: str = "standard"
    bumper_containment: bool = False
    frame_profile: dict | None = None

    @property
    def output(self) -> HopperOutputSpec:
        return self.outputs[0]

    @property
    def effective_hopper_top_m(self) -> float:
        if self.expanded_height_m is None:
            return float(self.stowed_height_m)
        return max(float(self.stowed_height_m), float(self.expanded_height_m))

    @property
    def is_expandable(self) -> bool:
        return (
            (self.expanded_height_m is not None and float(self.expanded_height_m) > float(self.stowed_height_m) + 1e-6)
            or float(self.expanded_reach_m) > 1e-6
        )


def concept_to_hopper_spec(concept) -> HopperRobotSpec:
    """Convert a validated Concept into a pure-stdlib HopperRobotSpec."""
    si = concept.si
    body = si["body"]
    storage = si["storage"]
    deg2rad = pi / 180.0
    inputs = tuple(
        HopperInputSpec(
            id=inp["id"],
            face=inp["face"],
            width_m=float(inp["width"].value),
            extension_m=float(inp["extension"].value),
            mount=str(inp.get("mount", "under-bumper" if float(inp["extension"].value) <= 1e-9 else "over-bumper")),
        )
        for inp in si["inputs"]
    )
    outputs: list[HopperOutputSpec] = []
    for out in si["outputs"]:
        if out["kind"] == "ranged":
            r = out["ranged"]
            turret = r.get("turret")
            outputs.append(HopperOutputSpec(
                id=out["id"],
                face=out["face"],
                kind="ranged",
                release_height_m=float(r["releaseHeight"].value),
                launch_speed_min_mps=float(r["launchSpeed"].low),
                elev_min_rad=float(r["elevation"].low) * deg2rad,
                elev_max_rad=float(r["elevation"].high) * deg2rad,
                aim_tol_rad=float(r["aimTolerance"].value) * deg2rad,
                has_turret=turret is not None,
                turret_min_rad=float(turret.low) * deg2rad if turret else 0.0,
                turret_max_rad=float(turret.high) * deg2rad if turret else 0.0,
                faces=tuple(out.get("faces") or (out["face"],)),
            ))
        else:
            p = out["place"]
            outputs.append(HopperOutputSpec(
                id=out["id"],
                face=out["face"],
                kind="place",
                release_height_m=float(p["releaseHeight"].low),
                launch_speed_min_mps=0.0,
                elev_min_rad=0.0,
                elev_max_rad=0.0,
                faces=tuple(out.get("faces") or (out["face"],)),
            ))
    eg_raw = si.get("endgame")
    if isinstance(eg_raw, dict) and eg_raw:
        rh = eg_raw.get("reachHeight")
        endgame = HopperEndgameSpec(enabled=True, reach_height_m=float(rh.value) if rh is not None else 0.0)
    else:
        endgame = HopperEndgameSpec(enabled=False, reach_height_m=0.0)
    cap_total = max(1, int(round(sum(q.value for q in storage["capacity"].values()))))
    gc_m = float(body["groundClearance"].value) if "groundClearance" in body else 0.0508
    exp_h_q = storage.get("expandedHeight")
    exp_r_q = storage.get("expandedReach")
    return HopperRobotSpec(
        frame_x_m=float(body["frameLength"].value),
        frame_y_m=float(body["frameWidth"].value),
        bumper_m=float(body["bumper"].value),
        stowed_height_m=float(body["stowedHeight"].value),
        ground_clearance_m=gc_m,
        capacity=cap_total,
        inputs=inputs,
        outputs=tuple(outputs),
        endgame=endgame,
        expanded_height_m=float(exp_h_q.value) if exp_h_q is not None else None,
        expanded_reach_m=float(exp_r_q.value) if exp_r_q is not None else 0.0,
        max_height_m=float(body["maxHeight"].value),
        max_reach_m=float(body["maxReach"].value),
        belly_packaging=str(body.get("bellyPackaging", "standard")),
        bumper_containment=bool(storage.get("bumperContainment", False)),
        frame_profile=dict(body["frameProfile"]) if "frameProfile" in body else None,
    )
