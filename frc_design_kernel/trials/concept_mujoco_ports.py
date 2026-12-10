"""Tier 2 MuJoCo port drivers, opening passage watchers, and staffed-supply helpers.

Extracted from ``concept_mujoco.py`` to keep both modules concise and acyclic.
Lazily imports NumPy only inside runtime methods.
"""

from __future__ import annotations

from math import atan2, cos, hypot, log, sin, sqrt, tan
import random

from game_model.vocab import Alliance

from .concept_field import PlacementLedger, launch_zone_allows
from .concept_geometry import push_out_of_polygons_and_boundary
from .concept_season_env import muzzle_reach_m
from .concept_spec import (
    GRAVITY,
    ConceptMatchScenario,
    ConceptRobotSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
    face_angle,
    face_normal,
    heading_error,
    solve_ballistic_lead,
)

WHEEL_RADIUS = 0.0508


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


def build_3d_stock_list(scenario: ConceptMatchScenario) -> tuple[list[StockSeed], set[int], dict[str, list[int]]]:
    """Merge initial stock and staffed-supply reserve pieces for MJCF model creation."""
    from .concept_stations import compute_rack_slot_xyz

    all_stock = list(scenario.stock)
    inactive_idx: set[int] = set()
    supply_queues: dict[str, list[int]] = {}
    for sup in scenario.staffed_supplies:
        q: list[int] = []
        for k in range(max(0, sup.count)):
            idx = len(all_stock)
            at_xyz = (
                compute_rack_slot_xyz(sup, k, scenario.piece_radius_m, 2.0 * scenario.piece_radius_m)
                if sup.rack_xyz is not None
                else (0.0, 0.0, -5.0 - 0.15 * k)
            )
            all_stock.append(StockSeed(f"{sup.supply_id}-{k + 1}", sup.kind, at_xyz, sup.area))
            inactive_idx.add(idx)
            q.append(idx)
        supply_queues[sup.supply_id] = q
    return all_stock, inactive_idx, supply_queues


def step_3d_staffed_supplies(
    scenario: ConceptMatchScenario, model, data, ctx: dict, stock_bids: list[int], t: float, enabled: bool,
    phase_ctrl: str = "DRIVER_OPERATED",
) -> None:
    """Release queued staffed-supply pieces via real-time human carries and sloped chutes in MuJoCo."""
    from .concept_stations import step_3d_human_transport

    step_3d_human_transport(scenario, model, data, ctx, stock_bids, t, enabled, phase_ctrl)


def hold_resting_and_parked(model, data, ctx: dict, stock_bids: list[int]) -> None:
    """Keep placed resting pieces fixed at their support coordinates and parked reserves at rack/tray or off-field."""
    resting_bids: set[int] = set()
    for drv in ctx["drivers"].values():
        for bid, pose_xyz in drv.resting_poses.items():
            resting_bids.add(bid)
            jnt = model.body_jntadr[bid]
            qadr, dadr = model.jnt_qposadr[jnt], model.jnt_dofadr[jnt]
            data.qpos[qadr:qadr + 3] = pose_xyz
            data.qvel[dadr:dadr + 6] = 0.0
    rack_poses = ctx.get("rack_poses", {})
    for idx in ctx["inactive_idx"]:
        bid = stock_bids[idx]
        if bid in resting_bids:
            continue
        jnt = model.body_jntadr[bid]
        qadr, dadr = model.jnt_qposadr[jnt], model.jnt_dofadr[jnt]
        rp = rack_poses.get(idx)
        if rp is not None:
            data.qpos[qadr:qadr + 3] = rp
            data.qpos[qadr + 3:qadr + 7] = [1.0, 0.0, 0.0, 0.0]
        elif float(data.qpos[qadr + 2]) > -4.5:
            data.qpos[qadr:qadr + 3] = [0.0, 0.0, -5.0]
        data.qvel[dadr:dadr + 6] = 0.0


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

    def register(self, body_id: int, piece_id: str, robot_id: str, pos) -> None:
        self.tracked[body_id] = {"piece": piece_id, "robot": robot_id, "prev": pos.copy(), "entry": None}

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
            if bid not in done and pos[2] < 0.14 and hypot(pos[0] - self.center[0], pos[1] - self.center[1]) > 1.8:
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


class ConceptPortDriver:
    """Newton-3rd-law intake, hopper weight reaction, shooter/placer, and climber driver."""

    def __init__(
        self,
        entry: RobotEntry,
        model,
        stock_bodies: dict[int, str],
        watchers: dict[str, OpeningPassageWatcher] | OpeningPassageWatcher | None,
        piece_radius_m: float,
        piece_mass_kg: float,
        seed: int = 1,
        rung_ends_m=None,
        *,
        stock_seeds: dict[int, StockSeed] | None = None,
        placements: PlacementLedger | None = None,
        launch_guards: dict | None = None,
    ):
        self.entry, self.name, self.spec = entry, entry.id, entry.spec
        self.root = model.body(self.name).id
        self.root_dof = model.jnt_dofadr[model.body_jntadr[self.root]]
        self.stock = stock_bodies
        self.stock_seeds = stock_seeds or {}
        if isinstance(watchers, OpeningPassageWatcher):
            self.watchers = {watchers.opening_key: watchers}
        else:
            self.watchers = dict(watchers or {})
        self.placements = placements
        self.launch_guards = launch_guards or {}
        self.radius, self.piece_mass, self.rung_ends_m = piece_radius_m, piece_mass_kg, rung_ends_m
        self.rng, self.slots = random.Random(seed + sum(ord(c) for c in self.name) * 31), _hopper_slots(self.spec)
        self.held: list[int] = []
        self.held_since: dict[int, float] = {}
        self.dwell: dict[int, float] = {}
        self.last_shot_s, self.climb_started_s, self.latched_s, self.snapped = -10.0, None, None, False
        self.latched_key: str | None = None
        self.resting_poses: dict[int, tuple[float, float, float]] = {}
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

    def apply_preloads(self, model, by_pid: dict[str, int], inactive_idx: set[int], bid_to_idx: dict[int, int]) -> None:
        for pid in self.entry.preload_ids[:self.spec.capacity]:
            bid = by_pid.get(pid)
            if bid is None or bid in self.held:
                continue
            self.held.append(bid)
            self.held_since[bid] = -10.0
            if bid in bid_to_idx:
                inactive_idx.discard(bid_to_idx[bid])
            gid = model.body_geomadr[bid]
            model.geom_contype[gid] = model.geom_conaffinity[gid] = 0

    def set_intake(self, data, deployed: bool, enabled: bool) -> None:
        for idx, (inp, act_id, _) in enumerate(self.intake_ports):
            data.ctrl[act_id] = inp.extension_m if (deployed and enabled and idx == 0) else 0.0

    def step_turret(self, data, enabled: bool, target, out_p: OutputPortSpec | None = None) -> None:
        if not self.has_turret or not enabled:
            return
        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        out = out_p or self.spec.output
        if isinstance(target, ScoringTargetSpec):
            aim_yaw = atan2(float(target.center_xyz[1]) - float(origin[1]), float(target.center_xyz[0]) - float(origin[0]))
            if self.held and out.kind == "ranged":
                c_vel = data.qvel[self.root_dof:self.root_dof + 2]
                ang = face_angle(out.face) + float(data.qpos[self.turret_jnt])
                reach = muzzle_reach_m(self.spec)
                muzzle = (
                    float(origin[0]) + float(rot[0, 0]) * cos(ang) * reach + float(rot[0, 1]) * sin(ang) * reach,
                    float(origin[1]) + float(rot[1, 0]) * cos(ang) * reach + float(rot[1, 1]) * sin(ang) * reach,
                    float(origin[2]) + max(0.27, out.release_height_m - WHEEL_RADIUS),
                )
                sol = solve_ballistic_lead(
                    muzzle, target.center_xyz, out, c_vel if out.fires_while_moving else None,
                    opening_normal=target.opening_normal,
                    rim_outer_radius_m=target.rim_outer_radius_m,
                    rim_clearance_m=target.rim_clearance_m,
                )
                if sol is not None:
                    aim_yaw = atan2(float(sol[0][1]), float(sol[0][0]))
        else:
            aim_yaw = atan2(float(target[1]) - float(origin[1]), float(target[0]) - float(origin[0]))
        rel = heading_error(aim_yaw, yaw + face_angle(out.face))
        data.ctrl[self.turret_act] = max(out.turret_min_rad, min(out.turret_max_rad, rel))

    def try_capture(self, now: float, dt: float, model, data, enabled: bool, active: bool, excluded: set[int], inactive_bids: set[int] | None = None) -> None:
        if not (enabled and active) or len(self.held) >= self.spec.capacity:
            self.dwell.clear()
            return
        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        held_kinds = [self.stock_seeds[b].kind for b in self.held if b in self.stock_seeds]
        skip = inactive_bids or set()
        for bid, pid in self.stock.items():
            if bid in excluded or bid in self.held or bid in skip:
                continue
            p = data.xpos[bid]
            seed = self.stock_seeds.get(bid)
            if seed is not None:
                if not self.spec.can_hold_piece(seed.kind, held_kinds):
                    continue
                inp = self.spec.matching_input(seed.kind, float(p[2]))
                if inp is None:
                    continue
            else:
                if float(p[2]) > 0.30:
                    continue
                inp = self.spec.intake
            nx, ny = face_normal(inp.face)
            mouth = origin + rot @ [nx * (self.spec.frame_x_m / 2.0 + inp.extension_m), ny * (self.spec.frame_y_m / 2.0 + inp.extension_m), self.radius]
            if hypot(float(p[0]) - float(mouth[0]), float(p[1]) - float(mouth[1])) > 0.38:
                self.dwell.pop(bid, None)
                continue
            self.dwell[bid] = self.dwell.get(bid, 0.0) + dt
            if self.dwell[bid] >= max(0.06, 0.45 * inp.seconds_per_piece):
                self.held.append(bid)
                if seed is not None:
                    held_kinds.append(seed.kind)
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

    def try_deliver(
        self, mj, now: float, dt: float, model, data, enabled: bool, ready: bool,
        tgt: ScoringTargetSpec | None, out_p: OutputPortSpec | None,
        accuracy_scale: float = 1.0, aim_jitter_rad: float = 0.0,
        inactive_idx: set[int] | None = None, bid_to_idx: dict[int, int] | None = None,
    ) -> dict[str, bool]:
        flags = {"no_solution": False, "launch_zone_refusal": False, "placed": False, "states": [], "events": []}
        out = out_p or self.spec.output
        if not (enabled and ready and tgt is not None) or not self.held or now - self.last_shot_s < out.seconds_per_piece:
            return flags
        bid = self.held[0]
        if now - self.held_since[bid] < self.spec.transfer_s:
            return flags
        if out.kind == "place":
            if not (out.place_height_min_m - 0.03 <= tgt.center_xyz[2] <= out.place_height_max_m + 0.03):
                flags["no_solution"] = True
                return flags
            self.held.pop(0)
            self.held_since.pop(bid, None)
            qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
            data.qpos[qadr:qadr + 3] = list(tgt.center_xyz)
            data.qvel[dadr:dadr + 6] = 0.0
            gid = model.body_geomadr[bid]
            model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
            if tgt.resolved_after_score == "rest":
                self.resting_poses[bid] = (float(tgt.center_xyz[0]), float(tgt.center_xyz[1]), float(tgt.center_xyz[2]))
                if self.placements is not None and tgt.support_key:
                    flags["states"].extend(self.placements.record_placement(tgt.resolved_id, self.entry.alliance, self.stock[bid], tgt.support_key))
                if inactive_idx is not None and bid_to_idx is not None and bid in bid_to_idx:
                    inactive_idx.add(bid_to_idx[bid])
            elif tgt.opening_key:
                flags["events"].append({"key": tgt.opening_key, "at": round(now, 4), "piece": self.stock[bid], "robot": self.name, "direction": "FORWARD"})
                if inactive_idx is not None and bid_to_idx is not None and bid in bid_to_idx:
                    inactive_idx.add(bid_to_idx[bid])
            self.last_shot_s = now
            self.released_log.append({"t": round(now, 4), "robot": self.name, "piece": self.stock[bid], "kind": "place", "target": tgt.resolved_id})
            flags["placed"] = True
            return flags
        self._try_shoot_target(mj, now, dt, model, data, tgt, out, accuracy_scale, aim_jitter_rad, flags)
        return flags

    def _try_shoot_target(self, mj, now: float, dt: float, model, data, tgt: ScoringTargetSpec, out: OutputPortSpec, accuracy_scale: float, aim_jitter_rad: float, flags: dict[str, bool]) -> None:
        import numpy as np

        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        hx, hy = self.spec.frame_x_m / 2.0 + self.spec.bumper_m, self.spec.frame_y_m / 2.0 + self.spec.bumper_m
        c, s = cos(yaw), sin(yaw)
        plan = [[float(origin[0]) + c * cx - s * cy, float(origin[1]) + s * cx + c * cy] for cx, cy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        if not launch_zone_allows(self.launch_guards, self.entry.alliance, tgt.opening_key, {"ROBOT": {"plan": plan}, "BUMPERS": {"plan": plan}}):
            flags["launch_zone_refusal"] = True
            return
        bid = self.held[0]
        ang = face_angle(out.face) + (float(data.qpos[self.turret_jnt]) if self.has_turret else 0.0)
        reach = muzzle_reach_m(self.spec)
        muzzle = origin + rot @ np.array([cos(ang) * reach, sin(ang) * reach, max(0.27, out.release_height_m - WHEEL_RADIUS)])
        c_vel = data.qvel[self.root_dof:self.root_dof + 2]
        sol = solve_ballistic_lead(
            muzzle, tgt.center_xyz, out, c_vel if out.fires_while_moving else None,
            opening_normal=tgt.opening_normal,
            rim_outer_radius_m=tgt.rim_outer_radius_m,
            rim_clearance_m=tgt.rim_clearance_m,
        )
        if sol is None:
            flags["no_solution"] = True
            return
        vel, fl_s = np.array(sol[0], dtype=float), sol[1]
        muzzle_yaw = yaw + ang
        shot_yaw = atan2(float(vel[1]), float(vel[0]))
        if abs(heading_error(shot_yaw, muzzle_yaw)) > max(out.aim_tol_rad, 0.14):
            return
        eff_acc = min(1.0, (out.moving_success_fraction if (out.fires_while_moving and hypot(float(c_vel[0]), float(c_vel[1])) > 0.25) else out.success_fraction) * accuracy_scale)
        if tgt.opening_radius_m > 0.0 and (eff_acc < 0.999 or aim_jitter_rad > 0.0):
            r_eff = max(0.12, tgt.opening_radius_m - 0.5 * self.radius)
            sigma_m = 0.0 if eff_acc >= 0.999 else r_eff / sqrt(-2.0 * log(max(1e-4, 1.0 - eff_acc)))
            dx, dy, dz = float(tgt.center_xyz[0]) - float(muzzle[0]), float(tgt.center_xyz[1]) - float(muzzle[1]), float(tgt.center_xyz[2]) - float(muzzle[2])
            d_h = max(0.35, hypot(dx, dy))
            ux, uy = dx / d_h, dy / d_h
            e_long = self.rng.gauss(0.0, sigma_m) if sigma_m > 0.0 else 0.0
            e_lat = (self.rng.gauss(0.0, sigma_m) if sigma_m > 0.0 else 0.0) + (self.rng.gauss(0.0, aim_jitter_rad * d_h) if aim_jitter_rad > 0.0 else 0.0)
            dx_p, dy_p = dx + ux * e_long - uy * e_lat, dy + uy * e_long + ux * e_lat
            d_aim = max(0.35, hypot(dx_p, dy_p))
            theta = atan2(float(vel[2]), max(1e-6, hypot(float(vel[0]), float(vel[1]))))
            denom_p = d_aim * tan(theta) - dz
            if denom_p > 0.10:
                c_th = cos(theta)
                v_p = sqrt(GRAVITY * d_aim * d_aim / (2.0 * c_th * c_th * denom_p))
                vel = np.array([(dx_p / d_aim) * v_p * c_th, (dy_p / d_aim) * v_p * c_th, v_p * sin(theta)])
        elif eff_acc < 0.995 or aim_jitter_rad > 0.0:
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
        watcher = self.watchers.get(tgt.opening_key)
        if watcher is not None:
            watcher.register(bid, self.stock[bid], self.name, muzzle)
        self.last_shot_s = now
        self.released_log.append({"t": round(now, 4), "robot": self.name, "piece": self.stock[bid], "flightS": fl_s, "kind": "shot"})

    def step_climber(self, now: float, model, data, enabled: bool, climbing: bool, endgame_target=None) -> None:
        import numpy as np

        if not self.has_climber or self.latched_s is not None:
            return
        if not enabled or not climbing:
            data.ctrl[self.lift_act] = data.ctrl[self.reach_act] = 0.0
            return
        self.climb_started_s = now if self.climb_started_s is None else self.climb_started_s
        at = now - self.climb_started_s
        ends = endgame_target.ends_xyz if (endgame_target is not None and endgame_target.ends_xyz is not None) else self.rung_ends_m
        if not self.snapped and at >= 0.45 and ends is not None:
            ax, ay, az = float(ends[0][0]), float(ends[0][1]), float(ends[0][2])
            bx, by, bz = float(ends[1][0]), float(ends[1][1]), float(ends[1][2])
            htip = data.xpos[self.hook_body] + data.xmat[self.hook_body].reshape(3, 3) @ np.array([0.025, 0.0, 0.0])
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            s = 0.5 if l2 < 1e-9 else max(0.0, min(1.0, ((float(htip[0]) - ax) * dx + (float(htip[1]) - ay) * dy) / l2))
            rx, ry, rz = ax + s * dx, ay + s * dy, az + s * (bz - az)
            if hypot(float(htip[0]) - rx, float(htip[1]) - ry) < 0.32 and abs(float(htip[2]) - rz) < 0.32:
                model.eq_data[self.snap_eq, 3:6] = [rx, ry, rz + 0.015]
                data.eq_active[self.snap_eq], self.snapped = 1, True
        data.ctrl[self.lift_act] = 0.185 * float(np.clip(at / 0.55, 0.0, 1.0)) - 0.595 * float(np.clip((at - 1.15) / 0.85, 0.0, 1.0))
        data.ctrl[self.reach_act] = 0.35 * float(np.clip((at - 0.55) / 0.45, 0.0, 1.0)) - 0.12 * float(np.clip((at - 1.35) / 0.55, 0.0, 1.0))
        if at >= min(2.15, self.spec.endgame.climb_s):
            if float(data.xpos[self.root][2]) <= 0.08:
                qadr = model.jnt_qposadr[model.body_jntadr[self.root]]
                data.qpos[qadr + 2] = WHEEL_RADIUS + 0.20
                data.qvel[self.root_dof:self.root_dof + 6] = 0.0
                data.xpos[self.root][2] = WHEEL_RADIUS + 0.20
            model.eq_data[self.hold_eq, 0:3] = 0.0
            model.eq_data[self.hold_eq, 3:6] = data.xpos[self.root]
            model.eq_data[self.hold_eq, 6:10] = data.xquat[self.root]
            data.eq_active[self.hold_eq], self.latched_s = 1, now
            if endgame_target is not None:
                self.latched_key = endgame_target.key
