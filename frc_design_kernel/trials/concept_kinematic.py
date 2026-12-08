"""Tier 1 fast kinematic concept-match simulator with native ``game_model`` Referee parity.

Pure standard library plus ``game_model`` and sibling ``trials/`` modules (no NumPy or MuJoCo).
"""

from math import atan2, cos, hypot, sin
import random
import time

from game_model.answers import answers
from game_model.referee import Referee

from .ai_observation import build_tactical_observation, step_robot_decision, update_pin_timers
from .concept_field import (FmsStoreTracker, PlacementLedger, extract_launch_zone_guards, extract_static_obstacles,
                            floor_support_key, footprint_overlaps_obstacles, initial_fms_assertions, launch_zone_allows, resolve_piece_specs)
from .concept_geometry import (build_world_viewer_meshes, extract_polygon_obstacles, polygon_footprint_overlaps,
                               push_out_of_polygons_and_boundary)
from .concept_spec import (GRAVITY, ConceptMatchScenario, ConceptRobotSpec, RobotEntry, StockSeed, TimeBuckets,
                           face_angle, follow_corridor_waypoints, heading_error, solve_ballistic_lead, summarize_match_outcome)
from .corridor_nav import escape_ceiling_zones
from .driver_profile import DriverRuntime
from .rest_observer import RosterRestObserver
from .role_types import RoleState
from .traffic import AgentState, StuckState


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _robot_snapshot_parts(
    pos_xy: tuple[float, float], yaw: float, z_off: float, spec: ConceptRobotSpec, intake_ext: float, lift_ext: float
) -> tuple[dict, dict]:
    hx, hy = spec.frame_x_m / 2.0 + spec.bumper_m, spec.frame_y_m / 2.0 + spec.bumper_m
    ex, c, s = max(0.0, intake_ext), cos(yaw), sin(yaw)
    px, py = pos_xy

    def _xf(corners):
        return [[px + c * cx - s * cy, py + s * cx + c * cy] for cx, cy in corners]

    uh = spec.stowed_height_m + max(0.0, lift_ext)
    rp = {"plan": _xf(((-hx, -hy), (hx + ex, -hy), (hx + ex, hy), (-hx, hy))), "band": [z_off, z_off + uh], "upright_height_m": uh}
    bp = {"plan": _xf(((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))), "band": [z_off + 0.056, z_off + 0.156], "upright_height_m": 0.10}
    return rp, bp


def _finish_piece(fl: dict, idx: int, st: dict, radius: float) -> None:
    after = fl.get("after_score", "return")
    if after == "leave":
        st["inactive_stock"].add(idx)
        st["cleared_pieces"].add(st["all_stock"][idx].piece_id)
    elif after.startswith("supply:"):
        sup_id = after.split(":", 1)[1]
        st["inactive_stock"].add(idx)
        st["cleared_pieces"].add(st["all_stock"][idx].piece_id)
        if sup_id in st["supply_queues"]:
            st["supply_queues"][sup_id].append(idx)
    else:
        y_lo, y_hi = fl.get("return_y_band", (-1.1, 1.1))
        st["stock_pos"][idx] = [fl["return_x"] + st["rng"].uniform(-0.3, 0.3), st["rng"].uniform(y_lo, y_hi), radius]
    st["in_flight"].discard(idx)


def _advance_flights(st: dict, t: float) -> list[dict]:
    events, remaining = [], []
    for fl in st["flights"]:
        idx = fl["idx"]
        seed = st["all_stock"][idx]
        radius = st["piece_specs"][seed.kind].radius_m if seed.kind in st["piece_specs"] else st["default_radius"]
        if fl["kind"] == "shot":
            if fl["hit"] and not fl["entered"] and t >= fl["t_entry"] - 1e-9:
                fl["entered"], fl["entry_at"] = True, round(min(t, max(fl["t_entry"], st["last_snap_t"] + 1e-4)), 4)
                events.append({"key": fl["opening_key"], "at": fl["entry_at"], "piece": seed.piece_id, "robot": fl["robot"], "direction": "FORWARD", "alliance": fl["alliance"]})
                if not fl["sensor_key"]:
                    st["scores"][fl["alliance"]] += 1.0
                    _finish_piece(fl, idx, st, radius)
                    continue
            elif fl["hit"] and fl["entered"] and t >= fl["t_beam"] - 1e-9:
                st["scores"][fl["alliance"]] += 1.0
                beam_at = round(min(t, max(fl["t_beam"], fl["entry_at"] + 1e-4, st["last_snap_t"] + 1e-4)), 4)
                events.append({"key": fl["sensor_key"], "at": beam_at, "piece": seed.piece_id, "robot": fl["robot"],
                               "direction": "FORWARD", "entry": {"key": fl["opening_key"], "at": fl["entry_at"]}, "alliance": fl["alliance"]})
                _finish_piece(fl, idx, st, radius)
                continue
            elif not fl["hit"] and t >= fl["t_entry"]:
                y_lo, y_hi = fl.get("return_y_band", (-1.1, 1.1))
                st["stock_pos"][idx] = [fl["return_x"] + st["rng"].uniform(-0.3, 0.3), st["rng"].uniform(y_lo, y_hi), radius]
                st["in_flight"].discard(idx)
                continue
        elif t >= fl["t_land"]:
            lx, ly = fl["land_xy"]
            st["stock_pos"][idx] = [lx + st["rng"].uniform(-0.25, 0.25), ly + st["rng"].uniform(-0.25, 0.25), radius]
            st["in_flight"].discard(idx)
            continue
        tau = max(0.0, t - fl["t0"])
        mx, my, mz = fl["muzzle"]
        vx, vy, vz = fl["vel"]
        st["stock_pos"][idx] = [mx + vx * tau, my + vy * tau, max(radius, mz + vz * tau - 0.5 * GRAVITY * tau * tau)]
        remaining.append(fl)
    st["flights"][:] = remaining
    return events


def _step_staffed_supplies(scenario: ConceptMatchScenario, st: dict, t: float, enabled: bool) -> None:
    if not enabled or not scenario.staffed_supplies:
        return
    all_held = {idx for lst in st["held"].values() for idx in lst}
    for sup in scenario.staffed_supplies:
        q = st["supply_queues"].get(sup.supply_id)
        if not q or t + 1e-9 < st["supply_next"][sup.supply_id]:
            continue
        dx, dy, dz = sup.drop_xyz
        waiting = sum(
            1 for idx, seed in enumerate(st["all_stock"])
            if idx not in st["inactive_stock"] and idx not in all_held and idx not in st["in_flight"]
            and seed.kind == sup.kind and hypot(st["stock_pos"][idx][0] - dx, st["stock_pos"][idx][1] - dy) <= 0.85
        )
        if waiting >= sup.max_uncollected:
            continue
        idx = q.pop(0)
        st["inactive_stock"].discard(idx)
        st["cleared_pieces"].discard(st["all_stock"][idx].piece_id)
        st["stock_pos"][idx] = [dx + st["rng"].uniform(-0.12, 0.12), dy + st["rng"].uniform(-0.12, 0.12), dz]
        st["supply_next"][sup.supply_id] = t + sup.interval_s


def _steer_robot(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, agents_now: dict[str, AgentState], t: float, enabled: bool):
    rid, spec, pos, yaw = entry.id, entry.spec, st["pos"][entry.id], st["yaw"][entry.id]
    meta = st["meta"].get(rid, {})
    tgt = meta.get("score_target") or (scenario.alliance_scoring_targets(entry.alliance)[0] if scenario.alliance_scoring_targets(entry.alliance) else None)
    out_p = meta.get("output_port") or spec.output
    while len(st["paths"][rid]) > 1 and hypot(st["paths"][rid][0][0] - pos[0], st["paths"][rid][0][1] - pos[1]) < 0.32:
        st["paths"][rid].pop(0)
    if not enabled or dec.action in ("stop", "stage_for_window", "climb", "ferry_release") or (dec.action == "deliver" and not out_p.fires_while_moving):
        st["stuck"][rid] = StuckState(pos[0], pos[1], t)
        tgt_yaw = dec.target_yaw if dec.target_yaw is not None else (
            heading_error(atan2(tgt.center_xyz[1] - pos[1], tgt.center_xyz[0] - pos[0]) - face_angle(out_p.face), 0.0)
            if (dec.action in ("deliver", "stage_for_window") and tgt is not None and not out_p.has_turret)
            else yaw
        )
        return (0.0, 0.0), tgt_yaw, False
    des_yaw, coords = dec.target_yaw, st["ctx"].get(rid, {}).get("coords", {})
    if des_yaw is None and dec.action in ("drive_to_stock", "collect") and dec.goal_id in coords:
        gx, gy = coords[dec.goal_id]
        want_a = atan2(gy - pos[1], gx - pos[0])
        best_f = min(spec.inputs, key=lambda ip: abs(heading_error(want_a - face_angle(ip.face), yaw)))
        des_yaw = heading_error(want_a - face_angle(best_f.face), 0.0)
    elif des_yaw is None and dec.action in ("drive_to_score", "deliver") and tgt is not None:
        hy = heading_error(atan2(tgt.center_xyz[1] - pos[1], tgt.center_xyz[0] - pos[0]) - face_angle(out_p.face), 0.0)
        if not (out_p.has_turret and abs(heading_error(hy, yaw)) <= out_p.turret_max_rad - 0.05):
            des_yaw = hy
    cap_v = min(spec.top_speed_mps, max(0.6, out_p.moving_max_speed_mps * 0.85)) if (dec.action == "deliver" and out_p.fires_while_moving) else spec.top_speed_mps
    vel_cmd, tgt_yaw, _, st["stuck"][rid], esc = follow_corridor_waypoints(
        agents_now[rid], yaw, st["paths"][rid], des_yaw, cap_v, [a for k, a in agents_now.items() if k != rid],
        t, st["stuck"][rid], st["obstacles"], scenario.bounds_xy,
    )
    st["replan"][rid] |= esc
    return vel_cmd, tgt_yaw, esc


def _step_intake(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, all_held: set[int], t: float, dt: float, enabled: bool, in_band: bool) -> None:
    rid, spec, pos = entry.id, entry.spec, st["pos"][entry.id]
    if not (enabled and dec.action in ("collect", "drive_to_stock") and not in_band and len(st["held"][rid]) < spec.capacity):
        st["intake_dwell"][rid] = 0.0
        return
    eff_in_s = scenario.rate_limits.effective_intake_s(spec.intake.seconds_per_piece)[0] if scenario.rate_limits else spec.intake.seconds_per_piece
    reach = spec.frame_x_m / 2.0 + spec.intake.extension_m + 0.36
    nearby = [
        (hypot(st["stock_pos"][idx][0] - pos[0], st["stock_pos"][idx][1] - pos[1]), idx)
        for idx in range(len(st["all_stock"]))
        if idx not in all_held and idx not in st["in_flight"] and idx not in st["inactive_stock"] and st["stock_pos"][idx][2] <= 0.30
    ]
    nearby = sorted(pair for pair in nearby if pair[0] <= reach)
    if not nearby:
        st["intake_dwell"][rid] = 0.0
        return
    st["intake_dwell"][rid] += dt
    for _, idx in nearby:
        if len(st["held"][rid]) >= spec.capacity or st["intake_dwell"][rid] + 1e-9 < eff_in_s:
            break
        st["intake_dwell"][rid] -= eff_in_s
        st["held"][rid].append(idx)
        all_held.add(idx)
        st["held_since"][idx] = t
        st["captured"][rid].append({"t": round(t, 4), "robot": rid, "piece": st["all_stock"][idx].piece_id})


def _step_deliver(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, t: float, dt: float, enabled: bool) -> dict[str, bool]:
    flags = {"no_solution": False, "launch_zone_refusal": False}
    rid, spec, pos, yaw = entry.id, entry.spec, st["pos"][entry.id], st["yaw"][entry.id]
    meta = st["meta"].get(rid, {})
    tgt = meta.get("score_target")
    out_p = meta.get("output_port") or spec.output
    if not (enabled and dec.action in ("deliver", "ferry_release") and st["held"][rid]):
        st["deliver_dwell"][rid] = 0.0
        if dec.action != "climb" and st["latched"][rid] is None:
            st["lift_ext"][rid] = 0.0
        return flags
    eff_out_s = scenario.rate_limits.effective_fire_s(out_p.seconds_per_piece)[0] if scenario.rate_limits else out_p.seconds_per_piece
    st["deliver_dwell"][rid] += dt
    shot_i = 0
    while st["held"][rid] and st["deliver_dwell"][rid] + 1e-9 >= eff_out_s:
        idx = st["held"][rid][0]
        if t - st["held_since"][idx] < spec.transfer_s:
            break
        t_rel = max(st["last_snap_t"] + 1e-4, t - dt + min(dt, (shot_i + 1) * eff_out_s)) if eff_out_s < dt else t
        if dec.action == "ferry_release":
            ferry_tgt = next((x for x in scenario.alliance_scoring_targets(entry.alliance) if x.ferry_xy is not None), None)
            if ferry_tgt is None or ferry_tgt.ferry_xy is None:
                break
            st["deliver_dwell"][rid] -= eff_out_s
            st["held"][rid].pop(0)
            st["held_since"].pop(idx, None)
            st["in_flight"].add(idx)
            fx, fy = ferry_tgt.ferry_xy
            st["flights"].append({"kind": "ferry", "idx": idx, "robot": rid, "muzzle": (pos[0], pos[1], out_p.release_height_m),
                                  "vel": ((fx - pos[0]) / 0.6, (fy - pos[1]) / 0.6, 2.9), "t0": t_rel, "t_land": t_rel + 0.6, "land_xy": (fx, fy)})
            st["released"][rid].append({"t": round(t_rel, 4), "robot": rid, "piece": st["all_stock"][idx].piece_id, "kind": "ferry"})
            shot_i += 1
            continue
        if tgt is None:
            break
        if out_p.kind == "place":
            if not (out_p.place_height_min_m - 0.03 <= tgt.center_xyz[2] <= out_p.place_height_max_m + 0.03):
                flags["no_solution"] = True
                break
            st["lift_ext"][rid] = min(max(0.0, spec.max_height_m - spec.stowed_height_m), max(0.0, tgt.center_xyz[2] - spec.stowed_height_m))
            st["peak_height"][rid] = max(st["peak_height"][rid], spec.stowed_height_m + st["lift_ext"][rid])
            st["deliver_dwell"][rid] -= eff_out_s
            st["held"][rid].pop(0)
            st["held_since"].pop(idx, None)
            pid = st["all_stock"][idx].piece_id
            hit = st["rng"].random() <= min(1.0, out_p.success_fraction * scenario.accuracy_scale)
            if hit:
                st["scores"][entry.alliance] += 1.0
                if tgt.resolved_after_score == "rest":
                    st["stock_pos"][idx] = [float(tgt.center_xyz[0]), float(tgt.center_xyz[1]), float(tgt.center_xyz[2])]
                    st["inactive_stock"].add(idx)
                    st["pending_states"].extend(st["placements"].record_placement(tgt.resolved_id, entry.alliance, pid, tgt.support_key))
                else:
                    if tgt.opening_key:
                        st["pending_events"].append({"key": tgt.opening_key, "at": round(t_rel, 4), "piece": pid, "robot": rid, "direction": "FORWARD", "alliance": entry.alliance})
                    _finish_piece({"after_score": tgt.resolved_after_score, "return_x": tgt.return_x_m, "return_y_band": tgt.return_y_band_m}, idx, st, st["default_radius"])
            else:
                st["stock_pos"][idx] = [pos[0], pos[1], st["default_radius"]]
            st["released"][rid].append({"t": round(t_rel, 4), "robot": rid, "piece": pid, "kind": "place", "target": tgt.resolved_id})
            st["replan"][rid] = True
            shot_i += 1
            continue
        rp, bp = _robot_snapshot_parts(pos, yaw, 0.0, spec, st["intake_ext"][rid], st["lift_ext"][rid])
        if not launch_zone_allows(st["launch_guards"], entry.alliance, tgt.opening_key, {"ROBOT": rp, "BUMPERS": bp}):
            flags["launch_zone_refusal"] = True
            st["replan"][rid] = True
            break
        muzzle = (pos[0], pos[1], out_p.release_height_m)
        sol = solve_ballistic_lead(muzzle, tgt.center_xyz, out_p, st["vel"][rid] if out_p.fires_while_moving else None)
        if sol is None:
            flags["no_solution"] = True
            st["replan"][rid] = True
            break
        vel, fl_s = sol
        st["deliver_dwell"][rid] -= eff_out_s
        st["held"][rid].pop(0)
        st["held_since"].pop(idx, None)
        st["in_flight"].add(idx)
        speed = hypot(*st["vel"][rid])
        moving = out_p.fires_while_moving and speed > 0.25
        acc = out_p.moving_success_fraction if moving else out_p.success_fraction
        if moving:
            horiz_d = hypot(tgt.center_xyz[0] - pos[0], tgt.center_xyz[1] - pos[1])
            acc *= 1.0 / (1.0 + (max(0.0, horiz_d - 4.5) / 5.5) ** 2)
        if entry.driver.aim_jitter_rad > 0.0:
            acc *= max(0.45, 1.0 - 2.0 * entry.driver.aim_jitter_rad)
        st["flights"].append({
            "kind": "shot", "idx": idx, "robot": rid, "alliance": entry.alliance, "opening_key": tgt.opening_key,
            "sensor_key": tgt.sensor_key, "return_x": tgt.return_x_m, "return_y_band": tgt.return_y_band_m,
            "after_score": tgt.resolved_after_score, "muzzle": muzzle, "vel": vel, "t0": t_rel,
            "t_entry": t_rel + fl_s, "t_beam": t_rel + fl_s + 0.15,
            "hit": st["rng"].random() <= min(1.0, acc * scenario.accuracy_scale), "entered": False, "entry_at": None,
        })
        st["released"][rid].append({"t": round(t_rel, 4), "robot": rid, "piece": st["all_stock"][idx].piece_id, "kind": "shot", "target": tgt.resolved_id})
        shot_i += 1
    return flags


def _step_ports(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, all_held: set[int], t: float, dt: float, enabled: bool) -> dict[str, bool]:
    rid, spec, pos = entry.id, entry.spec, st["pos"][entry.id]
    in_band = (scenario.passage_band_check or (lambda _p: False))((pos[0], pos[1], 0.0))
    dep_in = (dec.intake_deployed and not in_band) or (scenario.force_illegal_extension and t >= 0.8)
    st["intake_ext"][rid] = spec.intake.extension_m if (dep_in and enabled) else 0.0
    st["peak_ext"][rid] = max(st["peak_ext"][rid], st["intake_ext"][rid])
    _step_intake(entry, scenario, st, dec, all_held, t, dt, enabled, in_band)
    flags = _step_deliver(entry, scenario, st, dec, t, dt, enabled)
    if spec.endgame.enabled and enabled and dec.action == "climb" and st["latched"][rid] is None:
        st["climb_start"][rid] = t if st["climb_start"][rid] is None else st["climb_start"][rid]
        goal_lift = max(0.0, min(spec.max_height_m - spec.stowed_height_m, spec.endgame.reach_height_m - spec.stowed_height_m))
        st["lift_ext"][rid] = min(goal_lift, (t - st["climb_start"][rid]) * 0.25)
        st["peak_height"][rid] = max(st["peak_height"][rid], spec.stowed_height_m + st["lift_ext"][rid])
        if t - st["climb_start"][rid] >= min(2.0, spec.endgame.climb_s):
            eg = st["meta"].get(rid, {}).get("endgame_target")
            st["latched"][rid], st["lift_ext"][rid] = t, 0.0
            if eg is not None:
                st["latched_key"][rid] = eg.key
    return flags


def _integrate_pose(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, vel_cmd, tgt_yaw: float, dt: float, enabled: bool) -> None:
    rid, spec, pos, yaw = entry.id, entry.spec, st["pos"][entry.id], st["yaw"][entry.id]
    vx, vy = st["vel"][rid]
    dvx, dvy = vel_cmd[0] - vx, vel_cmd[1] - vy
    dvn, max_dv = hypot(dvx, dvy), spec.accel_mps2 * dt
    if dvn > max_dv:
        dvx, dvy = dvx * (max_dv / dvn), dvy * (max_dv / dvn)
    nvx, nvy = (vx + dvx, vy + dvy) if enabled else (0.0, 0.0)
    st["vel"][rid] = (nvx, nvy)
    x_lo, x_hi, y_lo, y_hi = scenario.bounds_xy
    nx, ny = _clamp(pos[0] + nvx * dt, x_lo, x_hi), _clamp(pos[1] + nvy * dt, y_lo, y_hi)
    # Push out of true polygon obstacles & field boundary so no robot overlaps any field solid.
    r_rad = 0.5 * max(spec.bumper_x_m, spec.bumper_y_m)
    if st["polygons"] or st["boundary_xy"]:
        (nx, ny), _ = push_out_of_polygons_and_boundary(
            (nx, ny), r_rad, spec.ground_clearance_m, spec.stowed_height_m + st["lift_ext"][rid],
            st["polygons"], st["boundary_xy"],
        )
    else:
        for obs in st["obstacles"]:
            dx, dy = nx - obs.x_m, ny - obs.y_m
            d = hypot(dx, dy)
            min_d = r_rad + obs.radius_m
            if 1e-6 < d < min_d:
                nx = _clamp(obs.x_m + dx * (min_d / d), x_lo, x_hi)
                ny = _clamp(obs.y_m + dy * (min_d / d), y_lo, y_hi)
    st["odo"][rid] += hypot(nx - pos[0], ny - pos[1])
    st["pos"][rid] = (nx, ny)
    st["yaw"][rid] = heading_error(yaw + _clamp(heading_error(tgt_yaw, yaw), -spec.rot_rad_s * dt, spec.rot_rad_s * dt), 0.0)
    if scenario.surface_profile is not None:
        st["peak_pitch"][rid] = max(st["peak_pitch"][rid], scenario.surface_profile(nx, ny)[1])
    for h_i, idx in enumerate(st["held"][rid]):
        st["stock_pos"][idx] = [nx, ny, 0.25 + 0.06 * (h_i % 4)]


def _init_state(season, field, scenario: ConceptMatchScenario) -> dict:
    all_stock = list(scenario.stock)
    inactive_stock: set[int] = set()
    supply_queues: dict[str, list[int]] = {}
    for sup in scenario.staffed_supplies:
        q = []
        for k in range(max(0, sup.count)):
            idx = len(all_stock)
            all_stock.append(StockSeed(f"{sup.supply_id}-{k + 1}", sup.kind, sup.drop_xyz, sup.area))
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
                held[e.id].append(idx)
                held_since[idx] = -10.0
                inactive_stock.discard(idx)
                stock_pos[idx] = [e.start_xy[0], e.start_xy[1], 0.25]
    placements = PlacementLedger(season, field)
    for al in ("BLUE", "RED"):
        for tgt in scenario.alliance_scoring_targets(al):
            if tgt.mode == "place":
                placements.validate_support(tgt.support_key)
    obstacles = scenario.static_obstacles or (
        extract_static_obstacles(field, bounds_xy=scenario.bounds_xy) if scenario.use_field_obstacles and field is not None else ()
    )
    polygons = extract_polygon_obstacles(field) if scenario.use_field_obstacles and field is not None else ()
    boundary_xy = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ())) if field is not None else ()
    return {
        "pos": {e.id: e.start_xy for e in scenario.robots}, "vel": {e.id: (0.0, 0.0) for e in scenario.robots},
        "yaw": {e.id: e.start_yaw_rad for e in scenario.robots}, "envelopes": {e.id: e.spec.to_envelope() for e in scenario.robots},
        "ai_state": {e.id: RoleState() for e in scenario.robots}, "ai_dec": {e.id: None for e in scenario.robots},
        "paths": {e.id: [] for e in scenario.robots}, "odo": {e.id: 0.0 for e in scenario.robots},
        "stuck": {e.id: StuckState() for e in scenario.robots}, "replan": {e.id: False for e in scenario.robots},
        "ctx": {}, "meta": {}, "scores": {"BLUE": 0.0, "RED": 0.0}, "all_stock": all_stock,
        "stock_pos": stock_pos, "inactive_stock": inactive_stock, "cleared_pieces": set(),
        "supply_queues": supply_queues, "supply_next": {s.supply_id: 0.0 for s in scenario.staffed_supplies},
        "held": held, "held_since": held_since, "in_flight": set(), "flights": [],
        "intake_dwell": {e.id: 0.0 for e in scenario.robots}, "deliver_dwell": {e.id: 0.0 for e in scenario.robots},
        "climb_start": {e.id: None for e in scenario.robots}, "latched": {e.id: None for e in scenario.robots},
        "latched_key": {e.id: None for e in scenario.robots}, "intake_ext": {e.id: 0.0 for e in scenario.robots},
        "lift_ext": {e.id: 0.0 for e in scenario.robots}, "captured": {e.id: [] for e in scenario.robots},
        "released": {e.id: [] for e in scenario.robots}, "peak_pitch": {e.id: 0.0 for e in scenario.robots},
        "polygons": polygons, "boundary_xy": boundary_xy,
        "peak_height": {e.id: e.spec.stowed_height_m for e in scenario.robots}, "peak_ext": {e.id: 0.0 for e in scenario.robots},
        "driver_rt": {e.id: DriverRuntime() for e in scenario.robots}, "pin_timers": {},
        "signals": {"BLUE": {}, "RED": {}}, "rng": random.Random(scenario.field_seed),
        "piece_specs": resolve_piece_specs(season, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.piece_specs),
        "default_radius": scenario.piece_radius_m, "floor_key": floor_support_key(season, field),
        "obstacles": obstacles, "launch_guards": extract_launch_zone_guards(season, field),
        "fms_tracker": FmsStoreTracker(season), "placements": placements,
        "pending_events": [], "pending_states": [], "last_snap_t": -1.0,
        "tag_frames": {e.id: {} for e in scenario.robots},
    }


def _build_snapshot(scenario: ConceptMatchScenario, st: dict, t_now: float, events: list[dict], states: list[dict], tie_breaks: dict, first: bool) -> dict:
    r_dict, held_owner = {}, {}
    for e in scenario.robots:
        z_off = scenario.surface_profile(*st["pos"][e.id])[0] if scenario.surface_profile else 0.0
        rp, bp = _robot_snapshot_parts(st["pos"][e.id], st["yaw"][e.id], z_off, e.spec, st["intake_ext"][e.id], st["lift_ext"][e.id])
        eg_key = st["latched_key"][e.id] or (scenario.alliance_endgame_targets(e.alliance)[0].key if scenario.alliance_endgame_targets(e.alliance) else None)
        if st["latched"][e.id] is not None and eg_key is not None:
            touches = [{"part": "ROBOT", "other": eg_key, "kind": "SUPPORT"}]
        elif st["floor_key"] is not None:
            touches = [{"part": "ROBOT", "other": st["floor_key"], "kind": "SUPPORT"}]
        else:
            touches = []
        r_dict[e.id] = {"alliance": e.alliance, "slot": e.slot, "parts": {"ROBOT": rp, "BUMPERS": bp}, "touches": touches}
        for idx in st["held"][e.id]:
            held_owner[st["all_stock"][idx].piece_id] = e.id
    pieces: dict[str, dict | None] = {}
    for i, s in enumerate(st["all_stock"]):
        if i in st["inactive_stock"]:
            if s.piece_id in st["placements"].piece_support:
                pieces[s.piece_id] = {"kind": s.kind, "at": list(st["stock_pos"][i]),
                                      "touches": [{"other": st["placements"].piece_support[s.piece_id], "kind": "SUPPORT"}]}
            elif s.piece_id in st["cleared_pieces"]:
                pieces[s.piece_id] = None
            continue
        if s.piece_id in held_owner:
            pieces[s.piece_id] = {"kind": s.kind, "at": list(st["stock_pos"][i]), "holder": held_owner[s.piece_id], "borne_by": held_owner[s.piece_id]}
        else:
            pieces[s.piece_id] = {"kind": s.kind, "at": list(st["stock_pos"][i])}
    st["cleared_pieces"].clear()
    clean_events = [{k: v for k, v in ev.items() if k != "alliance"} for ev in events]
    snap: dict = {"t": round(t_now, 9), "robots": r_dict, "pieces": pieces}
    if clean_events:
        snap["events"] = clean_events
    if states:
        snap["states"] = states
    if first and tie_breaks:
        snap["tie_breaks"] = dict(tie_breaks)
    st["last_snap_t"] = round(t_now, 9)
    return snap


def _step_kinematic_robots(
    scenario: ConceptMatchScenario, st: dict, tracker: TimeBuckets,
    t: float, dt: float, step: int, steps: int, auto_end: float, match_end: float,
    phase_ctrl: str, enabled: bool, window_fn,
) -> None:
    update_pin_timers(scenario.robots, st["pos"], dt, st["pin_timers"])
    all_held, claimed = {idx for lst in st["held"].values() for idx in lst}, {"BLUE": set(), "RED": set()}
    agents = {
        e.id: AgentState(
            e.id, st["pos"][e.id][0], st["pos"][e.id][1], st["vel"][e.id][0], st["vel"][e.id][1],
            priority=(1 if st["ai_dec"][e.id] and st["ai_dec"][e.id].action == "hold_corridor" else 0),
            corridor_yield=e.driver.corridor_yield,
        )
        for e in scenario.robots
    }
    held_counts = {e.id: len(st["held"][e.id]) for e in scenario.robots}
    act_map = {e.id: (st["ai_dec"][e.id].action if st["ai_dec"][e.id] else "stop") for e in scenario.robots}
    for e in scenario.robots:
        dec, d_counts = st["ai_dec"][e.id], {"double_commit": 0, "hesitation": 0}
        if dec is None or t + 1e-9 >= dec.wake_s or not enabled or st["replan"][e.id]:
            obs, coords, planned, w_open, meta = build_tactical_observation(
                e, scenario, t=t, auto_end=auto_end, match_end=match_end, phase_ctrl=phase_ctrl,
                enabled=enabled, pos=st["pos"][e.id], vel=st["vel"][e.id], yaw=st["yaw"][e.id], odo=st["odo"][e.id],
                env=st["envelopes"][e.id], held_ids=tuple(st["all_stock"][i].piece_id for i in st["held"][e.id]),
                latched=st["latched"][e.id] is not None, stock_xyz=st["stock_pos"], all_held_idx=all_held,
                in_flight_idx=st["in_flight"], claimed=claimed[e.alliance], agents_now=agents,
                held_counts=held_counts, active_actions=act_map, pin_timers=st["pin_timers"],
                scores=st["scores"], alliance_signals=st["signals"][e.alliance], window_fn=window_fn,
                occupied_targets=st["placements"].occupied, inactive_idx=st["inactive_stock"], launch_guards=st["launch_guards"],
                stock_seeds=st["all_stock"],
            )
            st["meta"][e.id] = meta
            st["ai_state"][e.id], dec, st["paths"][e.id], d_counts = step_robot_decision(
                e, scenario, st["ai_state"][e.id], obs, st["driver_rt"][e.id], claimed[e.alliance],
                planned, st["envelopes"][e.id], agents, st["signals"][e.alliance],
            )
            st["ai_dec"][e.id], st["ctx"][e.id] = dec, {"coords": coords, "planned": planned, "window_open": w_open}
            st["replan"][e.id] = False
        if dec.goal_id and dec.action in ("drive_to_stock", "collect"):
            claimed[e.alliance].add(dec.goal_id)
        vel_cmd, tgt_yaw, esc = _steer_robot(e, scenario, st, dec, agents, t, enabled)
        sf = scenario.graph.speed_factor_at(st["pos"][e.id], st["envelopes"][e.id], margin_m=scenario.clearance_margin_m)
        if sf < 0.999:
            vel_cmd = (vel_cmd[0] * sf, vel_cmd[1] * sf)
        p_flags = _step_ports(e, scenario, st, dec, all_held, t, dt, enabled)
        if step < steps:
            _integrate_pose(e, scenario, st, vel_cmd, tgt_yaw, dt, enabled)
        for tag in scenario.graph.classify_pose_tags(st["pos"][e.id]):
            st["tag_frames"][e.id][tag] = st["tag_frames"][e.id].get(tag, 0) + 1
        r_rad = 0.5 * max(e.spec.bumper_x_m, e.spec.bumper_y_m)
        ov_obs = (
            polygon_footprint_overlaps(st["pos"][e.id], r_rad, e.spec.ground_clearance_m, e.spec.stowed_height_m + st["lift_ext"][e.id], st["polygons"])
            if st["polygons"] else footprint_overlaps_obstacles(st["pos"][e.id], r_rad, st["obstacles"])
        )
        tracker.step(
            e.id, dt, enabled, st["latched"][e.id] is not None, dec.action,
            escaped=esc, confirm_timeout=(dec.reason == "confirm_timeout"),
            double_commit=d_counts["double_commit"], hesitation=d_counts["hesitation"],
            pin_reset=(dec.fault_tag == "pin-reset"), corridor_block=(dec.fault_tag == "corridor-deny"),
            no_solution=p_flags["no_solution"], launch_zone_refusal=p_flags["launch_zone_refusal"],
            obstacle_overlap=ov_obs, ceiling_escape=(dec.fault_tag == "ceiling-escape"),
            route_limit_block=(dec.fault_tag == "route-limit"),
        )


def run_kinematic_concept_match(
    season, field, scenario: ConceptMatchScenario, seconds: float | None = None, dt: float = 0.10,
    *, save_frames: bool = True, verify_replay: bool = True,
) -> dict:
    """Run a fast Tier-1 kinematic concept match verified against native ``game_model.Referee``."""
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

    st = _init_state(season, field, scenario)
    lead_states = sorted({lead["state"] for r in schedule["readings"] for lead in r.get("credit_leads", ())})
    tie_breaks = {s: st["rng"].choice(("BLUE", "RED")) for s in lead_states}
    credit_state, active_windows = (lead_states[0] if lead_states else None), []
    tracker = TimeBuckets([e.id for e in scenario.robots])
    native_frames, live_violations, visual_frames, ai_frames = [], [], [], []
    init_states = initial_fms_assertions(season)

    def window_fn(alliance: str, now: float):
        if now < auto_end or not credit_state:
            return True, 0.0
        if referee.forecast_event_credit(credit_state, alliance, now + 2.2)["readings"][0]["eligible"] is True:
            return True, 0.0
        return False, next((w["start"] - now for w in active_windows if w.get("alliance") == alliance and w["start"] > now), None)

    def push_snap(t_now: float, events: list[dict], states: list[dict], first: bool, resting: list[str] | None = None) -> None:
        nonlocal active_windows
        snap = _build_snapshot(scenario, st, t_now, events, states, tie_breaks, first)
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
        _step_staffed_supplies(scenario, st, t, enabled)
        _step_kinematic_robots(scenario, st, tracker, t, dt, step, steps, auto_end, match_end, phase["control"], enabled, window_fn)
        events.extend(st["pending_events"])
        st["pending_events"] = []
        fms_ev, fms_st = st["fms_tracker"].step(t, phase["control"], events)
        states_now = st["pending_states"] + fms_st
        st["pending_states"] = []
        events.extend(fms_ev)
        resting = rest_obs.observe_kinematic(t, dt, scenario, st) if step > 0 else None
        if step > 0 and (step == steps or t in sched_times or events or states_now or st["cleared_pieces"] or resting):
            push_snap(t, events, states_now, False, resting)
        if save_frames:
            visual_frames.append({"t": round(t, 4), "robotPoses": {e.id: [st["pos"][e.id][0], st["pos"][e.id][1], e.spec.ground_clearance_m, cos(st["yaw"][e.id] * 0.5), 0.0, 0.0, sin(st["yaw"][e.id] * 0.5)] for e in scenario.robots}, "centersM": [[round(c, 4) for c in p] for p in st["stock_pos"]]})
            ai_frames.append({"t": round(t, 4), "robots": {e.id: {"action": st["ai_dec"][e.id].action, "module": st["ai_dec"][e.id].module, "goal": st["ai_dec"][e.id].goal_id, "reason": st["ai_dec"][e.id].reason, "driver": e.driver.id, "fault": st["ai_dec"][e.id].fault_tag, "heldCount": len(st["held"][e.id]), "capacity": e.spec.capacity, "latched": st["latched"][e.id] is not None, "pathXY": [[round(x, 3), round(y, 3)] for x, y in st["paths"][e.id]]} for e in scenario.robots}})

    live_outcome = referee.end()
    if verify_replay:
        replay = (Referee(season, field, running=False).run_rehearsal(native_frames, scenario.robots[0].alliance, scenario.robots[0].slot, scenario.match_level, scenario.physical_events)
                  if is_solo else Referee(season, field, running=False).run(native_frames, scenario.match_level, scenario.physical_events))
        if live_outcome != replay:
            raise AssertionError("Kinematic live referee and independent replay disagreed")
    out = {
        "scenarioId": scenario.id, "title": scenario.title, "scope": scenario.scope, "stepS": dt, "durationS": duration_s,
        "independentNativeReplay": verify_replay, "modelVersion": live_outcome["model_version"], "activeCreditWindows": active_windows,
        "fieldBoundary": [[round(x, 4), round(y, 4)] for x, y in st["boundary_xy"]],
        "pieceShapes": {k: {"shape": v.shape, "radiusM": round(v.radius_m, 4), "heightM": round(v.height_m, 4)} for k, v in st["piece_specs"].items()},
        "stockKinds": [s.kind for s in st["all_stock"]],
        "summary": summarize_match_outcome("kinematic", live_outcome, scenario, time.monotonic() - t0, st, tracker),
        "restObservation": rest_obs.summary(),
        "liveViolations": live_violations, "nativeOutcome": live_outcome, "frames": visual_frames, "aiFrames": ai_frames,
    }
    if save_frames:
        out["viewerMeshes"] = build_world_viewer_meshes(field, scenario.robots)
    return out
