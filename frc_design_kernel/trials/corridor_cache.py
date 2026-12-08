"""Compiled envelope and single-source Dijkstra cache helpers for ``CorridorGraph``.

Pure standard library with zero imports from ``corridor_nav`` so the module graph stays acyclic.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import heapq
from typing import Any


@dataclass(frozen=True, slots=True)
class CompiledEnvelope:
    """Envelope-filtered static graph tables precomputed once per ``(env, margin_m)``."""

    allowed_nodes: frozenset[str]
    allowed_node_list: tuple[Any, ...]
    adj: dict[str, tuple[tuple[str, float, float, str], ...]]
    static_refusals: dict[str, frozenset[str]]
    blocking_zones: tuple[tuple[Any, str], ...]


def compile_envelope(
    points: Mapping[str, Any],
    raw_adj: Mapping[str, Sequence[tuple[str, Any, float]]],
    ceiling_zones: Sequence[Any],
    env: Any,
    margin_m: float,
    *,
    node_allowed_fn,
    edge_allowed_fn,
    zone_blocks_fn,
    seg_crosses_fn,
) -> CompiledEnvelope:
    """Compile allowed nodes, allowed edges with base travel times, and static refusal reasons."""
    blocking_zones = tuple(
        (z, why) for z in ceiling_zones if (why := zone_blocks_fn(z, env, margin_m)) is not None
    )
    blocking_only = tuple(z for z, _ in blocking_zones)
    allowed_list: list[Any] = []
    node_why: dict[str, str] = {}
    for key, pt in points.items():
        ok, why = node_allowed_fn(pt, env, margin_m=margin_m)
        if ok:
            allowed_list.append(pt)
        else:
            node_why[key] = why
    allowed_nodes = frozenset(pt.node_id for pt in allowed_list)

    adj: dict[str, tuple[tuple[str, float, float, str], ...]] = {}
    static_refusals: dict[str, frozenset[str]] = {}
    speed = env.speed_mps
    for cur, entries in raw_adj.items():
        if cur not in allowed_nodes:
            adj[cur] = ()
            static_refusals[cur] = frozenset()
            continue
        cur_pt = points[cur]
        cur_xy = (cur_pt.x_m, cur_pt.y_m)
        out_edges: list[tuple[str, float, float, str]] = []
        refusals: set[str] = set()
        for nxt, edge, seg_m in entries:
            if nxt not in allowed_nodes:
                refusals.add(node_why[nxt])
                continue
            ok_e, why_e = edge_allowed_fn(edge, env, margin_m=margin_m)
            if not ok_e:
                refusals.add(why_e)
                continue
            if blocking_only:
                nxt_pt = points[nxt]
                hit_z, why_z = seg_crosses_fn(cur_xy, (nxt_pt.x_m, nxt_pt.y_m), blocking_only, env, margin_m=margin_m)
                if hit_z:
                    refusals.add(why_z)
                    continue
            out_edges.append((nxt, seg_m / (speed * edge.speed_factor), seg_m, edge.tag))
        adj[cur] = tuple(out_edges)
        static_refusals[cur] = frozenset(refusals)
    return CompiledEnvelope(allowed_nodes, tuple(allowed_list), adj, static_refusals, blocking_zones)


def solve_single_source(
    compiled: CompiledEnvelope,
    start_id: str,
    blocked_set: frozenset[str],
    edge_penalties_s: Mapping[tuple[str, str], float] | None,
) -> tuple[dict[str, float], dict[str, float], dict[str, tuple[str, str]], frozenset[str]]:
    """Run single-source Dijkstra from ``start_id`` over ``compiled.adj``."""
    best_time: dict[str, float] = {start_id: 0.0}
    best_dist: dict[str, float] = {start_id: 0.0}
    parent: dict[str, tuple[str, str]] = {}
    reasons: set[str] = set()
    heap: list[tuple[float, str]] = [(0.0, start_id)]
    adj = compiled.adj
    static_ref = compiled.static_refusals
    has_blocked = bool(blocked_set)
    has_pen = bool(edge_penalties_s)

    while heap:
        cost_s, cur = heapq.heappop(heap)
        if cost_s > best_time.get(cur, float("inf")) + 1e-12:
            continue
        if static_ref[cur]:
            reasons.update(static_ref[cur])
        cur_dist = best_dist[cur]
        for nxt, base_s, seg_m, tag in adj[cur]:
            if has_blocked and nxt in blocked_set:
                reasons.add("point_blocked")
                continue
            if has_pen:
                extra_s = float(edge_penalties_s.get((cur, nxt), 0.0))
                if extra_s >= 1e6:
                    reasons.add("traffic_blocked")
                    continue
                cand_s = cost_s + base_s + extra_s
            else:
                cand_s = cost_s + base_s
            if cand_s + 1e-12 < best_time.get(nxt, float("inf")):
                best_time[nxt] = cand_s
                best_dist[nxt] = cur_dist + seg_m
                parent[nxt] = (cur, tag)
                heapq.heappush(heap, (cand_s, nxt))

    return best_time, best_dist, parent, frozenset(reasons)
