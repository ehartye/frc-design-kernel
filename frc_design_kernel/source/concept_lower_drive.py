"""Drivetrain solid and drive-block lowering helpers for ``concept_lower``.

Supports ``swerve`` (default), ``differential`` (and ``tank`` alias), ``mecanum``, and ``other``.
Pure standard library — no CAD kernel or NumPy.
"""


def _r(val: float) -> float:
    return round(float(val), 2)


def canonical_lower_drive_type(drive_type: str | None) -> str:
    """Normalize authored ``drive.type`` for lowering (``tank`` -> ``differential``)."""
    dt = drive_type or "swerve"
    return "differential" if dt == "tank" else dt


def _box_solid(name: str, cx: float, cy: float, half_x: float, half_y: float, z1: float) -> dict:
    return {
        "name": name,
        "group": "drive",
        "shape": {
            "kind": "box",
            "fromMm": [_r(cx - half_x), _r(cy - half_y), 0.0],
            "toMm": [_r(cx + half_x), _r(cy + half_y), _r(z1)],
        },
    }


def _drive_bounds(hx: float, hy: float, mod_w: float, cx: float, cy: float) -> tuple[float, float, float, float]:
    x_pos = max(mod_w * 0.6, hx - mod_w * 0.7 - 15.0)
    x_neg = -max(mod_w * 0.6, hx - cx - mod_w * 0.7 - 15.0)
    y_front = max(mod_w * 0.6, hy - mod_w * 0.7 - 15.0)
    y_rear = max(mod_w * 0.6, hy - cy - mod_w * 0.7 - 15.0) if (cx > 0.0 and cy > 0.0) else y_front
    return x_pos, x_neg, y_front, y_rear


def drivetrain_solids_for_type(
    drive_type: str | None, hx: float, hy: float, gc: float, cx: float, cy: float,
) -> tuple[list[dict], list[dict]]:
    """Build floor-to-frame drivetrain solids and touching contacts for ``drive_type``."""
    dt = canonical_lower_drive_type(drive_type)
    mod_w = min(90.0, hx * 0.35, hy * 0.35)
    x_pos, x_neg, y_front, y_rear = _drive_bounds(hx, hy, mod_w, cx, cy)
    half = mod_w / 2.0
    if dt == "differential":
        x_mid = 0.5 * (x_pos + x_neg)
        wheel_half_y = min(28.0, half * 0.65)
        layout = (
            ("wheel_fl", x_pos, y_rear, half, wheel_half_y),
            ("wheel_ml", x_mid, y_rear, half, wheel_half_y),
            ("wheel_bl", x_neg, y_rear, half, wheel_half_y),
            ("wheel_fr", x_pos, -y_rear, half, wheel_half_y),
            ("wheel_mr", x_mid, -y_rear, half, wheel_half_y),
            ("wheel_br", x_neg, -y_rear, half, wheel_half_y),
        )
    elif dt == "mecanum":
        layout = (
            ("mecanum_fl", x_pos, y_front, half, half),
            ("mecanum_fr", x_pos, -y_front, half, half),
            ("mecanum_bl", x_neg, y_rear, half, half),
            ("mecanum_br", x_neg, -y_rear, half, half),
        )
    else:
        layout = (
            ("module_fl", x_pos, y_front, half, half),
            ("module_fr", x_pos, -y_front, half, half),
            ("module_bl", x_neg, y_rear, half, half),
            ("module_br", x_neg, -y_rear, half, half),
        )
    solids = [_box_solid(name, mx, my, wx, wy, gc) for name, mx, my, wx, wy in layout]
    contacts = [{"pair": [name, "frame_base"]} for name, *_ in layout]
    return solids, contacts


def drive_entry_for_type(
    drive_type: str | None, moving_mass: dict | float, basis_note: str,
) -> tuple[str, dict]:
    """Build the lowered ``drives`` key and definition matching ``drive_type``."""
    dt = canonical_lower_drive_type(drive_type)
    if dt == "differential":
        drive_key = "differential_drive"
        names = ("wheel_fl", "wheel_ml", "wheel_bl", "wheel_fr", "wheel_mr", "wheel_br")
        count = 6
    elif dt == "mecanum":
        drive_key = "mecanum_drive"
        names = ("mecanum_fl", "mecanum_fr", "mecanum_bl", "mecanum_br")
        count = 4
    elif dt == "swerve":
        drive_key = "swerve_drive"
        names = ("module_fl", "module_fr", "module_bl", "module_br")
        count = 4
    else:
        drive_key = "drivetrain"
        names = ("module_fl", "module_fr", "module_bl", "module_br")
        count = 4
    return drive_key, {
        "motor": "brushless_12v",
        "motorSolid": "drive_motor",
        "count": count,
        "gear": 6.75,
        "efficiency": {"value": 0.90, "assumed": [0.85, 0.94]},
        "radiusMm": 50.8,
        "movingKg": moving_mass,
        "statorLimitA": 60.0,
        "turns": [{"solid": n, "axis": [0.0, 1.0, 0.0]} for n in names],
        "note": basis_note,
    }
