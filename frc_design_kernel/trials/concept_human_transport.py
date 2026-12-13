"""Real-time off-field staged rack placement and human carry/walk transport for MuJoCo concept matches."""

from __future__ import annotations

from collections.abc import Sequence
from math import atan2, cos, hypot, sin, sqrt

from game_model.field import Piece, Thing
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route
from game_model.scoring import unwrap
from game_model.vocab import Belonging, ThingKind

from .concept_human_routes import _pt_in_poly, emit_human_delivery, solve_over_barrier_arc
from .concept_metrics import StaffedSupplySpec, chute_slot_lateral_offsets, resolve_chute_slots_xy


def _poly_edge_dist(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> float:
    px, py, best_d2, n = xy[0], xy[1], float("inf"), len(poly)
    for i in range(n):
        ax, ay = poly[i]
        cx, cy = poly[(i + 1) % n]
        dx, dy = cx - ax, cy - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        d2 = (px - (ax + t * dx)) ** 2 + (py - (ay + t * dy)) ** 2
        if d2 < best_d2:
            best_d2 = d2
    return sqrt(best_d2)


def place_rack_in_zone(
    top_xy: tuple[float, float], ux: float, uy: float, it, field, al_enum, boundary: Sequence[tuple[float, float]],
) -> tuple[float, float, float]:
    """Place an off-field chute supply rack 1.45..1.85 m from ``top_xy`` inside its enclosing off-field zone."""
    stand_xy = (top_xy[0] - ux * 0.45, top_xy[1] - uy * 0.45)
    zone_poly: tuple[tuple[float, float], ...] | None = None
    cands = ([it] if getattr(it, "of", "").startswith("zone.") else []) + [
        z for z in getattr(field, "items", ()) if z is not it and z.kind == GeometryKind.SHAPE and z.of.startswith("zone.")
    ]
    cands.sort(key=lambda z: 0 if z.alliance == al_enum else 1)
    for z in cands:
        for pc in getattr(z, "pieces", ()):
            if len(pc.plan) < 3:
                continue
            poly = tuple((float(p[0]), float(p[1])) for p in pc.plan)
            zc = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
            if boundary and _pt_in_poly(zc, boundary):
                continue
            if z is it or _pt_in_poly(stand_xy, poly):
                zone_poly = poly
                break
        if zone_poly is not None:
            break
    tx, ty = -uy, ux
    if zone_poly is not None:
        xs, ys = [p[0] for p in zone_poly], [p[1] for p in zone_poly]
        far_x = min(xs) if abs(min(xs)) > abs(max(xs)) else max(xs)
        mid_y = 0.5 * (min(ys) + max(ys))
        anchors = (
            (far_x, mid_y), (0.35 * top_xy[0] + 0.65 * far_x, mid_y),
            (sum(xs) / len(xs), sum(ys) / len(ys)), (0.5 * (min(xs) + max(xs)), mid_y),
            (top_xy[0] - ux, top_xy[1] - uy), (top_xy[0] - ux + 0.6 * tx, top_xy[1] - uy + 0.6 * ty),
            (top_xy[0] - ux - 0.6 * tx, top_xy[1] - uy - 0.6 * ty),
        )
        dirs = [((ax - top_xy[0]) / dn, (ay - top_xy[1]) / dn) for ax, ay in anchors if (dn := hypot(ax - top_xy[0], ay - top_xy[1])) > 1e-4]
        for w_margin in (0.25, 0.12):
            for dist in (1.65, 1.75, 1.55, 1.85, 1.45, 1.25):
                for dx, dy in dirs:
                    rx, ry = top_xy[0] + dx * dist, top_xy[1] + dy * dist
                    if not _pt_in_poly((rx, ry), zone_poly) or _poly_edge_dist((rx, ry), zone_poly) < 0.35:
                        continue
                    if all(
                        _pt_in_poly((w := (rx - ux * 0.42 + tx * lat, ry - uy * 0.42 + ty * lat)), zone_poly)
                        and _poly_edge_dist(w, zone_poly) >= w_margin
                        for lat in (-0.28, 0.0, 0.28)
                    ):
                        return (round(rx, 3), round(ry, 3), 0.06)
    return (round(top_xy[0] - ux * 0.72, 3), round(top_xy[1] - uy * 0.72, 3), 0.06)


def _place_is_on_field(place, field, boundary: Sequence[tuple[float, float]]) -> bool:
    if getattr(place, "kind", None) is ThingKind.FIELD:
        return True
    if field is None or len(boundary) < 3:
        return False
    bxs = [float(p[0]) for p in boundary]
    bys = [float(p[1]) for p in boundary]
    bx0, bx1, by0, by1 = min(bxs) - 0.20, max(bxs) + 0.20, min(bys) - 0.20, max(bys) + 0.20
    pid = getattr(place, "id", "")
    found_any = False
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.SHAPE or it.of != pid:
            continue
        for pc in getattr(it, "pieces", ()):
            if len(pc.plan) < 3:
                continue
            found_any = True
            xs = [float(p[0]) for p in pc.plan]
            ys = [float(p[1]) for p in pc.plan]
            if not (min(xs) >= bx0 and max(xs) <= bx1 and min(ys) >= by0 and max(ys) <= by1):
                return False
            if not _pt_in_poly((sum(xs) / len(xs), sum(ys) / len(ys)), boundary):
                return False
    return found_any


def intuit_after_score_by_opening(
    season, field, staffed_supplies: Sequence[StaffedSupplySpec],
) -> dict[tuple[str, str], str]:
    """Derive ``afterScore`` (``return`` / ``supply:...`` / ``leave``) from ``Route`` topology and ``field.boundary``."""
    if season is None or not hasattr(season, "of_type"):
        return {}
    boundary = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ())) if field is not None else ()
    person_origins: set[str] = set()
    for rt in season.of_type(Route):
        mover = rt.moved_by
        is_dt_person = (
            (mover.kind is ThingKind.PERSON and getattr(mover, "belongs", None) is not Belonging.SHARED)
            or (mover.kind is ThingKind.GROUPING and any(
                getattr(m, "kind", None) is ThingKind.PERSON and getattr(m, "belongs", None) is not Belonging.SHARED
                for m in getattr(mover, "members", ())
            ))
        )
        if is_dt_person and any(isinstance(unwrap(p), Piece) for p in rt.pieces):
            person_origins.add(unwrap(rt.from_place).id)
            for thr in rt.through:
                person_origins.add(unwrap(thr).id)
    struct_dest: dict[str, object] = {}
    for rt in season.of_type(Route):
        to_p = unwrap(rt.to_place)
        for thr in rt.through:
            struct_dest[unwrap(thr).id] = to_p
    for th in season.of_type(Thing):
        if th.id not in struct_dest:
            for par in getattr(th, "part_of", ()):
                pid = unwrap(par).id
                if pid in struct_dest:
                    struct_dest[th.id] = struct_dest[pid]
                    break
    out: dict[tuple[str, str], str] = {}
    for tid, to_p in struct_dest.items():
        if _place_is_on_field(to_p, field, boundary):
            for al in ("BLUE", "RED", "NONE"):
                out[(tid, al)] = "return"
            continue
        recirc = to_p.id in person_origins
        for al in ("BLUE", "RED", "NONE"):
            if recirc:
                sup = next((s for s in staffed_supplies if s.alliance == al), None)
                if sup is not None:
                    out[(tid, al)] = f"supply:{sup.supply_id}"
                    continue
            out[(tid, al)] = "leave"
    return out


def compute_rack_slot_xyz(
    sup: StaffedSupplySpec, k: int, piece_radius_m: float, piece_height_m: float,
) -> tuple[float, float, float]:
    """Place reserve piece ``k`` into a neat off-field vertical stack at ``sup.rack_xyz``."""
    rx, ry, rz = sup.rack_xyz or sup.drop_xyz
    dx, dy = float(sup.chute_dir_xyz[0]), float(sup.chute_dir_xyz[1])
    dn = hypot(dx, dy) or 1.0
    ux, uy = dx / dn, dy / dn
    tx, ty = -uy, ux
    cols, rows, per_stack = 3, 2, 10
    stack_id = k // per_stack
    layer = k % per_stack
    col = (stack_id % cols) - 1
    row = (stack_id // cols) % rows
    step_xy = max(0.22, 2.15 * piece_radius_m)
    step_z = max(0.055, piece_height_m * 1.05)
    px = rx + tx * (col * step_xy) - ux * (row * step_xy)
    py = ry + ty * (col * step_xy) - uy * (row * step_xy)
    pz = max(0.05, rz) + layer * step_z
    return (round(px, 4), round(py, 4), round(pz, 4))


def _step_tray_clears(ctx: dict, t: float) -> None:
    clears = ctx.setdefault("tray_clears", [])
    if not clears:
        return
    rack_poses = ctx.setdefault("rack_poses", {})
    rem = []
    for cl in clears:
        idx = cl["idx"]
        if t < cl["t_grab"]:
            rem.append(cl)
        elif t < cl["t_drop"]:
            u = (t - cl["t_grab"]) / max(1e-6, cl["t_drop"] - cl["t_grab"])
            p0, p1 = cl["p_pick"], cl["p_stack"]
            rack_poses[idx] = (
                p0[0] + (p1[0] - p0[0]) * u,
                p0[1] + (p1[1] - p0[1]) * u,
                max(0.85, p0[2] + (p1[2] - p0[2]) * u),
            )
            rem.append(cl)
        elif t < cl["t_done"]:
            rack_poses[idx] = cl["p_stack"]
            rem.append(cl)
        else:
            rack_poses[idx] = cl["p_stack"]
    clears[:] = rem


def find_waiting_slot_request(
    sup: StaffedSupplySpec,
    scenario,
    robot_positions: dict[str, tuple[float, float]],
    robot_held_counts: dict[str, int],
    robot_decs: dict,
    active_carry_slots: set[int],
    uncollected_piece_xys: Sequence[tuple[float, float]],
    in_flight_slot_counts: dict[int, int] | None = None,
) -> int | None:
    """Return the chute slot index requested by a waiting/approaching alliance robot, or None if no teammate is present."""
    scen_robots = getattr(scenario, "robots", ())
    al_robots = [e for e in scen_robots if e.alliance.upper() == sup.alliance.upper()]
    if not al_robots:
        return None if scen_robots else 0
    slots_xy = resolve_chute_slots_xy(sup)
    if not slots_xy:
        return None
    in_flight_map = in_flight_slot_counts or {}
    leaving_actions = ("drive_to_score", "deliver", "drive_to_ferry", "ferry_release", "drive_to_endgame", "climb")
    prefix = f"station:{sup.supply_id}:slot-"
    best: tuple[float, int] | None = None
    for e in al_robots:
        rem_cap = e.spec.capacity - int(robot_held_counts.get(e.id, 0))
        if rem_cap <= 0:
            continue
        r_xy = robot_positions.get(e.id)
        if r_xy is None:
            continue
        dec = robot_decs.get(e.id)
        if dec is not None and dec.action in leaving_actions:
            continue
        goal_id = str(getattr(dec, "goal_id", "") or "")
        s_idx = None
        if goal_id.startswith(prefix):
            try:
                parsed = int(goal_id[len(prefix):]) - 1
                if 0 <= parsed < len(slots_xy):
                    s_idx = parsed
            except ValueError:
                s_idx = None
        if s_idx is None:
            s_idx = min(range(len(slots_xy)), key=lambda i: hypot(r_xy[0] - slots_xy[i][0], r_xy[1] - slots_xy[i][1]))
        if s_idx in active_carry_slots:
            continue
        sx, sy = slots_xy[s_idx]
        d_slot = hypot(r_xy[0] - sx, r_xy[1] - sy)
        if d_slot > 1.85:
            continue
        near_uncollected = sum(1 for px, py in uncollected_piece_xys if hypot(px - sx, py - sy) <= 1.05)
        dedicated = int(in_flight_map.get(s_idx, 0)) + near_uncollected
        if dedicated >= rem_cap:
            continue
        if best is None or d_slot < best[0]:
            best = (d_slot, s_idx)
    return best[1] if best is not None else None


def _match_person_id(ctx: dict, sup: StaffedSupplySpec, worker: int) -> str | None:
    roster = ctx.get("people_roster") or {}
    al = sup.alliance.upper()
    cands = [pid for pid, row in roster.items() if str(row.get("alliance", "")).upper() == al]
    return cands[worker % len(cands)] if cands else None


def _resolve_throw_target(scenario, sup: StaffedSupplySpec):
    tkey = getattr(sup, "target_key", "")
    for tgt in scenario.alliance_scoring_targets(sup.alliance):
        if not tkey or tgt.opening_key == tkey or tgt.resolved_id == tkey:
            return tgt
    return None


def _record_human_delivery_artifacts(scenario, ctx: dict, c: dict, seed, t: float) -> None:
    sup, pid_person = c.get("sup"), c.get("person_id")
    if sup is None or not pid_person or not getattr(sup, "opening_key", ""):
        return
    arr = c.get("aim_xyz") or sup.drop_xyz
    rel = sup.release_xyz or c["p0"]
    outline = c.get("opening_outline") or (ctx.get("opening_outlines") or {}).get(sup.opening_key, ())
    res = emit_human_delivery(
        piece_id=seed.piece_id, piece_kind=seed.kind, person_id=pid_person,
        release_xyz=rel, arrival_xyz=arr, opening_key=sup.opening_key,
        opening_through=getattr(sup, "opening_through", (-1.0, 0.0, 0.0)),
        t_rel=c["t0"], t_cross=t + 0.05, t_arrive=t + 0.15, opening_outline=outline,
        route_kind=getattr(sup, "route_kind", "chute"), target=c.get("throw_target"),
        throw_succeeded=bool(c.get("throw_succeeded", False)),
    )
    ctx.setdefault("pending_human_events", []).append({**res["crossing_event"], "_cross_xyz": res["cross_xyz"]})
    ctx.setdefault("pending_human_deliveries", []).append({**res["delivery"], "_arrive_xyz": arr})
    if res["ballistic_arc"]:
        ctx.setdefault("human_delivery_arcs", []).append({"piece": seed.piece_id, "t": round(t, 4), "arc": res["ballistic_arc"]})
    if res["passage_events"]:
        ctx.setdefault("pending_passage_events", []).extend(res["passage_events"])


def _release_carried_piece(scenario, model, data, ctx: dict, stock_bids: list[int], c: dict, t: float, returns: dict) -> None:
    idx, bid = c["idx"], stock_bids[c["idx"]]
    ctx["inactive_idx"].discard(idx)
    ctx.get("rack_poses", {}).pop(idx, None)
    gid = model.body_geomadr[bid]
    model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
    qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
    p1, rkind = c["p1"], c.get("route_kind", "chute")
    data.qpos[qadr + 3:qadr + 7] = [1.0, 0.0, 0.0, 0.0]
    data.qvel[dadr + 3:dadr + 6] = 0.0
    if rkind in ("over_wall", "over_wall_score") and c.get("launch_vel") is not None:
        data.qpos[qadr:qadr + 3], data.qvel[dadr:dadr + 3] = [p1[0], p1[1], p1[2]], list(c["launch_vel"])
    elif rkind == "floor_feed":
        dx, dy, _ = c["dir_xyz"]
        hn = hypot(dx, dy) or 1.0
        data.qpos[qadr:qadr + 3] = [p1[0], p1[1], max(0.09, p1[2])]
        data.qvel[dadr:dadr + 3] = [2.15 * (dx / hn), 2.15 * (dy / hn), 0.12]
    else:
        dx, dy, dz = c["dir_xyz"]
        lat = ctx["rng"].uniform(-0.025, 0.025)
        hn = hypot(dx, dy) or 1.0
        ux, uy = dx / hn, dy / hn
        tx, ty = -uy, ux
        z_off = 0.12 if (abs(float(dz)) / hn) > 1.90 else 0.0
        fwd_off = 0.10 if z_off > 0.0 else 0.0
        data.qpos[qadr:qadr + 3] = [p1[0] + ux * fwd_off + tx * lat, p1[1] + uy * fwd_off + ty * lat, p1[2] + z_off]
        data.qvel[dadr:dadr + 3] = [1.20 * dx, 1.20 * dy, 1.20 * dz]
    _record_human_delivery_artifacts(scenario, ctx, c, ctx["all_stock"][idx], t)
    ret_s = max(0.55, hypot(c["dep_xy"][0] - c["pick_xy"][0], c["dep_xy"][1] - c["pick_xy"][1]) / 1.35)
    returns[(c["sup_id"], c["worker"])] = {"t0": t, "t1": t + ret_s, "p0": c["dep_xy"], "p1": c["pick_xy"]}


def _enqueue_route_carry(
    scenario, model, data, ctx: dict, stock_bids: list[int], sup: StaffedSupplySpec,
    idx: int, buf_pose, worker: int, slot_idx: int, t: float, carries: list, rack_poses: dict,
) -> None:
    rkind = getattr(sup, "route_kind", "chute")
    person_id = _match_person_id(ctx, sup, worker)
    n_workers = max(1, sup.station_humans)
    dx, dy, dz = sup.drop_xyz
    if sup.chute_top_xyz is not None:
        p0 = buf_pose or rack_poses.get(idx) or sup.rack_xyz or sup.chute_top_xyz
        cdx, cdy = float(sup.chute_dir_xyz[0]), float(sup.chute_dir_xyz[1])
        hn = hypot(cdx, cdy) or 1.0
        ux, uy, tx, ty = cdx / hn, cdy / hn, -cdy / hn, cdx / hn
        offsets = chute_slot_lateral_offsets(sup.chute_width_m, sup.chute_slots)
        lat_slot = offsets[slot_idx] if 0 <= slot_idx < len(offsets) else 0.0
        p1 = (round(sup.chute_top_xyz[0] + tx * lat_slot, 4), round(sup.chute_top_xyz[1] + ty * lat_slot, 4), sup.chute_top_xyz[2])
        lat_off = (-0.28 if worker == 0 else 0.28) if n_workers >= 2 else 0.0
        base_r = sup.rack_xyz or p0
        carry_s = max(0.65, sqrt((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2 + (p1[2] - p0[2]) ** 2) / 1.35)
        carries.append({
            "idx": idx, "sup_id": sup.supply_id, "worker": worker, "slot_idx": slot_idx, "p0": p0, "p1": p1,
            "pick_xy": (base_r[0] - ux * 0.42 + tx * lat_off, base_r[1] - uy * 0.42 + ty * lat_off),
            "dep_xy": (p1[0] - ux * 0.42, p1[1] - uy * 0.42), "t0": t, "t1": t + carry_s,
            "dir_xyz": sup.chute_dir_xyz, "route_kind": rkind, "sup": sup, "person_id": person_id,
        })
        ctx["supply_next"][sup.supply_id] = t + max(sup.interval_s / n_workers, carry_s * 0.75)
    elif rkind in ("floor_feed", "over_wall", "over_wall_score"):
        p0 = buf_pose or rack_poses.get(idx) or getattr(sup, "release_xyz", None) or (dx, dy, dz)
        p1 = getattr(sup, "release_xyz", None) or (dx - sup.chute_dir_xyz[0] * 0.65, dy - sup.chute_dir_xyz[1] * 0.65, 1.25 if "over_wall" in rkind else 0.11)
        tgt = _resolve_throw_target(scenario, sup) if rkind == "over_wall_score" else None
        hit = bool(tgt is not None and ctx["rng"].random() <= getattr(sup, "throw_success", 0.70))
        aim = tgt.center_xyz if (hit and tgt is not None) else sup.drop_xyz
        l_vel = solve_over_barrier_arc(p1, aim, 2.08)[0] if "over_wall" in rkind else None
        carries.append({
            "idx": idx, "sup_id": sup.supply_id, "worker": worker, "slot_idx": 0, "p0": p0, "p1": p1,
            "pick_xy": (p0[0], p0[1]), "dep_xy": (p1[0], p1[1]), "t0": t, "t1": t + 0.55,
            "dir_xyz": sup.chute_dir_xyz, "route_kind": rkind, "sup": sup, "person_id": person_id,
            "aim_xyz": aim, "launch_vel": l_vel, "throw_target": tgt, "throw_succeeded": hit,
        })
        ctx["supply_next"][sup.supply_id] = t + max(sup.interval_s / n_workers, 0.70)
    else:
        bid = stock_bids[idx]
        ctx["inactive_idx"].discard(idx)
        rack_poses.pop(idx, None)
        gid = model.body_geomadr[bid]
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
        qadr, dadr = model.jnt_qposadr[model.body_jntadr[bid]], model.jnt_dofadr[model.body_jntadr[bid]]
        data.qpos[qadr:qadr + 3] = [dx + ctx["rng"].uniform(-0.10, 0.10), dy + ctx["rng"].uniform(-0.10, 0.10), dz]
        data.qvel[dadr:dadr + 6] = 0.0
        ctx["supply_next"][sup.supply_id] = t + sup.interval_s


def _dispatch_staffed_carries(
    scenario, model, data, ctx: dict, stock_bids: list[int], t: float, phase_ctrl: str,
    carries: list, returns: dict, rack_poses: dict,
) -> None:
    drivers, buffer_pool = ctx.get("drivers", {}), ctx.get("buffer_pool")
    all_held = {b for d in drivers.values() for b in d.held}
    robot_positions = {
        e.id: (float(data.xpos[drivers[e.id].root][0]), float(data.xpos[drivers[e.id].root][1]))
        for e in getattr(scenario, "robots", ()) if e.id in drivers
    }
    robot_held_counts = {e.id: len(drivers[e.id].held) for e in getattr(scenario, "robots", ()) if e.id in drivers}
    robot_decs = ctx.get("ai_decs", {})
    active_als = {e.alliance.upper() for e in getattr(scenario, "robots", ())}
    for sup in scenario.staffed_supplies:
        if active_als and sup.alliance.upper() not in active_als:
            continue
        if sup.blocked_in_auto and phase_ctrl == "AUTONOMOUS":
            continue
        q = ctx["supply_queues"].get(sup.supply_id)
        avail = buffer_pool.available_for_supply(sup, ctx["supply_queues"]) if buffer_pool is not None else len(q or ())
        if avail <= 0 or t + 1e-9 < ctx["supply_next"][sup.supply_id]:
            continue
        n_workers = max(1, sup.station_humans)
        sup_carries = [c for c in carries if c["sup_id"] == sup.supply_id]
        busy_workers = {c["worker"] for c in sup_carries}
        if len(busy_workers) >= n_workers:
            continue
        dx, dy, _ = sup.drop_xyz
        uncollected_xys = [
            (float(data.xpos[stock_bids[idx]][0]), float(data.xpos[stock_bids[idx]][1]))
            for idx, seed in enumerate(ctx["all_stock"])
            if idx not in ctx["inactive_idx"] and stock_bids[idx] not in all_held and seed.kind == sup.kind
        ]
        slot_idx = 0
        if sup.chute_top_xyz is not None:
            active_slots = {int(c.get("slot_idx", 0)) for c in sup_carries}
            in_flight_counts: dict[int, int] = {}
            for c in sup_carries:
                si = int(c.get("slot_idx", 0))
                in_flight_counts[si] = in_flight_counts.get(si, 0) + 1
            matched_slot = find_waiting_slot_request(
                sup, scenario, robot_positions, robot_held_counts, robot_decs,
                active_slots, uncollected_xys, in_flight_counts,
            )
            if matched_slot is None:
                continue
            slot_idx = matched_slot
        elif sum(1 for px, py in uncollected_xys if hypot(px - dx, py - dy) <= 1.05) + len(busy_workers) >= sup.max_uncollected:
            continue
        worker = next((w for w in range(n_workers) if w not in busy_workers and t >= returns.get((sup.supply_id, w), {}).get("t1", -1.0)), None)
        if worker is None:
            worker = next((w for w in range(n_workers) if w not in busy_workers), 0)
        if buffer_pool is not None:
            popped = buffer_pool.pop_for_supply(sup, ctx["supply_queues"])
            if popped is None:
                continue
            idx, buf_pose = popped
        else:
            idx, buf_pose = (q.pop() if sup.rack_xyz is not None else q.pop(0)), None
        _enqueue_route_carry(scenario, model, data, ctx, stock_bids, sup, idx, buf_pose, worker, slot_idx, t, carries, rack_poses)


def step_3d_human_transport(
    scenario, model, data, ctx: dict, stock_bids: list[int], t: float, enabled: bool, phase_ctrl: str,
) -> None:
    """Advance real-time human carries from off-field racks/trays into sloped chutes and walks between stations."""
    rack_poses = ctx.setdefault("rack_poses", {})
    _step_tray_clears(ctx, t)
    if not enabled or phase_ctrl == "NO_CONTROL":
        return
    walks = ctx.setdefault("human_walks", [])
    if walks:
        rem_w = []
        for w in walks:
            idx = w["idx"]
            u = (t - w["t0"]) / max(1e-6, w["t1"] - w["t0"])
            if u >= 1.0:
                rack_poses[idx] = w["p1"]
                q = ctx.get("supply_queues", {}).get(w["sup_id"])
                if q is not None:
                    q.append(idx)
            else:
                p0, p1 = w["p0"], w["p1"]
                rack_poses[idx] = (p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u, max(0.85, p0[2] + (p1[2] - p0[2]) * u))
                rem_w.append(w)
        walks[:] = rem_w

    carries = ctx.setdefault("human_carries", [])
    returns = ctx.setdefault("worker_returns", {})
    if carries:
        rem_c = []
        for c in carries:
            idx = c["idx"]
            u = (t - c["t0"]) / max(1e-6, c["t1"] - c["t0"])
            if u >= 1.0:
                _release_carried_piece(scenario, model, data, ctx, stock_bids, c, t, returns)
            else:
                p0, p1 = c["p0"], c["p1"]
                base_z = 0.18 if c.get("route_kind") == "floor_feed" else max(0.85, p0[2])
                z_arc = base_z + (p1[2] - base_z) * u + 0.12 * 4.0 * u * (1.0 - u)
                rack_poses[idx] = (p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u, z_arc)
                rem_c.append(c)
        carries[:] = rem_c

    if enabled and scenario.staffed_supplies:
        _dispatch_staffed_carries(scenario, model, data, ctx, stock_bids, t, phase_ctrl, carries, returns, rack_poses)


def compute_human_frame_poses(
    mannequins: Sequence[dict], scenario, ctx: dict, t: float, phase_ctrl: str,
) -> dict[str, list[float]]:
    """Compute per-frame ``[x, y, z, yawRad, carrying]`` poses for active ``human_player`` mannequins."""
    poses: dict[str, list[float]] = {}
    if not mannequins:
        return poses
    sups_by_al: dict[str, list[StaffedSupplySpec]] = {}
    for sup in getattr(scenario, "staffed_supplies", ()) or ():
        sups_by_al.setdefault(sup.alliance.upper(), []).append(sup)
    carries = ctx.get("human_carries", ())
    returns = ctx.get("worker_returns", {})
    clears = ctx.get("tray_clears", ())
    btn_press = getattr(ctx.get("fms_tracker"), "last_button_press", {})

    worker_counts: dict[str, int] = {}
    for m in mannequins:
        if m.get("role") != "human_player":
            continue
        mid = str(m["id"])
        al = str(m.get("alliance", "")).upper()
        m_pos = m.get("pos", ())
        hx, hy = float(m_pos[0]), float(m_pos[1])
        hz = float(m_pos[2]) if len(m_pos) >= 3 else 0.0
        hyaw = float(m.get("yawRad", 0.0))
        # Match to nearest staffed supply of this alliance within 3.5 m (chute worker)
        matched_sup = None
        best_d = 3.5
        for sup in sups_by_al.get(al, ()):
            ref = sup.chute_top_xyz or sup.rack_xyz or sup.drop_xyz
            d = hypot(ref[0] - hx, ref[1] - hy)
            if d < best_d:
                best_d, matched_sup = d, sup
        if matched_sup is not None:
            w_idx = worker_counts.get(matched_sup.supply_id, 0)
            worker_counts[matched_sup.supply_id] = w_idx + 1
            dx_in, dy_in = float(matched_sup.drop_xyz[0]) - hx, float(matched_sup.drop_xyz[1]) - hy
            d_in = hypot(dx_in, dy_in)
            in_x, in_y = (dx_in / d_in, dy_in / d_in) if d_in > 1e-4 else (cos(hyaw), sin(hyaw))
            cdx, cdy = float(matched_sup.chute_dir_xyz[0]), float(matched_sup.chute_dir_xyz[1])
            hn = hypot(cdx, cdy)
            ux, uy = ((cdx / hn, cdy / hn) if (cdx * in_x + cdy * in_y) >= 0.0 else (-cdx / hn, -cdy / hn)) if hn > 1e-4 else (in_x, in_y)
            chute_yaw = atan2(uy, ux)
            active_c = next((c for c in carries if c["sup_id"] == matched_sup.supply_id and c["worker"] == w_idx), None)
            if active_c is not None:
                u = max(0.0, min(1.0, (t - active_c["t0"]) / max(1e-6, active_c["t1"] - active_c["t0"])))
                p0, p1 = active_c["pick_xy"], active_c["dep_xy"]
                x, y, rkind = p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u, active_c.get("route_kind", "chute")
                z_anim = hz - 0.18 if rkind == "floor_feed" else (hz + 0.08 * sin(u * 3.14159) if "over_wall" in rkind else hz)
                dp_x, dp_y = p1[0] - p0[0], p1[1] - p0[1]
                yaw = chute_yaw if (u >= 0.72 or "over_wall" in rkind or hypot(dp_x, dp_y) < 0.25 or (dp_x * in_x + dp_y * in_y) <= 0.0) else atan2(dp_y, dp_x)
                poses[mid] = [round(x, 3), round(y, 3), round(z_anim, 3), round(yaw, 3), 1]
                continue
            ret = returns.get((matched_sup.supply_id, w_idx))
            if ret is not None and ret["t0"] <= t <= ret["t1"]:
                u, p0, p1 = (t - ret["t0"]) / max(1e-6, ret["t1"] - ret["t0"]), ret["p0"], ret["p1"]
                poses[mid] = [round(p0[0] + (p1[0] - p0[0]) * u, 3), round(p0[1] + (p1[1] - p0[1]) * u, 3), round(hz, 3), round(chute_yaw, 3), 0]
                continue
            rx, ry = (matched_sup.rack_xyz[0], matched_sup.rack_xyz[1]) if matched_sup.rack_xyz else (hx, hy)
            tx, ty = -uy, ux
            lat = (-0.28 if w_idx == 0 else 0.28) if matched_sup.station_humans >= 2 else 0.0
            wx, wy = rx - ux * 0.42 + tx * lat, ry - uy * 0.42 + ty * lat
            if matched_sup.blocked_in_auto and phase_ctrl == "AUTONOMOUS":
                # Stand legally behind native off-field starting line during AUTO.
                hold_x = float(getattr(matched_sup, "auto_hold_x_m", 0.0) or m.get("autoHoldX", 0.0) or 0.0)
                if hold_x > 0.0:
                    sgn = 1.0 if wx >= 0.0 else -1.0
                    if abs(wx) < hold_x:
                        wx = sgn * hold_x
            poses[mid] = [round(wx, 3), round(wy, 3), round(hz, 3), round(chute_yaw, 3), 0]
            continue

        # Secondary off-field station Human Player (e.g. low-tray clear + button press)
        cl = next((c for c in clears if c.get("man_id") == mid), None)
        if cl is not None:
            if t < cl["t_grab"]:
                u = max(0.0, min(1.0, (t - cl["t0"]) / max(1e-6, cl["t_grab"] - cl["t0"])))
                p0, p1 = (hx, hy), cl["pick_xy"]
                x, y = p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u
                poses[mid] = [round(x, 3), round(y, 3), round(hz, 3), round(atan2(p1[1] - p0[1], p1[0] - p0[0]), 3), 0]
            elif t < cl["t_drop"]:
                u = (t - cl["t_grab"]) / max(1e-6, cl["t_drop"] - cl["t_grab"])
                p0, p1 = cl["pick_xy"], cl["dep_xy"]
                x, y = p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u
                poses[mid] = [round(x, 3), round(y, 3), round(hz, 3), round(atan2(p1[1] - p0[1], p1[0] - p0[0]), 3), 1]
            else:
                u = max(0.0, min(1.0, (t - cl["t_drop"]) / max(1e-6, cl["t_done"] - cl["t_drop"])))
                p0, p1 = cl["dep_xy"], (hx, hy)
                x, y = p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u
                poses[mid] = [round(x, 3), round(y, 3), round(hz, 3), round(hyaw, 3), 0]
            continue
        bp = btn_press.get(al)
        if bp is not None and 0.0 <= t - bp[0] <= 1.2:
            # Step forward toward the station button while pressing store controls.
            bx, by = hx + cos(hyaw) * 0.35, hy + sin(hyaw) * 0.35
            u = 1.0 - abs((t - bp[0]) / 0.6 - 1.0)
            poses[mid] = [round(hx + (bx - hx) * u, 3), round(hy + (by - hy) * u, 3), round(hz, 3), round(hyaw, 3), 1]
        else:
            poses[mid] = [round(hx, 3), round(hy, 3), round(hz, 3), round(hyaw, 3), 0]
    return poses
