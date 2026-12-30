"""Re-export pure-stdlib concept hopper geometry helpers from source.concept_hopper."""

from ..source.concept_hopper import (
    DEFAULT_PIECE_RADIUS_M,
    HOPPER_WALL_THICKNESS_M,
    LAUNCH_CLEARANCE_M,
    TURRET_CLEARANCE_M,
    WHEEL_BASE_Z_M,
    climber_mast_box_m,
    compute_concept_hopper_bounds,
    hopper_panel_specs,
    hopper_slots,
    sampled_yaw_offsets_rad,
    turret_mount_spec,
)

__all__ = [
    "DEFAULT_PIECE_RADIUS_M",
    "HOPPER_WALL_THICKNESS_M",
    "LAUNCH_CLEARANCE_M",
    "TURRET_CLEARANCE_M",
    "WHEEL_BASE_Z_M",
    "climber_mast_box_m",
    "compute_concept_hopper_bounds",
    "hopper_panel_specs",
    "hopper_slots",
    "sampled_yaw_offsets_rad",
    "turret_mount_spec",
]
