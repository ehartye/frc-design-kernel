"""Tier 1 fast kinematic concept-match simulator with native ``game_model`` Referee parity.

Pure standard library plus ``game_model`` and sibling ``trials/`` modules (no NumPy or MuJoCo).
"""

from math import atan2, cos, hypot, sin
import random
import time

from game_model.answers import answers
from game_model.referee import Referee

from .ai_observation import build_tactical_observation, step_robot_decision, update_pin_timers
from .concept_spec import (
    GRAVITY,
    ConceptMatchScenario,
    ConceptRobotSpec,
    RobotEntry,
    TimeBuckets,
    face_angle,
    follow_corridor_waypoints,
    heading_error,
    solve_ballistic_lead,
    summarize_match_outcome,
)
from .driver_profile import DriverRuntime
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


def _advance_flights(
    flights: list[dict], stock_pos: list[list[float]], ordered_ids: list[str], in_flight: set[int],
    running_scores: dict[str, float], rng: random.Random, t: float, radius: float
) -> list[dict]:
    events, remaining = [], []
    for fl in flights:
        idx = fl["idx"]
        if fl["kind"] == "shot":
            if fl["hit"] and not fl["entered"] and t >= fl["t_entry"] - 1e-9:
                fl["entered"], fl["entry_at"] = True, round(t, 4)
                events.append({"key": fl["opening_key"], "at": fl["entry_at"], "piece": ordered_ids[idx], "robot": fl["robot"], "direction": "FORWARD"})
                if not fl["sensor_key"]:
                    running_scores[fl["alliance"]] += 1.0
                    stock_pos[idx] = [fl["return_x"] + rng.uniform(-0.3, 0.3), rng.uniform(-1.1, 1.1), radius]
                    in_flight.discard(idx)
                    continue
            elif fl["hit"] and fl["entered"] and t >= fl["t_beam"] - 1e-9:
                running_scores[fl["alliance"]] += 1.0
                events.append({"key": fl["sensor_key"], "at": round(t, 4), "piece": ordered_ids[idx], "robot": fl["robot"],
                               "direction": "FORWARD", "entry": {"key": fl["opening_key"], "at": fl["entry_at"]}})
                stock_pos[idx] = [fl["return_x"] + rng.uniform(-0.3, 0.3), rng.uniform(-1.1, 1.1), radius]
                in_flight.discard(idx)
                continue
            elif not fl["hit"] and t >= fl["t_entry"]:
                stock_pos[idx] = [fl["return_x"] + rng.uniform(-0.3, 0.3), rng.uniform(-1.1, 1.1), radius]
                in_flight.discard(idx)
                continue
        elif t >= fl["t_land"]:
            lx, ly = fl["land_xy"]
            stock_pos[idx] = [lx + rng.uniform(-0.25, 0.25), ly + rng.uniform(-0.25, 0.25), radius]
            in_flight.discard(idx)
            continue
        tau = max(0.0, t - fl["t0"])
        mx, my, mz = fl["muzzle"]
        vx, vy, vz = fl["vel"]
        stock_pos[idx] = [mx + vx * tau, my + vy * tau, max(radius, mz + vz * tau - 0.5 * GRAVITY * tau * tau)]
        remaining.append(fl)
    flights[:] = remaining
    return events


def _steer_robot(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, agents_now: dict[str, AgentState], t: float, enabled: bool):
    rid, spec, pos, yaw = entry.id, entry.spec, st["pos"][entry.id], st["yaw"][entry.id]
    tgt = scenario.scoring_targets.get(entry.alliance)
    while len(st["paths"][rid]) > 1 and hypot(st["paths"][rid][0][0] - pos[0], st["paths"][rid][0][1] - pos[1]) < 0.32:
        st["paths"][rid].pop(0)
    if not enabled or dec.action in ("stop", "stage_for_window", "climb", "ferry_release") or (dec.action == "deliver" and not spec.output.fires_while_moving):
        st["stuck"][rid] = StuckState(pos[0], pos[1], t)
        tgt_yaw = dec.target_yaw if dec.target_yaw is not None else (
            heading_error(atan2(tgt.center_xyz[1] - pos[1], tgt.center_xyz[0] - pos[0]) - face_angle(spec.output.face), 0.0)
            if (dec.action in ("deliver", "stage_for_window") and tgt is not None and not spec.output.has_turret)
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
        hy = heading_error(atan2(tgt.center_xyz[1] - pos[1], tgt.center_xyz[0] - pos[0]) - face_angle(spec.output.face), 0.0)
        if not (spec.output.has_turret and abs(heading_error(hy, yaw)) <= spec.output.turret_max_rad - 0.05):
            des_yaw = hy
    cap_v = min(spec.top_speed_mps, max(0.6, spec.output.moving_max_speed_mps * 0.85)) if (dec.action == "deliver" and spec.output.fires_while_moving) else spec.top_speed_mps
    vel_cmd, tgt_yaw, _, st["stuck"][rid], esc = follow_corridor_waypoints(
        agents_now[rid], yaw, st["paths"][rid], des_yaw, cap_v, [a for k, a in agents_now.items() if k != rid],
        t, st["stuck"][rid], scenario.static_obstacles, scenario.bounds_xy,
    )
    st["replan"][rid] |= esc
    return vel_cmd, tgt_yaw, esc


def _step_ports(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, all_held: set[int], t: float, enabled: bool) -> None:
    rid, spec, pos = entry.id, entry.spec, st["pos"][entry.id]
    tgt = scenario.scoring_targets.get(entry.alliance)
    in_band = (scenario.passage_band_check or (lambda _p: False))((pos[0], pos[1], 0.0))
    dep_in = (dec.intake_deployed and not in_band) or (scenario.force_illegal_extension and t >= 0.8)
    st["intake_ext"][rid] = spec.intake.extension_m if (dep_in and enabled) else 0.0
    st["peak_ext"][rid] = max(st["peak_ext"][rid], st["intake_ext"][rid])
    if enabled and dec.action in ("collect", "drive_to_stock") and not in_band and len(st["held"][rid]) < spec.capacity:
        reach = spec.frame_x_m / 2.0 + spec.intake.extension_m + 0.36
        for idx, seed in enumerate(scenario.stock):
            if idx in all_held or idx in st["in_flight"] or st["stock_pos"][idx][2] > 0.28:
                continue
            if hypot(st["stock_pos"][idx][0] - pos[0], st["stock_pos"][idx][1] - pos[1]) <= reach:
                st["held"][rid].append(idx)
                all_held.add(idx)
                st["held_since"][idx] = t
                st["captured"][rid].append({"t": round(t, 4), "robot": rid, "piece": seed.piece_id})
                if len(st["held"][rid]) >= spec.capacity:
                    break
    if enabled and dec.action == "deliver" and tgt is not None and st["held"][rid] and t - st["last_shot"][rid] >= spec.output.seconds_per_piece:
        idx = st["held"][rid][0]
        if t - st["held_since"][idx] >= spec.transfer_s:
            muzzle = (pos[0], pos[1], max(0.34, spec.stowed_height_m + 0.05))
            sol = solve_ballistic_lead(muzzle, tgt.center_xyz, spec.output, st["vel"][rid] if spec.output.fires_while_moving else None)
            if sol is not None:
                vel, fl_s = sol
                st["held"][rid].pop(0)
                st["held_since"].pop(idx, None)
                st["in_flight"].add(idx)
                acc = spec.output.moving_success_fraction if (spec.output.fires_while_moving and hypot(*st["vel"][rid]) > 0.25) else spec.output.success_fraction
                if entry.driver.aim_jitter_rad > 0.0:
                    acc *= max(0.45, 1.0 - 2.0 * entry.driver.aim_jitter_rad)
                st["flights"].append({
                    "kind": "shot", "idx": idx, "robot": rid, "alliance": entry.alliance, "opening_key": tgt.opening_key,
                    "sensor_key": tgt.sensor_key, "return_x": tgt.return_x_m, "muzzle": muzzle, "vel": vel, "t0": t,
                    "t_entry": t + fl_s, "t_beam": t + fl_s + 0.15, "hit": st["rng"].random() <= min(1.0, acc * scenario.accuracy_scale),
                    "entered": False, "entry_at": None,
                })
                st["last_shot"][rid] = t
                st["released"][rid].append({"t": round(t, 4), "robot": rid, "piece": scenario.stock[idx].piece_id, "kind": "shot"})
    elif enabled and dec.action == "ferry_release" and tgt is not None and tgt.ferry_xy is not None and st["held"][rid] and t - st["last_shot"][rid] >= spec.output.seconds_per_piece:
        idx = st["held"][rid][0]
        if t - st["held_since"][idx] >= spec.transfer_s:
            st["held"][rid].pop(0)
            st["held_since"].pop(idx, None)
            st["in_flight"].add(idx)
            fx, fy = tgt.ferry_xy
            st["flights"].append({
                "kind": "ferry", "idx": idx, "robot": rid, "muzzle": (pos[0], pos[1], max(0.34, spec.stowed_height_m + 0.05)),
                "vel": ((fx - pos[0]) / 0.6, (fy - pos[1]) / 0.6, 2.9), "t0": t, "t_land": t + 0.6, "land_xy": (fx, fy),
            })
            st["last_shot"][rid] = t
            st["released"][rid].append({"t": round(t, 4), "robot": rid, "piece": scenario.stock[idx].piece_id, "kind": "ferry"})
    if spec.endgame.enabled and enabled and dec.action == "climb" and st["latched"][rid] is None:
        st["climb_start"][rid] = t if st["climb_start"][rid] is None else st["climb_start"][rid]
        st["lift_ext"][rid] = min(0.17, (t - st["climb_start"][rid]) * 0.25)
        st["peak_height"][rid] = max(st["peak_height"][rid], spec.stowed_height_m + st["lift_ext"][rid])
        if t - st["climb_start"][rid] >= min(2.0, spec.endgame.climb_s):
            st["latched"][rid], st["lift_ext"][rid] = t, 0.0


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
    st["odo"][rid] += hypot(nx - pos[0], ny - pos[1])
    st["pos"][rid] = (nx, ny)
    st["yaw"][rid] = heading_error(yaw + _clamp(heading_error(tgt_yaw, yaw), -spec.rot_rad_s * dt, spec.rot_rad_s * dt), 0.0)
    if scenario.surface_profile is not None:
        st["peak_pitch"][rid] = max(st["peak_pitch"][rid], scenario.surface_profile(nx, ny)[1])
    for h_i, idx in enumerate(st["held"][rid]):
        st["stock_pos"][idx] = [nx, ny, 0.25 + 0.06 * (h_i % 4)]


def _init_state(scenario: ConceptMatchScenario) -> dict:
    return {
        "pos": {e.id: e.start_xy for e in scenario.robots}, "vel": {e.id: (0.0, 0.0) for e in scenario.robots},
        "yaw": {e.id: e.start_yaw_rad for e in scenario.robots}, "envelopes": {e.id: e.spec.to_envelope() for e in scenario.robots},
        "ai_state": {e.id: RoleState() for e in scenario.robots}, "ai_dec": {e.id: None for e in scenario.robots},
        "paths": {e.id: [] for e in scenario.robots}, "odo": {e.id: 0.0 for e in scenario.robots},
        "stuck": {e.id: StuckState() for e in scenario.robots}, "replan": {e.id: False for e in scenario.robots},
        "ctx": {}, "scores": {"BLUE": 0.0, "RED": 0.0}, "stock_pos": [list(s.at_xyz) for s in scenario.stock],
        "held": {e.id: [] for e in scenario.robots}, "held_since": {}, "in_flight": set(), "flights": [],
        "last_shot": {e.id: -10.0 for e in scenario.robots}, "climb_start": {e.id: None for e in scenario.robots},
        "latched": {e.id: None for e in scenario.robots}, "intake_ext": {e.id: 0.0 for e in scenario.robots},
        "lift_ext": {e.id: 0.0 for e in scenario.robots}, "captured": {e.id: [] for e in scenario.robots},
        "released": {e.id: [] for e in scenario.robots}, "peak_pitch": {e.id: 0.0 for e in scenario.robots},
        "peak_height": {e.id: e.spec.stowed_height_m for e in scenario.robots}, "peak_ext": {e.id: 0.0 for e in scenario.robots},
        "driver_rt": {e.id: DriverRuntime() for e in scenario.robots},
        "pin_timers": {}, "signals": {"BLUE": {}, "RED": {}},
        "rng": random.Random(scenario.field_seed),
    }


def _build_snapshot(scenario: ConceptMatchScenario, st: dict, t_now: float, events: list[dict], tie_breaks: dict, first: bool) -> dict:
    r_dict, held_owner = {}, {}
    for e in scenario.robots:
        z_off = scenario.surface_profile(*st["pos"][e.id])[0] if scenario.surface_profile else 0.0
        rp, bp = _robot_snapshot_parts(st["pos"][e.id], st["yaw"][e.id], z_off, e.spec, st["intake_ext"][e.id], st["lift_ext"][e.id])
        eg = scenario.endgame_targets.get(e.alliance)
        touches = [{"part": "ROBOT", "other": eg.key, "kind": "SUPPORT"}] if (st["latched"][e.id] is not None and eg is not None) else []
        r_dict[e.id] = {"alliance": e.alliance, "slot": e.slot, "parts": {"ROBOT": rp, "BUMPERS": bp}, "touches": touches}
        for idx in st["held"][e.id]:
            held_owner[scenario.stock[idx].piece_id] = e.id
    pieces = {
        s.piece_id: ({"kind": s.kind, "at": list(st["stock_pos"][i]), "holder": held_owner[s.piece_id], "borne_by": held_owner[s.piece_id]}
                     if s.piece_id in held_owner else {"kind": s.kind, "at": list(st["stock_pos"][i])})
        for i, s in enumerate(scenario.stock)
    }
    snap = {"t": round(t_now, 9), "robots": r_dict, "pieces": pieces}
    if events:
        snap["events"] = events
    if first and tie_breaks:
        snap["tie_breaks"] = dict(tie_breaks)
    return snap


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
    duration_s = match_end if seconds is None else float(seconds)

    st = _init_state(scenario)
    lead_states = sorted({lead["state"] for r in schedule["readings"] for lead in r.get("credit_leads", ())})
    tie_breaks = {s: st["rng"].choice(("BLUE", "RED")) for s in lead_states}
    credit_state, active_windows = (lead_states[0] if lead_states else None), []
    tracker = TimeBuckets([e.id for e in scenario.robots])
    ordered_ids = [s.piece_id for s in scenario.stock]
    native_frames, live_violations, visual_frames, ai_frames = [], [], [], []

    def window_fn(alliance: str, now: float):
        if now < auto_end or not credit_state:
            return True, 0.0
        if referee.forecast_event_credit(credit_state, alliance, now + 2.2)["readings"][0]["eligible"] is True:
            return True, 0.0
        return False, next((w["start"] - now for w in active_windows if w.get("alliance") == alliance and w["start"] > now), None)

    steps = round(duration_s / dt)
    for step in range(steps + 1):
        t = round(step * dt, 9)
        phase = next((p for p in phases if p["start"]["si"] <= t < p["end"]["si"]), phases[-1])
        enabled = phase["control"] != "NO_CONTROL" and t < match_end
        events = _advance_flights(st["flights"], st["stock_pos"], ordered_ids, st["in_flight"], st["scores"], st["rng"], t, scenario.piece_radius_m)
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
                obs, coords, planned, w_open = build_tactical_observation(
                    e, scenario, t=t, auto_end=auto_end, match_end=match_end, phase_ctrl=phase["control"],
                    enabled=enabled, pos=st["pos"][e.id], vel=st["vel"][e.id], yaw=st["yaw"][e.id], odo=st["odo"][e.id],
                    env=st["envelopes"][e.id], held_ids=tuple(scenario.stock[i].piece_id for i in st["held"][e.id]),
                    latched=st["latched"][e.id] is not None, stock_xyz=st["stock_pos"], all_held_idx=all_held,
                    in_flight_idx=st["in_flight"], claimed=claimed[e.alliance], agents_now=agents,
                    held_counts=held_counts, active_actions=act_map, pin_timers=st["pin_timers"],
                    scores=st["scores"], alliance_signals=st["signals"][e.alliance], window_fn=window_fn,
                )
                st["ai_state"][e.id], dec, st["paths"][e.id], d_counts = step_robot_decision(
                    e, scenario, st["ai_state"][e.id], obs, st["driver_rt"][e.id], claimed[e.alliance],
                    planned, st["envelopes"][e.id], agents, st["signals"][e.alliance],
                )
                st["ai_dec"][e.id], st["ctx"][e.id] = dec, {"coords": coords, "planned": planned, "window_open": w_open}
                st["replan"][e.id] = False
            if dec.goal_id and dec.action in ("drive_to_stock", "collect"):
                claimed[e.alliance].add(dec.goal_id)
            vel_cmd, tgt_yaw, esc = _steer_robot(e, scenario, st, dec, agents, t, enabled)
            _step_ports(e, scenario, st, dec, all_held, t, enabled)
            if step < steps:
                _integrate_pose(e, scenario, st, vel_cmd, tgt_yaw, dt, enabled)
            tracker.step(
                e.id, dt, enabled, st["latched"][e.id] is not None, dec.action,
                escaped=esc, confirm_timeout=(dec.reason == "confirm_timeout"),
                double_commit=d_counts["double_commit"], hesitation=d_counts["hesitation"],
                pin_reset=(dec.fault_tag == "pin-reset"), corridor_block=(dec.fault_tag == "corridor-deny"),
            )
        if step in (0, steps) or t in sched_times or events:
            snap = _build_snapshot(scenario, st, t, events, tie_breaks, not native_frames)
            reply = referee.step(snap)
            native_frames.append(snap)
            for rd in reply["readings"]:
                if credit_state and any(l["state"] == credit_state for l in rd.get("credit_leads", ())):
                    active_windows = referee.active_credit_windows(credit_state)["readings"][0]["windows"]
                live_violations.extend({"t": round(t, 4), **v} for v in rd.get("violations", ()))
        if save_frames:
            visual_frames.append({"t": round(t, 4), "robotPoses": {e.id: [st["pos"][e.id][0], st["pos"][e.id][1], e.spec.ground_clearance_m, cos(st["yaw"][e.id] * 0.5), 0.0, 0.0, sin(st["yaw"][e.id] * 0.5)] for e in scenario.robots}, "centersM": [[round(c, 4) for c in p] for p in st["stock_pos"]]})
            ai_frames.append({
                "t": round(t, 4),
                "robots": {
                    e.id: {
                        "action": st["ai_dec"][e.id].action,
                        "module": st["ai_dec"][e.id].module,
                        "goal": st["ai_dec"][e.id].goal_id,
                        "reason": st["ai_dec"][e.id].reason,
                        "driver": e.driver.id,
                        "fault": st["ai_dec"][e.id].fault_tag,
                        "heldCount": len(st["held"][e.id]),
                        "capacity": e.spec.capacity,
                        "latched": st["latched"][e.id] is not None,
                        "pathXY": [[round(x, 3), round(y, 3)] for x, y in st["paths"][e.id]],
                    }
                    for e in scenario.robots
                },
            })

    live_outcome = referee.end()
    if verify_replay:
        replay = (Referee(season, field, running=False).run_rehearsal(native_frames, scenario.robots[0].alliance, scenario.robots[0].slot, scenario.match_level, scenario.physical_events)
                  if is_solo else Referee(season, field, running=False).run(native_frames, scenario.match_level, scenario.physical_events))
        if live_outcome != replay:
            raise AssertionError("Kinematic live referee and independent replay disagreed")
    return {
        "scenarioId": scenario.id, "title": scenario.title, "scope": scenario.scope, "stepS": dt, "durationS": duration_s,
        "independentNativeReplay": verify_replay, "modelVersion": live_outcome["model_version"], "activeCreditWindows": active_windows,
        "summary": summarize_match_outcome("kinematic", live_outcome, scenario, time.monotonic() - t0, st, tracker),
        "liveViolations": live_violations, "nativeOutcome": live_outcome, "frames": visual_frames, "aiFrames": ai_frames,
    }
