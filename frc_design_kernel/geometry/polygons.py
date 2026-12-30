"""Pure 2D polygon and field-zone geometry helpers.

Standard library only: no CAD kernel, no physics engine, and no game-model imports.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import hypot
from typing import Any

Point2D = tuple[float, float]
Poly2D = tuple[Point2D, ...]
AABB2D = tuple[float, float, float, float]  # (x_min, x_max, y_min, y_max)


def point_in_polygon(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    """Return True when (x, y) lies inside a 2D polygon using even-odd ray casting."""
    n = len(poly)
    if n < 3:
        return False
    x, y = float(xy[0]), float(xy[1])
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = float(poly[i][0]), float(poly[i][1])
        xj, yj = float(poly[j][0]), float(poly[j][1])
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def polygon_aabb(poly: Sequence[tuple[float, float]]) -> AABB2D:
    """Return (x_min, x_max, y_min, y_max) bounding box for a non-empty 2D polygon."""
    if not poly:
        raise ValueError("polygon_aabb requires at least one point")
    xs = [float(p[0]) for p in poly]
    ys = [float(p[1]) for p in poly]
    return (min(xs), max(xs), min(ys), max(ys))


def distance_to_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    """Return shortest 2D Euclidean distance from point (px, py) to segment AB."""
    dx, dy = bx - ax, by - ay
    seg_sq = dx * dx + dy * dy
    if seg_sq < 1e-12:
        return hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_sq))
    return hypot(px - (ax + t * dx), py - (ay + t * dy))


def distance_to_polygon(x: float, y: float, poly: Sequence[tuple[float, float]]) -> float:
    """Return 0.0 when (x, y) is inside poly, else the shortest distance to its boundary."""
    n = len(poly)
    if n < 3:
        return float("inf")
    if point_in_polygon((x, y), poly):
        return 0.0
    best = float("inf")
    for i in range(n):
        ax, ay = float(poly[i][0]), float(poly[i][1])
        bx, by = float(poly[(i + 1) % n][0]), float(poly[(i + 1) % n][1])
        d = distance_to_segment(x, y, ax, ay, bx, by)
        if d < best:
            best = d
    return best


def polyline_length_3d(points: Sequence[Sequence[float]]) -> float:
    """Return cumulative Euclidean length along a sequence of 2D or 3D waypoints."""
    total = 0.0
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        dx = float(b[0]) - float(a[0])
        dy = float(b[1]) - float(a[1])
        dz = (float(b[2]) if len(b) >= 3 else 0.0) - (float(a[2]) if len(a) >= 3 else 0.0)
        total += hypot(hypot(dx, dy), dz)
    return total


def _item_centroid(item: Any) -> Point2D | None:
    kind_name = getattr(getattr(item, "kind", None), "name", str(getattr(item, "kind", "")))
    if kind_name == "POINT" and getattr(item, "at", None) is not None:
        at = item.at
        return float(at[0]), float(at[1])
    if kind_name == "SHAPE" and getattr(item, "pieces", ()):
        pts = [pt for piece in item.pieces for pt in getattr(piece, "plan", ())]
        if pts:
            return sum(float(p[0]) for p in pts) / len(pts), sum(float(p[1]) for p in pts) / len(pts)
    return None


def overlapping_rule_zone_ids(field: Any, *, tol_m: float = 0.05) -> set[str]:
    """Identify alliance-tagged zones whose BLUE and RED copies share the same XY centroid.

    Such entries represent whole-field rule volumes rather than distinct alliance areas.
    Works by duck-typing field.items so callers do not need game_model or CAD imports.
    """
    by_of_side: dict[tuple[str, str], list[Point2D]] = {}
    for item in getattr(field, "items", ()):
        kind_name = getattr(getattr(item, "kind", None), "name", str(getattr(item, "kind", "")))
        of = str(getattr(item, "of", ""))
        alliance = getattr(item, "alliance", None)
        side = getattr(alliance, "name", None)
        if kind_name != "SHAPE" or not of.startswith("zone.") or side not in ("BLUE", "RED"):
            continue
        c = _item_centroid(item)
        if c is not None:
            by_of_side.setdefault((of, side), []).append(c)
    skip: set[str] = set()
    for of in {of for of, _ in by_of_side}:
        blues = by_of_side.get((of, "BLUE"))
        reds = by_of_side.get((of, "RED"))
        if blues and reds:
            bx = sum(p[0] for p in blues) / len(blues)
            by = sum(p[1] for p in blues) / len(blues)
            rx = sum(p[0] for p in reds) / len(reds)
            ry = sum(p[1] for p in reds) / len(reds)
            if hypot(bx - rx, by - ry) < tol_m:
                skip.add(of)
    return skip
