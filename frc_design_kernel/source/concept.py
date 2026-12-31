"""Read and validate a frc-design-kernel/concept@1 robot concept into exact SI units.

Every dimensioned quantity in a concept file carries its own authored "unit" (Pattern 1, matching
game_model/quantities.py). On load, each quantity is validated against its physical kind and converted
immediately to SI (m, kg, m/s, m/s2, deg, deg/s, s, pieces, 1) while preserving the authored value
and unit for human-facing reports. Pure standard library — no CAD kernel or NumPy.
"""
from dataclasses import dataclass
import hashlib
import json
from math import isfinite
from pathlib import Path

from ..errors import DesignError
from . import schema

UNIT_FACTORS = {
    "length": {"m": 1.0, "mm": 0.001, "in": 0.0254, "ft": 0.3048},
    "mass": {"kg": 1.0, "lb": 0.45359237},
    "speed": {"m/s": 1.0, "ft/s": 0.3048, "in/s": 0.0254},
    "accel": {"m/s2": 1.0, "in/s2": 0.0254, "ft/s2": 0.3048},
    "angle": {"deg": 1.0},
    "angular_speed": {"deg/s": 1.0},
    "time": {"s": 1.0},
    "count": {"pieces": 1.0},
    "fraction": {"1": 1.0},
}
SI_UNIT = {
    "length": "m",
    "mass": "kg",
    "speed": "m/s",
    "accel": "m/s2",
    "angle": "deg",
    "angular_speed": "deg/s",
    "time": "s",
    "count": "pieces",
    "fraction": "1",
}


@dataclass(frozen=True)
class ConceptQuantity:
    """One validated concept quantity normalized to SI, with authored units preserved."""

    kind: str
    si_unit: str
    value: float
    low: float
    high: float
    authored_unit: str
    authored_value: float | None
    authored_min: float | None
    authored_max: float | None
    label: str
    basis: str
    note: str | None = None

    def to_dict(self) -> dict:
        out = {
            "kind": self.kind,
            "siUnit": self.si_unit,
            "value": self.value,
            "min": self.low,
            "max": self.high,
            "authoredUnit": self.authored_unit,
            "label": self.label,
            "basis": self.basis,
        }
        if self.authored_value is not None:
            out["authoredValue"] = self.authored_value
        if self.authored_min is not None:
            out["authoredMin"] = self.authored_min
        if self.authored_max is not None:
            out["authoredMax"] = self.authored_max
        if self.note is not None:
            out["note"] = self.note
        return out


@dataclass(frozen=True)
class Concept:
    """A validated frc-design-kernel/concept@1 document with raw authored data and SI-normalized tree."""

    path: Path | None
    raw: dict
    si: dict
    sha256: str

    @property
    def id(self) -> str:
        return self.raw["id"]

    @property
    def name(self) -> str:
        return self.raw["name"]


def _check_finite(value, where):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise DesignError(where, f"{value!r} is not a finite number", "Use a finite number")
    return float(value)


def normalize_quantity(entry: dict, kind: str, where: str, *, positive: bool = False,
                       nonneg: bool = False, unit_interval: bool = False,
                       integer: bool = False) -> ConceptQuantity:
    """Validate one authored quantity object and convert it to SI."""
    factors = UNIT_FACTORS[kind]
    unit = entry["unit"]
    if unit not in factors:
        allowed = ", ".join(factors)
        raise DesignError(f"{where}.unit", f'"{unit}" is not a {kind} unit', f"Use one of: {allowed}")
    has_val = "value" in entry
    has_min = "min" in entry
    has_max = "max" in entry
    if has_min != has_max:
        raise DesignError(where, "must specify both min and max when giving a range", 'Give both "min" and "max"')
    if not has_val and not (has_min and has_max):
        raise DesignError(where, 'needs either "value" or both "min" and "max"', 'Add "value", or "min" and "max"')
    factor = factors[unit]
    a_val = _check_finite(entry["value"], f"{where}.value") if has_val else None
    a_min = _check_finite(entry["min"], f"{where}.min") if has_min else None
    a_max = _check_finite(entry["max"], f"{where}.max") if has_max else None
    if a_min is not None and a_max is not None and a_min > a_max:
        raise DesignError(where, f"min ({a_min}) must not exceed max ({a_max})", "Swap or widen min and max")
    if a_val is not None and a_min is not None and not (a_min <= a_val <= a_max):
        raise DesignError(where, f"value ({a_val}) must lie within [{a_min}, {a_max}]", "Adjust value or bounds")
    si_low = (a_min if a_min is not None else a_val) * factor
    si_high = (a_max if a_max is not None else a_val) * factor
    si_val = (a_val * factor) if a_val is not None else 0.5 * (si_low + si_high)
    for tag, num in (("value", si_val), ("min", si_low), ("max", si_high)):
        if positive and num <= 0.0:
            raise DesignError(f"{where}.{tag}", "must be positive", "Give a number greater than 0")
        if nonneg and num < 0.0:
            raise DesignError(f"{where}.{tag}", "must not be negative", "Give a number >= 0")
        if unit_interval and not (0.0 <= num <= 1.0):
            raise DesignError(f"{where}.{tag}", "must lie between 0 and 1", "Give a fraction in [0, 1]")
        if integer and num != int(num):
            raise DesignError(f"{where}.{tag}", "must be a whole number", "Give an integer count")
    return ConceptQuantity(
        kind=kind, si_unit=SI_UNIT[kind], value=si_val, low=si_low, high=si_high,
        authored_unit=unit, authored_value=a_val, authored_min=a_min, authored_max=a_max,
        label=entry["label"], basis=entry["basis"], note=entry.get("note"),
    )


def _normalize_body(raw_body: dict) -> dict:
    body = {
        "frameLength": normalize_quantity(raw_body["frameLength"], "length", "body.frameLength", positive=True),
        "frameWidth": normalize_quantity(raw_body["frameWidth"], "length", "body.frameWidth", positive=True),
        "bumper": normalize_quantity(raw_body["bumper"], "length", "body.bumper", nonneg=True),
        "stowedHeight": normalize_quantity(raw_body["stowedHeight"], "length", "body.stowedHeight", positive=True),
        "maxHeight": normalize_quantity(raw_body["maxHeight"], "length", "body.maxHeight", positive=True),
        "maxReach": normalize_quantity(raw_body["maxReach"], "length", "body.maxReach", nonneg=True),
    }
    if body["maxHeight"].value < body["stowedHeight"].value:
        raise DesignError("body.maxHeight", "must be at least body.stowedHeight", "Raise maxHeight or lower stowedHeight")
    if "groundClearance" in raw_body:
        body["groundClearance"] = normalize_quantity(raw_body["groundClearance"], "length", "body.groundClearance", nonneg=True)
    if "frameProfile" in raw_body:
        profile = raw_body["frameProfile"]
        if profile["kind"] == "rear-chamfer":
            fracs = profile.get("shortSideFractions", [0.1, 0.1])
            for i, frac in enumerate(fracs):
                if not (0.0 < frac < 0.5):
                    raise DesignError(f"body.frameProfile.shortSideFractions[{i}]", "must lie strictly between 0 and 0.5", "Use a fraction like 0.1")
        body["frameProfile"] = dict(profile)
    body["bellyPackaging"] = raw_body.get("bellyPackaging", "standard")
    return body


def _normalize_input(raw_inp: dict, idx: int, bumper_m: float = 0.0) -> dict:
    where = f"inputs[{idx}]"
    ext_q = normalize_quantity(raw_inp["extension"], "length", f"{where}.extension", nonneg=True)
    mount = raw_inp.get("mount")
    if mount is None:
        mount = "under-bumper" if ext_q.value <= 1e-9 else "over-bumper"
    if mount == "under-bumper" and (ext_q.value > bumper_m + 1e-6 or ext_q.high > bumper_m + 1e-6):
        raise DesignError(
            f"{where}.mount",
            f'"under-bumper" intake extension ({ext_q.high:.4f} m) exceeds body.bumper ({bumper_m:.4f} m)',
            'Reduce extension to <= body.bumper or set mount to "over-bumper"',
        )
    return {
        "id": raw_inp["id"],
        "face": raw_inp["face"],
        "mount": mount,
        "width": normalize_quantity(raw_inp["width"], "length", f"{where}.width", positive=True),
        "extension": ext_q,
        "pieces": list(raw_inp["pieces"]),
        "headingTolerance": normalize_quantity(raw_inp["headingTolerance"], "angle", f"{where}.headingTolerance", nonneg=True),
        "acquireHeight": normalize_quantity(raw_inp["acquireHeight"], "length", f"{where}.acquireHeight", nonneg=True),
        "secondsPerPiece": normalize_quantity(raw_inp["secondsPerPiece"], "time", f"{where}.secondsPerPiece", positive=True),
        "requiresStop": bool(raw_inp["requiresStop"]),
    }


def _normalize_output(raw_out: dict, idx: int) -> dict:
    where = f"outputs[{idx}]"
    kind = raw_out["kind"]
    raw_faces = raw_out.get("faces")
    raw_face = raw_out.get("face")
    if raw_faces is not None:
        faces = list(raw_faces)
        if len(set(faces)) != len(faces):
            raise DesignError(f"{where}.faces", "must list distinct robot faces", 'Remove duplicate entries from "faces"')
        if raw_face is not None and raw_face != faces[0]:
            raise DesignError(f"{where}.face", f'"{raw_face}" must match faces[0] ("{faces[0]}")', 'Set "face" equal to faces[0] or omit "face"')
        face = faces[0]
    elif raw_face is not None:
        face = raw_face
        faces = [raw_face]
    else:
        raise DesignError(where, 'must specify "face" or "faces"', 'Add "face" or "faces": ["front", "back"]')
    out = {
        "id": raw_out["id"],
        "face": face,
        "faces": faces,
        "kind": kind,
        "pieces": list(raw_out["pieces"]),
        "secondsPerPiece": normalize_quantity(raw_out["secondsPerPiece"], "time", f"{where}.secondsPerPiece", positive=True),
        "requiresStop": bool(raw_out["requiresStop"]),
        "successFraction": normalize_quantity(raw_out["successFraction"], "fraction", f"{where}.successFraction", unit_interval=True),
    }
    if kind == "ranged":
        if "ranged" not in raw_out:
            raise DesignError(where, 'kind is "ranged" but "ranged" block is missing', 'Add "ranged": { ... }')
        r = raw_out["ranged"]
        ranged = {
            "releaseHeight": normalize_quantity(r["releaseHeight"], "length", f"{where}.ranged.releaseHeight", nonneg=True),
            "launchSpeed": normalize_quantity(r["launchSpeed"], "speed", f"{where}.ranged.launchSpeed", positive=True),
            "elevation": normalize_quantity(r["elevation"], "angle", f"{where}.ranged.elevation"),
            "aimTolerance": normalize_quantity(r["aimTolerance"], "angle", f"{where}.ranged.aimTolerance", nonneg=True),
        }
        if "elevationSlew" in r:
            ranged["elevationSlew"] = normalize_quantity(r["elevationSlew"], "angular_speed", f"{where}.ranged.elevationSlew", positive=True)
        if "turret" in r:
            ranged["turret"] = normalize_quantity(r["turret"], "angle", f"{where}.ranged.turret")
            if "turretSlew" not in r:
                raise DesignError(f"{where}.ranged", 'has "turret" without "turretSlew"', 'Add "turretSlew" in deg/s')
            ranged["turretSlew"] = normalize_quantity(r["turretSlew"], "angular_speed", f"{where}.ranged.turretSlew", positive=True)
        if "firesWhileMoving" in r:
            fwm = r["firesWhileMoving"]
            ranged["firesWhileMoving"] = {
                "maxRobotSpeed": normalize_quantity(fwm["maxRobotSpeed"], "speed", f"{where}.ranged.firesWhileMoving.maxRobotSpeed", nonneg=True),
                "successFraction": normalize_quantity(fwm["successFraction"], "fraction", f"{where}.ranged.firesWhileMoving.successFraction", unit_interval=True),
            }
        out["ranged"] = ranged
    else:
        if "place" not in raw_out:
            raise DesignError(where, 'kind is "place" but "place" block is missing', 'Add "place": { ... }')
        p = raw_out["place"]
        place_si = {
            "standOff": normalize_quantity(p["standOff"], "length", f"{where}.place.standOff", nonneg=True),
            "headingTolerance": normalize_quantity(p["headingTolerance"], "angle", f"{where}.place.headingTolerance", nonneg=True),
            "releaseHeight": normalize_quantity(p["releaseHeight"], "length", f"{where}.place.releaseHeight", nonneg=True),
        }
        if "liftRate" in p:
            place_si["liftRate"] = normalize_quantity(p["liftRate"], "speed", f"{where}.place.liftRate", positive=True)
        out["place"] = place_si
    return out


def parse_concept(raw: dict, *, path: Path | None = None, raw_bytes: bytes | None = None) -> Concept:
    """Validate an in-memory concept dict and normalize all quantities to SI."""
    schema.check(raw, schema.load_schema("concept"))
    drive_raw = raw["drive"]
    drive_type = drive_raw.get("type", "swerve")
    drive = {
        "type": drive_type,
        "topSpeed": normalize_quantity(drive_raw["topSpeed"], "speed", "drive.topSpeed", positive=True),
        "accel": normalize_quantity(drive_raw["accel"], "accel", "drive.accel", positive=True),
        "rotation": normalize_quantity(drive_raw["rotation"], "angular_speed", "drive.rotation", positive=True),
    }
    if "strafeSpeed" in drive_raw:
        if drive_type not in ("mecanum", "other"):
            raise DesignError(
                "drive.strafeSpeed",
                "only applies to mecanum (or other) drive; differential/tank cannot strafe and swerve is isotropic",
                'Remove drive.strafeSpeed or set drive.type to "mecanum"',
            )
        drive["strafeSpeed"] = normalize_quantity(drive_raw["strafeSpeed"], "speed", "drive.strafeSpeed", positive=True)
    body = _normalize_body(raw["body"])
    if body["bellyPackaging"] == "between-modules":
        if drive_type != "swerve":
            raise DesignError(
                "body.bellyPackaging",
                '"between-modules" requires drive.type to be "swerve"',
                'Set drive.type to "swerve" or body.bellyPackaging to "standard"',
            )
        if body["frameLength"].value < 0.50 - 1e-9 or body["frameWidth"].value < 0.50 - 1e-9:
            raise DesignError(
                "body.bellyPackaging",
                '"between-modules" requires frameLength >= 0.50 m and frameWidth >= 0.50 m',
                'Enlarge frameLength and frameWidth to >= 0.50 m or use "standard"',
            )
    bumper_m = body["bumper"].value
    stowed_h = body["stowedHeight"].value
    max_h = body["maxHeight"].value
    max_reach = body["maxReach"].value
    cap = {
        piece: normalize_quantity(q, "count", f"storage.capacity.{piece}", positive=True, integer=True)
        for piece, q in raw["storage"]["capacity"].items()
    }
    storage = {
        "capacity": cap,
        "transferTime": normalize_quantity(raw["storage"]["transferTime"], "time", "storage.transferTime", nonneg=True),
        "bumperContainment": bool(raw["storage"].get("bumperContainment", False)),
    }
    if "expandedHeight" in raw["storage"]:
        exp_h = normalize_quantity(raw["storage"]["expandedHeight"], "length", "storage.expandedHeight", positive=True)
        if exp_h.value < stowed_h - 1e-6 or exp_h.low < body["stowedHeight"].low - 1e-6:
            raise DesignError("storage.expandedHeight", "must be at least body.stowedHeight", "Raise expandedHeight or lower stowedHeight")
        if exp_h.value > max_h + 1e-6 or exp_h.high > body["maxHeight"].high + 1e-6:
            raise DesignError("storage.expandedHeight", "must not exceed body.maxHeight", "Lower expandedHeight or raise maxHeight")
        storage["expandedHeight"] = exp_h
    if "expandedReach" in raw["storage"]:
        exp_r = normalize_quantity(raw["storage"]["expandedReach"], "length", "storage.expandedReach", nonneg=True)
        if exp_r.value > max_reach + 1e-6 or exp_r.high > body["maxReach"].high + 1e-6:
            raise DesignError("storage.expandedReach", "must not exceed body.maxReach", "Lower expandedReach or raise maxReach")
        storage["expandedReach"] = exp_r
    si = {
        "id": raw["id"],
        "name": raw["name"],
        "basis": raw["basis"],
        "body": body,
        "mass": normalize_quantity(raw["mass"], "mass", "mass", positive=True) if "mass" in raw else None,
        "drive": drive,
        "inputs": [_normalize_input(inp, i, bumper_m) for i, inp in enumerate(raw["inputs"])],
        "storage": storage,
        "outputs": [_normalize_output(out, i) for i, out in enumerate(raw["outputs"])],
        "endgame": None,
        "concurrency": {"intakeWhileScoring": bool(raw.get("concurrency", {}).get("intakeWhileScoring", False))},
    }
    if "endgame" in raw:
        eg = raw["endgame"]
        raw_periods = eg.get("periods")
        periods = ["AUTO", "TELEOP"] if (raw_periods and "BOTH" in raw_periods) else (list(raw_periods) if raw_periods else ["TELEOP"])
        max_stages = eg.get("maxStages", 1)
        if isinstance(max_stages, bool) or not isinstance(max_stages, int) or max_stages < 1:
            raise DesignError("endgame.maxStages", "must be a whole number >= 1", "Set maxStages to a positive integer such as 1, 2, or 3")
        si["endgame"] = {
            "climbTime": normalize_quantity(eg["climbTime"], "time", "endgame.climbTime", positive=True),
            "reachHeight": normalize_quantity(eg["reachHeight"], "length", "endgame.reachHeight", positive=True) if "reachHeight" in eg else None,
            "liftHeight": normalize_quantity(eg["liftHeight"], "length", "endgame.liftHeight", nonneg=True) if "liftHeight" in eg else None,
            "targetKey": eg.get("targetKey"),
            "periods": periods,
            "unlatchAfterAuto": bool(eg.get("unlatchAfterAuto", True)),
            "multiStage": bool(eg.get("multiStage", False)),
            "maxStages": int(max_stages),
        }
    payload = raw_bytes if raw_bytes is not None else json.dumps(raw, sort_keys=True).encode("utf-8")
    return Concept(path=path, raw=raw, si=si, sha256=hashlib.sha256(payload).hexdigest())


def load_concept(path: str | Path) -> Concept:
    """Read a frc-design-kernel/concept@1 JSON file from disk, validate it, and normalize to SI."""
    file = Path(path)
    try:
        raw_bytes = file.read_bytes()
    except FileNotFoundError:
        raise DesignError(str(file), "the concept file does not exist", "Check the path") from None
    try:
        raw = json.loads(raw_bytes.decode("utf-8"))
    except json.JSONDecodeError as problem:
        raise DesignError(f"{file.name} line {problem.lineno}", f"is not valid JSON ({problem.msg})", "Fix the JSON syntax") from None
    return parse_concept(raw, path=file, raw_bytes=raw_bytes)
