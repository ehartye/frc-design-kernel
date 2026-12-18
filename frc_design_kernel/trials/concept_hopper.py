"""Conceptual 3D open-top hopper bounds, 5-panel geometry, and HCP/staggered slot packing."""

from __future__ import annotations

from math import floor, sqrt

from .concept_spec import ConceptRobotSpec, face_normal

HOPPER_WALL_THICKNESS_M = 0.018


def compute_concept_hopper_bounds(spec: ConceptRobotSpec) -> dict:
    """Return robot-local (floor-referenced) interior hopper bounds, wall thickness, and optional keep-out pocket."""
    wall_t = HOPPER_WALL_THICKNESS_M
    fx, fy = float(spec.frame_x_m), float(spec.frame_y_m)
    hx_in = max(0.05, 0.5 * fx - wall_t)
    hy_in = max(0.05, 0.5 * fy - wall_t)
    gc = float(getattr(spec, "ground_clearance_m", 0.085))
    stowed_h = float(spec.stowed_height_m)
    z1 = stowed_h - 0.008
    z0 = max(0.12, gc + 0.055)
    if z0 > z1 - 0.04:
        z0 = max(0.06, z1 - 0.04)

    keep_out = None
    out = spec.output
    if out.has_turret or out.kind == "ranged":
        shoot_z = min(z1 - 0.03, max(z0 + 0.08, float(out.release_height_m) - 0.05))
        kz0 = max(z0 + 0.05, shoot_z - 0.06)
        if out.has_turret:
            keep_out = {"fromM": [-0.11, -0.11, round(kz0, 6)], "toM": [0.11, 0.11, round(z1, 6)]}
        else:
            onx, ony = face_normal(out.face)
            cx = onx * (0.5 * fx - 0.09)
            cy = ony * (0.5 * fy - 0.09)
            rx, ry = (0.085, 0.115) if abs(onx) > 0.5 else (0.115, 0.085)
            keep_out = {
                "fromM": [round(cx - rx, 6), round(cy - ry, 6), round(kz0, 6)],
                "toM": [round(cx + rx, 6), round(cy + ry, 6), round(z1, 6)],
            }

    return {
        "fromM": [round(-hx_in, 6), round(-hy_in, 6), round(z0, 6)],
        "toM": [round(hx_in, 6), round(hy_in, 6), round(z1, 6)],
        "wallThicknessM": wall_t,
        "keepOutPocket": keep_out,
    }


def hopper_panel_specs(
    spec: ConceptRobotSpec,
    z_offset_m: float = 0.0,
) -> list[tuple[str, tuple[float, float, float], tuple[float, float, float]]]:
    """Return 5 open-top hopper panel specs: (suffix, center_xyz, half_size_xyz)."""
    b = compute_concept_hopper_bounds(spec)
    x0, y0, z0 = b["fromM"]
    x1, y1, z1 = b["toM"]
    t = float(b["wallThicknessM"])
    half_t = 0.5 * t
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    outer_hx = 0.5 * (x1 - x0) + t
    outer_hy = 0.5 * (y1 - y0) + t
    inner_hx = max(0.01, 0.5 * (x1 - x0))
    wall_hz = max(0.02, 0.5 * (z1 - z0))
    wall_cz = 0.5 * (z0 + z1) + z_offset_m
    floor_cz = z0 - half_t + z_offset_m
    return [
        ("hopper_floor", (cx, cy, floor_cz), (outer_hx, outer_hy, half_t)),
        ("hopper_wall_pos_x", (x1 + half_t, cy, wall_cz), (half_t, outer_hy, wall_hz)),
        ("hopper_wall_neg_x", (x0 - half_t, cy, wall_cz), (half_t, outer_hy, wall_hz)),
        ("hopper_wall_pos_y", (cx, y1 + half_t, wall_cz), (inner_hx, half_t, wall_hz)),
        ("hopper_wall_neg_y", (cx, y0 - half_t, wall_cz), (inner_hx, half_t, wall_hz)),
    ]


def _sphere_clears_box(pt: tuple[float, float, float], radius: float, box: dict | None) -> bool:
    if box is None:
        return True
    b0, b1 = box["fromM"], box["toM"]
    dx = max(b0[0] - pt[0], 0.0, pt[0] - b1[0])
    dy = max(b0[1] - pt[1], 0.0, pt[1] - b1[1])
    dz = max(b0[2] - pt[2], 0.0, pt[2] - b1[2])
    return (dx * dx + dy * dy + dz * dz) >= (radius * radius - 1e-9)


def _pack_hcp_slots(
    x_min: float, x_max: float, y_min: float, y_max: float, z_min: float, z_max: float,
    radius: float, d: float, keep_out: dict | None, capacity: int,
) -> list[tuple[float, float, float]]:
    if x_max < x_min - 1e-9 or y_max < y_min - 1e-9 or z_max < z_min - 1e-9:
        return []
    dy_step = d * sqrt(3.0) * 0.5
    dz_step = d * sqrt(2.0 / 3.0)
    d2_min = (d - 1e-5) ** 2
    slots: list[tuple[float, float, float]] = []
    n_layers = max(1, int(floor((z_max - z_min) / dz_step)) + 1)
    for layer in range(n_layers):
        z = z_min + layer * dz_step
        if z > z_max + 1e-9:
            break
        shift_x_layer = 0.5 * d if (layer % 2 == 1) else 0.0
        shift_y_layer = (d / (2.0 * sqrt(3.0))) if (layer % 2 == 1) else 0.0
        y_start = y_min + shift_y_layer
        if y_start > y_max + 1e-9:
            continue
        n_rows = max(1, int(floor((y_max - y_start) / dy_step)) + 1)
        y_rem = (y_max - y_start) - (n_rows - 1) * dy_step
        y_base = y_start + 0.5 * max(0.0, y_rem)
        for row in range(n_rows):
            y = y_base + row * dy_step
            if y < y_min - 1e-9 or y > y_max + 1e-9:
                continue
            row_shift = 0.5 * d if ((row + (layer % 2)) % 2 == 1) else 0.0
            x_start = x_min + (shift_x_layer if row == 0 and layer % 2 == 1 else row_shift)
            if x_start > x_max + 1e-9:
                x_start = x_min
            n_cols = max(1, int(floor((x_max - x_start) / d)) + 1)
            x_rem = (x_max - x_start) - (n_cols - 1) * d
            x_base = x_start + 0.5 * max(0.0, x_rem)
            for col in range(n_cols):
                x = x_base + col * d
                if x < x_min - 1e-9 or x > x_max + 1e-9:
                    continue
                pt = (round(x, 6), round(y, 6), round(z, 6))
                if not _sphere_clears_box(pt, radius, keep_out):
                    continue
                if any((pt[0] - sx) ** 2 + (pt[1] - sy) ** 2 + (pt[2] - sz) ** 2 < d2_min for sx, sy, sz in slots):
                    continue
                slots.append(pt)
                if len(slots) >= capacity:
                    return slots
    return slots


def hopper_slots(spec: ConceptRobotSpec, piece_radius_m: float = 0.075) -> list[tuple[float, float, float]]:
    """Pack non-overlapping HCP/staggered piece centers strictly inside the hopper and below stowed height."""
    capacity = max(0, int(spec.capacity))
    if capacity == 0:
        return []
    b = compute_concept_hopper_bounds(spec)
    r = max(0.01, float(piece_radius_m))
    d = 2.0 * r + 0.002
    x0, y0, z0 = b["fromM"]
    x1, y1, z1 = b["toM"]
    x_min, x_max = x0 + r, x1 - r
    y_min, y_max = y0 + r, y1 - r
    z_min = z0 + r
    z_max = min(z1 - r, float(spec.stowed_height_m) - r - 0.004)
    slots = _pack_hcp_slots(x_min, x_max, y_min, y_max, z_min, z_max, r, d, b["keepOutPocket"], capacity)
    if not slots:
        fallback_z = min(z_max, max(z_min, 0.5 * (z0 + z1)))
        slots = [(round(0.5 * (x0 + x1), 6), round(0.5 * (y0 + y1), 6), round(fallback_z, 6))]
    return slots
