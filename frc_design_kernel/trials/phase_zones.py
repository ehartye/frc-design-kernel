"""Phase-scoped forbidden-zone extraction and steering guards derived from native ``game_model`` rules.

Pure standard library plus ``game_model`` geometry/rule types and ``corridor_cache`` so trial modules
stay season-neutral and acyclic.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import hypot

from game_model import plane
from game_model.field import Period, Zone
from game_model.rules import Requirement
from game_model.scoring import Achievement, Copy, InState, InZone, unwrap
from game_model.vocab import Alliance, Blank, Must, PeriodKind, Side, ThingKind, ZoneTest

from .corridor_cache import _pt_in_poly, dist_pt_seg

NA = Blank.NOT_APPLICABLE

# Tuple layout: (zone_test_name, part_role, tuple_of_(plan, bbox, ready_plan))
ForbiddenRule = tuple[str, str, tuple[tuple[tuple[tuple[float, float], ...], tuple[float, float, float, float], object], ...]]


def _poly_bbox(plan: Sequence[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in plan]
    ys = [p[1] for p in plan]
    return (min(xs), max(xs), min(ys), max(ys))


def _zone_poly_entries(field, zone_id: str, alliance: Alliance, side: Side | None) -> list[tuple]:
    wanted = {alliance}
    if side is Side.OPPONENT:
        wanted = {Alliance.RED if alliance is Alliance.BLUE else Alliance.BLUE}
    elif side is Side.ANY:
        wanted = {Alliance.BLUE, Alliance.RED, NA}
    out: list[tuple] = []
    for item in getattr(field, "items", ()):
        if item.of == zone_id and (item.alliance in wanted or item.alliance is NA):
            for piece in item.pieces:
                plan = tuple((float(pt[0]), float(pt[1])) for pt in piece.plan)
                if len(plan) >= 3:
                    out.append((plan, _poly_bbox(plan), plane.ready(plan)))
    return out


def _collect_forbidden_inzone(req: Requirement) -> list[InZone]:
    found: list[InZone] = []
    for dem in req.demands:
        if isinstance(dem, InZone) and dem.test in (ZoneTest.ENTIRELY_IN, ZoneTest.PARTLY_IN):
            found.append(dem)
        elif isinstance(dem, InState) and dem.holds:
            st = unwrap(dem.state)
            if isinstance(st, Achievement):
                conds = tuple(st.test.defining)
                if conds and all(isinstance(c, InZone) and c.test in (ZoneTest.ENTIRELY_IN, ZoneTest.PARTLY_IN) for c in conds):
                    found.extend(conds)
    return found


def extract_phase_forbidden_zones(season, field) -> dict[tuple[str, str], tuple[ForbiddenRule, ...]]:
    """Derive phase-scoped forbidden zones from unconditional ``MUST_NOT`` robot ``InZone`` rules."""
    if season is None or field is None:
        return {}
    grouped: dict[tuple[str, str], list[ForbiddenRule]] = {}
    for req in season.of_type(Requirement):
        if req.must is not Must.MUST_NOT or getattr(req.actor, "kind", None) is not ThingKind.ROBOT:
            continue
        if req.conditions or not req.when:
            continue
        controls = {
            w.control.name for w in req.when
            if isinstance(w, Period) and w.kind is PeriodKind.PHASE and w.control is not None
        }
        if not controls:
            continue
        inzones = _collect_forbidden_inzone(req)
        if not inzones:
            continue
        for iz in inzones:
            part_role = str(getattr(iz.part, "roles", (None,))[0] or "BUMPERS") if getattr(iz.part, "roles", ()) else "BUMPERS"
            for alliance in (Alliance.BLUE, Alliance.RED):
                polys: list[tuple] = []
                for z_ref in iz.zones:
                    z_row = unwrap(z_ref)
                    if not isinstance(z_row, Zone):
                        continue
                    z_side = z_ref.side if isinstance(z_ref, Copy) else Side.OWN
                    polys.extend(_zone_poly_entries(field, z_row.id, alliance, z_side))
                if not polys:
                    continue
                rule: ForbiddenRule = (iz.test.name, part_role, tuple(polys))
                for ctrl in controls:
                    grouped.setdefault((alliance.name, ctrl), []).append(rule)
    return {k: tuple(v) for k, v in grouped.items()}


def active_forbidden_rules(
    forbidden_zones: Mapping[tuple[str, str], tuple[ForbiddenRule, ...]] | None,
    alliance: str,
    phase_ctrl: str,
) -> tuple[ForbiddenRule, ...]:
    """Return active forbidden-zone rules for ``(alliance, phase_ctrl)``."""
    if not forbidden_zones:
        return ()
    return forbidden_zones.get((alliance.upper(), phase_ctrl), ())


def _nearest_poly_edge_point(xy: tuple[float, float], plan: Sequence[tuple[float, float]]) -> tuple[float, float, float]:
    px, py = xy
    best_d = float("inf")
    best_qx, best_qy = px, py
    n = len(plan)
    for i in range(n):
        ax, ay = plan[i]
        bx, by = plan[(i + 1) % n]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        qx, qy = ax + t * dx, ay + t * dy
        d = hypot(px - qx, py - qy)
        if d < best_d:
            best_d, best_qx, best_qy = d, qx, qy
    return best_d, best_qx, best_qy


def point_in_forbidden_zone(
    xy: tuple[float, float],
    rules: Sequence[ForbiddenRule],
    bumper_radius_m: float = 0.0,
    *,
    margin_m: float = 0.0,
) -> bool:
    """Return True if ``xy`` enters or falls within the keepout margin of any active forbidden zone."""
    if not rules:
        return False
    px, py = float(xy[0]), float(xy[1])
    for test_name, _part_role, polys in rules:
        pad = (bumper_radius_m + margin_m) if test_name == "PARTLY_IN" else margin_m
        for plan, (x0, x1, y0, y1), _ in polys:
            if px < x0 - pad or px > x1 + pad or py < y0 - pad or py > y1 + pad:
                continue
            if _pt_in_poly((px, py), plan):
                return True
            if pad > 1e-6:
                n = len(plan)
                for i in range(n):
                    ax, ay = plan[i]
                    bx, by = plan[(i + 1) % n]
                    if dist_pt_seg(px, py, ax, ay, bx, by) < pad:
                        return True
    return False


def clamp_velocity_for_forbidden_zones(
    pos_xy: tuple[float, float],
    vel_cmd: tuple[float, float],
    rules: Sequence[ForbiddenRule],
    bumper_radius_m: float = 0.0,
    *,
    margin_m: float = 0.25,
    accel_mps2: float = 3.5,
) -> tuple[float, float]:
    """Soft driver steering guard preventing commanded velocity from driving into active forbidden zones."""
    if not rules:
        return vel_cmd
    px, py = float(pos_xy[0]), float(pos_xy[1])
    vx, vy = float(vel_cmd[0]), float(vel_cmd[1])
    spd = hypot(vx, vy)
    eff_margin = max(float(margin_m), (spd * spd) / (2.0 * max(1.5, float(accel_mps2))) + 0.18)
    for test_name, _part_role, polys in rules:
        pad = (bumper_radius_m + eff_margin) if test_name == "PARTLY_IN" else eff_margin
        for plan, (x0, x1, y0, y1), _ in polys:
            if px < x0 - pad - 0.15 or px > x1 + pad + 0.15 or py < y0 - pad - 0.15 or py > y1 + pad + 0.15:
                continue
            inside = _pt_in_poly((px, py), plan)
            d, qx, qy = _nearest_poly_edge_point((px, py), plan)
            if not inside and d >= pad:
                continue
            if d > 1e-6:
                nx, ny = ((qx - px) / d, (qy - py) / d) if inside else ((px - qx) / d, (py - qy) / d)
            else:
                cx = 0.5 * (x0 + x1)
                nx, ny = (-1.0 if px < cx else 1.0), 0.0
            dot = vx * nx + vy * ny
            if inside:
                # Actively pull back toward the legal side of the boundary.
                if dot < 1.2:
                    vx += (1.2 - dot) * nx
                    vy += (1.2 - dot) * ny
            elif dot < 0.0:
                vx -= dot * nx
                vy -= dot * ny
    return (vx, vy)
