"""Running counts of piece states, and answers kept, through one match (owner: aim at meaningful numbers quickly).

A Measured COUNT of a piece state, per alliance or robot, counts every piece on the field. Each count is a tally kept
for the match: the answer for each piece, with the bodies that answer read (its own facts, the touches it followed,
the bodies it matched). At each snapshot only the answers that read a body the snapshot may have changed
(World.changed) are worked out again, and answers that read a held state or the referee's clock (volatile) every
time. A setting given clears every tally. Nothing is kept between matches. With `running` off, every tally is worked
out in full at every snapshot: the oracle the running counts are checked against (`test_referee_running`).

The same holds for whole answers (`carried`): a state's condition answers for one holder, or a rule's for one robot,
are kept while no body they read changes and they read nothing volatile (a held state, the clock, a count)."""

from .referee_answers import V, all_of
from .referee_counts import _key
from .referee_world import SETTINGS


class Tally:
    """One count's answers by piece, and how many hold, hold on asserted facts, or are undecided."""
    __slots__ = ("answers", "dirty", "volatile", "true", "said", "call", "none", "tick")

    def __init__(self) -> None:
        self.answers: dict = {}
        self.dirty: set = set()
        self.volatile: set = set()
        self.true = self.said = self.call = self.none = 0
        self.tick = -1

    def add(self, v: V, sign: int) -> None:
        if v.holds is True:
            self.true += sign
            self.said += sign if v.asserted else 0
            self.call += sign if v.call else 0
        elif v.holds is None:
            self.none += sign


class RunningCounts:
    """Mixed into Facts: it reads self.world and self.piece_state, and the flags piece_state keeps (deps,
    robot_read, volatile)."""

    def running_start(self, running: bool) -> None:
        self.running, self.tallies, self.watch, self.tick_no, self.order = running, {}, {}, 0, None
        self.kept, self.kept_watch, self.on_keys, self.in_copy = {}, {}, None, {}

    def carried(self, key: tuple, work):
        """`work()`'s answer, kept through the match while no body it read changes, unless it read something
        volatile (then worked out at every snapshot)."""
        if self.running:
            found = self.kept.get(key)
            if found is not None:
                return found
        saved = (self.deps, self.robot_read, self.volatile)
        self.deps, self.robot_read, self.volatile = set(), False, False
        answer = work()
        deps, volatile = self.deps, self.volatile
        self.deps, self.robot_read, self.volatile = saved
        if self.running and not volatile:
            self.kept[key] = answer
            for body in deps:
                self.kept_watch.setdefault(body, set()).add(key)
        return answer

    def forget(self, changed: set) -> None:
        """At a new snapshot: mark the answers that read a body it may have changed."""
        self.tick_no += 1
        self.order = self.on_keys = None
        if not self.running or SETTINGS in changed:
            self.tallies, self.watch, self.kept, self.kept_watch = {}, {}, {}, {}
            return
        for body in changed:
            for key in self.kept_watch.pop(body, ()):
                self.kept.pop(key, None)
            for key, piece in self.watch.pop(body, ()):
                tally = self.tallies.get(key)
                if tally is not None:
                    tally.dirty.add(piece)

    def tally(self, subject, alliance: object, robot: str | None) -> tuple:
        """(how many pieces are in the piece state, whether one of them rests on an asserted fact, the undecided
        answers joined or None), counted from alliance `alliance`'s view, 'that robot' being `robot`."""
        tally, undecided = self._kept((subject.id, id(alliance), robot, None), subject, alliance, robot, None)
        return tally.true, tally.said > 0, undecided

    def copy_tally(self, subject, alliance: object, holder: tuple, scope) -> tuple:
        """The same for the pieces in the piece state on one copy of a Thing (`holder`: its key, referee_counts):
        (how many, whether one rests on an asserted fact, whether one on an officials' call, undecided or None)."""
        tally, undecided = self._kept((subject.id, id(alliance), None, holder, id(scope)),
                                     subject, alliance, None, holder, scope)
        return tally.true, tally.said > 0, tally.call > 0, undecided

    def _kept(self, key: tuple, subject, alliance: object, robot: str | None, holder: tuple | None,
              scope=None) -> tuple:
        tally = self.tallies.get(key)
        if tally is None:
            tally = self.tallies[key] = Tally()
        if tally.tick != self.tick_no:
            tally.tick = self.tick_no
            todo = tally.dirty | tally.volatile
            tally.dirty = set()
            self._refresh(key, tally, todo, subject, alliance, robot, holder, scope)
            if holder is not None and self.running and (scope is None or not scope.needs_position_or_chain):
                missing = {p for p in self._on_copy(holder) if p not in tally.answers}
            elif len(tally.answers) != len(self.world.pieces):
                missing = {p for p in self.world.pieces if p not in tally.answers}
            else:
                missing = set()
            self._refresh(key, tally, missing, subject, alliance, robot, holder, scope)
        undecided = None
        if tally.none:
            answers = tally.answers
            undecided = all_of([answers[p] for p in self.world.pieces if p in answers and answers[p].holds is None])
        return tally, undecided

    def _on_copy(self, holder: tuple) -> list:
        """The pieces touching (or resting on) a field thing's key that may be in the holder copy: any other piece
        is not on it (its answer is False), so a count per copy works out only these. Found once a snapshot."""
        if self.on_keys is None:
            self.on_keys = {}
            for p in self.world.pieces:
                for e in self.world.edges(p):
                    if " " in e.other:
                        self.on_keys.setdefault(e.other, []).append(p)
        out = []
        for text, pieces in self.on_keys.items():
            inside = self.in_copy.get((text, holder))
            if inside is None:
                inside = self.in_copy[(text, holder)] = self._in_copy(_key(text), holder)[0] is not False
            if inside:
                out += pieces
        return out

    def _refresh(self, key: tuple, tally: Tally, todo: set, subject, alliance: object, robot: str | None,
                 holder: tuple | None, scope) -> None:
        """Work out again the answers of these pieces, in the order the field lists them."""
        if not todo:
            return
        if self.order is None:
            self.order = {p: i for i, p in enumerate(self.world.pieces)}
        last = len(self.order)
        for piece in sorted(todo, key=lambda p: self.order.get(p, last)):
            old = tally.answers.pop(piece, None)
            if old is not None:
                tally.add(old, -1)
            tally.volatile.discard(piece)
            if piece not in self.world.pieces:
                continue
            saved = (self.deps, self.robot_read, self.volatile)
            self.deps, self.robot_read, self.volatile = set(), False, False
            if holder is None or scope is not None:
                v = self.piece_state(subject, piece, alliance, robot, scope)
            else:  # as referee_counts._items_on: in the state, and touching (or resting on) the holder copy
                v = all_of([self.piece_state(subject, piece, alliance, None), self._reaches_copy(piece, holder, False)])
            deps, volatile = self.deps, self.volatile
            self.deps, self.robot_read, self.volatile = saved
            tally.answers[piece] = v
            tally.add(v, 1)
            if volatile:
                tally.volatile.add(piece)
            for body in deps:
                self.watch.setdefault(body, set()).add((key, piece))
