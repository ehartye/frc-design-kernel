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


class OpeningPassageWatcher:
    """Season-neutral 3D opening passage detector driven by a ``game_model`` OPENING item."""

    def __init__(
        self,
        field,
        opening_key: str,
        sensor_key: str,
        piece_radius_m: float,
        *,
        after_score: str = "return",
        return_x_m: float = 0.0,
        return_y_band_m: tuple[float, float] = (-1.1, 1.1),
        alliance: str = "BLUE",
        seed: int = 1,
        polygons=(),
        boundary=(),
    ):
        import numpy as np

        self.opening_key, self.sensor_key, self.radius = opening_key, sensor_key, piece_radius_m
        self.after_score = after_score
        self.return_x_m = float(return_x_m)
        self.return_y_band_m = (float(return_y_band_m[0]), float(return_y_band_m[1]))
        self.alliance = alliance
        self.polygons = polygons
        self.boundary = boundary
        self.rng = random.Random(seed + sum(ord(c) for c in opening_key) * 17)
        self._lane_cursor = 0
        self.pending_sensors: dict[int, tuple[float, str, str, dict]] = {}
        self.pending_recirc: dict[int, float] = {}
        self.pending_leave: dict[int, float] = {}
        parts = opening_key.split()
        al_enum = Alliance[parts[1].upper()] if len(parts) > 1 and parts[1].upper() in Alliance.__members__ else None
        geo = field.item(parts[0], al_enum, int(parts[2]) if len(parts) > 2 else 1)
        self.outline = np.array(geo.outline, dtype=float)
        self.center = np.mean(self.outline, axis=0)
        raw_n = np.array(geo.through, dtype=float)
        n_norm = float(np.linalg.norm(raw_n))
        self.normal = raw_n / max(n_norm, 1e-9)
        self.height = float(self.center[2])
        self.edges = np.roll(self.outline, -1, axis=0) - self.outline
        self.edge_len = np.maximum(np.linalg.norm(self.edges, axis=1), 1e-9)
        self.tracked: dict[int, dict] = {}
        self.entered_counts: dict[str, int] = {}
        self.missed_by_robot: dict[str, dict[str, int]] = {}
        self.human_entered: int = 0
        self.human_missed: int = 0

    def register(
        self,
        body_id: int,
        piece_id: str,
        robot_id: str | None,
        pos,
        *,
        t_reg: float | None = None,
        nominal_clear: bool = True,
        nominal_reason: str = "ok",
    ) -> None:
        self.tracked[body_id] = {
            "piece": piece_id,
            "robot": robot_id,
            "prev": pos.copy(),
            "entry": None,
            "t_reg": t_reg,
            "nominal_clear": bool(nominal_clear),
            "nominal_reason": str(nominal_reason),
        }

    def _record_miss(self, st: dict) -> None:
        raw_rid = st.get("robot")
        if raw_rid is None:
            self.human_missed += 1
            return
        rid = str(raw_rid)
        bucket = self.missed_by_robot.setdefault(rid, {"total": 0, "accuracyRollMiss": 0, "rimOrWallCollision": 0})
        bucket["total"] += 1
        bucket["accuracyRollMiss" if st.get("nominal_clear", True) else "rimOrWallCollision"] += 1

    def finalize_misses(self) -> dict[str, dict[str, int]]:
        """Record any still-tracked unentered shots as missed and return per-robot breakdown."""
        for st in list(self.tracked.values()):
            if st["entry"] is None:
                self._record_miss(st)
        self.tracked.clear()
        return {rid: dict(vals) for rid, vals in self.missed_by_robot.items()}

    def _recirculate_piece(self, bid: int, model, data, ctx: dict, t_now: float = 0.0) -> None:
        bid_to_idx = ctx.get("bid_to_idx", {})
        gid = model.body_geomadr[bid]
        jnt = model.body_jntadr[bid]
        qadr = model.jnt_qposadr[jnt]
        dadr = model.jnt_dofadr[jnt]
        if self.after_score == "leave":
            model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
            data.qvel[dadr:dadr + 6] = 0.0
            if bid in bid_to_idx:
                idx = bid_to_idx[bid]
                ctx["inactive_idx"].add(idx)
                if abs(float(self.normal[2])) <= 0.5:
                    z_floor = 0.14 if float(self.center[2]) < 1.35 else 0.026
                    pos_now = (round(float(data.xpos[bid][0]), 4), round(float(data.xpos[bid][1]), 4), round(max(z_floor, float(data.xpos[bid][2])), 4))
                    rack_poses = ctx.setdefault("rack_poses", {})
                    rack_poses[idx] = pos_now
                    hist = ctx.setdefault("tray_history", {}).setdefault(self.opening_key, [])
                    hist.append(idx)
                    while len(hist) > (8 if float(self.center[2]) < 1.35 else 64):
                        old_idx = hist.pop(0)
                        rack_poses.pop(old_idx, None)
                    if float(self.center[2]) < 1.35:
                        man = next(
                            (m for m in ctx.get("mannequins", ())
                             if m.get("role") == "human_player" and str(m.get("alliance", "")).upper() == self.alliance.upper()
                             and hypot(float(m["pos"][0]) - pos_now[0], float(m["pos"][1]) - pos_now[1]) <= 3.0),
                            None,
                        )
                        if man is not None:
                            hx, hy = float(man["pos"][0]), float(man["pos"][1])
                            stack_k = len(hist) - 1
                            sgn_x = 1.0 if hx >= 0.0 else -1.0
                            p_stack = (round(hx + sgn_x * 0.85, 3), round(hy, 3), round(0.06 + (stack_k % 6) * 0.055, 3))
                            dep_xy = (hx + sgn_x * 0.55, hy)
                            pick_xy = (pos_now[0], hy + (pos_now[1] - hy) * 0.55)
                            t_grab = t_now + max(0.35, hypot(pick_xy[0] - hx, pick_xy[1] - hy) / 1.35)
                            t_drop = t_grab + max(0.55, hypot(dep_xy[0] - pick_xy[0], dep_xy[1] - pick_xy[1]) / 1.35)
                            t_done = t_drop + max(0.35, hypot(hx - dep_xy[0], hy - dep_xy[1]) / 1.35)
                            ctx.setdefault("tray_clears", []).append({
                                "idx": idx, "man_id": man["id"], "p_pick": pos_now, "p_stack": p_stack,
                                "pick_xy": pick_xy, "dep_xy": dep_xy,
                                "t0": t_now, "t_grab": t_grab, "t_drop": t_drop, "t_done": t_done,
                            })
                    return
            data.qpos[qadr:qadr + 3] = [0.0, 0.0, -5.0]
            return
        if self.after_score.startswith("supply:"):
            sup_id = self.after_score.split(":", 1)[1]
            model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
            data.qvel[dadr:dadr + 6] = 0.0
            if bid in bid_to_idx:
                idx = bid_to_idx[bid]
                ctx["inactive_idx"].add(idx)
                sup_spec = ctx.get("supply_map", {}).get(sup_id)
                if sup_spec is not None and (sup_spec.rack_xyz or sup_spec.chute_top_xyz):
                    p0 = (float(data.xpos[bid][0]), float(data.xpos[bid][1]), max(0.25, float(data.xpos[bid][2])))
                    p1 = sup_spec.rack_xyz or sup_spec.chute_top_xyz
                    dist = sqrt((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2 + (p1[2] - p0[2]) ** 2)
                    walk_s = max(0.8, dist / 1.35)
                    ctx.setdefault("rack_poses", {})[idx] = p0
                    ctx.setdefault("human_walks", []).append({
                        "idx": idx, "sup_id": sup_id, "p0": p0, "p1": p1, "t0": t_now, "t1": t_now + walk_s,
                    })
                    return
                if sup_id in ctx.get("supply_queues", {}):
                    ctx["supply_queues"][sup_id].append(idx)
            data.qpos[qadr:qadr + 3] = [0.0, 0.0, -5.0]
            return
        cx, cy = float(self.center[0]), float(self.center[1])
        sign_x = 1.0 if cx >= 0.0 else -1.0
        x_exit = self.return_x_m if abs(self.return_x_m) > 0.1 else (cx - sign_x * 0.9)
        lanes = (-0.45, -0.15, 0.15, 0.45)
        lane_y = lanes[self._lane_cursor % len(lanes)]
        self._lane_cursor += 1
        y_lo, y_hi = self.return_y_band_m
        y_exit = max(y_lo, min(y_hi, cy + lane_y))
        if self.polygons or self.boundary:
            (x_exit, y_exit), _ = push_out_of_polygons_and_boundary(
                (x_exit, y_exit), self.radius + 0.02, 0.0, 2.0 * self.radius + 0.05, self.polygons, self.boundary,
            )
        z_exit = self.radius + 0.008
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
        data.qpos[qadr:qadr + 3] = [x_exit, y_exit, z_exit]
        data.qpos[qadr + 3:qadr + 7] = [1.0, 0.0, 0.0, 0.0]
        vx = (-1.0 if cx >= 0.0 else 1.0) * self.rng.uniform(2.2, 3.3)
        lane_sign = -1.0 if lane_y < 0.0 else 1.0
        vy = lane_sign * self.rng.uniform(0.5, 1.3)
        r = max(0.02, self.radius)
        data.qvel[dadr:dadr + 6] = [vx, vy, 0.0, -vy / r, vx / r, 0.0]

    def step(self, t: float, data, model=None, ctx: dict | None = None) -> list[dict]:
        import numpy as np

        events, done = [], []
        for bid, st in self.tracked.items():
            pos, prior = data.xpos[bid].copy(), st["prev"]
            st["prev"] = pos
            if st["entry"] is None:
                d_prev = float(np.dot(prior - self.center, self.normal))
                d_curr = float(np.dot(pos - self.center, self.normal))
                crossed = (d_prev < 0.0 <= d_curr) or (abs(self.normal[2]) > 0.5 and prior[2] > self.height >= pos[2])
                if crossed:
                    denom = (d_prev - d_curr) if (d_prev < 0.0 <= d_curr) else (prior[2] - pos[2])
                    frac = (d_prev if (d_prev < 0.0 <= d_curr) else (prior[2] - self.height)) / max(abs(denom), 1e-9)
                    on_p = prior + max(0.0, min(1.0, frac)) * (pos - prior)
                    signed = (np.cross(self.edges, on_p - self.outline) @ self.normal) / self.edge_len
                    if max(float(signed.min()), -float(signed.max())) >= -self.radius - 0.05:
                        st["entry"] = {"key": self.opening_key, "at": round(t, 4)}
                        if st["robot"] is None:
                            self.human_entered += 1
                        else:
                            self.entered_counts[st["robot"]] = self.entered_counts.get(st["robot"], 0) + 1
                        events.append({**st["entry"], "piece": st["piece"], "robot": st["robot"], "direction": "FORWARD"})
                        if self.sensor_key:
                            self.pending_sensors[bid] = (t + (0.32 if abs(float(self.normal[2])) <= 0.5 else 0.12), st["piece"], st["robot"], dict(st["entry"]))
                        if abs(float(self.normal[2])) <= 0.5 and self.after_score == "leave":
                            self.pending_leave[bid] = t
                        else:
                            recirc_delay = 0.80 if abs(float(self.normal[2])) <= 0.5 else 0.35
                            self.pending_recirc[bid] = t + recirc_delay
                        done.append(bid)
            expired = st.get("t_reg") is not None and (t - float(st["t_reg"])) >= 2.8
            if bid not in done and (expired or (pos[2] < 0.14 and hypot(pos[0] - self.center[0], pos[1] - self.center[1]) > 1.8)):
                if st["entry"] is None:
                    self._record_miss(st)
                done.append(bid)
        for bid in done:
            self.tracked.pop(bid, None)
        if self.pending_sensors:
            due_s = [bid for bid, row in self.pending_sensors.items() if t >= row[0] - 1e-9]
            for bid in due_s:
                _, pid, rid, ent = self.pending_sensors.pop(bid)
                det_t = round(max(t, float(ent["at"]) + 0.02), 4)
                events.append({"key": self.sensor_key, "at": det_t, "piece": pid, "robot": rid, "direction": "FORWARD", "entry": ent})
        if model is not None and ctx is not None and self.pending_leave:
            z_settle = 0.24 if float(self.center[2]) < 1.35 else 0.10
            ready_l = [
                bid for bid, t_ent in self.pending_leave.items()
                if (t >= t_ent + 0.75 and float(data.xpos[bid][2]) <= z_settle) or t >= t_ent + 2.40
            ]
            for bid in ready_l:
                self.pending_leave.pop(bid, None)
                self._recirculate_piece(bid, model, data, ctx, t_now=t)
        if model is not None and ctx is not None and self.pending_recirc:
            ready = [bid for bid, t_ej in self.pending_recirc.items() if t >= t_ej - 1e-9]
            for bid in ready:
                self.pending_recirc.pop(bid, None)
                self._recirculate_piece(bid, model, data, ctx, t_now=t)
        return events


def collect_watcher_misses(watchers: dict[str, OpeningPassageWatcher]) -> dict[str, dict[str, int]]:
    merged: dict[str, dict[str, int]] = {}
    for w in watchers.values():
        for rid, vals in w.finalize_misses().items():
            dst = merged.setdefault(rid, {"total": 0, "accuracyRollMiss": 0, "rimOrWallCollision": 0})
            for k in ("total", "accuracyRollMiss", "rimOrWallCollision"):
                dst[k] += int(vals.get(k, 0))
    return merged


def append_3d_qc_sample(scenario, ctx: dict, pos_map: dict, stock_bids: list[int], t: float, enabled: bool, window_fn) -> None:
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
        "pitchDeg": {r.id: round(float(ctx.get("cur_pitch", {}).get(r.id, 0.0)), 2) for r in scenario.robots},
        "active_stock": active_free,
    })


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
    if not drv.snapped and local_u >= 0.28 and ends is not None:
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
        z_fin = wheel_radius + goal_z
        data.qpos[qadr + 2] = data.xpos[drv.root][2] = z_fin
        rot = data.xmat[drv.root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        uq = [cos(0.5 * yaw), 0.0, 0.0, sin(0.5 * yaw)]
        data.qpos[qadr + 3:qadr + 7], data.qvel[drv.root_dof:drv.root_dof + 6] = uq, 0.0
        if drv._snap_rz is not None:
            data.ctrl[drv.lift_act] = max(-0.44, min(0.0, drv._snap_rz - mast_z - z_fin))
        model.eq_data[drv.hold_eq, 0:3], model.eq_data[drv.hold_eq, 3:6], model.eq_data[drv.hold_eq, 6:10] = 0.0, data.xpos[drv.root], uq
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
