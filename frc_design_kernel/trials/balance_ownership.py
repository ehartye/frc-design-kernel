"""Season-neutral opposing-plate balance ownership and multi-column store tracker.

Tracks piece counts on 2-copy opposing moving-structure plates, applies timed override
states, emits establishment and per-second ownership events, asserts ``decided_at``
boundary states, and routes bank deliveries across sibling multi-column stores
according to native ``game_model`` ``Store`` definitions.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from numbers import Real

from game_model.field import Thing, Zone
from game_model.field import Piece
from game_model.pieces import Route
from game_model.scoring import Achievement, AnyOf, InState, Observed, unwrap
from game_model.sizes import Dimension
from game_model.stores import Store
from game_model.vocab import Actor, Belonging, Measure, Nature, ThingKind


def _int_count(val: object, default: int = 1) -> int:
    si = getattr(val, "si", None)
    return int(si) if isinstance(si, Real) and si > 0 else default


def _float_instant(val: object) -> float | None:
    si = getattr(val, "si", None)
    return float(si) if isinstance(si, Real) else None


def _thing_parent_ids(season) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for th in season.of_type(Thing):
        ps = {unwrap(p).id for p in (getattr(th, "part_of", ()) or ()) if isinstance(unwrap(p), Thing)}
        if ps:
            out[th.id] = ps
    return out


def _thing_children_ids(season) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for tid, ps in _thing_parent_ids(season).items():
        for pid in ps:
            out.setdefault(pid, set()).add(tid)
    return out


def discover_balance_and_route_rules(season) -> tuple[dict[str, tuple[float, set[str]]], set[str]]:
    """Return ``(extra_rules, route_delivery_ids)`` for 2-copy balance plates and robot-moved delivery routes."""
    from game_model.scoring import Award

    all_pieces = {p.id for p in season.of_type(Piece)}
    parents_of, children_of = _thing_parent_ids(season), _thing_children_ids(season)
    things = {t.id: t for t in season.of_type(Thing)}
    extra: dict[str, tuple[float, set[str]]] = {}
    route_ids: set[str] = set()
    for aw in season.of_type(Award):
        ach = unwrap(aw.achievement)
        obs = getattr(ach, "test", None)
        if getattr(ach, "actor", None) is not Actor.ALLIANCE or not isinstance(obs, Observed):
            continue
        if getattr(obs, "nature", None) is not Nature.EVENT or any(isinstance(unwrap(x), Piece) for x in obs.involves):
            continue
        pts = float(aw.value.si) if hasattr(getattr(aw, "value", None), "si") else 1.0
        for x in obs.involves:
            u = unwrap(x)
            if not isinstance(u, Thing):
                continue
            for pid in parents_of.get(u.id, ()):
                for cid in children_of.get(pid, ()):
                    if cid in things and things[cid].kind is ThingKind.MOVING_STRUCTURE and _int_count(things[cid].copies, 1) == 2:
                        prev = extra.get(cid, (0.0, set()))
                        extra[cid] = (max(prev[0], max(0.5, pts)), prev[1] | all_pieces)
    for rt in season.of_type(Route):
        if getattr(unwrap(getattr(rt, "moved_by", None)), "kind", None) is not ThingKind.ROBOT:
            continue
        rp = {unwrap(p).id for p in getattr(rt, "pieces", ()) if isinstance(unwrap(p), Piece)} or all_pieces
        for thr in getattr(rt, "through", ()) or ():
            tu = unwrap(thr)
            if isinstance(tu, Thing):
                for key_id in (tu.id, *parents_of.get(tu.id, ())):
                    extra.setdefault(key_id, (5.0, set(rp)))
                    route_ids.add(key_id)
    return extra, route_ids


def _collect_instate_refs(cond: object, out: set[str]) -> None:
    if isinstance(cond, InState):
        target = getattr(cond, "state", None) or getattr(cond, "row", None)
        row = unwrap(target) if target is not None else None
        if isinstance(row, Achievement):
            out.add(row.id)
    elif isinstance(cond, AnyOf):
        for sub in getattr(cond, "cases", ()) or ():
            _collect_instate_refs(sub, out)


def _expand_state_deps(season, seed_ids: set[str]) -> set[str]:
    by_id = {a.id: a for a in season.of_type(Achievement)}
    out, stack = set(seed_ids), list(seed_ids)
    while stack:
        ach = by_id.get(stack.pop())
        if ach is None or not isinstance(ach.test, Observed):
            continue
        found: set[str] = set()
        for cond in getattr(ach.test, "conditions", ()) or ():
            _collect_instate_refs(cond, found)
        for fid in found:
            if fid not in out:
                out.add(fid)
                stack.append(fid)
    return out


@dataclass(frozen=True, slots=True)
class _BalanceStructureSpec:
    parent_id: str
    is_shared: bool
    est_thing_id: str
    sec_thing_id: str
    plate_thing_ids: frozenset[str]
    decided_states: tuple[tuple[str, float], ...]


@dataclass(frozen=True, slots=True)
class _StoreUseLevel:
    need: int
    ach_id: str
    is_event: bool
    duration_s: float
    target_parents: frozenset[str]
    event_thing_id: str


@dataclass(frozen=True, slots=True)
class _ColumnStoreSpec:
    store_id: str
    parent_id: str
    fill_thing_id: str
    most: int
    role: str  # "event" | "cond_state" | "override_state"
    levels: tuple[_StoreUseLevel, ...]


@dataclass(slots=True)
class BalanceOwnershipTracker:
    """Generic runtime tracker for opposing-plate balance structures and sibling multi-column stores."""

    season: object
    field_geometry: object = None
    structures: dict[str, _BalanceStructureSpec] = field(default_factory=dict)
    plate_to_parent: dict[str, tuple[str, str]] = field(default_factory=dict)
    bank_stores: list[_ColumnStoreSpec] = field(default_factory=list)
    managed_store_ids: frozenset[str] = field(default_factory=frozenset)
    bank_place_ids: frozenset[str] = field(default_factory=frozenset)
    init_false_states: tuple[str, ...] = ()
    _counts: dict[tuple[str, str], int] = field(default_factory=dict)
    _owner: dict[str, str | None] = field(default_factory=dict)
    _last_sec_t: dict[str, float] = field(default_factory=dict)
    _decided_done: set[tuple[str, str]] = field(default_factory=set)
    _col_filled: dict[tuple[str, str], int] = field(default_factory=dict)
    _col_used: set[tuple[str, str]] = field(default_factory=set)
    _active_state: dict[tuple[str, str], tuple[str, float, frozenset[str], str]] = field(default_factory=dict)
    _last_robot: dict[tuple[str, str], str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.season is None:
            return
        parents = _thing_parent_ids(self.season)
        children = _thing_children_ids(self.season)
        things = {t.id: t for t in self.season.of_type(Thing)}
        durations: dict[str, float] = {}
        for d in self.season.of_type(Dimension):
            if d.measure is Measure.DURATION and isinstance(d.of, Achievement):
                val = getattr(d.value.most, "si", None) or getattr(d.value.nominal, "si", None)
                if isinstance(val, Real):
                    durations[d.of.id] = float(val)
        self._discover_structures(things, parents, children)
        self._discover_stores(parents, durations)

    def _discover_structures(self, things: dict[str, Thing], parents: dict[str, set[str]], children: dict[str, set[str]]) -> None:
        by_parent: dict[str, set[str]] = {}
        decided_by_parent: dict[str, list[tuple[str, float]]] = {}
        for ach in self.season.of_type(Achievement):
            if ach.actor is not Actor.ALLIANCE or not isinstance(ach.test, Observed):
                continue
            inv_things = [unwrap(x) for x in ach.test.involves if isinstance(unwrap(x), Thing)]
            if ach.test.nature is Nature.EVENT and inv_things:
                if any(isinstance(unwrap(x), Piece) for x in ach.test.involves):
                    continue
                for th in inv_things:
                    for pid in parents.get(th.id, ()):
                        by_parent.setdefault(pid, set()).add(th.id)
            elif ach.test.nature is Nature.STATE and ach.test.decided_at is not None:
                dt = _float_instant(ach.test.decided_at)
                if dt is not None and inv_things:
                    for th in inv_things:
                        decided_by_parent.setdefault(th.id, []).append((ach.id, dt))
        for pid, ev_tids in by_parent.items():
            if len(ev_tids) < 2 or pid not in things:
                continue
            plate_tids = frozenset(
                cid for cid in children.get(pid, ())
                if cid in things
                and things[cid].kind is ThingKind.MOVING_STRUCTURE
                and _int_count(things[cid].copies, 1) == 2
            )
            if not plate_tids:
                continue
            sorted_ev = sorted(ev_tids)
            est_id = next((t for t in sorted_ev if t.endswith("-est") or "establish" in t), sorted_ev[0])
            sec_id = next((t for t in sorted_ev if t != est_id and (t.endswith("-sec") or "second" in t)), next(t for t in sorted_ev if t != est_id))
            is_shared = things[pid].belongs is Belonging.SHARED
            self.structures[pid] = _BalanceStructureSpec(pid, is_shared, est_id, sec_id, plate_tids, tuple(sorted(set(decided_by_parent.get(pid, ())))))
            for side in (("none",) if is_shared else ("blue", "red")):
                pkey = f"{pid} {side} 1"
                self._owner[pkey] = None
                self._last_sec_t[pkey] = -1.0
                for ptid in plate_tids:
                    self.plate_to_parent[f"{ptid} {side} 1"] = (pkey, "BLUE")
                    self.plate_to_parent[f"{ptid} {side} 2"] = (pkey, "RED")

    def _discover_stores(self, parents: dict[str, set[str]], durations: dict[str, float]) -> None:
        if not self.structures:
            return
        ev_state_seeds: set[str] = set()
        ev_tids = {sp.est_thing_id for sp in self.structures.values()} | {sp.sec_thing_id for sp in self.structures.values()}
        for ach in self.season.of_type(Achievement):
            if ach.actor is not Actor.ALLIANCE or not isinstance(ach.test, Observed) or ach.test.nature is not Nature.EVENT:
                continue
            if any(isinstance(unwrap(x), Thing) and unwrap(x).id in ev_tids for x in ach.test.involves):
                for cond in ach.test.conditions:
                    _collect_instate_refs(cond, ev_state_seeds)
        cond_state_ids = _expand_state_deps(self.season, ev_state_seeds)
        grouped: dict[str, list[Store]] = {}
        fill_tid_by_store: dict[str, str] = {}
        for st in self.season.of_type(Store):
            for f_ach in st.fills:
                if not isinstance(f_ach.test, Observed):
                    continue
                f_things = [unwrap(x) for x in f_ach.test.involves if isinstance(unwrap(x), Thing)]
                if not f_things:
                    continue
                for pid in parents.get(f_things[0].id, ()):
                    grouped.setdefault(pid, []).append(st)
                    fill_tid_by_store[st.id] = f_things[0].id
        init_false: set[str] = set()
        managed: set[str] = set()
        place_ids: set[str] = set()
        for bpid, st_list in sorted(grouped.items()):
            if len(st_list) < 2:
                continue
            place_ids.add(bpid)
            for rt in self.season.of_type(Route):
                to_row, mover = unwrap(getattr(rt, "to_place", None)), unwrap(getattr(rt, "moved_by", None))
                if getattr(mover, "kind", None) is ThingKind.ROBOT and isinstance(to_row, Zone):
                    for thr in getattr(rt, "through", ()) or ():
                        tr = unwrap(thr)
                        if isinstance(tr, Thing):
                            place_ids.add(tr.id)
                            place_ids.update(parents.get(tr.id, ()))
                            place_ids.add(to_row.id)
            for st in st_list:
                managed.add(st.id)
                levels: list[_StoreUseLevel] = []
                for use in st.used_by:
                    uach = use.achievement
                    if not isinstance(uach.test, Observed):
                        continue
                    is_ev = uach.test.nature is Nature.EVENT
                    inv_ids = [unwrap(x).id for x in uach.test.involves if isinstance(unwrap(x), Thing)]
                    if not is_ev:
                        init_false.add(uach.id)
                    levels.append(_StoreUseLevel(
                        _int_count(use.count, 1), uach.id, is_ev,
                        0.0 if is_ev else durations.get(uach.id, 0.0),
                        frozenset(i for i in inv_ids if i in self.structures),
                        inv_ids[0] if (is_ev and inv_ids) else bpid,
                    ))
                levels.sort(key=lambda lv: lv.need)
                role = "event" if any(lv.is_event for lv in levels) else ("cond_state" if any(lv.ach_id in cond_state_ids for lv in levels) else "override_state")
                self.bank_stores.append(_ColumnStoreSpec(st.id, bpid, fill_tid_by_store[st.id], _int_count(st.most, 3), role, tuple(levels)))
        rank = {"event": 0, "cond_state": 1, "override_state": 2}
        self.bank_stores.sort(key=lambda c: (rank.get(c.role, 3), c.store_id))
        self.managed_store_ids = frozenset(managed)
        self.bank_place_ids = frozenset(place_ids)
        self.init_false_states = tuple(sorted(init_false))

    @property
    def active(self) -> bool:
        return bool(self.structures or self.bank_stores)

    def initial_state_assertions(self) -> list[dict]:
        """Return ``holds=False`` assertions at t=0 for store-driven non-defining states."""
        return [{"state": sid, "holder": al, "holds": False} for sid in self.init_false_states for al in ("BLUE", "RED")]

    def _current_owner(self, pkey: str, spec: _BalanceStructureSpec, t: float) -> str | None:
        overrides = [
            al for al in ("BLUE", "RED")
            if any(role == "override_state" and a2 == al and t < end_t - 1e-9 and spec.parent_id in t_parents
                   for (role, a2), (_, end_t, t_parents, _) in self._active_state.items())
        ]
        if len(overrides) == 1:
            return overrides[0]
        b, r = self._counts.get((pkey, "BLUE"), 0), self._counts.get((pkey, "RED"), 0)
        return "BLUE" if b > r else ("RED" if r > b else None)

    def _owned_structure_ids(self, alliance: str, t: float) -> set[str]:
        return {
            pkey.split(" ", 1)[0]
            for pkey in self._owner
            if self._current_owner(pkey, self.structures[pkey.split(" ", 1)[0]], t) == alliance
            and (self.structures[pkey.split(" ", 1)[0]].is_shared or f" {alliance.lower()} " in pkey)
        }

    def _choose_column(self, alliance: str, t: float) -> _ColumnStoreSpec | None:
        for col in self.bank_stores:
            if col.role == "event" and self._col_filled.get((col.store_id, alliance), 0) < col.most:
                return col
        owned = self._owned_structure_ids(alliance, t)
        for col in self.bank_stores:
            filled = self._col_filled.get((col.store_id, alliance), 0)
            if col.role == "cond_state" and filled < col.most and (col.store_id, alliance) not in self._col_used:
                desired = max((lv.need for lv in col.levels if owned and lv.target_parents <= owned), default=1)
                if filled < desired:
                    return col
        for col in self.bank_stores:
            if col.role == "override_state" and self._col_filled.get((col.store_id, alliance), 0) < col.most:
                return col
        return next((c for c in self.bank_stores if self._col_filled.get((c.store_id, alliance), 0) < c.most), None)

    def record_piece_placed(
        self, target_key: str, alliance: str, piece_id: str, robot_id: str, t: float, phase_ctrl: str,
    ) -> tuple[list[dict], list[dict]]:
        """Record one placed piece on a balance plate or bank target and return ``(events, states)``."""
        al = str(alliance or "").upper()
        if target_key in self.plate_to_parent:
            pkey, side = self.plate_to_parent[target_key]
            self._counts[(pkey, side)] = self._counts.get((pkey, side), 0) + 1
            if robot_id:
                self._last_robot[(pkey, side)] = robot_id
            return [], []
        if not self.bank_stores or phase_ctrl != "DRIVER_OPERATED":
            return [], []
        tid = target_key.split(" ", 1)[0]
        col = next((c for c in self.bank_stores if c.fill_thing_id == tid), None)
        if col is None:
            if tid not in self.bank_place_ids:
                return [], []
            col = self._choose_column(al, t)
        if col is None or self._col_filled.get((col.store_id, al), 0) >= col.most:
            return [], []
        self._col_filled[(col.store_id, al)] = self._col_filled.get((col.store_id, al), 0) + 1
        return ([{"key": f"{col.fill_thing_id} {al.lower()} 1", "at": round(t, 4), "piece": piece_id, "robot": robot_id, "alliance": al}], [])

    def _activate_stores(self, t: float, phase_ctrl: str) -> tuple[list[dict], list[dict]]:
        events: list[dict] = []
        states: list[dict] = []
        if phase_ctrl != "DRIVER_OPERATED":
            return events, states
        for (role, al), (ach_id, end_t, _, _) in list(self._active_state.items()):
            if t >= end_t - 1e-9:
                self._active_state.pop((role, al), None)
                states.append({"state": ach_id, "holder": al, "holds": False})
        for col in self.bank_stores:
            for al in ("BLUE", "RED"):
                if (col.store_id, al) in self._col_used:
                    continue
                filled = self._col_filled.get((col.store_id, al), 0)
                if filled <= 0:
                    continue
                if col.role == "event":
                    lv = next((x for x in col.levels if filled >= x.need), None)
                    if lv is not None:
                        self._col_used.add((col.store_id, al))
                        events.append({"key": f"{lv.event_thing_id} {al.lower()} 1", "at": round(t, 4), "alliance": al})
                elif (col.role, al) not in self._active_state:
                    owned = self._owned_structure_ids(al, t)
                    match_set = owned if col.role == "cond_state" else (set(self.structures) - owned)
                    if not match_set:
                        continue
                    best = next((x for x in reversed(col.levels) if filled >= x.need and (x.target_parents & match_set)), None)
                    if best is not None and best.duration_s > 0.0:
                        self._col_used.add((col.store_id, al))
                        self._active_state[(col.role, al)] = (best.ach_id, t + best.duration_s, best.target_parents, col.store_id)
                        states.append({"state": best.ach_id, "holder": al, "holds": True})
        return events, states

    def step(self, t: float, phase_ctrl: str, robot_by_alliance: Mapping[str, str] | None = None) -> tuple[list[dict], list[dict]]:
        """Advance ownership timers, ``decided_at`` boundary states, and store activations."""
        if not self.active:
            return [], []
        events, states = self._activate_stores(t, phase_ctrl)
        r_map = robot_by_alliance or {}
        for pkey, prev in list(self._owner.items()):
            pid, side, _ = pkey.split(" ", 2)
            spec = self.structures[pid]
            cur = self._current_owner(pkey, spec, t)
            cur_eff = None if (not spec.is_shared and cur is not None and cur.lower() != side) else cur
            for st_id, d_at in spec.decided_states:
                if t >= d_at - 1e-9 and (pkey, st_id) not in self._decided_done:
                    self._decided_done.add((pkey, st_id))
                    for al in (("BLUE", "RED") if spec.is_shared else (side.upper(),)):
                        states.append({"state": st_id, "holder": al, "holds": cur_eff == al})
            if cur_eff != prev:
                self._owner[pkey] = cur_eff
                if cur_eff is not None:
                    self._last_sec_t[pkey] = t
                    ev: dict = {"key": f"{spec.est_thing_id} {'none' if spec.is_shared else cur_eff.lower()} 1", "at": round(t, 4), "alliance": cur_eff}
                    if spec.is_shared and (rid := self._last_robot.get((pkey, cur_eff)) or r_map.get(cur_eff)):
                        ev["robot"] = rid
                    events.append(ev)
            elif cur_eff is not None:
                last_t = self._last_sec_t.get(pkey, t)
                while t - last_t >= 1.0 - 1e-9:
                    last_t += 1.0
                    ev = {"key": f"{spec.sec_thing_id} {'none' if spec.is_shared else cur_eff.lower()} 1", "at": round(min(t, last_t), 4), "alliance": cur_eff}
                    if spec.is_shared and (rid := self._last_robot.get((pkey, cur_eff)) or r_map.get(cur_eff)):
                        ev["robot"] = rid
                    events.append(ev)
                self._last_sec_t[pkey] = last_t
        return events, states
