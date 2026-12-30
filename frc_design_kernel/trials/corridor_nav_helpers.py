"""Waypoint-advance, smooth-cornering, refusal-diagnosis, and loader helpers for ``corridor_nav``."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from math import hypot

from .corridor_cache import dist_pt_seg


def advance_waypoints(
    pos_xy: tuple[float, float],
    waypoints: Sequence[tuple[float, float]],
    *,
    advance_radius_m: float = 0.40,
    past_radius_m: float | None = 0.85,
    blocked_fn: Callable[[tuple[float, float], tuple[float, float]], bool] | None = None,
) -> list[tuple[float, float]]:
    """Advance past reached or overshot corner waypoints without cutting through blocked geometry."""
    wps = list(waypoints)
    px, py = float(pos_xy[0]), float(pos_xy[1])
    while len(wps) >= 2:
        x0, y0 = wps[0]
        x1, y1 = wps[1]
        sx, sy = x1 - x0, y1 - y0
        if hypot(sx, sy) < 0.08:
            wps.pop(0)
            continue
        d0 = hypot(x0 - px, y0 - py)
        passed_line = sx * (px - x0) + sy * (py - y0) > 0.0
        within_past = past_radius_m is None or d0 <= past_radius_m
        if (advance_radius_m > 0.0 and d0 < advance_radius_m) or (passed_line and within_past):
            if blocked_fn is not None and blocked_fn((px, py), (x1, y1)):
                break
            wps.pop(0)
        else:
            break
    return wps


def preserve_forward_path(
    prev_goal_id: str | None,
    new_goal_id: str | None,
    prev_path: Sequence[tuple[float, float]],
    new_path: Sequence[tuple[float, float]],
    *,
    force_replan: bool = False,
    tol_m: float = 0.15,
) -> list[tuple[float, float]]:
    """Keep ``prev_path`` when a routine replan merely re-prepends an earlier anchor behind the robot."""
    if force_replan or not prev_goal_id or prev_goal_id != new_goal_id or not prev_path or len(new_path) < 2:
        return list(new_path)
    p0 = prev_path[0]
    for wp in new_path[1:]:
        if hypot(wp[0] - p0[0], wp[1] - p0[1]) <= tol_m:
            return list(prev_path)
    return list(new_path)


def diagnose_graph_refusals(
    edges: Sequence,
    ceiling_zones: Sequence,
    env,
    margin_m: float,
    *,
    edge_allowed_fn,
    zone_blocks_fn,
) -> list[dict]:
    """List every corridor edge and ceiling zone refused for ``env`` at ``margin_m``."""
    out: list[dict] = []
    seen_edges: set[tuple[str, str]] = set()
    for edge in edges:
        key = tuple(sorted((edge.from_id, edge.to_id))) if edge.bidirectional else (edge.from_id, edge.to_id)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        ok, why = edge_allowed_fn(edge, env, margin_m=margin_m)
        if not ok:
            dim_val = env.upright_height_m if why == "height_blocked" else (
                env.width_m if why == "width_blocked" else (env.clearance_m if why == "clearance_blocked" else env.max_grade_deg)
            )
            lim_val = edge.max_height_m if why == "height_blocked" else (
                edge.max_width_m if why == "width_blocked" else (edge.min_clearance_m if why == "clearance_blocked" else edge.grade_deg)
            )
            out.append({
                "kind": "edge", "id": f"{edge.from_id}->{edge.to_id}", "tag": edge.tag, "reason": why,
                "robotM": round(float(dim_val), 4), "marginM": round(float(margin_m), 4), "limitM": round(float(lim_val), 4),
            })
    for zone in ceiling_zones:
        why = zone_blocks_fn(zone, env, margin_m)
        if why is not None:
            dim_val = env.upright_height_m if why == "ceiling_zone_blocked" else env.width_m
            lim_val = zone.max_height_m if why == "ceiling_zone_blocked" else zone.max_width_m
            out.append({
                "kind": "ceiling_zone", "id": zone.zone_id, "tag": zone.zone_id, "reason": why,
                "robotM": round(float(dim_val), 4), "marginM": round(float(margin_m), 4), "limitM": round(float(lim_val), 4),
            })
    return out


def classify_graph_pose_tags(
    points: Mapping, edges: Sequence, ceiling_zones: Sequence, xy: tuple[float, float], radius_m: float = 0.55,
) -> tuple[str, ...]:
    """Return active edge tags and ceiling-zone ids occupied by ``xy``."""
    x, y = xy
    found: list[str] = []
    for zone in ceiling_zones:
        if zone.x_min_m <= x <= zone.x_max_m and zone.y_min_m <= y <= zone.y_max_m:
            if zone.zone_id not in found:
                found.append(zone.zone_id)
    for edge in edges:
        if not edge.tag or edge.tag in found:
            continue
        a, b = points[edge.from_id], points[edge.to_id]
        if dist_pt_seg(x, y, a.x_m, a.y_m, b.x_m, b.y_m) <= radius_m:
            found.append(edge.tag)
    return tuple(found)


def graph_speed_factor_at(
    points: Mapping, edges: Sequence, xy: tuple[float, float], env, edge_allowed_fn, margin_m: float = 0.02, tol_m: float = 0.55,
) -> float:
    """Return the active corridor speed factor at ``xy`` (minimum across nearby allowed edges)."""
    px, py = xy
    factor = 1.0
    for edge in edges:
        if edge.speed_factor >= 0.999:
            continue
        if env is not None and not edge_allowed_fn(edge, env, margin_m=margin_m)[0]:
            continue
        a, b = points[edge.from_id], points[edge.to_id]
        if dist_pt_seg(px, py, a.x_m, a.y_m, b.x_m, b.y_m) <= tol_m:
            factor = min(factor, float(edge.speed_factor))
    return factor


def parse_corridor_graph_spec(value: Mapping, node_cls, edge_cls, zone_cls, graph_cls):
    """Build a ``CorridorGraph`` from a declarative JSON mapping."""
    if not isinstance(value, Mapping):
        raise ValueError("corridor graph specification must be a mapping")
    points = {}
    for row in value.get("nodes", ()):
        node = node_cls(
            node_id=str(row["id"]),
            x_m=float(row["x_m"]),
            y_m=float(row["y_m"]),
            region=str(row.get("region", "")),
            max_height_m=float(row["max_height_m"]) if row.get("max_height_m") is not None else None,
            min_clearance_m=float(row.get("min_clearance_m", 0.0)),
            max_width_m=float(row["max_width_m"]) if row.get("max_width_m") is not None else None,
        )
        points[node.node_id] = node
    edges = [
        edge_cls(
            from_id=str(row["from"]),
            to_id=str(row["to"]),
            max_height_m=float(row["max_height_m"]) if row.get("max_height_m") is not None else None,
            min_clearance_m=float(row.get("min_clearance_m", 0.0)),
            max_width_m=float(row["max_width_m"]) if row.get("max_width_m") is not None else None,
            grade_deg=float(row.get("grade_deg", 0.0)),
            speed_factor=float(row.get("speed_factor", 1.0)),
            bidirectional=bool(row.get("bidirectional", True)),
            tag=str(row.get("tag", "")),
        )
        for row in value.get("edges", ())
    ]
    zones = [
        zone_cls(
            zone_id=str(row["id"]),
            x_min_m=float(row["x_min_m"]),
            x_max_m=float(row["x_max_m"]),
            y_min_m=float(row["y_min_m"]),
            y_max_m=float(row["y_max_m"]),
            max_height_m=float(row["max_height_m"]),
            max_width_m=float(row["max_width_m"]) if row.get("max_width_m") is not None else None,
        )
        for row in value.get("ceiling_zones", ())
    ]
    return graph_cls(points, edges, ceiling_zones=zones)
