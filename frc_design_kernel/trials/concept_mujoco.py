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
from game_model.referee import Referee

from .ai_observation import build_tactical_observation, step_robot_decision, update_pin_timers
from .ai_targets import desired_port_yaw
from .concept_collision import prepare_polygon_obstacles
from .concept_field import (
    FmsStoreTracker,
    PlacementLedger,
    build_field_area_classifier,
    extract_launch_zone_guards,
    extract_static_obstacles,
    floor_support_key,
    initial_fms_assertions,
    resolve_piece_specs,
)
from .concept_geometry import add_field_and_stock_xml, build_world_viewer_meshes, extract_polygon_obstacles
from .concept_human_transport import compute_human_frame_poses
from .concept_stations import extract_human_mannequins
from .concept_mujoco_ports import (
    WHEEL_RADIUS,
    ConceptPortDriver,
    OpeningPassageWatcher,
    _hopper_slots,
    build_3d_stock_list,
    hold_resting_and_parked,
    step_3d_staffed_supplies,
)
from .concept_season_env import derive_field_bounds_xy, hydrate_scoring_target_openings
from .concept_spec import (
    GRAVITY,
    ConceptMatchScenario,
    RobotEntry,
    TimeBuckets,
    face_normal,
    follow_corridor_waypoints,
    heading_error,
    summarize_match_outcome,
)
from .driver_profile import DriverRuntime
from .match_qc import evaluate_match_qc
from .mujoco_run import engine as mujoco_engine
from .rest_observer import RosterRestObserver
from .role_types import RoleState
from .traffic import AgentState, StuckState

__all__ = [
    "WHEEL_RADIUS",
    "ConceptPortDriver",
    "OpeningPassageWatcher",
    "_hopper_slots",
    "add_concept_bot_xml",
    "build_concept_match_xml",
    "extract_viewer_meshes",
    "run_mujoco_concept_match",
    "swerve_drive",
]


def _vec(values) -> str:
    return " ".join(f"{float(v):.6g}" for v in values)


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
        SubElement(ib, "geom", name=f"{name}_intake_box{suf}", type="capsule", euler=("90 0 0" if abs(nx) > 0.5 else "0 90 0"),
                   pos="0 0 0.005", size=_vec((0.042, max(0.03, in_w / 2.0 - 0.042))), mass="0.55", contype="3", conaffinity="3")
        SubElement(motors, "position", name=f"{name}_intake_act{suf}", joint=f"{name}_intake_ext{suf}",
                   kp="500", kv="28", ctrllimited="true", ctrlrange=_vec((0.0, max(0.01, inp.extension_m))), forcelimited="true", forcerange="-220 220")
    onx, ony = face_normal(spec.output.face)
    shoot_z = min(top_local - 0.035, max(0.24, spec.output.release_height_m - WHEEL_RADIUS - 0.05))
    if spec.output.has_turret:
        tb = SubElement(unit, "body", name=f"{name}_turret", pos=_vec((0.0, 0.0, shoot_z)))
        SubElement(tb, "joint", name=f"{name}_turret_yaw", type="hinge", axis="0 0 1", limited="true",
                   range=_vec((degrees(spec.output.turret_min_rad), degrees(spec.output.turret_max_rad))), damping="1.4", armature="0.02")
        SubElement(tb, "geom", name=f"{name}_shooter", type="box", pos=_vec((onx * 0.08, ony * 0.08, 0.0)), size="0.11 0.10 0.052", mass="0.65", contype="0", conaffinity="0")
        SubElement(motors, "position", name=f"{name}_turret_act", joint=f"{name}_turret_yaw", kp="85", kv="4.5",
                   ctrllimited="true", ctrlrange=_vec((spec.output.turret_min_rad, spec.output.turret_max_rad)), forcelimited="true", forcerange="-45 45")
    else:
        SubElement(unit, "geom", name=f"{name}_shooter", type="box",
                   pos=_vec((onx * (fx / 2.0 - 0.09), ony * (fy / 2.0 - 0.09), shoot_z)), size="0.08 0.11 0.055", mass="0.45", contype="0", conaffinity="0")
    if spec.endgame.enabled:
        mast = SubElement(unit, "body", name=f"{name}_mast", pos="0.18 0.0 0.50")
        SubElement(mast, "joint", name=f"{name}_lift", type="slide", axis="0 0 1", range="-0.43 0.192", damping="80", armature="0.10", limited="true")
        SubElement(mast, "inertial", pos="0 0 0", mass="1.8", diaginertia="0.012 0.015 0.018")
        hook = SubElement(mast, "body", name=f"{name}_hook", pos="0 0 0")
        SubElement(hook, "joint", name=f"{name}_reach", type="slide", axis="1 0 0", range="0 0.39", damping="28", armature="0.035", limited="true")
        SubElement(hook, "geom", type="box", name=f"{name}_hookpad", pos="0.010 0 0.012", size="0.068 0.14 0.008", mass="0.30", contype="0", conaffinity="0")
        SubElement(hook, "geom", type="box", name=f"{name}_hooklip", pos="0.069 0 -0.010", size="0.009 0.14 0.020", mass="0.12", contype="0", conaffinity="0")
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
        SubElement(wh_b, "geom", name=f"{p}tire", type="cylinder", euler="90 0 0", size=f"{WHEEL_RADIUS} 0.025", mass="1.1", contype="4", conaffinity="4")
        SubElement(motors, "position", name=f"{p}angle", joint=f"{p}azimuth", kp="14", kv="0.7", forcelimited="true", forcerange="-6.5 6.5", ctrllimited="true", ctrlrange="-12.57 12.57")
        SubElement(motors, "motor", name=f"{p}torque", joint=f"{p}spin", ctrlrange="-8.5 8.5", ctrllimited="true")


def add_concept_bot_xml(world, motors, xml, entry: RobotEntry) -> None:
    """Append 3D chassis, bumpers, hopper, ports, climber, swerve modules and contact exclusions."""
    name, spec = entry.id, entry.spec
    fx, fy, bm = spec.frame_x_m, spec.frame_y_m, spec.bumper_m
    unit = SubElement(world, "body", name=name, pos=_vec((entry.start_xy[0], entry.start_xy[1], WHEEL_RADIUS + 0.0005)), euler=_vec((0.0, 0.0, degrees(entry.start_yaw_rad))))
    SubElement(unit, "freejoint", name=f"{name}_free")
    clr_local = max(0.008, min(0.10, getattr(spec, "ground_clearance_m", 0.085) - WHEEL_RADIUS))
    chas_z = max(0.120, clr_local + 0.058)
    SubElement(unit, "geom", name=f"{name}_chassis", type="box", pos=_vec((0.0, 0.0, chas_z)), size=_vec((fx / 2.0, fy / 2.0, 0.058)), mass=f"{max(12.0, spec.mass_kg - 10.5):.3f}", contype="2", conaffinity="2")
    rb = min(0.045, max(0.025, bm / 2.0))
    span_y, span_x = max(0.04, fy / 2.0 + bm - rb), max(0.04, fx / 2.0 + bm - rb)
    for tier, bz in enumerate((clr_local + rb, clr_local + 0.100 - rb)):
        for idx, sign in enumerate((-1.0, 1.0)):
            SubElement(unit, "geom", name=f"{name}_bumper{idx}_{tier}", type="capsule", euler="90 0 0", pos=_vec((sign * (fx / 2.0 + bm - rb), 0.0, bz)), size=_vec((rb, span_y)), mass="0.325", contype="3", conaffinity="3")
            SubElement(unit, "geom", name=f"{name}_side{idx}_{tier}", type="capsule", euler="0 90 0", pos=_vec((0.0, sign * (fy / 2.0 + bm - rb), bz)), size=_vec((rb, span_x)), mass="0.325", contype="3", conaffinity="3")
    top_local = max(0.24, spec.stowed_height_m - WHEEL_RADIUS - 0.0005)
    wall_h = max(0.06, top_local - 0.18)
    for idx, sign in enumerate((-1.0, 1.0)):
        SubElement(unit, "geom", name=f"{name}_hopper_y{idx}", type="box", pos=_vec((0.0, sign * (fy / 2.0 - 0.018), 0.18 + wall_h / 2.0)), size=_vec((fx / 2.0 - 0.01, 0.018, wall_h / 2.0)), mass="0.25", contype="0", conaffinity="0")
        SubElement(unit, "geom", name=f"{name}_hopper_x{idx}", type="box", pos=_vec((sign * (fx / 2.0 - 0.018), 0.0, 0.18 + wall_h / 2.0)), size=_vec((0.018, fy / 2.0 - 0.036, wall_h / 2.0)), mass="0.25", contype="0", conaffinity="0")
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


def build_concept_match_xml(field, scenario: ConceptMatchScenario, step_dt: float = 0.004, season=None, all_stock=None) -> str:
    """Build a complete 3D MuJoCo MJCF model from ``game_model`` field items and ``scenario``."""
    xml = Element("mujoco", model=scenario.id)
    SubElement(xml, "compiler", angle="degree")
    SubElement(xml, "option", timestep=f"{step_dt:.6g}", gravity=f"0 0 -{GRAVITY}", integrator="implicitfast")
    world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
    p_specs = resolve_piece_specs(season, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.piece_specs) if season is not None else {}
    add_field_and_stock_xml(xml, world, field, scenario, p_specs, all_stock=all_stock)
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
        data.ctrl[model.actuator(f"{prefix}torque").id] = float(np.clip(14.0 * (speed * max(0.0, cos(angle)) - data.qvel[wheel] * WHEEL_RADIUS), -8.5, 8.5))


def extract_viewer_meshes(model, data) -> list[dict]:
    """Extract static and dynamic primitive geoms from a compiled MuJoCo model."""
    return [
        {"name": model.geom(g).name or f"geom_{g}", "body": model.body(int(model.geom_bodyid[g])).name or "world",
         "type": int(model.geom_type[g]), "size": [round(float(v), 4) for v in model.geom_size[g]],
         "pos": [round(float(v), 4) for v in data.geom_xpos[g]]}
        for g in range(model.ngeom) if int(model.geom_type[g]) != 0
    ]


def _build_3d_snapshot(scenario: ConceptMatchScenario, data, ctx: dict, stock_bodies: dict, stock_bids: list, t_now: float, events: list, states: list, floor_key: str | None = None) -> dict:
    r_dict, held_owner, drivers = {}, {}, ctx["drivers"]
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
        eg_key = drv.latched_key or (eg_list[0].key if eg_list else None)
        if drv.latched_s is not None and eg_key is not None:
            touches = [{"part": "ROBOT", "other": eg_key, "kind": "SUPPORT"}]
        elif floor_key is not None and pz < 0.06:
            touches = [{"part": "ROBOT", "other": floor_key, "kind": "SUPPORT"}]
        else:
            touches = []
        r_dict[e.id] = {"alliance": e.alliance, "slot": e.slot, "parts": {"ROBOT": rp, "BUMPERS": bp}, "touches": touches}
        for bid in drv.held:
            held_owner[stock_bodies[bid]] = e.id
    pieces: dict[str, dict] = {}
    placed_sup = ctx["placements"].piece_support
    for i, (s, bid) in enumerate(zip(ctx["all_stock"], stock_bids)):
        if i in ctx["inactive_idx"]:
            if s.piece_id in placed_sup:
                pieces[s.piece_id] = {"kind": s.kind, "at": [round(float(v), 4) for v in data.xpos[bid]], "touches": [{"other": placed_sup[s.piece_id], "kind": "SUPPORT"}]}
            continue
        if s.piece_id in held_owner:
            pieces[s.piece_id] = {"kind": s.kind, "at": [round(float(v), 4) for v in data.xpos[bid]], "holder": held_owner[s.piece_id], "borne_by": held_owner[s.piece_id]}
        else:
            pieces[s.piece_id] = {"kind": s.kind, "at": [round(float(v), 4) for v in data.xpos[bid]]}
    snap: dict = {"t": round(t_now, 9), "robots": r_dict, "pieces": pieces}
    if events:
        snap["events"] = events
    if states:
        snap["states"] = states
    return snap


def _is_waiting_at_slot(dec, coords: dict, pos: tuple[float, float]) -> bool:
    return (
        dec.action == "collect"
        and str(dec.goal_id or "").startswith("station:")
        and dec.goal_id in coords
        and hypot(coords[dec.goal_id][0] - pos[0], coords[dec.goal_id][1] - pos[1]) <= 0.28
    )


def _step_3d_robots(
    mj, model, data, scenario: ConceptMatchScenario, ctx: dict, stock_bodies: dict, stock_bids: list,
    t: float, sample_dt: float, auto_end: float, match_end: float, phase_ctrl: str, enabled: bool, window_fn,
) -> tuple[bool, list[dict], list[dict]]:
    drivers, placed_any, place_events, place_states = ctx["drivers"], False, [], []
    all_held = {b for d in drivers.values() for b in d.held}
    all_held_idx = {i for i, b in enumerate(stock_bids) if b in all_held}
    inactive_bids = {stock_bids[i] for i in ctx["inactive_idx"]}
    stock_xyz = [(float(data.xpos[b][0]), float(data.xpos[b][1]), float(data.xpos[b][2])) for b in stock_bids]
    pos_map = {e.id: (float(data.xpos[drivers[e.id].root][0]), float(data.xpos[drivers[e.id].root][1])) for e in scenario.robots}
    update_pin_timers(scenario.robots, pos_map, sample_dt, ctx["pin_timers"])
    claimed = {"BLUE": set(), "RED": set()}
    agents = {
        e.id: AgentState(
            e.id, pos_map[e.id][0], pos_map[e.id][1], float(data.qvel[drivers[e.id].root_dof]),
            float(data.qvel[drivers[e.id].root_dof + 1]),
            radius_m=0.5 * hypot(e.spec.bumper_x_m, e.spec.bumper_y_m),
            priority=(1 if ctx["ai_decs"][e.id] and ctx["ai_decs"][e.id].action == "hold_corridor" else 0),
            corridor_yield=e.driver.corridor_yield,
        )
        for e in scenario.robots
    }
    held_counts = {e.id: len(drivers[e.id].held) for e in scenario.robots}
    act_map = {e.id: (ctx["ai_decs"][e.id].action if ctx["ai_decs"][e.id] else "stop") for e in scenario.robots}
    latched_ids = {r.id for r in scenario.robots if drivers[r.id].latched_s is not None}
    for e in scenario.robots:
        drv, rot = drivers[e.id], data.xmat[drivers[e.id].root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        prev_xy = ctx["prev_pos"][e.id]
        ctx["odo"][e.id] += hypot(pos_map[e.id][0] - prev_xy[0], pos_map[e.id][1] - prev_xy[1])
        ctx["prev_pos"][e.id] = pos_map[e.id]
        ctx["peak_pitch"][e.id] = max(ctx["peak_pitch"][e.id], degrees(atan2(sqrt(float(rot[2, 0]) ** 2 + float(rot[2, 1]) ** 2), max(1e-6, float(rot[2, 2])))))
        dec, d_counts = ctx["ai_decs"][e.id], {"double_commit": 0, "hesitation": 0}
        if dec is None or t + 1e-9 >= dec.wake_s or not enabled or ctx["replan"][e.id]:
            cool_keys = {k for k, u in ctx["ai_states"][e.id].cooldowns if t < u}
            p_goals = {ctx["ai_decs"][r.id].goal_id for r in scenario.robots if r.id != e.id and r.alliance == e.alliance and ctx["ai_decs"][r.id] and ctx["ai_decs"][r.id].goal_id}
            obs, coords, planned, _, meta = build_tactical_observation(
                e, scenario, t=t, auto_end=auto_end, match_end=match_end, phase_ctrl=phase_ctrl,
                enabled=enabled, pos=pos_map[e.id], vel=(agents[e.id].vx_mps, agents[e.id].vy_mps), yaw=yaw,
                odo=ctx["odo"][e.id], env=ctx["envelopes"][e.id], held_ids=tuple(stock_bodies[b] for b in drv.held),
                latched=drv.latched_s is not None, stock_xyz=stock_xyz, all_held_idx=all_held_idx,
                in_flight_idx=set(), claimed=claimed[e.alliance], agents_now=agents, held_counts=held_counts,
                active_actions=act_map, pin_timers=ctx["pin_timers"], scores=ctx["scores"],
                alliance_signals=ctx["signals"][e.alliance], window_fn=window_fn,
                occupied_targets=ctx["placements"].occupied, inactive_idx=ctx["inactive_idx"],
                launch_guards=ctx["launch_guards"], stock_seeds=ctx["all_stock"],
                cooling_keys=cool_keys, partner_goals=p_goals, prepared_obs=ctx["prepared_obs"],
                store_priority_fn=lambda ok, al: ctx["fms_tracker"].store_priority_delta(ok, al, phase_ctrl),
                supply_queues=ctx["supply_queues"],
                climbing_active=drv.snapped,
                latched_ids=latched_ids,
            )
            ctx["meta"][e.id] = meta
            ctx["coords"][e.id] = coords
            ctx["ai_states"][e.id], dec, ctx["paths"][e.id], d_counts = step_robot_decision(
                e, scenario, ctx["ai_states"][e.id], obs, ctx["driver_rt"][e.id], claimed[e.alliance],
                planned, ctx["envelopes"][e.id], agents, ctx["signals"][e.alliance],
            )
            ctx["ai_decs"][e.id] = dec
            ctx["replan"][e.id] = False
        if dec.goal_id and dec.action in ("drive_to_stock", "collect"):
            claimed[e.alliance].add(dec.goal_id)
        while len(ctx["paths"][e.id]) > 1 and hypot(ctx["paths"][e.id][0][0] - pos_map[e.id][0], ctx["paths"][e.id][0][1] - pos_map[e.id][1]) < 0.35:
            ctx["paths"][e.id].pop(0)
        meta = ctx["meta"].get(e.id, {})
        al_targets = scenario.alliance_scoring_targets(e.alliance)
        tgt = meta.get("score_target") or (al_targets[0] if al_targets else None)
        out_p = meta.get("output_port") or e.spec.output
        des_yaw = desired_port_yaw(e, pos_map[e.id], yaw, dec, ctx["coords"].get(e.id, {}), tgt, out_p, meta.get("endgame_yaw"), meta.get("station_yaws"))
        p_rem = ctx["paths"][e.id]
        stop_here = (
            not enabled or dec.action in ("stop", "climb", "stage_for_window", "ferry_release")
            or _is_waiting_at_slot(dec, ctx["coords"].get(e.id, {}), pos_map[e.id])
            or (dec.action == "deliver" and (
                not out_p.fires_while_moving or not p_rem
                or (len(p_rem) == 1 and hypot(p_rem[0][0] - pos_map[e.id][0], p_rem[0][1] - pos_map[e.id][1]) <= 0.25)
            ))
        )
        if stop_here:
            ctx["stucks"][e.id] = StuckState(pos_map[e.id][0], pos_map[e.id][1], t)
            vel_cmd, tgt_yaw, esc = (0.0, 0.0), (des_yaw if des_yaw is not None else yaw), False
        else:
            cap_v = min(e.spec.top_speed_mps, max(0.6, out_p.moving_max_speed_mps * 0.85)) if (dec.action == "deliver" and out_p.fires_while_moving) else e.spec.top_speed_mps
            vel_cmd, tgt_yaw, _, ctx["stucks"][e.id], esc = follow_corridor_waypoints(
                agents[e.id], yaw, ctx["paths"][e.id], des_yaw, cap_v,
                [a for k, a in agents.items() if k != e.id], t, ctx["stucks"][e.id], ctx["obstacles"], scenario.bounds_xy,
            )
            sf = scenario.graph.speed_factor_at(pos_map[e.id], ctx["envelopes"][e.id], margin_m=scenario.clearance_margin_m)
            if sf < 0.999:
                vel_cmd = (vel_cmd[0] * sf, vel_cmd[1] * sf)
        swerve_drive(model, data, e.id, vel_cmd, max(-e.spec.rot_rad_s, min(e.spec.rot_rad_s, 3.0 * heading_error(tgt_yaw, yaw))))
        drv.set_intake(data, dec.intake_deployed or (scenario.force_illegal_extension and t >= 0.8), enabled)
        ctx["peak_ext"][e.id] = max(ctx["peak_ext"][e.id], float(data.qpos[drv.intake_ports[0][2]]))
        if drv.has_climber:
            ctx["peak_height"][e.id] = max(ctx["peak_height"][e.id], e.spec.stowed_height_m + max(0.0, float(data.qpos[drv.lift_jnt])))
        drv.try_capture(t, sample_dt, model, data, enabled, dec.action in ("collect", "drive_to_stock"), all_held, inactive_bids)
        if tgt is not None:
            drv.step_turret(data, enabled, tgt, out_p)
        d_flags = drv.try_deliver(
            mj, t, sample_dt, model, data, enabled, dec.action == "deliver", tgt, out_p,
            scenario.accuracy_scale, e.driver.aim_jitter_rad, ctx["inactive_idx"], ctx["bid_to_idx"],
        )
        if dec.action == "ferry_release":
            ferry_tgt = next((x for x in al_targets if x.ferry_xy is not None), None)
            if ferry_tgt is not None:
                drv.try_ferry(mj, t, sample_dt, model, data, enabled, True, ferry_tgt.ferry_xy, out_p)
        placed_any |= d_flags["placed"]
        place_events.extend(d_flags["events"])
        place_states.extend(d_flags["states"])
        ctx["replan"][e.id] |= esc or d_flags["no_solution"] or d_flags["launch_zone_refusal"]
        drv.step_climber(t, model, data, enabled, dec.action == "climb", endgame_target=meta.get("endgame_target"))
        ctx["tracker"].step(
            e.id, sample_dt, enabled, drv.latched_s is not None, dec.action, escaped=esc,
            double_commit=d_counts["double_commit"], hesitation=d_counts["hesitation"],
            pin_reset=(dec.fault_tag == "pin-reset"), corridor_block=(dec.fault_tag == "corridor-deny"),
            no_solution=d_flags["no_solution"], launch_zone_refusal=d_flags["launch_zone_refusal"],
        )
    _append_3d_qc_sample(scenario, ctx, pos_map, stock_bids, t, enabled, window_fn)
    return placed_any, place_events, place_states


def _append_3d_qc_sample(scenario: ConceptMatchScenario, ctx: dict, pos_map: dict, stock_bids: list[int], t: float, enabled: bool, window_fn) -> None:
    if t - ctx["last_qc_t"] < 0.25 - 1e-9:
        return
    ctx["last_qc_t"] = t
    drivers = ctx["drivers"]
    active_free = max(0, len(stock_bids) - len(ctx["inactive_idx"]) - sum(len(drivers[r.id].held) for r in scenario.robots))
    ctx["qc_samples"].append({
        "t": round(t, 3), "enabled": enabled, "pos": dict(pos_map),
        "window_open": {"BLUE": window_fn("BLUE", t)[0], "RED": window_fn("RED", t)[0]},
        "actions": {r.id: (ctx["ai_decs"][r.id].action if ctx["ai_decs"][r.id] else "stop") for r in scenario.robots},
        "modules": {r.id: (ctx["ai_decs"][r.id].module if ctx["ai_decs"][r.id] else "") for r in scenario.robots},
        "latched": {r.id: (drivers[r.id].latched_s is not None) for r in scenario.robots},
        "held": {r.id: len(drivers[r.id].held) for r in scenario.robots},
        "active_stock": active_free,
    })


def _init_3d_context(season, field, scenario: ConceptMatchScenario, model, all_stock, inactive_idx, supply_queues) -> tuple[dict, dict, list[int], dict[str, OpeningPassageWatcher]]:
    polygons = extract_polygon_obstacles(field) if scenario.use_field_obstacles and field is not None else ()
    if polygons and not scenario.graph.solid_polygons:
        scenario.graph.solid_polygons = polygons
    obstacles = scenario.static_obstacles or (
        extract_static_obstacles(field, bounds_xy=scenario.bounds_xy) if scenario.use_field_obstacles and field is not None else ()
    )
    placements = PlacementLedger(season, field)
    for al in ("BLUE", "RED"):
        for tgt in scenario.alliance_scoring_targets(al):
            if tgt.mode == "place":
                placements.validate_support(tgt.support_key)
    launch_guards = extract_launch_zone_guards(season, field)
    stock_bids = [model.body(f"piece_{s.piece_id}").id for s in all_stock]
    stock_bodies = {bid: s.piece_id for bid, s in zip(stock_bids, all_stock)}
    stock_seeds = {bid: s for bid, s in zip(stock_bids, all_stock)}
    by_pid = {s.piece_id: bid for bid, s in zip(stock_bids, all_stock)}
    bid_to_idx = {bid: i for i, bid in enumerate(stock_bids)}
    for i in inactive_idx:
        gid = model.body_geomadr[stock_bids[i]]
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
    boundary_xy = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ())) if field is not None else ()
    watchers: dict[str, OpeningPassageWatcher] = {}
    for al in ("BLUE", "RED"):
        for tgt in scenario.alliance_scoring_targets(al):
            if tgt.opening_key and tgt.opening_key not in watchers:
                watchers[tgt.opening_key] = OpeningPassageWatcher(
                    field, tgt.opening_key, tgt.sensor_key, scenario.piece_radius_m,
                    after_score=tgt.resolved_after_score, return_x_m=tgt.return_x_m,
                    return_y_band_m=tgt.return_y_band_m, alliance=al, seed=scenario.field_seed,
                    polygons=polygons, boundary=boundary_xy,
                )
    drivers = {
        e.id: ConceptPortDriver(
            e, model, stock_bodies, watchers, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.field_seed,
            scenario.alliance_endgame_targets(e.alliance)[0].ends_xyz if scenario.alliance_endgame_targets(e.alliance) else None,
            stock_seeds=stock_seeds, placements=placements, launch_guards=launch_guards,
        )
        for e in scenario.robots
    }
    for drv in drivers.values():
        drv.apply_preloads(model, by_pid, inactive_idx, bid_to_idx)
    ctx = {
        "drivers": drivers, "envelopes": {e.id: e.spec.to_envelope() for e in scenario.robots},
        "ai_states": {e.id: RoleState() for e in scenario.robots}, "ai_decs": {e.id: None for e in scenario.robots},
        "driver_rt": {e.id: DriverRuntime() for e in scenario.robots}, "pin_timers": {}, "signals": {"BLUE": {}, "RED": {}},
        "paths": {e.id: [] for e in scenario.robots}, "stucks": {e.id: StuckState() for e in scenario.robots},
        "odo": {e.id: 0.0 for e in scenario.robots}, "prev_pos": {e.id: e.start_xy for e in scenario.robots},
        "replan": {e.id: False for e in scenario.robots}, "coords": {e.id: {} for e in scenario.robots},
        "prepared_obs": prepare_polygon_obstacles(polygons), "qc_samples": [], "last_qc_t": -1.0,
        "meta": {}, "scores": {"BLUE": 0.0, "RED": 0.0}, "peak_pitch": {e.id: 0.0 for e in scenario.robots},
        "peak_height": {e.id: e.spec.stowed_height_m for e in scenario.robots}, "peak_ext": {e.id: 0.0 for e in scenario.robots},
        "tracker": TimeBuckets([e.id for e in scenario.robots]), "all_stock": all_stock, "inactive_idx": inactive_idx,
        "rack_poses": {i: s.at_xyz for i, s in enumerate(all_stock) if i in inactive_idx and s.at_xyz[2] > 0.0},
        "supply_map": {s.supply_id: s for s in scenario.staffed_supplies},
        "human_carries": [], "human_walks": [], "tray_clears": [], "tray_history": {}, "worker_returns": {},
        "mannequins": extract_human_mannequins(season, field, scenario.robots) if field is not None else [],
        "supply_queues": supply_queues, "supply_next": {s.supply_id: 0.0 for s in scenario.staffed_supplies},
        "bid_to_idx": bid_to_idx, "obstacles": obstacles, "placements": placements, "launch_guards": launch_guards,
        "fms_tracker": FmsStoreTracker(season, scenario.match_level), "rng": random.Random(scenario.field_seed),
    }
    return ctx, stock_bodies, stock_bids, watchers


def _build_3d_visual_frame(
    t: float, scenario: ConceptMatchScenario, data, drivers: dict, stock_bids: list[int],
    non_sphere_mask: list[bool], ctx: dict | None = None, phase_ctrl: str = "DRIVER_OPERATED",
) -> dict:
    v_frame: dict = {
        "t": round(t, 4),
        "robotPoses": {e.id: [round(float(v), 4) for v in (*data.xpos[drivers[e.id].root], *data.xquat[drivers[e.id].root])] for e in scenario.robots},
        "centersM": [[round(float(v), 4) for v in data.xpos[b]] for b in stock_bids],
    }
    if any(non_sphere_mask):
        p_quats = {
            str(i): [round(float(v), 4) for v in data.xquat[b]]
            for i, b in enumerate(stock_bids)
            if non_sphere_mask[i] and float(data.xpos[b][2]) >= -0.5
        }
        if p_quats:
            v_frame["pieceQuats"] = p_quats
    if ctx and ctx.get("mannequins"):
        hp = compute_human_frame_poses(ctx["mannequins"], scenario, ctx, t, phase_ctrl)
        if hp:
            v_frame["humanPoses"] = hp
    return v_frame


def run_mujoco_concept_match(
    season, field, scenario: ConceptMatchScenario, seconds: float | None = None, step_dt: float = 0.004,
    sample_dt: float = 0.10, *, save_frames: bool = True, verify_replay: bool = False,
) -> dict:
    """Run a Tier-2 Native 3D MuJoCo concept match verified against native ``game_model.Referee``."""
    if field is not None and scenario.bounds_xy == (-8.0, 8.0, -3.8, 3.8):
        scenario = replace(scenario, bounds_xy=derive_field_bounds_xy(field, scenario.bounds_xy))
    if field is not None:
        scenario = hydrate_scoring_target_openings(field, scenario, season=season)
    if scenario.area_classifier is None and field is not None:
        known_areas = (
            {a for r in scenario.robots for a in r.policy.areas}
            | {s.area for s in scenario.stock if s.area and "staging" not in s.area.split(" ", 1)[0].lower()}
            | {sup.area for sup in scenario.staffed_supplies if sup.area}
        )
        classifier = build_field_area_classifier(field, candidate_areas=known_areas or None)
        if classifier is not None:
            scenario = replace(scenario, area_classifier=classifier)
    mj, t0, is_solo = mujoco_engine(), time.monotonic(), len(scenario.robots) == 1
    all_stock, inactive_idx, supply_queues = build_3d_stock_list(scenario)
    model = mj.MjModel.from_xml_string(build_concept_match_xml(field, scenario, step_dt, season=season, all_stock=all_stock))
    data = mj.MjData(model)
    ctx, stock_bodies, stock_bids, watchers = _init_3d_context(season, field, scenario, model, all_stock, inactive_idx, supply_queues)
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
    rest_obs, floor_key, init_states = RosterRestObserver(season, schedule, is_solo), floor_support_key(season, field), initial_fms_assertions(season, field)
    drivers = ctx["drivers"]
    native_frames, live_violations, visual_frames, ai_frames = [], [], [], []

    def window_fn(alliance: str, now: float):
        if now < auto_end or not credit_state:
            return True, 0.0
        if referee.forecast_event_credit(credit_state, alliance, now + 0.65)["readings"][0]["eligible"] is True:
            return True, 0.0
        return False, next((w["start"] - now for w in active_windows if w.get("alliance") == alliance and w.get("eligible", True) and w["start"] > now), None)

    p_specs = resolve_piece_specs(season, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.piece_specs)
    non_sphere_mask = [bool(p_specs.get(s.kind) and p_specs[s.kind].shape != "ball") for s in all_stock]
    substeps, total_samples, pending_events, pending_states = max(1, round(sample_dt / step_dt)), round(duration_s / sample_dt), [], list(init_states)
    placed_dirty = False
    for idx in range(total_samples + 1):
        t = round(idx * sample_dt, 9)
        phase = next((p for p in phases if p["start"]["si"] <= t < p["end"]["si"]), phases[-1])
        enabled = phase["control"] != "NO_CONTROL" and t < match_end
        fms_ev, fms_st = ctx["fms_tracker"].step(t, phase["control"], pending_events)
        pending_events.extend(fms_ev)
        pending_states.extend(fms_st)
        resting = rest_obs.observe_3d(t, sample_dt, scenario, data, drivers) if idx > 0 else None
        if idx in (0, total_samples) or t in sched_times or pending_events or pending_states or resting or placed_dirty:
            snap = _build_3d_snapshot(scenario, data, ctx, stock_bodies, stock_bids, t, pending_events, pending_states, floor_key)
            if resting:
                snap["resting_robots"] = resting
            if not native_frames and tie_breaks:
                snap["tie_breaks"] = dict(tie_breaks)
            reply = referee.step(snap)
            native_frames.append(snap)
            pending_events, pending_states, placed_dirty = [], [], False
            for rd in reply["readings"]:
                if credit_state and any(l["state"] == credit_state for l in rd.get("credit_leads", ())):
                    active_windows = referee.active_credit_windows(credit_state)["readings"][0]["windows"]
                live_violations.extend({"t": round(t, 4), **v} for v in rd.get("violations", ()))
        step_3d_staffed_supplies(scenario, model, data, ctx, stock_bids, t, enabled, phase_ctrl=phase["control"])
        placed_dirty, p_ev, p_st = _step_3d_robots(mj, model, data, scenario, ctx, stock_bodies, stock_bids, t, sample_dt, auto_end, match_end, phase["control"], enabled, window_fn)
        pending_events.extend(p_ev)
        pending_states.extend(p_st)
        if save_frames:
            visual_frames.append(_build_3d_visual_frame(t, scenario, data, drivers, stock_bids, non_sphere_mask, ctx=ctx, phase_ctrl=phase["control"]))
            ai_frames.append({"t": round(t, 4), "robots": {e.id: {"action": ctx["ai_decs"][e.id].action if ctx["ai_decs"][e.id] else "stop", "module": ctx["ai_decs"][e.id].module if ctx["ai_decs"][e.id] else "", "goal": ctx["ai_decs"][e.id].goal_id if ctx["ai_decs"][e.id] else None, "reason": ctx["ai_decs"][e.id].reason if ctx["ai_decs"][e.id] else "", "driver": e.driver.id, "fault": ctx["ai_decs"][e.id].fault_tag if ctx["ai_decs"][e.id] else None, "heldCount": len(drivers[e.id].held), "capacity": e.spec.capacity, "latched": drivers[e.id].latched_s is not None, "pathXY": [[round(x, 3), round(y, 3)] for x, y in ctx["paths"][e.id]]} for e in scenario.robots}})
        if idx < total_samples:
            for sub in range(substeps):
                data.qfrc_applied[:] = 0.0
                for drv in drivers.values():
                    drv.hold_in_hopper(mj, model, data)
                hold_resting_and_parked(model, data, ctx, stock_bids)
                mj.mj_step(model, data)
                t_sub = round(t + (sub + 1) * step_dt, 6)
                for w in watchers.values():
                    pending_events.extend(w.step(t_sub, data, model=model, ctx=ctx))

    live_outcome = referee.end()
    if verify_replay:
        replay = (Referee(season, field, running=False).run_rehearsal(native_frames, scenario.robots[0].alliance, scenario.robots[0].slot, scenario.match_level, scenario.physical_events)
                  if is_solo else Referee(season, field, running=False).run(native_frames, scenario.match_level, scenario.physical_events))
        if live_outcome != replay:
            raise AssertionError("MuJoCo live referee and independent replay disagreed")
    stats = {"peak_pitch": ctx["peak_pitch"], "peak_height": ctx["peak_height"], "peak_ext": ctx["peak_ext"],
             "captured": {e.id: drivers[e.id].captured_log for e in scenario.robots}, "released": {e.id: drivers[e.id].released_log for e in scenario.robots},
             "opening_passages": {e.id: sum(w.entered_counts.get(e.id, 0) for w in watchers.values()) for e in scenario.robots},
             "latched": {e.id: drivers[e.id].latched_s for e in scenario.robots}}
    summary = summarize_match_outcome("physics3d", live_outcome, scenario, time.monotonic() - t0, stats, ctx["tracker"])
    summary["matchQc"] = evaluate_match_qc(
        scenario, summary, ctx["qc_samples"], all_stock,
        captured_log=stats["captured"], released_log=stats["released"], duration_s=duration_s,
    )
    boundary = [[round(float(p[0]), 4), round(float(p[1]), 4)] for p in getattr(field, "boundary", ())] if field is not None else []
    out = {"scenarioId": scenario.id, "title": scenario.title, "scope": scenario.scope, "stepS": sample_dt, "durationS": duration_s,
           "independentNativeReplay": verify_replay, "modelVersion": live_outcome["model_version"], "activeCreditWindows": active_windows,
           "fieldBoundary": boundary,
           "pieceShapes": {k: {"shape": v.shape, "radiusM": round(v.radius_m, 4), "heightM": round(v.height_m, 4)} for k, v in p_specs.items()},
           "stockKinds": [s.kind for s in all_stock],
           "summary": summary,
           "restObservation": rest_obs.summary(),
           "humanMannequins": ctx["mannequins"],
           "liveViolations": live_violations, "nativeOutcome": live_outcome, "frames": visual_frames, "aiFrames": ai_frames}
    if save_frames:
        out["viewerMeshes"] = build_world_viewer_meshes(field) + [m for m in extract_viewer_meshes(model, data) if m.get("body") != "world"]
    return out
