"""Season-neutral multi-piece robot preloads, structure initial placements, and bay capacities.

Discovers every legal robot preload option from ``EACH_ROBOT``/``ThingKind.ROBOT`` ``Supply`` rows
with a fallback to ``Stage.MATCH_START`` ``Measure.COUNT`` ``Limit``s on playable ``Piece``s or
``ThingKind.GROUPING``s of ``Piece``s. Also models fixed ``t = 0`` structure placements (both
scoring pieces and non-scoring blocker pieces) and native per-support, per-piece bay capacities.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from numbers import Real
from typing import Any

from game_model.field import Piece, Thing
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route, Supply
from game_model.rules import Limit
from game_model.scoring import Achievement, InState, Observed, unwrap
from game_model.vocab import Alliance, Belonging, Choice, Measure, Stage, ThingKind

from .placement_rules import (
    _int_copies,
    _parent_and_child_maps,
    _piece_child_things_map,
    canonical_piece_id,
    discover_placement_rule_graph,
)


@dataclass(frozen=True, slots=True)
class InitialPlacementSpec:
    """One pre-staged piece placed on a modeled field structure at ``t = 0``."""

    alliance: str
    support_key: str
    piece_kind: str = ""
    count: int = 1
    scored: bool = True
    state_id: str = ""
    state_holds: bool = True

    def __post_init__(self) -> None:
        al = str(self.alliance or "").strip().upper()
        if al not in ("BLUE", "RED"):
            raise ValueError(f"InitialPlacementSpec.alliance must be 'BLUE' or 'RED', got {self.alliance!r}")
        object.__setattr__(self, "alliance", al)
        if not isinstance(self.count, int) or isinstance(self.count, bool) or self.count < 0:
            raise ValueError(f"InitialPlacementSpec.count must be a non-negative int, got {self.count!r}")


def _expand_piece_ids(obj: Any, seen: set[str] | None = None) -> list[str]:
    """Expand a ``Piece`` or nested ``ThingKind.GROUPING`` into ordered unique ``Piece.id``s."""
    u = unwrap(obj)
    visited = set() if seen is None else seen
    out: list[str] = []
    if isinstance(u, Piece):
        if u.id not in visited:
            visited.add(u.id)
            out.append(u.id)
        return out
    if isinstance(u, Thing) and u.kind is ThingKind.GROUPING:
        if u.id in visited:
            return out
        visited.add(u.id)
        for mem in getattr(u, "members", ()) or ():
            out.extend(_expand_piece_ids(mem, visited))
    return out


def _playable_robot_piece_ids(season: Any) -> set[str]:
    """Return ``Piece.id``s carried by robot ``Route``s, or all ``Piece.id``s when no routes exist."""
    if season is None or not hasattr(season, "of_type"):
        return set()
    routed: set[str] = set()
    for rt in season.of_type(Route):
        mover = getattr(rt, "moved_by", None)
        is_robot = getattr(mover, "kind", None) is ThingKind.ROBOT or (
            getattr(mover, "kind", None) is ThingKind.GROUPING
            and any(getattr(m, "kind", None) is ThingKind.ROBOT for m in getattr(mover, "members", ()))
        )
        if not is_robot:
            continue
        for pr in getattr(rt, "pieces", ()) or ():
            routed.update(_expand_piece_ids(pr))
    if routed:
        return routed
    return {pc.id for pc in season.of_type(Piece)}


def _qty_to_int(val: Any) -> int:
    si = getattr(val, "si", None)
    if isinstance(si, Real) and si > 0:
        return int(si)
    return 0


def extract_robot_preload_options(season: Any) -> tuple[tuple[tuple[str, int], ...], int]:
    """Return ``(preload_options, preload_cap)`` discovering every legal robot preload piece kind.

    Checks all ``EACH_ROBOT`` / ``ThingKind.ROBOT`` ``Supply`` rows first (expanding groupings),
    and falls back to ``Stage.MATCH_START`` ``Measure.COUNT`` ``Limit``s on playable ``Piece``s
    or ``ThingKind.GROUPING``s of ``Piece``s when no robot ``Supply`` row is present.
    """
    if season is None or not hasattr(season, "of_type"):
        return (), 0
    playable = _playable_robot_piece_ids(season)
    caps: dict[str, int] = {}
    overall_cap = 0

    for sup in season.of_type(Supply):
        at = unwrap(sup.at)
        if not (getattr(at, "kind", None) is ThingKind.ROBOT or sup.whose is Belonging.EACH_ROBOT):
            continue
        cap = _qty_to_int(sup.most)
        if cap <= 0:
            continue
        pids = _expand_piece_ids(sup.piece)
        if not pids:
            continue
        overall_cap = max(overall_cap, cap)
        for pid in pids:
            caps[pid] = max(caps.get(pid, 0), cap)

    if not caps:
        for lim in season.of_type(Limit):
            when = tuple(getattr(lim, "when", ()) or ())
            if Stage.MATCH_START not in when or getattr(lim, "measure", None) is not Measure.COUNT:
                continue
            cap = _qty_to_int(lim.most)
            if cap <= 0:
                continue
            subj = unwrap(getattr(lim, "subject", None))
            pids = [pid for pid in _expand_piece_ids(subj) if not playable or pid in playable]
            if not pids:
                continue
            overall_cap = max(overall_cap, cap)
            for pid in pids:
                caps[pid] = max(caps.get(pid, 0), cap)

    if not caps:
        return (), 0
    options = tuple(sorted(caps.items()))
    return options, max(overall_cap, max(caps.values()))


def compute_thing_piece_capacities(season: Any) -> dict[tuple[str, str], int]:
    """Derive per-copy native ``(parent_thing_id, piece_id) -> bay_capacity`` from child copy counts."""
    out: dict[tuple[str, str], int] = {}
    if season is None or not hasattr(season, "of_type"):
        return out
    parents, children, things = _parent_and_child_maps(season)
    piece_child_map = _piece_child_things_map(season, parents, children)
    for tid, ch_ids in children.items():
        parent = things.get(tid)
        if parent is None:
            continue
        p_copies = _int_copies(parent)
        for pk, cset in piece_child_map.items():
            matched = [
                things[cid]
                for cid in sorted(ch_ids & cset)
                if cid in things and _int_copies(things[cid]) >= p_copies * 2
            ]
            if matched:
                out[(tid, pk)] = sum(_int_copies(ch) // p_copies for ch in matched)
    return out


def discover_negative_piece_states(season: Any) -> list[dict[str, str]]:
    """Return non-scoring/excluded piece states referenced via ``InState(..., False)``."""
    found: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    if season is None or not hasattr(season, "of_type"):
        return found
    for ach in season.of_type(Achievement):
        test = getattr(ach, "test", None)
        if not isinstance(test, Observed):
            continue
        for cond in getattr(test, "conditions", ()) or ():
            if isinstance(cond, InState) and not cond.holds:
                st = unwrap(cond.state)
                if isinstance(st, Achievement):
                    key = (ach.id, st.id)
                    if key not in seen:
                        seen.add(key)
                        found.append({"achievement": ach.id, "excludedState": st.id, "actor": st.actor.name})
    return found


def extract_season_initial_placements(season: Any, field: Any = None) -> tuple[InitialPlacementSpec, ...]:
    """Derive fixed/default ``t = 0`` placements on multi-bay scoring structures from ``Supply`` rows."""
    if season is None or not hasattr(season, "of_type"):
        return ()
    bay_caps = compute_thing_piece_capacities(season)
    if not bay_caps:
        return ()
    graph = discover_placement_rule_graph(season, field)
    scoring_things = {tid for tid, _ in bay_caps}
    items_by_of: dict[str, list] = {}
    if field is not None:
        for it in getattr(field, "items", ()) or ():
            if it.kind == GeometryKind.SHAPE:
                items_by_of.setdefault(it.of, []).append(it)
    out: list[InitialPlacementSpec] = []
    for sup in season.of_type(Supply):
        if sup.chosen not in (Choice.FIXED, Choice.DEFAULT):
            continue
        at = unwrap(sup.at)
        if not isinstance(at, Thing) or at.id not in scoring_things:
            continue
        pids = _expand_piece_ids(sup.piece)
        if not pids:
            continue
        count = _qty_to_int(sup.least) or _qty_to_int(sup.most)
        if count <= 0:
            continue
        pid = pids[0]
        if (at.id, pid) not in graph.alliance_states_by_piece:
            continue
        matched = items_by_of.get(at.id, ())
        if matched:
            for it in matched:
                al = it.alliance.name if isinstance(it.alliance, Alliance) else "BLUE"
                sup_key = f"{it.of} {al.lower()} {it.copy}"
                out.append(InitialPlacementSpec(alliance=al, support_key=sup_key, piece_kind=pid, count=count, scored=True))
        elif sup.whose is Belonging.EACH_ALLIANCE:
            for al in ("BLUE", "RED"):
                out.append(InitialPlacementSpec(alliance=al, support_key=f"{at.id} {al.lower()} 1", piece_kind=pid, count=count, scored=True))
    return tuple(out)


def _target_matches_placement(tgt: Any, support_key: str, canon_pk: str, aliases: Mapping[str, str]) -> bool:
    if tgt.support_key != support_key:
        return False
    pks = getattr(tgt, "piece_kinds", ()) or ()
    if not canon_pk or not pks:
        return True
    return any(canonical_piece_id(pk, aliases) == canon_pk for pk in pks)


def _pick_target_id_for_initial(
    scenario: Any,
    alliance: str,
    support_key: str,
    canon_pk: str,
    occupied: Mapping[str, int],
    aliases: Mapping[str, str],
) -> str:
    if scenario is None or not hasattr(scenario, "alliance_scoring_targets"):
        return ""
    matches = [
        tgt
        for tgt in scenario.alliance_scoring_targets(alliance)
        if _target_matches_placement(tgt, support_key, canon_pk, aliases)
    ]
    if not matches:
        return ""
    for tgt in matches:
        tid = tgt.resolved_id
        if tgt.max_pieces is None or occupied.get(tid, 0) < tgt.max_pieces:
            return tid
    return matches[0].resolved_id


def apply_initial_placements(ledger: Any, scenario: Any) -> list[dict]:
    """Apply ``scenario.initial_placements`` to ``ledger`` at ``t = 0`` and return Referee assertions."""
    specs: Sequence[InitialPlacementSpec] = tuple(getattr(scenario, "initial_placements", ()) or ()) if scenario is not None else ()
    if not specs:
        return []
    aliases = ledger.rules.piece_aliases
    assertions: list[dict] = []
    for s_idx, ip in enumerate(specs):
        if ip.support_key and ledger.field is not None:
            ledger.validate_support(ip.support_key)
        al = ip.alliance.upper()
        canon_pk = canonical_piece_id(ip.piece_kind, aliases)
        for k in range(max(0, int(ip.count))):
            pid = f"init-{al.lower()}-{s_idx + 1}-{k + 1}"
            tid = _pick_target_id_for_initial(scenario, al, ip.support_key, canon_pk, ledger.occupied, aliases)
            if ip.scored:
                emitted = ledger.record_placement(tid, al, pid, ip.support_key, piece_kind=canon_pk)
                assertions.extend(emitted)
                if ip.state_id and not any(a.get("state") == ip.state_id for a in emitted):
                    assertions.append({"state": ip.state_id, "holder": ip.support_key or al, "holds": bool(ip.state_holds)})
            else:
                if tid:
                    ledger.occupied[tid] = ledger.occupied.get(tid, 0) + 1
                if ip.support_key:
                    ledger.piece_support[pid] = ip.support_key
                    if canon_pk:
                        key = (ip.support_key, canon_pk)
                        ledger.support_piece_counts[key] = ledger.support_piece_counts.get(key, 0) + 1
                        ledger.blocker_piece_counts[key] = ledger.blocker_piece_counts.get(key, 0) + 1
                if ip.state_id:
                    assertions.append({"state": ip.state_id, "holder": ip.support_key or al, "holds": bool(ip.state_holds)})
    return assertions


def support_bay_remaining(ledger: Any, support_key: str, piece_kinds: Iterable[str] = ()) -> int | None:
    """Return remaining bay slots on ``support_key`` across ``piece_kinds``, or ``None`` if unbounded."""
    if not support_key or ledger is None:
        return None
    caps: Mapping[tuple[str, str], int] = getattr(ledger, "support_piece_capacities", {})
    if not caps:
        return None
    thing_id = support_key.split(" ", 1)[0]
    aliases = ledger.rules.piece_aliases
    pks = [canonical_piece_id(pk, aliases) for pk in piece_kinds if pk]
    if not pks:
        matched_pks = [pk for (tid, pk) in caps if tid == thing_id]
        if not matched_pks:
            return None
        pks = matched_pks
    rems: list[int] = []
    for pk in pks:
        cap = caps.get((thing_id, pk))
        if cap is not None:
            used = ledger.support_piece_counts.get((support_key, pk), 0)
            rems.append(max(0, cap - used))
    if not rems:
        return None
    return max(rems)


def target_bay_saturated(tgt: Any, ledger: Any, held_kinds: Sequence[str] = ()) -> bool:
    """Return True when ``tgt`` has hit either ``tgt.max_pieces`` or native ``(support, piece)`` capacity."""
    if ledger is None:
        return False
    tid = tgt.resolved_id
    if tgt.max_pieces is not None and ledger.occupied.get(tid, 0) >= tgt.max_pieces:
        return True
    if not tgt.support_key:
        return False
    pks = (held_kinds[0],) if held_kinds else tuple(getattr(tgt, "piece_kinds", ()) or ())
    rem = support_bay_remaining(ledger, tgt.support_key, pks)
    return rem is not None and rem <= 0


def initial_placement_count_for(
    initial_placements: Sequence[InitialPlacementSpec],
    alliance: str,
    support_key: str,
    piece_kinds: Iterable[str],
    aliases: Mapping[str, str] | None = None,
) -> int:
    """Count pre-staged pieces (scored and non-scoring blockers) occupying ``(alliance, support_key, piece_kinds)``."""
    if not initial_placements or not support_key:
        return 0
    al = alliance.upper()
    wanted = {canonical_piece_id(pk, aliases) for pk in piece_kinds if pk}
    total = 0
    for ip in initial_placements:
        if ip.alliance.upper() != al or ip.support_key != support_key:
            continue
        ip_pk = canonical_piece_id(ip.piece_kind, aliases)
        if wanted and ip_pk and ip_pk not in wanted:
            continue
        total += max(0, int(ip.count))
    return total


def finalize_season_supplies(
    season: Any,
    field: Any,
    stock: Sequence,
    staffed: Sequence,
    preload: tuple[str, int] | None,
    warnings: Sequence,
    banking_targets: Sequence = (),
) -> dict:
    """Attach ``preload_options``, ``preload_cap``, and ``initial_placements`` to supply output."""
    preload_options, preload_cap = extract_robot_preload_options(season)
    if preload is None and preload_options:
        preload = preload_options[0]
    initial_placements = extract_season_initial_placements(season, field)
    out = {
        "stock": tuple(stock),
        "staffed_supplies": tuple(staffed),
        "preload": preload,
        "preload_options": preload_options,
        "preload_cap": preload_cap,
        "initial_placements": initial_placements,
        "stock_warnings": tuple(warnings),
    }
    if banking_targets:
        out["banking_targets"] = tuple(banking_targets)
    return out
