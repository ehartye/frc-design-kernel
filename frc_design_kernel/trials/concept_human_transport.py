"""Real-time off-field staged rack placement and human carry/walk transport for MuJoCo concept matches."""

from __future__ import annotations

from collections.abc import Sequence
from math import hypot, sqrt

from game_model.field import Piece, Thing
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route
from game_model.scoring import unwrap
from game_model.vocab import Belonging, ThingKind

from .concept_metrics import StaffedSupplySpec


def _pt_in_poly(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y, inside, n = xy[0], xy[1], False, len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def _place_is_on_field(place, field, boundary: Sequence[tuple[float, float]]) -> bool:
    if getattr(place, "kind", None) is ThingKind.FIELD:
        return True
    if field is None or len(boundary) < 3:
        return False
    pid = getattr(place, "id", "")
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.SHAPE or it.of != pid:
            continue
        for pc in getattr(it, "pieces", ()):
            if len(pc.plan) < 3:
                continue
            xs = [float(p[0]) for p in pc.plan]
            ys = [float(p[1]) for p in pc.plan]
            if _pt_in_poly((0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))), boundary):
                return True
    return False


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


def step_3d_human_transport(
    scenario, model, data, ctx: dict, stock_bids: list[int], t: float, enabled: bool, phase_ctrl: str,
) -> None:
    """Advance real-time human carries from off-field racks/trays into sloped chutes and walks between stations."""
    rack_poses = ctx.setdefault("rack_poses", {})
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
                rack_poses[idx] = (
                    p0[0] + (p1[0] - p0[0]) * u,
                    p0[1] + (p1[1] - p0[1]) * u,
                    max(0.85, p0[2] + (p1[2] - p0[2]) * u),
                )
                rem_w.append(w)
        walks[:] = rem_w

    carries = ctx.setdefault("human_carries", [])
    if carries:
        rem_c = []
        for c in carries:
            idx, bid = c["idx"], stock_bids[c["idx"]]
            u = (t - c["t0"]) / max(1e-6, c["t1"] - c["t0"])
            if u >= 1.0:
                ctx["inactive_idx"].discard(idx)
                rack_poses.pop(idx, None)
                gid = model.body_geomadr[bid]
                model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
                jnt = model.body_jntadr[bid]
                qadr, dadr = model.jnt_qposadr[jnt], model.jnt_dofadr[jnt]
                p1 = c["p1"]
                dx, dy, dz = c["dir_xyz"]
                lat = ctx["rng"].uniform(-0.14, 0.14)
                hn = hypot(dx, dy) or 1.0
                tx, ty = -dy / hn, dx / hn
                data.qpos[qadr:qadr + 3] = [p1[0] + tx * lat, p1[1] + ty * lat, p1[2]]
                data.qpos[qadr + 3:qadr + 7] = [1.0, 0.0, 0.0, 0.0]
                data.qvel[dadr:dadr + 3] = [1.15 * dx, 1.15 * dy, 1.15 * dz]
                data.qvel[dadr + 3:dadr + 6] = 0.0
            else:
                p0, p1 = c["p0"], c["p1"]
                z_arc = p0[2] + (p1[2] - p0[2]) * u + 0.16 * 4.0 * u * (1.0 - u)
                rack_poses[idx] = (
                    p0[0] + (p1[0] - p0[0]) * u,
                    p0[1] + (p1[1] - p0[1]) * u,
                    z_arc,
                )
                rem_c.append(c)
        carries[:] = rem_c

    if not enabled or not scenario.staffed_supplies:
        return
    all_held = {b for d in ctx["drivers"].values() for b in d.held}
    for sup in scenario.staffed_supplies:
        if sup.blocked_in_auto and phase_ctrl == "AUTONOMOUS":
            continue
        q = ctx["supply_queues"].get(sup.supply_id)
        if not q or t + 1e-9 < ctx["supply_next"][sup.supply_id]:
            continue
        active_here = sum(1 for c in carries if c["sup_id"] == sup.supply_id)
        if active_here >= max(1, sup.station_humans):
            continue
        dx, dy, dz = sup.drop_xyz
        waiting = sum(
            1 for idx, seed in enumerate(ctx["all_stock"])
            if idx not in ctx["inactive_idx"] and stock_bids[idx] not in all_held
            and seed.kind == sup.kind and hypot(float(data.xpos[stock_bids[idx]][0]) - dx, float(data.xpos[stock_bids[idx]][1]) - dy) <= 1.05
        )
        if waiting + active_here >= sup.max_uncollected:
            continue
        idx = q.pop() if sup.rack_xyz is not None else q.pop(0)
        bid = stock_bids[idx]
        if sup.chute_top_xyz is not None:
            p0 = rack_poses.get(idx) or sup.rack_xyz or sup.chute_top_xyz
            p1 = sup.chute_top_xyz
            dist = sqrt((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2 + (p1[2] - p0[2]) ** 2)
            carry_s = max(0.55, dist / 1.35)
            carries.append({
                "idx": idx, "sup_id": sup.supply_id, "p0": p0, "p1": p1,
                "t0": t, "t1": t + carry_s, "dir_xyz": sup.chute_dir_xyz,
            })
            ctx["supply_next"][sup.supply_id] = t + max(sup.interval_s / max(1, sup.station_humans), carry_s + 0.55 / max(1, sup.station_humans))
        else:
            ctx["inactive_idx"].discard(idx)
            rack_poses.pop(idx, None)
            gid = model.body_geomadr[bid]
            model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
            qadr = model.jnt_qposadr[model.body_jntadr[bid]]
            dadr = model.jnt_dofadr[model.body_jntadr[bid]]
            data.qpos[qadr:qadr + 3] = [dx + ctx["rng"].uniform(-0.10, 0.10), dy + ctx["rng"].uniform(-0.10, 0.10), dz]
            data.qvel[dadr:dadr + 6] = 0.0
            ctx["supply_next"][sup.supply_id] = t + sup.interval_s
