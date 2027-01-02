"""Tier 2 MuJoCo port drivers, opening passage watchers, and staffed-supply helpers.

Extracted from ``concept_mujoco.py`` to keep both modules concise and acyclic.
Lazily imports NumPy only inside runtime methods.
"""

from __future__ import annotations

from dataclasses import replace
from math import atan2, cos, hypot, log, sin, sqrt, tan
import random

from .concept_endgame import park_platform_touch_for_pose
from .concept_field import PlacementLedger, launch_zone_allows, piece_belongs_each_alliance
from .concept_hopper import compute_concept_hopper_bounds, hopper_slots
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
from .concept_spec_scenario import snapshot_piece_dict
from .spatial_oracle import check_ballistic_clearance

WHEEL_RADIUS = 0.0508


def _hopper_slots(
    spec: ConceptRobotSpec, piece_radius_m: float = 0.075, *, piece_half_height_m: float | None = None,
) -> list[tuple[float, float, float]]:
    return hopper_slots(spec, piece_radius_m=piece_radius_m, piece_half_height_m=piece_half_height_m)


def build_3d_stock_list(scenario: ConceptMatchScenario, *, season=None) -> tuple[list[StockSeed], set[int], dict[str, list[int]]]:
    """Merge initial stock and staffed-supply reserve pieces for MJCF model creation."""
    from .concept_stations import compute_rack_slot_xyz

    all_stock = list(scenario.stock)
    inactive_idx: set[int] = set()
    supply_queues: dict[str, list[int]] = {}
    for sup in scenario.staffed_supplies:
        q: list[int] = []
        sup_al = sup.alliance.upper() if piece_belongs_each_alliance(season, sup.kind) and sup.alliance.upper() in ("BLUE", "RED") else None
        for k in range(max(0, sup.count)):
            idx = len(all_stock)
            at_xyz = (
                compute_rack_slot_xyz(sup, k, scenario.piece_radius_m, 2.0 * scenario.piece_radius_m)
                if sup.rack_xyz is not None
                else (0.0, 0.0, -5.0 - 0.15 * k)
            )
            all_stock.append(StockSeed(f"{sup.supply_id}-{k + 1}", sup.kind, at_xyz, sup.area, alliance=sup_al))
            inactive_idx.add(idx)
            q.append(idx)
        supply_queues[sup.supply_id] = q
    if season is not None:
        by_pid = {s.piece_id: i for i, s in enumerate(all_stock)}
        for e in scenario.robots:
            for pid in e.preload_ids[:e.spec.capacity]:
                idx = by_pid.get(pid)
                if idx is not None and all_stock[idx].alliance is None and piece_belongs_each_alliance(season, all_stock[idx].kind):
                    all_stock[idx] = replace(all_stock[idx], alliance=e.alliance.upper())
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
        is_under = getattr(e.spec.intake, "mount", "over-bumper") == "under-bumper"
        in_ext = 0.0 if is_under else float(data.qpos[drv.intake_ports[0][2]])
        lf_ext = max(0.0, drv.mast_z + WHEEL_RADIUS + 0.020 + max(0.0, float(data.qpos[drv.lift_jnt])) - e.spec.stowed_height_m) if drv.has_climber else 0.0
        bl_ext = float(getattr(drv, "blocker_ext_m", 0.0))
        act_ext = max(lf_ext, bl_ext)
        origin, rot = data.xpos[drv.root], data.xmat[drv.root].reshape(3, 3)
        yaw = atan2(float(rot[1, 0]), float(rot[0, 0]))
        hx, hy = e.spec.frame_x_m / 2.0 + e.spec.bumper_m, e.spec.frame_y_m / 2.0 + e.spec.bumper_m
        c, s = cos(yaw), sin(yaw)
        px, py, pz = float(origin[0]), float(origin[1]), max(0.0, float(origin[2]) - WHEEL_RADIUS)
        xf = lambda cs: [[px + c * cx - s * cy, py + s * cx + c * cy] for cx, cy in cs]
        uh = e.spec.effective_upright_height_m(held_count=len(drv.held), active_height_m=(e.spec.stowed_height_m + act_ext if act_ext > 0.0 else None))
        rp = {"plan": xf(((-hx, -hy), (hx + in_ext, -hy), (hx + in_ext, hy), (-hx, hy))), "band": [pz, pz + uh], "upright_height_m": uh}
        bp = {"plan": xf(((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))), "band": [pz + 0.056, pz + 0.156], "upright_height_m": 0.10}
        eg_list = scenario.alliance_endgame_targets(e.alliance)
        eg_key = drv.latched_key or (eg_list[0].key if eg_list else None)
        park_key = park_platform_touch_for_pose(ctx.get("park_platforms"), e.alliance, (px, py), pz) if drv.latched_s is None else None
        if (drv.latched_s is not None or (pz > 0.06 and drv.snapped)) and eg_key is not None and park_key is None:
            touches = [{"part": "ROBOT", "other": eg_key, "kind": "SUPPORT"}]
        elif park_key is not None:
            touches = [{"part": "ROBOT", "other": park_key, "kind": "SUPPORT"}]
        elif floor_key is not None and pz < 0.06:
            touches = [{"part": "ROBOT", "other": floor_key, "kind": "SUPPORT"}]
        else:
            touches = []
        if abs(t_now) <= 1e-9 and ctx.get("start_wall_targets"):
            from .start_wall import robot_start_wall_touches
            touches.extend(robot_start_wall_touches(ctx["start_wall_targets"], e.alliance, (px, py), yaw, hx, hy))
        r_dict[e.id] = {"alliance": e.alliance, "slot": e.slot, "parts": {"ROBOT": rp, "BUMPERS": bp}, "touches": touches}
        for bid in drv.held:
            held_owner[stock_bodies[bid]] = e.id
    cur_pieces: dict[str, dict] = {}
    forced_pieces: dict[str, dict] = {}
    placed_sup = ctx["placements"].piece_support
    cross_ov, arr_ov = ctx.get("crossing_piece_overrides") or {}, ctx.get("arrival_piece_overrides") or {}
    for i, (s, bid) in enumerate(zip(ctx["all_stock"], stock_bids)):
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
        if i in ctx["inactive_idx"]:
            if s.piece_id in placed_sup:
                cur_pieces[s.piece_id] = snapshot_piece_dict(
                    s, [round(float(v), 4) for v in data.xpos[bid]],
                    touches=[{"other": placed_sup[s.piece_id], "kind": "SUPPORT"}],
                )
            continue
        if s.piece_id in held_owner:
            cur_pieces[s.piece_id] = snapshot_piece_dict(
                s, [round(float(v), 4) for v in data.xpos[bid]],
                holder=held_owner[s.piece_id], borne_by=held_owner[s.piece_id],
            )
        else:
            cur_pieces[s.piece_id] = snapshot_piece_dict(s, [round(float(v), 4) for v in data.xpos[bid]])
    prev_pieces = ctx.setdefault("last_snap_pieces", {})
    first_snap = not bool(ctx.get("first_snap_sent", False))
    if first_snap:
        pieces: dict[str, dict | None] = dict(cur_pieces)
    else:
        pieces = {pid: val for pid, val in cur_pieces.items() if prev_pieces.get(pid) != val}
        pieces.update(forced_pieces)
        for pid in set(prev_pieces) - set(cur_pieces):
            pieces[pid] = None
    ctx["last_snap_pieces"] = cur_pieces
    ctx["first_snap_sent"] = True
    ctx["piece_visibility_dirty"] = False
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

