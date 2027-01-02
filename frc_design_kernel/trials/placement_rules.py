"""Season-neutral placement, grouping, multi-tier, stacking, and helper-achievement rule discovery.

Walks native ``game_model`` ``ThingKind.GROUPING`` members, ``part_of`` hierarchies, and
referenced ``Actor.PIECE`` helper ``Achievement`` conditions to drive target discovery and
``PlacementLedger`` state assertions without hardcoding any season, piece, or field name.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from numbers import Real
import re
from typing import Any

from game_model.field import Piece, Thing, Zone
from game_model.scoring import (
    Achievement,
    AnyOf,
    Award,
    InState,
    InZone,
    Measured,
    Observed,
    PiecePassage,
    Touches,
    unwrap,
)
from game_model.vocab import Actor, Nature, ThingKind

_LEVEL_RE = re.compile(r"level-(\d+)\b")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_WALL_TOKENS = ("alliance-wall", "guardrail", "perimeter", "wall")


def slugify_piece_token(name: str) -> str:
    """Normalize a piece id or display term into a lowercase hyphenated slug."""
    raw = str(name or "").strip().lower().removeprefix("piece.")
    return _NON_ALNUM_RE.sub("-", raw).strip("-")


def build_piece_alias_map(season: Any) -> dict[str, str]:
    """Map slugified ``Piece.id`` and ``Piece.term`` tokens to canonical ``Piece.id``."""
    out: dict[str, str] = {}
    if season is None or not hasattr(season, "of_type"):
        return out
    for pc in season.of_type(Piece):
        out[slugify_piece_token(pc.id)] = pc.id
        term = getattr(pc, "term", None)
        if isinstance(term, str) and term.strip():
            out[slugify_piece_token(term)] = pc.id
    return out


def canonical_piece_id(token: str, alias_map: dict[str, str] | None = None) -> str:
    """Resolve a piece id or slugified term to its canonical ``Piece.id`` when known."""
    if not token:
        return ""
    slug = slugify_piece_token(token)
    if alias_map and slug in alias_map:
        return alias_map[slug]
    return token if str(token).startswith("piece.") else (f"piece.{slug}" if slug else "")


def is_opening_period_award(aw: Any) -> bool:
    """Return True for opening-only bonuses (end <= 20 s) lacking a direct climb ``Touches``."""
    during = tuple(getattr(aw, "during", ()) or ())
    if not during:
        return False
    ends: list[float] = []
    for p in during:
        end_q = getattr(unwrap(p), "end", None)
        if not hasattr(end_q, "si"):
            return False
        ends.append(float(end_q.si))
    if not (ends and all(e <= 20.0 for e in ends)):
        return False
    ach = unwrap(getattr(aw, "achievement", None))
    obs = getattr(ach, "test", None)
    if isinstance(obs, Observed) and any(isinstance(c, Touches) and c.touching for c in obs.conditions):
        return False
    return True


def is_perimeter_wall_id(thing_id: str) -> bool:
    """Return True when ``thing_id`` identifies a field perimeter wall or guardrail."""
    low = str(thing_id or "").lower()
    return any(tok in low for tok in _WALL_TOKENS)


def expand_thing_ids(row: Any, seen: set[str] | None = None) -> set[str]:
    """Expand ``Thing`` and nested ``ThingKind.GROUPING`` ``members`` into member ``Thing`` ids."""
    out = set() if seen is None else seen
    u = unwrap(row)
    if not isinstance(u, Thing) or u.id in out:
        return out
    out.add(u.id)
    if u.kind is ThingKind.GROUPING:
        for mem in getattr(u, "members", ()) or ():
            expand_thing_ids(mem, out)
    return out


def expand_descendant_thing_ids(season: Any, seed_ids: Iterable[str]) -> set[str]:
    """Expand ``Thing`` ids across both ``ThingKind.GROUPING`` ``members`` and ``part_of`` children."""
    out: set[str] = set()
    if season is None or not hasattr(season, "of_type"):
        return set(seed_ids)
    children: dict[str, list[str]] = {}
    members: dict[str, list[str]] = {}
    for th in season.of_type(Thing):
        if th.kind is ThingKind.GROUPING:
            for mem in getattr(th, "members", ()) or ():
                mu = unwrap(mem)
                if isinstance(mu, Thing):
                    members.setdefault(th.id, []).append(mu.id)
        for par in getattr(th, "part_of", ()) or ():
            pu = unwrap(par)
            if isinstance(pu, Thing):
                children.setdefault(pu.id, []).append(th.id)
    stack = [str(s) for s in seed_ids if s]
    while stack:
        cur = stack.pop()
        if cur in out:
            continue
        out.add(cur)
        stack.extend(m for m in members.get(cur, ()) if m not in out)
        stack.extend(c for c in children.get(cur, ()) if c not in out)
    return out


def _parent_and_child_maps(season: Any) -> tuple[dict[str, set[str]], dict[str, set[str]], dict[str, Thing]]:
    parents: dict[str, set[str]] = {}
    children: dict[str, set[str]] = {}
    things: dict[str, Thing] = {}
    if season is None or not hasattr(season, "of_type"):
        return parents, children, things
    for th in season.of_type(Thing):
        things[th.id] = th
        for par in getattr(th, "part_of", ()) or ():
            pu = unwrap(par)
            if isinstance(pu, Thing) and pu.kind is not ThingKind.FIELD:
                parents.setdefault(th.id, set()).add(pu.id)
                children.setdefault(pu.id, set()).add(th.id)
    return parents, children, things


def _walk_scoring_refs(
    obj: Any, t_ids: set[str], p_ids: set[str], z_ids: set[str], seen: set[int],
    *, include_robot_check: bool = True,
) -> bool:
    """Recursively collect referenced ``Thing``, ``Piece``, and ``Zone`` ids from scoring rows."""
    if obj is None or id(obj) in seen:
        return False
    seen.add(id(obj))
    u = unwrap(obj)
    if u is None:
        return False
    if isinstance(u, Piece):
        p_ids.add(u.id)
        return False
    if isinstance(u, Zone):
        z_ids.add(u.id)
        return False
    if isinstance(u, Thing):
        if u.kind is ThingKind.GROUPING:
            for mem in getattr(u, "members", ()) or ():
                _walk_scoring_refs(mem, t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
        elif u.id.startswith("thing.") and not is_perimeter_wall_id(u.id):
            t_ids.add(u.id)
        return False
    if isinstance(u, Achievement):
        if include_robot_check and u.actor is Actor.ROBOT:
            return True
        if u.actor is Actor.PIECE:
            _walk_scoring_refs(getattr(u, "test", None), t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
            return False
        return _walk_scoring_refs(getattr(u, "test", None), t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
    if isinstance(u, Observed):
        if isinstance(getattr(u, "passage", None), PiecePassage):
            _walk_scoring_refs(u.passage.entry, t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
        has_r = False
        for x in getattr(u, "involves", ()) or ():
            has_r |= _walk_scoring_refs(x, t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
        for c in getattr(u, "conditions", ()) or ():
            has_r |= _walk_scoring_refs(c, t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
        return has_r
    if isinstance(u, Measured):
        return _walk_scoring_refs(getattr(u, "subject", None), t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
    if isinstance(u, InState):
        return _walk_scoring_refs(getattr(u, "state", None), t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
    if isinstance(u, InZone):
        has_r = False
        part = unwrap(getattr(u, "part", None))
        if isinstance(part, Piece):
            p_ids.add(part.id)
        for z in getattr(u, "zones", ()) or ():
            has_r |= _walk_scoring_refs(z, t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
        return has_r
    if isinstance(u, Touches):
        has_r = False
        for x in getattr(u, "things", ()) or ():
            xu = unwrap(x)
            if isinstance(xu, Thing) and xu.kind is ThingKind.ROBOT:
                continue
            has_r |= _walk_scoring_refs(x, t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check)
        for x in getattr(u, "via", ()) or ():
            xu = unwrap(x)
            if isinstance(xu, Piece):
                p_ids.add(xu.id)
        return has_r
    if isinstance(u, AnyOf):
        return any(_walk_scoring_refs(c, t_ids, p_ids, z_ids, seen, include_robot_check=include_robot_check) for c in getattr(u, "cases", ()) or ())
    return False


def collect_piece_scoring_rules(season: Any) -> tuple[dict[str, tuple[float, tuple[str, ...]]], set[str]]:
    """Return ``(rules_by_thing_id, route_ids)`` walking groupings and helper ``Achievement``s."""
    if season is None or not hasattr(season, "of_type"):
        return {}, set()
    parents, _, _ = _parent_and_child_maps(season)
    rules: dict[str, tuple[float, set[str]]] = {}
    for aw in season.of_type(Award):
        ach = unwrap(aw.achievement)
        if getattr(ach, "actor", None) is not Actor.ALLIANCE:
            continue
        pts = float(aw.value.si) if hasattr(getattr(aw, "value", None), "si") else 1.0
        t_ids: set[str] = set()
        p_ids: set[str] = set()
        z_ids: set[str] = set()
        if not _walk_scoring_refs(ach, t_ids, p_ids, z_ids, set()) and p_ids and t_ids:
            expanded_t = set(t_ids)
            for tid in list(t_ids):
                expanded_t.update(parents.get(tid, ()))
            for tid in expanded_t:
                prev = rules.get(tid, (0.0, set()))
                rules[tid] = (max(prev[0], max(0.5, pts)), prev[1] | p_ids)
    from .balance_ownership import discover_balance_and_route_rules

    extra, route_ids = discover_balance_and_route_rules(season)
    for k, (pts, pset) in extra.items():
        prev = rules.get(k, (0.0, set()))
        rules[k] = (max(prev[0], pts), prev[1] | pset)
    return {k: (v[0], tuple(sorted(v[1]))) for k, v in rules.items()}, route_ids


def _int_copies(th: Thing) -> int:
    c = getattr(th, "copies", None)
    return max(1, int(c.si)) if hasattr(c, "si") and isinstance(c.si, Real) and c.si > 0 else 1


def _level_num_from_zones(z_ids: set[str]) -> int | None:
    for zid in sorted(z_ids):
        m = _LEVEL_RE.search(zid)
        if m:
            return int(m.group(1))
    return None


def _piece_helper_state_deps(ach: Achievement) -> tuple[set[str], set[str], set[str]]:
    """Return ``(direct_pieces, dep_piece_achs, zone_ids)`` for a helper ``Achievement``."""
    p_ids: set[str] = set()
    dep_achs: set[str] = set()
    z_ids: set[str] = set()
    if not isinstance(ach.test, Observed):
        return p_ids, dep_achs, z_ids
    for x in ach.test.involves:
        u = unwrap(x)
        if isinstance(u, Piece):
            p_ids.add(u.id)
        elif isinstance(u, Achievement) and u.actor is Actor.PIECE:
            dep_achs.add(u.id)
    for c in ach.test.conditions:
        if isinstance(c, InState) and c.holds:
            st = unwrap(c.state)
            if isinstance(st, Achievement) and st.actor is Actor.PIECE:
                dep_achs.add(st.id)
        elif isinstance(c, InZone) and c.test.name in ("PARTLY_IN", "ENTIRELY_IN"):
            for z in c.zones:
                zu = unwrap(z)
                if isinstance(zu, Zone):
                    z_ids.add(zu.id)
        elif isinstance(c, Touches) and c.touching:
            for th in c.things:
                tu = unwrap(th)
                if isinstance(tu, Achievement) and tu.actor is Actor.PIECE:
                    dep_achs.add(tu.id)
    return p_ids, dep_achs, z_ids


@dataclass(slots=True)
class PlacementRuleGraph:
    """Season-neutral rule graph powering ``PlacementLedger`` state assertions."""

    element_states: dict[str, str] = field(default_factory=dict)
    alliance_states: dict[str, str] = field(default_factory=dict)
    element_states_by_piece: dict[tuple[str, str], str] = field(default_factory=dict)
    alliance_states_by_piece: dict[tuple[str, str], str] = field(default_factory=dict)
    level_states_by_piece: dict[tuple[str, str], tuple[tuple[int, str], ...]] = field(default_factory=dict)
    container_bonus_states: dict[tuple[str, str], tuple[str, str]] = field(default_factory=dict)
    fallback_zone_states: dict[str, tuple[str, str]] = field(default_factory=dict)
    completion_states: dict[str, tuple[str, dict[str, int], float]] = field(default_factory=dict)
    shared_stack_things: frozenset[str] = frozenset()
    stackable_things: frozenset[str] = frozenset()
    piece_aliases: dict[str, str] = field(default_factory=dict)


def _piece_child_things_map(
    season: Any,
    parents: dict[str, set[str]],
    children: dict[str, set[str]],
) -> dict[str, set[str]]:
    """Map each ``Piece.id`` to concrete non-grouping child ``Thing`` ids referencing it."""
    by_piece: dict[str, set[str]] = {}
    for ach in season.of_type(Achievement):
        if ach.actor is not Actor.ALLIANCE or not isinstance(ach.test, Observed):
            continue
        if ach.test.nature is not Nature.STATE or ach.test.defining:
            continue
        raw_t, raw_p, _ = set(), set(), set()
        _walk_scoring_refs(ach, raw_t, raw_p, set(), set(), include_robot_check=False)
        inv_helpers = [unwrap(x) for x in ach.test.involves if isinstance(unwrap(x), Achievement) and unwrap(x).actor is Actor.PIECE]
        direct_p: set[str] = set()
        for h in inv_helpers:
            dp, _, _ = _piece_helper_state_deps(h)
            direct_p.update(dp)
        owner_p = direct_p or raw_p
        if len(owner_p) != 1:
            continue
        pk = next(iter(owner_p))
        for tid in raw_t:
            if tid in parents:
                by_piece.setdefault(pk, set()).add(tid)
    return by_piece


def _discover_completion_states(
    season: Any,
    parents: dict[str, set[str]],
    children: dict[str, set[str]],
    things: dict[str, Thing],
    alliance_states_by_piece: dict[tuple[str, str], str],
    piece_child_map: dict[str, set[str]],
) -> dict[str, tuple[str, dict[str, int], float]]:
    out: dict[str, tuple[str, dict[str, int], float]] = {}
    for ach in season.of_type(Achievement):
        if ach.actor is not Actor.ALLIANCE or not isinstance(ach.test, Observed):
            continue
        if ach.test.nature is not Nature.STATE or ach.test.defining or ach.test.conditions:
            continue
        inv_objs = [unwrap(x) for x in ach.test.involves]
        inv_things = [x for x in inv_objs if isinstance(x, Thing)]
        if len(inv_things) != 1 or len(inv_objs) != 1:
            continue
        parent = inv_things[0]
        p_copies = _int_copies(parent)
        cap_by_piece: dict[str, int] = {}
        piece_keys = sorted({pk for (tid, pk) in alliance_states_by_piece if tid == parent.id})
        if not piece_keys:
            continue
        child_ids = set(children.get(parent.id, ()))
        for pk in piece_keys:
            matched_ids = sorted(child_ids & piece_child_map.get(pk, set()))
            matched_children = [
                things[cid] for cid in matched_ids
                if cid in things and _int_copies(things[cid]) >= p_copies * 2
            ]
            if matched_children:
                cap_by_piece[pk] = sum(_int_copies(ch) // p_copies for ch in matched_children)
        if len(cap_by_piece) >= 2:
            out[parent.id] = (ach.id, cap_by_piece, 1.90)
    return out


def discover_placement_rule_graph(season: Any, field_geometry: Any = None) -> PlacementRuleGraph:
    """Discover non-defining element, alliance, level, bonus, completion, and shared stack rules."""
    graph = PlacementRuleGraph(piece_aliases=build_piece_alias_map(season))
    if season is None or not hasattr(season, "of_type"):
        return graph
    parents, children, things = _parent_and_child_maps(season)
    level_tmp: dict[tuple[str, str], dict[int, str]] = {}
    shared_stack: set[str] = set()
    stackable: set[str] = set()
    by_ach_id = {a.id: a for a in season.of_type(Achievement)}

    # Collect direct and helper-referenced non-defining state achievements.
    for ach in season.of_type(Achievement):
        if not isinstance(ach.test, Observed) or ach.test.nature is not Nature.STATE:
            continue
        if ach.test.defining:
            if ach.actor is Actor.ALLIANCE:
                for cond in ach.test.conditions:
                    if isinstance(cond, Measured) and getattr(getattr(cond, "least", None), "si", 0) >= 2:
                        t_ids, p_ids, _ = set(), set(), set()
                        _walk_scoring_refs(ach, t_ids, p_ids, set(), set(), include_robot_check=False)
                        if p_ids and t_ids:
                            shared_stack.update(t_ids)
            continue
        raw_t, raw_p, raw_z = set(), set(), set()
        _walk_scoring_refs(ach, raw_t, raw_p, raw_z, set(), include_robot_check=False)
        inv_things = [unwrap(x).id for x in ach.test.involves if isinstance(unwrap(x), Thing)]
        inv_helpers = [unwrap(x) for x in ach.test.involves if isinstance(unwrap(x), Achievement) and unwrap(x).actor is Actor.PIECE]
        target_t_ids = set(raw_t)
        for tid in list(raw_t):
            target_t_ids.update(parents.get(tid, ()))
        if ach.actor is Actor.ELEMENT and inv_things and (raw_p or inv_helpers):
            for tid in target_t_ids:
                graph.element_states.setdefault(tid, ach.id)
                for pid in raw_p:
                    graph.element_states_by_piece.setdefault((tid, pid), ach.id)
            continue
        if ach.actor is not Actor.ALLIANCE:
            continue
        if not raw_p:
            continue
        # Detect level-indexed helper states (e.g. zone.*-level-k) vs container bonuses vs plain scoring states.
        lvl_num = None
        dep_pieces: set[str] = set()
        direct_pieces: set[str] = set()
        helper_zones: set[str] = set()
        for h in inv_helpers:
            dp, deps, hz = _piece_helper_state_deps(h)
            direct_pieces.update(dp)
            helper_zones.update(hz)
            if lvl_num is None:
                lvl_num = _level_num_from_zones(hz)
            for did in deps:
                da = by_ach_id.get(did)
                if da is not None:
                    d_p, _, _ = _piece_helper_state_deps(da)
                    dep_pieces.update(d_p)
        if not target_t_ids:
            if helper_zones and direct_pieces:
                for pid in direct_pieces:
                    graph.fallback_zone_states.setdefault(pid, (ach.id, sorted(helper_zones)[0]))
            continue
        if lvl_num is not None and direct_pieces:
            for tid in target_t_ids:
                for pid in direct_pieces:
                    level_tmp.setdefault((tid, pid), {})[lvl_num] = ach.id
            continue
        if len(direct_pieces) == 1:
            ext_deps = dep_pieces - direct_pieces
            if len(ext_deps) == 1:
                primary_p = next(iter(direct_pieces))
                secondary_p = next(iter(ext_deps))
                for tid in target_t_ids:
                    graph.container_bonus_states.setdefault((tid, secondary_p), (ach.id, primary_p))
                continue
        if ach.test.involves and any(isinstance(unwrap(x), Thing) for x in ach.test.involves) and raw_p:
            # Direct multi-piece alliance state (e.g. inv=[helper_ach, grouping_thing]).
            owner_p = direct_pieces or raw_p
            for tid in target_t_ids:
                graph.alliance_states.setdefault(tid, ach.id)
                for pid in owner_p:
                    graph.alliance_states_by_piece.setdefault((tid, pid), ach.id)
        elif direct_pieces:
            for tid in target_t_ids:
                graph.alliance_states.setdefault(tid, ach.id)
                for pid in direct_pieces:
                    graph.alliance_states_by_piece.setdefault((tid, pid), ach.id)
                    if any(
                        isinstance(c, Touches) and bool(getattr(c, "via", ()))
                        for h in inv_helpers
                        if isinstance(h.test, Observed)
                        for c in h.test.conditions
                    ):
                        stackable.add(tid)

    piece_child_map = _piece_child_things_map(season, parents, children)
    graph.level_states_by_piece = {k: tuple(sorted(v.items())) for k, v in level_tmp.items()}
    graph.shared_stack_things = frozenset(shared_stack)
    graph.stackable_things = frozenset(stackable | shared_stack)
    graph.completion_states = _discover_completion_states(
        season, parents, children, things, graph.alliance_states_by_piece, piece_child_map,
    )
    del field_geometry
    return graph


def apply_ledger_placement(
    ledger: Any,
    target_id: str,
    alliance: str,
    piece_id: str,
    support_key: str,
    *,
    piece_kind: str = "",
    release_height_max_m: float | None = None,
    piece_height_m: float | None = None,
) -> list[dict]:
    """Update ``PlacementLedger`` counters and emit non-defining Referee state assertions."""
    rules: PlacementRuleGraph = ledger.rules
    thing_id = support_key.split(" ", 1)[0] if support_key else ""
    canon_pk = canonical_piece_id(piece_kind, rules.piece_aliases)
    caps = getattr(ledger, "support_piece_capacities", None)
    if support_key and canon_pk and caps:
        bay_cap = caps.get((thing_id, canon_pk))
        if bay_cap is not None and ledger.support_piece_counts.get((support_key, canon_pk), 0) >= bay_cap:
            return []
    ledger.occupied[target_id] = ledger.occupied.get(target_id, 0) + 1
    assertions: list[dict] = []
    if not support_key:
        return assertions
    al = alliance.upper()
    ledger.piece_support[piece_id] = support_key
    if canon_pk:
        ledger.support_piece_counts[(support_key, canon_pk)] = ledger.support_piece_counts.get((support_key, canon_pk), 0) + 1
        ledger.scored_primary_by_alliance[(al, canon_pk)] = ledger.scored_primary_by_alliance.get((al, canon_pk), 0) + 1
    if release_height_max_m is not None:
        ledger.max_release_by_support[support_key] = max(ledger.max_release_by_support.get(support_key, 0.0), float(release_height_max_m))

    def _bump(st_id: str) -> dict:
        key = (st_id, al)
        ledger.alliance_counts[key] = ledger.alliance_counts.get(key, 0) + 1
        return {"state": st_id, "holder": al, "holds": True, "count": ledger.alliance_counts[key]}

    el_st = rules.element_states_by_piece.get((thing_id, canon_pk)) or ledger.element_states.get(thing_id)
    if el_st:
        assertions.append({"state": el_st, "holder": support_key, "holds": True})
    lvl_seq = rules.level_states_by_piece.get((thing_id, canon_pk))
    if lvl_seq:
        max_idx = len(lvl_seq)
        step_h = float(piece_height_m or 0.307)
        cap_lvl = max_idx if release_height_max_m is None else max(1, min(max_idx, int(float(release_height_max_m) / max(0.18, step_h)) + 1))
        lvl = max(1, min(cap_lvl, ledger.stack_counts.get(support_key, 0) + 1))
        st_id = next((sid for lv, sid in lvl_seq if lv == lvl), lvl_seq[0][1])
        assertions.append(_bump(st_id))
    elif (thing_id, canon_pk) in rules.container_bonus_states:
        bonus_st, req_pk = rules.container_bonus_states[(thing_id, canon_pk)]
        avail = ledger.scored_primary_by_alliance.get((al, req_pk), 0) - ledger.bonus_used_by_alliance.get((al, bonus_st), 0)
        if avail > 0:
            ledger.bonus_used_by_alliance[(al, bonus_st)] = ledger.bonus_used_by_alliance.get((al, bonus_st), 0) + 1
            assertions.append(_bump(bonus_st))
        elif canon_pk in rules.fallback_zone_states:
            assertions.append(_bump(rules.fallback_zone_states[canon_pk][0]))
    else:
        st_id = rules.alliance_states_by_piece.get((thing_id, canon_pk)) or ledger.alliance_states.get(thing_id)
        if st_id:
            assertions.append(_bump(st_id))
            if thing_id in rules.stackable_things and ledger.stack_counts.get(support_key, 0) < 6:
                step_h = float(piece_height_m or 0.307)
                cur_h = ledger.stack_heights.get(support_key, 0.0)
                if release_height_max_m is None or cur_h + step_h <= float(release_height_max_m) + 0.15:
                    ledger.stack_counts[support_key] = ledger.stack_counts.get(support_key, 0) + 1
                    ledger.stack_heights[support_key] = cur_h + step_h
    if thing_id in rules.completion_states and support_key not in ledger.completed_supports:
        comp_st, cap_map, min_z = rules.completion_states[thing_id]
        if ledger.max_release_by_support.get(support_key, min_z) >= min_z - 1e-6 and all(
            ledger.support_piece_counts.get((support_key, pk), 0) >= need for pk, need in cap_map.items()
        ):
            ledger.completed_supports.add(support_key)
            assertions.append({"state": comp_st, "holder": al, "holds": True})
    return assertions


def shape_tier_templates(
    season: Any,
    thing_id: str,
    z0: float,
    z1: float,
    piece_kinds: tuple[str, ...],
) -> list[tuple[float, tuple[str, ...], int | None]]:
    """Return ``[(release_z_m, piece_kinds, max_pieces), ...]`` for a modeled ``SHAPE`` target."""
    span_z = max(0.0, float(z1) - float(z0))
    if season is None or not hasattr(season, "rows") or len(piece_kinds) < 2 or span_z < 0.80:
        return [(max(0.20, float(z1)), piece_kinds, None)]
    parents, children, things = _parent_and_child_maps(season)
    parent = things.get(thing_id)
    if parent is None:
        return [(max(0.20, float(z1)), piece_kinds, None)]
    p_copies = _int_copies(parent)
    child_ids = set(children.get(thing_id, ()))
    piece_child_map = _piece_child_things_map(season, parents, children)
    per_piece_cap: dict[str, int] = {}
    for pk in piece_kinds:
        matched_ids = sorted(child_ids & piece_child_map.get(pk, set()))
        matched = [
            things[cid] for cid in matched_ids
            if cid in things and _int_copies(things[cid]) >= p_copies * 2
        ]
        if matched:
            per_piece_cap[pk] = sum(_int_copies(ch) // p_copies for ch in matched)
    if len(per_piece_cap) < 2:
        return [(max(0.20, float(z1)), piece_kinds, None)]
    if span_z >= 1.80:
        n_tiers = 3
        tier_zs = [round(z0 + (0.225 + 0.292 * k) * span_z, 3) for k in range(n_tiers)]
        return [
            (tz, (pk,), max(1, per_piece_cap[pk] // n_tiers))
            for pk in sorted(per_piece_cap)
            for tz in tier_zs
        ]
    mid_z = round(z0 + 0.60 * span_z, 3)
    return [(mid_z, (pk,), per_piece_cap[pk]) for pk in sorted(per_piece_cap)]
