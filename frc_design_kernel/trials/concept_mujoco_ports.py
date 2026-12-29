"""Tier 2 MuJoCo port drivers, opening passage watchers, and staffed-supply helpers.

Extracted from ``concept_mujoco.py`` to keep both modules concise and acyclic.
Lazily imports NumPy only inside runtime methods.
"""

from __future__ import annotations

from math import atan2, cos, hypot, log, sin, sqrt, tan
import random

from .concept_field import PlacementLedger, launch_zone_allows
from .concept_hopper import compute_concept_hopper_bounds, hopper_slots
from .concept_mujoco_watcher import (
    OpeningPassageWatcher,
    eject_banked_piece,
    step_3d_climber_driver,
    unlatch_3d_climber_driver,
)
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
from .spatial_oracle import check_ballistic_clearance

WHEEL_RADIUS = 0.0508


def _hopper_slots(spec: ConceptRobotSpec, piece_radius_m: float = 0.075) -> list[tuple[float, float, float]]:
    return hopper_slots(spec, piece_radius_m=piece_radius_m)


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


def build_3d_snapshot(scenario: ConceptMatchScenario, data, ctx: dict, stock_bodies: dict, stock_bids: list, t_now: float, events: list, states: list, floor_key: str | None = None, deliveries: list | None = None) -> dict:
    """Build one native Referee snapshot from current 3D MuJoCo state."""
    r_dict, held_owner, drivers = {}, {}, ctx["drivers"]
    for e in scenario.robots:
        drv = drivers[e.id]
        in_ext = float(data.qpos[drv.intake_ports[0][2]])
        lf_ext = max(0.0, drv.mast_z + WHEEL_RADIUS + 0.020 + max(0.0, float(data.qpos[drv.lift_jnt])) - e.spec.stowed_height_m) if drv.has_climber else 0.0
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
        if (drv.latched_s is not None or (pz > 0.06 and drv.snapped)) and eg_key is not None:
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
    cross_ov, arr_ov = ctx.get("crossing_piece_overrides") or {}, ctx.get("arrival_piece_overrides") or {}
    for i, (s, bid) in enumerate(zip(ctx["all_stock"], stock_bids)):
        if s.piece_id in cross_ov:
            pieces[s.piece_id] = {"kind": s.kind, "at": [round(float(v), 6) for v in cross_ov[s.piece_id]]}
            continue
        if s.piece_id in arr_ov:
            pieces[s.piece_id] = {"kind": s.kind, "at": [round(float(v), 4) for v in arr_ov[s.piece_id]]}
            continue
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
    if deliveries:
        snap["deliveries"] = deliveries
    if states:
        snap["states"] = states
    ctx["last_snap_t"] = round(t_now, 9)
    return snap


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
        polygons: tuple = (),
        rate_limits=None,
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
        self.polygons = polygons
        self.rate_limits = rate_limits
        self.radius, self.piece_mass, self.rung_ends_m = piece_radius_m, piece_mass_kg, rung_ends_m
        self.rng = random.Random(seed + sum(ord(c) for c in self.name) * 31)
        self.slots = _hopper_slots(self.spec, self.radius)
        self.held: list[int] = []
        self.held_since: dict[int, float] = {}
        self.dwell: dict[int, float] = {}
        self.last_capture_s, self.last_shot_s, self.climb_started_s, self.latched_s, self.snapped = -10.0, -10.0, None, None, False
        self.latched_key: str | None = None
        self.latched_period: str | None = None
        self.climb_stage_idx: int = 0
        self.climbs: list[dict] = []
        self._snap_reach: float | None = None
        self._snap_rz: float | None = None
        self._snap_lift_u: float = 0.185
        self._climbing_active: bool = False
        self.resting_poses: dict[int, tuple[float, float, float]] = {}
        self.captured_log, self.released_log = [], []
        self.self_hit_count, self.self_hit_log, self._recent_releases = 0, [], {}
        self._piece_geom_to_bid = {int(model.body_geomadr[bid]): bid for bid in self.stock}
        self._self_geom_ids = {
            gid: (model.geom(gid).name or f"geom_{gid}")
            for gid in range(int(model.ngeom))
            if (bn := (model.body(int(model.geom_bodyid[gid])).name or "")) == self.name or bn.startswith(f"{self.name}_")
        }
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
            self.lift_jnt, self.hook_body, self.mast_z = model.joint(f"{self.name}_lift").qposadr[0], model.body(f"{self.name}_hook").id, float(model.body(f"{self.name}_mast").pos[2])
            self.reach_jnt = model.joint(f"{self.name}_reach").qposadr[0]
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
        best: tuple[float, int, str, object] | None = None
        for bid, pid in self.stock.items():
            if bid in excluded or bid in self.held or bid in skip:
                continue
            p, seed = data.xpos[bid], self.stock_seeds.get(bid)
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
            dx, dy = float(p[0]) - float(mouth[0]), float(p[1]) - float(mouth[1])
            fx, fy = float(rot[0, 0]) * nx + float(rot[0, 1]) * ny, float(rot[1, 0]) * nx + float(rot[1, 1]) * ny
            if abs(-fy * dx + fx * dy) > 0.5 * inp.width_m + self.radius + 0.06 or abs(fx * dx + fy * dy) > 0.28 + self.radius:
                self.dwell.pop(bid, None)
                continue
            d_m = hypot(dx, dy)
            if best is None or d_m < best[0]:
                best = (d_m, bid, pid, inp)
        if best is None:
            return
        _, bid, pid, inp = best
        eff_in_s = self.rate_limits.effective_intake_s(inp.seconds_per_piece)[0] if self.rate_limits else inp.seconds_per_piece
        self.dwell[bid] = self.dwell.get(bid, 0.0) + dt
        if now - self.last_capture_s < eff_in_s - 1e-6 or self.dwell[bid] < min(0.08, 0.5 * eff_in_s):
            return
        self.held.append(bid)
        self.held_since[bid] = now
        self.last_capture_s = now
        self.dwell.pop(bid, None)
        gid = model.body_geomadr[bid]
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
        self.captured_log.append({"t": round(now, 4), "robot": self.name, "piece": pid})

    def hold_in_hopper(self, mj, model, data) -> None:
        import numpy as np

        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        base_vel, reaction, zero_t = data.qvel[self.root_dof:self.root_dof + 3], np.array([0.0, 0.0, -self.piece_mass * GRAVITY]), np.zeros(3)
        for idx, bid in enumerate(self.held):
            sx, sy, sz = self.slots[min(idx, len(self.slots) - 1)]
            world_pt = origin + rot @ np.array([sx, sy, sz - WHEEL_RADIUS - 0.0005])
            qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
            data.qpos[qadr:qadr + 3], data.qvel[dadr:dadr + 3], data.qvel[dadr + 3:dadr + 6] = world_pt, base_vel, 0.0
            mj.mj_applyFT(model, data, reaction, zero_t, world_pt, self.root, data.qfrc_applied)
        if self.has_climber and self.latched_s is None:
            if self._climbing_active and not self.snapped:
                data.qvel[self.root_dof:self.root_dof + 2] *= 0.88
            elif self.snapped:
                data.qvel[self.root_dof:self.root_dof + 2] *= 0.92
                err = np.cross(rot[:, 2], np.array([0.0, 0.0, 1.0]))
                ang_v = rot @ data.qvel[self.root_dof + 3:self.root_dof + 6]
                tau = np.array([1200.0 * float(err[0]) - 110.0 * float(ang_v[0]), 1200.0 * float(err[1]) - 110.0 * float(ang_v[1]), -25.0 * float(ang_v[2])])
                mj.mj_applyFT(model, data, zero_t, tau, origin, self.root, data.qfrc_applied)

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
        nominal_res = check_ballistic_clearance(
            (float(muzzle[0]), float(muzzle[1]), float(muzzle[2])),
            tgt.center_xyz,
            out,
            piece_radius_m=self.radius,
            field_obstacles=self.polygons,
            target_thing_id=tgt.opening_key.split(" ", 1)[0] if tgt.opening_key else None,
            opening_normal=tgt.opening_normal,
            rim_outer_radius_m=tgt.rim_outer_radius_m or None,
            robot_yaw_rad=yaw,
            dispersion_sigma_m=0.0,
            chassis_vel_xy=(float(c_vel[0]), float(c_vel[1])) if out.fires_while_moving else None,
            rim_clearance_m=tgt.rim_clearance_m or None,
            check_yaw=False,
        )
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
            watcher.register(
                bid, self.stock[bid], self.name, muzzle,
                t_reg=now, nominal_clear=nominal_res.feasible, nominal_reason=nominal_res.reason,
            )
        self.last_shot_s = now
        self.released_log.append({
            "t": round(now, 4), "robot": self.name, "piece": self.stock[bid], "flightS": fl_s,
            "kind": "shot", "nominalClear": nominal_res.feasible, "nominalReason": nominal_res.reason,
            "shotObstructedBySelf": False,
        })
        self._recent_releases[bid] = (now, len(self.released_log) - 1)

    def try_ferry(
        self, mj, now: float, dt: float, model, data, enabled: bool, ready: bool,
        ferry_xy: tuple[float, float] | None, out_p: OutputPortSpec | None = None,
    ) -> bool:
        import numpy as np

        out = out_p or self.spec.output
        if not (enabled and ready and ferry_xy is not None) or not self.held or now - self.last_shot_s < out.seconds_per_piece:
            return False
        bid = self.held[0]
        if now - self.held_since[bid] < self.spec.transfer_s:
            return False
        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        ang = face_angle(out.face) + (float(data.qpos[self.turret_jnt]) if self.has_turret else 0.0)
        reach = muzzle_reach_m(self.spec)
        muzzle = origin + rot @ np.array([cos(ang) * reach, sin(ang) * reach, max(0.27, out.release_height_m - WHEEL_RADIUS)])
        tx = float(ferry_xy[0]) + self.rng.uniform(-0.35, 0.35)
        ty = float(ferry_xy[1]) + self.rng.uniform(-0.35, 0.35)
        fl_s = max(0.45, min(0.85, hypot(tx - float(muzzle[0]), ty - float(muzzle[1])) / 2.8 + 0.35))
        vx = (tx - float(muzzle[0])) / fl_s
        vy = (ty - float(muzzle[1])) / fl_s
        vz = (max(0.10, self.radius + 0.04) - float(muzzle[2]) + 0.5 * GRAVITY * fl_s * fl_s) / fl_s
        vel = np.array([vx, vy, max(0.8, min(4.2, vz))], dtype=float)
        self.held.pop(0)
        self.held_since.pop(bid, None)
        gid = model.body_geomadr[bid]
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
        qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
        data.qpos[qadr:qadr + 3], data.qvel[dadr:dadr + 3], data.qvel[dadr + 3:dadr + 6] = muzzle, vel, 0.0
        self.last_shot_s = now
        self.released_log.append({"t": round(now, 4), "robot": self.name, "piece": self.stock[bid], "flightS": round(fl_s, 3), "kind": "ferry", "shotObstructedBySelf": False})
        self._recent_releases[bid] = (now, len(self.released_log) - 1)
        return True

    def check_self_hits(self, model, data, t_now: float, window_s: float = 0.35) -> None:
        if not self._recent_releases:
            return
        self._recent_releases = {b: v for b, v in self._recent_releases.items() if t_now - v[0] <= window_s}
        if not self._recent_releases or data.ncon <= 0:
            return
        for c_idx in range(int(data.ncon)):
            con = data.contact[c_idx]
            g1, g2 = int(con.geom1), int(con.geom2)
            p_bid, s_gid = (self._piece_geom_to_bid.get(g1), g2) if g2 in self._self_geom_ids else (self._piece_geom_to_bid.get(g2), g1) if g1 in self._self_geom_ids else (None, -1)
            if p_bid is None or p_bid not in self._recent_releases:
                continue
            _, log_idx = self._recent_releases.pop(p_bid)
            self.self_hit_count += 1
            self.released_log[log_idx]["shotObstructedBySelf"] = True
            self.self_hit_log.append({"t": round(t_now, 4), "robot": self.name, "piece": self.stock[p_bid], "geom": self._self_geom_ids[s_gid]})

    def try_bank(self, mj, now: float, model, data, enabled: bool, ready: bool, bank_target, out_p: OutputPortSpec | None, ctx: dict) -> bool:
        out = out_p or self.spec.output
        if not (enabled and ready and bank_target is not None) or not self.held or now - self.last_shot_s < out.seconds_per_piece:
            return False
        return eject_banked_piece(mj, now, model, data, self, bank_target, out, ctx)

    def unlatch(self, now: float, model, data) -> None:
        unlatch_3d_climber_driver(self, now, model, data, WHEEL_RADIUS)

    def step_climber(self, now: float, model, data, enabled: bool, climbing: bool, endgame_target=None, all_targets=(), phase_ctrl: str = "DRIVER_OPERATED") -> None:
        step_3d_climber_driver(self, now, model, data, enabled, climbing, WHEEL_RADIUS, endgame_target, all_targets, phase_ctrl)


def _piece_and_bot_geom_maps(model, ctx: dict, stock_bids: list[int]) -> tuple[dict[int, int], dict[int, object]]:
    cached = ctx.get("_beach_geom_maps")
    if cached is not None:
        return cached
    piece_g2b = {int(model.body_geomadr[bid]): bid for bid in stock_bids}
    bot_g2drv: dict[int, object] = {}
    for drv in ctx["drivers"].values():
        g0 = int(model.body_geomadr[drv.root])
        gn = int(model.body_geomnum[drv.root])
        for gid in range(g0, g0 + gn):
            gname = model.geom(gid).name or ""
            if "_bumper" in gname or "_side" in gname or gname.endswith("_chassis"):
                bot_g2drv[gid] = drv
    cached = (piece_g2b, bot_g2drv)
    ctx["_beach_geom_maps"] = cached
    return cached


def expel_beaching_pieces(model, data, ctx: dict, stock_bids: list[int]) -> None:
    """Prevent loose floor pieces from wedging under robot bumpers/chassis and high-centering wheels."""
    if data.ncon <= 0 or not stock_bids:
        return
    piece_g2b, bot_g2drv = _piece_and_bot_geom_maps(model, ctx, stock_bids)
    handled: set[int] = set()
    for c_idx in range(data.ncon):
        con = data.contact[c_idx]
        g1, g2 = int(con.geom1), int(con.geom2)
        if g1 in piece_g2b and g2 in bot_g2drv:
            p_bid, drv = piece_g2b[g1], bot_g2drv[g2]
        elif g2 in piece_g2b and g1 in bot_g2drv:
            p_bid, drv = piece_g2b[g2], bot_g2drv[g1]
        else:
            continue
        if p_bid in handled or drv.snapped or drv.latched_s is not None or p_bid in drv.held or p_bid in drv.resting_poses:
            continue
        origin, pos = data.xpos[drv.root], data.xpos[p_bid]
        dx, dy = float(pos[0] - origin[0]), float(pos[1] - origin[1])
        rot = data.xmat[drv.root].reshape(3, 3)
        lx = float(rot[0, 0]) * dx + float(rot[1, 0]) * dy
        ly = float(rot[0, 1]) * dx + float(rot[1, 1]) * dy
        hx = 0.5 * drv.spec.frame_x_m + drv.spec.bumper_m
        hy = 0.5 * drv.spec.frame_y_m + drv.spec.bumper_m
        inside = abs(lx) < hx - 0.012 and abs(ly) < hy - 0.012 and float(pos[2]) < float(origin[2]) + 0.13
        wedging = abs(float(con.frame[2])) > 0.22 and float(pos[2]) < float(origin[2]) + 0.095
        if not (inside or wedging):
            continue
        handled.add(p_bid)
        dist = hypot(dx, dy)
        ux, uy = (dx / dist, dy / dist) if dist > 1e-4 else (float(rot[0, 0]), float(rot[1, 0]))
        jadr = int(model.body_jntadr[p_bid])
        qadr, dadr = int(model.jnt_qposadr[jadr]), int(model.jnt_dofadr[jadr])
        if inside:
            pad = float(model.geom_size[int(model.body_geomadr[p_bid])][0]) + 0.02
            data.qpos[qadr] = float(origin[0]) + ux * (max(hx, hy) + pad)
            data.qpos[qadr + 1] = float(origin[1]) + uy * (max(hx, hy) + pad)
        v_rad = float(data.qvel[dadr]) * ux + float(data.qvel[dadr + 1]) * uy
        if v_rad < 2.2:
            data.qvel[dadr] += (2.2 - v_rad) * ux
            data.qvel[dadr + 1] += (2.2 - v_rad) * uy
        if float(data.qvel[dadr + 2]) > 0.0:
            data.qvel[dadr + 2] *= 0.2
        if float(origin[2]) > WHEEL_RADIUS + 0.004 and float(data.qvel[drv.root_dof + 2]) > 0.0:
            data.qvel[drv.root_dof + 2] *= 0.25
