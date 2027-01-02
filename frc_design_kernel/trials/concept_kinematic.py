"""Tier 1 fast kinematic concept-match simulator with native ``game_model`` Referee parity.

Pure standard library plus ``game_model`` and sibling ``trials/`` modules (no NumPy or MuJoCo).
"""

from dataclasses import replace
from math import atan2, cos, hypot, sin
import random
import time

from game_model.answers import answers
from game_model.geometry_types import GeometryKind
from game_model.referee import Referee
from game_model.vocab import Alliance

from .ai_observation import build_tactical_observation, step_robot_decision, update_pin_timers
from .ai_targets import desired_port_yaw, follow_waypoints_safe
from .balance_ownership import BalanceOwnershipTracker
from .concept_collision import ramp_pose_3d, resolve_kinematic_collisions
from .concept_drive import step_drive_kinematic
from .concept_endgame import active_partner_endgame_xys, discover_park_platforms, dock_steering_agents, park_platform_touch_for_pose, resolve_start_platform_for_pose
from .concept_endgame_dock import consume_start_exit_xy
from .concept_field import (FmsStoreTracker, PlacementLedger, cached_area_classifier,
                            cached_static_field_geometry, initial_fms_assertions,
                            piece_belongs_each_alliance, resolve_piece_specs)
from .concept_geometry import build_world_viewer_meshes
from .concept_human_routes import OffFieldBufferPool, build_people_roster
from .concept_kinematic_ports import (_advance_flights, _robot_snapshot_parts, _step_ports, _step_staffed_supplies)
from .concept_season_env import hydrate_scoring_target_openings, ramp_surface_at, resolve_prematch_endgame_setup
from .concept_spec import (ConceptMatchScenario, RobotEntry, StockSeed, TimeBuckets,
                           heading_error, summarize_match_outcome)
from .concept_spec_scenario import snapshot_piece_dict
from .concept_stations import extract_human_mannequins
from .corridor_cache import seg_blocks_shortcut
from .corridor_nav import ramp_approach_speed_cap, segment_crosses_blocked_zone
from .corridor_nav_helpers import advance_waypoints
from .driver_profile import DriverRuntime
from .match_qc import evaluate_match_qc
from .phase_zones import active_forbidden_rules, clamp_velocity_for_forbidden_zones
from .rest_observer import RosterRestObserver
from .role_types import RoleState
from .traffic import AgentState, StuckState


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _steer_robot(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, agents_now: dict[str, AgentState], t: float, enabled: bool):
    rid, spec, pos, yaw = entry.id, entry.spec, st["pos"][entry.id], st["yaw"][entry.id]
    meta = st["meta"].get(rid, {})
    tgt = meta.get("score_target") or (scenario.alliance_scoring_targets(entry.alliance)[0] if scenario.alliance_scoring_targets(entry.alliance) else None)
    out_p = meta.get("output_port") or spec.output
    eg_yaw = meta.get("endgame_yaw")
    coords = st["ctx"].get(rid, {}).get("coords", {})
    des_yaw = desired_port_yaw(entry, pos, yaw, dec, coords, tgt, out_p, eg_yaw, meta.get("station_yaws"), meta.get("bank_yaw"), vel_xy=st["vel"].get(rid))
    dist_goal = hypot(st["paths"][rid][-1][0] - pos[0], st["paths"][rid][-1][1] - pos[1]) if st["paths"][rid] else 0.0
    st.setdefault("drive_hint", {})[rid] = (des_yaw is not None, dist_goal)
    env = st["envelopes"][rid]
    zones, polys, margin_m = scenario.graph.ceiling_zones, scenario.graph.solid_polygons, scenario.clearance_margin_m
    if len(st["paths"][rid]) > 1:
        def _wp_blocked(a: tuple[float, float], b: tuple[float, float]) -> bool:
            if zones and segment_crosses_blocked_zone(a, b, zones, env, margin_m=margin_m)[0]:
                return True
            return bool(polys and seg_blocks_shortcut(
                a, b, polys, max(0.02, env.clearance_m), env.upright_height_m + margin_m, 0.5 * env.width_m + margin_m,
            ))
        st["paths"][rid] = advance_waypoints(
            pos, st["paths"][rid], advance_radius_m=0.40, past_radius_m=0.85, blocked_fn=_wp_blocked
        )
    waiting_at_slot = (
        dec.action == "collect"
        and str(dec.goal_id or "").startswith("station:")
        and dec.goal_id in coords
        and hypot(coords[dec.goal_id][0] - pos[0], coords[dec.goal_id][1] - pos[1]) <= 0.28
    )
    if not enabled or dec.action in ("stop", "stage_for_window", "climb", "unlatch", "ferry_release", "bank_release") or waiting_at_slot or (dec.action == "deliver" and not out_p.fires_while_moving):
        st["stuck"][rid] = StuckState(pos[0], pos[1], t)
        tgt_yaw = des_yaw if des_yaw is not None else yaw
        return (0.0, 0.0), tgt_yaw, False
    if enabled and st["latched"][rid] is None and (ex_xy := consume_start_exit_xy(st.setdefault("start_exit_done", set()), rid, st.get("park_platforms"), entry.alliance, entry.start_xy, pos, exit_margin_m=max(0.50, 0.5 * spec.bumper_x_m + 0.10), action=dec.action)) is not None:
        dx, dy = ex_xy[0] - pos[0], ex_xy[1] - pos[1]
        dn = hypot(dx, dy) or 1.0
        return (dx / dn * min(2.6, spec.top_speed_mps), dy / dn * min(2.6, spec.top_speed_mps)), atan2(dy, dx), False
    cap_v = min(spec.top_speed_mps, max(0.6, out_p.moving_max_speed_mps * 0.85)) if (dec.action == "deliver" and out_p.fires_while_moving) else spec.top_speed_mps
    me_ag, other_ags = dock_steering_agents(rid, pos, dec, coords, agents_now)
    vel_cmd, tgt_yaw, _, st["stuck"][rid], esc = follow_waypoints_safe(
        me_ag, yaw, st["paths"][rid], des_yaw, cap_v, other_ags,
        t, st["stuck"][rid], st["obstacles"], scenario.bounds_xy,
        graph=scenario.graph, env=st["envelopes"][rid], clearance_margin_m=scenario.clearance_margin_m,
        terminal_deadband_m=(0.01 if dec.action == "drive_to_endgame" else 0.05),
        nonholonomic_stage_m=(1.15 if (dec.action == "drive_to_endgame" and not spec.is_holonomic and (meta.get("endgame_target") is not None and meta["endgame_target"].ends_xyz is None and eg_yaw is not None)) else 0.0), dock_yaw=eg_yaw,
    )
    st["replan"][rid] |= esc
    return vel_cmd, tgt_yaw, esc


def _integrate_pose(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, vel_cmd, tgt_yaw: float, dt: float, enabled: bool) -> None:
    rid, spec, pos, yaw = entry.id, entry.spec, st["pos"][entry.id], st["yaw"][entry.id]
    vx, vy = st["vel"][rid]
    explicit_yaw, dist_goal = st.get("drive_hint", {}).get(rid, (False, None))
    nvx, nvy, nyaw = step_drive_kinematic(
        spec, vx, vy, yaw, vel_cmd, tgt_yaw, dt, enabled,
        explicit_yaw=explicit_yaw, dist_to_goal=dist_goal,
    )
    st["vel"][rid] = (nvx, nvy)
    x_lo, x_hi, y_lo, y_hi = scenario.bounds_xy
    nx, ny = _clamp(pos[0] + nvx * dt, x_lo, x_hi), _clamp(pos[1] + nvy * dt, y_lo, y_hi)
    st["odo"][rid] += hypot(nx - pos[0], ny - pos[1])
    st["pos"][rid] = (nx, ny)
    st["yaw"][rid] = nyaw
    pitch_deg = 0.0
    if scenario.surface_profile is not None:
        pitch_deg = float(scenario.surface_profile(nx, ny)[1])
    elif st.get("ramps"):
        pitch_deg = float(ramp_surface_at((nx, ny), st["ramps"], spec.ground_clearance_m)[1])
    st["cur_pitch"][rid] = pitch_deg
    st["peak_pitch"][rid] = max(st["peak_pitch"][rid], pitch_deg)
    if pitch_deg > 30.0:
        st["sustained_pitch_s"][rid] += dt
    for h_i, idx in enumerate(st["held"][rid]):
        st["stock_pos"][idx] = [nx, ny, 0.25 + 0.06 * (h_i % 4)]


def _init_state(season, field, scenario: ConceptMatchScenario, static_geo: dict | None = None) -> dict:
    all_stock = list(scenario.stock)
    inactive_stock: set[int] = set()
    supply_queues: dict[str, list[int]] = {}
    for sup in scenario.staffed_supplies:
        q = []
        sup_al = sup.alliance.upper() if piece_belongs_each_alliance(season, sup.kind) and sup.alliance.upper() in ("BLUE", "RED") else None
        for k in range(max(0, sup.count)):
            idx = len(all_stock)
            all_stock.append(StockSeed(f"{sup.supply_id}-{k + 1}", sup.kind, sup.drop_xyz, sup.area, alliance=sup_al))
            inactive_stock.add(idx)
            q.append(idx)
        supply_queues[sup.supply_id] = q
    by_pid = {s.piece_id: i for i, s in enumerate(all_stock)}
    held = {e.id: [] for e in scenario.robots}
    held_since: dict[int, float] = {}
    stock_pos = [list(s.at_xyz) for s in all_stock]
    for e in scenario.robots:
        for pid in e.preload_ids[:e.spec.capacity]:
            if pid in by_pid:
                idx = by_pid[pid]
                if all_stock[idx].alliance is None and piece_belongs_each_alliance(season, all_stock[idx].kind):
                    all_stock[idx] = replace(all_stock[idx], alliance=e.alliance.upper())
                held[e.id].append(idx)
                held_since[idx] = -10.0
                inactive_stock.discard(idx)
                stock_pos[idx] = [e.start_xy[0], e.start_xy[1], 0.25]
    placements = PlacementLedger(season, field, scenario=scenario)
    for al in ("BLUE", "RED"):
        for tgt in scenario.alliance_scoring_targets(al):
            if tgt.mode == "place":
                placements.validate_support(tgt.support_key)
    geo = static_geo if static_geo is not None else cached_static_field_geometry(
        season, field, bounds_xy=scenario.bounds_xy, use_field_obstacles=scenario.use_field_obstacles
    )
    obstacles = scenario.static_obstacles or geo["obstacles"]
    polygons = geo["polygons"]
    ramps = geo["ramps"]
    boundary_xy = geo["boundary_xy"]
    if polygons and not scenario.graph.solid_polygons:
        scenario.graph.solid_polygons = polygons
    mannequins = extract_human_mannequins(season, field, scenario.robots) if field is not None else []
    people_roster = build_people_roster(mannequins, scenario.robots, season=season, field=field)
    opening_outlines = {}
    if field is not None:
        for it in getattr(field, "items", ()) or ():
            if it.kind == GeometryKind.OPENING and getattr(it, "outline", ()):
                side = it.alliance.name.lower() if isinstance(it.alliance, Alliance) else "none"
                opening_outlines[f"{it.of} {side} {it.copy}"] = tuple(it.outline)
    bank_targets = [bt for al in ("BLUE", "RED") for bt in scenario.alliance_banking_targets(al)]
    buffer_pool = OffFieldBufferPool(bank_targets)
    park_platforms = discover_park_platforms(season, field)
    start_z_off = {e.id: (h[1] if (h := resolve_start_platform_for_pose(park_platforms, e.alliance, e.start_xy)) else 0.0) for e in scenario.robots}
    return {
        "pos": {e.id: e.start_xy for e in scenario.robots}, "vel": {e.id: (0.0, 0.0) for e in scenario.robots},
        "yaw": {e.id: e.start_yaw_rad for e in scenario.robots}, "envelopes": {e.id: e.spec.to_envelope(held_count=len(held[e.id])) for e in scenario.robots},
        "ai_state": {e.id: RoleState() for e in scenario.robots}, "ai_dec": {e.id: None for e in scenario.robots},
        "paths": {e.id: [] for e in scenario.robots}, "odo": {e.id: 0.0 for e in scenario.robots},
        "stuck": {e.id: StuckState() for e in scenario.robots}, "replan": {e.id: False for e in scenario.robots},
        "ctx": {}, "meta": {}, "scores": {"BLUE": 0.0, "RED": 0.0}, "all_stock": all_stock,
        "stock_pos": stock_pos, "inactive_stock": inactive_stock, "cleared_pieces": set(),
        "supply_queues": supply_queues, "supply_next": {s.supply_id: 0.0 for s in scenario.staffed_supplies},
        "held": held, "held_since": held_since, "in_flight": set(), "flights": [],
        "intake_dwell": {e.id: 0.0 for e in scenario.robots}, "deliver_dwell": {e.id: 0.0 for e in scenario.robots},
        "climb_start": {e.id: None for e in scenario.robots}, "latched": {e.id: None for e in scenario.robots},
        "latched_key": {e.id: None for e in scenario.robots}, "latched_period": {e.id: None for e in scenario.robots},
        "climb_stage_idx": {e.id: 0 for e in scenario.robots}, "climb_stage_key": {e.id: None for e in scenario.robots},
        "climbs": {e.id: [] for e in scenario.robots}, "intake_ext": {e.id: 0.0 for e in scenario.robots},
        "lift_ext": {e.id: 0.0 for e in scenario.robots}, "z_off": start_z_off,
        "captured": {e.id: [] for e in scenario.robots}, "released": {e.id: [] for e in scenario.robots},
        "banked": {e.id: 0 for e in scenario.robots}, "peak_pitch": {e.id: 0.0 for e in scenario.robots},
        "cur_pitch": {e.id: 0.0 for e in scenario.robots}, "sustained_pitch_s": {e.id: 0.0 for e in scenario.robots},
        "missed_shots": {e.id: {"total": 0, "accuracyRollMiss": 0, "rimOrWallCollision": 0} for e in scenario.robots},
        "polygons": polygons, "prepared_obs": geo["prepared_obs"], "ramps": ramps, "boundary_xy": boundary_xy,
        "peak_height": {e.id: e.spec.stowed_height_m for e in scenario.robots}, "peak_ext": {e.id: 0.0 for e in scenario.robots},
        "driver_rt": {e.id: DriverRuntime() for e in scenario.robots}, "pin_timers": {}, "signals": {"BLUE": {}, "RED": {}},
        "rng": random.Random(scenario.field_seed), "piece_specs": resolve_piece_specs(season, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.piece_specs),
        "default_radius": scenario.piece_radius_m, "floor_key": geo["floor_key"], "obstacles": obstacles,
        "launch_guards": geo["launch_guards"], "forbidden_zones": geo["forbidden_zones"], "ballistic_cache": {},
        "start_wall_targets": geo.get("start_wall_targets", {}),
        "fms_tracker": FmsStoreTracker(season, scenario.match_level, excluded_store_ids=(bt := BalanceOwnershipTracker(season, field)).managed_store_ids),
        "balance_tracker": bt, "park_platforms": park_platforms, "placements": placements,
        "pending_events": [], "pending_states": [], "last_snap_t": -1.0, "last_snap_pieces": {},
        "piece_visibility_dirty": False, "tag_frames": {e.id: {} for e in scenario.robots},
        "opening_passages": {e.id: 0 for e in scenario.robots}, "qc_samples": [], "last_qc_t": -1.0,
        "mannequins": mannequins, "people_roster": people_roster, "opening_outlines": opening_outlines,
        "buffer_pool": buffer_pool, "pending_human_events": [], "pending_human_deliveries": [],
        "crossing_piece_overrides": {}, "arrival_piece_overrides": {}, "human_shots": 0, "human_scored": 0, "replay_events": [],
    }


def _build_snapshot(scenario: ConceptMatchScenario, st: dict, t_now: float, events: list[dict], states: list[dict], tie_breaks: dict, first: bool, deliveries: list[dict] | None = None) -> dict:
    r_dict, held_owner = {}, {}
    for e in scenario.robots:
        z_off = scenario.surface_profile(*st["pos"][e.id])[0] if scenario.surface_profile else (
            ramp_pose_3d(
                st["pos"][e.id], st["yaw"][e.id], st.get("ramps", ()), e.spec.ground_clearance_m,
                wheelbase_m=max(0.32, e.spec.frame_x_m - 0.14), track_m=max(0.32, e.spec.frame_y_m - 0.14),
            )[0] if st.get("ramps") else 0.0
        )
        z_off = max(z_off, float(st.get("z_off", {}).get(e.id, 0.0)))
        rp, bp = _robot_snapshot_parts(st["pos"][e.id], st["yaw"][e.id], z_off, e.spec, st["intake_ext"][e.id], st["lift_ext"][e.id], held_count=len(st["held"][e.id]))
        eg_key = st["latched_key"][e.id] or st.get("climb_stage_key", {}).get(e.id) or (scenario.alliance_endgame_targets(e.alliance)[0].key if scenario.alliance_endgame_targets(e.alliance) else None)
        park_key = park_platform_touch_for_pose(st.get("park_platforms"), e.alliance, st["pos"][e.id], z_off) if st["latched"][e.id] is None else None
        if st["latched"][e.id] is None:
            if park_key is None and z_off > 0.0 and st.get("climb_start", {}).get(e.id) is None:
                z_off = st["z_off"][e.id] = 0.0
            elif park_key is not None and (sp_hit := resolve_start_platform_for_pose(st.get("park_platforms"), e.alliance, st["pos"][e.id])) and sp_hit[0] == park_key:
                z_off = max(z_off, sp_hit[1])
        if (st["latched"][e.id] is not None or z_off > 0.06) and eg_key is not None and park_key is None:
            touches = [{"part": "ROBOT", "other": eg_key, "kind": "SUPPORT"}]
        elif park_key is not None:
            touches = [{"part": "ROBOT", "other": park_key, "kind": "SUPPORT"}]
        elif st["floor_key"] is not None:
            touches = [{"part": "ROBOT", "other": st["floor_key"], "kind": "SUPPORT"}]
        else:
            touches = []
        if abs(t_now) <= 1e-9 and st.get("start_wall_targets"):
            from .start_wall import robot_start_wall_touches
            touches.extend(robot_start_wall_touches(st["start_wall_targets"], e.alliance, st["pos"][e.id], st["yaw"][e.id], e.spec.frame_x_m / 2.0 + e.spec.bumper_m, e.spec.frame_y_m / 2.0 + e.spec.bumper_m))
        r_dict[e.id] = {"alliance": e.alliance, "slot": e.slot, "parts": {"ROBOT": rp, "BUMPERS": bp}, "touches": touches}
        for idx in st["held"][e.id]:
            held_owner[st["all_stock"][idx].piece_id] = e.id
    cur_pieces: dict[str, dict] = {}
    forced_pieces: dict[str, dict] = {}
    cross_ov = st.get("crossing_piece_overrides") or {}
    arr_ov = st.get("arrival_piece_overrides") or {}
    for i, s in enumerate(st["all_stock"]):
        if s.piece_id in cross_ov:
            val = snapshot_piece_dict(s, [round(float(v), 6) for v in cross_ov[s.piece_id]])
            cur_pieces[s.piece_id] = val
            forced_pieces[s.piece_id] = val
            continue
        if s.piece_id in arr_ov:
            val = snapshot_piece_dict(s, [round(float(v), 4) for v in arr_ov[s.piece_id]])
            cur_pieces[s.piece_id] = val
            forced_pieces[s.piece_id] = val
            continue
        if i in st["inactive_stock"]:
            if s.piece_id in st["placements"].piece_support:
                cur_pieces[s.piece_id] = snapshot_piece_dict(
                    s, list(st["stock_pos"][i]),
                    touches=[{"other": st["placements"].piece_support[s.piece_id], "kind": "SUPPORT"}],
                )
            continue
        if s.piece_id in held_owner:
            cur_pieces[s.piece_id] = snapshot_piece_dict(
                s, list(st["stock_pos"][i]), holder=held_owner[s.piece_id], borne_by=held_owner[s.piece_id],
            )
        else:
            cur_pieces[s.piece_id] = snapshot_piece_dict(s, list(st["stock_pos"][i]))
    if first:
        pieces: dict[str, dict | None] = dict(cur_pieces)
        for pid in st["cleared_pieces"]:
            if pid not in cur_pieces:
                pieces[pid] = None
    else:
        prev_pieces = st["last_snap_pieces"]
        pieces = {pid: val for pid, val in cur_pieces.items() if prev_pieces.get(pid) != val}
        pieces.update(forced_pieces)
        for pid in (set(prev_pieces) - set(cur_pieces)) | set(st["cleared_pieces"]):
            if pid in prev_pieces and pid not in cur_pieces:
                pieces[pid] = None
    st["last_snap_pieces"] = cur_pieces
    st["cleared_pieces"].clear()
    clean_events = [{k: v for k, v in ev.items() if k != "alliance"} for ev in events]
    snap: dict = {"t": round(t_now, 9), "robots": r_dict, "pieces": pieces}
    if first and st.get("people_roster"):
        snap["people"] = dict(st["people_roster"])
    if clean_events:
        snap["events"] = clean_events
    if deliveries:
        snap["deliveries"] = deliveries
    if states:
        snap["states"] = states
    if first and tie_breaks:
        snap["tie_breaks"] = dict(tie_breaks)
    st["last_snap_t"] = round(t_now, 9)
    return snap


def _replan_kinematic_robot(e, scenario, st, dec, claimed, agents, held_counts, act_map, all_held, t, auto_end, match_end, phase_ctrl, enabled, window_fn):
    if dec and dec.goal_id and dec.action in ("drive_to_stock", "collect"):
        claimed[e.alliance].discard(dec.goal_id)
    cool_keys = {k for k, u in st["ai_state"][e.id].cooldowns if t < u}
    p_goals = {
        st["ai_dec"][r.id].goal_id
        for r in scenario.robots
        if r.id != e.id and r.alliance == e.alliance and st["ai_dec"][r.id] and st["ai_dec"][r.id].goal_id
    }
    latched_ids = {r.id for r in scenario.robots if st["latched"][r.id] is not None}
    p_eg_xys = active_partner_endgame_xys(e.id, e.alliance, scenario.robots, st["meta"], act_map, latched_ids, agents)
    obs, coords, planned, w_open, meta = build_tactical_observation(
        e, scenario, t=t, auto_end=auto_end, match_end=match_end, phase_ctrl=phase_ctrl,
        enabled=enabled, pos=st["pos"][e.id], vel=st["vel"][e.id], yaw=st["yaw"][e.id], odo=st["odo"][e.id],
        env=st["envelopes"][e.id], held_ids=tuple(st["all_stock"][i].piece_id for i in st["held"][e.id]),
        latched=st["latched"][e.id] is not None, stock_xyz=st["stock_pos"], all_held_idx=all_held,
        in_flight_idx=st["in_flight"], claimed=claimed[e.alliance], agents_now=agents,
        held_counts=held_counts, active_actions=act_map, pin_timers=st["pin_timers"],
        scores=st["scores"], alliance_signals=st["signals"][e.alliance], window_fn=window_fn,
        occupied_targets=st["placements"].occupied, inactive_idx=st["inactive_stock"], launch_guards=st["launch_guards"],
        stock_seeds=st["all_stock"], cooling_keys=cool_keys, partner_goals=p_goals, prepared_obs=st["prepared_obs"],
        store_priority_fn=lambda ok, al: st["fms_tracker"].store_priority_delta(ok, al, phase_ctrl),
        supply_queues=st["supply_queues"], latched_ids=latched_ids, buffer_pool=st.get("buffer_pool"),
        latched_period=st.get("latched_period", {}).get(e.id), latched_key=st["latched_key"][e.id],
        partner_endgame_xys=p_eg_xys,
        prev_goal_id=(st["ai_state"][e.id].pursuit_id or st["ai_state"][e.id].goal_anchor_id),
        force_graph_route=(st["ai_state"][e.id].stall_count >= 1),
        forbidden_zones=st["forbidden_zones"], ballistic_cache=st["ballistic_cache"],
        park_platforms=st.get("park_platforms"), bay_saturated_fn=st["placements"].is_target_saturated,
    )
    st["meta"][e.id] = meta
    st["ai_state"][e.id], dec, st["paths"][e.id], d_counts = step_robot_decision(
        e, scenario, st["ai_state"][e.id], obs, st["driver_rt"][e.id], claimed[e.alliance],
        planned, st["envelopes"][e.id], agents, st["signals"][e.alliance],
        prev_goal_id=(dec.goal_id if dec else None), prev_path=st["paths"][e.id], force_replan=st["replan"][e.id],
    )
    st["ai_dec"][e.id], st["ctx"][e.id] = dec, {"coords": coords, "planned": planned, "window_open": w_open}
    st["replan"][e.id] = False
    return dec, d_counts


def _step_kinematic_robots(
    scenario: ConceptMatchScenario, st: dict, tracker: TimeBuckets,
    t: float, dt: float, step: int, steps: int, auto_end: float, match_end: float,
    phase_ctrl: str, enabled: bool, window_fn,
) -> None:
    update_pin_timers(scenario.robots, st["pos"], dt, st["pin_timers"])
    all_held, claimed = {idx for lst in st["held"].values() for idx in lst}, {"BLUE": set(), "RED": set()}
    for r in scenario.robots:
        d_r = st["ai_dec"][r.id]
        if d_r and d_r.goal_id and d_r.action in ("drive_to_stock", "collect"):
            claimed[r.alliance].add(d_r.goal_id)
    agents = {
        e.id: AgentState(
            e.id, st["pos"][e.id][0], st["pos"][e.id][1], st["vel"][e.id][0], st["vel"][e.id][1],
            radius_m=0.5 * hypot(e.spec.bumper_x_m, e.spec.bumper_y_m),
            priority=(1 if st["ai_dec"][e.id] and st["ai_dec"][e.id].action == "hold_corridor" else 0),
            corridor_yield=e.driver.corridor_yield,
        )
        for e in scenario.robots
    }
    held_counts = {e.id: len(st["held"][e.id]) for e in scenario.robots}
    act_map = {e.id: (st["ai_dec"][e.id].action if st["ai_dec"][e.id] else "stop") for e in scenario.robots}
    step_meta: list[tuple[RobotEntry, object, dict, bool, dict]] = []
    prev_pos, prev_yaw = dict(st["pos"]), dict(st["yaw"])
    for e in scenario.robots:
        lf_e = st["lift_ext"][e.id]
        st["envelopes"][e.id] = e.spec.to_envelope(held_count=len(st["held"][e.id]), active_height_m=(e.spec.stowed_height_m + lf_e if lf_e > 0.0 else None))
        dec, d_counts = st["ai_dec"][e.id], {"double_commit": 0, "hesitation": 0}
        if dec is None or t + 1e-9 >= dec.wake_s or not enabled or st["replan"][e.id]:
            dec, d_counts = _replan_kinematic_robot(
                e, scenario, st, dec, claimed, agents, held_counts, act_map, all_held, t, auto_end, match_end, phase_ctrl, enabled, window_fn,
            )
        if dec.goal_id and dec.action in ("drive_to_stock", "collect"):
            claimed[e.alliance].add(dec.goal_id)
        vel_cmd, tgt_yaw, esc = _steer_robot(e, scenario, st, dec, agents, t, enabled)
        active_fz = active_forbidden_rules(st.get("forbidden_zones"), e.alliance, phase_ctrl)
        if active_fz and enabled:
            bumper_r = 0.5 * hypot(e.spec.bumper_x_m, e.spec.bumper_y_m)
            vel_cmd = clamp_velocity_for_forbidden_zones(st["pos"][e.id], vel_cmd, active_fz, bumper_r, accel_mps2=e.spec.accel_mps2)
        ramp_cap = ramp_approach_speed_cap(scenario.graph, st["pos"][e.id], st["envelopes"][e.id], margin_m=scenario.clearance_margin_m)
        sf = scenario.graph.speed_factor_at(st["pos"][e.id], st["envelopes"][e.id], margin_m=scenario.clearance_margin_m)
        if st.get("ramps"):
            sf = min(sf, ramp_surface_at(st["pos"][e.id], st["ramps"], e.spec.ground_clearance_m)[2])
        lim = min(ramp_cap, e.spec.top_speed_mps * sf)
        mag = hypot(vel_cmd[0], vel_cmd[1])
        if mag > lim > 1e-6:
            vel_cmd = (vel_cmd[0] * (lim / mag), vel_cmd[1] * (lim / mag))
        p_flags = _step_ports(e, scenario, st, dec, all_held, t, dt, enabled, phase_ctrl=phase_ctrl)
        if step < steps:
            _integrate_pose(e, scenario, st, vel_cmd, tgt_yaw, dt, enabled)
        step_meta.append((e, dec, d_counts, esc, p_flags))
    robot_ov, obs_ov = resolve_kinematic_collisions(
        scenario.robots, st, scenario.bounds_xy, st["prepared_obs"], st["boundary_xy"], st["obstacles"],
        prev_pos=prev_pos, prev_yaw=prev_yaw,
    )
    for e, dec, d_counts, esc, p_flags in step_meta:
        for tag in scenario.graph.classify_pose_tags(st["pos"][e.id]):
            st["tag_frames"][e.id][tag] = st["tag_frames"][e.id].get(tag, 0) + 1
        tracker.step(
            e.id, dt, enabled, st["latched"][e.id] is not None, dec.action,
            escaped=esc, confirm_timeout=(dec.reason == "confirm_timeout"),
            double_commit=d_counts["double_commit"], hesitation=d_counts["hesitation"],
            pin_reset=(dec.fault_tag == "pin-reset"), corridor_block=(dec.fault_tag == "corridor-deny"),
            no_solution=p_flags["no_solution"], launch_zone_refusal=p_flags["launch_zone_refusal"],
            obstacle_overlap=(e.id in obs_ov), robot_overlap=(e.id in robot_ov),
            ceiling_escape=(dec.fault_tag == "ceiling-escape"),
            route_limit_block=(dec.fault_tag == "route-limit"),
        )
    if t - st["last_qc_t"] >= 0.25 - 1e-9:
        st["last_qc_t"] = t
        active_free = max(0, len(st["all_stock"]) - len(st["inactive_stock"]) - len(all_held))
        st["qc_samples"].append({
            "t": round(t, 3),
            "enabled": enabled,
            "window_open": {"BLUE": window_fn("BLUE", t)[0], "RED": window_fn("RED", t)[0]},
            "pos": dict(st["pos"]),
            "actions": {r.id: (st["ai_dec"][r.id].action if st["ai_dec"][r.id] else "stop") for r in scenario.robots},
            "reasons": {r.id: (st["ai_dec"][r.id].reason if st["ai_dec"][r.id] else "") for r in scenario.robots},
            "modules": {r.id: (st["ai_dec"][r.id].module if st["ai_dec"][r.id] else "") for r in scenario.robots},
            "latched": {r.id: (st["latched"][r.id] is not None) for r in scenario.robots},
            "held": {r.id: len(st["held"][r.id]) for r in scenario.robots},
            "liftExtM": {r.id: round(st["lift_ext"][r.id], 3) for r in scenario.robots},
            "pitchDeg": {r.id: round(st["cur_pitch"][r.id], 2) for r in scenario.robots},
            "active_stock": active_free,
        })


def _flush_kinematic_queues(st: dict, t_now: float, events: list[dict], states_now: list[dict], resting, must_push: bool, push_fn) -> None:
    cross_evs: list[dict] = []
    due_cross = [ev for ev in st.get("pending_human_events", ()) if float(ev["at"]) <= t_now + 1e-9]
    if due_cross:
        st["pending_human_events"] = [ev for ev in st["pending_human_events"] if float(ev["at"]) > t_now + 1e-9]
        for ev in due_cross:
            c_ev = {k: v for k, v in ev.items() if k != "_cross_xyz"}
            if float(c_ev["at"]) <= st["last_snap_t"]:
                new_at = round(min(t_now, st["last_snap_t"] + 1e-4), 6)
                old_at = c_ev["at"]
                c_ev["at"] = new_at
                for dl in st.get("pending_human_deliveries", ()):
                    if dl["piece"] == c_ev["piece"] and dl["crossings"][-1]["at"] == old_at:
                        dl["crossings"][-1]["at"] = new_at
            if "_cross_xyz" in ev:
                st["crossing_piece_overrides"][c_ev["piece"]] = ev["_cross_xyz"]
            cross_evs.append(c_ev)
    due_deliv = [
        dl for dl in st.get("pending_human_deliveries", ())
        if float(dl["crossings"][-1]["at"]) < min(t_now, st["last_snap_t"] + 1e-9) - 1e-9
        and dl["piece"] not in st["crossing_piece_overrides"]
    ]
    clean_dls: list[dict] = []
    if due_deliv:
        due_ids = {id(dl) for dl in due_deliv}
        st["pending_human_deliveries"] = [dl for dl in st["pending_human_deliveries"] if id(dl) not in due_ids]
        for dl in due_deliv:
            if "_arrive_xyz" in dl:
                st["arrival_piece_overrides"][dl["piece"]] = dl["_arrive_xyz"]
            clean_dls.append({k: v for k, v in dl.items() if k != "_arrive_xyz"})
    if cross_evs or clean_dls or must_push:
        push_fn(t_now, events + cross_evs, states_now, False, resting, clean_dls or None)
        st["crossing_piece_overrides"].clear()
        st["arrival_piece_overrides"].clear()


def _prepare_kinematic_scenario(season, field, scenario: ConceptMatchScenario) -> tuple[ConceptMatchScenario, dict]:
    static_geo = cached_static_field_geometry(
        season, field, bounds_xy=scenario.bounds_xy, use_field_obstacles=scenario.use_field_obstacles
    )
    if field is not None and scenario.bounds_xy == (-8.0, 8.0, -3.8, 3.8):
        scenario = replace(scenario, bounds_xy=static_geo["bounds_xy"])
    if field is not None:
        scenario = hydrate_scoring_target_openings(field, scenario, season=season)
        scenario = resolve_prematch_endgame_setup(scenario, season, field)
    if scenario.area_classifier is None and field is not None:
        known_areas = (
            {a for r in scenario.robots for a in r.policy.areas}
            | {s.area for s in scenario.stock if s.area and "staging" not in s.area.split(" ", 1)[0].lower()}
            | {sup.area for sup in scenario.staffed_supplies if sup.area}
        )
        classifier = cached_area_classifier(field, candidate_areas=known_areas or None)
        if classifier is not None:
            scenario = replace(scenario, area_classifier=classifier)
    return scenario, static_geo


def run_kinematic_concept_match(
    season, field, scenario: ConceptMatchScenario, seconds: float | None = None, dt: float = 0.10,
    *, save_frames: bool = True, verify_replay: bool = False,
) -> dict:
    """Run a fast Tier-1 kinematic concept match verified against native ``game_model.Referee``."""
    scenario, static_geo = _prepare_kinematic_scenario(season, field, scenario)
    t0, is_solo = time.monotonic(), len(scenario.robots) == 1
    referee = (Referee(season, field).begin_rehearsal(scenario.robots[0].alliance, scenario.robots[0].slot, scenario.match_level, scenario.physical_events)
               if is_solo else Referee(season, field).begin(scenario.match_level, scenario.physical_events))
    schedule = referee.observation_schedule()
    sched_times = set(schedule["times"])
    phases = answers(season)["clock"]["phases"]
    auto_end = next((p["end"]["si"] for p in phases if p["control"] == "AUTONOMOUS"), 0.0)
    match_end = float(phases[-1]["end"]["si"])
    duration_s = max(match_end, float(schedule["horizon"])) if seconds is None else float(seconds)
    rest_obs = RosterRestObserver(season, schedule, is_solo)

    st = _init_state(season, field, scenario, static_geo=static_geo)
    lead_states = sorted({lead["state"] for r in schedule["readings"] for lead in r.get("credit_leads", ())})
    tie_breaks = {s: st["rng"].choice(("BLUE", "RED")) for s in lead_states}
    credit_state, active_windows = (lead_states[0] if lead_states else None), []
    tracker = TimeBuckets([e.id for e in scenario.robots])
    native_frames, live_violations, visual_frames, ai_frames = [], [], [], []
    init_states = (list(initial_fms_assertions(season, field, scenario=scenario)) if (season is not None and scenario.endgame_targets) else list(static_geo["init_states"])) + st["balance_tracker"].initial_state_assertions() + st["placements"].initial_assertions

    def window_fn(alliance: str, now: float):
        if now < auto_end or not credit_state:
            return True, 0.0, None
        if referee.forecast_event_credit(credit_state, alliance, now + 0.65)["readings"][0]["eligible"] is True:
            cur_w = next((w for w in active_windows if w.get("alliance") == alliance and w.get("eligible", True) and w["start"] <= now < w["end"]), None)
            rem = None
            if cur_w is not None and cur_w["end"] < match_end - 0.5:
                if not any(w2.get("alliance") == alliance and w2.get("eligible", True) and abs(w2["start"] - cur_w["end"]) < 0.25 for w2 in active_windows):
                    rem = max(0.0, float(cur_w["end"]) - now)
            return True, 0.0, rem
        return False, next((w["start"] - now for w in active_windows if w.get("alliance") == alliance and w.get("eligible", True) and w["start"] > now), None), None

    def push_snap(t_now: float, events: list[dict], states: list[dict], first: bool, resting: list[str] | None = None, deliveries: list[dict] | None = None) -> None:
        nonlocal active_windows
        st["piece_visibility_dirty"] = False
        snap = _build_snapshot(scenario, st, t_now, events, states, tie_breaks, first, deliveries=deliveries)
        if resting:
            snap["resting_robots"] = resting
        reply = referee.step(snap)
        native_frames.append(snap)
        for rd in reply["readings"]:
            if credit_state and any(l["state"] == credit_state for l in rd.get("credit_leads", ())):
                active_windows = referee.active_credit_windows(credit_state)["readings"][0]["windows"]
            live_violations.extend({"t": round(t_now, 4), **v} for v in rd.get("violations", ()))

    steps = round(duration_s / dt)
    for step in range(steps + 1):
        t = round(step * dt, 9)
        phase = next((p for p in phases if p["start"]["si"] <= t < p["end"]["si"]), phases[-1])
        enabled = phase["control"] != "NO_CONTROL" and t < match_end
        if step == 0:
            push_snap(t, [], init_states, True)
        events = _advance_flights(st, t) + st["pending_events"]
        st["pending_events"] = []
        _step_staffed_supplies(scenario, st, t, enabled, phase_ctrl=phase["control"])
        _step_kinematic_robots(scenario, st, tracker, t, dt, step, steps, auto_end, match_end, phase["control"], enabled, window_fn)
        events.extend(st["pending_events"])
        st["pending_events"] = []
        fms_ev, fms_st = st["fms_tracker"].step(t, phase["control"], events)
        bal_ev, bal_st = st["balance_tracker"].step(t, phase["control"], {r.alliance: r.id for r in scenario.robots})
        states_now = st["pending_states"] + fms_st + bal_st
        st["pending_states"] = []
        events.extend(fms_ev + bal_ev)
        resting = rest_obs.observe_kinematic(t, dt, scenario, st) if step > 0 else None
        if step > 0:
            must_push = bool(step == steps or t in sched_times or events or states_now or st["cleared_pieces"] or st["piece_visibility_dirty"] or resting)
            _flush_kinematic_queues(st, t, events, states_now, resting, must_push, push_snap)
        if save_frames:
            r_poses = {}
            for e in scenario.robots:
                rz, rq = ramp_pose_3d(
                    st["pos"][e.id], st["yaw"][e.id], st.get("ramps", ()), e.spec.ground_clearance_m,
                    wheelbase_m=max(0.32, e.spec.frame_x_m - 0.14), track_m=max(0.32, e.spec.frame_y_m - 0.14),
                )
                z_winch = float(st.get("z_off", {}).get(e.id, 0.0))
                r_poses[e.id] = [st["pos"][e.id][0], st["pos"][e.id][1], round(e.spec.ground_clearance_m + max(rz, z_winch), 4), rq[0], rq[1], rq[2], rq[3]]
            visual_frames.append({"t": round(t, 4), "robotPoses": r_poses, "centersM": [[round(c, 4) for c in p] for p in st["stock_pos"]]})
            ai_frames.append({"t": round(t, 4), "robots": {e.id: {"action": st["ai_dec"][e.id].action, "module": st["ai_dec"][e.id].module, "goal": st["ai_dec"][e.id].goal_id, "reason": st["ai_dec"][e.id].reason, "driver": e.driver.id, "fault": st["ai_dec"][e.id].fault_tag, "heldCount": len(st["held"][e.id]), "capacity": e.spec.capacity, "latched": st["latched"][e.id] is not None, "liftExtM": round(st["lift_ext"][e.id], 4), "pathXY": [[round(x, 3), round(y, 3)] for x, y in st["paths"][e.id]]} for e in scenario.robots}})

    live_outcome = referee.end()
    if verify_replay:
        replay = (Referee(season, field, running=False).run_rehearsal(native_frames, scenario.robots[0].alliance, scenario.robots[0].slot, scenario.match_level, scenario.physical_events)
                  if is_solo else Referee(season, field, running=False).run(native_frames, scenario.match_level, scenario.physical_events))
        if live_outcome != replay:
            raise AssertionError("Kinematic live referee and independent replay disagreed")
    summary = summarize_match_outcome("kinematic", live_outcome, scenario, time.monotonic() - t0, st, tracker)
    summary["matchQc"] = evaluate_match_qc(
        scenario, summary, st["qc_samples"], st["all_stock"],
        captured_log=st["captured"], released_log=st["released"], duration_s=duration_s,
        mannequins=st["mannequins"], visual_frames=visual_frames,
    )
    out = {
        "scenarioId": scenario.id, "title": scenario.title, "scope": scenario.scope, "stepS": dt, "durationS": duration_s,
        "independentNativeReplay": verify_replay, "modelVersion": live_outcome["model_version"], "activeCreditWindows": active_windows,
        "fieldBoundary": [[round(x, 4), round(y, 4)] for x, y in st["boundary_xy"]],
        "pieceShapes": {k: {"shape": v.shape, "radiusM": round(v.radius_m, 4), "heightM": round(v.height_m, 4)} for k, v in st["piece_specs"].items()},
        "stockKinds": [s.kind for s in st["all_stock"]],
        "summary": summary,
        "restObservation": rest_obs.summary(),
        "liveViolations": live_violations, "nativeOutcome": live_outcome, "frames": visual_frames, "aiFrames": ai_frames,
    }
    if save_frames:
        out["viewerMeshes"] = build_world_viewer_meshes(field, scenario.robots)
    return out
