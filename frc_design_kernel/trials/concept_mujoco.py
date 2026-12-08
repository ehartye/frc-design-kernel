"""Tier 2 Native 3D MuJoCo concept-match simulator with ``game_model`` Referee parity.

Lazily imports MuJoCo via ``.mujoco_run.engine()`` and NumPy only inside runtime
functions so the base package remains usable without the ``[mujoco]`` extra.
"""

from dataclasses import replace
from math import atan2, cos, degrees, hypot, pi, sin, sqrt
import random
import time
from xml.etree.ElementTree import Element, SubElement, tostring

from game_model.answers import answers
from game_model.geometry_types import GeometryKind
from game_model.referee import Referee
from game_model.vocab import Alliance

from .ai_observation import build_tactical_observation, step_robot_decision, update_pin_timers
from .concept_field import floor_support_key, initial_fms_assertions, resolve_piece_specs
from .concept_season_env import derive_field_bounds_xy
from .concept_geometry import add_field_and_stock_xml, build_world_viewer_meshes
from .concept_spec import (
    GRAVITY,
    ConceptMatchScenario,
    ConceptRobotSpec,
    RobotEntry,
    TimeBuckets,
    face_angle,
    face_normal,
    follow_corridor_waypoints,
    heading_error,
    solve_ballistic_lead,
    summarize_match_outcome,
)
from .driver_profile import DriverRuntime
from .mujoco_run import engine as mujoco_engine
from .rest_observer import RosterRestObserver
from .role_types import RoleState
from .traffic import AgentState, StuckState

WHEEL_RADIUS = 0.0508


def _vec(values) -> str:
    return " ".join(f"{float(v):.6g}" for v in values)


def _hopper_slots(spec: ConceptRobotSpec) -> list[tuple[float, float, float]]:
    slots, ux, uy = [], max(0.16, spec.frame_x_m - 0.22), max(0.16, spec.frame_y_m - 0.22)
    cx, cy, layer = max(1, int(ux / 0.145)), max(1, int(uy / 0.145)), 0
    while len(slots) < spec.capacity:
        z = 0.21 + layer * 0.135
        xs = [(-0.5 * ux + 0.07) + i * (ux - 0.14) / (cx - 1) for i in range(cx)] if cx > 1 else [0.0]
        ys = [(-0.5 * uy + 0.07) + j * (uy - 0.14) / (cy - 1) for j in range(cy)] if cy > 1 else [0.0]
        for x in xs:
            for y in ys:
                slots.append((x, y, z))
                if len(slots) >= spec.capacity:
                    return slots
        layer += 1
    return slots


def _append_ports_and_swerve(unit, motors, entry: RobotEntry, top_local: float) -> None:
    name, spec = entry.id, entry.spec
    fx, fy = spec.frame_x_m, spec.frame_y_m
    for idx, inp in enumerate(spec.inputs):
        nx, ny = face_normal(inp.face)
        in_w = min(inp.width_m, fy - 0.04 if abs(nx) > 0.5 else fx - 0.04)
        suf = "" if idx == 0 else f"_{idx}"
        ib = SubElement(unit, "body", name=f"{name}_intake{suf}", pos=_vec((nx * (fx / 2.0 - 0.0395), ny * (fy / 2.0 - 0.0395), 0.12)))
        SubElement(ib, "joint", name=f"{name}_intake_ext{suf}", type="slide", axis=_vec((nx, ny, 0.0)),
                   limited="true", range=_vec((0.0, max(0.01, inp.extension_m))), damping="22", armature="0.02")
        SubElement(ib, "geom", name=f"{name}_intake_box{suf}", type="box", pos="0 0 0",
                   size=_vec((0.0375 if abs(nx) > 0.5 else in_w / 2.0, in_w / 2.0 if abs(nx) > 0.5 else 0.0375, 0.055)),
                   mass="0.55", contype="2", conaffinity="1")
        SubElement(motors, "position", name=f"{name}_intake_act{suf}", joint=f"{name}_intake_ext{suf}",
                   kp="500", kv="28", ctrllimited="true", ctrlrange=_vec((0.0, max(0.01, inp.extension_m))), forcelimited="true", forcerange="-220 220")
    onx, ony = face_normal(spec.output.face)
    shoot_z = min(top_local - 0.035, max(0.24, spec.output.release_height_m - WHEEL_RADIUS - 0.05))
    if spec.output.has_turret:
        tb = SubElement(unit, "body", name=f"{name}_turret", pos=_vec((0.0, 0.0, shoot_z)))
        SubElement(tb, "joint", name=f"{name}_turret_yaw", type="hinge", axis="0 0 1", limited="true",
                   range=_vec((spec.output.turret_min_rad, spec.output.turret_max_rad)), damping="1.4", armature="0.02")
        SubElement(tb, "geom", name=f"{name}_shooter", type="box", pos=_vec((onx * 0.08, ony * 0.08, 0.0)), size="0.11 0.10 0.052", mass="0.65")
        SubElement(motors, "position", name=f"{name}_turret_act", joint=f"{name}_turret_yaw", kp="48", kv="2.8",
                   ctrllimited="true", ctrlrange=_vec((spec.output.turret_min_rad, spec.output.turret_max_rad)), forcelimited="true", forcerange="-35 35")
    else:
        SubElement(unit, "geom", name=f"{name}_shooter", type="box",
                   pos=_vec((onx * (fx / 2.0 - 0.09), ony * (fy / 2.0 - 0.09), shoot_z)), size="0.08 0.11 0.055", mass="0.45")
    if spec.endgame.enabled:
        mast = SubElement(unit, "body", name=f"{name}_mast", pos="0.18 0.0 0.50")
        SubElement(mast, "joint", name=f"{name}_lift", type="slide", axis="0 0 1", range="-0.43 0.192", damping="80", armature="0.10", limited="true")
        SubElement(mast, "inertial", pos="0 0 0", mass="1.8", diaginertia="0.012 0.015 0.018")
        hook = SubElement(mast, "body", name=f"{name}_hook", pos="0 0 0")
        SubElement(hook, "joint", name=f"{name}_reach", type="slide", axis="1 0 0", range="0 0.39", damping="28", armature="0.035", limited="true")
        SubElement(hook, "geom", type="box", name=f"{name}_hookpad", pos="0.010 0 0.012", size="0.068 0.14 0.008", mass="0.30")
        SubElement(hook, "geom", type="box", name=f"{name}_hooklip", pos="0.069 0 -0.010", size="0.009 0.14 0.020", mass="0.12")
        SubElement(motors, "position", name=f"{name}_lift_act", joint=f"{name}_lift", kp="18000", kv="160", ctrllimited="true", ctrlrange="-0.43 0.192", forcelimited="true", forcerange="-4200 4200")
        SubElement(motors, "position", name=f"{name}_reach_act", joint=f"{name}_reach", kp="9000", kv="90", ctrllimited="true", ctrlrange="0 0.39", forcelimited="true", forcerange="-2400 2400")
    wx, wy = max(0.16, fx / 2.0 - 0.075), max(0.16, fy / 2.0 - 0.075)
    for i, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        p = f"{name}{i}"
        st_b = SubElement(unit, "body", name=f"{p}module", pos=_vec((sx * wx, sy * wy, 0.0)))
        SubElement(st_b, "joint", name=f"{p}azimuth", axis="0 0 1", damping="0.04", armature="0.012")
        SubElement(st_b, "inertial", pos="0 0 0", mass="0.65", diaginertia="0.0005 0.0005 0.0005")
        wh_b = SubElement(st_b, "body", name=f"{p}tire")
        SubElement(wh_b, "joint", name=f"{p}spin", axis="0 1 0", damping="0.025", armature="0.008")
        SubElement(wh_b, "geom", name=f"{p}tire", type="cylinder", euler="90 0 0", size=f"{WHEEL_RADIUS} 0.025", mass="1.1")
        SubElement(motors, "position", name=f"{p}angle", joint=f"{p}azimuth", kp="11", kv="0.5", forcelimited="true", forcerange="-3.5 3.5", ctrllimited="true", ctrlrange="-12.57 12.57")
        SubElement(motors, "motor", name=f"{p}torque", joint=f"{p}spin", ctrlrange="-5.5 5.5", ctrllimited="true")


def add_concept_bot_xml(world, motors, xml, entry: RobotEntry) -> None:
    """Append 3D chassis, bumpers, hopper, ports, climber, swerve modules and contact exclusions."""
    name, spec = entry.id, entry.spec
    fx, fy, bm = spec.frame_x_m, spec.frame_y_m, spec.bumper_m
    unit = SubElement(world, "body", name=name, pos=_vec((entry.start_xy[0], entry.start_xy[1], WHEEL_RADIUS + 0.0005)), euler=_vec((0.0, 0.0, degrees(entry.start_yaw_rad))))
    SubElement(unit, "freejoint", name=f"{name}_free")
    SubElement(unit, "geom", name=f"{name}_chassis", type="box", pos="0 0 .120", size=_vec((fx / 2.0, fy / 2.0, 0.058)), mass=f"{max(12.0, spec.mass_kg - 10.5):.3f}")
    for idx, sign in enumerate((-1.0, 1.0)):
        SubElement(unit, "geom", name=f"{name}_bumper{idx}", type="box", pos=_vec((sign * (fx / 2.0 + bm / 2.0), 0.0, 0.055)), size=_vec((bm / 2.0, fy / 2.0 + bm, 0.050)), mass="0.65")
        SubElement(unit, "geom", name=f"{name}_side{idx}", type="box", pos=_vec((0.0, sign * (fy / 2.0 + bm / 2.0), 0.055)), size=_vec((fx / 2.0, bm / 2.0, 0.050)), mass="0.65")
    top_local = max(0.24, spec.stowed_height_m - WHEEL_RADIUS - 0.0005)
    wall_h = max(0.06, top_local - 0.18)
    for idx, sign in enumerate((-1.0, 1.0)):
        SubElement(unit, "geom", name=f"{name}_hopper_y{idx}", type="box", pos=_vec((0.0, sign * (fy / 2.0 - 0.018), 0.18 + wall_h / 2.0)), size=_vec((fx / 2.0 - 0.01, 0.018, wall_h / 2.0)), mass="0.25")
        SubElement(unit, "geom", name=f"{name}_hopper_x{idx}", type="box", pos=_vec((sign * (fx / 2.0 - 0.018), 0.0, 0.18 + wall_h / 2.0)), size=_vec((0.018, fy / 2.0 - 0.036, wall_h / 2.0)), mass="0.25")
    _append_ports_and_swerve(unit, motors, entry, top_local)
    contact_el = xml.find("contact") or SubElement(xml, "contact")
    for i in range(4):
        SubElement(contact_el, "exclude", body1=name, body2=f"{name}{i}tire")
        for idx in range(len(spec.inputs)):
            SubElement(contact_el, "exclude", body1=f"{name}_intake{'' if idx == 0 else f'_{idx}'}", body2=f"{name}{i}tire")
    if spec.output.has_turret:
        SubElement(contact_el, "exclude", body1=name, body2=f"{name}_turret")
    if spec.endgame.enabled:
        SubElement(contact_el, "exclude", body1=name, body2=f"{name}_hook")
        eq_el = xml.find("equality") or SubElement(xml, "equality")
        SubElement(eq_el, "connect", name=f"{name}_rung_snap", body1=f"{name}_hook", anchor="0.025 0 0.0", active="false", solref="0.005 1.0", solimp="0.99 0.999 0.0001")
        SubElement(eq_el, "weld", name=f"{name}_rung_hold", body1="world", body2=name, active="false", solref="0.004 1.0", solimp="0.99 0.999 0.0001")


def build_concept_match_xml(field, scenario: ConceptMatchScenario, step_dt: float = 0.004, season=None) -> str:
    """Build a complete 3D MuJoCo MJCF model from ``game_model`` field items and ``scenario``."""
    xml = Element("mujoco", model=scenario.id)
    SubElement(xml, "compiler", angle="degree")
    SubElement(xml, "option", timestep=f"{step_dt:.6g}", gravity=f"0 0 -{GRAVITY}", integrator="implicitfast")
    world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
    p_specs = resolve_piece_specs(season, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.piece_specs) if season is not None else {}
    add_field_and_stock_xml(xml, world, field, scenario, p_specs)
    for entry in scenario.robots:
        add_concept_bot_xml(world, motors, xml, entry)
    return tostring(xml, encoding="unicode")


def swerve_drive(model, data, name: str, wanted_xy, yaw_rate: float = 0.0) -> None:
    """Drive one robot's 4 swerve azimuth and wheel-spin actuators in MuJoCo."""
    import numpy as np

    unit = model.body(name).id
    local = data.xmat[unit].reshape(3, 3).T @ np.array([float(wanted_xy[0]), float(wanted_xy[1]), 0.0])
    for i in range(4):
        prefix = f"{name}{i}"
        x, y, _ = model.body(f"{prefix}module").pos
        at = float(data.qpos[model.joint(f"{prefix}azimuth").qposadr[0]])
        vx, vy = local[0] - yaw_rate * y, local[1] + yaw_rate * x
        speed = hypot(vx, vy)
        angle = heading_error(atan2(vy, vx), at) if speed > 0.005 else 0.0
        if abs(angle) > pi / 2.0:
            angle, speed = heading_error(angle + pi, 0.0), -speed
        data.ctrl[model.actuator(f"{prefix}angle").id] = at + angle
        wheel = model.joint(f"{prefix}spin").dofadr[0]
        data.ctrl[model.actuator(f"{prefix}torque").id] = float(np.clip(6.0 * (speed * max(0.0, cos(angle)) - data.qvel[wheel] * WHEEL_RADIUS), -5.5, 5.5))


class OpeningPassageWatcher:
    """Season-neutral 3D opening passage detector driven by a ``game_model`` OPENING item."""

    def __init__(self, field, opening_key: str, sensor_key: str, piece_radius_m: float):
        import numpy as np

        self.opening_key, self.sensor_key, self.radius = opening_key, sensor_key, piece_radius_m
        parts = opening_key.split()
        alliance = Alliance[parts[1].upper()] if len(parts) > 1 and parts[1].upper() in Alliance.__members__ else None
        geo = field.item(parts[0], alliance, int(parts[2]) if len(parts) > 2 else 1)
        self.outline = np.array(geo.outline, dtype=float)
        self.height, self.center, self.normal = float(self.outline[0, 2]), np.mean(self.outline, axis=0), np.array(geo.through, dtype=float)
        self.edges = np.roll(self.outline, -1, axis=0) - self.outline
        self.edge_len = np.linalg.norm(self.edges, axis=1)
        self.tracked: dict[int, dict] = {}

    def register(self, body_id: int, piece_id: str, robot_id: str, pos) -> None:
        self.tracked[body_id] = {"piece": piece_id, "robot": robot_id, "prev": pos.copy(), "entry": None}

    def step(self, t: float, data) -> list[dict]:
        import numpy as np

        events, done = [], []
        for bid, st in self.tracked.items():
            pos, prior = data.xpos[bid].copy(), st["prev"]
            st["prev"] = pos
            if st["entry"] is None and prior[2] > self.height >= pos[2]:
                on_p = prior + ((prior[2] - self.height) / max(prior[2] - pos[2], 1e-9)) * (pos - prior)
                signed = (np.cross(self.edges, on_p - self.outline) @ self.normal) / self.edge_len
                if max(float(signed.min()), -float(signed.max())) >= -self.radius:
                    st["entry"] = {"key": self.opening_key, "at": round(t, 4)}
                    events.append({**st["entry"], "piece": st["piece"], "robot": st["robot"], "direction": "FORWARD"})
                    if self.sensor_key:
                        events.append({"key": self.sensor_key, "at": round(t, 4), "piece": st["piece"], "robot": st["robot"], "direction": "FORWARD", "entry": dict(st["entry"])})
                    done.append(bid)
            elif pos[2] < 0.14 and hypot(pos[0] - self.center[0], pos[1] - self.center[1]) > 1.6:
                done.append(bid)
        for bid in done:
            self.tracked.pop(bid, None)
        return events


class ConceptPortDriver:
    """Newton-3rd-law intake, hopper weight reaction, ballistic shooter and climber driver."""

    def __init__(self, entry: RobotEntry, model, stock_bodies: dict[int, str], watcher: OpeningPassageWatcher | None,
                 piece_radius_m: float, piece_mass_kg: float, seed: int = 1, rung_ends_m=None):
        self.entry, self.name, self.spec = entry, entry.id, entry.spec
        self.root = model.body(self.name).id
        self.root_dof = model.jnt_dofadr[model.body_jntadr[self.root]]
        self.stock, self.watcher, self.radius, self.piece_mass, self.rung_ends_m = stock_bodies, watcher, piece_radius_m, piece_mass_kg, rung_ends_m
        self.rng, self.slots = random.Random(seed + sum(ord(c) for c in self.name) * 31), _hopper_slots(self.spec)
        self.held, self.held_since, self.dwell = [], {}, {}
        self.last_shot_s, self.climb_started_s, self.latched_s, self.snapped = -10.0, None, None, False
        self.captured_log, self.released_log = [], []
        self.intake_ports = [
            (inp, model.actuator(f"{self.name}_intake_act{'' if i == 0 else f'_{i}'}").id,
             model.joint(f"{self.name}_intake_ext{'' if i == 0 else f'_{i}'}").qposadr[0])
            for i, inp in enumerate(self.spec.inputs)
        ]
        self.has_turret, self.has_climber = self.spec.output.has_turret, self.spec.endgame.enabled
        if self.has_turret:
            self.turret_act = model.actuator(f"{self.name}_turret_act").id
            self.turret_jnt = model.joint(f"{self.name}_turret_yaw").qposadr[0]
        if self.has_climber:
            self.lift_act, self.reach_act = model.actuator(f"{self.name}_lift_act").id, model.actuator(f"{self.name}_reach_act").id
            self.lift_jnt, self.hook_body = model.joint(f"{self.name}_lift").qposadr[0], model.body(f"{self.name}_hook").id
            self.snap_eq, self.hold_eq = model.equality(f"{self.name}_rung_snap").id, model.equality(f"{self.name}_rung_hold").id

    def set_intake(self, data, deployed: bool, enabled: bool) -> None:
        for idx, (inp, act_id, _) in enumerate(self.intake_ports):
            data.ctrl[act_id] = inp.extension_m if (deployed and enabled and idx == 0) else 0.0

    def step_turret(self, data, enabled: bool, target_xy) -> None:
        if not self.has_turret or not enabled:
            return
        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        rel = heading_error(atan2(float(target_xy[1]) - float(origin[1]), float(target_xy[0]) - float(origin[0])), yaw + face_angle(self.spec.output.face))
        data.ctrl[self.turret_act] = max(self.spec.output.turret_min_rad, min(self.spec.output.turret_max_rad, rel))

    def try_capture(self, now: float, dt: float, model, data, enabled: bool, active: bool, excluded: set[int]) -> None:
        if not (enabled and active) or len(self.held) >= self.spec.capacity:
            self.dwell.clear()
            return
        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        inp = self.spec.intake
        nx, ny = face_normal(inp.face)
        mouth = origin + rot @ [nx * (self.spec.frame_x_m / 2.0 + inp.extension_m), ny * (self.spec.frame_y_m / 2.0 + inp.extension_m), self.radius]
        for bid, pid in self.stock.items():
            if bid in excluded or bid in self.held or data.xpos[bid][2] > 0.30:
                continue
            if hypot(data.xpos[bid][0] - mouth[0], data.xpos[bid][1] - mouth[1]) > 0.32:
                self.dwell.pop(bid, None)
                continue
            self.dwell[bid] = self.dwell.get(bid, 0.0) + dt
            if self.dwell[bid] >= max(0.06, 0.45 * inp.seconds_per_piece):
                self.held.append(bid)
                self.held_since[bid] = now
                self.dwell.pop(bid, None)
                gid = model.body_geomadr[bid]
                model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
                self.captured_log.append({"t": round(now, 4), "robot": self.name, "piece": pid})
                if len(self.held) >= self.spec.capacity:
                    break

    def hold_in_hopper(self, mj, model, data) -> None:
        import numpy as np

        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        base_vel, reaction, zero_t = data.qvel[self.root_dof:self.root_dof + 3], np.array([0.0, 0.0, -self.piece_mass * GRAVITY]), np.zeros(3)
        for idx, bid in enumerate(self.held):
            world_pt = origin + rot @ np.array(self.slots[min(idx, len(self.slots) - 1)])
            qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
            data.qpos[qadr:qadr + 3], data.qvel[dadr:dadr + 3], data.qvel[dadr + 3:dadr + 6] = world_pt, base_vel, 0.0
            mj.mj_applyFT(model, data, reaction, zero_t, world_pt, self.root, data.qfrc_applied)

    def try_shoot(self, mj, now: float, dt: float, model, data, enabled: bool, ready: bool, target_xyz, accuracy_scale: float = 1.0, aim_jitter_rad: float = 0.0) -> None:
        import numpy as np

        if not (enabled and ready) or not self.held or now - self.last_shot_s < self.spec.output.seconds_per_piece:
            return
        bid = self.held[0]
        if now - self.held_since[bid] < self.spec.transfer_s:
            return
        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        ang = face_angle(self.spec.output.face) + (float(data.qpos[self.turret_jnt]) if self.has_turret else 0.0)
        muzzle = origin + rot @ np.array([cos(ang) * 0.24, sin(ang) * 0.24, max(0.24, self.spec.output.release_height_m - WHEEL_RADIUS)])
        c_vel = data.qvel[self.root_dof:self.root_dof + 2]
        sol = solve_ballistic_lead(muzzle, target_xyz, self.spec.output, c_vel if self.spec.output.fires_while_moving else None)
        if sol is None:
            return
        vel, fl_s = np.array(sol[0], dtype=float), sol[1]
        eff_acc = min(1.0, (self.spec.output.moving_success_fraction if (self.spec.output.fires_while_moving and hypot(float(c_vel[0]), float(c_vel[1])) > 0.25) else self.spec.output.success_fraction) * accuracy_scale)
        if eff_acc < 0.995 or aim_jitter_rad > 0.0:
            spread = max(0.0, 1.0 - eff_acc) * 0.16 + aim_jitter_rad
            ca, sa, ds = cos(self.rng.gauss(0.0, spread * 0.75)), sin(self.rng.gauss(0.0, spread * 0.75)), 1.0 + self.rng.gauss(0.0, spread * 0.45)
            vel = np.array([ds * (ca * vel[0] - sa * vel[1]), ds * (sa * vel[0] + ca * vel[1]), ds * vel[2]])
        self.held.pop(0)
        self.held_since.pop(bid, None)
        gid = model.body_geomadr[bid]
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
        qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
        data.qpos[qadr:qadr + 3], data.qvel[dadr:dadr + 3], data.qvel[dadr + 3:dadr + 6] = muzzle, vel, 0.0
        recoil = -self.piece_mass * vel / max(dt, 1e-4)
        mj.mj_applyFT(model, data, recoil * min(1.0, 120.0 / max(float(np.linalg.norm(recoil)), 1e-9)), np.zeros(3), muzzle, self.root, data.qfrc_applied)
        if self.watcher is not None:
            self.watcher.register(bid, self.stock[bid], self.name, muzzle)
        self.last_shot_s = now
        self.released_log.append({"t": round(now, 4), "robot": self.name, "piece": self.stock[bid], "flightS": fl_s, "kind": "shot"})

    def step_climber(self, now: float, model, data, enabled: bool, climbing: bool) -> None:
        import numpy as np

        if not self.has_climber or self.latched_s is not None:
            return
        if not enabled or not climbing:
            data.ctrl[self.lift_act] = data.ctrl[self.reach_act] = 0.0
            return
        self.climb_started_s = now if self.climb_started_s is None else self.climb_started_s
        at = now - self.climb_started_s
        if not self.snapped and at >= 0.45 and self.rung_ends_m is not None:
            rx, rz = 0.5 * (self.rung_ends_m[0][0] + self.rung_ends_m[1][0]), 0.5 * (self.rung_ends_m[0][2] + self.rung_ends_m[1][2])
            htip = data.xpos[self.hook_body] + data.xmat[self.hook_body].reshape(3, 3) @ np.array([0.025, 0.0, 0.0])
            if abs(float(htip[0]) - rx) < 0.08 and abs(float(htip[2]) - rz) < 0.11:
                model.eq_data[self.snap_eq, 3:6] = [rx, float(htip[1]), rz + 0.015]
                data.eq_active[self.snap_eq], self.snapped = 1, True
        data.ctrl[self.lift_act] = 0.185 * float(np.clip(at / 0.55, 0.0, 1.0)) - 0.595 * float(np.clip((at - 1.15) / 0.85, 0.0, 1.0))
        data.ctrl[self.reach_act] = 0.35 * float(np.clip((at - 0.55) / 0.45, 0.0, 1.0)) - 0.12 * float(np.clip((at - 1.35) / 0.55, 0.0, 1.0))
        if at >= min(2.15, self.spec.endgame.climb_s) and float(data.xpos[self.root][2]) > 0.08:
            model.eq_data[self.hold_eq, 0:3] = 0.0
            model.eq_data[self.hold_eq, 3:6] = data.xpos[self.root]
            model.eq_data[self.hold_eq, 6:10] = data.xquat[self.root]
            data.eq_active[self.hold_eq], self.latched_s = 1, now


def extract_viewer_meshes(model, data) -> list[dict]:
    """Extract static and dynamic primitive geoms from a compiled MuJoCo model."""
    return [
        {"name": model.geom(g).name or f"geom_{g}", "body": model.body(int(model.geom_bodyid[g])).name or "world",
         "type": int(model.geom_type[g]), "size": [round(float(v), 4) for v in model.geom_size[g]],
         "pos": [round(float(v), 4) for v in data.geom_xpos[g]]}
        for g in range(model.ngeom) if int(model.geom_type[g]) != 0
    ]


def _build_3d_snapshot(scenario: ConceptMatchScenario, data, drivers: dict, stock_bodies: dict, stock_bids: list, t_now: float, events: list, floor_key: str | None = None) -> dict:
    r_dict, held_owner = {}, {}
    for e in scenario.robots:
        drv = drivers[e.id]
        in_ext = float(data.qpos[drv.intake_ports[0][2]])
        lf_ext = max(0.0, float(data.qpos[drv.lift_jnt])) if drv.has_climber else 0.0
        origin, rot = data.xpos[drv.root], data.xmat[drv.root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        hx, hy = e.spec.frame_x_m / 2.0 + e.spec.bumper_m, e.spec.frame_y_m / 2.0 + e.spec.bumper_m
        c, s = cos(yaw), sin(yaw)
        px, py, pz = float(origin[0]), float(origin[1]), max(0.0, float(origin[2]) - WHEEL_RADIUS)
        xf = lambda cs: [[px + c * cx - s * cy, py + s * cx + c * cy] for cx, cy in cs]
        uh = e.spec.stowed_height_m + lf_ext
        rp = {"plan": xf(((-hx, -hy), (hx + in_ext, -hy), (hx + in_ext, hy), (-hx, hy))), "band": [pz, pz + uh], "upright_height_m": uh}
        bp = {"plan": xf(((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))), "band": [pz + 0.056, pz + 0.156], "upright_height_m": 0.10}
        eg_list = scenario.alliance_endgame_targets(e.alliance)
        eg = eg_list[0] if eg_list else None
        if drv.latched_s is not None and eg is not None:
            touches = [{"part": "ROBOT", "other": eg.key, "kind": "SUPPORT"}]
        elif floor_key is not None and pz < 0.06:
            touches = [{"part": "ROBOT", "other": floor_key, "kind": "SUPPORT"}]
        else:
            touches = []
        r_dict[e.id] = {"alliance": e.alliance, "slot": e.slot, "parts": {"ROBOT": rp, "BUMPERS": bp}, "touches": touches}
        for bid in drv.held:
            held_owner[stock_bodies[bid]] = e.id
    pieces = {
        s.piece_id: ({"kind": s.kind, "at": [round(float(v), 4) for v in data.xpos[bid]], "holder": held_owner[s.piece_id], "borne_by": held_owner[s.piece_id]}
                     if s.piece_id in held_owner else {"kind": s.kind, "at": [round(float(v), 4) for v in data.xpos[bid]]})
        for s, bid in zip(scenario.stock, stock_bids)
    }
    snap = {"t": round(t_now, 9), "robots": r_dict, "pieces": pieces}
    if events:
        snap["events"] = events
    return snap


def _step_3d_robots(
    mj, model, data, scenario: ConceptMatchScenario, ctx: dict, stock_bodies: dict, stock_bids: list,
    t: float, sample_dt: float, auto_end: float, match_end: float, phase_ctrl: str, enabled: bool, window_fn,
) -> None:
    drivers = ctx["drivers"]
    all_held = {b for d in drivers.values() for b in d.held}
    all_held_idx = {i for i, b in enumerate(stock_bids) if b in all_held}
    stock_xyz = [(float(data.xpos[b][0]), float(data.xpos[b][1]), float(data.xpos[b][2])) for b in stock_bids]
    pos_map = {e.id: (float(data.xpos[drivers[e.id].root][0]), float(data.xpos[drivers[e.id].root][1])) for e in scenario.robots}
    update_pin_timers(scenario.robots, pos_map, sample_dt, ctx["pin_timers"])
    claimed = {"BLUE": set(), "RED": set()}
    agents = {
        e.id: AgentState(
            e.id, pos_map[e.id][0], pos_map[e.id][1], float(data.qvel[drivers[e.id].root_dof]),
            float(data.qvel[drivers[e.id].root_dof + 1]),
            priority=(1 if ctx["ai_decs"][e.id] and ctx["ai_decs"][e.id].action == "hold_corridor" else 0),
            corridor_yield=e.driver.corridor_yield,
        )
        for e in scenario.robots
    }
    held_counts = {e.id: len(drivers[e.id].held) for e in scenario.robots}
    act_map = {e.id: (ctx["ai_decs"][e.id].action if ctx["ai_decs"][e.id] else "stop") for e in scenario.robots}
    for e in scenario.robots:
        drv, rot = drivers[e.id], data.xmat[drivers[e.id].root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        ctx["peak_pitch"][e.id] = max(ctx["peak_pitch"][e.id], degrees(atan2(sqrt(float(rot[2, 0]) ** 2 + float(rot[2, 1]) ** 2), max(1e-6, float(rot[2, 2])))))
        dec, d_counts = ctx["ai_decs"][e.id], {"double_commit": 0, "hesitation": 0}
        if dec is None or t + 1e-9 >= dec.wake_s or not enabled:
            obs, _, planned, _, _ = build_tactical_observation(
                e, scenario, t=t, auto_end=auto_end, match_end=match_end, phase_ctrl=phase_ctrl,
                enabled=enabled, pos=pos_map[e.id], vel=(agents[e.id].vx_mps, agents[e.id].vy_mps), yaw=yaw,
                odo=0.0, env=ctx["envelopes"][e.id], held_ids=tuple(stock_bodies[b] for b in drv.held),
                latched=drv.latched_s is not None, stock_xyz=stock_xyz, all_held_idx=all_held_idx,
                in_flight_idx=set(), claimed=claimed[e.alliance], agents_now=agents, held_counts=held_counts,
                active_actions=act_map, pin_timers=ctx["pin_timers"], scores=ctx["scores"],
                alliance_signals=ctx["signals"][e.alliance], window_fn=window_fn,
            )
            ctx["ai_states"][e.id], dec, ctx["paths"][e.id], d_counts = step_robot_decision(
                e, scenario, ctx["ai_states"][e.id], obs, ctx["driver_rt"][e.id], claimed[e.alliance],
                planned, ctx["envelopes"][e.id], agents, ctx["signals"][e.alliance],
            )
            ctx["ai_decs"][e.id] = dec
        if dec.goal_id and dec.action in ("drive_to_stock", "collect"):
            claimed[e.alliance].add(dec.goal_id)
        vel_cmd, tgt_yaw, _, ctx["stucks"][e.id], esc = follow_corridor_waypoints(
            agents[e.id], yaw, ctx["paths"][e.id], dec.target_yaw, e.spec.top_speed_mps,
            [a for k, a in agents.items() if k != e.id], t, ctx["stucks"][e.id], scenario.static_obstacles, scenario.bounds_xy,
        )
        sf = scenario.graph.speed_factor_at(pos_map[e.id], ctx["envelopes"][e.id], margin_m=scenario.clearance_margin_m)
        if sf < 0.999:
            vel_cmd = (vel_cmd[0] * sf, vel_cmd[1] * sf)
        if not enabled or dec.action in ("stop", "deliver", "climb", "stage_for_window"):
            vel_cmd, tgt_yaw = (0.0, 0.0), (dec.target_yaw if dec.target_yaw is not None else yaw)
        swerve_drive(model, data, e.id, vel_cmd, max(-e.spec.rot_rad_s, min(e.spec.rot_rad_s, 3.0 * heading_error(tgt_yaw, yaw))))
        drv.set_intake(data, dec.intake_deployed or (scenario.force_illegal_extension and t >= 0.8), enabled)
        ctx["peak_ext"][e.id] = max(ctx["peak_ext"][e.id], float(data.qpos[drv.intake_ports[0][2]]))
        if drv.has_climber:
            ctx["peak_height"][e.id] = max(ctx["peak_height"][e.id], e.spec.stowed_height_m + max(0.0, float(data.qpos[drv.lift_jnt])))
        drv.try_capture(t, sample_dt, model, data, enabled, dec.action in ("collect", "drive_to_stock"), all_held)
        al_targets = scenario.alliance_scoring_targets(e.alliance)
        if al_targets:
            drv.step_turret(data, enabled, al_targets[0].center_xyz[:2])
            drv.try_shoot(mj, t, sample_dt, model, data, enabled, dec.action == "deliver", al_targets[0].center_xyz, scenario.accuracy_scale, e.driver.aim_jitter_rad)
        drv.step_climber(t, model, data, enabled, dec.action == "climb")
        ctx["tracker"].step(
            e.id, sample_dt, enabled, drv.latched_s is not None, dec.action, escaped=esc,
            double_commit=d_counts["double_commit"], hesitation=d_counts["hesitation"],
            pin_reset=(dec.fault_tag == "pin-reset"), corridor_block=(dec.fault_tag == "corridor-deny"),
        )


def run_mujoco_concept_match(
    season, field, scenario: ConceptMatchScenario, seconds: float | None = None, step_dt: float = 0.004,
    sample_dt: float = 0.10, *, save_frames: bool = True, verify_replay: bool = False,
) -> dict:
    """Run a Tier-2 Native 3D MuJoCo concept match verified against native ``game_model.Referee``."""
    if field is not None and scenario.bounds_xy == (-8.0, 8.0, -3.8, 3.8):
        scenario = replace(scenario, bounds_xy=derive_field_bounds_xy(field, scenario.bounds_xy))
    mj, t0, is_solo = mujoco_engine(), time.monotonic(), len(scenario.robots) == 1
    model = mj.MjModel.from_xml_string(build_concept_match_xml(field, scenario, step_dt, season=season))
    data = mj.MjData(model)
    mj.mj_forward(model, data)
    referee = (Referee(season, field).begin_rehearsal(scenario.robots[0].alliance, scenario.robots[0].slot, scenario.match_level, scenario.physical_events)
               if is_solo else Referee(season, field).begin(scenario.match_level, scenario.physical_events))
    schedule = referee.observation_schedule()
    sched_times = set(schedule["times"])
    lead_states = sorted({lead["state"] for r in schedule["readings"] for lead in r.get("credit_leads", ())})
    tie_breaks = {s: random.Random(scenario.field_seed).choice(("BLUE", "RED")) for s in lead_states}
    credit_state, active_windows = (lead_states[0] if lead_states else None), []
    phases = answers(season)["clock"]["phases"]
    auto_end = next((p["end"]["si"] for p in phases if p["control"] == "AUTONOMOUS"), 0.0)
    match_end = float(phases[-1]["end"]["si"])
    duration_s = max(match_end, float(schedule["horizon"])) if seconds is None else float(seconds)
    rest_obs = RosterRestObserver(season, schedule, is_solo)

    stock_bodies = {model.body(f"piece_{s.piece_id}").id: s.piece_id for s in scenario.stock}
    stock_bids = [model.body(f"piece_{s.piece_id}").id for s in scenario.stock]
    watchers = {
        al: OpeningPassageWatcher(field, tgts[0].opening_key, tgts[0].sensor_key, scenario.piece_radius_m)
        for al in ("BLUE", "RED") if (tgts := scenario.alliance_scoring_targets(al)) and tgts[0].opening_key
    }
    floor_key = floor_support_key(season, field)
    init_states = initial_fms_assertions(season, field)
    drivers = {
        e.id: ConceptPortDriver(
            e, model, stock_bodies, watchers.get(e.alliance), scenario.piece_radius_m, scenario.piece_mass_kg,
            scenario.field_seed,
            scenario.alliance_endgame_targets(e.alliance)[0].ends_xyz if scenario.alliance_endgame_targets(e.alliance) else None,
        )
        for e in scenario.robots
    }
    ctx = {
        "drivers": drivers, "envelopes": {e.id: e.spec.to_envelope() for e in scenario.robots},
        "ai_states": {e.id: RoleState() for e in scenario.robots}, "ai_decs": {e.id: None for e in scenario.robots},
        "driver_rt": {e.id: DriverRuntime() for e in scenario.robots}, "pin_timers": {}, "signals": {"BLUE": {}, "RED": {}},
        "paths": {e.id: [] for e in scenario.robots}, "stucks": {e.id: StuckState() for e in scenario.robots},
        "scores": {"BLUE": 0.0, "RED": 0.0}, "peak_pitch": {e.id: 0.0 for e in scenario.robots},
        "peak_height": {e.id: e.spec.stowed_height_m for e in scenario.robots}, "peak_ext": {e.id: 0.0 for e in scenario.robots},
        "tracker": TimeBuckets([e.id for e in scenario.robots]),
    }
    native_frames, live_violations, visual_frames, ai_frames = [], [], [], []

    def window_fn(alliance: str, now: float):
        if now < auto_end or not credit_state:
            return True, 0.0
        if referee.forecast_event_credit(credit_state, alliance, now + 2.2)["readings"][0]["eligible"] is True:
            return True, 0.0
        return False, next((w["start"] - now for w in active_windows if w.get("alliance") == alliance and w["start"] > now), None)

    substeps, total_samples, pending_events = max(1, round(sample_dt / step_dt)), round(duration_s / sample_dt), []
    for idx in range(total_samples + 1):
        t = round(idx * sample_dt, 9)
        phase = next((p for p in phases if p["start"]["si"] <= t < p["end"]["si"]), phases[-1])
        enabled = phase["control"] != "NO_CONTROL" and t < match_end
        resting = rest_obs.observe_3d(t, sample_dt, scenario, data, drivers) if idx > 0 else None
        if idx in (0, total_samples) or t in sched_times or pending_events or resting:
            snap = _build_3d_snapshot(scenario, data, drivers, stock_bodies, stock_bids, t, pending_events, floor_key)
            if resting:
                snap["resting_robots"] = resting
            if not native_frames and init_states:
                snap["states"] = init_states
            if not native_frames and tie_breaks:
                snap["tie_breaks"] = dict(tie_breaks)
            reply = referee.step(snap)
            native_frames.append(snap)
            pending_events = []
            for rd in reply["readings"]:
                if credit_state and any(l["state"] == credit_state for l in rd.get("credit_leads", ())):
                    active_windows = referee.active_credit_windows(credit_state)["readings"][0]["windows"]
                live_violations.extend({"t": round(t, 4), **v} for v in rd.get("violations", ()))
        _step_3d_robots(mj, model, data, scenario, ctx, stock_bodies, stock_bids, t, sample_dt, auto_end, match_end, phase["control"], enabled, window_fn)
        if save_frames:
            visual_frames.append({"t": round(t, 4), "robotPoses": {e.id: [round(float(v), 4) for v in (*data.xpos[drivers[e.id].root], *data.xquat[drivers[e.id].root])] for e in scenario.robots}, "centersM": [[round(float(v), 4) for v in data.xpos[b]] for b in stock_bids]})
            ai_frames.append({"t": round(t, 4), "robots": {e.id: {"action": ctx["ai_decs"][e.id].action if ctx["ai_decs"][e.id] else "stop", "module": ctx["ai_decs"][e.id].module if ctx["ai_decs"][e.id] else "", "goal": ctx["ai_decs"][e.id].goal_id if ctx["ai_decs"][e.id] else None, "reason": ctx["ai_decs"][e.id].reason if ctx["ai_decs"][e.id] else "", "driver": e.driver.id, "fault": ctx["ai_decs"][e.id].fault_tag if ctx["ai_decs"][e.id] else None, "heldCount": len(drivers[e.id].held), "capacity": e.spec.capacity, "latched": drivers[e.id].latched_s is not None, "pathXY": [[round(x, 3), round(y, 3)] for x, y in ctx["paths"][e.id]]} for e in scenario.robots}})
        if idx < total_samples:
            for sub in range(substeps):
                data.qfrc_applied[:] = 0.0
                for drv in drivers.values():
                    drv.hold_in_hopper(mj, model, data)
                mj.mj_step(model, data)
                t_sub = round(t + (sub + 1) * step_dt, 6)
                for w in watchers.values():
                    pending_events.extend(w.step(t_sub, data))

    live_outcome = referee.end()
    if verify_replay:
        replay = (Referee(season, field, running=False).run_rehearsal(native_frames, scenario.robots[0].alliance, scenario.robots[0].slot, scenario.match_level, scenario.physical_events)
                  if is_solo else Referee(season, field, running=False).run(native_frames, scenario.match_level, scenario.physical_events))
        if live_outcome != replay:
            raise AssertionError("MuJoCo live referee and independent replay disagreed")
    stats = {"peak_pitch": ctx["peak_pitch"], "peak_height": ctx["peak_height"], "peak_ext": ctx["peak_ext"],
             "captured": {e.id: drivers[e.id].captured_log for e in scenario.robots}, "released": {e.id: drivers[e.id].released_log for e in scenario.robots},
             "latched": {e.id: drivers[e.id].latched_s for e in scenario.robots}}
    p_specs = resolve_piece_specs(season, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.piece_specs)
    boundary = [[round(float(p[0]), 4), round(float(p[1]), 4)] for p in getattr(field, "boundary", ())] if field is not None else []
    out = {"scenarioId": scenario.id, "title": scenario.title, "scope": scenario.scope, "stepS": sample_dt, "durationS": duration_s,
           "independentNativeReplay": verify_replay, "modelVersion": live_outcome["model_version"], "activeCreditWindows": active_windows,
           "fieldBoundary": boundary,
           "pieceShapes": {k: {"shape": v.shape, "radiusM": round(v.radius_m, 4), "heightM": round(v.height_m, 4)} for k, v in p_specs.items()},
           "stockKinds": [s.kind for s in scenario.stock],
           "summary": summarize_match_outcome("physics3d", live_outcome, scenario, time.monotonic() - t0, stats, ctx["tracker"]),
           "restObservation": rest_obs.summary(),
           "liveViolations": live_violations, "nativeOutcome": live_outcome, "frames": visual_frames, "aiFrames": ai_frames}
    if save_frames:
        out["viewerMeshes"] = build_world_viewer_meshes(field) + [m for m in extract_viewer_meshes(model, data) if m.get("body") != "world"]
    return out
