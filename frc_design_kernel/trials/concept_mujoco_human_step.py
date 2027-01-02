"""Season-neutral 3D MuJoCo opening passage watcher and post-score recirculation.

Extracted from ``concept_mujoco_ports.py`` to keep both modules under the 600-line ceiling.
Lazily imports NumPy only inside runtime methods.
"""

from __future__ import annotations

from math import hypot, sqrt
import random

from game_model.geometry_types import GeometryKind
from game_model.vocab import Alliance

from .concept_endgame import effective_climb_duration_s, normalize_climb_period, resolve_award_id_for_climb, resolve_target_ladder, rung_servo_delta
from .concept_geometry import push_out_of_polygons_and_boundary
from .concept_hopper import climber_mast_box_m
from .concept_human_routes import OffFieldBufferPool, build_people_roster
from .concept_human_transport import compute_human_frame_poses


def build_3d_visual_frame(
    t: float, scenario, data, drivers: dict, stock_bids: list[int],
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


def init_3d_human_context(season, field, scenario, ctx: dict) -> None:
    """Populate people roster, opening outlines, off-field buffer pool, and delivery queues on ``ctx``."""
    ctx["people_roster"] = build_people_roster(ctx.get("mannequins", ()), scenario.robots, season=season, field=field)
    outlines: dict[str, tuple] = {}
    if field is not None:
        for it in getattr(field, "items", ()) or ():
            if it.kind == GeometryKind.OPENING and getattr(it, "outline", ()):
                side = it.alliance.name.lower() if isinstance(it.alliance, Alliance) else "none"
                outlines[f"{it.of} {side} {it.copy}"] = tuple(it.outline)
    ctx["opening_outlines"] = outlines
    bank_targets = [
        bt for al in ("BLUE", "RED")
        for bt in (scenario.alliance_banking_targets(al) if hasattr(scenario, "alliance_banking_targets") else ())
    ]
    ctx["buffer_pool"] = OffFieldBufferPool(bank_targets)
    ctx["pending_banks"] = []
    ctx["banked"] = {e.id: 0 for e in scenario.robots}
    ctx["pending_human_events"] = []
    ctx["pending_human_deliveries"] = []
    ctx["pending_passage_events"] = []
    ctx["human_delivery_arcs"] = []
    ctx["crossing_piece_overrides"] = {}
    ctx["arrival_piece_overrides"] = {}
    ctx["human_shots"] = 0
    ctx["human_scored"] = 0
    ctx["replay_events"] = []
    ctx["last_snap_t"] = -1.0


def step_pending_banks(model, data, ctx: dict, t: float) -> None:
    """Detect physically banked pieces entering the off-field storage buffer and park them in ``OffFieldBufferPool``."""
    pending = ctx.get("pending_banks")
    pool = ctx.get("buffer_pool")
    if not pending or pool is None:
        return
    remaining: list[dict] = []
    for item in pending:
        bid = item["bid"]
        pos = data.xpos[bid]
        dx, dy, dz = item["drop_xyz"]
        dist_xy = hypot(float(pos[0]) - dx, float(pos[1]) - dy)
        elapsed = t - float(item["t0"])
        if dist_xy <= 0.48 or elapsed >= 1.50:
            idx = item["idx"]
            ok = pool.deposit(
                item["alliance"], item["buffer_key"], idx, item["pid"],
                t=t, robot_id=item["robot"], route_id=item["route_id"],
            )
            pose = pool.storage_pose(item["alliance"], item["buffer_key"]) if ok else item["drop_xyz"]
            ctx["inactive_idx"].add(idx)
            ctx["piece_visibility_dirty"] = True
            if pose is not None:
                ctx.setdefault("rack_poses", {})[idx] = pose
            gid = model.body_geomadr[bid]
            model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
            jnt = model.body_jntadr[bid]
            dadr = model.jnt_dofadr[jnt]
            data.qvel[dadr:dadr + 6] = 0.0
        else:
            remaining.append(item)
    pending[:] = remaining


def prepare_3d_human_snapshot_updates(ctx: dict, t: float, pending_events: list[dict], watchers: dict) -> list[dict]:
    """Drain due human crossing events, deliveries, and direct-throw passage events for ``t``."""
    last_t = float(ctx.get("last_snap_t", -1.0))
    ctx.setdefault("crossing_piece_overrides", {}).clear()
    ctx.setdefault("arrival_piece_overrides", {}).clear()
    due_cross = [ev for ev in ctx.get("pending_human_events", ()) if float(ev["at"]) <= t + 1e-9]
    if due_cross:
        ctx["pending_human_events"] = [ev for ev in ctx["pending_human_events"] if float(ev["at"]) > t + 1e-9]
        for ev in due_cross:
            c_ev = {k: v for k, v in ev.items() if k != "_cross_xyz"}
            if float(c_ev["at"]) <= last_t:
                old_at = c_ev["at"]
                new_at = round(min(t, last_t + 1e-4), 6)
                c_ev["at"] = new_at
                for dl in ctx.get("pending_human_deliveries", ()):
                    if dl["piece"] == c_ev["piece"] and dl["crossings"][-1]["at"] == old_at:
                        dl["crossings"][-1]["at"] = new_at
            if "_cross_xyz" in ev:
                ctx["crossing_piece_overrides"][c_ev["piece"]] = ev["_cross_xyz"]
            pending_events.append(c_ev)
    due_deliv = [
        dl for dl in ctx.get("pending_human_deliveries", ())
        if float(dl["crossings"][-1]["at"]) < min(t, last_t + 1e-9) - 1e-9
        and dl["piece"] not in ctx["crossing_piece_overrides"]
    ]
    clean_dls: list[dict] = []
    if due_deliv:
        due_ids = {id(dl) for dl in due_deliv}
        ctx["pending_human_deliveries"] = [dl for dl in ctx["pending_human_deliveries"] if id(dl) not in due_ids]
        for dl in due_deliv:
            if "_arrive_xyz" in dl:
                ctx["arrival_piece_overrides"][dl["piece"]] = dl["_arrive_xyz"]
            clean_dls.append({k: v for k, v in dl.items() if k != "_arrive_xyz"})
    due_pass = [pe for pe in ctx.get("pending_passage_events", ()) if float(pe["at"]) <= t + 1e-9]
    if due_pass:
        ctx["pending_passage_events"] = [pe for pe in ctx["pending_passage_events"] if float(pe["at"]) > t + 1e-9]
        for pe in due_pass:
            p_ev = dict(pe)
            if float(p_ev["at"]) <= last_t:
                p_ev["at"] = round(min(t, last_t + 1e-4), 6)
            if p_ev.get("entry") is None:
                ctx["human_shots"] = ctx.get("human_shots", 0) + 1
            else:
                ctx["human_scored"] = ctx.get("human_scored", 0) + 1
                w = watchers.get(p_ev["entry"]["key"])
                if w is not None:
                    w.human_entered += 1
            pending_events.append(p_ev)
    for arc in ctx.get("human_delivery_arcs") or ():
        if not arc.get("_logged"):
            arc["_logged"] = True
            ctx.setdefault("replay_events", []).append({
                "kind": "human_throw", "t": arc["t"], "piece": arc["piece"], "arc": arc["arc"],
            })
    return clean_dls


def eject_banked_piece(mj, now: float, model, data, drv, bank_target, out_p, ctx: dict) -> bool:
    """Physically roll/eject one held piece at low height through the perimeter opening into ``bank_target``."""
    import numpy as np

    pool = ctx.get("buffer_pool")
    if pool is not None and not pool.has_space(drv.entry.alliance, bank_target.key):
        return False
    bid = drv.held[0]
    if now - drv.held_since[bid] < drv.spec.transfer_s:
        return False
    lanes = getattr(bank_target, "lane_drops_xyz", ()) or (bank_target.drop_xyz,)
    cur = ctx.setdefault("bank_cursor", {}).get(drv.name, 0)
    ctx["bank_cursor"][drv.name] = cur + 1
    drop_xyz = lanes[cur % len(lanes)]
    origin, rot = data.xpos[drv.root], data.xmat[drv.root].reshape(3, 3)
    dx, dy = float(drop_xyz[0]) - float(origin[0]), float(drop_xyz[1]) - float(origin[1])
    dn = hypot(dx, dy) or 1.0
    ux, uy = dx / dn, dy / dn
    edge_r = max(0.28, 0.5 * max(drv.spec.frame_x_m, drv.spec.frame_y_m) + drv.spec.bumper_m + drv.radius + 0.03)
    muzzle = np.array([float(origin[0]) + ux * edge_r, float(origin[1]) + uy * edge_r, max(0.08, min(0.14, float(drop_xyz[2])))], dtype=float)
    spd = max(2.6, min(3.8, dn * 2.2))
    vel = np.array([ux * spd, uy * spd, 0.15], dtype=float)
    drv.held.pop(0)
    drv.held_since.pop(bid, None)
    gid = model.body_geomadr[bid]
    model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
    qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
    data.qpos[qadr:qadr + 3], data.qvel[dadr:dadr + 3], data.qvel[dadr + 3:dadr + 6] = muzzle, vel, 0.0
    drv.last_shot_s = now
    pid = drv.stock[bid]
    drv.released_log.append({"t": round(now, 4), "robot": drv.name, "piece": pid, "kind": "bank", "route_id": bank_target.route_id, "target": bank_target.key})
    ctx.setdefault("banked", {})[drv.name] = ctx.get("banked", {}).get(drv.name, 0) + 1
    ctx.setdefault("pending_banks", []).append({
        "bid": bid, "idx": ctx["bid_to_idx"][bid], "pid": pid, "alliance": drv.entry.alliance,
        "buffer_key": bank_target.key, "route_id": bank_target.route_id, "robot": drv.name,
        "drop_xyz": drop_xyz, "opening_through": bank_target.opening_through, "t0": now,
    })
    return True


def unlatch_3d_climber_driver(drv, now: float, model, data, wheel_radius: float) -> None:
    """Deactivate hold/snap equality constraints, log unlatch time, and lower robot onto carpet."""
    from math import atan2, cos, sin

    if not drv.has_climber or drv.latched_s is None:
        return
    for cl in reversed(drv.climbs):
        if cl.get("unlatchedAtS") is None:
            cl["unlatchedAtS"] = round(now, 3)
            break
    data.eq_active[drv.hold_eq] = 0
    data.eq_active[drv.snap_eq] = 0
    drv.snapped, drv.latched_s, drv.latched_key, drv.latched_period = False, None, None, None
    drv.climb_started_s, drv.climb_stage_idx, drv._climbing_active = None, 0, False
    drv._snap_reach = drv._snap_rz = None
    qadr = model.jnt_qposadr[model.body_jntadr[drv.root]]
    rot = data.xmat[drv.root].reshape(3, 3)
    yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
    data.qpos[qadr + 2] = wheel_radius + 0.002
    data.qpos[qadr + 3:qadr + 7] = [cos(0.5 * yaw), 0.0, 0.0, sin(0.5 * yaw)]
    data.qvel[drv.root_dof:drv.root_dof + 6] = 0.0
    data.ctrl[drv.lift_act] = data.ctrl[drv.reach_act] = 0.0


def step_3d_climber_driver(
    drv, now: float, model, data, enabled: bool, climbing: bool, wheel_radius: float,
    endgame_target=None, all_targets=(), phase_ctrl: str = "DRIVER_OPERATED",
) -> None:
    """Drive R107-compliant single- or multi-stage 3D MuJoCo climbing on ``drv``."""
    from math import atan2, cos, sin
    import numpy as np

    if not drv.has_climber or drv.latched_s is not None:
        drv._climbing_active = False
        return
    if not enabled or (not climbing and not drv.snapped):
        drv._climbing_active = False
        data.ctrl[drv.lift_act] = data.ctrl[drv.reach_act] = 0.0
        return
    drv._climbing_active = True
    drv.climb_started_s = now if drv.climb_started_s is None else drv.climb_started_s
    if endgame_target is not None:
        keys, ends_list, rung_zs, hoist_zs = resolve_target_ladder(endgame_target, all_targets, drv.spec.endgame, drv.spec.max_height_m)
    else:
        keys, ends_list, rung_zs, hoist_zs = (("",), (drv.rung_ends_m,), (drv.spec.endgame.reach_height_m,), (0.18,))
    n_st = len(keys)
    eff_dur = effective_climb_duration_s(drv.spec.endgame, n_st)
    total_dur = max(1.0, eff_dur) if n_st > 1 else min(2.15, max(0.6, eff_dur))
    s_dur = total_dur / n_st
    at = now - drv.climb_started_s
    s_idx = min(n_st - 1, max(0, int(at / s_dur)))
    qadr = model.jnt_qposadr[model.body_jntadr[drv.root]]
    if s_idx > drv.climb_stage_idx:
        data.eq_active[drv.snap_eq] = 0
        drv.snapped, drv._snap_reach, drv._snap_rz = False, None, None
        drv.climb_stage_idx = s_idx
        z_hold = wheel_radius + hoist_zs[s_idx - 1]
        data.qpos[qadr + 2] = z_hold
        data.qvel[drv.root_dof:drv.root_dof + 6] = 0.0
        rot = data.xmat[drv.root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        uq = [cos(0.5 * yaw), 0.0, 0.0, sin(0.5 * yaw)]
        model.eq_data[drv.hold_eq, 0:3], model.eq_data[drv.hold_eq, 3:6], model.eq_data[drv.hold_eq, 6:10] = 0.0, [float(data.xpos[drv.root][0]), float(data.xpos[drv.root][1]), z_hold], uq
        data.eq_active[drv.hold_eq] = 1
    local_u = min(1.0, max(0.0, (at - s_idx * s_dur) / s_dur))
    ends = ends_list[s_idx]
    mast_info = climber_mast_box_m(drv.spec)
    mast_z = float(mast_info["mastPosLocalM"][2]) if mast_info else min(0.50, max(0.32, drv.spec.stowed_height_m - 0.04))
    max_lift_up = max(0.0, min(drv.spec.max_height_m, drv.spec.endgame.reach_height_m) - min(drv.spec.stowed_height_m, mast_z + wheel_radius + 0.020))
    base_z, goal_z = (0.0 if s_idx == 0 else hoist_zs[s_idx - 1]), hoist_zs[s_idx]
    if not drv.snapped:
        data.qvel[drv.root_dof:drv.root_dof + 2] *= 0.25
        if ends is not None:
            sx, sy = rung_servo_delta((float(data.xpos[drv.root][0]), float(data.xpos[drv.root][1])), ends, drv.spec.bumper_x_m)
            data.qpos[qadr], data.qpos[qadr + 1] = data.qpos[qadr] + sx, data.qpos[qadr + 1] + sy
    pre_u = max(-0.44, min(max_lift_up, rung_zs[s_idx] - (wheel_radius + base_z) - mast_z + 0.02)) * float(np.clip(local_u / 0.30, 0.0, 1.0))
    if drv.snapped and drv._snap_rz is not None:
        hoist_f = float(np.clip((local_u - 0.35) / 0.50, 0.0, 1.0))
        z_root_tgt = wheel_radius + base_z + (goal_z - base_z) * hoist_f
        if float(data.xpos[drv.root][2]) < z_root_tgt - 0.015:
            data.qpos[qadr + 2] = min(z_root_tgt, float(data.qpos[qadr + 2]) + 0.06)
            data.qvel[drv.root_dof + 2] = 0.0
        u_hoist = max(-0.44, min(max_lift_up, drv._snap_rz - mast_z - z_root_tgt))
        data.ctrl[drv.lift_act] = drv._snap_lift_u + hoist_f * (u_hoist - drv._snap_lift_u)
    else:
        data.ctrl[drv.lift_act] = pre_u
    reach_tgt = float(mast_info["reachTravelM"]) if mast_info else 0.35
    data.ctrl[drv.reach_act] = drv._snap_reach if drv._snap_reach is not None else reach_tgt * float(np.clip(local_u / 0.30, 0.0, 1.0))
    if not drv.snapped and local_u >= 0.28 and ends is None and endgame_target is not None and len(endgame_target.target_xyz) >= 2 and isinstance(endgame_target.target_xyz[0], (int, float)):
        plat_z = max(goal_z, float(endgame_target.target_xyz[2])) if (len(endgame_target.target_xyz) >= 3 and isinstance(endgame_target.target_xyz[2], (int, float))) else goal_z
        if plat_z >= 0.04:
            z_plat = wheel_radius + plat_z
            data.qpos[qadr], data.qpos[qadr + 1], data.qpos[qadr + 2] = float(endgame_target.target_xyz[0]), float(endgame_target.target_xyz[1]), z_plat
            data.qvel[drv.root_dof:drv.root_dof + 6] = 0.0
            drv.snapped, drv._snap_reach, drv._snap_rz = True, 0.0, z_plat
            if keys[s_idx]:
                drv.latched_key = keys[s_idx]
    elif not drv.snapped and local_u >= 0.28 and ends is not None:
        ax, ay, az = float(ends[0][0]), float(ends[0][1]), float(ends[0][2])
        bx, by, bz = float(ends[1][0]), float(ends[1][1]), float(ends[1][2])
        htip = data.xpos[drv.hook_body] + data.xmat[drv.hook_body].reshape(3, 3) @ np.array([0.025, 0.0, 0.0])
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        s_raw = 0.5 if l2 < 1e-9 else ((float(htip[0]) - ax) * dx + (float(htip[1]) - ay) * dy) / l2
        s = max(0.10, min(0.90, s_raw)) if l2 >= 0.25 else max(0.0, min(1.0, s_raw))
        rx, ry, rz = ax + s * dx, ay + s * dy, az + s * (bz - az)
        tol = 0.34 if n_st > 1 else 0.26
        if hypot(float(htip[0]) - rx, float(htip[1]) - ry) < tol and abs(float(htip[2]) - rz) < tol:
            data.eq_active[drv.hold_eq] = 0
            model.eq_data[drv.snap_eq, 3:6] = [rx, ry, rz + 0.015]
            data.eq_active[drv.snap_eq], drv.snapped = 1, True
            drv._snap_reach, drv._snap_rz, drv._snap_lift_u = float(data.qpos[drv.reach_jnt]), rz + 0.015, float(data.qpos[drv.lift_jnt])
            data.ctrl[drv.reach_act] = drv._snap_reach
            if keys[s_idx]:
                drv.latched_key = keys[s_idx]
    if at >= total_dur and drv.snapped:
        plat_fin = max(goal_z, float(endgame_target.target_xyz[2])) if (ends is None and endgame_target is not None and len(endgame_target.target_xyz) >= 3 and isinstance(endgame_target.target_xyz[2], (int, float))) else goal_z
        z_fin = wheel_radius + plat_fin
        if ends is None and endgame_target is not None and len(endgame_target.target_xyz) >= 2 and isinstance(endgame_target.target_xyz[0], (int, float)) and isinstance(endgame_target.target_xyz[1], (int, float)):
            data.qpos[qadr], data.qpos[qadr + 1] = float(endgame_target.target_xyz[0]), float(endgame_target.target_xyz[1])
            data.xpos[drv.root][0], data.xpos[drv.root][1] = data.qpos[qadr], data.qpos[qadr + 1]
        data.qpos[qadr + 2] = data.xpos[drv.root][2] = z_fin
        rot = data.xmat[drv.root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        uq = [cos(0.5 * yaw), 0.0, 0.0, sin(0.5 * yaw)]
        data.qpos[qadr + 3:qadr + 7], data.qvel[drv.root_dof:drv.root_dof + 6] = uq, 0.0
        if drv._snap_rz is not None:
            data.ctrl[drv.lift_act] = max(-0.44, min(0.0, drv._snap_rz - mast_z - z_fin))
        model.eq_data[drv.hold_eq, 0:3], model.eq_data[drv.hold_eq, 3:6], model.eq_data[drv.hold_eq, 6:10] = 0.0, [float(data.qpos[qadr]), float(data.qpos[qadr + 1]), z_fin], uq
        data.eq_active[drv.hold_eq], drv.latched_s = 1, now
        cur_p = normalize_climb_period(phase_ctrl)
        drv.latched_period = cur_p
        if keys[-1]:
            drv.latched_key = keys[-1]
        drv.climbs.append({
            "period": cur_p, "targetKey": keys[-1] or (endgame_target.key if endgame_target is not None else ""),
            "levelRank": endgame_target.level_rank if endgame_target is not None else 1,
            "latchedAtS": round(now, 3), "unlatchedAtS": None, "awardId": resolve_award_id_for_climb(endgame_target, cur_p),
        })
