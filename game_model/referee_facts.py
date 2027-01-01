"""The referee's tests of one condition at one tick, from what the snapshots report: InZone from footprints, points and
the season's geometry; Touches from the asserted touches and supports; InState from the states it holds; Measured
counts and durations; AnyOf. Each answers True, False or undecided with the missing facts named (V), and says whether
it read an asserted fact."""

from . import plane
from .custody import InPersonCustody
from .field import Piece, Thing, Zone
from .quantities import Count, Duration
from .referee_answers import FALSE, TRUE, V, Who, all_of, allowed, any_of, negate, other, unknown  # noqa: F401
from .referee_counts import CopyCounts, CopyScope, _key
from .referee_index import Index, exact, role_of, sees
from .referee_running import RunningCounts
from .referee_world import SETTINGS, World, key_text
from .scoring import Achievement, AnyOf, Copy, InState, InZone, Measured, Touches, unwrap
from .field import ThisState
from .vocab import Actor, Alliance, Belonging, Blank, Groups, Measure, Per, Side, Support, Tested, ThingKind, \
    ZoneTest

NA = Blank.NOT_APPLICABLE
PAIRS = "the other robot of a state or rule between two robots (OTHER_ROBOT is not refereed in version 1)"


class Facts(CopyCounts, RunningCounts):
    """The tests, at the world's current tick, reading the states `values(state, holder, at)` holds.

    While a piece state is worked out it notes what its answer read: the bodies (`deps`), 'that robot' (`robot_read`:
    not the same for every robot) and a held state or the referee's clock (`volatile`: not the same later this tick,
    nor at the next snapshot). Running counts (referee_running) keep answers through the match from those notes."""

    def __init__(self, ix: Index, world: World, values, running: bool = True) -> None:
        self.ix, self.world, self.values = ix, world, values
        self.memo: dict = {}
        self.multi: dict = {}
        self.shapes: dict = {}
        self.holding: dict | None = None
        self.copy_sources: dict = {}
        self.copy_scopes: dict = {}
        self.copy_bounds: dict = {}
        self.copy_holders: dict = {}
        self.element_candidates: dict = {}
        self.locating_robots: set = set()
        self.shared_copy_answers: dict = {}
        self.copy_conditions: dict = {}
        self.deps: set | None = None
        self.robot_read = self.volatile = False
        self.itself = {sid: (unknown(f"{sid} (it names itself)"), frozenset(), True) for sid in ix.piece_states}
        self.running_start(running)

    def held(self, row: Achievement, holder: str, at: float | None) -> V:
        """A state as the referee holds it now (it may change later this tick)."""
        self.volatile = True
        return self.values(row, holder, at)

    def read(self, body: str) -> None:
        """Note that the answer being worked out read a body's facts or touches."""
        if self.deps is not None:
            self.deps.add(body)

    def new_tick(self, changed: set | None = None) -> None:
        """A new snapshot (`changed`: the bodies it may have changed), or the same one again (None)."""
        self.memo, self.multi, self.shapes, self.holding = {}, {}, {}, None
        self.shared_copy_answers = {}
        if changed is not None:
            self.forget(changed)

    def condition(self, c: object, who: Who, grace_at: float | None = None, excludes: tuple = ()) -> V:
        """One condition of a state, rule or tier, tested on `who`."""
        kind = type(c)
        if kind is InZone:
            return self.in_zone(c, who)
        if kind is Touches:
            return self.touches(c, who, excludes)
        if kind is InState:
            return self.in_state(c, who, grace_at)
        if kind is InPersonCustody:
            return self.in_person_custody(c, who)
        if kind is Measured:
            return self.measured(c, who)
        if kind is AnyOf:
            if who.copy is None or not self.binds(c, who.copy.places):
                return any_of([self.condition(x, who, grace_at, excludes) for x in c.cases])
            return any_of([self.condition(x, who, grace_at, excludes) if self.binds(x, who.copy.places)
                           else all_of([self.condition(x, who, grace_at, excludes),
                                        self._reaches_copy(who.name, who.copy.holder, who.kind == "robot")])
                           for x in c.cases])
        if isinstance(c, AnyOf):
            if who.copy is None or not self.binds(c, who.copy.places):
                return any_of([self.condition(x, who, grace_at, excludes) for x in c.cases])
            return any_of([self.condition(x, who, grace_at, excludes) if self.binds(x, who.copy.places)
                           else all_of([self.condition(x, who, grace_at, excludes),
                                        self._reaches_copy(who.name, who.copy.holder, who.kind == "robot")])
                           for x in c.cases])
        if isinstance(c, InZone):
            return self.in_zone(c, who)
        if isinstance(c, Touches):
            return self.touches(c, who, excludes)
        if isinstance(c, InState):
            return self.in_state(c, who, grace_at)
        if isinstance(c, Measured):
            return self.measured(c, who)
        return unknown(f"a {kind.__name__} (an effect officials judge)")

    def in_person_custody(self, c: InPersonCustody, who: Who) -> V:
        if who.kind != "piece" or self.world.people is None:
            return unknown("the match's registered people and observed piece custody")
        self.read(who.name)
        piece = self.world.pieces.get(who.name)
        custody = piece.person_custody if piece is not None else None
        if custody is None or custody.mode is not c.mode:
            return V(False, True)
        person = self.world.people[custody.person]
        return V(person.role == c.role.id and person.alliance in (who.alliance, NA), True)

    # ---- places

    def _footprint(self, part: object, who: Who):
        """(plan, band, point) of what is tested, or a V saying what is missing."""
        if who.kind == "piece":
            self.read(who.name)
            facts = self.world.pieces.get(who.name)
            return (None, None, facts.at) if facts else unknown(f"piece {who.name} on the field")
        if who.kind != "robot":
            return unknown(f"the place of {who.name} (only a robot or a piece has one)")
        role = role_of(part)
        if role is None:
            return unknown(f"a footprint for {part.id} (it plays no part role a snapshot gives)")
        self.read(who.name)
        place = self.world.robots[who.name].parts.get(role)
        if place is None or place.plan is None:
            return unknown(f"the footprint of part {role} of robot {who.name}")
        key = (who.name, role)
        shape = self.shapes.get(key)
        if shape is None:
            shape = self.shapes[key] = plane.ready(place.plan)
        return shape, place.band, None

    def _zone_copies(self, zones: tuple, who: Who, scope: CopyScope | None = None, keys: bool = False):
        """[((piece, outline) pairs, height matters)] for each copy of the zones named, or a V saying what is
        missing (the copies seen from each alliance are the Index's, worked out once)."""
        if self.ix.geometry is None:
            return unknown("the season's field geometry (it has none yet)")
        out = []
        for z in zones:
            if scope is not None and not self._binds(z, scope.target):
                continue
            if type(z) is Copy:
                zone, side = z.of, z.side
            else:
                zone, side = z, None
            items = self.ix.zone_copies.get((zone.id, id(side), id(who.alliance)))
            if items is None:
                items = self.ix.copies(zone, side, who.alliance)
            if type(items) is str:
                return unknown(items)
            for item, pieces, tall in items:
                if scope is not None or keys:
                    side = item.alliance.name.lower() if item.alliance is not NA else "none"
                    key = (item.of, side, item.copy)
                    if scope is not None and not self._scoped_key(key, scope):
                        continue
                if pieces is None:
                    self.read(SETTINGS)
                    name = self.world.settings.get(key_text(item.of, item.alliance, item.copy))
                    found = [c for c in item.configurations if c.name == name]
                    if not found:
                        return unknown(f"the setting of {key_text(item.of, item.alliance, item.copy)}")
                    pieces, tall = self.ix.ready(found[0].pieces), self.ix.tall(zone, found[0].pieces)
                out.append((key, pieces, tall) if keys else (pieces, tall))
        return out

    def in_zone(self, c: InZone, who: Who) -> V:
        if c.robot is not Tested.ACTOR:
            return unknown(PAIRS)
        scope = who.copy if who.copy is not None and self.binds(c, who.copy.places) else None
        shape, copies = self._footprint(c.part, who), self._zone_copies(c.zones, who, scope)
        if type(shape) is V:
            return shape
        if type(copies) is V:
            return copies
        plan, band, point = shape
        test = self._partly if c.test in (ZoneTest.PARTLY_IN, ZoneTest.NOT_IN) else self._entirely
        found = any_of([test(plan, band, point, pieces, tall) for pieces, tall in copies])
        return found if c.test in (ZoneTest.PARTLY_IN, ZoneTest.ENTIRELY_IN) else negate(found)

    def _height(self, band, pieces, tall: bool, inside: bool) -> V:
        if not tall:
            return TRUE
        if band is None:
            return unknown("the height band of part ROBOT (the zone is bounded in height)")
        low, high = min(p.band[0] for p, _ in pieces), max(p.band[1] for p, _ in pieces)
        fits = low <= band[0] and band[1] <= high if inside else band[0] < high and band[1] > low
        return V(fits)

    def _partly(self, plan, band, point, pieces, tall) -> V:
        """`plan` a ready outline, or `point` [x, y, z]; `pieces` (piece, ready outline) pairs."""
        if point is not None:
            return V(any(plane.contains_ready(o, point[:2]) and (not tall or p.band[0] <= point[2] <= p.band[1])
                         for p, o in pieces))
        over = [x for x in pieces if plane.overlaps_ready(plan, x[1])]
        return self._height(band, over, tall, False) if over else FALSE

    def _entirely(self, plan, band, point, pieces, tall) -> V:
        if point is not None:
            return self._partly(plan, band, point, pieces, tall)
        if not plane.covered_ready(plan, [o for _, o in pieces]):
            return FALSE
        return self._height(band, [x for x in pieces if plane.overlaps_ready(plan, x[1])], tall, True)

    # ---- contact and support

    def _part_ok(self, part: object, edge, who: Who, first: bool) -> V:
        if not first or who.kind != "robot" or (type(part) is Thing and part.kind is ThingKind.ROBOT):
            return TRUE
        role = role_of(part)
        left = {role_of(x) for x in getattr(part, "leaves_out", ())}
        if role is None and not left:
            return unknown(f"which part touches: {part.id} plays no part role a snapshot names")
        if not edge.part or (edge.part == "ROBOT" and role != "ROBOT"):
            return unknown(f"which part of robot {who.name} touches {edge.other}")
        return V(edge.part == role if role is not None else edge.part not in left)

    def touches(self, c: Touches, who: Who, excludes: tuple = ()) -> V:
        if c.robot is not Tested.ACTOR:
            return unknown(PAIRS)
        if c.support is Support.HANGING:
            return unknown(f"whether {who.name} hangs from what it touches (a support from above)")
        if c.support is Support.ALL:
            found = self._all_borne(c, who, who.name, frozenset())
        else:
            found = any_of(self._reached(c, who, excludes))
        found = V(found.holds, True, found.missing, found.call)
        return found if c.touching else negate(found)

    def _reached(self, c: Touches, who: Who, excludes: tuple) -> list:
        """One answer per touch reached from the tested one: directly, or through a chain of `via` bodies."""
        out, seen, todo = [], {who.name}, [(who.name, True)]
        while todo:
            here, first = todo.pop()
            self.read(here)
            for e in self.world.edges(here):
                if e.other == who.name:
                    continue
                if c.support is not Support.CONTACT and not e.held_up:
                    continue
                part = self._part_ok(c.part, e, who, first)
                if part.holds is False:
                    continue
                scope = who.copy if c.touching else None
                where = self._within(c.within, e, who, scope) if c.within else TRUE
                out.append(all_of([part, where, self._hit(c.things, c.excludes + excludes, e.other, who, scope)]))
                if c.via and e.other not in seen and any_of([self.match(x, e.other, who) for x in c.via]).holds:
                    seen.add(e.other)
                    todo.append((e.other, False))
        return out

    def _all_borne(self, c: Touches, who: Who, body: str, seen: frozenset) -> V:
        """Support ALL: every body holding this one up is one of `things`, or a `via` body itself so held."""
        self.read(body)
        held = [e for e in self.world.edges(body) if e.held_up]
        if not held:
            return FALSE
        answers = []
        for e in held:
            direct = self._hit(c.things, c.excludes, e.other, who, who.copy if c.touching else None)
            through = FALSE
            if c.via and e.other not in seen and any_of([self.match(x, e.other, who) for x in c.via]).holds:
                through = self._all_borne(c, who, e.other, seen | {body})
            answers.append(any_of([direct, through]))
        return all_of(answers)

    def _within(self, zones: tuple, edge, who: Who, scope: CopyScope | None = None) -> V:
        if edge.at is None:
            return unknown(f"where the touch of {who.name} and {edge.other} is made")
        bound = scope if scope is not None and any(self._binds(z, scope.places) for z in zones) else None
        copies = self._zone_copies(zones, who, bound)
        if type(copies) is V:
            return copies
        return any_of([self._partly(None, None, edge.at, pieces, tall) for pieces, tall in copies])

    def _hit(self, things: tuple, excludes: tuple, body: str, who: Who, scope: CopyScope | None = None) -> V:
        if excludes:
            out = negate(any_of([self.match(x, body, who) for x in excludes]))
            if out.holds is False:
                return out
            if not things:
                return out
            return all_of([out, any_of([self.match(x, body, who, scope) for x in things])])
        if not things:
            return TRUE
        if len(things) == 1:
            return self.match(things[0], body, who, scope)
        return any_of([self.match(x, body, who, scope) for x in things])

    def match(self, item: object, body: str, who: Who, scope: CopyScope | None = None) -> V:
        """Whether a body (a robot, a piece or a field thing's key) is what a reference names, seen from `who`."""
        itype = type(item)
        if itype is Tested:
            return unknown(PAIRS)
        has_space = " " in body
        if not has_space:  # a field thing's key names a fixed thing: matching it reads no body
            self.read(body)
        if itype is ThisState:
            robot = self.world.robots.get(body)
            if who.this is None or robot is None:
                return FALSE if robot is None else unknown(f"others in {who.state}")
            return V(body in who.this and sees(item.side, who.alliance, Belonging.EACH_ALLIANCE, robot.alliance))
        if itype is Copy:
            row, side = item.of, item.side
            rtype = type(row)
        else:
            row, side, rtype = item, None, itype
        if rtype is Thing:
            rk = row.kind
            if rk is ThingKind.PERSON:
                return unknown("facts about people (a snapshot holds none)")
            if rk is ThingKind.ROBOT:
                robot = self.world.robots.get(body)
                if robot is None or body == who.name:
                    return FALSE
                if side is None:
                    self.robot_read = True  # 'that robot'
                    return V(body == who.robot)
                return V(sees(side, who.alliance, 1, robot.alliance))
            if self.ix.is_place(row):
                return self._place_match(row, side, body, who, scope)
            piece = self.world.pieces.get(body)
            return V(piece is not None and row.id in self.ix.kinds.get(piece.kind, ())
                     and sees(side, who.alliance, row.belongs, piece.alliance))
        if rtype is Zone:
            return self._place_match(row, side, body, who, scope)
        if rtype is Piece:
            piece = self.world.pieces.get(body)
            return V(piece is not None and row.id in self.ix.kinds.get(piece.kind, ())
                     and sees(side, who.alliance, row.belongs, piece.alliance))
        if rtype is Achievement:
            return self._state_match(row, side, body, who, scope)
        return FALSE

    def _place_match(self, row: Thing | Zone, side, body: str, who: Who, scope: CopyScope | None) -> V:
        if " " in body:
            if scope is not None and self._binds(row, scope.places) and not self._scoped_key(_key(body), scope):
                return FALSE
            parts = body.split(" ", 2)
            of, alliance = parts[0], parts[1]
            al = Alliance.BLUE if alliance == "blue" else (Alliance.RED if alliance == "red" else NA)
            of_row = self.ix.season.rows.get(of)
            eff_belongs = (
                of_row.belongs
                if (side is None and row.belongs is Belonging.SHARED and al is not NA
                    and of_row is not None and getattr(of_row, "belongs", None) is not Belonging.SHARED)
                else row.belongs
            )
            return V(bool(self.ix.places(row) & self.ix.wholes.get(of, frozenset()))
                     and sees(side, who.alliance, eff_belongs, al))
        if type(row) is Zone:
            self.read(body)
            piece = self.world.pieces.get(body)
            point = piece.at if piece else None
            if point is None:
                return unknown(f"whether robot {body} is inside zone {row.id}")
            bound = scope if scope is not None and self._binds(row, scope.places) else None
            copies = self._zone_copies((row if side is None else Copy(of=row, side=side),), who, bound)
            return copies if type(copies) is V else any_of(
                [self._partly(None, None, point, pieces, tall) for pieces, tall in copies])
        return FALSE

    def _state_match(self, row: Achievement, side, body: str, who: Who, scope: CopyScope | None) -> V:
        views = [who.alliance] if side in (None, Side.OWN) else [other(who.alliance)] if side is Side.OPPONENT else [
            Alliance.RED, Alliance.BLUE]
        self.read(body)
        if row.actor is Actor.PIECE:
            if body not in self.world.pieces:
                return FALSE
            robot = who.name if who.kind == "robot" else who.robot
            bound = scope if scope is not None and self.binds(row, scope.places) else None
            if bound is not None and not self.binds(row, bound.target):
                return FALSE
            return any_of([self.piece_state(row, body, v, robot, bound) for v in views])
        if row.actor is Actor.ROBOT:
            r = self.world.robots.get(body)
            if r is None or body == who.name or r.alliance not in views:
                return FALSE
            return self.held(row, body, None)
        if row.actor is Actor.ELEMENT and " " in body:
            of = body.split(" ")[0]
            things = set().union(*(self.ix.places(t) for t in row.test.involves if isinstance(t, Thing)))
            if not things & self.ix.wholes.get(of, frozenset()):
                return FALSE
            return self.held(row, body, None)
        return FALSE

    # ---- states and amounts

    def in_state(self, c: InState, who: Who, grace_at: float | None) -> V:
        state = c.state
        if c.robot is not Tested.ACTOR or isinstance(state, ThisState):
            return unknown(PAIRS)
        row, side = (state.of, state.side) if type(state) is Copy else (state, None)
        if row.actor is Actor.ROBOT:
            if side is not None or who.kind != "robot":
                v = unknown(PAIRS)
            elif c.holds and who.copy is not None and self.binds(row, who.copy.places):
                v = self._robot_copy(row, who, who.copy.holder, grace_at)
            else:
                v = self.held(row, who.name, grace_at)
        elif row.actor is Actor.ALLIANCE:
            v = any_of([self.held(row, a.name, grace_at) for a in allowed(side, who.alliance, 1) if a is not NA])
        elif row.actor is Actor.ELEMENT:
            keys = [key_text(*k) for k in self.ix.element_keys(row)
                    if sees(side, who.alliance, Belonging.SHARED if k[1] is NA else Belonging.EACH_ALLIANCE, k[1])]
            v = any_of([self.held(row, k, grace_at) for k in keys]) if keys else unknown(f"a copy of {row.id}")
        elif row.actor is Actor.PIECE and who.kind == "piece":
            scope = who.copy if c.holds and who.copy is not None and self.binds(row, who.copy.places) else None
            v = FALSE if scope is not None and not self.binds(row, scope.target) else self.piece_state(
                row, who.name, who.alliance, who.robot, scope, at=grace_at)
        else:
            v = unknown(f"{row.id}: a {row.actor.name.lower()} state (a snapshot holds no such facts)")
        return v if c.holds else negate(v)

    def piece_state(self, state: Achievement, piece: str, view: object, robot: str | None,
                    scope: CopyScope | None = None, *, at: float | None = None) -> V:
        """Whether a piece is in a piece state, read from alliance `view`, 'that robot' being `robot`. An answer that
        read neither 'that robot' nor anything volatile is kept for every robot this tick. Event reads use their own
        time."""
        shared = (state.id, piece, id(view))
        if scope is not None:
            shared += (id(scope),)
        if at is not None:
            shared += ("event time", at)
        found = self.memo.get(shared)
        if found is None:
            found = self.memo.get(shared + (robot,))
            if found is not None:
                self.robot_read = True  # it read 'that robot' or something volatile, or names itself
        if found is not None:
            v, deps, volatile = found
            self.volatile = self.volatile or volatile
            if self.deps is not None:
                self.deps |= deps
            return v
        key = shared + (robot,)
        self.memo[key] = self.itself[state.id]
        outer = (self.deps, self.robot_read, self.volatile)
        self.deps, self.robot_read, self.volatile = {piece}, False, False
        facts, test = self.world.pieces.get(piece), state.test
        kinds, asserted_only, history = self.ix.piece_states[state.id]
        if facts is None or kinds.isdisjoint(self.ix.kinds.get(facts.kind, ())):
            v = FALSE
        elif asserted_only:
            self.volatile = True  # the referee's clock, which moves within a tick (the checks before it)
            v = self.values.asserted_piece(state, piece, at)
        elif history:
            v = unknown(f"{state.id}: a piece state with a history (officials see it)")
        else:
            who = Who("piece", piece, view if view is not NA else facts.alliance, robot, copy=scope)
            checks = test.conditions if test.person_custody is NA else (*test.conditions, test.person_custody)
            v = all_of([self.condition(c, who, at) for c in checks]) if scope is None else self._copy_state(
                state, who, scope)
        entry = (v, frozenset(self.deps), self.volatile)
        self.memo[key] = entry
        if not self.robot_read and not self.volatile:
            self.memo[shared] = entry  # the same for every robot now
        deps, robot_read, volatile = outer
        if deps is not None:
            deps |= entry[1]
        self.deps, self.robot_read, self.volatile = deps, robot_read or self.robot_read, volatile or entry[2]
        return v

    def _copy_state(self, state: Achievement, who: Who, scope: CopyScope, locating_only: bool = False) -> V:
        """A positive per-copy proof needs every condition. Test the conditions that locate the piece first."""
        key = state.id, scope.places
        test = state.test
        checks = test.conditions if test.person_custody is NA else (*test.conditions, test.person_custody)
        conditions = self.copy_conditions.get(key)
        if conditions is None:
            bound, shared = [], []
            for i, c in enumerate(checks):
                (bound if self.binds(c, scope.places) else shared).append((i, c))
            conditions = self.copy_conditions[key] = bound, shared
        answers = [None] * len(checks)
        for i, c in conditions[0]:
            answer = self.condition(c, who)
            if answer.holds is False:
                return answer
            answers[i] = answer
        if locating_only:
            return all_of([answers[i] for i, _ in conditions[0]])
        for i, c in conditions[1]:
            key = id(c), who.name, id(who.alliance), who.robot
            answers[i] = self._shared_copy_answer(key, lambda: self.condition(
                c, Who(who.kind, who.name, who.alliance, who.robot)))
        return all_of(answers)

    def _shared_copy_answer(self, key: tuple, work):
        """Keep a fact read the same way for every copy this tick, with the dependencies that produced it."""
        found = self.shared_copy_answers.get(key)
        if found is not None:
            v, deps, robot_read = found
            self.deps.update(deps)
            self.robot_read |= robot_read
            return v
        outer = self.deps, self.robot_read, self.volatile
        self.deps, self.robot_read, self.volatile = set(), False, False
        v = work()
        if not self.volatile:
            self.shared_copy_answers[key] = v, frozenset(self.deps), self.robot_read
        deps, robot_read, volatile = outer
        deps.update(self.deps)
        self.deps, self.robot_read, self.volatile = deps, robot_read or self.robot_read, volatile or self.volatile
        return v

    def measured(self, c: Measured, who: Who) -> V:
        subject, per = c.subject, tuple(c.per)
        if c.measure is Measure.COUNT and who.kind != "piece":
            self.volatile = True  # a count is kept running on its own (referee_running), not inside another answer
        if c.measure is Measure.COUNT and any(isinstance(p, (Thing, Zone)) for p in per):
            return self.per_copy(c, who)
        if c.measure is Measure.COUNT and who.kind == "piece" and per == (Per.EACH_ITEM,) and isinstance(
                subject, Achievement) and subject.actor is Actor.PIECE:
            scope = who.copy if who.copy is not None and self.binds(c, who.copy.places) else None
            return self.zone_copies_touched(c, who, scope)
        if c.groups is not Groups.WHOLE:
            return unknown(f"a count of {subject.id} in groups ({c.groups.name})")
        if c.measure is Measure.DURATION and isinstance(subject, Achievement):
            self.volatile = True
            run, now = self.values.track(subject, who.name), self.values(subject, who.name, None)
            if run is None and now.holds is None:
                return all_of([now])
            return V(c.holds(Duration(exact(run or 0.0))), now.asserted, (), now.call)
        if c.measure is not Measure.COUNT:
            return unknown(f"the {c.measure.name} of {subject.id}")
        if per == (Per.EACH_ALLIANCE,) and who.kind in ("alliance", "robot"):
            alliance, robot = who.alliance, None
        elif per in ((Per.EACH_ROBOT,), (Per.EACH_ITEM,)) and who.kind == "robot":
            alliance, robot = who.alliance, who.name
        else:
            return unknown(f"a count of {subject.id} per {', '.join(getattr(p, 'name', getattr(p, 'id', '')) for p in per)}")
        found = self.count(subject, alliance, robot)
        if isinstance(found, V):
            return found
        n, asserted, called, undecided = found
        return undecided if undecided is not None else V(c.holds(Count(n)), asserted, (), called)

    def count(self, subject: object, alliance: object, robot: str | None):
        """The count, whether counted items rest on assertions or officials' calls, and any undecided answer.
        Return a V if the items cannot be counted. Piece state counts use the running tally."""
        self.volatile = True  # a count is kept running on its own, not inside another answer
        if type(subject) is Achievement and subject.actor is Actor.PIECE:
            return self.tally(subject, alliance, robot)
        row = subject.of if type(subject) is Copy else subject
        rtype = type(row)
        if robot is not None and rtype is not Achievement and (
                rtype is Piece or row.id in self.ix.piece_groups):
            if self.holding is None:  # each robot's pieces, by kind, once a snapshot
                self.holding = {}
                for p in self.world.pieces.values():
                    self.holding.setdefault(p.holder, []).append(p.kind)
            return sum(1 for k in self.holding.get(robot, ()) if row.id in self.ix.kinds.get(k, ())), False, False, None
        items = self.counted(subject, alliance, robot)
        if type(items) is V:
            return items
        if any(v.holds is None for v in items):
            return 0, False, False, all_of([v for v in items if v.holds is None])
        matched = [v for v in items if v.holds]
        return len(matched), any(v.asserted for v in matched), any(v.call for v in matched), None

    def counted(self, subject: object, alliance: object, robot: str | None):
        """One answer per item that may be counted: robots, or pieces."""
        if isinstance(subject, Achievement) and subject.actor is Actor.ROBOT:
            names = [n for n, r in self.world.robots.items() if r.alliance is alliance and (robot in (None, n))]
            return [self.held(subject, n, None) for n in names]
        if isinstance(subject, Achievement) and subject.actor is Actor.PIECE:
            memo, sid, view, out = self.memo, subject.id, id(alliance), []
            for p in self.world.pieces:  # piece_state, with its shared answers looked up here
                v = memo.get((sid, p, view))
                out.append(self.piece_state(subject, p, alliance, robot) if v is None else v)
            return out
        if isinstance(subject, Achievement) and subject.actor is Actor.ELEMENT and robot is None:
            return [self.held(subject, key_text(*k), None) for k in self.ix.element_keys(subject)
                    if k[1] in (alliance, NA)]
        row = unwrap(subject)
        pieces = isinstance(row, Piece) or row.id in self.ix.piece_groups
        if pieces and robot is not None:
            return [V(p.holder == robot and row.id in self.ix.kinds.get(p.kind, ())) for p in self.world.pieces.values()]
        return unknown(f"a count of {getattr(row, 'id', row)}")
