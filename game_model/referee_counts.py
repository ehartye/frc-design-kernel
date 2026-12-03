"""Counts per copy of a Thing (a Measured COUNT whose `per` names a Thing or Zone beside EACH_ALLIANCE or EACH_ROBOT,
or alone in a field element's own state): for each copy of that Thing, the robots, pieces or field-element copies on
it in the counted state, each counted once; the condition holds where a copy's count is in bounds (Groups.WHOLE),
makes a set (SETS) or a run of adjacent copies along it (RUNS, the copies numbered along the copy holding them). The
lines a match log gives for the state (one per copy) are kept for the state being worked out (`multi`)."""

from .field import Piece, Thing, Zone
from .measures import groups_made
from .quantities import Count
from .referee_answers import FALSE, V, Who, all_of, any_of, unknown
from .referee_world import key_text
from .scoring import Achievement, Measured, unwrap
from .vocab import Actor, Belonging, Blank, Groups, ThingKind

NA = Blank.NOT_APPLICABLE


def _text(key: tuple) -> str:
    return f"{key[0]} {key[1]} {key[2]}"


def _key(text: str) -> tuple:
    of, alliance, copy = text.split(" ")
    return of, alliance, int(copy)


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
        holders = self._copies_of(things[0], who)
        if isinstance(holders, V):
            return holders
        answers, lines = [], []
        row = unwrap(c.subject)
        for holder in holders:
            if isinstance(row, Achievement) and row.actor is Actor.PIECE:  # a running tally (referee_running)
                n, said, call, undecided = self.copy_tally(row, who.alliance, holder)
                if undecided is not None:
                    answers.append(undecided)
                    continue
                got, asserted = [(None, None)] * n, (said, call)
            else:
                items = self._items_on(c.subject, holder, who)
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
                lines.append(line)
        if who.state:
            self.multi[(who.state, who.name)] = lines
        return any_of(answers) if answers else FALSE

    def zone_copies_touched(self, c: Measured, who: Who) -> V:
        """A piece's COUNT of its own contact state per EACH_ITEM: in how many copies of that state's `within` zones
        it touches what the state names (`explain Measure` COUNT), from where each touch is (Touch.at)."""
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
                copies = self._zone_copies((z,), who)
                if isinstance(copies, V):
                    return copies
                found |= {(unwrap(z).id, i) for i, (pieces, tall) in enumerate(copies)
                          if self._partly(None, None, e.at, pieces, tall).holds}
        if answers:
            return all_of(answers)
        return V(c.holds(Count(len(found))), True)

    def _copy_line(self, c: Measured, holder: tuple, got: list):
        """The log line one holder copy gives, None when it gives none, or a V when its places are unknown."""
        n = len(got)
        if c.groups is Groups.WHOLE:
            return {"count": 1, "copy": holder[2], "counted": n} if c.holds(Count(n)) else None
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

    def _items_on(self, subject: object, holder: tuple, who: Who):
        """[(in the counted state on the holder copy, place along it)] for each item that may be counted."""
        row = unwrap(subject)
        if isinstance(row, Achievement) and row.actor is Actor.ELEMENT:
            out = []
            for k in self.ix.element_keys(row):
                key = (k[0], "none" if k[1] is NA else k[1].name.lower(), k[2])
                inside, place = self._in_copy(key, holder)
                if inside is False:
                    continue
                out.append((unknown(f"which copy of {holder[0]} holds {key_text(*k)}") if inside is None
                            else self.held(row, key_text(*k), None), place))
            return out
        if isinstance(row, Achievement) and row.actor is Actor.ROBOT:
            names = [n for n, r in self.world.robots.items() if r.alliance is who.alliance
                     and (who.kind != "robot" or n == who.name)]
            return [(all_of([self.held(row, n, None), self._reaches_copy(n, holder, True)]), None) for n in names]
        if isinstance(row, Achievement) and row.actor is Actor.PIECE:
            return [(all_of([self.piece_state(row, p, who.alliance, None), self._reaches_copy(p, holder, False)]), None)
                    for p in self.world.pieces]
        if isinstance(row, Piece) or row.id in self.ix.piece_groups:
            return [(all_of([V(row.id in self.ix.kinds.get(p.kind, ())), self._reaches_copy(n, holder, False)]), None)
                    for n, p in self.world.pieces.items()]
        return unknown(f"a count of {getattr(row, 'id', row)} per copy")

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
