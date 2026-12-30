"""Shared MuJoCo substep contact snapshot extraction and anti-beaching piece expulsion."""

from __future__ import annotations

from math import hypot

from .concept_spec import face_normal

WHEEL_RADIUS = 0.05


def extract_mujoco_contacts(data, *, with_normal_z: bool = True) -> tuple[list[int], list[int], list[float] | None] | None:
    """Read MuJoCo active contacts once per substep via bulk NumPy slices."""
    ncon = int(data.ncon)
    if ncon <= 0:
        return None
    contact = data.contact
    geom = getattr(contact, "geom", None)
    if geom is not None and hasattr(geom, "shape"):
        sub = geom[:ncon]
        g1 = sub[:, 0].tolist()
        g2 = sub[:, 1].tolist()
        fz = contact.frame[:ncon, 2].tolist() if with_normal_z else None
        return g1, g2, fz
    g1_l: list[int] = []
    g2_l: list[int] = []
    fz_l: list[float] | None = [] if with_normal_z else None
    for c_idx in range(ncon):
        con = contact[c_idx]
        g1_l.append(int(con.geom1))
        g2_l.append(int(con.geom2))
        if fz_l is not None:
            fz_l.append(float(con.frame[2]))
    return g1_l, g2_l, fz_l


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


def _in_active_intake_mouth(drv, data, lx: float, ly: float, p_rad: float) -> bool:
    for inp, act_id, _ in drv.intake_ports:
        if not (getattr(drv, "intake_active", False) or float(data.ctrl[act_id]) > 0.01):
            continue
        nx, ny = face_normal(inp.face)
        mdx, mdy = lx - nx * (0.5 * drv.spec.frame_x_m + inp.extension_m), ly - ny * (0.5 * drv.spec.frame_y_m + inp.extension_m)
        if abs(-ny * mdx + nx * mdy) <= 0.5 * inp.width_m + p_rad + 0.08 and abs(nx * mdx + ny * mdy) <= 0.30 + p_rad:
            return True
    return False


def expel_beaching_pieces(model, data, ctx: dict, stock_bids: list[int], contacts=None) -> None:
    """Prevent loose floor pieces from wedging under robot bumpers/chassis and high-centering wheels."""
    if not stock_bids or int(data.ncon) <= 0:
        return
    if contacts is None:
        contacts = extract_mujoco_contacts(data, with_normal_z=True)
    if contacts is None:
        return
    g1_list, g2_list, fz_list = contacts
    if fz_list is None:
        contacts = extract_mujoco_contacts(data, with_normal_z=True)
        if contacts is None:
            return
        g1_list, g2_list, fz_list = contacts
    piece_g2b, bot_g2drv = _piece_and_bot_geom_maps(model, ctx, stock_bids)
    handled: set[int] = set()
    for g1, g2, fz in zip(g1_list, g2_list, fz_list):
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
        p_rad = float(model.geom_size[int(model.body_geomadr[p_bid])][0])
        wedging = abs(fz) > 0.22 and float(pos[2]) < float(origin[2]) + 0.095
        if not (inside or (wedging and not _in_active_intake_mouth(drv, data, lx, ly, p_rad))):
            continue
        handled.add(p_bid)
        dist = hypot(dx, dy)
        ux, uy = (dx / dist, dy / dist) if dist > 1e-4 else (float(rot[0, 0]), float(rot[1, 0]))
        jadr = int(model.body_jntadr[p_bid])
        qadr, dadr = int(model.jnt_qposadr[jadr]), int(model.jnt_dofadr[jadr])
        if inside:
            data.qpos[qadr] = float(origin[0]) + ux * (max(hx, hy) + p_rad + 0.02)
            data.qpos[qadr + 1] = float(origin[1]) + uy * (max(hx, hy) + p_rad + 0.02)
        v_rad = float(data.qvel[dadr]) * ux + float(data.qvel[dadr + 1]) * uy
        if v_rad < 0.75:
            data.qvel[dadr] += (0.75 - v_rad) * ux
            data.qvel[dadr + 1] += (0.75 - v_rad) * uy
        if float(data.qvel[dadr + 2]) > 0.0:
            data.qvel[dadr + 2] *= 0.2
        if float(origin[2]) > WHEEL_RADIUS + 0.004 and float(data.qvel[drv.root_dof + 2]) > 0.0:
            data.qvel[drv.root_dof + 2] *= 0.25
