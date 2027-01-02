"""Tier 2 MuJoCo port drivers, opening passage watchers, and staffed-supply helpers.

Extracted from ``concept_mujoco.py`` to keep both modules concise and acyclic.
Lazily imports NumPy only inside runtime methods.
"""

from __future__ import annotations

from math import atan2, cos, hypot, log, sin, sqrt, tan
import random

from .ai_targets import _compatible_output
from .concept_endgame import _target_z
from .concept_endgame_dock import elevated_lift_for_target, find_post_climb_place_target
from .concept_field import PlacementLedger, launch_zone_allows
from .concept_hopper import compute_concept_hopper_bounds, hopper_slots
from .concept_lead_aim import best_output_face, moving_shot_aligned
from .concept_mujoco_contacts import expel_beaching_pieces, extract_mujoco_contacts
from .concept_mujoco_ferry import eject_ferried_piece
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
    piece_matches,
    solve_ballistic_lead,
)
from .spatial_oracle import check_ballistic_clearance

WHEEL_RADIUS = 0.0508

from .concept_mujoco_snapshot import (
    _hopper_slots, build_3d_snapshot, build_3d_stock_list,
    hold_resting_and_parked, step_3d_staffed_supplies,
)

def _record_rest_place(driver, tgt, out_p, bid: int, inactive_idx, bid_to_idx) -> list[dict]:
    seed = driver.stock_seeds.get(bid)
    seed_kind = seed.kind if seed is not None else ""
    sup_tid = tgt.support_key.split(" ", 1)[0] if tgt.support_key else ""
    rest_z = float(tgt.center_xyz[2])
    if driver.placements is not None and tgt.support_key and sup_tid in driver.placements.rules.stackable_things:
        rest_z = driver.placements.next_stack_z(tgt.support_key, rest_z, 2.0 * driver.half_height, max_height_m=out_p.place_height_max_m)
    driver.resting_poses[bid] = (float(tgt.center_xyz[0]), float(tgt.center_xyz[1]), rest_z)
    out = driver.placements.record_placement(
        tgt.resolved_id, driver.entry.alliance, driver.stock[bid], tgt.support_key,
        piece_kind=seed_kind, release_height_max_m=out_p.place_height_max_m, piece_height_m=2.0 * driver.half_height,
    ) if (driver.placements is not None and tgt.support_key) else []
    if inactive_idx is not None and bid_to_idx is not None and bid in bid_to_idx:
        inactive_idx.add(bid_to_idx[bid])
    return out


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
        piece_half_height_m: float | None = None,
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
        self.half_height = piece_radius_m if piece_half_height_m is None else max(0.01, float(piece_half_height_m))
        self.rng = random.Random(seed + sum(ord(c) for c in self.name) * 31)
        self.slots = _hopper_slots(self.spec, self.radius, piece_half_height_m=self.half_height)
        self.held: list[int] = []
        self.held_since: dict[int, float] = {}
        self.dwell: dict[int, float] = {}
        self.last_capture_s, self.last_shot_s, self.climb_started_s, self.latched_s, self.snapped = -10.0, -10.0, None, None, False
        self.latched_key: str | None = None
        self.latched_period: str | None = None
        self._post_climb_latched_s: float | None = None
        self.climb_stage_idx: int = 0
        self.climbs: list[dict] = []
        self._snap_reach: float | None = None
        self._snap_rz: float | None = None
        self._snap_lift_u: float = 0.185
        self._climbing_active: bool = False
        self.intake_active: bool = False
        self.resting_poses: dict[int, tuple[float, float, float]] = {}
        self.captured_log, self.released_log = [], []
        self.self_hit_count, self.self_hit_log, self._recent_releases = 0, [], {}
        self._piece_geom_to_bid = {int(model.body_geomadr[bid]): bid for bid in self.stock}
        self._max_intake_reach = max(
            (hypot(0.5 * self.spec.frame_x_m + self.spec.bumper_m + ip.extension_m, 0.5 * self.spec.frame_y_m + self.spec.bumper_m + ip.extension_m) + 0.5 * ip.width_m + self.radius + 0.40
             for ip in self.spec.inputs),
            default=1.2,
        )
        self._hopper_reaction = None
        self._hopper_zero_t = None
        self._hopper_z_axis = None
        self._hopper_slot_vecs = None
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
        _behaviors = getattr(getattr(entry, "policy", None), "behaviors", ()) or ()
        self.has_blocker = any(b.module == "shot_blocker" for b in _behaviors) and self.spec.max_height_m > self.spec.stowed_height_m + 0.05
        if self.has_blocker:
            self.blocker_act = model.actuator(f"{self.name}_blocker_act").id
            self.blocker_jnt = model.joint(f"{self.name}_blocker_lift").qposadr[0]
            self.blocker_geom = model.geom(f"{self.name}_blocker_plate").id
        self.blocker_ext_m: float = 0.0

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
        self.intake_active = bool(deployed and enabled)
        for inp, act_id, _ in self.intake_ports:
            is_under = getattr(inp, "mount", "over-bumper") == "under-bumper"
            data.ctrl[act_id] = 0.0 if is_under else (inp.extension_m if self.intake_active else 0.0)

    def step_blocker(self, model, data, enabled: bool, blocking: bool) -> float:
        """Raise or stow the lightweight vertical blocker plate and toggle projectile collision."""
        if not self.has_blocker:
            self.blocker_ext_m = max(0.0, self.spec.max_height_m - self.spec.stowed_height_m) if (enabled and blocking) else 0.0
            return self.blocker_ext_m
        target = max(0.0, self.spec.max_height_m - self.spec.stowed_height_m) if (enabled and blocking) else 0.0
        data.ctrl[self.blocker_act] = target
        col = 1 if (enabled and blocking) else 0
        model.geom_contype[self.blocker_geom] = col
        model.geom_conaffinity[self.blocker_geom] = col
        self.blocker_ext_m = max(0.0, float(data.qpos[self.blocker_jnt]))
        return self.blocker_ext_m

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
                    vwx, vwy, _ = sol[0]
                    if out.fires_while_moving and hypot(float(c_vel[0]), float(c_vel[1])) >= 0.15:
                        aim_yaw = atan2(float(vwy) - float(c_vel[1]), float(vwx) - float(c_vel[0]))
                    else:
                        aim_yaw = atan2(float(vwy), float(vwx))
        else:
            aim_yaw = atan2(float(target[1]) - float(origin[1]), float(target[0]) - float(origin[0]))
        rel = heading_error(aim_yaw, yaw + face_angle(out.face))
        data.ctrl[self.turret_act] = max(out.turret_min_rad, min(out.turret_max_rad, rel))

    def try_capture(self, now: float, dt: float, model, data, enabled: bool, active: bool, excluded: set[int], inactive_bids: set[int] | None = None) -> None:
        if not (enabled and active) or len(self.held) >= self.spec.capacity:
            self.dwell.clear()
            return
        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        ox, oy = float(origin[0]), float(origin[1])
        reach_lim = self._max_intake_reach
        held_kinds = [self.stock_seeds[b].kind for b in self.held if b in self.stock_seeds]
        kind_can_hold: dict[str, bool] = {}
        kind_inputs: dict[str, list] = {}
        skip = inactive_bids or set()
        best: tuple[float, int, str, float] | None = None
        for bid, pid in self.stock.items():
            if bid in excluded or bid in self.held or bid in skip:
                continue
            p = data.xpos[bid]
            if abs(float(p[0]) - ox) > reach_lim or abs(float(p[1]) - oy) > reach_lim:
                if bid in self.dwell:
                    del self.dwell[bid]
                continue
            seed = self.stock_seeds.get(bid)
            if seed is not None:
                if seed.alliance is not None and seed.alliance != self.entry.alliance:
                    continue
                ok_h = kind_can_hold.get(seed.kind)
                if ok_h is None:
                    ok_h = self.spec.can_hold_piece(seed.kind, held_kinds)
                    kind_can_hold[seed.kind] = ok_h
                if not ok_h:
                    continue
                k_inps = kind_inputs.get(seed.kind)
                if k_inps is None:
                    k_inps = [ip for ip in self.spec.inputs if piece_matches(ip.pieces, seed.kind)]
                    kind_inputs[seed.kind] = k_inps
                pz = float(p[2])
                cands = [ip for ip in k_inps if max(0.0, ip.acquire_min_m - 0.06) <= pz <= ip.acquire_max_m + 0.06]
            else:
                cands = [self.spec.intake] if float(p[2]) <= 0.30 else []
            hit = None
            for inp in cands:
                nx, ny = face_normal(inp.face)
                lip_extra = self.spec.bumper_m if getattr(inp, "mount", "over-bumper") == "under-bumper" else 0.0
                rx_m = nx * (self.spec.frame_x_m / 2.0 + lip_extra + max(0.0, inp.extension_m))
                ry_m = ny * (self.spec.frame_y_m / 2.0 + lip_extra + max(0.0, inp.extension_m))
                mx = ox + float(rot[0, 0]) * rx_m + float(rot[0, 1]) * ry_m + float(rot[0, 2]) * self.radius
                my = oy + float(rot[1, 0]) * rx_m + float(rot[1, 1]) * ry_m + float(rot[1, 2]) * self.radius
                dx, dy = float(p[0]) - mx, float(p[1]) - my
                fx, fy = float(rot[0, 0]) * nx + float(rot[0, 1]) * ny, float(rot[1, 0]) * nx + float(rot[1, 1]) * ny
                if abs(-fy * dx + fx * dy) <= 0.5 * inp.width_m + self.radius + 0.06 and abs(fx * dx + fy * dy) <= 0.28 + self.radius:
                    hit = (inp, hypot(dx, dy))
                    break
            if hit is None:
                self.dwell.pop(bid, None)
                continue
            inp, d_m = hit
            eff_in_s = self.rate_limits.effective_intake_s(inp.seconds_per_piece)[0] if self.rate_limits else inp.seconds_per_piece
            dw = self.dwell.get(bid, 0.0) + dt
            self.dwell[bid] = dw
            if dw >= min(0.08, 0.5 * eff_in_s) and (best is None or d_m < best[0]):
                best = (d_m, bid, pid, eff_in_s)
        if best is None or now - self.last_capture_s < best[3] - 1e-6:
            return
        _, bid, pid, _ = best
        self.held.append(bid)
        self.held_since[bid] = now
        self.last_capture_s = now
        self.dwell.pop(bid, None)
        gid = model.body_geomadr[bid]
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
        self.captured_log.append({"t": round(now, 4), "robot": self.name, "piece": pid})

    def hold_in_hopper(self, mj, model, data) -> None:
        if not self.held and not (self.has_climber and self.latched_s is None and (self._climbing_active or self.snapped)):
            return
        import numpy as np

        if self._hopper_reaction is None:
            self._hopper_reaction = np.array([0.0, 0.0, -self.piece_mass * GRAVITY])
            self._hopper_zero_t = np.zeros(3)
            self._hopper_z_axis = np.array([0.0, 0.0, 1.0])
            fallback_z = max(0.16, getattr(self.spec, "ground_clearance_m", 0.085) + 0.06 + self.half_height)
            self._hopper_slot_vecs = [
                np.array([sx, sy, sz - WHEEL_RADIUS - 0.0005])
                for sx, sy, sz in (self.slots if self.slots else ((0.0, 0.0, fallback_z),))
            ]
        origin, rot = data.xpos[self.root], data.xmat[self.root].reshape(3, 3)
        reaction, zero_t = self._hopper_reaction, self._hopper_zero_t
        if self.held:
            base_vel = data.qvel[self.root_dof:self.root_dof + 3]
            root_quat = data.xquat[self.root]
            slot_vecs = self._hopper_slot_vecs
            last_slot = len(slot_vecs) - 1
            body_jntadr = model.body_jntadr
            jnt_qposadr = model.jnt_qposadr
            jnt_dofadr = model.jnt_dofadr
            qpos, qvel, qfrc = data.qpos, data.qvel, data.qfrc_applied
            for idx, bid in enumerate(self.held):
                world_pt = origin + rot @ slot_vecs[idx if idx < last_slot else last_slot]
                jnt = body_jntadr[bid]
                qadr, dadr = jnt_qposadr[jnt], jnt_dofadr[jnt]
                qpos[qadr:qadr + 3], qpos[qadr + 3:qadr + 7] = world_pt, root_quat
                qvel[dadr:dadr + 3], qvel[dadr + 3:dadr + 6] = base_vel, 0.0
                mj.mj_applyFT(model, data, reaction, zero_t, world_pt, self.root, qfrc)
        if self.has_climber and self.latched_s is None:
            if self._climbing_active and not self.snapped:
                data.qvel[self.root_dof:self.root_dof + 2] *= 0.88
            elif self.snapped:
                data.qvel[self.root_dof:self.root_dof + 2] *= 0.92
                err = np.cross(rot[:, 2], self._hopper_z_axis)
                ang_v = rot @ data.qvel[self.root_dof + 3:self.root_dof + 6]
                tau = np.array([1200.0 * float(err[0]) - 110.0 * float(ang_v[0]), 1200.0 * float(err[1]) - 110.0 * float(ang_v[1]), -25.0 * float(ang_v[2])])
                mj.mj_applyFT(model, data, zero_t, tau, origin, self.root, data.qfrc_applied)

    def try_deliver(
        self, mj, now: float, dt: float, model, data, enabled: bool, ready: bool,
        tgt: ScoringTargetSpec | None, out_p: OutputPortSpec | None,
        accuracy_scale: float = 1.0, aim_jitter_rad: float = 0.0,
        inactive_idx: set[int] | None = None, bid_to_idx: dict[int, int] | None = None,
        *, reserve_last_piece: bool = False, balance_tracker=None, phase_ctrl: str = "DRIVER_OPERATED",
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
                flags["states"].extend(_record_rest_place(self, tgt, out, bid, inactive_idx, bid_to_idx))
            elif tgt.opening_key:
                flags["events"].append({"key": tgt.opening_key, "at": round(now, 4), "piece": self.stock[bid], "robot": self.name, "direction": "FORWARD"})
                if inactive_idx is not None and bid_to_idx is not None and bid in bid_to_idx:
                    inactive_idx.add(bid_to_idx[bid])
            if balance_tracker is not None:
                b_ev, b_st = balance_tracker.record_piece_placed(tgt.support_key or tgt.opening_key, self.entry.alliance, self.stock[bid], self.name, now, phase_ctrl)
                flags["events"].extend(b_ev)
                flags["states"].extend(b_st)
                if inactive_idx is not None and bid_to_idx is not None and bid in bid_to_idx:
                    inactive_idx.add(bid_to_idx[bid])
            self.last_shot_s = now
            self.released_log.append({"t": round(now, 4), "robot": self.name, "piece": self.stock[bid], "kind": "place", "target": tgt.resolved_id})
            flags["placed"] = True
            return flags
        if reserve_last_piece and len(self.held) <= 1:
            return flags
        self._try_shoot_target(mj, now, dt, model, data, tgt, out, accuracy_scale, aim_jitter_rad, flags)
        return flags

    def try_post_climb_place(
        self, now: float, model, data, enabled: bool, scenario: ConceptMatchScenario,
        endgame_target=None, accuracy_scale: float = 1.0,
        inactive_idx: set[int] | None = None, bid_to_idx: dict[int, int] | None = None,
    ) -> dict:
        """Attempt one co-located post-climb placement while latched on an endgame station."""
        flags: dict = {"placed": False, "states": [], "events": []}
        if not (enabled and self.has_climber and self.latched_s is not None and self.held):
            return flags
        if self._post_climb_latched_s == self.latched_s:
            return flags
        origin = data.xpos[self.root]
        rx, ry = float(origin[0]), float(origin[1])
        elevated = elevated_lift_for_target(self.spec, endgame_target)
        held_bid = self.held[0]
        held_kind = self.stock_seeds[held_bid].kind if held_bid in self.stock_seeds else None
        found = find_post_climb_place_target(
            self.entry, scenario, (rx, ry), elevated, self.placements, held_kind, _compatible_output,
        )
        if found is None:
            return flags
        pc_tgt, pc_out = found
        if now - float(self.latched_s) + 1e-9 < float(pc_out.seconds_per_piece) + 0.6:
            return flags
        self._post_climb_latched_s = self.latched_s
        bid = self.held.pop(0)
        self.held_since.pop(bid, None)
        qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
        gid = model.body_geomadr[bid]
        hit = self.rng.random() <= min(1.0, float(pc_out.success_fraction) * float(accuracy_scale))
        if hit:
            data.qpos[qadr:qadr + 3] = list(pc_tgt.center_xyz)
            data.qvel[dadr:dadr + 6] = 0.0
            model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
            if pc_tgt.resolved_after_score == "rest":
                self.resting_poses[bid] = (float(pc_tgt.center_xyz[0]), float(pc_tgt.center_xyz[1]), float(pc_tgt.center_xyz[2]))
                if self.placements is not None and pc_tgt.support_key:
                    flags["states"].extend(self.placements.record_placement(pc_tgt.resolved_id, self.entry.alliance, self.stock[bid], pc_tgt.support_key))
                if inactive_idx is not None and bid_to_idx is not None and bid in bid_to_idx:
                    inactive_idx.add(bid_to_idx[bid])
            elif pc_tgt.opening_key:
                flags["events"].append({"key": pc_tgt.opening_key, "at": round(now, 4), "piece": self.stock[bid], "robot": self.name, "direction": "FORWARD"})
                if inactive_idx is not None and bid_to_idx is not None and bid in bid_to_idx:
                    inactive_idx.add(bid_to_idx[bid])
            flags["placed"] = True
        else:
            data.qpos[qadr:qadr + 3] = [rx, ry, self.radius]
            data.qvel[dadr:dadr + 6] = 0.0
            model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
        self.last_shot_s = now
        self.released_log.append({"t": round(now, 4), "robot": self.name, "piece": self.stock[bid], "kind": "place", "target": pc_tgt.resolved_id, "postClimb": True})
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
        tgt_bearing = atan2(float(tgt.center_xyz[1]) - float(origin[1]), float(tgt.center_xyz[0]) - float(origin[0]))
        best_f = best_output_face(out, tgt_bearing, yaw) if not self.has_turret else out.face
        ang = face_angle(best_f) + (float(data.qpos[self.turret_jnt]) if self.has_turret else 0.0)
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
        if not self.has_turret and out.fires_while_moving:
            aligned, _, _ = moving_shot_aligned(yaw, out, (float(c_vel[0]), float(c_vel[1])), (float(vel[0]), float(vel[1])))
            if not aligned:
                return
        else:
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
        data.qpos[qadr:qadr + 3], data.qpos[qadr + 3:qadr + 7] = muzzle, data.xquat[self.root]
        data.qvel[dadr:dadr + 3], data.qvel[dadr + 3:dadr + 6] = vel, 0.0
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
        if not (enabled and ready and ferry_xy is not None):
            return False
        return eject_ferried_piece(mj, now, dt, model, data, self, ferry_xy, out_p, wheel_radius=WHEEL_RADIUS)

    def check_self_hits(self, model, data, t_now: float, window_s: float = 0.35, contacts=None) -> None:
        if not self._recent_releases:
            return
        self._recent_releases = {b: v for b, v in self._recent_releases.items() if t_now - v[0] <= window_s}
        if not self._recent_releases or int(data.ncon) <= 0:
            return
        if contacts is None:
            contacts = extract_mujoco_contacts(data, with_normal_z=False)
        if contacts is None:
            return
        g1_list, g2_list, _ = contacts
        piece_map, self_map = self._piece_geom_to_bid, self._self_geom_ids
        for g1, g2 in zip(g1_list, g2_list):
            if g2 in self_map:
                p_bid, s_gid = piece_map.get(g1), g2
            elif g1 in self_map:
                p_bid, s_gid = piece_map.get(g2), g1
            else:
                continue
            if p_bid is None or p_bid not in self._recent_releases:
                continue
            _, log_idx = self._recent_releases.pop(p_bid)
            self.self_hit_count += 1
            self.released_log[log_idx]["shotObstructedBySelf"] = True
            self.self_hit_log.append({"t": round(t_now, 4), "robot": self.name, "piece": self.stock[p_bid], "geom": self_map[s_gid]})

    def try_bank(self, mj, now: float, model, data, enabled: bool, ready: bool, bank_target, out_p: OutputPortSpec | None, ctx: dict) -> bool:
        out = out_p or self.spec.output
        if not (enabled and ready and bank_target is not None) or not self.held or now - self.last_shot_s < out.seconds_per_piece:
            return False
        return eject_banked_piece(mj, now, model, data, self, bank_target, out, ctx)

    def unlatch(self, now: float, model, data) -> None:
        self._post_climb_latched_s = None
        unlatch_3d_climber_driver(self, now, model, data, WHEEL_RADIUS)

    def step_climber(self, now: float, model, data, enabled: bool, climbing: bool, endgame_target=None, all_targets=(), phase_ctrl: str = "DRIVER_OPERATED") -> None:
        if endgame_target is not None and _target_z(endgame_target) <= 0.04 and float(getattr(endgame_target, "lift_body_bottom_m", 0.0)) < 0.04:
            return
        step_3d_climber_driver(self, now, model, data, enabled, climbing, WHEEL_RADIUS, endgame_target, all_targets, phase_ctrl)
