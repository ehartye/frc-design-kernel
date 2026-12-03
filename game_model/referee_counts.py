"""Counts per copy of a Thing (a Measured COUNT whose `per` names a Thing or Zone beside EACH_ALLIANCE or EACH_ROBOT,
or alone in a field element's own state): for each copy of that Thing, the robots, pieces or field-element copies on
it in the counted state, each counted once; the condition holds where a copy's count is in bounds (Groups.WHOLE),
makes a set (SETS) or a run of adjacent copies along it (RUNS, the copies numbered along the copy holding them). The
lines a match log gives for the state (one per copy) are kept for the state being worked out (`multi`)."""

from dataclasses import dataclass

from .field import Piece, Thing, Zone
from .measures import groups_made
from .quantities import Count
from .referee_answers import FALSE, V, Who, all_of, any_of, unknown
from .referee_world import key_text
from .scoring import Achievement, AnyOf, InState, InZone, Measured, Touches, unwrap
from .vocab import Actor, Belonging, Blank, Groups, Measure, Per, ThingKind, ZoneTest

NA = Blank.NOT_APPLICABLE


def _text(key: tuple) -> str:
    return f"{key[0]} {key[1]} {key[2]}"


def _key(text: str) -> tuple:
    of, alliance, copy = text.split(" ")
    return of, alliance, int(copy)


@dataclass(frozen=True, slots=True)
class CopyScope:
    holder: tuple
    places: frozenset
    target: frozenset
    needs_position_or_chain: bool


class CopyCounts:
    """Mixed into Facts: it reads self.ix, self.world, self.held (the states held) and self.piece_state."""

    multi: dict

    def per_copy(self, c: Measured, who: Who) -> V:
        """Whether some copy of the Thing in `per` holds the count, each copy worked on its own."""
        if not hasattr(self, "multi"):
            self.multi = {}
        things = [p for p in c.per if isinstance(p, (Thing, Zone))]
        if len(things) != 1 or who.kind not in ("alliance", "element", "robot"):
            return unknown(f"a count of {c.subject.id} per {', '.join(getattr(p, 'id', getattr(p, 'name', '')) for p in c.per)}")
        place = things[0]
        holder_key = place.id, who.kind, who.name if who.kind == "element" else who.alliance
        holders = self.copy_holders.get(holder_key)
        if holders is None:
            holders = self.copy_holders[holder_key] = self._copies_of(place, who)
        if isinstance(holders, V):
            return holders
        answers, lines = [], []
        row = unwrap(c.subject)
        for holder in holders:
            if isinstance(row, Achievement) and row.actor is Actor.PIECE:  # a running tally (referee_running)
                scope = self._scope(row, place, holder)
                if scope is not None and not self.binds(row, scope.target):
                    n, said, call, undecided = 0, False, False, None
                else:
                    n, said, call, undecided = self.copy_tally(row, who.alliance, holder, scope)
                if undecided is not None:
                    answers.append(undecided)
                    continue
                got, asserted = [(None, None)] * n, (said, call)
            else:
                items = self._items_on(c.subject, holder, who, place)
                if isinstance(items, V):
                    return items
                lacking = [v for v, _ in items if v.holds is None]
                if lacking:
                    answers.append(all_of(lacking))
                    continue
                got = [(v, place) for v, place in items if v.holds]
                asserted = (any(v.asserted for v, _ in got), any(v.call for v, _ in got))
            line = self._copy_line(c, holder, got)
            if isinstance(line, V):
                answers.append(line)
                continue
            answers.append(V(line is not None, asserted[0], (), asserted[1]))
            if line is not None:
                line["holder"] = holder
                line["asserted"], line["call"] = asserted
                lines.append(line)
        if who.state:
            self.multi[(who.state, who.name)] = lines
        return any_of(answers) if answers else FALSE

    def binds(self, test, places: frozenset) -> bool:
        """Can a condition establish which of the counted places a piece occupies?"""
        key = id(test), places
        if key not in self.copy_sources:
            self.copy_sources[key] = False  # a reference to itself is not a place
            self.copy_sources[key] = any(self._binds(ref, places) for ref in self._copy_sources(test))
        return self.copy_sources[key]

    def _scope(self, state: Achievement, thing: Thing | Zone, holder: tuple) -> CopyScope | None:
        key = state.id, thing.id, holder
        if key not in self.copy_scopes:
            places = self.ix.places(thing)
            self.copy_scopes[key] = CopyScope(holder, places, frozenset((holder[0],)),
                                              self._needs_position_or_chain(state, places)) \
                if self.binds(state, places) else None
        return self.copy_scopes[key]

    def _needs_position_or_chain(self, test, places: frozenset, seen: frozenset = frozenset()) -> bool:
        """Whether a binding may come from something other than a direct edge to the counted place."""
        if id(test) in seen:
            return False
        if isinstance(test, (InZone, Measured)):
            return True
        if isinstance(test, Touches) and (test.within or test.via or any(
                isinstance(unwrap(ref), Achievement) and self._binds(ref, places) for ref in test.things)):
            return True
        return any(self._needs_position_or_chain(unwrap(ref), places, seen | {id(test)})
                   for ref in self._copy_sources(test) if self._binds(ref, places))

    def _copy_sources(self, test) -> tuple:
        if isinstance(test, Achievement) and test.actor in (Actor.PIECE, Actor.ROBOT):
            return getattr(test.test, "conditions", ())
        if isinstance(test, AnyOf):
            return test.cases
        if isinstance(test, InZone) and test.test in (ZoneTest.PARTLY_IN, ZoneTest.ENTIRELY_IN):
            return test.zones
        if isinstance(test, Touches) and test.touching:
            return test.within + test.things
        if isinstance(test, InState) and test.holds:
            return (test.state,)
        if isinstance(test, Measured) and test.measure is Measure.COUNT and tuple(test.per) == (Per.EACH_ITEM,):
            return (test.subject,)
        return ()

    def _binds(self, ref, places: frozenset) -> bool:
        row = unwrap(ref)
        if isinstance(row, (Zone, Thing)) and self.ix.is_place(row):
            return any(places & self.ix.wholes.get(of, frozenset()) for of in self.ix.places(row))
        return self.binds(row, places)

    def _scoped_key(self, key: tuple, scope: CopyScope) -> bool:
        """A typed place or child region uses the copy number of its holder when the holder repeats."""
        of, side, number = key
        target, own_side, copy = scope.holder
        if not scope.places & self.ix.wholes.get(of, frozenset()):
            return True
        if target not in self.ix.wholes[of] or (side != own_side and "none" not in (side, own_side)):
            return False
        holder = self.ix.season.get(target)
        return number == copy or (of != target and isinstance(holder.copies, Count) and holder.copies.si == 1)

    def zone_copies_touched(self, c: Measured, who: Who, scope: CopyScope | None = None) -> V:
        """A piece's COUNT of its own contact state per EACH_ITEM: in how many copies of that state's `within` zones
        it touches what the state names (`explain Measure` COUNT), from where each touch is (Touch.at)."""
        if scope is None:
            found = self._touched_zones(c, who)
        else:
            key = id(c), who.name, id(who.alliance), who.robot, "contact zones"
            found = self._shared_copy_answer(key, lambda: self._touched_zones(c, who))
        if isinstance(found, V):
            return found
        key = id(c), len(found)
        holds = self.copy_bounds.get(key)
        if holds is None:
            holds = self.copy_bounds[key] = c.holds(Count(len(found)))
        return V(holds and (scope is None or any(self._scoped_key(key, scope) for key in found)), True)

    def _touched_zones(self, c: Measured, who: Who) -> set | V:
        touches = [x for x in c.subject.test.conditions if type(x).__name__ == "Touches" and x.within]
        if len(touches) != 1 or len(c.subject.test.conditions) != 1:
            return unknown(f"a count of {c.subject.id} per item (one Touches with `within` is counted)")
        t = touches[0]
        found, answers = set(), []
        self.read(who.name)
        for e in self.world.edges(who.name):
            hit = self._hit(t.things, t.excludes, e.other, who)
            if hit.holds is not True:
                answers.append(hit) if hit.holds is None else None
                continue
            if e.at is None:
                return unknown(f"where the touch of {who.name} and {e.other} is made")
            for z in t.within:
                copies = self._zone_copies((z,), who, keys=True)
                if isinstance(copies, V):
                    return copies
                for key, pieces, tall in copies:
                    if self._partly(None, None, e.at, pieces, tall).holds:
                        found.add(key)
        if answers:
            return all_of(answers)
        return found

    def _copy_line(self, c: Measured, holder: tuple, got: list):
        """The log line one holder copy gives, None when it gives none, or a V when its places are unknown."""
        n = len(got)
        if c.groups is Groups.WHOLE:
            key = id(c), n
            holds = self.copy_bounds.get(key)
            if holds is None:
                holds = self.copy_bounds[key] = c.holds(Count(n))
            return {"count": 1, "copy": holder[2], "counted": n} if holds else None
        if c.groups is Groups.SETS:
            sets = groups_made(int(c.least.si), counted=n)
            return {"count": sets, "copy": holder[2], "counted": n} if sets else None
        places = [p for _, p in got]
        if any(p is None for p in places):
            return unknown(f"where along {_text(holder)} each counted copy is (copies of a Thing directly part of "
                           f"{holder[0]}, numbered along it)")
        runs = groups_made(int(c.least.si), copies=tuple(places))
        return {"count": runs, "copy": holder[2], "copies": sorted(set(places))} if runs else None

    def _copies_of(self, thing: Thing | Zone, who: Who):
        """The copies of the Thing (its members' for a group) the holder's count is taken in, as keys (of, alliance,
        copy): a field element's own copy; an alliance's (or robot's alliance's) copies."""
        places = self.ix.places(thing)
        if who.kind == "element":
            k = _key(who.name)
            return [k] if places & self.ix.wholes.get(k[0], frozenset()) else []
        out = []
        for row_id in sorted(places):
            row = self.ix.season.get(row_id)
            if isinstance(row, Thing) and row.kind is ThingKind.GROUPING:
                continue
            side = "none" if row.belongs is Belonging.SHARED else who.alliance.name.lower()
            copies = row.copies if isinstance(row.copies, Count) else None
            numbers = range(1, int(copies.si) + 1) if copies else sorted(
                {i.copy for i in self.ix.zone_items.get(row.id, [])})
            if not numbers:
                return unknown(f"how many copies {row.id} has")
            out += [(row.id, side, n) for n in numbers]
        return out

    def _in_copy(self, key: tuple, holder: tuple):
        """(in the holder copy: True, False or None, its place along it or None) for a field thing's key."""
        of, side, copy = key
        h_of, h_side, h_copy = holder
        if side != h_side and "none" not in (side, h_side):
            return False, None
        if of == h_of:
            return copy == h_copy, None
        if h_of not in self.ix.wholes.get(of, frozenset()):
            return False, None
        whole = self.ix.season.get(h_of)
        direct = any(getattr(w, "id", "") == h_of for w in self.ix.season.get(of).part_of)
        single = isinstance(whole.copies, Count) and int(whole.copies.si) == 1
        return (True if single else None), (copy if direct else None)

    def _items_on(self, subject: object, holder: tuple, who: Who, place: Thing | Zone):
        """[(in the counted state on the holder copy, place along it)] for each item that may be counted."""
        row = unwrap(subject)
        if isinstance(row, Achievement) and row.actor is Actor.ELEMENT:
            cache_key = row.id, holder
            candidates = self.element_candidates.get(cache_key)
            if candidates is None:
                candidates = self.element_candidates[cache_key] = []
                for k in self.ix.element_keys(row):
                    key = (k[0], "none" if k[1] is NA else k[1].name.lower(), k[2])
                    inside, place = self._in_copy(key, holder)
                    if inside is not False:
                        candidates.append((key_text(*k), inside, place))
            return [(unknown(f"which copy of {holder[0]} holds {text}") if inside is None
                     else self.held(row, text, None), place) for text, inside, place in candidates]
        if isinstance(row, Achievement) and row.actor is Actor.ROBOT:
            names = [n for n, r in self.world.robots.items() if r.alliance is who.alliance
                     and (who.kind != "robot" or n == who.name)]
            scope = self._scope(row, place, holder)
            return [(self._robot_copy(row, Who("robot", n, who.alliance, n, copy=scope), holder), None) for n in names]
        if isinstance(row, Achievement) and row.actor is Actor.PIECE:
            return [(all_of([self.piece_state(row, p, who.alliance, None), self._reaches_copy(p, holder, False)]), None)
                    for p in self.world.pieces]
        if isinstance(row, Piece) or row.id in self.ix.piece_groups:
            return [(all_of([V(row.id in self.ix.kinds.get(p.kind, ())), self._reaches_copy(n, holder, False)]), None)
                    for n, p in self.world.pieces.items()]
        return unknown(f"a count of {getattr(row, 'id', row)} per copy")

    def _robot_copy(self, state: Achievement, who: Who, holder: tuple, at: float | None = None) -> V:
        """A currently qualified robot whose locating condition holds at this copy."""
        held = self.held(state, who.name, at)
        if held.holds is False:
            return held
        if who.copy is None:
            return all_of([held, self._reaches_copy(who.name, holder, True)])
        key = state.id, who.name, who.copy
        if key in self.locating_robots:
            return unknown(f"{state.id} on {_text(holder)} (it names itself)")
        self.locating_robots.add(key)
        try:
            return all_of([held, self._copy_state(state, who, who.copy, locating_only=True)])
        finally:
            self.locating_robots.remove(key)

    def _reaches_copy(self, body: str, holder: tuple, through_partners: bool) -> V:
        """Whether a body touches (or rests on) the holder copy, directly or, for a robot, through robots of its
        alliance (asserted: touches are the engine's)."""
        seen, todo, answers = {body}, [body], []
        alliance = self.world.robots[body].alliance if body in self.world.robots else None
        while todo:
            here = todo.pop()
            self.read(here)
            for e in self.world.edges(here):
                if " " in e.other:
                    inside, _ = self._in_copy(_key(e.other), holder)
                    answers.append(V(inside, True) if inside is not None else unknown(
                        f"which copy of {holder[0]} {e.other} is"))
                elif through_partners and e.other not in seen and getattr(
                        self.world.robots.get(e.other), "alliance", None) is alliance:
                    seen.add(e.other)
                    todo.append(e.other)
        return any_of(answers) if answers else V(False, True)
