"""Season-neutral 3D MuJoCo ferry release helper.

Extracted from ``concept_mujoco_ports.py`` to keep trial modules well below the
600-line ceiling and avoid circular imports. Lazily imports NumPy at runtime.
"""

from __future__ import annotations

from math import atan2, cos, hypot, radians, sin, sqrt, tan

from .concept_season_env import muzzle_reach_m
from .concept_spec import GRAVITY, OutputPortSpec, face_angle, heading_error


def eject_ferried_piece(
    mj,
    now: float,
    dt: float,
    model,
    data,
    drv,
    ferry_xy: tuple[float, float] | None,
    out_p: OutputPortSpec | None = None,
    *,
    wheel_radius: float = 0.0508,
) -> bool:
    """Release one held piece toward ``ferry_xy`` while respecting alignment and elevation limits."""
    import numpy as np

    del mj, dt
    out = out_p or drv.spec.output
    if ferry_xy is None or not drv.held or now - drv.last_shot_s < out.seconds_per_piece:
        return False
    bid = drv.held[0]
    if now - drv.held_since[bid] < drv.spec.transfer_s:
        return False
    origin, rot = data.xpos[drv.root], data.xmat[drv.root].reshape(3, 3)
    if out.kind == "place":
        dx = float(ferry_xy[0]) - float(origin[0])
        dy = float(ferry_xy[1]) - float(origin[1])
        dn = hypot(dx, dy) or 1.0
        ux, uy = dx / dn, dy / dn
        edge_r = max(0.28, 0.5 * max(drv.spec.frame_x_m, drv.spec.frame_y_m) + drv.spec.bumper_m + drv.radius + 0.03)
        muzzle = np.array(
            [float(origin[0]) + ux * edge_r, float(origin[1]) + uy * edge_r, max(0.12, drv.radius + 0.05)],
            dtype=float,
        )
        spd = max(2.4, min(4.2, dn * 1.8))
        vel = np.array([ux * spd, uy * spd, 0.8], dtype=float)
        fl_s = dn / max(spd, 0.5)
    else:
        tx = float(ferry_xy[0]) + drv.rng.uniform(-0.35, 0.35)
        ty = float(ferry_xy[1]) + drv.rng.uniform(-0.35, 0.35)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        aim_yaw = atan2(ty - float(origin[1]), tx - float(origin[0]))
        if drv.has_turret:
            rel = heading_error(aim_yaw, yaw + face_angle(out.face))
            data.ctrl[drv.turret_act] = max(out.turret_min_rad, min(out.turret_max_rad, rel))
        ang = face_angle(out.face) + (float(data.qpos[drv.turret_jnt]) if drv.has_turret else 0.0)
        muzzle_yaw = yaw + ang
        if abs(heading_error(aim_yaw, muzzle_yaw)) > max(out.aim_tol_rad, 0.14):
            return False
        reach = muzzle_reach_m(drv.spec)
        muzzle = origin + rot @ np.array(
            [cos(ang) * reach, sin(ang) * reach, max(0.27, out.release_height_m - wheel_radius)],
        )
        d_h = max(0.6, hypot(tx - float(muzzle[0]), ty - float(muzzle[1])))
        theta = max(float(out.elev_min_rad), radians(35.0))
        dz = max(0.10, drv.radius + 0.04) - float(muzzle[2])
        c_th = max(0.08, cos(theta))
        denom = max(0.15, d_h * tan(theta) - dz)
        v_req = sqrt(GRAVITY * d_h * d_h / (2.0 * c_th * c_th * denom))
        v0 = max(out.launch_speed_min_mps, min(out.launch_speed_max_mps, v_req))
        vel = np.array([cos(muzzle_yaw) * v0 * c_th, sin(muzzle_yaw) * v0 * c_th, v0 * sin(theta)], dtype=float)
        fl_s = d_h / max(0.5, v0 * c_th)
    drv.held.pop(0)
    drv.held_since.pop(bid, None)
    gid = model.body_geomadr[bid]
    model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
    qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
    data.qpos[qadr:qadr + 3], data.qpos[qadr + 3:qadr + 7] = muzzle, data.xquat[drv.root]
    data.qvel[dadr:dadr + 3], data.qvel[dadr + 3:dadr + 6] = vel, 0.0
    drv.last_shot_s = now
    drv.released_log.append({
        "t": round(now, 4), "robot": drv.name, "piece": drv.stock[bid],
        "flightS": round(fl_s, 3), "kind": "ferry", "shotObstructedBySelf": False,
    })
    drv._recent_releases[bid] = (now, len(drv.released_log) - 1)
    return True
