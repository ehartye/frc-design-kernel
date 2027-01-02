"""Tier 2 Native 3D MuJoCo concept-match simulator with ``game_model`` Referee parity.

Lazily imports MuJoCo via ``.mujoco_run.engine()`` and NumPy only inside runtime
functions so the base package remains usable without the ``[mujoco]`` extra.
"""

from math import atan2, cos, degrees, hypot, pi, sin, sqrt
import random
import time

from game_model.answers import answers
from game_model.referee import Referee

from .ai_observation import build_tactical_observation, step_robot_decision, update_pin_timers
from .ai_targets import desired_port_yaw, follow_waypoints_safe
from .concept_drive import differential_drive_3d, drive_3d_robot, mecanum_drive_3d, swerve_drive_3d
from .concept_endgame import active_partner_endgame_xys, dock_steering_agents
from .concept_endgame_dock import consume_start_exit_xy
from .concept_field import initial_fms_assertions, resolve_piece_specs
from .concept_geometry import build_world_viewer_meshes
from .concept_mujoco_contacts import expel_beaching_pieces, extract_mujoco_contacts
from .concept_mujoco_ports import (
    WHEEL_RADIUS,
    ConceptPortDriver,
    OpeningPassageWatcher,
    _hopper_slots,
    build_3d_snapshot,
    build_3d_stock_list,
    compute_concept_hopper_bounds,
    hold_resting_and_parked,
    step_3d_staffed_supplies,
)
from .concept_mujoco_setup import (
    add_concept_bot_xml,
    build_concept_match_xml,
    extract_viewer_meshes,
    init_3d_context,
    prepare_3d_scenario,
)
from .concept_mujoco_watcher import (
    append_3d_qc_sample,
    build_3d_visual_frame,
    collect_watcher_misses,
    prepare_3d_human_snapshot_updates,
    step_pending_banks,
)
from .concept_outcome import build_3d_stats
from .concept_spec import (
    ConceptMatchScenario,
    RobotEntry,
    TimeBuckets,
    heading_error,
    summarize_match_outcome,
)
from .corridor_cache import seg_blocks_shortcut
from .corridor_nav import ramp_approach_speed_cap, segment_crosses_blocked_zone
from .corridor_nav_helpers import advance_waypoints
from .match_qc import evaluate_match_qc
from .mujoco_run import engine as mujoco_engine
from .phase_zones import active_forbidden_rules, clamp_velocity_for_forbidden_zones
from .rest_observer import RosterRestObserver
from .traffic import AgentState, StuckState

__all__ = [
    "WHEEL_RADIUS",
    "ConceptPortDriver",
    "OpeningPassageWatcher",
    "_hopper_slots",
    "add_concept_bot_xml",
    "build_concept_match_xml",
    "compute_concept_hopper_bounds",
    "differential_drive_3d",
    "extract_viewer_meshes",
    "mecanum_drive_3d",
    "run_mujoco_concept_match",
    "swerve_drive",
]


def swerve_drive(model, data, name: str, wanted_xy, yaw_rate: float = 0.0) -> None:
    """Drive one robot's 4 swerve azimuth and wheel-spin actuators in MuJoCo."""
    swerve_drive_3d(model, data, name, wanted_xy, yaw_rate, wheel_radius=WHEEL_RADIUS)


def _is_waiting_at_slot(dec, coords: dict, pos: tuple[float, float]) -> bool:
    return (
        dec.action == "collect"
        and str(dec.goal_id or "").startswith("station:")
        and dec.goal_id in coords
        and hypot(coords[dec.goal_id][0] - pos[0], coords[dec.goal_id][1] - pos[1]) <= 0.28
    )


def _steer_3d_robot(e: RobotEntry, scenario: ConceptMatchScenario, ctx: dict, agents: dict, pos_map: dict, yaw: float, dec, t: float, enabled: bool, phase_ctrl: str = "DRIVER_OPERATED") -> tuple[tuple[float, float], float, bool]:
    env = ctx["envelopes"][e.id]
    zones, polys, margin_m = scenario.graph.ceiling_zones, scenario.graph.solid_polygons, scenario.clearance_margin_m

    def _seg_blocked(p0, p1) -> bool:
        if zones and segment_crosses_blocked_zone(p0, p1, zones, env, margin_m=margin_m)[0]:
            return True
        return bool(polys and seg_blocks_shortcut(
            p0, p1, polys, max(0.02, env.clearance_m), env.upright_height_m + margin_m, 0.5 * env.width_m + margin_m,
        ))

    ctx["paths"][e.id] = advance_waypoints(
        pos_map[e.id], ctx["paths"][e.id], advance_radius_m=0.40, past_radius_m=0.85, blocked_fn=_seg_blocked,
    )
    meta = ctx["meta"].get(e.id, {})
    al_targets = scenario.alliance_scoring_targets(e.alliance)
    tgt = meta.get("score_target") or (al_targets[0] if al_targets else None)
    out_p = meta.get("output_port") or e.spec.output
    des_yaw = desired_port_yaw(e, pos_map[e.id], yaw, dec, ctx["coords"].get(e.id, {}), tgt, out_p, meta.get("endgame_yaw"), meta.get("station_yaws"), meta.get("bank_yaw"), vel_xy=(agents[e.id].vx_mps, agents[e.id].vy_mps))
    p_rem = ctx["paths"][e.id]
    dist_goal = hypot(p_rem[-1][0] - pos_map[e.id][0], p_rem[-1][1] - pos_map[e.id][1]) if p_rem else 0.0
    ctx.setdefault("drive_hint", {})[e.id] = (des_yaw is not None, dist_goal)
    stop_here = (
        not enabled or dec.action in ("stop", "climb", "unlatch", "stage_for_window", "ferry_release", "bank_release")
        or _is_waiting_at_slot(dec, ctx["coords"].get(e.id, {}), pos_map[e.id])
        or (dec.action == "deliver" and (
            (not out_p.fires_while_moving and not (ctx.get("deliver_blocked", {}).get(e.id) and p_rem and hypot(p_rem[-1][0] - pos_map[e.id][0], p_rem[-1][1] - pos_map[e.id][1]) > 0.12))
            or not p_rem
            or (len(p_rem) == 1 and hypot(p_rem[0][0] - pos_map[e.id][0], p_rem[0][1] - pos_map[e.id][1]) <= 0.25)
        ))
    )
    if stop_here:
        ctx["stucks"][e.id] = StuckState(pos_map[e.id][0], pos_map[e.id][1], t)
        return (0.0, 0.0), (des_yaw if des_yaw is not None else yaw), False
    if enabled and ctx["drivers"][e.id].latched_s is None and (ex_xy := consume_start_exit_xy(ctx.setdefault("start_exit_done", set()), e.id, ctx.get("park_platforms"), e.alliance, e.start_xy, pos_map[e.id], exit_margin_m=max(0.50, 0.5 * e.spec.bumper_x_m + 0.10), action=dec.action)) is not None:
        dx, dy = ex_xy[0] - pos_map[e.id][0], ex_xy[1] - pos_map[e.id][1]
        dn = hypot(dx, dy) or 1.0
        return (dx / dn * min(3.5, e.spec.top_speed_mps), dy / dn * min(3.5, e.spec.top_speed_mps)), atan2(dy, dx), False
    cap_v = min(e.spec.top_speed_mps, max(0.6, out_p.moving_max_speed_mps * 0.85)) if (dec.action == "deliver" and out_p.fires_while_moving) else e.spec.top_speed_mps
    me_ag, other_ags = dock_steering_agents(e.id, pos_map[e.id], dec, ctx["coords"].get(e.id, {}), agents)
    eg_tgt = meta.get("endgame_target")
    nh_stage = 1.15 if (dec.action == "drive_to_endgame" and not e.spec.is_holonomic and eg_tgt is not None and eg_tgt.ends_xyz is None and meta.get("endgame_yaw") is not None) else 0.0
    vel_cmd, tgt_yaw, _, ctx["stucks"][e.id], esc = follow_waypoints_safe(
        me_ag, yaw, ctx["paths"][e.id], des_yaw, cap_v,
        other_ags, t, ctx["stucks"][e.id], ctx["obstacles"], scenario.bounds_xy,
        graph=scenario.graph, env=env, clearance_margin_m=scenario.clearance_margin_m,
        terminal_deadband_m=(0.01 if dec.action == "drive_to_endgame" else 0.05),
        nonholonomic_stage_m=nh_stage, dock_yaw=meta.get("endgame_yaw"),
    )
    active_fz = active_forbidden_rules(ctx.get("forbidden_zones"), e.alliance, phase_ctrl)
    if active_fz and enabled:
        vel_cmd = clamp_velocity_for_forbidden_zones(pos_map[e.id], vel_cmd, active_fz, 0.5 * hypot(e.spec.bumper_x_m, e.spec.bumper_y_m), accel_mps2=e.spec.accel_mps2)
    ramp_cap = ramp_approach_speed_cap(scenario.graph, pos_map[e.id], env, margin_m=scenario.clearance_margin_m)
    sf = scenario.graph.speed_factor_at(pos_map[e.id], env, margin_m=scenario.clearance_margin_m)
    lim = min(ramp_cap, e.spec.top_speed_mps * sf)
    mag = hypot(vel_cmd[0], vel_cmd[1])
    if mag > lim > 1e-6:
        vel_cmd = (vel_cmd[0] * (lim / mag), vel_cmd[1] * (lim / mag))
    return vel_cmd, tgt_yaw, esc


def _replan_3d_robot(e, drv, scenario, ctx, dec, claimed, agents, pos_map, yaw, held_counts, act_map, latched_ids, stock_xyz, stock_bodies, all_held_idx, t, auto_end, match_end, phase_ctrl, enabled, window_fn):
    if dec and dec.goal_id and dec.action in ("drive_to_stock", "collect"):
        claimed[e.alliance].discard(dec.goal_id)
    cool_keys = {k for k, u in ctx["ai_states"][e.id].cooldowns if t < u}
    p_goals = {ctx["ai_decs"][r.id].goal_id for r in scenario.robots if r.id != e.id and r.alliance == e.alliance and ctx["ai_decs"][r.id] and ctx["ai_decs"][r.id].goal_id}
    p_eg_xys = active_partner_endgame_xys(e.id, e.alliance, scenario.robots, ctx["meta"], act_map, latched_ids, agents)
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
        supply_queues=ctx["supply_queues"], climbing_active=(drv.snapped or drv._climbing_active),
        latched_ids=latched_ids, buffer_pool=ctx.get("buffer_pool"),
        latched_period=drv.latched_period, latched_key=drv.latched_key,
        partner_endgame_xys=p_eg_xys,
        prev_goal_id=(ctx["ai_states"][e.id].pursuit_id or ctx["ai_states"][e.id].goal_anchor_id),
        force_graph_route=(ctx["ai_states"][e.id].stall_count >= 1),
        forbidden_zones=ctx["forbidden_zones"], ballistic_cache=ctx["ballistic_cache"],
        park_platforms=ctx.get("park_platforms"), bay_saturated_fn=ctx["placements"].is_target_saturated,
    )
    ctx["meta"][e.id], ctx["coords"][e.id] = meta, coords
    ctx["ai_states"][e.id], dec, ctx["paths"][e.id], d_counts = step_robot_decision(
        e, scenario, ctx["ai_states"][e.id], obs, ctx["driver_rt"][e.id], claimed[e.alliance],
        planned, ctx["envelopes"][e.id], agents, ctx["signals"][e.alliance],
        prev_goal_id=(dec.goal_id if dec else None), prev_path=ctx["paths"][e.id], force_replan=ctx["replan"][e.id],
    )
    ctx["ai_decs"][e.id], ctx["replan"][e.id] = dec, False
    return dec, d_counts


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
    claimed = {
        al: {d.goal_id for r in scenario.robots if r.alliance == al and (d := ctx["ai_decs"][r.id]) and d.goal_id and d.action in ("drive_to_stock", "collect")}
        for al in ("BLUE", "RED")
    }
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
        bl_prev = float(getattr(drv, "blocker_ext_m", 0.0))
        ctx["envelopes"][e.id] = e.spec.to_envelope(held_count=len(drv.held), active_height_m=(e.spec.stowed_height_m + bl_prev if bl_prev > 0.0 else None))
        yaw, prev_xy = atan2(float(rot[1, 0]), float(rot[0, 0])), ctx["prev_pos"][e.id]
        ctx["odo"][e.id] += hypot(pos_map[e.id][0] - prev_xy[0], pos_map[e.id][1] - prev_xy[1])
        ctx["prev_pos"][e.id] = pos_map[e.id]
        pitch_deg = degrees(atan2(sqrt(float(rot[2, 0]) ** 2 + float(rot[2, 1]) ** 2), max(1e-6, float(rot[2, 2]))))
        ctx["cur_pitch"][e.id], ctx["peak_pitch"][e.id] = pitch_deg, max(ctx["peak_pitch"][e.id], pitch_deg)
        if pitch_deg > 30.0:
            ctx["sustained_pitch_s"][e.id] += sample_dt
        dec, d_counts = ctx["ai_decs"][e.id], {"double_commit": 0, "hesitation": 0}
        if dec is None or t + 1e-9 >= dec.wake_s or not enabled or ctx["replan"][e.id]:
            dec, d_counts = _replan_3d_robot(
                e, drv, scenario, ctx, dec, claimed, agents, pos_map, yaw, held_counts, act_map, latched_ids,
                stock_xyz, stock_bodies, all_held_idx, t, auto_end, match_end, phase_ctrl, enabled, window_fn,
            )
        if dec.goal_id and dec.action in ("drive_to_stock", "collect"):
            claimed[e.alliance].add(dec.goal_id)
        meta = ctx["meta"].get(e.id, {})
        al_targets = scenario.alliance_scoring_targets(e.alliance)
        tgt = meta.get("score_target") or (al_targets[0] if al_targets else None)
        out_p = meta.get("output_port") or e.spec.output
        vel_cmd, tgt_yaw, esc = _steer_3d_robot(e, scenario, ctx, agents, pos_map, yaw, dec, t, enabled, phase_ctrl)
        drive_3d_robot(model, data, e.id, e.spec, vel_cmd, tgt_yaw, yaw, ctx, enabled=enabled, wheel_radius=WHEEL_RADIUS)
        drv.set_intake(data, dec.intake_deployed or (scenario.force_illegal_extension and t >= 0.8), enabled)
        bl_ext = drv.step_blocker(model, data, enabled, dec.action == "block_shot")
        if bl_ext > 0.0:
            ctx["peak_height"][e.id] = max(ctx["peak_height"][e.id], e.spec.stowed_height_m + bl_ext)
        ctx["peak_ext"][e.id] = max(ctx["peak_ext"][e.id], float(data.qpos[drv.intake_ports[0][2]]))
        if drv.has_climber:
            ctx["peak_height"][e.id] = max(ctx["peak_height"][e.id], e.spec.stowed_height_m, drv.mast_z + WHEEL_RADIUS + 0.020 + max(0.0, float(data.qpos[drv.lift_jnt])))
        drv.try_capture(t, sample_dt, model, data, enabled, dec.action in ("collect", "drive_to_stock"), all_held, inactive_bids)
        ferry_tgt = next((x for x in al_targets if x.ferry_xy is not None), None)
        if dec.action in ("drive_to_ferry", "ferry_release") and ferry_tgt is not None:
            drv.step_turret(data, enabled, ferry_tgt.ferry_xy, out_p)
        elif tgt is not None:
            drv.step_turret(data, enabled, tgt, out_p)
        d_flags = drv.try_deliver(
            mj, t, sample_dt, model, data, enabled, dec.action == "deliver", tgt, out_p,
            scenario.accuracy_scale, e.driver.aim_jitter_rad, ctx["inactive_idx"], ctx["bid_to_idx"],
            reserve_last_piece=bool(meta.get("reserve_post_climb_piece")),
            balance_tracker=ctx.get("balance_tracker"), phase_ctrl=phase_ctrl,
        )
        if dec.action == "ferry_release" and ferry_tgt is not None:
            drv.try_ferry(mj, t, sample_dt, model, data, enabled, True, ferry_tgt.ferry_xy, out_p)
        elif dec.action == "bank_release":
            drv.try_bank(mj, t, model, data, enabled, True, meta.get("bank_target"), out_p, ctx)
        placed_any |= d_flags["placed"]
        place_events.extend(d_flags["events"])
        place_states.extend(d_flags["states"])
        deliver_blocked = bool(d_flags["no_solution"] or d_flags["launch_zone_refusal"])
        ctx.setdefault("deliver_blocked", {})[e.id] = deliver_blocked
        ctx["replan"][e.id] |= esc or deliver_blocked
        if dec.action == "unlatch" and enabled:
            drv.unlatch(t, model, data)
            ctx["replan"][e.id] = True
        else:
            drv.step_climber(t, model, data, enabled, dec.action == "climb", endgame_target=meta.get("endgame_target"), all_targets=scenario.alliance_endgame_targets(e.alliance), phase_ctrl=phase_ctrl)
            pc_flags = drv.try_post_climb_place(
                t, model, data, enabled, scenario, endgame_target=meta.get("endgame_target"),
                accuracy_scale=scenario.accuracy_scale, inactive_idx=ctx["inactive_idx"], bid_to_idx=ctx["bid_to_idx"],
            )
            placed_any |= pc_flags["placed"]
            place_events.extend(pc_flags["events"])
            place_states.extend(pc_flags["states"])
        ctx["tracker"].step(
            e.id, sample_dt, enabled, drv.latched_s is not None, dec.action, escaped=esc,
            double_commit=d_counts["double_commit"], hesitation=d_counts["hesitation"],
            pin_reset=(dec.fault_tag == "pin-reset"), corridor_block=(dec.fault_tag == "corridor-deny"),
            no_solution=d_flags["no_solution"], launch_zone_refusal=d_flags["launch_zone_refusal"],
        )
    append_3d_qc_sample(scenario, ctx, pos_map, stock_bids, t, enabled, window_fn)
    return placed_any, place_events, place_states


def _window_state(referee, credit_state: str | None, active_windows: list, auto_end: float, match_end: float, alliance: str, now: float):
    if now < auto_end or not credit_state:
        return True, 0.0, None
    if referee.forecast_event_credit(credit_state, alliance, now + 0.65)["readings"][0]["eligible"] is True:
        cur_w = next((w for w in active_windows if w.get("alliance") == alliance and w.get("eligible", True) and w["start"] <= now < w["end"]), None)
        rem = None
        if cur_w is not None and cur_w["end"] < match_end - 0.5 and not any(w2.get("alliance") == alliance and w2.get("eligible", True) and abs(w2["start"] - cur_w["end"]) < 0.25 for w2 in active_windows):
            rem = max(0.0, float(cur_w["end"]) - now)
        return True, 0.0, rem
    return False, next((w["start"] - now for w in active_windows if w.get("alliance") == alliance and w.get("eligible", True) and w["start"] > now), None), None


def _advance_3d_substeps(mj, model, data, ctx, drivers, stock_bids, watchers, t, substeps, step_dt, pending_events):
    step_contacts = extract_mujoco_contacts(data, with_normal_z=True) if int(data.ncon) > 0 else None
    for sub in range(substeps):
        data.qfrc_applied[:] = 0.0
        for m_id, (m_vel, m_yaw_rate, m_en, m_spec) in ctx.get("mecanum_cmds", {}).items():
            mecanum_drive_3d(model, data, m_id, m_vel, m_yaw_rate, spec=m_spec, enabled=m_en)
        for drv in drivers.values():
            drv.hold_in_hopper(mj, model, data)
        hold_resting_and_parked(model, data, ctx, stock_bids)
        expel_beaching_pieces(model, data, ctx, stock_bids, contacts=step_contacts)
        mj.mj_step(model, data)
        t_sub = round(t + (sub + 1) * step_dt, 6)
        need_beach = sub + 1 < substeps
        need_self = any(d._recent_releases for d in drivers.values())
        step_contacts = (
            extract_mujoco_contacts(data, with_normal_z=need_beach)
            if (need_beach or need_self) and int(data.ncon) > 0 else None
        )
        if need_self and step_contacts is not None:
            for drv in drivers.values():
                if drv._recent_releases:
                    drv.check_self_hits(model, data, t_sub, contacts=step_contacts)
        for w in watchers.values():
            pending_events.extend(w.step(t_sub, data, model=model, ctx=ctx))


def run_mujoco_concept_match(
    season, field, scenario: ConceptMatchScenario, seconds: float | None = None, step_dt: float = 0.004,
    sample_dt: float = 0.10, *, save_frames: bool = True, verify_replay: bool = False,
) -> dict:
    """Run a Tier-2 Native 3D MuJoCo concept match verified against native ``game_model.Referee``."""
    scenario, static_geo = prepare_3d_scenario(season, field, scenario)
    mj, t0, is_solo = mujoco_engine(), time.monotonic(), len(scenario.robots) == 1
    all_stock, inactive_idx, supply_queues = build_3d_stock_list(scenario, season=season)
    model = mj.MjModel.from_xml_string(build_concept_match_xml(field, scenario, step_dt, season=season, all_stock=all_stock))
    data = mj.MjData(model)
    ctx, stock_bodies, stock_bids, watchers = init_3d_context(
        season, field, scenario, model, all_stock, inactive_idx, supply_queues, static_geo=static_geo,
    )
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
    floor_key = static_geo["floor_key"]
    init_states = (list(initial_fms_assertions(season, field, scenario=scenario)) if (season is not None and scenario.endgame_targets) else list(static_geo["init_states"])) + ctx["balance_tracker"].initial_state_assertions() + ctx["placements"].initial_assertions
    drivers = ctx["drivers"]
    native_frames, live_violations, visual_frames, ai_frames = [], [], [], []
    window_fn = lambda al, now: _window_state(referee, credit_state, active_windows, auto_end, match_end, al, now)
    p_specs = resolve_piece_specs(season, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.piece_specs)
    non_sphere_mask = [bool(p_specs.get(s.kind) and p_specs[s.kind].shape != "ball") for s in all_stock]
    substeps, total_samples, pending_events, pending_states = max(1, round(sample_dt / step_dt)), round(duration_s / sample_dt), [], list(init_states)
    placed_dirty = False
    for idx in range(total_samples + 1):
        t = round(idx * sample_dt, 9)
        phase = next((p for p in phases if p["start"]["si"] <= t < p["end"]["si"]), phases[-1])
        enabled = phase["control"] != "NO_CONTROL" and t < match_end
        fms_ev, fms_st = ctx["fms_tracker"].step(t, phase["control"], pending_events)
        bal_ev, bal_st = ctx["balance_tracker"].step(t, phase["control"], {r.alliance: r.id for r in scenario.robots})
        pending_events.extend(fms_ev + bal_ev)
        pending_states.extend(fms_st + bal_st)
        resting = rest_obs.observe_3d(t, sample_dt, scenario, data, drivers) if idx > 0 else None
        deliveries = prepare_3d_human_snapshot_updates(ctx, t, pending_events, watchers) if idx > 0 else []
        if idx in (0, total_samples) or t in sched_times or pending_events or pending_states or resting or placed_dirty or deliveries or ctx.get("piece_visibility_dirty"):
            prev_t = float(ctx.get("last_snap_t", -1.0))
            clean_ev = []
            for ev in pending_events:
                ce = {k: v for k, v in ev.items() if k != "alliance"}
                if prev_t >= 0.0 and float(ce.get("at", t)) <= prev_t:
                    ce["at"] = round(min(t, prev_t + 1e-4), 6)
                clean_ev.append(ce)
            snap = build_3d_snapshot(scenario, data, ctx, stock_bodies, stock_bids, t, clean_ev, pending_states, floor_key, deliveries=deliveries or None)
            if resting:
                snap["resting_robots"] = resting
            if not native_frames and ctx.get("people_roster"):
                snap["people"] = dict(ctx["people_roster"])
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
        step_pending_banks(model, data, ctx, t)
        placed_dirty, p_ev, p_st = _step_3d_robots(mj, model, data, scenario, ctx, stock_bodies, stock_bids, t, sample_dt, auto_end, match_end, phase["control"], enabled, window_fn)
        pending_events.extend(p_ev)
        pending_states.extend(p_st)
        if save_frames:
            visual_frames.append(build_3d_visual_frame(t, scenario, data, drivers, stock_bids, non_sphere_mask, ctx=ctx, phase_ctrl=phase["control"]))
            ai_frames.append({"t": round(t, 4), "robots": {e.id: {"action": ctx["ai_decs"][e.id].action if ctx["ai_decs"][e.id] else "stop", "module": ctx["ai_decs"][e.id].module if ctx["ai_decs"][e.id] else "", "goal": ctx["ai_decs"][e.id].goal_id if ctx["ai_decs"][e.id] else None, "reason": ctx["ai_decs"][e.id].reason if ctx["ai_decs"][e.id] else "", "driver": e.driver.id, "fault": ctx["ai_decs"][e.id].fault_tag if ctx["ai_decs"][e.id] else None, "heldCount": len(drivers[e.id].held), "capacity": e.spec.capacity, "latched": drivers[e.id].latched_s is not None, "pathXY": [[round(x, 3), round(y, 3)] for x, y in ctx["paths"][e.id]]} for e in scenario.robots}})
        if idx < total_samples:
            _advance_3d_substeps(mj, model, data, ctx, drivers, stock_bids, watchers, t, substeps, step_dt, pending_events)

    live_outcome = referee.end()
    if verify_replay:
        replay = (Referee(season, field, running=False).run_rehearsal(native_frames, scenario.robots[0].alliance, scenario.robots[0].slot, scenario.match_level, scenario.physical_events)
                  if is_solo else Referee(season, field, running=False).run(native_frames, scenario.match_level, scenario.physical_events))
        if live_outcome != replay:
            raise AssertionError("MuJoCo live referee and independent replay disagreed")
    stats = build_3d_stats(scenario, ctx, watchers, collect_watcher_misses)
    summary = summarize_match_outcome("physics3d", live_outcome, scenario, time.monotonic() - t0, stats, ctx["tracker"])
    summary["matchQc"] = evaluate_match_qc(
        scenario, summary, ctx["qc_samples"], all_stock,
        captured_log=stats["captured"], released_log=stats["released"], duration_s=duration_s,
        mannequins=ctx["mannequins"], visual_frames=visual_frames,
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
