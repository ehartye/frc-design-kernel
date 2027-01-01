"""Season-neutral supply staging sub-zone packing and hollow top-opening rim XML helpers.

Extracted from ``concept_geometry.py`` to keep both modules concise and strictly acyclic.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from math import atan2, ceil, degrees, hypot, sqrt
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


def collect_top_openings(field) -> list[tuple[tuple[float, float, float], tuple[tuple[float, float, float], ...]]]:
    """Return ``((cx, cy, cz), outline)`` for every horizontal top opening on ``field``."""
    out: list[tuple[tuple[float, float, float], tuple[tuple[float, float, float], ...]]] = []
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
        centroid = (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)
        out.append((centroid, pts))
    return out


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
