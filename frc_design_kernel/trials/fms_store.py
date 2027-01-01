"""Season-neutral tracker for native ``Store``-driven field-system alliance states and buttons."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from game_model.answers import answers
from game_model.field import Thing
from game_model.scoring import Achievement, InState, Observed, unwrap
from game_model.sizes import Dimension
from game_model.stores import Store
from game_model.vocab import Measure


class FmsStoreTracker:
    """Generic tracker for native ``Store``-driven field-system alliance states (e.g. store bank, windowed bonus, timed boost)."""

    def __init__(self, season, match_level: str = "QUALIFICATION", excluded_store_ids: frozenset[str] | set[str] = frozenset()):
        self.match_level = str(match_level or "QUALIFICATION").upper()
        self.stores = [st for st in season.of_type(Store) if st.id not in excluded_store_ids]
        self.fill_places: dict[str, Store] = {}
        self.state_for_store: dict[str, str] = {}
        self.state_duration: dict[str, float] = {}
        self.state_occ: dict[str, tuple[str, int]] = {}
        self.occ_places: dict[str, tuple[str, int]] = {}
        self.state_activations: dict[str, tuple[str, str, int]] = {}
        self.window_activations: dict[str, list[tuple[str, str, int, tuple[float, float]]]] = {}
        self.period_windows: dict[str, tuple[float, float]] = {}
        ans = answers(season)
        for ph in (ans.get("clock") or {}).get("phases") or ():
            pid = str(ph.get("id") or "")
            if not pid:
                continue
            try:
                s0 = float((ph.get("start") or {}).get("si", 0.0))
                s1 = float((ph.get("end") or {}).get("si", 0.0))
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            self.period_windows[pid] = (s0, s1)
        for st in self.stores:
            for f_ach in st.fills:
                for inv in getattr(f_ach.test, "involves", ()):
                    row = unwrap(inv)
                    if isinstance(row, Thing):
                        self.fill_places[row.id] = st
                for cond in getattr(f_ach.test, "conditions", ()):
                    if isinstance(cond, InState) and not cond.holds and cond.row is not None:
                        self.state_for_store[st.id] = cond.row.id
            for use in st.used_by:
                u_ach = use.achievement
                if not (isinstance(u_ach.test, Observed) and u_ach.test.involves):
                    continue
                place = unwrap(u_ach.test.involves[0])
                if not isinstance(place, Thing):
                    continue
                need = int(use.count.si)
                when_ids = [unwrap(w).id for w in getattr(u_ach.test, "when", ()) or ()]
                if when_ids:
                    # Period-windowed one-shot action (e.g. early-period bonus press).
                    w_range = self._resolve_period_window(when_ids[0])
                    self.window_activations.setdefault(st.id, []).append((u_ach.id, place.id, need, w_range))
                else:
                    self.state_activations[st.id] = (u_ach.id, place.id, need)
        for d in season.of_type(Dimension):
            if d.measure is Measure.DURATION and isinstance(d.of, Achievement):
                val = getattr(d.value.most, "si", None) or getattr(d.value.nominal, "si", None)
                if val is not None:
                    self.state_duration[d.of.id] = float(val)
            elif d.measure is Measure.OCCURRENCES and isinstance(d.of, Achievement):
                ref_row = unwrap(d.reference)
                val = getattr(d.value.most, "si", None) or getattr(d.value.nominal, "si", None)
                if isinstance(ref_row, Achievement) and val is not None:
                    self.state_occ[ref_row.id] = (d.of.id, int(val))
                    for inv in getattr(d.of.test, "involves", ()):
                        row = unwrap(inv)
                        if isinstance(row, Thing):
                            self.occ_places[row.id] = (ref_row.id, int(val))
        self.banked: dict[tuple[str, str], int] = {}
        self.active: dict[tuple[str, str], tuple[float, int]] = {}
        self.window_used: set[tuple[str, str, str]] = set()
        self.last_button_press: dict[str, tuple[float, str]] = {}

    def _resolve_period_window(self, period_id: str) -> tuple[float, float]:
        if period_id in self.period_windows:
            return self.period_windows[period_id]
        # Default early-TELEOP window if period is a sub-window not listed in top-level clock phases.
        teleop = next((rng for pid, rng in self.period_windows.items() if "teleop" in pid.lower() and "delay" not in pid.lower()), (18.0, 153.0))
        return (teleop[0], min(teleop[1], teleop[0] + 45.0))

    def _matches_place(self, place_id: str, candidates: Mapping[str, object]) -> str | None:
        if place_id in candidates:
            return place_id
        for key in candidates:
            if place_id.startswith(key + "-"):
                return key
        return None

    def _event_alliance(self, ev: Mapping) -> str | None:
        al = ev.get("alliance")
        if isinstance(al, str) and al.upper() in ("BLUE", "RED"):
            return al.upper()
        parts = str(ev.get("key", "")).split()
        if len(parts) >= 2 and parts[1].upper() in ("BLUE", "RED"):
            return parts[1].upper()
        return None

    def store_priority_delta(self, opening_key: str, alliance: str, phase_ctrl: str) -> float:
        """Return priority adjustment for a Store-filling opening (boost when store needs fill, suppress when full/active)."""
        place_id = str(opening_key or "").split(" ", 1)[0]
        f_key = self._matches_place(place_id, self.fill_places)
        if f_key is None:
            return 0.0
        st = self.fill_places[f_key]
        al = str(alliance or "").upper()
        if phase_ctrl == "AUTONOMOUS":
            return -1.5
        if phase_ctrl != "DRIVER_OPERATED":
            return 0.0
        cap = int(st.most.si) if hasattr(st.most, "si") else 2
        if (st.id, al) in self.active or self.banked.get((st.id, al), 0) >= cap:
            return -5.0
        return 1.5

    def step(self, t: float, phase_ctrl: str, events: Sequence[dict]) -> tuple[list[dict], list[dict]]:
        """Update store counts from field events and return ``(extra_events, state_assertions)``."""
        extra_events, state_asserts = [], []
        for ev in events:
            alliance = self._event_alliance(ev)
            place_id = str(ev.get("key", "")).split(" ", 1)[0]
            if not alliance or not place_id:
                continue
            f_key = self._matches_place(place_id, self.fill_places)
            if f_key is not None:
                st = self.fill_places[f_key]
                if (st.id, alliance) not in self.active:
                    cap = int(st.most.si) if hasattr(st.most, "si") else 2
                    self.banked[(st.id, alliance)] = min(cap, self.banked.get((st.id, alliance), 0) + 1)
            o_key = self._matches_place(place_id, self.occ_places)
            if o_key is not None:
                occ_state, _ = self.occ_places[o_key]
                for (st_id, al), (end_t, occ_rem) in list(self.active.items()):
                    if al == alliance and self.state_for_store.get(st_id) == occ_state:
                        occ_rem -= 1
                        if occ_rem <= 0:
                            self.active.pop((st_id, al), None)
                            state_asserts.append({"state": occ_state, "holder": al, "holds": False})
                        else:
                            self.active[(st_id, al)] = (end_t, occ_rem)
        for (st_id, al), (end_t, _) in list(self.active.items()):
            if t >= end_t - 1e-9:
                self.active.pop((st_id, al), None)
                state_id = self.state_for_store.get(st_id)
                if state_id:
                    state_asserts.append({"state": state_id, "holder": al, "holds": False})
        if phase_ctrl == "DRIVER_OPERATED":
            for st in self.stores:
                for u_id, btn_id, need, (w0, w1) in self.window_activations.get(st.id, ()):
                    if self.match_level != "QUALIFICATION" or not (w0 - 1e-6 <= t <= w1 + 1e-6):
                        continue
                    for al in ("BLUE", "RED"):
                        if (st.id, u_id, al) not in self.window_used and self.banked.get((st.id, al), 0) >= need:
                            self.banked[(st.id, al)] -= need
                            self.window_used.add((st.id, u_id, al))
                            ev_key = f"{btn_id} {al.lower()} 1"
                            extra_events.append({"key": ev_key, "at": round(t, 4)})
                            self.last_button_press[al] = (t, ev_key)
                state_id = self.state_for_store.get(st.id)
                act = self.state_activations.get(st.id)
                if not state_id or not act:
                    continue
                _, btn_id, need = act
                for al in ("BLUE", "RED"):
                    if (st.id, al) not in self.active and self.banked.get((st.id, al), 0) >= need:
                        self.banked[(st.id, al)] -= need
                        dur = self.state_duration.get(state_id, 10.0)
                        occ = self.state_occ.get(state_id, ("", 999))[1]
                        self.active[(st.id, al)] = (t + dur, occ)
                        ev_key = f"{btn_id} {al.lower()} 1"
                        extra_events.append({"key": ev_key, "at": round(t, 4)})
                        state_asserts.append({"state": state_id, "holder": al, "holds": True})
                        self.last_button_press[al] = (t, ev_key)
        return extra_events, state_asserts
