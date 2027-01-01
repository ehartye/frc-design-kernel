"""Season-neutral supply staging sub-zone packing and hollow top-opening rim XML helpers.

Extracted from ``concept_geometry.py`` to keep both modules concise and strictly acyclic.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from math import atan2, ceil, cos, degrees, hypot, pi, sin, sqrt
from xml.etree.ElementTree import Element, SubElement

from game_model.field import Piece, Thing, Zone
from game_model.geometry_types import GeometryKind
from game_model.needed import piece_sizes
from game_model.scoring import unwrap
from game_model.sizes import Dimension
from game_model.vocab import Alliance, Measure

from .concept_spec import StockSeed


def _poly_area2(pts: Sequence[tuple[float, float]]) -> float:
    s = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return s


def _normalize_ccw(plan: Sequence[Sequence[float]]) -> tuple[tuple[float, float], ...]:
    pts = [(float(p[0]), float(p[1])) for p in plan]
    clean: list[tuple[float, float]] = []
    for p in pts:
        if not clean or hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-6:
            clean.append(p)
    if len(clean) >= 2 and hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 1e-6:
        clean.pop()
    if len(clean) >= 3 and _poly_area2(clean) < 0.0:
        clean.reverse()
    return tuple(clean)


def _point_in_poly(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y = xy
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def _dim_nominal_si(dim) -> float | None:
    val = getattr(dim, "value", None)
    if val is None:
        return None
    nom = getattr(val, "nominal", val)
    si = getattr(nom, "si", None)
    return float(si) if si is not None else None


def find_staging_subzone_items(at, sup, items_by_of: dict[str, list]) -> list:
    """Return dedicated staging sub-zone shapes under ``at`` when present before falling back to ``at``."""
    if not isinstance(at, Zone):
        return []
    prefix = f"{at.id}-"
    sup_srcs = {s.id for s in getattr(sup, "sources", ())}
    suffix_staging: list = []
    contains_staging: list = []
    shared_src: list = []
    for key, lst in items_by_of.items():
        if not key.startswith(prefix):
            continue
        shapes = [it for it in lst if it.kind == GeometryKind.SHAPE and getattr(it, "pieces", ())]
        if not shapes:
            continue
        low = key.lower()
        if low.endswith("-staging"):
            suffix_staging.extend(shapes)
        elif "staging" in low:
            contains_staging.extend(shapes)
        elif sup_srcs:
            for it in shapes:
                cited = set(getattr(getattr(it, "source", None), "cited", ()))
                if cited & sup_srcs:
                    shared_src.append(it)
    return suffix_staging or contains_staging or shared_src


def _resolve_piece_radius(season, piece_row, fallback: float = 0.075) -> float:
    target = piece_row
    if not isinstance(target, Piece) and hasattr(target, "members"):
        target = next((m for m in getattr(target, "members", ()) if isinstance(m, Piece)), None)
    if season is not None and isinstance(target, Piece):
        for dim in piece_sizes(season, target, Measure.DIAMETER):
            si = _dim_nominal_si(dim)
            if si is not None and si > 0.005:
                return 0.5 * si
    return fallback


def _find_divider_width(season, sup, span_x: float, span_y: float) -> float:
    if season is None:
        return 0.0
    sup_srcs = {s.id for s in getattr(sup, "sources", ())}
    if not sup_srcs:
        return 0.0
    limit = 0.25 * min(span_x, span_y)
    for dim in season.of_type(Dimension):
        if dim.measure != Measure.WIDTH or not isinstance(dim.of, Thing):
            continue
        dim_srcs = {s.id for s in getattr(dim, "sources", ())}
        if not (dim_srcs & sup_srcs):
            continue
        val = _dim_nominal_si(dim)
        if val is not None and 0.005 < val < limit:
            return val
    return 0.0


def _grid_points_in_plan(
    plan: Sequence[tuple[float, float]],
    n_want: int,
    piece_radius_m: float,
    divider_w: float,
) -> list[tuple[float, float]]:
    xs, ys = [p[0] for p in plan], [p[1] for p in plan]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    span_x, span_y = max(0.1, max_x - min_x), max(0.1, max_y - min_y)
    min_pitch = 2.0 * piece_radius_m + 0.001

    if divider_w > 0.0:
        if span_x <= span_y:
            cx = 0.5 * (min_x + max_x)
            cols_est = max(2, int(ceil(sqrt(n_want * max(0.3, span_x / span_y)))))
            cols_half = max(1, cols_est // 2)
            max_rows = max(1, int(span_y / min_pitch))
            while ceil(n_want / (2 * cols_half)) > max_rows and (cx + 0.5 * divider_w + piece_radius_m + cols_half * min_pitch) < max_x - 1e-4:
                cols_half += 1
            rows = min(max_rows, max(1, int(ceil(n_want / (2 * cols_half)))))
            avail = max(0.0, (max_x - piece_radius_m) - (cx + 0.5 * divider_w + piece_radius_m))
            pitch = max(min_pitch, avail / max(1, cols_half - 1)) if cols_half > 1 else min_pitch
            x_vals = sorted(
                cx + sign * (0.5 * divider_w + piece_radius_m + c * pitch)
                for sign in (-1.0, 1.0)
                for c in range(cols_half)
            )
            y_vals = [min_y + (r + 0.5) / rows * span_y for r in range(rows)]
            pts = [(x, y) for y in y_vals for x in x_vals if _point_in_poly((x, y), plan)]
        else:
            cy = 0.5 * (min_y + max_y)
            rows_est = max(2, int(ceil(sqrt(n_want * max(0.3, span_y / span_x)))))
            rows_half = max(1, rows_est // 2)
            max_cols = max(1, int(span_x / min_pitch))
            while ceil(n_want / (2 * rows_half)) > max_cols and (cy + 0.5 * divider_w + piece_radius_m + rows_half * min_pitch) < max_y - 1e-4:
                rows_half += 1
            cols = min(max_cols, max(1, int(ceil(n_want / (2 * rows_half)))))
            avail = max(0.0, (max_y - piece_radius_m) - (cy + 0.5 * divider_w + piece_radius_m))
            pitch = max(min_pitch, avail / max(1, rows_half - 1)) if rows_half > 1 else min_pitch
            y_vals = sorted(
                cy + sign * (0.5 * divider_w + piece_radius_m + r * pitch)
                for sign in (-1.0, 1.0)
                for r in range(rows_half)
            )
            x_vals = [min_x + (c + 0.5) / cols * span_x for c in range(cols)]
            pts = [(x, y) for y in y_vals for x in x_vals if _point_in_poly((x, y), plan)]
    else:
        max_cols = max(1, int(span_x / min_pitch))
        max_rows = max(1, int(span_y / min_pitch))
        cols = max(1, min(max_cols, int(ceil(sqrt(n_want * max(0.3, span_x / span_y))))))
        rows = max(1, min(max_rows, int(ceil(n_want / cols))))
        pts = [
            (min_x + (c + 0.5) / cols * span_x, min_y + (r + 0.5) / rows * span_y)
            for r in range(rows) for c in range(cols)
            if _point_in_poly((min_x + (c + 0.5) / cols * span_x, min_y + (r + 0.5) / rows * span_y), plan)
        ]
    return pts or [(sum(xs) / len(xs), sum(ys) / len(ys))]


def pack_zone_stock(
    season,
    matched: Sequence,
    sup,
    pid: str,
    count_per: int,
    max_zone_pieces: int | None,
    field,
    stock: list[StockSeed],
    warnings: list[dict],
    enclosing_zone_fn: Callable[[object, tuple[float, float]], str],
    *,
    owned_piece: bool = False,
) -> None:
    """Pack staged supply pieces inside matched zone polygon(s), respecting piece diameter and dividers."""
    shapes = []
    for it in matched:
        if it.kind == GeometryKind.SHAPE and it.pieces:
            plan = _normalize_ccw(it.pieces[0].plan)
            if len(plan) >= 3:
                shapes.append((it, plan, max(1e-6, abs(_poly_area2(plan)))))
    if not shapes:
        return
    piece_radius_m = _resolve_piece_radius(season, sup.piece, fallback=0.075)
    by_side: dict[str, list] = {}
    for entry in shapes:
        side_tag = entry[0].alliance.name.lower() if isinstance(entry[0].alliance, Alliance) else "shared"
        by_side.setdefault(side_tag, []).append(entry)
    for side_tag, group in sorted(by_side.items()):
        target_total = max(1, count_per)
        if max_zone_pieces is not None and max_zone_pieces < target_total:
            target_total = max(1, int(max_zone_pieces))
            warnings.append({
                "supply": sup.id,
                "zone": unwrap(sup.at).id,
                "side": side_tag,
                "nativeCount": count_per,
                "placedCount": target_total,
            })
        area_sum = sum(area for _, _, area in group)
        allocs = [max(1, round(target_total * area / area_sum)) for _, _, area in group]
        diff = target_total - sum(allocs)
        idx_max = max(range(len(allocs)), key=lambda i: group[i][2])
        allocs[idx_max] = max(1, allocs[idx_max] + diff)
        placed_side = 0
        at_row = unwrap(sup.at)
        parent_zone_id = at_row.id if isinstance(at_row, Zone) else ""
        for (_, plan, _), n_want in zip(group, allocs):
            xs, ys = [p[0] for p in plan], [p[1] for p in plan]
            divider_w = _find_divider_width(season, sup, max(0.1, max(xs) - min(xs)), max(0.1, max(ys) - min(ys)))
            pts = _grid_points_in_plan(plan, n_want, piece_radius_m, divider_w)
            for k in range(n_want):
                px, py = pts[k % len(pts)]
                layer = k // len(pts)
                placed_side += 1
                z = round(max(0.075, piece_radius_m) + max(0.155, 2.0 * piece_radius_m) * layer, 3)
                enc_area = enclosing_zone_fn(field, (px, py))
                if parent_zone_id:
                    enc_parts = enc_area.split(" ") if enc_area else []
                    if enc_parts and enc_parts[0].startswith(f"{parent_zone_id}-") and "staging" in enc_parts[0].lower():
                        enc_parts[0] = parent_zone_id
                        enc_area = " ".join(enc_parts)
                    elif not enc_area:
                        enc_area = f"{parent_zone_id} {'none' if side_tag == 'shared' else side_tag} 1"
                stock.append(StockSeed(
                    f"st-{sup.id.split('.', 1)[-1]}-{side_tag}-{placed_side}",
                    pid,
                    (round(px, 4), round(py, 4), z),
                    enc_area,
                    alliance=(side_tag.upper() if owned_piece and side_tag in ("blue", "red") else None),
                ))


TopOpeningInfo = tuple[
    tuple[float, float, float],
    tuple[tuple[float, float, float], ...],
    tuple[tuple[float, float], ...],
    float,
]


def collect_top_openings(field) -> list[TopOpeningInfo]:
    """Return ``((cx, cy, cz), outline, op_poly_2d, op_radius_m)`` for every horizontal top opening on ``field``."""
    out: list[TopOpeningInfo] = []
    if field is None:
        return out
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.OPENING or not getattr(it, "outline", ()):
            continue
        thr = getattr(it, "through", (0.0, 0.0, 0.0))
        if len(thr) < 3 or abs(float(thr[2])) <= 0.5:
            continue
        pts = tuple((float(p[0]), float(p[1]), float(p[2])) for p in it.outline)
        if len(pts) < 3:
            continue
        n = len(pts)
        cx = sum(p[0] for p in pts) / n
        cy = sum(p[1] for p in pts) / n
        cz = sum(p[2] for p in pts) / n
        poly2 = tuple((p[0], p[1]) for p in pts)
        op_radius = max(hypot(p[0] - cx, p[1] - cy) for p in pts)
        out.append(((cx, cy, cz), pts, poly2, op_radius))
    return out


def _point_to_seg_dist(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def _segments_intersect(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    def _orient(p, q, r) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    o1, o2 = _orient(a, b, c), _orient(a, b, d)
    o3, o4 = _orient(c, d, a), _orient(c, d, b)
    return (o1 * o2 < 0.0) and (o3 * o4 < 0.0)


def _min_poly_edge_dist(poly_a: Sequence[tuple[float, float]], poly_b: Sequence[tuple[float, float]]) -> float:
    best = float("inf")
    na, nb = len(poly_a), len(poly_b)
    for i in range(na):
        a0, a1 = poly_a[i], poly_a[(i + 1) % na]
        for j in range(nb):
            b0, b1 = poly_b[j], poly_b[(j + 1) % nb]
            if _segments_intersect(a0, a1, b0, b1):
                return 0.0
            d = min(
                _point_to_seg_dist(a0, b0, b1),
                _point_to_seg_dist(a1, b0, b1),
                _point_to_seg_dist(b0, a0, a1),
                _point_to_seg_dist(b1, a0, a1),
            )
            if d < best:
                best = d
    return best


def classify_top_opening_piece(
    plan: Sequence[tuple[float, float]],
    z0: float,
    z1: float,
    top_openings: Sequence[TopOpeningInfo],
) -> tuple[str, TopOpeningInfo | None]:
    """Classify a field shape piece relative to horizontal top openings: ``throat``, ``rim``, ``collar``, or ``solid``."""
    if not top_openings or len(plan) < 3:
        return "solid", None
    n = len(plan)
    pcx = sum(p[0] for p in plan) / n
    pcy = sum(p[1] for p in plan) / n
    # Case A: internal throat webbing below the rim blocks falling pieces.
    for op in top_openings:
        oc, _, op_poly_2d, _ = op
        if z1 <= oc[2] - 0.08 and z1 >= 0.40:
            inside_cnt = sum(1 for p in plan if _point_in_poly(p, op_poly_2d))
            if inside_cnt >= 0.75 * n or _point_in_poly((pcx, pcy), op_poly_2d):
                return "throat", op
    # Case B: top-opening rim panel (single enclosing cap or multi-panel quadrant).
    for op in top_openings:
        oc, _, op_poly_2d, _ = op
        if z1 >= oc[2] - 0.15 and z0 <= oc[2] + 0.05:
            if (
                _point_in_poly((oc[0], oc[1]), plan)
                or any(_point_in_poly(p, plan) for p in op_poly_2d)
                or any(_point_in_poly(p, op_poly_2d) for p in plan)
                or _min_poly_edge_dist(plan, op_poly_2d) <= 0.06
            ):
                return "rim", op
    # Case C: elevated collar / exit-chute / upper-bracket prisms surrounding a top opening.
    if z0 >= 0.45:
        for op in top_openings:
            oc, _, _, op_radius_m = op
            if hypot(pcx - oc[0], pcy - oc[1]) <= op_radius_m + 1.25:
                return "collar", op
    return "solid", None


def append_sloped_collar_xml(
    asset: Element,
    world: Element,
    idx: int,
    p_idx: int,
    plan: Sequence[tuple[float, float]],
    z1: float,
    oc: tuple[float, float, float],
    triangulate_fn: Callable[[Sequence[Sequence[float]]], list],
) -> None:
    """Emit piece-only radially-sloped convex wedges over ``plan`` sloping outward away from ``oc`` at >= 30 deg."""
    r_min = min(hypot(vx - oc[0], vy - oc[1]) for vx, vy in plan)
    r_ref = max(0.05, r_min - 0.05)

    def _z_top(vx: float, vy: float) -> float:
        return max(0.20, z1 + 0.04 - 0.62 * max(0.0, hypot(vx - oc[0], vy - oc[1]) - r_ref))

    tris = triangulate_fn(plan)
    for t_idx, (a, b, c) in enumerate(tris):
        verts = []
        for vx, vy in (a, b, c):
            zt = _z_top(vx, vy)
            verts.append(f"{vx:.5f} {vy:.5f} {max(0.01, zt - 0.04):.5f}")
        for vx, vy in (a, b, c):
            zt = _z_top(vx, vy)
            verts.append(f"{vx:.5f} {vy:.5f} {zt:.5f}")
        m_name = f"collar_slope_{idx}_{p_idx}_{t_idx}"
        SubElement(asset, "mesh", name=m_name, vertex=" ".join(verts))
        SubElement(
            world,
            "geom",
            name=f"field_collar_{idx}_{p_idx}_{t_idx}",
            type="mesh",
            mesh=m_name,
            friction="0.08 0.002 0.001",
            contype="0",
            conaffinity="1",
        )


def _has_floor_tunnel_near(field, cx: float, cy: float, op_radius_m: float) -> bool:
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.OPENING or not getattr(it, "outline", ()):
            continue
        thr = getattr(it, "through", (0.0, 0.0, 0.0))
        if len(thr) < 3 or abs(float(thr[2])) > 0.5:
            continue
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in it.outline]
        if not pts or min(p[2] for p in pts) > 0.45:
            continue
        ox = sum(p[0] for p in pts) / len(pts)
        oy = sum(p[1] for p in pts) / len(pts)
        if hypot(ox - cx, oy - cy) <= op_radius_m + 0.55:
            return True
    return False


def append_base_pocket_deflectors_xml(
    asset: Element,
    world: Element,
    field,
    top_openings: Sequence[TopOpeningInfo],
) -> None:
    """Emit a piece-only 8-sided cone skirt under horizontal top openings that sit on solid ground-level bases."""
    if field is None or not top_openings:
        return
    emitted: set[tuple[int, int]] = set()
    for o_idx, (oc, _, _, op_radius_m) in enumerate(top_openings):
        key = (round(oc[0] * 100), round(oc[1] * 100))
        if key in emitted or _has_floor_tunnel_near(field, oc[0], oc[1], op_radius_m):
            continue
        base_outer_r = 0.0
        for it in getattr(field, "items", ()):
            if it.kind != GeometryKind.SHAPE or not it.of.startswith("thing."):
                continue
            if it.of.endswith("carpet") or "tape" in it.of or "mark" in it.of:
                continue
            for pc in getattr(it, "pieces", ()):
                z0, z1 = float(pc.band[0]), float(pc.band[1])
                if not (z0 <= 0.15 and z1 >= 0.35) or len(pc.plan) < 3:
                    continue
                pts = [(float(p[0]), float(p[1])) for p in pc.plan]
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                if (max(xs) - min(xs)) > 12.0 and (max(ys) - min(ys)) > 5.0:
                    continue
                pcx = sum(xs) / len(xs)
                pcy = sum(ys) / len(ys)
                if hypot(pcx - oc[0], pcy - oc[1]) <= op_radius_m + 1.05:
                    rmax = max(hypot(vx - oc[0], vy - oc[1]) for vx, vy in pts)
                    if rmax > base_outer_r:
                        base_outer_r = rmax
        if base_outer_r <= 0.0:
            continue
        emitted.add(key)
        r_in = 0.15
        r_out = max(0.35, base_outer_r + 0.04)
        z_in, z_out = 0.34, 0.005
        slope = (z_in - z_out) / max(0.15, r_out - r_in)
        z_apex = z_in + r_in * slope
        verts = [f"{oc[0]:.5f} {oc[1]:.5f} {z_apex:.5f}"]
        for k in range(8):
            ang = 2.0 * pi * k / 8.0
            ca, sa = cos(ang), sin(ang)
            verts.append(f"{oc[0] + r_in * ca:.5f} {oc[1] + r_in * sa:.5f} {z_in:.5f}")
            verts.append(f"{oc[0] + r_out * ca:.5f} {oc[1] + r_out * sa:.5f} {z_out:.5f}")
        m_name = f"base_skirt_{o_idx}"
        SubElement(asset, "mesh", name=m_name, vertex=" ".join(verts))
        SubElement(
            world,
            "geom",
            name=f"field_base_skirt_{o_idx}",
            type="mesh",
            mesh=m_name,
            friction="0.08 0.002 0.001",
            contype="0",
            conaffinity="1",
        )


def _clip_segment_to_poly(
    a: tuple[float, float],
    b: tuple[float, float],
    poly: Sequence[tuple[float, float]],
    samples: int = 24,
) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """Return the sub-segment of ``a -> b`` lying inside ``poly``, or None if < 0.04 m."""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay

    def _pt(t: float) -> tuple[float, float]:
        return (ax + t * dx, ay + t * dy)

    inside = [i for i in range(samples + 1) if _point_in_poly(_pt(i / samples), poly)]
    if not inside:
        return None
    i_lo, i_hi = inside[0], inside[-1]
    t_lo = i_lo / samples
    if i_lo > 0:
        lo, hi = (i_lo - 1) / samples, t_lo
        for _ in range(6):
            mid = 0.5 * (lo + hi)
            if _point_in_poly(_pt(mid), poly):
                hi = mid
            else:
                lo = mid
        t_lo = hi
    t_hi = i_hi / samples
    if i_hi < samples:
        lo, hi = t_hi, (i_hi + 1) / samples
        for _ in range(6):
            mid = 0.5 * (lo + hi)
            if _point_in_poly(_pt(mid), poly):
                lo = mid
            else:
                hi = mid
        t_hi = lo
    p0, p1 = _pt(t_lo), _pt(t_hi)
    if hypot(p1[0] - p0[0], p1[1] - p0[1]) < 0.04:
        return None
    return p0, p1


def append_hollow_opening_rim_xml(
    world: Element,
    idx: int,
    p_idx: int,
    outline: Sequence[Sequence[float]],
    z0: float,
    z1: float,
    wall_thick: float = 0.055,
    clip_plan: Sequence[Sequence[float]] | None = None,
) -> None:
    """Emit thin vertical perimeter wall boxes around a top opening instead of capping it solid."""
    pts = [(float(p[0]), float(p[1])) for p in outline]
    n = len(pts)
    if n < 3:
        return
    ocx = sum(p[0] for p in pts) / n
    ocy = sum(p[1] for p in pts) / n
    mz = 0.5 * (z0 + z1)
    hz = max(0.015, 0.5 * (z1 - z0))
    ht = max(0.01, 0.5 * wall_thick)
    clip_pts = [(float(p[0]), float(p[1])) for p in clip_plan] if clip_plan and len(clip_plan) >= 3 else None
    for e_idx in range(n):
        ax, ay = pts[e_idx]
        bx, by = pts[(e_idx + 1) % n]
        if clip_pts is not None:
            clipped = _clip_segment_to_poly((ax, ay), (bx, by), clip_pts)
            if clipped is None:
                continue
            (ax, ay), (bx, by) = clipped
        seg = hypot(bx - ax, by - ay)
        if seg < 0.02:
            continue
        nx, ny = (by - ay) / seg, -(bx - ax) / seg
        emx, emy = 0.5 * (ax + bx), 0.5 * (ay + by)
        if (emx - ocx) * nx + (emy - ocy) * ny < 0.0:
            nx, ny = -nx, -ny
        mx, my = emx + nx * ht, emy + ny * ht
        ang = degrees(atan2(by - ay, bx - ax))
        SubElement(
            world,
            "geom",
            name=f"field_{idx}_{p_idx}_rim_{e_idx}",
            type="box",
            pos=f"{mx:.6g} {my:.6g} {mz:.6g}",
            euler=f"0 0 {ang:.4f}",
            size=f"{0.5 * seg:.6g} {ht:.6g} {hz:.6g}",
            contype="7",
            conaffinity="7",
        )
