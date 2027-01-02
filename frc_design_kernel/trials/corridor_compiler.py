"""Season-neutral navigable corridor graph compiler and validator from field geometry.

Derives symmetric, obstacle-cleared waypoints, underpass ceiling portals,
ramp approach/crest/exit triples, and supply transit nodes directly from
``field_geometry`` (including duck-typed partial ``FakeField`` fixtures).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import hypot
from typing import Any

from game_model.geometry_types import GeometryKind
from game_model.vocab import Alliance

from .concept_geometry import PolygonObstacle, extract_polygon_obstacles, point_in_polygon, push_out_of_polygons_and_boundary
from .concept_season_env import derive_field_bounds_xy, extract_traversable_ramps
from .corridor_cache import compile_envelope, dist_pt_seg, min_distance_to_solid_polygons, seg_crosses_solid_polygons, segment_hits_box
from .corridor_nav import BotEnvelope, CeilingZone, CorridorGraph, NavEdge, NavNode, _zone_blocks_env, edge_allowed, node_allowed, segment_crosses_blocked_zone


@dataclass(frozen=True, slots=True)
class GraphValidationReport:
    """Connectivity, obstacle-clearance, and ramp-integrity report for a ``CorridorGraph``."""

    valid: bool
    node_count: int
    edge_count: int
    connected_pairs: int
    total_pairs: int
    disconnected_nodes: tuple[str, ...]
    blocked_edges: tuple[tuple[str, str, str], ...]
    ramp_issues: tuple[str, ...]


def _extract_ceiling_zones(field_geometry: Any) -> list[CeilingZone]:
    raw_boxes: list[tuple[str, float, float, float, float, float]] = []
    for it in getattr(field_geometry, "items", ()):
        if getattr(it, "kind", None) != GeometryKind.SHAPE or not str(getattr(it, "of", "")).startswith("zone.under-"):
            continue
        side = it.alliance.name.lower() if isinstance(getattr(it, "alliance", None), Alliance) else "shared"
        for pc in getattr(it, "pieces", ()):
            z1 = float(pc.band[1])
            if not (0.30 <= z1 <= 1.50) or len(pc.plan) < 3:
                continue
            xs, ys = [float(p[0]) for p in pc.plan], [float(p[1]) for p in pc.plan]
            raw_boxes.append((f"{it.of.split('.', 1)[-1]}-{side}-{it.copy}", min(xs), max(xs), min(ys), max(ys), z1))
    merged: list[tuple[str, float, float, float, float, float]] = []
    for bid, x0, x1, y0, y1, z1 in raw_boxes:
        hit = next((i for i, (mb, mx0, mx1, my0, my1, _) in enumerate(merged)
                    if mb == bid and not (x1 < mx0 - 0.15 or x0 > mx1 + 0.15 or y1 < my0 - 0.15 or y0 > my1 + 0.15)), None)
        if hit is None:
            merged.append((bid, x0, x1, y0, y1, z1))
        else:
            mb, mx0, mx1, my0, my1, mz1 = merged[hit]
            merged[hit] = (mb, min(mx0, x0), max(mx1, x1), min(my0, y0), max(my1, y1), min(mz1, z1))
    counts: dict[str, int] = {}
    zones: list[CeilingZone] = []
    for bid, x0, x1, y0, y1, z1 in merged:
        counts[bid] = counts.get(bid, 0) + 1
        zid = bid if counts[bid] == 1 else f"{bid}-{counts[bid]}"
        zones.append(CeilingZone(zid, round(x0, 4), round(x1, 4), round(y0, 4), round(y1, 4), round(z1, 4)))
    return zones


def _cluster_ramps(ramps: Sequence[Any]) -> list[tuple[float, float, float, float, float, float, float, float]]:
    clusters: list[list[float]] = []
    for ramp in ramps:
        xs, ys = [float(p[0]) for p in ramp.plan], [float(p[1]) for p in ramp.plan]
        rx0, rx1, ry0, ry1 = min(xs), max(xs), min(ys), max(ys)
        m = next((c for c in clusters if not (rx1 < c[0] - 0.25 or rx0 > c[1] + 0.25 or ry1 < c[2] - 0.25 or ry0 > c[3] + 0.25)), None)
        if m is None:
            clusters.append([rx0, rx1, ry0, ry1, float(ramp.height_m), float(ramp.slope_deg), float(ramp.min_clearance_m), float(ramp.speed_factor)])
        else:
            m[0], m[1], m[2], m[3] = min(m[0], rx0), max(m[1], rx1), min(m[2], ry0), max(m[3], ry1)
            m[4], m[5] = max(m[4], float(ramp.height_m)), max(m[5], float(ramp.slope_deg))
            m[6], m[7] = max(m[6], float(ramp.min_clearance_m)), min(m[7], float(ramp.speed_factor))
    return [tuple(c) for c in clusters]  # type: ignore[return-value]


def _inside_boundary(xy: tuple[float, float], boundary: Sequence[tuple[float, float]], margin: float) -> bool:
    if len(boundary) < 3:
        return True
    if not point_in_polygon(xy, boundary):
        return False
    n = len(boundary)
    return min(dist_pt_seg(xy[0], xy[1], boundary[i][0], boundary[i][1], boundary[(i + 1) % n][0], boundary[(i + 1) % n][1]) for i in range(n)) >= margin


def _point_clear(xy: tuple[float, float], polys: Sequence[PolygonObstacle], boundary: Sequence[tuple[float, float]], clear_m: float, z_high: float = 0.50) -> bool:
    return _inside_boundary(xy, boundary, clear_m) and min_distance_to_solid_polygons(xy, xy, polys, 0.02, z_high) >= clear_m


def _edge_clear(
    a_xy: tuple[float, float], b_xy: tuple[float, float], ground_polys: Sequence[PolygonObstacle],
    ceiling_zones: Sequence[CeilingZone], ramp_boxes: Sequence[tuple[float, float, float, float]],
    boundary: Sequence[tuple[float, float]], clear_m: float,
) -> bool:
    if len(boundary) >= 3 and not point_in_polygon((0.5 * (a_xy[0] + b_xy[0]), 0.5 * (a_xy[1] + b_xy[1])), boundary):
        return False
    if seg_crosses_solid_polygons(a_xy, b_xy, ground_polys, 0.02, 0.55, clear_m):
        return False
    if any(segment_hits_box(a_xy, b_xy, z.x_min_m, z.x_max_m, z.y_min_m, z.y_max_m) for z in ceiling_zones):
        return False
    return not any(segment_hits_box(a_xy, b_xy, rx0, rx1, ry0, ry1) for rx0, rx1, ry0, ry1 in ramp_boxes)


def _add_edge_unique(edges: list[NavEdge], seen: set[tuple[str, str]], u: str, v: str, **kwargs: Any) -> None:
    if u == v:
        return
    key = (u, v) if u < v else (v, u)
    if key not in seen:
        seen.add(key)
        edges.append(NavEdge(u, v, **kwargs))


def _add_ramp_triples(
    field_geometry: Any, ground_polys: Sequence[PolygonObstacle], grid_polys: Sequence[PolygonObstacle], boundary: Sequence[tuple[float, float]],
    nodes: dict[str, NavNode], edges: list[NavEdge], seen_edges: set[tuple[str, str]],
) -> tuple[list[tuple[float, float, float, float]], set[str]]:
    ramp_boxes: list[tuple[float, float, float, float]] = []
    crests: set[str] = set()
    for r_idx, (rx0, rx1, ry0, ry1, _rh, slope_deg, min_clr, raw_sf) in enumerate(_cluster_ramps(extract_traversable_ramps(field_geometry))):
        mx, my = 0.5 * (rx0 + rx1), 0.5 * (ry0 + ry1)
        x_axis = (rx1 - rx0) <= (ry1 - ry0)
        a_raw, c_raw, b_raw = ((rx0 - 0.55, my), (mx, my), (rx1 + 0.55, my)) if x_axis else ((mx, ry0 - 0.55), (mx, my), (mx, ry1 + 0.55))
        a_xy, _ = push_out_of_polygons_and_boundary(a_raw, 0.40, 0.02, 0.55, ground_polys, boundary)
        b_xy, _ = push_out_of_polygons_and_boundary(b_raw, 0.40, 0.02, 0.55, ground_polys, boundary)
        ends_clear = (a_xy[0] < rx0 - 0.15 and b_xy[0] > rx1 + 0.15) if x_axis else (a_xy[1] < ry0 - 0.15 and b_xy[1] > ry1 + 0.15)
        if (
            not ends_clear
            or not _point_clear(c_raw, grid_polys, boundary, 0.25, z_high=1.15)
            or not _point_clear(a_xy, ground_polys, boundary, 0.30)
            or not _point_clear(b_xy, ground_polys, boundary, 0.30)
            or seg_crosses_solid_polygons(a_xy, c_raw, ground_polys, 0.02, 0.55, 0.22)
            or seg_crosses_solid_polygons(c_raw, b_xy, ground_polys, 0.02, 0.55, 0.22)
        ):
            continue
        na, nc, nb = f"ramp_{r_idx}_a", f"ramp_{r_idx}_crest", f"ramp_{r_idx}_b"
        nodes[na] = NavNode(na, round(a_xy[0], 3), round(a_xy[1], 3), region="ramp")
        nodes[nc] = NavNode(nc, round(c_raw[0], 3), round(c_raw[1], 3), region="ramp", min_clearance_m=round(min_clr, 4))
        nodes[nb] = NavNode(nb, round(b_xy[0], 3), round(b_xy[1], 3), region="ramp")
        crests.add(nc)
        sf = round(min(raw_sf, max(0.38, 1.0 - 0.03 * slope_deg)), 3)
        tag = f"ramp-{r_idx + 1}"
        _add_edge_unique(edges, seen_edges, na, nc, min_clearance_m=round(min_clr, 4), grade_deg=round(slope_deg, 2), speed_factor=sf, tag=tag)
        _add_edge_unique(edges, seen_edges, nc, nb, min_clearance_m=round(min_clr, 4), grade_deg=round(slope_deg, 2), speed_factor=sf, tag=tag)
        ramp_boxes.append((rx0, rx1, ry0, ry1))
    return ramp_boxes, crests


def _add_ceiling_portals(
    ceiling_zones: Sequence[CeilingZone], ground_polys: Sequence[PolygonObstacle], boundary: Sequence[tuple[float, float]],
    nodes: dict[str, NavNode], edges: list[NavEdge], seen_edges: set[tuple[str, str]],
) -> None:
    for z_idx, zone in enumerate(ceiling_zones):
        sx, sy = zone.x_max_m - zone.x_min_m, zone.y_max_m - zone.y_min_m
        if sx > 3.2 and sy > 3.2:
            continue
        mx, my = 0.5 * (zone.x_min_m + zone.x_max_m), 0.5 * (zone.y_min_m + zone.y_max_m)
        a_raw, b_raw = ((zone.x_min_m - 0.50, my), (zone.x_max_m + 0.50, my)) if sx <= sy else ((mx, zone.y_min_m - 0.50), (mx, zone.y_max_m + 0.50))
        a_xy, _ = push_out_of_polygons_and_boundary(a_raw, 0.40, 0.02, 0.55, ground_polys, boundary)
        b_xy, _ = push_out_of_polygons_and_boundary(b_raw, 0.40, 0.02, 0.55, ground_polys, boundary)
        if not _point_clear(a_xy, ground_polys, boundary, 0.28) or not _point_clear(b_xy, ground_polys, boundary, 0.28):
            continue
        na, nb = f"pass_{z_idx}_a", f"pass_{z_idx}_b"
        nodes[na] = NavNode(na, round(a_xy[0], 3), round(a_xy[1], 3), region="passage")
        nodes[nb] = NavNode(nb, round(b_xy[0], 3), round(b_xy[1], 3), region="passage")
        _add_edge_unique(edges, seen_edges, na, nb, max_height_m=zone.max_height_m, max_width_m=zone.max_width_m, tag=zone.zone_id)


def _repair_connectivity(
    nodes: dict[str, NavNode], edges: list[NavEdge], seen: set[tuple[str, str]], protected_nodes: set[str],
    ground_polys: Sequence[PolygonObstacle], ceiling_zones: Sequence[CeilingZone],
    ramp_boxes: Sequence[tuple[float, float, float, float]], boundary: Sequence[tuple[float, float]], clear_m: float,
) -> None:
    adj: dict[str, set[str]] = {nid: set() for nid in nodes}
    for e in edges:
        adj[e.from_id].add(e.to_id)
        if e.bidirectional:
            adj[e.to_id].add(e.from_id)

    def _components() -> list[list[str]]:
        vis, comps = set(), []
        for nid in sorted(nodes):
            if nid in vis:
                continue
            comp, stack = [], [nid]
            vis.add(nid)
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for nxt in adj[cur]:
                    if nxt not in vis:
                        vis.add(nxt)
                        stack.append(nxt)
            comps.append(comp)
        return comps

    for _ in range(len(nodes)):
        comps = sorted(_components(), key=lambda c: (-len(c), c[0]))
        if len(comps) <= 1:
            break
        pairs = sorted(
            (hypot(nodes[u].x_m - nodes[v].x_m, nodes[u].y_m - nodes[v].y_m), u, v)
            for a_i in range(len(comps))
            for b_i in range(a_i + 1, len(comps))
            for u in comps[a_i] if u not in protected_nodes
            for v in comps[b_i] if v not in protected_nodes
        )
        added = False
        for _, u, v in pairs:
            if _edge_clear((nodes[u].x_m, nodes[u].y_m), (nodes[v].x_m, nodes[v].y_m), ground_polys, ceiling_zones, ramp_boxes, boundary, clear_m):
                _add_edge_unique(edges, seen, u, v)
                adj[u].add(v)
                adj[v].add(u)
                added = True
                break
        if not added:
            break


def compile_field_graph(
    field_geometry: Any,
    *,
    clearance_m: float = 0.04,
    include_ramps: bool = True,
    include_ceilings: bool = True,
    supplies: Sequence[Any] = (),
    bot_width_m: float = 0.80,
) -> CorridorGraph:
    """Compile a symmetric, obstacle-free ``CorridorGraph`` directly from ``field_geometry``."""
    min_x, max_x, min_y, max_y = derive_field_bounds_xy(field_geometry)
    cx, cy = 0.5 * (min_x + max_x), 0.5 * (min_y + max_y)
    span_x, span_y = max(1.0, max_x - min_x), max(1.0, max_y - min_y)
    half_x = 0.5 * span_x
    raw_b = tuple((float(p[0]), float(p[1])) for p in getattr(field_geometry, "boundary", ())) if field_geometry is not None else ()
    boundary = raw_b if len(raw_b) >= 3 else ((min_x, min_y), (max_x, min_y), (max_x, max_y), (min_x, max_y))
    polygons = extract_polygon_obstacles(field_geometry) if field_geometry is not None else ()
    ground_polys = tuple(p for p in polygons if p.z0 <= 0.35)
    grid_polys = tuple(p for p in polygons if p.z0 <= 1.15)
    ceiling_zones = tuple(_extract_ceiling_zones(field_geometry)) if (field_geometry is not None and include_ceilings) else ()
    node_clear = max(0.32, 0.42 * bot_width_m + clearance_m)
    edge_clear = max(0.26, 0.34 * bot_width_m + clearance_m)
    nodes: dict[str, NavNode] = {}
    edges: list[NavEdge] = []
    seen_edges: set[tuple[str, str]] = set()
    ramp_boxes, protected = _add_ramp_triples(field_geometry, ground_polys, grid_polys, boundary, nodes, edges, seen_edges) if (field_geometry is not None and include_ramps) else ([], set())
    _add_ceiling_portals(ceiling_zones, ground_polys, boundary, nodes, edges, seen_edges)

    nx = max(3, min(7, int(round(span_x / 2.3)) + 1))
    ny = max(3, min(5, int(round(span_y / 1.8)) + 1))
    inset = max(0.62, node_clear + 0.12)
    x_vals = [min_x + inset + i * max(0.2, span_x - 2.0 * inset) / max(1, nx - 1) for i in range(nx)]
    y_vals = [min_y + inset + j * max(0.2, span_y - 2.0 * inset) / max(1, ny - 1) for j in range(ny)]
    grid_ids: dict[tuple[int, int], str] = {}
    for ix, gx in enumerate(x_vals):
        for iy, gy in enumerate(y_vals):
            pt = (round(gx, 3), round(gy, 3))
            if any(z.x_min_m - 0.25 <= pt[0] <= z.x_max_m + 0.25 and z.y_min_m - 0.25 <= pt[1] <= z.y_max_m + 0.25 for z in ceiling_zones):
                continue
            if any(rx0 - 0.25 <= pt[0] <= rx1 + 0.25 and ry0 - 0.25 <= pt[1] <= ry1 + 0.25 for rx0, rx1, ry0, ry1 in ramp_boxes):
                continue
            if any(hypot(pt[0] - n.x_m, pt[1] - n.y_m) < 0.20 for n in nodes.values()):
                continue
            chosen: tuple[float, float] | None = pt if _point_clear(pt, grid_polys, boundary, node_clear, z_high=1.15) else None
            if chosen is None:
                nudged, _ = push_out_of_polygons_and_boundary(pt, node_clear, 0.02, 1.15, grid_polys, boundary)
                nudged = (round(nudged[0], 3), round(nudged[1], 3))
                if (
                    hypot(nudged[0] - pt[0], nudged[1] - pt[1]) <= 0.55
                    and not any(z.x_min_m - 0.25 <= nudged[0] <= z.x_max_m + 0.25 and z.y_min_m - 0.25 <= nudged[1] <= z.y_max_m + 0.25 for z in ceiling_zones)
                    and not any(rx0 - 0.25 <= nudged[0] <= rx1 + 0.25 and ry0 - 0.25 <= nudged[1] <= ry1 + 0.25 for rx0, rx1, ry0, ry1 in ramp_boxes)
                    and all(hypot(nudged[0] - n.x_m, nudged[1] - n.y_m) >= 0.35 for n in nodes.values())
                    and _point_clear(nudged, grid_polys, boundary, node_clear, z_high=1.15)
                ):
                    chosen = nudged
            if chosen is not None:
                reg = "west" if chosen[0] < cx - 0.18 * half_x else ("east" if chosen[0] > cx + 0.18 * half_x else "center")
                nodes[f"g_{ix}_{iy}"] = NavNode(f"g_{ix}_{iy}", chosen[0], chosen[1], region=reg)
                grid_ids[(ix, iy)] = f"g_{ix}_{iy}"

    for (ix, iy), u in grid_ids.items():
        for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
            v = grid_ids.get((ix + dx, iy + dy))
            if v and _edge_clear((nodes[u].x_m, nodes[u].y_m), (nodes[v].x_m, nodes[v].y_m), ground_polys, ceiling_zones, ramp_boxes, boundary, edge_clear):
                _add_edge_unique(edges, seen_edges, u, v)

    for s_idx, sup in enumerate(supplies):
        slot_drops = getattr(sup, "slot_drops_xy", ())
        sx, sy = (sum(float(p[0]) for p in slot_drops) / len(slot_drops), sum(float(p[1]) for p in slot_drops) / len(slot_drops)) if slot_drops else (float(getattr(sup, "drop_xyz", (cx, cy, 0.0))[0]), float(getattr(sup, "drop_xyz", (cx, cy, 0.0))[1]))
        dxc, dyc = cx - sx, cy - sy
        dnc = hypot(dxc, dyc) or 1.0
        wp, _ = push_out_of_polygons_and_boundary((sx + (dxc / dnc) * 0.55, sy + (dyc / dnc) * 0.55), 0.42, 0.02, 0.55, ground_polys, boundary)
        nodes[f"supply_{s_idx + 1}"] = NavNode(f"supply_{s_idx + 1}", round(wp[0], 3), round(wp[1], 3), region="supply")

    pool = [nid for nid in nodes if nid not in protected]
    for pid in [nid for nid in nodes if nid not in grid_ids and nid not in protected]:
        cands = sorted((hypot(nodes[pid].x_m - nodes[q].x_m, nodes[pid].y_m - nodes[q].y_m), q) for q in pool if q != pid)
        linked = 0
        for _, q in cands:
            if _edge_clear((nodes[pid].x_m, nodes[pid].y_m), (nodes[q].x_m, nodes[q].y_m), ground_polys, ceiling_zones, ramp_boxes, boundary, edge_clear):
                _add_edge_unique(edges, seen_edges, pid, q)
                linked += 1
                if linked >= 3:
                    break
    _repair_connectivity(nodes, edges, seen_edges, protected, ground_polys, ceiling_zones, ramp_boxes, boundary, min(edge_clear, 0.26 * bot_width_m + clearance_m))
    return CorridorGraph(nodes, edges, ceiling_zones=ceiling_zones, solid_polygons=polygons)


def validate_corridor_graph(graph: CorridorGraph, env: BotEnvelope, *, margin_m: float = 0.02) -> GraphValidationReport:
    """Validate node/edge clearance, component connectivity, and ramp slowdown contracts."""
    blocked_edges: list[tuple[str, str, str]] = []
    ramp_issues: list[str] = []
    ground_polys = tuple(p for p in graph.solid_polygons if p.z0 <= 0.35)
    for edge in graph.edges:
        axy = (graph.points[edge.from_id].x_m, graph.points[edge.from_id].y_m)
        bxy = (graph.points[edge.to_id].x_m, graph.points[edge.to_id].y_m)
        if ground_polys and seg_crosses_solid_polygons(axy, bxy, ground_polys, max(0.02, env.clearance_m), env.upright_height_m + margin_m, 0.26 * env.width_m):
            blocked_edges.append((edge.from_id, edge.to_id, "obstacle_blocked"))
        if edge.max_height_m is None and graph.ceiling_zones:
            hit_z, why_z = segment_crosses_blocked_zone(axy, bxy, graph.ceiling_zones, env, margin_m=margin_m)
            if hit_z:
                blocked_edges.append((edge.from_id, edge.to_id, why_z))
        if (edge.grade_deg >= 5.0 or "ramp" in (edge.tag or "").lower()) and edge.speed_factor >= 0.999:
            ramp_issues.append(f"{edge.from_id}->{edge.to_id}: missing ramp speed_factor slowdown")
        if (edge.grade_deg >= 5.0 or "ramp" in (edge.tag or "").lower()) and ground_polys and min_distance_to_solid_polygons(axy, bxy, ground_polys, 0.02, 0.45) < 0.18:
            ramp_issues.append(f"{edge.from_id}->{edge.to_id}: ramp edge obstructed by ground obstacle")

    raw_adj: dict[str, list[tuple[str, NavEdge, float]]] = {k: [] for k in graph.points}
    for edge in graph.edges:
        a, b = graph.points[edge.from_id], graph.points[edge.to_id]
        dist = hypot(b.x_m - a.x_m, b.y_m - a.y_m)
        raw_adj[edge.from_id].append((edge.to_id, edge, dist))
        if edge.bidirectional:
            raw_adj[edge.to_id].append((edge.from_id, edge, dist))
    compiled = compile_envelope(
        graph.points, raw_adj, graph.ceiling_zones, env, margin_m,
        node_allowed_fn=node_allowed, edge_allowed_fn=edge_allowed,
        zone_blocks_fn=_zone_blocks_env, seg_crosses_fn=segment_crosses_blocked_zone, solid_polygons=graph.solid_polygons,
    )
    allowed = sorted(compiled.allowed_nodes)
    undir: dict[str, set[str]] = {k: set() for k in allowed}
    for u in allowed:
        for v, _, _, _ in compiled.adj.get(u, ()):
            if v in undir:
                undir[u].add(v)
                undir[v].add(u)

    def _find_comps(subset: Sequence[str]) -> list[list[str]]:
        ss, vis, out = set(subset), set(), []
        for start in subset:
            if start in vis:
                continue
            comp, stack = [], [start]
            vis.add(start)
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for nxt in undir[cur]:
                    if nxt in ss and nxt not in vis:
                        vis.add(nxt)
                        stack.append(nxt)
            out.append(comp)
        out.sort(key=lambda c: (-len(c), c[0]))
        return out

    split_cx = _full_width_divider_x(graph, env)
    if split_cx is not None:
        halves = [
            [n for n in allowed if graph.points[n].x_m < split_cx],
            [n for n in allowed if graph.points[n].x_m > split_cx],
        ]
        disconnected_list: list[str] = []
        connected_pairs = 0
        total_pairs = 0
        for half in halves:
            if not half:
                continue
            h_comps = _find_comps(half)
            connected_pairs += sum(len(c) * (len(c) - 1) // 2 for c in h_comps)
            total_pairs += len(half) * (len(half) - 1) // 2
            if len(h_comps) > 1:
                disconnected_list.extend(nid for c in h_comps[1:] for nid in c)
        disconnected = tuple(sorted(disconnected_list))
    else:
        comps = _find_comps(allowed)
        connected_pairs = sum(len(c) * (len(c) - 1) // 2 for c in comps)
        total_pairs = len(allowed) * (len(allowed) - 1) // 2
        disconnected = tuple(sorted(nid for c in comps[1:] for nid in c)) if len(comps) > 1 else ()
    valid = len(allowed) > 0 and len(disconnected) == 0 and not any(r == "obstacle_blocked" for _, _, r in blocked_edges) and not ramp_issues
    return GraphValidationReport(valid, len(graph.points), len(graph.edges), connected_pairs, total_pairs, disconnected, tuple(blocked_edges), tuple(ramp_issues))


def _full_width_divider_x(graph: CorridorGraph, env: BotEnvelope) -> float | None:
    """Return divider X coordinate when a solid central barrier spans >= 88% of field width."""
    if not graph.solid_polygons or not graph.points:
        return None
    xs = [n.x_m for n in graph.points.values()]
    ys = [n.y_m for n in graph.points.values()]
    if len(xs) < 2 or len(ys) < 2:
        return None
    cx = 0.5 * (min(xs) + max(xs))
    span_x = max(1.0, max(xs) - min(xs))
    span_y = max(1.0, max(ys) - min(ys))
    for obs in graph.solid_polygons:
        if obs.z0 > 0.05 or obs.z1 < env.clearance_m + 0.02:
            continue
        ox0, ox1, oy0, oy1 = obs.bbox
        obs_span_x, obs_span_y = ox1 - ox0, oy1 - oy0
        if obs_span_x >= 0.35 * span_x:
            continue
        if ox0 <= cx <= ox1 and obs_span_y >= 0.88 * span_y and oy0 <= min(ys) + 0.25 and oy1 >= max(ys) - 0.25:
            return 0.5 * (ox0 + ox1)
    return None


def corridor_graph_to_dict(graph: CorridorGraph) -> dict[str, Any]:
    """Serialize a ``CorridorGraph`` to the standard declarative JSON mapping."""
    return {
        "nodes": [
            {"id": n.node_id, "x_m": n.x_m, "y_m": n.y_m, "region": n.region,
             **({"max_height_m": n.max_height_m} if n.max_height_m is not None else {}),
             **({"min_clearance_m": n.min_clearance_m} if n.min_clearance_m > 0.0 else {}),
             **({"max_width_m": n.max_width_m} if n.max_width_m is not None else {})}
            for n in graph.points.values()
        ],
        "edges": [
            {"from": e.from_id, "to": e.to_id,
             **({"max_height_m": e.max_height_m} if e.max_height_m is not None else {}),
             **({"min_clearance_m": e.min_clearance_m} if e.min_clearance_m > 0.0 else {}),
             **({"max_width_m": e.max_width_m} if e.max_width_m is not None else {}),
             **({"grade_deg": e.grade_deg} if e.grade_deg > 0.0 else {}),
             **({"speed_factor": e.speed_factor} if e.speed_factor < 0.999 else {}),
             **({"bidirectional": e.bidirectional} if not e.bidirectional else {}),
             **({"tag": e.tag} if e.tag else {})}
            for e in graph.edges
        ],
        "ceiling_zones": [
            {"id": z.zone_id, "x_min_m": z.x_min_m, "x_max_m": z.x_max_m, "y_min_m": z.y_min_m, "y_max_m": z.y_max_m,
             "max_height_m": z.max_height_m, **({"max_width_m": z.max_width_m} if z.max_width_m is not None else {})}
            for z in graph.ceiling_zones
        ],
    }
