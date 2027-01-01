"""Holonomic moving-shot ballistic lead aiming, multi-face selection, and shot outcome helpers.

Extracted from ``concept_kinematic_ports.py`` to keep port stepping modules concise and acyclic.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import atan2, hypot

from .concept_occlusion import contact_perturbation_rad, live_opponents_for_shooter, solve_unobstructed_ballistic_lead
from .concept_season_env import compute_muzzle_xyz
from .concept_spec import ConceptMatchScenario, OutputPortSpec, RobotEntry, face_angle, heading_error, solve_ballistic_lead
from .spatial_oracle import check_ballistic_clearance

LEAD_SPEED_THRESHOLD_MPS = 0.15
MOVING_AIM_TOL_FLOOR_RAD = 0.06


def best_output_face(out_p: OutputPortSpec, bearing_rad: float, yaw_rad: float) -> str:
    """Pick the face in ``out_p.faces`` requiring the smallest rotation from ``yaw_rad``."""
    faces = getattr(out_p, "faces", None) or (out_p.face,)
    if len(faces) == 1:
        return faces[0]
    return min(faces, key=lambda f: abs(heading_error(bearing_rad - face_angle(f), yaw_rad)))


def lead_aim_azimuth(
    pos_xy: tuple[float, float],
    yaw_rad: float,
    vel_xy: Sequence[float] | None,
    spec,
    tgt,
    out_p: OutputPortSpec,
) -> tuple[float, str]:
    """Compute velocity-compensated ballistic lead azimuth and best output face.

    Falls back to static bearing when speed < ``0.15 m/s`` or no moving solution exists.
    """
    bearing = atan2(float(tgt.center_xyz[1]) - pos_xy[1], float(tgt.center_xyz[0]) - pos_xy[0])
    vx_c = float(vel_xy[0]) if vel_xy is not None else 0.0
    vy_c = float(vel_xy[1]) if vel_xy is not None else 0.0
    spd = hypot(vx_c, vy_c)
    aim_az = bearing
    if out_p.kind == "ranged" and out_p.fires_while_moving and spd >= LEAD_SPEED_THRESHOLD_MPS:
        muzzle = compute_muzzle_xyz(pos_xy, yaw_rad, spec, out_p, tgt.center_xyz[:2])
        sol = solve_ballistic_lead(
            muzzle,
            tgt.center_xyz,
            out_p,
            (vx_c, vy_c),
            opening_normal=getattr(tgt, "opening_normal", None),
            rim_outer_radius_m=float(getattr(tgt, "rim_outer_radius_m", 0.0) or 0.0),
            rim_clearance_m=float(getattr(tgt, "rim_clearance_m", 0.0) or 0.0),
        )
        if sol is not None:
            vwx, vwy, _ = sol[0]
            rel_x, rel_y = vwx - vx_c, vwy - vy_c
            if hypot(rel_x, rel_y) > 1e-6:
                aim_az = atan2(rel_y, rel_x)
    return aim_az, best_output_face(out_p, aim_az, yaw_rad)


def moving_shot_aligned(
    yaw_rad: float,
    out_p: OutputPortSpec,
    vel_xy: Sequence[float] | None,
    sol_vel_xyz: Sequence[float],
) -> tuple[bool, str, float]:
    """Check whether a non-turret moving shooter is aligned with its lead azimuth."""
    vx_c = float(vel_xy[0]) if vel_xy is not None else 0.0
    vy_c = float(vel_xy[1]) if vel_xy is not None else 0.0
    spd = hypot(vx_c, vy_c)
    if out_p.fires_while_moving and spd >= LEAD_SPEED_THRESHOLD_MPS:
        rel_x, rel_y = float(sol_vel_xyz[0]) - vx_c, float(sol_vel_xyz[1]) - vy_c
        lead_az = atan2(rel_y, rel_x) if hypot(rel_x, rel_y) > 1e-6 else atan2(float(sol_vel_xyz[1]), float(sol_vel_xyz[0]))
    else:
        lead_az = atan2(float(sol_vel_xyz[1]), float(sol_vel_xyz[0]))
    best_f = best_output_face(out_p, lead_az, yaw_rad)
    tol = max(MOVING_AIM_TOL_FLOOR_RAD, float(out_p.aim_tol_rad))
    err = abs(heading_error(yaw_rad + face_angle(best_f), lead_az))
    return (err <= tol), best_f, lead_az


def record_shot_outcome(
    st: dict,
    rid: str,
    muzzle,
    tgt,
    out_p: OutputPortSpec,
    pos: tuple[float, float],
    yaw: float,
    speed: float,
    scenario: ConceptMatchScenario,
    entry: RobotEntry,
    *,
    contact_jitter: float = 0.0,
) -> bool:
    """Evaluate nominal ballistic clearance and accuracy roll for one kinematic shot."""
    moving = out_p.fires_while_moving and speed > 0.25
    acc = out_p.moving_success_fraction if moving else out_p.success_fraction
    if moving:
        horiz_d = hypot(tgt.center_xyz[0] - pos[0], tgt.center_xyz[1] - pos[1])
        acc *= 1.0 / (1.0 + (max(0.0, horiz_d - 5.5) / 6.0) ** 2)
    jitter = entry.driver.aim_jitter_rad + max(0.0, contact_jitter)
    if jitter > 0.0:
        acc *= max(0.45, 1.0 - 2.0 * jitter)
    nominal_res = check_ballistic_clearance(
        muzzle,
        tgt.center_xyz,
        out_p,
        piece_radius_m=scenario.piece_radius_m,
        field_obstacles=st.get("polygons", ()),
        target_thing_id=tgt.opening_key.split(" ", 1)[0] if tgt.opening_key else None,
        opening_normal=tgt.opening_normal,
        rim_outer_radius_m=tgt.rim_outer_radius_m or None,
        robot_yaw_rad=yaw,
        dispersion_sigma_m=0.0,
        chassis_vel_xy=st["vel"][rid] if out_p.fires_while_moving else None,
        rim_clearance_m=tgt.rim_clearance_m or None,
        check_yaw=False,
    )
    is_hit = nominal_res.feasible and (st["rng"].random() <= min(1.0, acc * scenario.accuracy_scale))
    if is_hit:
        op_map = st.setdefault("opening_passages", {})
        op_map[rid] = op_map.get(rid, 0) + 1
    else:
        ms = st.setdefault("missed_shots", {}).setdefault(rid, {"total": 0, "accuracyRollMiss": 0, "rimOrWallCollision": 0})
        ms["total"] += 1
        ms["accuracyRollMiss" if nominal_res.feasible else "rimOrWallCollision"] += 1
    return is_hit


def try_release_ranged_shot(
    entry: RobotEntry,
    scenario: ConceptMatchScenario,
    st: dict,
    tgt,
    out_p: OutputPortSpec,
    idx: int,
    t_rel: float,
    eff_out_s: float,
    flags: dict[str, bool],
) -> bool:
    """Solve, heading-check, and launch one kinematic ranged shot. Return True when released."""
    rid, spec, pos, yaw = entry.id, entry.spec, st["pos"][entry.id], st["yaw"][entry.id]
    muzzle = compute_muzzle_xyz(pos, yaw, spec, out_p, tgt.center_xyz[:2])
    opps = live_opponents_for_shooter(entry, scenario, st)
    vel_arg = st["vel"][rid] if out_p.fires_while_moving else None
    sol = solve_unobstructed_ballistic_lead(
        muzzle, tgt.center_xyz, out_p, opps, vel_arg,
        piece_radius_m=scenario.piece_radius_m, opening_normal=tgt.opening_normal,
        rim_outer_radius_m=tgt.rim_outer_radius_m, rim_clearance_m=tgt.rim_clearance_m,
    )
    if sol is None:
        flags["no_solution"] = True
        st["replan"][rid] = True
        return False
    vel, fl_s, occ_hit = sol
    if not out_p.has_turret and out_p.fires_while_moving:
        aligned, _, _ = moving_shot_aligned(yaw, out_p, vel_arg, vel)
        if not aligned:
            return False
    st["deliver_dwell"][rid] -= eff_out_s
    st["held"][rid].pop(0)
    st["held_since"].pop(idx, None)
    st["in_flight"].add(idx)
    speed = hypot(*st["vel"][rid])
    if occ_hit is not None:
        is_hit, fl_end = False, occ_hit["t"]
        ms = st.setdefault("missed_shots", {}).setdefault(rid, {"total": 0, "accuracyRollMiss": 0, "rimOrWallCollision": 0})
        ms["total"] += 1
        ms["rimOrWallCollision"] += 1
        drop_xy = (occ_hit["hit_xyz"][0], occ_hit["hit_xyz"][1])
    else:
        c_jit = contact_perturbation_rad(pos, 0.5 * hypot(spec.bumper_x_m, spec.bumper_y_m), opps, out_p)
        is_hit = record_shot_outcome(st, rid, muzzle, tgt, out_p, pos, yaw, speed, scenario, entry, contact_jitter=c_jit)
        fl_end, drop_xy = fl_s, None
    st["flights"].append({
        "kind": "shot", "idx": idx, "robot": rid, "alliance": entry.alliance, "opening_key": tgt.opening_key,
        "sensor_key": tgt.sensor_key, "return_x": tgt.return_x_m, "return_y_band": tgt.return_y_band_m,
        "center_xy": (float(tgt.center_xyz[0]), float(tgt.center_xyz[1])),
        "after_score": tgt.resolved_after_score, "muzzle": muzzle, "vel": vel, "t0": t_rel,
        "t_entry": t_rel + fl_end, "t_beam": t_rel + fl_end + 0.15,
        "hit": is_hit, "entered": False, "entry_at": None, "drop_xy": drop_xy,
    })
    st["released"][rid].append({"t": round(t_rel, 4), "robot": rid, "piece": st["all_stock"][idx].piece_id, "kind": "shot", "target": tgt.resolved_id})
    return True
