"""Kinematic concept-match port, flight, and staffed-supply stepping helpers.

Extracted from ``concept_kinematic.py`` to keep both modules concise and acyclic.
"""

from math import cos, hypot, sin

from .ai_targets import _compatible_output
from .concept_endgame import (
    _target_z,
    compute_climb_stage_progress,
    effective_climb_duration_s,
    normalize_climb_period,
    resolve_award_id_for_climb,
    resolve_target_ladder,
)
from .concept_endgame_dock import elevated_lift_for_target, find_post_climb_place_target
from .concept_field import launch_zone_allows
from .concept_geometry import push_out_of_polygons_and_boundary
from .concept_human_routes import emit_human_delivery, solve_over_barrier_arc
from .concept_lead_aim import record_shot_outcome as _record_shot_outcome, try_release_ranged_shot
from .concept_spec import GRAVITY, ConceptMatchScenario, ConceptRobotSpec, RobotEntry


def _robot_snapshot_parts(
    pos_xy: tuple[float, float], yaw: float, z_off: float, spec: ConceptRobotSpec, intake_ext: float, lift_ext: float,
    *, held_count: int = 0,
) -> tuple[dict, dict]:
    hx, hy = spec.frame_x_m / 2.0 + spec.bumper_m, spec.frame_y_m / 2.0 + spec.bumper_m
    is_under = getattr(spec.intake, "mount", "over-bumper") == "under-bumper"
    ex, c, s = (0.0 if is_under else max(0.0, intake_ext)), cos(yaw), sin(yaw)
    px, py = pos_xy

    def _xf(corners):
        return [[px + c * cx - s * cy, py + s * cx + c * cy] for cx, cy in corners]

    uh = spec.effective_upright_height_m(held_count=held_count, active_height_m=(spec.stowed_height_m + lift_ext if lift_ext > 0.0 else None))
    rp = {"plan": _xf(((-hx, -hy), (hx + ex, -hy), (hx + ex, hy), (-hx, hy))), "band": [z_off, z_off + uh], "upright_height_m": uh}
    bp = {"plan": _xf(((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))), "band": [z_off + 0.056, z_off + 0.156], "upright_height_m": 0.10}
    return rp, bp


def _finish_piece(fl: dict, idx: int, st: dict, radius: float, t_now: float, out_flights: list[dict] | None = None) -> None:
    after = fl.get("after_score", "return")
    if after == "leave":
        st["inactive_stock"].add(idx)
        st["cleared_pieces"].add(st["all_stock"][idx].piece_id)
        st["in_flight"].discard(idx)
    elif after.startswith("supply:"):
        sup_id = after.split(":", 1)[1]
        st["inactive_stock"].add(idx)
        st["cleared_pieces"].add(st["all_stock"][idx].piece_id)
        if sup_id in st["supply_queues"]:
            st["supply_queues"][sup_id].append(idx)
        st["in_flight"].discard(idx)
    else:
        y_lo, y_hi = fl.get("return_y_band", (-1.1, 1.1))
        ret_x = float(fl["return_x"])
        cx, cy = fl.get("center_xy", (0.0, 0.0))
        if abs(ret_x) <= 0.1 and abs(cx) <= 0.25:
            cur_q = st.get("return_cursor", 0)
            st["return_cursor"] = cur_q + 1
            qx, qy = ((1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0))[cur_q % 4]
            ex = cx + qx * st["rng"].uniform(1.35, 2.05)
            ey = cy + qy * st["rng"].uniform(1.15, 1.85)
            sx = cx + qx * 0.95
            sy = cy + qy * 0.95
        else:
            ex = ret_x + st["rng"].uniform(-0.3, 0.3)
            ey = st["rng"].uniform(y_lo, y_hi)
            cur = st["stock_pos"][idx]
            sx = float(cur[0]) if abs(float(cur[0]) - ex) >= 0.25 else (ret_x + (0.65 if ret_x >= 0.0 else -0.65))
            sy = max(y_lo, min(y_hi, float(cur[1]) * 0.35))
        polys = st.get("polygons") or st.get("solid_polygons") or ()
        boundary = st.get("boundary") or st.get("boundary_xy") or ()
        if polys or boundary:
            (ex, ey), _ = push_out_of_polygons_and_boundary(
                (ex, ey), radius + 0.02, 0.0, 2.0 * radius + 0.05, polys, boundary,
            )
            (sx, sy), _ = push_out_of_polygons_and_boundary(
                (sx, sy), radius + 0.02, 0.0, 2.0 * radius + 0.05, polys, boundary,
            )
        st["stock_pos"][idx] = [sx, sy, radius]
        st["in_flight"].add(idx)
        roll_fl = {
            "kind": "rollout", "idx": idx, "start_xy": (sx, sy), "land_xy": (ex, ey),
            "t0": t_now, "t_land": t_now + 0.85,
        }
        (out_flights if out_flights is not None else st["flights"]).append(roll_fl)


def _advance_flights(st: dict, t: float) -> list[dict]:
    events, remaining = [], []
    for fl in st["flights"]:
        idx = fl["idx"]
        seed = st["all_stock"][idx]
        radius = st["piece_specs"][seed.kind].radius_m if seed.kind in st["piece_specs"] else st["default_radius"]
        if fl["kind"] == "bank":
            lx, ly, lz = fl["land_xyz"]
            if t >= fl["t_land"] - 1e-9:
                pool = st.get("buffer_pool")
                deposited = pool.deposit(
                    fl["alliance"], fl["buffer_key"], idx, seed.piece_id,
                    t=t, robot_id=fl["robot"], route_id=fl.get("route_id", ""),
                ) if pool is not None else False
                pose = pool.storage_pose(fl["alliance"], fl["buffer_key"]) if (pool is not None and deposited) else (lx, ly, lz)
                st["stock_pos"][idx] = list(pose or (lx, ly, lz))
                st["inactive_stock"].add(idx)
                st["cleared_pieces"].add(seed.piece_id)
                st["in_flight"].discard(idx)
                st["piece_visibility_dirty"] = True
                continue
            u = max(0.0, min(1.0, (t - fl["t0"]) / max(1e-6, fl["t_land"] - fl["t0"])))
            sx, sy = fl["start_xy"]
            st["stock_pos"][idx] = [sx + (lx - sx) * u, sy + (ly - sy) * u, max(0.06, min(0.18, lz))]
            remaining.append(fl)
            continue
        if fl["kind"] == "rollout":
            if t >= fl["t_land"] - 1e-9:
                lx, ly = fl["land_xy"]
                st["stock_pos"][idx] = [lx, ly, radius]
                st["in_flight"].discard(idx)
                continue
            dur = max(1e-6, fl["t_land"] - fl["t0"])
            u = max(0.0, min(1.0, (t - fl["t0"]) / dur))
            s = u * (2.0 - u)
            sx, sy = fl["start_xy"]
            lx, ly = fl["land_xy"]
            st["stock_pos"][idx] = [sx + (lx - sx) * s, sy + (ly - sy) * s, radius]
            remaining.append(fl)
            continue
        if fl["kind"] == "shot":
            if fl["hit"] and not fl["entered"] and t >= fl["t_entry"] - 1e-9:
                fl["entered"], fl["entry_at"] = True, round(min(t, max(fl["t_entry"], st["last_snap_t"] + 1e-4)), 4)
                events.append({"key": fl["opening_key"], "at": fl["entry_at"], "piece": seed.piece_id, "robot": fl["robot"], "direction": "FORWARD", "alliance": fl["alliance"]})
                if not fl["sensor_key"]:
                    st["scores"][fl["alliance"]] += 1.0
                    if fl["robot"] is None:
                        st["human_scored"] = st.get("human_scored", 0) + 1
                    _finish_piece(fl, idx, st, radius, t, remaining)
                    continue
            elif fl["hit"] and fl["entered"] and t >= fl["t_beam"] - 1e-9:
                st["scores"][fl["alliance"]] += 1.0
                if fl["robot"] is None:
                    st["human_scored"] = st.get("human_scored", 0) + 1
                beam_at = round(min(t, max(fl["t_beam"], fl["entry_at"] + 1e-4, st["last_snap_t"] + 1e-4)), 4)
                events.append({"key": fl["sensor_key"], "at": beam_at, "piece": seed.piece_id, "robot": fl["robot"],
                               "direction": "FORWARD", "entry": {"key": fl["opening_key"], "at": fl["entry_at"]}, "alliance": fl["alliance"]})
                _finish_piece(fl, idx, st, radius, t, remaining)
                continue
            elif not fl["hit"] and t >= fl["t_entry"]:
                y_lo, y_hi = fl.get("return_y_band", (-1.1, 1.1))
                drop_xy = fl.get("drop_xy")
                if drop_xy is not None:
                    st["stock_pos"][idx] = [float(drop_xy[0]), float(drop_xy[1]), radius]
                else:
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


def _match_kinematic_person(st: dict, alliance: str) -> str | None:
    roster = st.get("people_roster") or {}
    al = alliance.upper()
    return next((pid for pid, row in roster.items() if str(row.get("alliance", "")).upper() == al), None)


def _emit_supply_delivery(scenario, st, sup, seed, idx, slot_idx, t):
    dx, dy, dz = sup.drop_xyz
    rkind = getattr(sup, "route_kind", "chute")
    arr_xyz = sup.drop_xyz
    from .concept_metrics import chute_slot_lateral_offsets, resolve_chute_slots_xy

    if sup.chute_top_xyz is not None:
        cdx, cdy = float(sup.chute_dir_xyz[0]), float(sup.chute_dir_xyz[1])
        hn = hypot(cdx, cdy) or 1.0
        tx, ty = -cdy / hn, cdx / hn
        offsets = chute_slot_lateral_offsets(sup.chute_width_m, sup.chute_slots)
        lat_slot = offsets[slot_idx] if 0 <= slot_idx < len(offsets) else 0.0
        slots_xy = resolve_chute_slots_xy(sup)
        land_x, land_y = slots_xy[slot_idx] if 0 <= slot_idx < len(slots_xy) else (dx, dy)
        top_x, top_y = sup.chute_top_xyz[0] + tx * lat_slot, sup.chute_top_xyz[1] + ty * lat_slot
        arr_xyz = (land_x, land_y, dz)
        st["in_flight"].add(idx)
        st["stock_pos"][idx] = [top_x, top_y, sup.chute_top_xyz[2]]
        st["flights"].append({
            "kind": "rollout", "idx": idx, "sup_id": sup.supply_id, "slot_idx": slot_idx,
            "start_xy": (top_x, top_y),
            "land_xy": (land_x + st["rng"].uniform(-0.03, 0.03), land_y + st["rng"].uniform(-0.03, 0.03)),
            "t0": t, "t_land": t + 0.75,
        })
    elif rkind in ("over_wall", "over_wall_score"):
        rel_xyz = sup.release_xyz or (dx - sup.chute_dir_xyz[0] * 1.5, dy - sup.chute_dir_xyz[1] * 1.5, 1.25)
        tgt = next((tg for tg in scenario.alliance_scoring_targets(sup.alliance) if not sup.target_key or tg.opening_key == sup.target_key), None)
        hit = bool(rkind == "over_wall_score" and tgt is not None and st["rng"].random() <= getattr(sup, "throw_success", 0.70))
        if rkind == "over_wall_score":
            st["human_shots"] = st.get("human_shots", 0) + 1
        aim = tgt.center_xyz if (hit and tgt is not None) else sup.drop_xyz
        arr_xyz = aim
        vel, fl_s, _ = solve_over_barrier_arc(rel_xyz, aim, 2.08)
        st["in_flight"].add(idx)
        st["stock_pos"][idx] = list(rel_xyz)
        if hit and tgt is not None:
            st["flights"].append({
                "kind": "shot", "idx": idx, "robot": None, "alliance": sup.alliance, "opening_key": tgt.opening_key,
                "sensor_key": tgt.sensor_key, "return_x": tgt.return_x_m, "return_y_band": tgt.return_y_band_m,
                "center_xy": (float(tgt.center_xyz[0]), float(tgt.center_xyz[1])),
                "after_score": tgt.resolved_after_score, "muzzle": rel_xyz, "vel": vel, "t0": t,
                "t_entry": t + fl_s, "t_beam": t + fl_s + 0.12, "hit": True, "entered": False, "entry_at": None,
            })
        else:
            st["flights"].append({
                "kind": "toss", "idx": idx, "muzzle": rel_xyz, "vel": vel, "t0": t, "t_land": t + fl_s,
                "land_xy": (aim[0], aim[1]),
            })
    else:
        st["stock_pos"][idx] = [dx + st["rng"].uniform(-0.12, 0.12), dy + st["rng"].uniform(-0.12, 0.12), dz]
    person_id = _match_kinematic_person(st, sup.alliance)
    if person_id and getattr(sup, "opening_key", ""):
        rel = sup.release_xyz or sup.rack_xyz or sup.chute_top_xyz or (dx - sup.chute_dir_xyz[0] * 0.5, dy - sup.chute_dir_xyz[1] * 0.5, dz)
        outline = (st.get("opening_outlines") or {}).get(sup.opening_key, ())
        res = emit_human_delivery(
            piece_id=seed.piece_id, piece_kind=seed.kind, person_id=person_id,
            release_xyz=rel, arrival_xyz=arr_xyz, opening_key=sup.opening_key,
            opening_through=getattr(sup, "opening_through", (-1.0, 0.0, 0.0)),
            t_rel=t, t_cross=t + 0.04, t_arrive=t + 0.14, opening_outline=outline, route_kind=rkind,
        )
        st.setdefault("pending_human_events", []).append({**res["crossing_event"], "_cross_xyz": res["cross_xyz"]})
        st.setdefault("pending_human_deliveries", []).append({**res["delivery"], "_arrive_xyz": arr_xyz})
        st.setdefault("replay_events", []).append({
            "kind": "human_delivery", "t": round(t, 3), "piece": seed.piece_id, "person": person_id,
            "routeId": getattr(sup, "route_id", ""), "routeKind": rkind, "direction": res["direction"],
            **({"arc": res["ballistic_arc"]} if res["ballistic_arc"] else {}),
        })


def _step_staffed_supplies(
    scenario: ConceptMatchScenario, st: dict, t: float, enabled: bool, phase_ctrl: str = "DRIVER_OPERATED",
) -> None:
    if not enabled or not scenario.staffed_supplies:
        return
    from .concept_human_transport import find_waiting_slot_request

    all_held = {idx for lst in st["held"].values() for idx in lst}
    robot_held_counts = {e.id: len(st["held"][e.id]) for e in scenario.robots}
    buffer_pool, active_als = st.get("buffer_pool"), {e.alliance.upper() for e in scenario.robots}
    for sup in scenario.staffed_supplies:
        if (active_als and sup.alliance.upper() not in active_als) or (sup.blocked_in_auto and phase_ctrl == "AUTONOMOUS"):
            continue
        q = st["supply_queues"].get(sup.supply_id)
        avail = buffer_pool.available_for_supply(sup, st["supply_queues"]) if buffer_pool is not None else len(q or ())
        if avail <= 0 or t + 1e-9 < st["supply_next"][sup.supply_id]:
            continue
        dx, dy, _ = sup.drop_xyz
        uncollected_xys = [
            (st["stock_pos"][idx][0], st["stock_pos"][idx][1])
            for idx, seed in enumerate(st["all_stock"])
            if idx not in st["inactive_stock"] and idx not in all_held and idx not in st["in_flight"] and seed.kind == sup.kind
        ]
        slot_idx = 0
        if sup.chute_top_xyz is not None:
            active_flights = [fl for fl in st["flights"] if fl.get("sup_id") == sup.supply_id]
            active_slots = {int(fl.get("slot_idx", 0)) for fl in active_flights}
            in_flight_counts: dict[int, int] = {}
            for fl in active_flights:
                si = int(fl.get("slot_idx", 0))
                in_flight_counts[si] = in_flight_counts.get(si, 0) + 1
            matched_slot = find_waiting_slot_request(
                sup, scenario, st["pos"], robot_held_counts, st["ai_dec"],
                active_slots, uncollected_xys, in_flight_counts,
            )
            if matched_slot is None:
                continue
            slot_idx = matched_slot
        elif sum(1 for px, py in uncollected_xys if hypot(px - dx, py - dy) <= 0.85) >= sup.max_uncollected:
            continue
        if buffer_pool is not None:
            popped = buffer_pool.pop_for_supply(sup, st["supply_queues"])
            if popped is None:
                continue
            idx, _ = popped
        else:
            idx = q.pop(0)
        st["inactive_stock"].discard(idx)
        seed = st["all_stock"][idx]
        st["cleared_pieces"].discard(seed.piece_id)
        _emit_supply_delivery(scenario, st, sup, seed, idx, slot_idx, t)
        st["supply_next"][sup.supply_id] = t + sup.interval_s
        st["piece_visibility_dirty"] = True


def _step_intake(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, all_held: set[int], t: float, dt: float, enabled: bool, in_band: bool) -> None:
    rid, spec, pos = entry.id, entry.spec, st["pos"][entry.id]
    if not (enabled and dec.action in ("collect", "drive_to_stock") and not in_band and len(st["held"][rid]) < spec.capacity):
        st["intake_dwell"][rid] = 0.0
        return
    held_kinds = [st["all_stock"][i].kind for i in st["held"][rid]]
    px, py = pos[0], pos[1]
    max_r = spec.frame_x_m / 2.0 + spec.bumper_m + max((ip.extension_m for ip in spec.inputs), default=0.0) + 0.36
    can_hold_by_kind: dict[str, bool] = {}
    nearby = []
    for idx, seed in enumerate(st["all_stock"]):
        if idx in all_held or idx in st["in_flight"] or idx in st["inactive_stock"]:
            continue
        if seed.alliance is not None and seed.alliance != entry.alliance:
            continue
        p = st["stock_pos"][idx]
        if abs(p[0] - px) > max_r or abs(p[1] - py) > max_r:
            continue
        ok = can_hold_by_kind.get(seed.kind)
        if ok is None:
            ok = spec.can_hold_piece(seed.kind, held_kinds)
            can_hold_by_kind[seed.kind] = ok
        if not ok:
            continue
        inp = spec.matching_input(seed.kind, p[2])
        if inp is None:
            continue
        dist = hypot(p[0] - px, p[1] - py)
        lip_extra = spec.bumper_m if getattr(inp, "mount", "over-bumper") == "under-bumper" else 0.0
        axis_half = 0.5 * (spec.frame_x_m if inp.face in ("front", "back") else spec.frame_y_m)
        if dist <= axis_half + lip_extra + max(0.0, inp.extension_m) + 0.36:
            nearby.append((dist, idx, inp))
    nearby.sort(key=lambda row: row[0])
    if not nearby:
        st["intake_dwell"][rid] = 0.0
        return
    st["intake_dwell"][rid] += dt
    for _, idx, inp in nearby:
        seed = st["all_stock"][idx]
        if not spec.can_hold_piece(seed.kind, held_kinds):
            continue
        eff_in_s = scenario.rate_limits.effective_intake_s(inp.seconds_per_piece)[0] if scenario.rate_limits else inp.seconds_per_piece
        if st["intake_dwell"][rid] + 1e-9 < eff_in_s:
            break
        st["intake_dwell"][rid] -= eff_in_s
        st["held"][rid].append(idx)
        held_kinds.append(seed.kind)
        all_held.add(idx)
        st["held_since"][idx] = t
        st["captured"][rid].append({"t": round(t, 4), "robot": rid, "piece": seed.piece_id})
        st["piece_visibility_dirty"] = True


def _step_bank_release(entry: RobotEntry, st: dict, idx: int, t_rel: float) -> bool:
    rid = entry.id
    bt = st["meta"].get(rid, {}).get("bank_target")
    if bt is None:
        return False
    pool = st.get("buffer_pool")
    if pool is not None and not pool.has_space(entry.alliance, bt.key):
        return False
    lanes = getattr(bt, "lane_drops_xyz", ()) or (bt.drop_xyz,)
    cur = st.setdefault("bank_cursor", {}).get(rid, 0)
    st["bank_cursor"][rid] = cur + 1
    drop_xyz = lanes[cur % len(lanes)]
    pos = st["pos"][rid]
    st["held"][rid].pop(0)
    st["held_since"].pop(idx, None)
    st["in_flight"].add(idx)
    st["stock_pos"][idx] = [pos[0], pos[1], max(0.08, min(0.14, drop_xyz[2]))]
    st["flights"].append({
        "kind": "bank", "idx": idx, "robot": rid, "alliance": entry.alliance,
        "buffer_key": bt.key, "route_id": bt.route_id, "start_xy": pos,
        "land_xyz": drop_xyz, "t0": t_rel, "t_land": t_rel + 0.45,
    })
    pid = st["all_stock"][idx].piece_id
    st["banked"][rid] = st.get("banked", {}).get(rid, 0) + 1
    st["released"][rid].append({
        "t": round(t_rel, 4), "robot": rid, "piece": pid,
        "kind": "bank", "route_id": bt.route_id, "target": bt.key,
    })
    return True


def _step_deliver(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, t: float, dt: float, enabled: bool, phase_ctrl: str = "DRIVER_OPERATED") -> dict[str, bool]:
    flags = {"no_solution": False, "launch_zone_refusal": False}
    rid, spec, pos, yaw = entry.id, entry.spec, st["pos"][entry.id], st["yaw"][entry.id]
    meta = st["meta"].get(rid, {})
    tgt = meta.get("score_target")
    out_p = meta.get("output_port") or spec.output
    if not (enabled and dec.action in ("deliver", "ferry_release", "bank_release") and st["held"][rid]):
        st["deliver_dwell"][rid] = 0.0
        if dec.action not in ("climb", "block_shot") and st["latched"][rid] is None:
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
        if dec.action == "bank_release":
            if not _step_bank_release(entry, st, idx, t_rel):
                break
            st["deliver_dwell"][rid] -= eff_out_s
            shot_i += 1
            continue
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
            lift_s = (max(0.0, tgt.center_xyz[2] - spec.stowed_height_m) / out_p.lift_rate_mps) if out_p.lift_rate_mps else 0.0
            req_place_s = eff_out_s + lift_s
            goal_ext = min(max(0.0, spec.max_height_m - spec.stowed_height_m), max(0.0, tgt.center_xyz[2] - spec.stowed_height_m))
            if st["deliver_dwell"][rid] + 1e-9 < req_place_s:
                if goal_ext > 0.0 and req_place_s > 0.0:
                    st["lift_ext"][rid] = goal_ext * min(1.0, st["deliver_dwell"][rid] / req_place_s)
                    st["peak_height"][rid] = max(st["peak_height"][rid], spec.stowed_height_m + st["lift_ext"][rid])
                break
            st["lift_ext"][rid] = goal_ext
            st["peak_height"][rid] = max(st["peak_height"][rid], spec.stowed_height_m + st["lift_ext"][rid])
            st["deliver_dwell"][rid] -= req_place_s
            st["held"][rid].pop(0)
            st["held_since"].pop(idx, None)
            pid = st["all_stock"][idx].piece_id
            hit = st["rng"].random() <= min(1.0, out_p.success_fraction * scenario.accuracy_scale)
            if hit:
                st["scores"][entry.alliance] += 1.0
                if tgt.resolved_after_score == "rest":
                    sk, p_dim = st["all_stock"][idx].kind, st["piece_specs"].get(st["all_stock"][idx].kind)
                    p_h = p_dim.height_m if p_dim is not None else 0.307
                    rz = st["placements"].next_stack_z(tgt.support_key, float(tgt.center_xyz[2]), p_h, max_height_m=out_p.place_height_max_m) if (tgt.support_key and tgt.support_key.split(" ", 1)[0] in st["placements"].rules.stackable_things) else float(tgt.center_xyz[2])
                    st["stock_pos"][idx] = [float(tgt.center_xyz[0]), float(tgt.center_xyz[1]), rz]
                    st["inactive_stock"].add(idx)
                    st["pending_states"].extend(st["placements"].record_placement(tgt.resolved_id, entry.alliance, pid, tgt.support_key, piece_kind=sk, release_height_max_m=out_p.place_height_max_m, piece_height_m=p_h))
                else:
                    if tgt.opening_key:
                        st["pending_events"].append({"key": tgt.opening_key, "at": round(t_rel, 4), "piece": pid, "robot": rid, "direction": "FORWARD", "alliance": entry.alliance})
                    _finish_piece({"after_score": tgt.resolved_after_score, "return_x": tgt.return_x_m, "return_y_band": tgt.return_y_band_m, "center_xy": (float(tgt.center_xyz[0]), float(tgt.center_xyz[1]))}, idx, st, st["default_radius"], t_rel)
                if (bt := st.get("balance_tracker")) is not None:
                    b_ev, b_st = bt.record_piece_placed(tgt.support_key or tgt.opening_key, entry.alliance, pid, rid, t_rel, phase_ctrl)
                    st["pending_events"].extend(b_ev)
                    st["pending_states"].extend(b_st)
            else:
                st["stock_pos"][idx] = [pos[0], pos[1], st["default_radius"]]
            st["released"][rid].append({"t": round(t_rel, 4), "robot": rid, "piece": pid, "kind": "place", "target": tgt.resolved_id})
            st["replan"][rid] = True
            shot_i += 1
            continue
        if meta.get("reserve_post_climb_piece") and len(st["held"][rid]) <= 1:
            break
        rp, bp = _robot_snapshot_parts(pos, yaw, 0.0, spec, st["intake_ext"][rid], st["lift_ext"][rid], held_count=len(st["held"][rid]))
        if not launch_zone_allows(st["launch_guards"], entry.alliance, tgt.opening_key, {"ROBOT": rp, "BUMPERS": bp}):
            flags["launch_zone_refusal"] = True
            st["replan"][rid] = True
            break
        if not try_release_ranged_shot(entry, scenario, st, tgt, out_p, idx, t_rel, eff_out_s, flags):
            break
        shot_i += 1
    return flags


def _step_post_climb_place(entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, t: float, enabled: bool) -> None:
    rid, spec = entry.id, entry.spec
    latched_t = st["latched"][rid]
    if not (enabled and spec.endgame.enabled and latched_t is not None and st["held"][rid]):
        return
    pc_map = st.setdefault("post_climb_placed", {})
    if pc_map.get(rid) == latched_t:
        return
    eg_tgt = st["meta"].get(rid, {}).get("endgame_target")
    elevated = elevated_lift_for_target(spec, eg_tgt)
    held_idx = st["held"][rid][0]
    found = find_post_climb_place_target(
        entry, scenario, st["pos"][rid], elevated, st.get("placements"),
        st["all_stock"][held_idx].kind, _compatible_output,
    )
    if found is None:
        return
    pc_tgt, pc_out = found
    if t - float(latched_t) + 1e-9 < float(pc_out.seconds_per_piece) + 0.6:
        return
    pc_map[rid] = latched_t
    idx = st["held"][rid].pop(0)
    st["held_since"].pop(idx, None)
    pid = st["all_stock"][idx].piece_id
    hit = st["rng"].random() <= min(1.0, float(pc_out.success_fraction) * float(scenario.accuracy_scale))
    if hit:
        st["scores"][entry.alliance] += 1.0
        if pc_tgt.resolved_after_score == "rest":
            st["stock_pos"][idx] = [float(pc_tgt.center_xyz[0]), float(pc_tgt.center_xyz[1]), float(pc_tgt.center_xyz[2])]
            st["inactive_stock"].add(idx)
            st["pending_states"].extend(st["placements"].record_placement(pc_tgt.resolved_id, entry.alliance, pid, pc_tgt.support_key))
        else:
            if pc_tgt.opening_key:
                st["pending_events"].append({"key": pc_tgt.opening_key, "at": round(t, 4), "piece": pid, "robot": rid, "direction": "FORWARD", "alliance": entry.alliance})
            _finish_piece(
                {"after_score": pc_tgt.resolved_after_score, "return_x": pc_tgt.return_x_m, "return_y_band": pc_tgt.return_y_band_m, "center_xy": (float(pc_tgt.center_xyz[0]), float(pc_tgt.center_xyz[1]))},
                idx, st, st["default_radius"], t,
            )
    else:
        st["stock_pos"][idx] = [st["pos"][rid][0], st["pos"][rid][1], st["default_radius"]]
    st["released"][rid].append({"t": round(t, 4), "robot": rid, "piece": pid, "kind": "place", "target": pc_tgt.resolved_id, "postClimb": True})
    st["piece_visibility_dirty"] = True


def _step_ports(
    entry: RobotEntry, scenario: ConceptMatchScenario, st: dict, dec, all_held: set[int], t: float, dt: float, enabled: bool,
    phase_ctrl: str = "DRIVER_OPERATED",
) -> dict[str, bool]:
    rid, spec, pos = entry.id, entry.spec, st["pos"][entry.id]
    in_band = (scenario.passage_band_check or (lambda _p: False))((pos[0], pos[1], 0.0))
    dep_in = (dec.intake_deployed and not in_band) or (scenario.force_illegal_extension and t >= 0.8)
    st["intake_ext"][rid] = spec.intake.extension_m if (dep_in and enabled) else 0.0
    st["peak_ext"][rid] = max(st["peak_ext"][rid], st["intake_ext"][rid])
    _step_intake(entry, scenario, st, dec, all_held, t, dt, enabled, in_band)
    if dec.action == "block_shot" and enabled:
        st["lift_ext"][rid] = max(0.0, spec.max_height_m - spec.stowed_height_m)
        st["peak_height"][rid] = max(st["peak_height"][rid], spec.stowed_height_m + st["lift_ext"][rid])
    flags = _step_deliver(entry, scenario, st, dec, t, dt, enabled, phase_ctrl=phase_ctrl)
    if spec.endgame.enabled and enabled and dec.action == "unlatch" and st["latched"][rid] is not None:
        for cl in reversed(st.setdefault("climbs", {}).setdefault(rid, [])):
            if cl.get("unlatchedAtS") is None:
                cl["unlatchedAtS"] = round(t, 3)
                break
        st["latched"][rid] = None
        st["latched_key"][rid] = None
        st.setdefault("post_climb_placed", {})[rid] = None
        st.setdefault("latched_period", {})[rid] = None
        st["climb_start"][rid] = None
        st.setdefault("climb_stage_idx", {})[rid] = 0
        st.setdefault("climb_stage_key", {})[rid] = None
        st.setdefault("z_off", {})[rid] = 0.0
        st["lift_ext"][rid] = 0.0
        st["piece_visibility_dirty"] = True
        st["replan"][rid] = True
    elif spec.endgame.enabled and enabled and dec.action == "climb" and st["latched"][rid] is None:
        eg = st["meta"].get(rid, {}).get("endgame_target")
        if eg is not None and _target_z(eg) <= 0.04 and float(getattr(eg, "lift_body_bottom_m", 0.0)) < 0.04:
            return flags
        st["climb_start"][rid] = t if st["climb_start"][rid] is None else st["climb_start"][rid]
        if eg is not None:
            keys, _, rung_zs, hoist_zs = resolve_target_ladder(
                eg, scenario.alliance_endgame_targets(entry.alliance), spec.endgame, spec.max_height_m,
            )
        else:
            keys, rung_zs, hoist_zs = (("",), (spec.endgame.reach_height_m,), (0.12,))
        eff_dur = effective_climb_duration_s(spec.endgame, len(rung_zs))
        s_idx, lift_ext, z_off, done = compute_climb_stage_progress(
            t - st["climb_start"][rid], eff_dur, spec.stowed_height_m,
            spec.max_height_m, spec.endgame.reach_height_m, rung_zs, hoist_zs,
        )
        st["lift_ext"][rid] = lift_ext
        st.setdefault("z_off", {})[rid] = z_off
        st.setdefault("climb_stage_idx", {})[rid] = s_idx
        st.setdefault("climb_stage_key", {})[rid] = keys[s_idx] or None
        st["peak_height"][rid] = max(st["peak_height"][rid], spec.stowed_height_m + lift_ext)
        if done:
            cur_period = normalize_climb_period(phase_ctrl)
            st["latched"][rid] = t
            st["lift_ext"][rid] = 0.0
            tz = eg.target_xyz if (eg is not None and eg.ends_xyz is None and float(getattr(eg, "lift_body_bottom_m", 0.0)) >= 0.04) else ()
            st["z_off"][rid] = max(hoist_zs[-1], float(tz[2])) if (len(tz) >= 3 and isinstance(tz[2], (int, float))) else hoist_zs[-1]
            if len(tz) >= 2 and isinstance(tz[0], (int, float)) and isinstance(tz[1], (int, float)):
                st["pos"][rid] = (float(tz[0]), float(tz[1]))
            st.setdefault("latched_period", {})[rid] = cur_period
            st["piece_visibility_dirty"] = True
            if keys[-1]:
                st["latched_key"][rid] = keys[-1]
            st.setdefault("climbs", {}).setdefault(rid, []).append({
                "period": cur_period,
                "targetKey": keys[-1] or (eg.key if eg is not None else ""),
                "levelRank": eg.level_rank if eg is not None else 1,
                "latchedAtS": round(t, 3),
                "unlatchedAtS": None,
                "awardId": resolve_award_id_for_climb(eg, cur_period),
            })
    _step_post_climb_place(entry, scenario, st, t, enabled)
    return flags
