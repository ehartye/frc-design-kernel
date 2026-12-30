"""Drivetrain kinematics and 3D MuJoCo geometry/controllers for concept robots.

Supports:
- ``swerve`` (default) and ``other`` (isotropic holonomic fallback): 4 corner azimuth+spin modules.
- ``differential`` (and ``tank`` alias): nonholonomic skid-steer unicycle (``v_lat = 0``) in Tier 1,
  6 fixed-axle wheel bodies with 2 mm middle-axle drop-center in Tier 2.
- ``mecanum``: anisotropic body-frame holonomic motion with X-mecanum saturation budget in Tier 1,
  4 ball-jointed wheel spheres with 45-degree active/passive roller force decomposition in Tier 2.

Pure standard library at module import time; MuJoCo/NumPy are imported lazily inside runtime functions.
"""

from __future__ import annotations

from math import atan2, cos, hypot, pi, sin, sqrt
from xml.etree.ElementTree import SubElement

from .concept_mujoco_ports import WHEEL_RADIUS
from .concept_spec import ConceptRobotSpec, RobotEntry, heading_error

DIFF_PIVOT_ANGLE_RAD = 55.0 * pi / 180.0
DIFF_PORT_ALIGN_DIST_M = 0.9
DIFF_OMEGA_WEIGHT = 0.65
DIFF_DROP_CENTER_M = 0.002
DIFF_TORQUE_LIMIT = 10.0

MECANUM_SIGNS = (1.0, -1.0, -1.0, 1.0)  # FL, FR, BL, BR
MECANUM_TORQUE_LIMIT = 9.5
MECANUM_OMEGA_BUDGET = 0.5
SQRT2_INV = 1.0 / sqrt(2.0)


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _vec(values) -> str:
    return " ".join(f"{float(v):.6g}" for v in values)


def resolved_drive_kind(spec: ConceptRobotSpec) -> str:
    """Return the simulated drivetrain kind (``swerve``, ``differential``, or ``mecanum``)."""
    dt = spec.canonical_drive_type
    if dt in ("differential", "mecanum"):
        return dt
    return "swerve"


def plan_differential_command(
    spec: ConceptRobotSpec,
    yaw: float,
    vel_cmd: tuple[float, float],
    tgt_yaw: float,
    *,
    explicit_yaw: bool = False,
    dist_to_goal: float | None = None,
) -> tuple[float, float]:
    """Compute nonholonomic ``(v_fwd_mps, omega_rad_s)`` for a differential/tank drivetrain.

    Selects forward or reverse travel based on alignment to ``vel_cmd`` unless within
    ``0.9 m`` of a port/docking pose with an explicit ``tgt_yaw``. Pivots in place when
    stopped or when ``|delta_psi| > 55 deg``; otherwise enforces
    ``|v_fwd|/v_max + 0.65 * |omega|/omega_max <= 1`` scaled by ``max(0, cos(delta_psi))``.
    """
    v_max = max(spec.top_speed_mps, 1e-6)
    w_max = max(spec.rot_rad_s, 1e-6)
    cmd_speed = hypot(vel_cmd[0], vel_cmd[1])
    if cmd_speed < 0.02:
        err = heading_error(tgt_yaw, yaw)
        return 0.0, _clamp(3.0 * err, -w_max, w_max)

    move_angle = atan2(vel_cmd[1], vel_cmd[0])
    near_port = explicit_yaw and dist_to_goal is not None and dist_to_goal <= DIFF_PORT_ALIGN_DIST_M
    if near_port:
        err = heading_error(tgt_yaw, yaw)
        fwd_err = heading_error(move_angle, yaw)
        travel_sign = 1.0 if abs(fwd_err) <= pi / 2.0 else -1.0
    else:
        err_fwd = heading_error(move_angle, yaw)
        err_rev = heading_error(move_angle, yaw + pi)
        if abs(err_fwd) <= abs(err_rev):
            travel_sign, err = 1.0, err_fwd
        else:
            travel_sign, err = -1.0, err_rev

    if abs(err) > DIFF_PIVOT_ANGLE_RAD:
        return 0.0, _clamp(3.0 * err, -w_max, w_max)

    v_raw = travel_sign * min(cmd_speed, v_max) * max(0.0, cos(err))
    w_raw = _clamp(3.0 * err, -w_max, w_max)
    budget = abs(v_raw) / v_max + DIFF_OMEGA_WEIGHT * abs(w_raw) / w_max
    if budget > 1.0:
        scale = 1.0 / budget
        v_raw *= scale
        w_raw *= scale
    return v_raw, w_raw


def _step_mecanum_kinematic(
    spec: ConceptRobotSpec,
    vx: float,
    vy: float,
    yaw: float,
    vel_cmd: tuple[float, float],
    tgt_yaw: float,
    dt: float,
    enabled: bool,
) -> tuple[float, float, float]:
    c, s = cos(yaw), sin(yaw)
    vbx = c * vx + s * vy
    vby = -s * vx + c * vy
    cbx = c * vel_cmd[0] + s * vel_cmd[1]
    cby = -s * vel_cmd[0] + c * vel_cmd[1]
    vx_max = max(spec.top_speed_mps, 1e-6)
    vy_max = max(spec.effective_strafe_speed_mps, 1e-6)
    w_max = max(spec.rot_rad_s, 1e-6)
    w_des = _clamp(heading_error(tgt_yaw, yaw) / max(dt, 1e-6), -w_max, w_max)

    if hypot(cbx, cby) <= 0.02:
        cbx_lim, cby_lim, w_lim = 0.0, 0.0, w_des
    else:
        w_lim = _clamp(w_des, -0.5 * w_max, 0.5 * w_max)
        trans_budget = max(0.0, 1.0 - MECANUM_OMEGA_BUDGET * (abs(w_lim) / w_max))
        u_trans = abs(cbx) / vx_max + abs(cby) / vy_max
        if u_trans > trans_budget and u_trans > 1e-9:
            scale = trans_budget / u_trans
            cbx_lim, cby_lim = cbx * scale, cby * scale
        else:
            cbx_lim, cby_lim = cbx, cby

    ax_max = spec.accel_mps2
    ay_max = spec.accel_mps2 * (vy_max / vx_max)
    moving = hypot(cbx, cby) > 0.02
    trans_budget = max(0.0, 1.0 - MECANUM_OMEGA_BUDGET * (abs(w_lim) / w_max))
    if enabled:
        nvbx = vbx + _clamp(cbx_lim - vbx, -ax_max * dt, ax_max * dt)
        nvby = vby + _clamp(cby_lim - vby, -ay_max * dt, ay_max * dt)
        if moving:
            u_new = abs(nvbx) / vx_max + abs(nvby) / vy_max
            if u_new > trans_budget and u_new > 1e-9:
                scale = trans_budget / u_new
                nvbx *= scale
                nvby *= scale
    else:
        nvbx, nvby = 0.0, 0.0
    nyaw = heading_error(yaw + w_lim * dt, 0.0)
    nc, ns = cos(nyaw), sin(nyaw)
    return nc * nvbx - ns * nvby, ns * nvbx + nc * nvby, nyaw


def step_drive_kinematic(
    spec: ConceptRobotSpec,
    vx: float,
    vy: float,
    yaw: float,
    vel_cmd: tuple[float, float],
    tgt_yaw: float,
    dt: float,
    enabled: bool,
    *,
    explicit_yaw: bool = False,
    dist_to_goal: float | None = None,
) -> tuple[float, float, float]:
    """Advance Tier-1 robot velocity and heading ``(nvx, nvy, nyaw)`` for any drivetrain."""
    kind = resolved_drive_kind(spec)
    if kind == "differential":
        if not enabled:
            return 0.0, 0.0, yaw
        v_cmd, w_cmd = plan_differential_command(
            spec, yaw, vel_cmd, tgt_yaw, explicit_yaw=explicit_yaw, dist_to_goal=dist_to_goal,
        )
        v_cur = vx * cos(yaw) + vy * sin(yaw)
        max_dv = spec.accel_mps2 * dt
        v_new = v_cur + _clamp(v_cmd - v_cur, -max_dv, max_dv)
        nyaw = heading_error(yaw + _clamp(w_cmd, -spec.rot_rad_s, spec.rot_rad_s) * dt, 0.0)
        return v_new * cos(nyaw), v_new * sin(nyaw), nyaw
    if kind == "mecanum":
        return _step_mecanum_kinematic(spec, vx, vy, yaw, vel_cmd, tgt_yaw, dt, enabled)

    # Default swerve / other isotropic holonomic fallback.
    dvx, dvy = vel_cmd[0] - vx, vel_cmd[1] - vy
    dvn, max_dv = hypot(dvx, dvy), spec.accel_mps2 * dt
    if dvn > max_dv:
        dvx, dvy = dvx * (max_dv / dvn), dvy * (max_dv / dvn)
    nvx, nvy = (vx + dvx, vy + dvy) if enabled else (0.0, 0.0)
    nyaw = heading_error(yaw + _clamp(heading_error(tgt_yaw, yaw), -spec.rot_rad_s * dt, spec.rot_rad_s * dt), 0.0)
    return nvx, nvy, nyaw


def append_drivetrain_xml(unit, motors, entry: RobotEntry, wheel_radius: float = WHEEL_RADIUS) -> None:
    """Append MuJoCo wheel bodies, joints, and actuators matching ``entry.spec.drive_type``."""
    name, spec = entry.id, entry.spec
    fx, fy = spec.frame_x_m, spec.frame_y_m
    wx, wy = max(0.16, fx / 2.0 - 0.075), max(0.16, fy / 2.0 - 0.075)
    kind = resolved_drive_kind(spec)

    if kind == "differential":
        # FL, ML, BL, FR, MR, BR with 2 mm drop-center on middle axle (i in (1, 4)).
        wheel_poses = (
            (wx, wy, 0.0),
            (0.0, wy, -DIFF_DROP_CENTER_M),
            (-wx, wy, 0.0),
            (wx, -wy, 0.0),
            (0.0, -wy, -DIFF_DROP_CENTER_M),
            (-wx, -wy, 0.0),
        )
        for i, pos in enumerate(wheel_poses):
            p = f"{name}{i}"
            wh_b = SubElement(unit, "body", name=f"{p}tire", pos=_vec(pos))
            SubElement(wh_b, "joint", name=f"{p}spin", axis="0 1 0", damping="0.025", armature="0.008")
            SubElement(
                wh_b, "geom", name=f"{p}tire", type="cylinder", euler="90 0 0",
                size=f"{wheel_radius} 0.025", mass="0.9", contype="4", conaffinity="4",
            )
            SubElement(motors, "motor", name=f"{p}torque", joint=f"{p}spin",
                       ctrlrange=f"-{DIFF_TORQUE_LIMIT} {DIFF_TORQUE_LIMIT}", ctrllimited="true")
        return

    if kind == "mecanum":
        for i, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
            p = f"{name}{i}"
            wh_b = SubElement(unit, "body", name=f"{p}tire", pos=_vec((sx * wx, sy * wy, 0.0)))
            SubElement(wh_b, "joint", name=f"{p}ball", type="ball", damping="0.015", armature="0.008")
            SubElement(
                wh_b, "geom", name=f"{p}tire", type="sphere",
                size=f"{wheel_radius}", mass="1.1", contype="4", conaffinity="4",
            )
        return

    # Swerve (and graceful other fallback): 4 azimuth + spin corner modules.
    for i, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        p = f"{name}{i}"
        st_b = SubElement(unit, "body", name=f"{p}module", pos=_vec((sx * wx, sy * wy, 0.0)))
        SubElement(st_b, "joint", name=f"{p}azimuth", axis="0 0 1", damping="0.04", armature="0.012")
        SubElement(st_b, "inertial", pos="0 0 0", mass="0.65", diaginertia="0.0005 0.0005 0.0005")
        wh_b = SubElement(st_b, "body", name=f"{p}tire")
        SubElement(wh_b, "joint", name=f"{p}spin", axis="0 1 0", damping="0.025", armature="0.008")
        SubElement(
            wh_b, "geom", name=f"{p}tire", type="cylinder", euler="90 0 0",
            size=f"{wheel_radius} 0.025", mass="1.1", contype="4", conaffinity="4",
        )
        SubElement(
            motors, "position", name=f"{p}angle", joint=f"{p}azimuth",
            kp="14", kv="0.7", forcelimited="true", forcerange="-6.5 6.5",
            ctrllimited="true", ctrlrange="-12.57 12.57",
        )
        SubElement(motors, "motor", name=f"{p}torque", joint=f"{p}spin", ctrlrange="-8.5 8.5", ctrllimited="true")


def exclude_drivetrain_contacts(contact_el, entry: RobotEntry) -> None:
    """Add chassis and intake self-contact exclusions for every tire body of ``entry``."""
    name, spec = entry.id, entry.spec
    wheel_count = 6 if resolved_drive_kind(spec) == "differential" else 4
    for i in range(wheel_count):
        SubElement(contact_el, "exclude", body1=name, body2=f"{name}{i}tire")
        for idx in range(len(spec.inputs)):
            SubElement(contact_el, "exclude", body1=f"{name}_intake{'' if idx == 0 else f'_{idx}'}", body2=f"{name}{i}tire")


def swerve_drive_3d(model, data, name: str, wanted_xy, yaw_rate: float = 0.0,
                    wheel_radius: float = WHEEL_RADIUS) -> None:
    """Drive one robot's 4 swerve azimuth and wheel-spin actuators in MuJoCo."""
    import numpy as np

    unit = model.body(name).id
    local = data.xmat[unit].reshape(3, 3).T @ np.array([float(wanted_xy[0]), float(wanted_xy[1]), 0.0])
    for i in range(4):
        prefix = f"{name}{i}"
        x, y, _ = model.body(f"{prefix}module").pos
        at = float(data.qpos[model.joint(f"{prefix}azimuth").qposadr[0]])
        vx, vy = float(local[0]) - yaw_rate * float(y), float(local[1]) + yaw_rate * float(x)
        speed = hypot(vx, vy)
        angle = heading_error(atan2(vy, vx), at) if speed > 0.005 else 0.0
        if abs(angle) > pi / 2.0:
            angle, speed = heading_error(angle + pi, 0.0), -speed
        data.ctrl[model.actuator(f"{prefix}angle").id] = at + angle
        wheel = model.joint(f"{prefix}spin").dofadr[0]
        data.ctrl[model.actuator(f"{prefix}torque").id] = float(
            np.clip(14.0 * (speed * max(0.0, cos(angle)) - data.qvel[wheel] * wheel_radius), -8.5, 8.5)
        )


def differential_drive_3d(
    model, data, name: str, spec: ConceptRobotSpec, wanted_xy, tgt_yaw: float,
    *, enabled: bool = True, explicit_yaw: bool = False, dist_to_goal: float | None = None,
    wheel_radius: float = WHEEL_RADIUS,
) -> None:
    """Drive one robot's 6 fixed-axle differential/tank wheels in MuJoCo."""
    import numpy as np

    if not enabled:
        for i in range(6):
            data.ctrl[model.actuator(f"{name}{i}torque").id] = 0.0
        return
    unit = model.body(name).id
    rot = data.xmat[unit].reshape(3, 3)
    yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
    v_fwd, omega = plan_differential_command(
        spec, yaw, (float(wanted_xy[0]), float(wanted_xy[1])), tgt_yaw,
        explicit_yaw=explicit_yaw, dist_to_goal=dist_to_goal,
    )
    w_eff = abs(float(model.body(f"{name}0tire").pos[1]))
    v_left = v_fwd - omega * w_eff
    v_right = v_fwd + omega * w_eff
    for i in range(6):
        v_set = v_left if i < 3 else v_right
        dof = model.joint(f"{name}{i}spin").dofadr[0]
        tau = 14.0 * (v_set - float(data.qvel[dof]) * wheel_radius)
        data.ctrl[model.actuator(f"{name}{i}torque").id] = float(
            np.clip(tau, -DIFF_TORQUE_LIMIT, DIFF_TORQUE_LIMIT)
        )


def mecanum_drive_3d(
    model, data, name: str, wanted_xy, yaw_rate: float = 0.0,
    *, spec: ConceptRobotSpec | None = None, enabled: bool = True,
    wheel_radius: float = WHEEL_RADIUS,
) -> None:
    """Apply 45-degree active/passive roller torques via ``qfrc_applied`` for 4 ball-joint mecanum wheels."""
    import numpy as np

    if not enabled:
        for i in range(4):
            dof = int(model.joint(f"{name}{i}ball").dofadr[0])
            data.qfrc_applied[dof:dof + 3] = 0.0
        return

    unit = model.body(name).id
    r_unit = data.xmat[unit].reshape(3, 3)
    local = r_unit.T @ np.array([float(wanted_xy[0]), float(wanted_xy[1]), 0.0])
    vx_loc, vy_loc = float(local[0]), float(local[1])
    w_cmd = float(yaw_rate)

    if spec is not None:
        vx_max = max(spec.top_speed_mps, 1e-6)
        vy_max = max(spec.effective_strafe_speed_mps, 1e-6)
        w_max = max(spec.rot_rad_s, 1e-6)
        if hypot(vx_loc, vy_loc) <= 0.02:
            vx_loc, vy_loc = 0.0, 0.0
            w_cmd = _clamp(w_cmd, -w_max, w_max)
        else:
            w_cmd = _clamp(w_cmd, -0.5 * w_max, 0.5 * w_max)
            trans_budget = max(0.0, 1.0 - MECANUM_OMEGA_BUDGET * (abs(w_cmd) / w_max))
            u_trans = abs(vx_loc) / vx_max + abs(vy_loc) / vy_max
            if u_trans > trans_budget and u_trans > 1e-9:
                scale = trans_budget / u_trans
                vx_loc *= scale
                vy_loc *= scale

    z_unit = np.array([0.0, 0.0, 1.0])
    for i, s_i in enumerate(MECANUM_SIGNS):
        prefix = f"{name}{i}"
        tire_bid = model.body(f"{prefix}tire").id
        wx_i, wy_i, _ = model.body(f"{prefix}tire").pos
        vx_w = vx_loc - w_cmd * float(wy_i)
        vy_w = vy_loc + w_cmd * float(wx_i)
        # Active traction direction u_act = (1, -s_i, 0)/sqrt(2);
        # active axle e_act = z x u_act = (s_i, 1, 0)/sqrt(2);
        # passive roller direction u_pas = (1, s_i, 0)/sqrt(2);
        # passive axle e_pas = z x u_pas = (-s_i, 1, 0)/sqrt(2).
        v_act_des = (vx_w - s_i * vy_w) * SQRT2_INV
        e_act = np.array([s_i * SQRT2_INV, SQRT2_INV, 0.0])
        e_pas = np.array([-s_i * SQRT2_INV, SQRT2_INV, 0.0])
        r_unit_to_tire = data.xmat[tire_bid].reshape(3, 3).T @ r_unit
        a_tire = r_unit_to_tire @ e_act
        p_tire = r_unit_to_tire @ e_pas
        z_tire = r_unit_to_tire @ z_unit
        dof = int(model.joint(f"{prefix}ball").dofadr[0])
        omega_tire = data.qvel[dof:dof + 3]
        w_act = float(np.dot(omega_tire, a_tire))
        w_pas = float(np.dot(omega_tire, p_tire))
        w_z = float(np.dot(omega_tire, z_tire))
        tau_act = float(np.clip(18.0 * (v_act_des - w_act * wheel_radius), -MECANUM_TORQUE_LIMIT, MECANUM_TORQUE_LIMIT))
        tau_pas = -0.02 * w_pas
        tau_z = -0.15 * w_z
        data.qfrc_applied[dof:dof + 3] = tau_act * a_tire + tau_pas * p_tire + tau_z * z_tire


def drive_3d_robot(
    model, data, name: str, spec: ConceptRobotSpec, vel_cmd, tgt_yaw: float, yaw: float,
    ctx: dict, *, enabled: bool = True, wheel_radius: float = WHEEL_RADIUS,
) -> None:
    """Dispatch Tier-2 MuJoCo drive control for ``swerve``/``other``, ``differential``/``tank``, or ``mecanum``."""
    yaw_rate = max(-spec.rot_rad_s, min(spec.rot_rad_s, 3.0 * heading_error(tgt_yaw, yaw)))
    d_kind = resolved_drive_kind(spec)
    if d_kind == "differential":
        exp_yaw, d_goal = ctx.get("drive_hint", {}).get(name, (False, None))
        differential_drive_3d(
            model, data, name, spec, vel_cmd, tgt_yaw,
            enabled=enabled, explicit_yaw=exp_yaw, dist_to_goal=d_goal, wheel_radius=wheel_radius,
        )
    elif d_kind == "mecanum":
        ctx.setdefault("mecanum_cmds", {})[name] = (vel_cmd, yaw_rate, enabled, spec)
        mecanum_drive_3d(model, data, name, vel_cmd, yaw_rate, spec=spec, enabled=enabled, wheel_radius=wheel_radius)
    else:
        swerve_drive_3d(model, data, name, vel_cmd, yaw_rate, wheel_radius=wheel_radius)
