"""Season-neutral discovery and opening-frame contact checks for required start walls.

Walks native ``game_model`` ``Requirement`` rows active at ``Stage.MATCH_START`` with
``Must.MUST`` and ``Touches(..., touching=True, support=Support.CONTACT)`` against
alliance-owned fixed structures (excluding carpet, floor, and support surfaces).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import cos, hypot, isfinite, sin
from typing import Any

from game_model.field import Thing
from game_model.geometry_types import GeometryKind
from game_model.referee_index import role_of
from game_model.rules import Requirement
from game_model.scoring import Copy, Touches, unwrap
from game_model.vocab import Alliance, Belonging, Must, Side, Stage, Support, ThingKind

DEFAULT_START_WALL_TOL_M = 0.20


@dataclass(frozen=True, slots=True)
class StartWallTarget:
    """One alliance-owned fixed structure required to be contacted at match start."""

    key: str
    alliance: str
    polygons: tuple[tuple[tuple[float, float], ...], ...]
    fallback_x: float | None = None


def _is_match_start(when: Sequence[Any]) -> bool:
    for item in when or ():
        u = unwrap(item)
        if u is Stage.MATCH_START:
            return True
        stages = getattr(u, "stages", ()) or ()
        if Stage.MATCH_START in stages:
            return True
    return False


def _is_floor_or_support_thing(thing_id: str, floor_thing_id: str | None) -> bool:
    if floor_thing_id and thing_id == floor_thing_id:
        return True
    low = thing_id.lower()
    return low.endswith("carpet") or low.endswith("floor") or "platform" in low


def _field_boundary_end_x(field: Any, alliance: Alliance) -> float | None:
    boundary = getattr(field, "boundary", ()) or ()
    xs = [float(p[0]) for p in boundary if len(p) >= 2 and isfinite(float(p[0]))]
    if len(xs) < 2:
        return None
    x_lo, x_hi = min(xs), max(xs)
    item_xs: list[float] = []
    for it in getattr(field, "items", ()) or ():
        if getattr(it, "alliance", None) is not alliance:
            continue
        for pc in getattr(it, "pieces", ()) or ():
            for pt in getattr(pc, "plan", ()) or ():
                if len(pt) >= 2 and isfinite(float(pt[0])):
                    item_xs.append(float(pt[0]))
        for pt in getattr(it, "outline", ()) or ():
            if len(pt) >= 2 and isfinite(float(pt[0])):
                item_xs.append(float(pt[0]))
    if not item_xs:
        return None
    mean_x = sum(item_xs) / len(item_xs)
    return x_lo if abs(mean_x - x_lo) <= abs(mean_x - x_hi) else x_hi


def _collect_required_thing_ids(season: Any, field: Any, floor_key: str | None = None) -> set[str]:
    floor_thing_id = floor_key.split(" ", 1)[0] if floor_key else None
    found: set[str] = set()
    for req in season.of_type(Requirement):
        if req.must is not Must.MUST or not _is_match_start(getattr(req, "when", ())):
            continue
        for dem in getattr(req, "demands", ()) or ():
            if not isinstance(dem, Touches) or not dem.touching or dem.support is not Support.CONTACT:
                continue
            part_role = role_of(dem.part)
            part_obj = unwrap(dem.part)
            if part_role not in (None, "ROBOT") and getattr(part_obj, "kind", None) is not ThingKind.ROBOT:
                continue
            for ref in getattr(dem, "things", ()) or ():
                if isinstance(ref, Copy) and ref.side is not Side.OWN:
                    continue
                th = unwrap(ref)
                if not isinstance(th, Thing):
                    continue
                if th.kind is not ThingKind.FIXED_STRUCTURE or th.belongs is not Belonging.EACH_ALLIANCE:
                    continue
                if _is_floor_or_support_thing(th.id, floor_thing_id):
                    continue
                found.add(th.id)
    return found


def discover_start_wall_contacts(
    season: Any, field: Any, *, floor_key: str | None = None,
) -> dict[str, tuple[StartWallTarget, ...]]:
    """Return ``{"BLUE": (...), "RED": (...)}`` of required ``Stage.MATCH_START`` wall contacts."""
    if season is None or field is None or not hasattr(season, "of_type"):
        return {}
    thing_ids = sorted(_collect_required_thing_ids(season, field, floor_key=floor_key))
    if not thing_ids:
        return {}
    by_alliance: dict[str, list[StartWallTarget]] = {"BLUE": [], "RED": []}
    for alliance in (Alliance.BLUE, Alliance.RED):
        al_name = alliance.name
        for tid in thing_ids:
            matched_any = False
            for it in getattr(field, "items", ()) or ():
                if it.kind != GeometryKind.SHAPE or it.of != tid or it.alliance is not alliance:
                    continue
                polys: list[tuple[tuple[float, float], ...]] = []
                for pc in getattr(it, "pieces", ()) or ():
                    pts = tuple(
                        (float(p[0]), float(p[1]))
                        for p in getattr(pc, "plan", ()) or ()
                        if len(p) >= 2 and isfinite(float(p[0])) and isfinite(float(p[1]))
                    )
                    if len(pts) >= 3:
                        polys.append(pts)
                if polys:
                    key = f"{it.of} {al_name.lower()} {it.copy}"
                    by_alliance[al_name].append(StartWallTarget(key=key, alliance=al_name, polygons=tuple(polys)))
                    matched_any = True
            if not matched_any:
                fx = _field_boundary_end_x(field, alliance)
                if fx is not None:
                    key = f"{tid} {al_name.lower()} 1"
                    by_alliance[al_name].append(StartWallTarget(key=key, alliance=al_name, polygons=(), fallback_x=fx))
    return {al: tuple(items) for al, items in by_alliance.items() if items}


def _pt_seg_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    if denom <= 1e-18:
        return hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
    return hypot(px - (ax + t * dx), py - (ay + t * dy))


def _pt_in_poly(px: float, py: float, poly: Sequence[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > py) != (y1 > py)) and (px < (x1 - x0) * (py - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def _orient(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segs_intersect(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float], d: tuple[float, float]) -> bool:
    o1, o2 = _orient(a, b, c), _orient(a, b, d)
    o3, o4 = _orient(c, d, a), _orient(c, d, b)
    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
        return True
    return (
        (abs(o1) <= 1e-12 and _pt_seg_dist(c[0], c[1], a[0], a[1], b[0], b[1]) <= 1e-9)
        or (abs(o2) <= 1e-12 and _pt_seg_dist(d[0], d[1], a[0], a[1], b[0], b[1]) <= 1e-9)
        or (abs(o3) <= 1e-12 and _pt_seg_dist(a[0], a[1], c[0], c[1], d[0], d[1]) <= 1e-9)
        or (abs(o4) <= 1e-12 and _pt_seg_dist(b[0], b[1], c[0], c[1], d[0], d[1]) <= 1e-9)
    )


def polygon_distance_2d(poly_a: Sequence[tuple[float, float]], poly_b: Sequence[tuple[float, float]]) -> float:
    """Return minimum Euclidean distance (m) between two 2D polygons (0.0 if intersecting/contained)."""
    na, nb = len(poly_a), len(poly_b)
    if na == 0 or nb == 0:
        return float("inf")
    if any(_pt_in_poly(p[0], p[1], poly_b) for p in poly_a) or any(_pt_in_poly(p[0], p[1], poly_a) for p in poly_b):
        return 0.0
    best = float("inf")
    for i in range(na):
        a0, a1 = poly_a[i], poly_a[(i + 1) % na]
        for j in range(nb):
            b0, b1 = poly_b[j], poly_b[(j + 1) % nb]
            if _segs_intersect(a0, a1, b0, b1):
                return 0.0
            best = min(
                best,
                _pt_seg_dist(a0[0], a0[1], b0[0], b0[1], b1[0], b1[1]),
                _pt_seg_dist(b0[0], b0[1], a0[0], a0[1], a1[0], a1[1]),
            )
    return best


def robot_start_wall_touches(
    targets_by_alliance: Mapping[str, Sequence[StartWallTarget]] | None,
    alliance: str,
    pos_xy: tuple[float, float],
    yaw: float,
    hx: float,
    hy: float,
    *,
    max_dist_m: float = DEFAULT_START_WALL_TOL_M,
) -> list[dict]:
    """Return ``CONTACT`` touch dicts for required start walls within ``max_dist_m`` of bumpers."""
    if not targets_by_alliance:
        return []
    targets = targets_by_alliance.get(alliance.upper())
    if not targets:
        return []
    c, s = cos(yaw), sin(yaw)
    px, py = float(pos_xy[0]), float(pos_xy[1])
    corners = tuple((px + c * lx - s * ly, py + s * lx + c * ly) for lx, ly in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)))
    touches: list[dict] = []
    seen: set[str] = set()
    for tgt in targets:
        if tgt.key in seen:
            continue
        if tgt.polygons:
            dist = min(polygon_distance_2d(corners, poly) for poly in tgt.polygons)
        elif tgt.fallback_x is not None:
            xs = [pt[0] for pt in corners]
            dist = 0.0 if min(xs) <= tgt.fallback_x <= max(xs) else min(abs(x - tgt.fallback_x) for x in xs)
        else:
            continue
        if dist <= max_dist_m + 1e-9:
            seen.add(tgt.key)
            touches.append({"part": "ROBOT", "other": tgt.key, "kind": "CONTACT"})
    return touches
