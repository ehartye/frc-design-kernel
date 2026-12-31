"""Pre-match selectable ``decided_at == 0s`` element configuration and FMS initial-state assertions.

Season-neutral: discovers mutually exclusive pre-match states purely from ``game_model`` rows and
field geometry without referencing any season, game element or award name.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from game_model.field import Thing
from game_model.scoring import Achievement, Award, CreditLead, InState, Measured, Observed, Touches, unwrap
from game_model.vocab import Actor, Alliance, Belonging, Judge, Nature


def _collect_nested_states(cond, out_neg: set[str], out_all: set[str], seen: set[str] | None = None) -> None:
    if isinstance(cond, InState):
        target = getattr(cond, "state", None) or getattr(cond, "row", None)
        if target is not None:
            sid = unwrap(target).id
            out_all.add(sid)
            if not cond.holds:
                out_neg.add(sid)
    for item in getattr(cond, "things", ()) or ():
        row = unwrap(item)
        if isinstance(row, Achievement):
            out_all.add(row.id)
    if isinstance(cond, Measured):
        subj = unwrap(getattr(cond, "subject", None))
        if isinstance(subj, Achievement) and isinstance(subj.test, Observed):
            visited = set() if seen is None else seen
            if subj.id not in visited:
                visited.add(subj.id)
                for sub_c in subj.test.conditions:
                    _collect_nested_states(sub_c, out_neg, out_all, visited)
    for attr in ("conditions", "of", "members", "any_of", "all_of"):
        for sub in getattr(cond, attr, ()) or ():
            _collect_nested_states(sub, out_neg, out_all, seen)


def item_pieces(item) -> tuple:
    """Return ``item.pieces`` or fallback to the first configuration's pieces when present."""
    pcs = getattr(item, "pieces", ()) or ()
    if pcs:
        return tuple(pcs)
    cfgs = getattr(item, "configurations", ()) or ()
    return tuple(cfgs[0].pieces) if cfgs else ()


def _item_center_z(item) -> float | None:
    pcs = item_pieces(item)
    if not pcs:
        return None
    z_los = [float(p.band[0]) for p in pcs]
    z_his = [float(p.band[1]) for p in pcs]
    return round(0.5 * (min(z_los) + max(z_his)), 4)


def _element_holders(field, thing_row) -> list[str]:
    thing_id = thing_row.id
    keys: list[str] = []
    seen: set[str] = set()
    if field is not None:
        for it in getattr(field, "items", ()):
            if it.of != thing_id:
                continue
            al = it.alliance.name.lower() if isinstance(it.alliance, Alliance) else "none"
            key = f"{it.of} {al} {it.copy}"
            if key not in seen:
                seen.add(key)
                keys.append(key)
    if keys:
        return sorted(keys)
    copies = getattr(thing_row, "copies", None)
    n = int(copies.si) if hasattr(copies, "si") and copies.si else 1
    belongs = getattr(thing_row, "belongs", None)
    sides = ("blue", "red") if belongs is Belonging.EACH_ALLIANCE else ("none",)
    return [f"{thing_id} {al} {c}" for al in sides for c in range(1, max(1, n) + 1)]


def _element_holder_zs(field, thing_id: str) -> dict[str, float]:
    out: dict[str, float] = {}
    if field is None:
        return out
    for it in getattr(field, "items", ()):
        if it.of != thing_id:
            continue
        cz = _item_center_z(it)
        if cz is None:
            continue
        al = it.alliance.name.lower() if isinstance(it.alliance, Alliance) else "none"
        out.setdefault(f"{it.of} {al} {it.copy}", cz)
    return out


def _award_points_and_deps(season) -> tuple[dict[str, float], dict[str, list[str]]]:
    pts: dict[str, float] = {}
    deps: dict[str, list[str]] = {}
    for aw in season.of_type(Award):
        val = getattr(aw, "value", None)
        amt = float(val.si) if hasattr(val, "si") else 0.0
        ach0 = unwrap(getattr(aw, "achievement", None))
        if not isinstance(ach0, Achievement) or amt <= 0.0:
            continue
        pts[ach0.id] = max(pts.get(ach0.id, 0.0), amt)
        if isinstance(ach0.test, Observed):
            refs: set[str] = set()
            for cond in ach0.test.conditions:
                _collect_nested_states(cond, set(), refs)
            for r in refs:
                deps.setdefault(r, [])
                if aw.id not in deps[r]:
                    deps[r].append(aw.id)
    return pts, deps


def detect_prematch_configurable_things(season, field=None) -> list[dict]:
    """Detect ``Actor.ELEMENT`` things with ``>= 2`` mutually exclusive ``decided_at == 0s`` states."""
    if season is None:
        return []
    by_id = {a.id: a for a in season.of_type(Achievement)}
    award_pts, state_awards = _award_points_and_deps(season)
    state_val: dict[str, float] = {}
    for ach in by_id.values():
        if not isinstance(ach.test, Observed):
            continue
        pts = award_pts.get(ach.id, 0.0)
        if pts <= 0.0:
            continue
        refs: set[str] = set()
        for cond in ach.test.conditions:
            _collect_nested_states(cond, set(), refs)
        for r in refs:
            state_val[r] = max(state_val.get(r, 0.0), pts)

    prematch_by_thing: dict[str, tuple[Thing, list[Achievement]]] = {}
    for ach in by_id.values():
        if not isinstance(ach.test, Observed) or ach.test.nature is not Nature.STATE or ach.test.defining:
            continue
        if ach.actor is not Actor.ELEMENT or ach.test.judged_by not in (Judge.FIELD_SYSTEM, Judge.OFFICIALS):
            continue
        dec_at = getattr(ach.test, "decided_at", None)
        if not (hasattr(dec_at, "si") and float(dec_at.si) == 0.0):
            continue
        things = [unwrap(inv) for inv in ach.test.involves if isinstance(unwrap(inv), Thing)]
        if len(things) == 1:
            prematch_by_thing.setdefault(things[0].id, (things[0], []))[1].append(ach)

    configs: list[dict] = []
    for tid, (thing_row, achs) in sorted(prematch_by_thing.items()):
        ranked = sorted(achs, key=lambda a: (-state_val.get(a.id, 0.0), a.id))
        holders = _element_holders(field, thing_row)
        if not holders:
            continue
        z_map = _element_holder_zs(field, tid)
        distinct_pts = {round(state_val.get(a.id, 0.0), 4) for a in ranked}
        z_vals = sorted(z_map.values())
        z_low = z_vals[0] if z_vals else None
        z_high = z_vals[-1] if (z_vals and z_vals[-1] - z_vals[0] > 0.35) else None
        configs.append({
            "thing_id": tid,
            "holders": holders,
            "z_by_holder": z_map,
            "z_low": z_low,
            "z_high": z_high,
            "has_distinct_pts": len(ranked) >= 2 and len(distinct_pts) >= 2,
            "states": [
                {
                    "ach_id": a.id,
                    "points": float(state_val.get(a.id, 0.0)),
                    "award_ids": tuple(sorted(state_awards.get(a.id, ()))),
                }
                for a in ranked
            ],
        })
    return configs


def _retarget_endgame_height(eg, new_z: float, state_info: Mapping):
    dz = float(new_z) - float(eg.target_xyz[2])
    new_xyz = (eg.target_xyz[0], eg.target_xyz[1], round(float(new_z), 4))
    new_ends = None
    if eg.ends_xyz is not None:
        new_ends = tuple((p[0], p[1], round(float(p[2]) + dz, 4)) for p in eg.ends_xyz)
    pts = float(state_info["points"])
    periods = eg.periods or ("TELEOP",)
    new_pts_map = {p: pts for p in periods}
    return replace(
        eg,
        target_xyz=new_xyz,
        ends_xyz=new_ends,
        award_ids=tuple(state_info["award_ids"]),
        points_by_period=new_pts_map,
        min_reach_height_m=round(float(new_z), 4),
        step_reach_m=round(float(new_z), 4),
    )


def _as_target_list(raw) -> list:
    if raw is None:
        return []
    return list(raw) if isinstance(raw, (list, tuple)) else [raw]


def resolve_prematch_endgame_setup(scenario, season, field):
    """Configure multi-copy pre-match endgame stations to match alliance robots' climb reach."""
    if season is None or field is None or not getattr(scenario, "endgame_targets", None):
        return scenario
    configs = [c for c in detect_prematch_configurable_things(season, field) if c["has_distinct_pts"]]
    if not configs:
        return scenario
    changed = False
    new_map: dict[str, tuple] = {}
    for al, raw_targets in scenario.endgame_targets.items():
        targets = _as_target_list(raw_targets)
        if not targets:
            new_map[al] = raw_targets if not isinstance(raw_targets, (list, tuple)) else tuple(targets)
            continue
        robots = [r for r in scenario.robots if r.alliance == al and r.spec.endgame.enabled]
        untargeted_reaches = [r.spec.endgame.reach_height_m for r in robots if not r.spec.endgame.target_key]
        al_changed = False
        for cfg in configs:
            z_low, z_high = cfg["z_low"], cfg["z_high"]
            if z_low is None or z_high is None:
                continue
            tid_prefix = f"{cfg['thing_id']} "
            high_pts_st, low_pts_st = cfg["states"][0], cfg["states"][-1]
            for i, eg in enumerate(targets):
                if not eg.key.startswith(tid_prefix):
                    continue
                targeted = [r for r in robots if r.spec.endgame.target_key == eg.key]
                if targeted:
                    wants_high = any(
                        r.spec.endgame.reach_height_m >= z_high - 0.03 and r.spec.endgame.reach_height_m > z_low + 0.35
                        for r in targeted
                    )
                    if wants_high:
                        upd = _retarget_endgame_height(eg, z_high, low_pts_st)
                        if upd != eg:
                            targets[i] = upd
                            al_changed = True
                    elif any(r.spec.endgame.reach_height_m < z_high - 0.05 for r in targeted):
                        upd = _retarget_endgame_height(eg, z_low, high_pts_st)
                        if upd != eg:
                            targets[i] = upd
                            al_changed = True
                elif untargeted_reaches and all(rh < z_high - 0.05 for rh in untargeted_reaches):
                    upd = _retarget_endgame_height(eg, z_low, high_pts_st)
                    if upd != eg:
                        targets[i] = upd
                        al_changed = True
        changed |= al_changed
        new_map[al] = tuple(targets) if isinstance(raw_targets, (list, tuple)) else targets[0]
    return replace(scenario, endgame_targets=new_map) if changed else scenario


def _winner_state_for_holder(cfg: Mapping, holder: str, active_targets: Mapping[str, object]) -> str:
    states = cfg["states"]
    default_id = states[0]["ach_id"]
    tgt = active_targets.get(holder.lower())
    if tgt is None or not cfg["has_distinct_pts"]:
        return default_id
    tgt_awards = set(getattr(tgt, "award_ids", ()) or ())
    if tgt_awards:
        matched = [st["ach_id"] for st in states if tgt_awards & set(st["award_ids"])]
        if len(matched) == 1:
            return matched[0]
    z_low, z_high = cfg["z_low"], cfg["z_high"]
    if z_low is not None and z_high is not None and z_high - z_low > 0.35:
        tz = float(tgt.target_xyz[2])
        if abs(tz - z_high) < abs(tz - z_low):
            return states[-1]["ach_id"]
        return states[0]["ach_id"]
    return default_id


def initial_fms_assertions(season, field=None, scenario=None) -> list[dict]:
    """Initialize non-defining FMS/officials alliance and element states needed at t=0."""
    by_id = {a.id: a for a in season.of_type(Achievement)}
    direct_neg: set[str] = set()
    for ach in by_id.values():
        if isinstance(ach.test, Observed):
            for cond in ach.test.conditions:
                _collect_nested_states(cond, direct_neg, set())
    neg_closure: set[str] = set(direct_neg)
    frontier = list(direct_neg)
    while frontier:
        cur = frontier.pop()
        ach = by_id.get(cur)
        if ach is None or not isinstance(ach.test, Observed):
            continue
        sub_all: set[str] = set()
        for cond in ach.test.conditions:
            _collect_nested_states(cond, sub_all, sub_all)
        for inv in ach.test.involves:
            row = unwrap(inv)
            if isinstance(row, Achievement):
                sub_all.add(row.id)
        for sid in sub_all:
            if sid not in neg_closure:
                neg_closure.add(sid)
                frontier.append(sid)

    out: list[dict] = []
    emitted: set[tuple[str, str]] = set()

    def _add(state_id: str, holder: str, holds: bool) -> None:
        if (state_id, holder) not in emitted:
            emitted.add((state_id, holder))
            out.append({"state": state_id, "holder": holder, "holds": holds})

    for sid in sorted(neg_closure):
        ach = by_id.get(sid)
        if ach is None or not isinstance(ach.test, Observed):
            continue
        if ach.test.nature is not Nature.STATE or ach.test.defining:
            continue
        if isinstance(ach.test.credit_lead, CreditLead):
            continue
        if ach.test.judged_by not in (Judge.FIELD_SYSTEM, Judge.OFFICIALS):
            continue
        if ach.actor is Actor.ALLIANCE:
            for al in ("BLUE", "RED"):
                _add(sid, al, False)
        elif ach.actor is Actor.ELEMENT:
            for inv in ach.test.involves:
                row = unwrap(inv)
                if isinstance(row, Thing):
                    for h in _element_holders(field, row):
                        _add(sid, h, False)

    if field is not None:
        active_targets: dict[str, object] = {}
        if scenario is not None and getattr(scenario, "endgame_targets", None):
            for raw_list in scenario.endgame_targets.values():
                for eg in _as_target_list(raw_list):
                    if getattr(eg, "key", ""):
                        active_targets[eg.key.lower()] = eg
        for cfg in detect_prematch_configurable_things(season, field):
            for h in cfg["holders"]:
                winner = _winner_state_for_holder(cfg, h, active_targets)
                for st in cfg["states"]:
                    _add(st["ach_id"], h, st["ach_id"] == winner)
    return out
