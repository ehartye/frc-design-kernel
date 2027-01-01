"""Season-neutral 3D MuJoCo opening passage watcher and post-score recirculation.

Extracted from ``concept_mujoco_ports.py`` to keep both modules under the 600-line ceiling.
Lazily imports NumPy only inside runtime methods.
"""

from __future__ import annotations

from math import hypot, sqrt
import random

from game_model.geometry_types import GeometryKind
from game_model.vocab import Alliance, Blank

from .concept_endgame import effective_climb_duration_s, normalize_climb_period, resolve_award_id_for_climb, resolve_target_ladder, rung_servo_delta
from .concept_geometry import push_out_of_polygons_and_boundary
from .concept_hopper import climber_mast_box_m
from .concept_human_routes import OffFieldBufferPool, build_people_roster
from .concept_human_transport import compute_human_frame_poses

from .concept_mujoco_human_step import (
    build_3d_visual_frame, eject_banked_piece, init_3d_human_context,
    prepare_3d_human_snapshot_updates, step_3d_climber_driver, step_pending_banks,
    unlatch_3d_climber_driver,
)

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
        al_enum = (
            Alliance[parts[1].upper()]
            if len(parts) > 1 and parts[1].upper() in Alliance.__members__
            else Blank.NOT_APPLICABLE
        )
        copy_idx = int(parts[2]) if len(parts) > 2 else 1
        geo = field.item(parts[0], al_enum, copy_idx)
        if geo is None and al_enum is not Blank.NOT_APPLICABLE:
            geo = field.item(parts[0], Blank.NOT_APPLICABLE, copy_idx)
        if geo is None:
            raise ValueError(f"OpeningPassageWatcher: opening {opening_key!r} not found in field geometry")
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
        if abs(self.return_x_m) <= 0.1 and abs(cx) <= 0.25:
            qx, qy = ((1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0))[self._lane_cursor % 4]
            self._lane_cursor += 1
            x_exit, y_exit = cx + qx * 0.95, cy + qy * 0.95
            vx = qx * self.rng.uniform(1.8, 2.8)
            vy = qy * self.rng.uniform(0.9, 1.8)
        else:
            sign_x = 1.0 if cx >= 0.0 else -1.0
            x_exit = self.return_x_m if abs(self.return_x_m) > 0.1 else (cx - sign_x * 0.9)
            lanes = (-0.45, -0.15, 0.15, 0.45)
            lane_y = lanes[self._lane_cursor % len(lanes)]
            self._lane_cursor += 1
            y_lo, y_hi = self.return_y_band_m
            y_exit = max(y_lo, min(y_hi, cy + lane_y))
            vx = (-1.0 if cx >= 0.0 else 1.0) * self.rng.uniform(2.2, 3.3)
            lane_sign = -1.0 if lane_y < 0.0 else 1.0
            vy = lane_sign * self.rng.uniform(0.5, 1.3)
        if self.polygons or self.boundary:
            (x_exit, y_exit), _ = push_out_of_polygons_and_boundary(
                (x_exit, y_exit), self.radius + 0.02, 0.0, 2.0 * self.radius + 0.05, self.polygons, self.boundary,
            )
        z_exit = self.radius + 0.008
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
        data.qpos[qadr:qadr + 3] = [x_exit, y_exit, z_exit]
        data.qpos[qadr + 3:qadr + 7] = [1.0, 0.0, 0.0, 0.0]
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
        "reasons": {r.id: (ctx["ai_decs"][r.id].reason if ctx["ai_decs"][r.id] else "") for r in scenario.robots},
        "modules": {r.id: (ctx["ai_decs"][r.id].module if ctx["ai_decs"][r.id] else "") for r in scenario.robots},
        "latched": {r.id: (drivers[r.id].latched_s is not None) for r in scenario.robots},
        "held": {r.id: len(drivers[r.id].held) for r in scenario.robots},
        "liftExtM": {r.id: round(max(0.0, float(drivers[r.id].lift_ext_m if hasattr(drivers[r.id], "lift_ext_m") else 0.0)), 3) for r in scenario.robots},
        "pitchDeg": {r.id: round(float(ctx.get("cur_pitch", {}).get(r.id, 0.0)), 2) for r in scenario.robots},
        "active_stock": active_free,
    })


