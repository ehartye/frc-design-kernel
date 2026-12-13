"""Season-neutral 3D windowed perimeter walls, sloped goal aprons, and bounded hollow station interiors.

Keeps missed game pieces inside the arena and sliding smoothly off sloped goal aprons back onto the
carpet, while enclosing scored pieces inside the scoring structure's actual 2D footprint down through
a bottom exit slot onto the off-field floor.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import atan2, cos, degrees, hypot, sin
from xml.etree.ElementTree import Element, SubElement

from game_model.geometry_types import GeometryKind


def _vec(values: Sequence[float]) -> str:
    return " ".join(f"{float(v):.6g}" for v in values)


def _slope_xyaxes(ux: float, uy: float, tx: float, ty: float, pitch_rad: float) -> str:
    """Return MuJoCo ``xyaxes`` with local +X pitched downward by ``pitch_rad`` along ``(ux, uy)``."""
    cp, sp = cos(pitch_rad), sin(pitch_rad)
    return _vec((ux * cp, uy * cp, -sp, tx, ty, 0.0))


def _collect_perimeter_apertures(field, scenario) -> list[tuple[float, float, float, float, float]]:
    """Collect 3D aperture windows ``(cx, cy, half_span, z_lo, z_hi)`` for openings and staffed chutes."""
    apertures: list[tuple[float, float, float, float, float]] = []
    for it in getattr(field, "items", ()) if field is not None else ():
        if it.kind != GeometryKind.OPENING or not getattr(it, "outline", ()):
            continue
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in it.outline]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        z_lo = min(p[2] for p in pts) - 0.06
        z_hi = max(p[2] for p in pts) + 0.06
        half_span = max(hypot(p[0] - cx, p[1] - cy) for p in pts) + 0.08
        apertures.append((cx, cy, half_span, max(0.0, z_lo), z_hi))
    for sup in getattr(scenario, "staffed_supplies", ()) or ():
        top = sup.chute_top_xyz
        if top is None:
            continue
        cx = 0.5 * (float(top[0]) + float(sup.drop_xyz[0]))
        cy = 0.5 * (float(top[1]) + float(sup.drop_xyz[1]))
        half_w = max(0.46, 0.5 * float(getattr(sup, "chute_width_m", 0.84) or 0.84) + 0.12)
        dx, dy, dz = sup.chute_dir_xyz
        hn = hypot(float(dx), float(dy)) or 1.0
        horiz_dist = max(0.32, min(1.05, hypot(float(sup.drop_xyz[0]) - float(top[0]), float(sup.drop_xyz[1]) - float(top[1])) * 0.72))
        z_drop = max(0.35, min(float(top[2]) - 0.22, float(top[2]) + (float(dz) / hn) * horiz_dist))
        z_lo = max(0.16, z_drop - 0.17) if (abs(float(dz)) / hn) > 1.90 else max(0.28, float(top[2]) - 0.72)
        apertures.append((cx, cy, half_w, z_lo, float(top[2]) + 0.35))
    return apertures


def _emit_piece_wall_strip(
    world: Element, name: str, ax: float, ay: float, dx: float, dy: float, nx: float, ny: float,
    ang: float, s0: float, s1: float, z0: float, z1: float,
) -> None:
    if s1 - s0 < 0.04 or z1 - z0 < 0.04:
        return
    sm = 0.5 * (s0 + s1)
    mx, my = ax + dx * sm + nx * 0.03, ay + dy * sm + ny * 0.03
    SubElement(
        world, "geom", name=name, type="box",
        pos=_vec((mx, my, 0.5 * (z0 + z1))), euler=f"0 0 {ang:.4f}",
        size=_vec((0.5 * (s1 - s0), 0.03, 0.5 * (z1 - z0))),
        friction="0.25 0.004 0.002", contype="1", conaffinity="1",
    )


def _merge_z_intervals(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda ab: ab[0])
    merged = [ordered[0]]
    for z0, z1 in ordered[1:]:
        p0, p1 = merged[-1]
        if z0 <= p1 + 1e-4:
            merged[-1] = (p0, max(p1, z1))
        else:
            merged.append((z0, z1))
    return merged


def append_windowed_perimeter_walls(world: Element, boundary: Sequence[tuple[float, float]], field, scenario) -> None:
    """Emit continuous robot perimeter barriers and aperture-windowed piece walls along ``field.boundary``."""
    apertures = _collect_perimeter_apertures(field, scenario)
    n = len(boundary)
    for i in range(n):
        ax, ay = boundary[i]
        bx, by = boundary[(i + 1) % n]
        seg = hypot(bx - ax, by - ay)
        if seg < 0.05:
            continue
        dx, dy = (bx - ax) / seg, (by - ay) / seg
        nx, ny = dy, -dx
        ang = degrees(atan2(by - ay, bx - ax))
        mx, my = 0.5 * (ax + bx) + nx * 0.03, 0.5 * (ay + by) + ny * 0.03
        SubElement(
            world, "geom", name=f"perim_{i}_rob", type="box",
            pos=_vec((mx, my, 0.60)), euler=f"0 0 {ang:.4f}",
            size=_vec((0.5 * seg, 0.03, 0.60)), contype="6", conaffinity="6",
        )
        wall_top = 2.05 if seg <= 9.5 else 1.05
        cuts: list[tuple[float, float, float, float]] = []
        for cx, cy, half_s, z_lo, z_hi in apertures:
            perp = abs((cx - ax) * nx + (cy - ay) * ny)
            if perp > 0.55:
                continue
            proj = (cx - ax) * dx + (cy - ay) * dy
            s0, s1 = max(0.0, proj - half_s), min(seg, proj + half_s)
            if s1 - s0 >= 0.06 and z_lo < wall_top:
                cuts.append((s0, s1, z_lo, min(wall_top, z_hi)))
        if not cuts:
            _emit_piece_wall_strip(world, f"perim_{i}_pc", ax, ay, dx, dy, nx, ny, ang, 0.0, seg, 0.0, wall_top)
            continue
        breaks = sorted({0.0, seg} | {c[0] for c in cuts} | {c[1] for c in cuts})
        for s_idx, (sa, sb) in enumerate(zip(breaks, breaks[1:])):
            if sb - sa < 0.04:
                continue
            z_holes = _merge_z_intervals([(z0, z1) for c0, c1, z0, z1 in cuts if c0 <= sa + 1e-6 and c1 >= sb - 1e-6])
            z_cur = 0.0
            for h_idx, (h0, h1) in enumerate(z_holes):
                if h0 > z_cur + 0.04:
                    _emit_piece_wall_strip(world, f"perim_{i}_s{s_idx}_w{h_idx}", ax, ay, dx, dy, nx, ny, ang, sa, sb, z_cur, h0)
                z_cur = max(z_cur, h1)
            if z_cur < wall_top - 0.04:
                _emit_piece_wall_strip(world, f"perim_{i}_s{s_idx}_top", ax, ay, dx, dy, nx, ny, ang, sa, sb, z_cur, wall_top)


def _pt_in_poly_2d(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y, inside, n = float(xy[0]), float(xy[1]), False, len(poly)
    for i in range(n):
        x0, y0 = float(poly[i][0]), float(poly[i][1])
        x1, y1 = float(poly[(i + 1) % n][0]), float(poly[(i + 1) % n][1])
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def _emit_offfield_enclosure_walls(
    world: Element, tag: str, plan: Sequence[tuple[float, float]], z_top: float, openings: Sequence[tuple[float, float, float, float, float]],
) -> None:
    xs, ys = [float(p[0]) for p in plan], [float(p[1]) for p in plan]
    SubElement(
        world, "geom", name=f"enc_{tag}_floor", type="box",
        pos=_vec((0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), -0.02)),
        size=_vec((0.5 * (max(xs) - min(xs)) + 0.08, 0.5 * (max(ys) - min(ys)) + 0.08, 0.02)),
        friction="0.45 0.005 0.002", contype="1", conaffinity="1",
    )
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    h_wall = max(0.20, z_top)
    n = len(plan)
    for e_i in range(n):
        ax, ay = float(plan[e_i][0]), float(plan[e_i][1])
        bx, by = float(plan[(e_i + 1) % n][0]), float(plan[(e_i + 1) % n][1])
        seg = hypot(bx - ax, by - ay)
        if seg < 0.06:
            continue
        dx, dy = (bx - ax) / seg, (by - ay) / seg
        nx, ny = dy, -dx
        if (0.5 * (ax + bx) - cx) * nx + (0.5 * (ay + by) - cy) * ny < 0.0:
            nx, ny = -nx, -ny
        ang = degrees(atan2(dy, dx))
        cuts: list[tuple[float, float]] = []
        for ox, oy, half_s, oz0, _ in openings:
            if oz0 > 0.45:
                continue
            if abs((ox - ax) * nx + (oy - ay) * ny) > 0.25:
                continue
            proj = (ox - ax) * dx + (oy - ay) * dy
            s0, s1 = max(0.0, proj - half_s), min(seg, proj + half_s)
            if s1 - s0 >= 0.06:
                cuts.append((s0, s1))
        if not cuts:
            _emit_piece_wall_strip(world, f"enc_{tag}_w{e_i}", ax, ay, dx, dy, nx, ny, ang, 0.0, seg, 0.0, h_wall)
            continue
        cuts.sort()
        cur = 0.0
        for c_i, (s0, s1) in enumerate(cuts):
            if s0 > cur + 0.04:
                _emit_piece_wall_strip(world, f"enc_{tag}_w{e_i}_{c_i}", ax, ay, dx, dy, nx, ny, ang, cur, s0, 0.0, h_wall)
            cur = max(cur, s1)
        if cur < seg - 0.04:
            _emit_piece_wall_strip(world, f"enc_{tag}_w{e_i}_r", ax, ay, dx, dy, nx, ny, ang, cur, seg, 0.0, h_wall)


def append_offfield_containment_mjcf(world: Element, field, scenario, boundary: Sequence[tuple[float, float]]) -> set[tuple[int, int]]:
    """Build hollow off-field storage containment walls and mark coarse windowed perimeter shapes robot-only."""
    robot_only: set[tuple[int, int]] = set()
    if field is None:
        return robot_only
    openings: list[tuple[float, float, float, float, float]] = []
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.OPENING or not getattr(it, "outline", ()):
            continue
        thr = getattr(it, "through", (0.0, 0.0, 0.0))
        if len(thr) < 3 or abs(float(thr[2])) > 0.5:
            continue
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in it.outline]
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        z0, z1 = min(p[2] for p in pts), max(p[2] for p in pts)
        half_s = max(hypot(p[0] - cx, p[1] - cy) for p in pts) + 0.06
        if z1 <= 2.15:
            openings.append((cx, cy, half_s, z0, z1))
    if not openings:
        return robot_only

    target_keys: set[str] = set()
    for sup in getattr(scenario, "staffed_supplies", ()) or ():
        bk = getattr(sup, "buffer_key", "")
        if bk:
            target_keys.add(bk)
    for al in ("BLUE", "RED"):
        getter = getattr(scenario, "alliance_banking_targets", None)
        if callable(getter):
            for bt in getter(al):
                if bt.key:
                    target_keys.add(bt.key)

    for idx, item in enumerate(getattr(field, "items", ())):
        if item.kind != GeometryKind.SHAPE or not item.of.startswith("thing."):
            continue
        low = item.of.lower()
        if item.of.endswith("carpet") or "tape" in low or "mark" in low:
            continue
        side = item.alliance.name.lower() if hasattr(item.alliance, "name") else "none"
        key = f"{item.of} {side} {item.copy}"
        for p_idx, piece in enumerate(item.pieces):
            if len(piece.plan) < 3:
                continue
            z0, z1 = float(piece.band[0]), float(piece.band[1])
            pts = [(float(p[0]), float(p[1])) for p in piece.plan]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            sx, sy = max(xs) - min(xs), max(ys) - min(ys)
            px, py = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
            off_field = bool(boundary) and not _pt_in_poly_2d((px, py), boundary)
            if off_field and z0 <= 0.15 and 0.05 < z1 <= 0.55 and min(sx, sy) > 0.25:
                near_low = any(
                    oz0 <= 0.45 and min(xs) - 0.35 <= ox <= max(xs) + 0.35 and min(ys) - 0.35 <= oy <= max(ys) + 0.35
                    for ox, oy, _, oz0, _ in openings
                )
                if key in target_keys or near_low:
                    robot_only.add((idx, p_idx))
                    _emit_offfield_enclosure_walls(world, f"{idx}_{p_idx}", pts, z1, openings)
                    continue
            if boundary and max(sx, sy) > 0.25 and (z1 - z0) > 0.45:
                if any(
                    z1 >= oz0 and z0 <= oz1
                    and min(xs) - 0.15 <= ox <= max(xs) + 0.15 and min(ys) - 0.15 <= oy <= max(ys) + 0.15
                    for ox, oy, _, oz0, oz1 in openings
                ):
                    robot_only.add((idx, p_idx))
    return robot_only


def detect_and_append_sloped_aprons(
    asset: Element, world: Element, field, boundary: Sequence[tuple[float, float]],
) -> set[tuple[int, int]]:
    """Detect field-side goal-base aprons under elevated openings and emit sloped convex piece deflectors."""
    apron_robot_only: set[tuple[int, int]] = set()
    if field is None:
        return apron_robot_only
    elev_ops: list[tuple[float, float, float, float, float, float, float]] = []
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.OPENING or not getattr(it, "outline", ()):
            continue
        thr = getattr(it, "through", (0.0, 0.0, 0.0))
        if len(thr) < 3 or abs(float(thr[2])) > 0.6:
            continue
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in it.outline]
        z_lo = min(p[2] for p in pts)
        if z_lo < 1.25:
            continue
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        hn = hypot(float(thr[0]), float(thr[1])) or 1.0
        ux, uy = float(thr[0]) / hn, float(thr[1]) / hn
        tx, ty = -uy, ux
        half_w = max(0.30, 0.5 * (max((p[0] - cx) * tx + (p[1] - cy) * ty for p in pts) - min((p[0] - cx) * tx + (p[1] - cy) * ty for p in pts)))
        op_s_back = max((p[0] - cx) * ux + (p[1] - cy) * uy for p in pts)
        elev_ops.append((cx, cy, ux, uy, half_w, z_lo, op_s_back))
    if not elev_ops:
        return apron_robot_only

    for idx, item in enumerate(getattr(field, "items", ())):
        if item.kind != GeometryKind.SHAPE or not item.of.startswith("thing."):
            continue
        for p_idx, piece in enumerate(item.pieces):
            z0, z1 = float(piece.band[0]), float(piece.band[1])
            if not (0.08 <= z0 <= 0.35 and 0.45 <= z1 <= 1.35) or len(piece.plan) < 3:
                continue
            pts = [(float(p[0]), float(p[1])) for p in piece.plan]
            pcx, pcy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            for ocx, ocy, ux, uy, half_w, op_z_lo, op_s_back in elev_ops:
                if z1 > op_z_lo - 0.25:
                    continue
                tx, ty = -uy, ux
                rel_s = (pcx - ocx) * ux + (pcy - ocy) * uy
                rel_t = abs((pcx - ocx) * tx + (pcy - ocy) * ty)
                if not (-1.35 <= rel_s <= -0.05 and rel_t <= half_w + 0.50):
                    continue
                s_vals = [(vx - ocx) * ux + (vy - ocy) * uy for vx, vy in pts]
                s_min, s_max = min(s_vals), max(s_vals)
                if s_max - s_min < 0.40 or abs(s_max - op_s_back) > 0.35:
                    continue
                apron_robot_only.add((idx, p_idx))
                z_front = min(z0 + 0.06, 0.22)
                verts: list[str] = []
                for vx, vy in pts:
                    sv = (vx - ocx) * ux + (vy - ocy) * uy
                    tv = abs((vx - ocx) * tx + (vy - ocy) * ty)
                    z_top = z1 if (sv >= s_max - 0.14 and tv <= half_w + 0.15) else z_front
                    verts.append(f"{vx:.5f} {vy:.5f} {z0:.5f}")
                    verts.append(f"{vx:.5f} {vy:.5f} {z_top:.5f}")
                m_name = f"apron_{idx}_{p_idx}"
                SubElement(asset, "mesh", name=m_name, vertex=" ".join(verts))
                SubElement(
                    world, "geom", name=f"field_apron_{idx}_{p_idx}", type="mesh", mesh=m_name,
                    friction="0.10 0.002 0.001", contype="1", conaffinity="1",
                )
                break
    return apron_robot_only


def _append_high_station_shaft(
    world: Element,
    tag: str,
    cx: float,
    cy: float,
    ux: float,
    uy: float,
    tx: float,
    ty: float,
    flat_axes: str,
    half_w: float,
    fwd_min: float,
    fwd_max: float,
    s_back: float,
    z_lo: float,
    z_hi: float,
    side_z_top: float,
) -> tuple[float, float, float]:
    """Emit upper hood guards, lower vertical shaft, baffle, and bottom exit ramp for a high scoring station."""
    s_front = fwd_max + 0.04
    hood_s = fwd_min + 0.5 * (s_back - fwd_min)
    shaft_s = 0.5 * (s_front + s_back)
    for s_idx, sign in enumerate((-1.0, 1.0)):
        lat_off = sign * (half_w + 0.06)
        SubElement(
            world, "geom", name=f"st_{tag}_hood_side_{s_idx}", type="box",
            pos=_vec((cx + ux * hood_s + tx * lat_off, cy + uy * hood_s + ty * lat_off, 0.5 * (z_lo - 0.05 + side_z_top))),
            xyaxes=flat_axes,
            size=_vec((0.5 * (s_back - fwd_min + 0.06), 0.025, 0.5 * (side_z_top - (z_lo - 0.05)))),
            friction="0.12 0.002 0.001", contype="1", conaffinity="1",
        )
        SubElement(
            world, "geom", name=f"st_{tag}_side_{s_idx}", type="box",
            pos=_vec((cx + ux * shaft_s + tx * lat_off, cy + uy * shaft_s + ty * lat_off, 0.5 * (0.02 + z_lo - 0.05))),
            xyaxes=flat_axes,
            size=_vec((0.5 * max(0.10, s_back - s_front + 0.04), 0.025, 0.5 * max(0.10, z_lo - 0.07))),
            friction="0.12 0.002 0.001", contype="1", conaffinity="1",
        )
    SubElement(
        world, "geom", name=f"st_{tag}_baffle", type="box",
        pos=_vec((cx + ux * (s_back - 0.08), cy + uy * (s_back - 0.08), 0.5 * (z_lo + z_hi) + 0.06)),
        xyaxes=_slope_xyaxes(ux, uy, tx, ty, 0.95),
        size=_vec((0.28, half_w + 0.05, 0.02)),
        friction="0.18 0.002 0.001", contype="1", conaffinity="1",
    )
    SubElement(
        world, "geom", name=f"st_{tag}_back", type="box",
        pos=_vec((cx + ux * s_back, cy + uy * s_back, 0.5 * (0.48 + side_z_top))),
        xyaxes=flat_axes,
        size=_vec((0.025, half_w + 0.06, 0.5 * (side_z_top - 0.48))),
        friction="0.14 0.002 0.001", contype="1", conaffinity="1",
    )
    SubElement(
        world, "geom", name=f"st_{tag}_front", type="box",
        pos=_vec((cx + ux * s_front, cy + uy * s_front, 0.5 * (z_lo - 0.06))),
        xyaxes=flat_axes,
        size=_vec((0.025, half_w + 0.06, 0.5 * max(0.10, z_lo - 0.06))),
        friction="0.12 0.002 0.001", contype="1", conaffinity="1",
    )
    r_run = (s_back + 0.25) - s_front
    z_r0, z_r1 = 0.34, 0.02
    SubElement(
        world, "geom", name=f"st_{tag}_exit_ramp", type="box",
        pos=_vec((cx + ux * (s_front + 0.5 * r_run), cy + uy * (s_front + 0.5 * r_run), 0.5 * (z_r0 + z_r1))),
        xyaxes=_slope_xyaxes(ux, uy, tx, ty, atan2(z_r0 - z_r1, r_run)),
        size=_vec((0.5 * hypot(r_run, z_r0 - z_r1), half_w + 0.05, 0.02)),
        friction="0.06 0.001 0.001", contype="1", conaffinity="1",
    )
    return (round(cx + ux * (s_back + 0.24), 4), round(cy + uy * (s_back + 0.24), 4), 0.04)


def append_bounded_station_interior(
    world: Element,
    tag: str,
    pts3: Sequence[tuple[float, float, float]],
    thr: tuple[float, float, float],
    max_back_s: float | None = None,
) -> tuple[float, float, float]:
    """Emit a parent-bounded hollow scoring station interior with forward-sloped roof and bottom exit slot."""
    n_pts = len(pts3)
    cx = sum(p[0] for p in pts3) / n_pts
    cy = sum(p[1] for p in pts3) / n_pts
    z_lo, z_hi = min(p[2] for p in pts3), max(p[2] for p in pts3)
    hn = hypot(thr[0], thr[1]) or 1.0
    ux, uy = thr[0] / hn, thr[1] / hn
    tx, ty = -uy, ux
    lat_vals = [(p[0] - cx) * tx + (p[1] - cy) * ty for p in pts3]
    fwd_vals = [(p[0] - cx) * ux + (p[1] - cy) * uy for p in pts3]
    half_w = max(0.28, 0.5 * (max(lat_vals) - min(lat_vals)))
    fwd_min, fwd_max = min(fwd_vals), max(fwd_vals)
    flat_axes = _slope_xyaxes(ux, uy, tx, ty, 0.0)
    is_high = z_lo >= 1.35
    default_back = fwd_max + (0.95 if is_high else 0.48)
    bound_back = float(max_back_s) if max_back_s is not None else default_back
    run = max(0.30, min(0.92 if is_high else 0.42, bound_back - fwd_max - 0.10))
    s_back = fwd_max + run
    roof_len = (s_back - fwd_min) + 0.10
    roof_s = fwd_min + 0.5 * roof_len - 0.02
    roof_z = z_hi + (0.28 if is_high else 0.22)
    SubElement(
        world, "geom", name=f"st_{tag}_roof", type="box",
        pos=_vec((cx + ux * roof_s, cy + uy * roof_s, roof_z)),
        xyaxes=_slope_xyaxes(ux, uy, tx, ty, -0.30),
        size=_vec((0.5 * roof_len, half_w + 0.10, 0.03)),
        friction="0.10 0.002 0.001", contype="1", conaffinity="1",
    )
    side_z_top = roof_z + 0.14
    if is_high:
        return _append_high_station_shaft(
            world, tag, cx, cy, ux, uy, tx, ty, flat_axes, half_w, fwd_min, fwd_max, s_back, z_lo, z_hi, side_z_top,
        )

    side_z0 = 0.12
    for s_idx, sign in enumerate((-1.0, 1.0)):
        SubElement(
            world, "geom", name=f"st_{tag}_side_{s_idx}", type="box",
            pos=_vec((cx + ux * (fwd_max + 0.5 * run) + tx * sign * (half_w + 0.06),
                      cy + uy * (fwd_max + 0.5 * run) + ty * sign * (half_w + 0.06),
                      0.5 * (side_z0 + side_z_top))),
            xyaxes=flat_axes,
            size=_vec((0.5 * (run + max(0.0, fwd_max - fwd_min) + 0.14), 0.025, 0.5 * (side_z_top - side_z0))),
            friction="0.12 0.002 0.001", contype="1", conaffinity="1",
        )

    # Low pocket station (human-attended): sloped interior chute into bounded low catch tray
    z_start, z_tray = max(0.22, z_lo - 0.03), 0.14
    r_run = max(0.24, s_back - fwd_min)
    SubElement(
        world, "geom", name=f"st_{tag}_ramp", type="box",
        pos=_vec((cx + ux * (fwd_min + 0.5 * r_run), cy + uy * (fwd_min + 0.5 * r_run), 0.5 * (z_start + z_tray))),
        xyaxes=_slope_xyaxes(ux, uy, tx, ty, atan2(z_start - z_tray, r_run)),
        size=_vec((0.5 * hypot(r_run, z_start - z_tray), half_w + 0.05, 0.02)),
        friction="0.12 0.002 0.001", contype="1", conaffinity="1",
    )
    SubElement(
        world, "geom", name=f"st_{tag}_back", type="box",
        pos=_vec((cx + ux * (s_back + 0.04), cy + uy * (s_back + 0.04), 0.5 * (z_tray + side_z_top))),
        xyaxes=flat_axes,
        size=_vec((0.025, half_w + 0.06, 0.5 * (side_z_top - z_tray))),
        friction="0.22 0.003 0.001", contype="1", conaffinity="1",
    )
    return (round(cx + ux * (s_back - 0.04), 4), round(cy + uy * (s_back - 0.04), 4), round(z_tray + 0.05, 4))
