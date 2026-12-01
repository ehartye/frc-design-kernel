"""Rows for what alliances achieve, what it is worth, the ceilings on it, and penalties."""

from dataclasses import field

from .base import Checked, Fact, Record, record
from .field import (INSTEAD_DOC, PART_KINDS, PLAYERS, CheckedAt, CountedUntil, EventKind, Period, Piece, Thing,
                    ThisState, Zone, is_kind, kinds_of, same_kind)
from .quantities import Count, Duration, Instant, OtherCredit, Points, Quantity, RankingPoints
from .typecheck import FieldError, check_bounds, within
from .measures import NEEDS_REFERENCE
from .vocab import (Actor, Basis, Belonging, Blank, Edges, Groups, Judge, MatchLevel, Measure, Nature, Per,
                    Result, Side, Support, Tested, ThingKind, Unbounded, Whose, ZoneTest)


def has_owner(row: object) -> bool:
    """True for a row with a copy per owner: a Thing, Zone or Piece not SHARED; a state of such a one or of a robot."""
    if isinstance(row, (Thing, Zone, Piece)):
        return row.belongs is not Belonging.SHARED
    if isinstance(row, Achievement):
        if row.actor is Actor.PIECE:
            return any(has_owner(k) for k in row.test.involves if is_kind(k))
        if row.actor in (Actor.ELEMENT, Actor.PART):
            return any(has_owner(k) for k in row.test.involves if isinstance(k, Thing))
        return True
    return False


def side_relative(state: object, seen: frozenset = frozenset()) -> bool:
    """True for a state whose definition names copies by side (or, for a piece state, 'that robot' bare), directly
    or through states it names: such a state of SHARED pieces is read from the one a row using it is about."""
    if not isinstance(state, Achievement) or not isinstance(state.test, Observed) or state.id in seen:
        return False
    items = list(state.test.involves)
    for c in state.test.defining:
        items += [x for n in ("zones", "things", "excludes", "via", "within") for x in getattr(c, n, ())]
        items += [c.state] if isinstance(c, InState) else [c.subject] if isinstance(c, Measured) else []
    that = state.actor is Actor.PIECE  # 'that robot' (bare) is read from the user's side, so a Copy flips it
    return any((isinstance(x, Copy) and x.side in (Side.OWN, Side.OPPONENT)) or side_relative(x, seen | {state.id})
               or (that and isinstance(x, Thing) and x.kind in (ThingKind.ROBOT, ThingKind.PERSON)) for x in items)


@record
class Copy(Checked):
    """Whose copy of a row that exists once per owner (each alliance's, team's or robot's; pieces of each
    alliance; a state of such pieces, of a robot, of a person or of an alliance), seen from the one the row is
    about: the robot, person or equipment a rule or condition tests (an opponent's bumpers: Copy(bumpers,
    OPPONENT)); for a fact, the owner of its own subject (the bin's center to the OPPONENT's perch). Every field
    that accepts a Copy needs one for such a row, and takes a SHARED row bare (it has one meaning). A state of
    SHARED pieces (or of a SHARED element) whose definition names sides ('scored in a bin: not touching a robot of
    that alliance') is named bare for the one the row is about, and Copy(state, OPPONENT) or ANY reads it as the
    other alliance, or either, would ('a ball scored in an opponent's bin')."""
    of: Thing | Zone | Piece | Achievement = field(doc="The row that has a copy per owner.")
    side: Side = field(doc="Which copies: OWN, OPPONENT or ANY, seen from the one the row is about; SAME_COPY only "
                           "in a Requirement's conditions (`explain Side`).")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if not has_owner(self.of) and self.side is not Side.SAME_COPY:
            relative = side_relative(self.of)
            if relative and self.side is not Side.OWN:
                return
            raise FieldError(f"Copy: {self.of.id!r} is SHARED (one set of copies for everyone); name it bare, without "
                             f"Copy" + (". Its definition names sides, so bare it is read from the one the row is "
                                        "about; Copy(it, OPPONENT) reads it as the other alliance would ('scored in an "
                                        "opponent's bin'), ANY as either" if relative else ""))


@record
class Observed(Checked):
    """The achievement is seen and recorded during play (or, for a part state, at inspection). A match log lists
    each time it happens."""
    BARE = {"involves": lambda x: is_kind(x) or isinstance(x, Thing)}
    nature: Nature = field(doc="A happening (each time counts) or a state (checked at one moment).")
    judged_by: Judge = field(doc="Who decides that it happened or holds.")
    involves: tuple[Thing | Zone | Piece | Achievement | Copy, ...] = field(
        doc="What it concerns that no condition holds: the pieces and places of an alliance's scoring event or "
            "state ('a crate entering its bin': Copy(crate, ANY), Copy(bin, OWN)); piece states ('only crates that "
            "never touched the floor'); what a robot's state relates to other than by place or contact ('pinning "
            "an opponent': Copy(robot, OPPONENT), the robot it acts on, touched as Tested.OTHER_ROBOT; a crate "
            "'the robot controls': the robot bare). A row named in `conditions` is not repeated here. Whose copies "
            "is seen from the one in it; for a piece state, from the one a row using it is about. Bare only: a "
            "piece state's kinds (a Piece or GROUPING) and, there, the robot that row is about; the element or "
            "part an element or part state is about; a SHARED row. `score` does not read this list. Empty (the "
            "default) is allowed, except for a piece, element or part state.", default=())
    conditions: tuple[InState | InZone | Touches | Measured | AnyOf, ...] = field(
        doc="What must hold (all of it) when it happens or is checked, each tested on Tested.ACTOR (the one in it): "
            "a rule's four kinds of condition, and AnyOf for 'A, or B' (`explain AnyOf`). Its own or its alliance's states, InState: 'scored while its "
            "alliance surges' (True), 'while not surging' (False); an element state through Copy ('while its bin "
            "is full'); for a piece, another state of the same piece ('not already scored above': False). For a "
            "robot's, person's, part's or piece's state, where it is and what it touches: 'out of its start zone' "
            "InZone(ACTOR, robot, NOT_IN, Copy(start, OWN)); 'hanging from a perch set high' "
            "Touches(things=(Copy(perch set high, OWN),)); 'touching nothing but its perch and pieces' "
            "Touches(things=(), excludes=(those), touching=False). How much it has, Measured: 'controlling 2 or "
            "more crates' (COUNT of the piece state 'controlled by the robot', per EACH_ROBOT, least 2). An "
            "alliance's takes alliance and element states and counts per EACH_ALLIANCE. `score` refuses a log "
            "listing it where a state it needs (True) is not listed; places, contact and amounts are the "
            "officials' to see. Empty (the default): none.",
        default=())
    begun_by: tuple[InState | InZone | Touches | Measured, ...] = field(
        doc="For a state that begins on one condition and then runs on others ('the pin count begins at a pin, by "
            "contact, then runs while the two robots are within 2 m, touching or not'): what must also hold at the "
            "moment an occurrence begins, each tested on Tested.ACTOR like `conditions`. Once begun, the occurrence "
            "holds while `conditions` hold and no Pause of `pauses` is on, and is paused otherwise (a DURATION "
            "counts only unpaused time); it ends when `ended_by` holds, when a Pause outlasts its ends_after (or "
            "its on_any holds past ends_after_held), or "
            "when a pause of its conditions outlasts the state's TIME_BETWEEN Dimension (with none, such a pause "
            "never ends it), and the next occurrence needs these again. `timeline` follows one through a worked "
            "case. Empty (the default): an occurrence begins whenever its conditions hold.",
        default=())
    pauses: tuple[Pause, ...] = field(
        doc="For a state with `begun_by`: each way its count pauses that the sources state with its own end ('the "
            "count pauses once they are 2 m apart until the pinning robot moves back within 2 m, and ends if that "
            "lasts more than 3 s'; 'a re-pin within 3 s resumes the count'): what starts the pause, what resumes "
            "the count, whose movement must, and how long the pause may last (`explain Pause`). A plain 'pauses "
            "while ...' that resumes as soon as the words hold again is `conditions` held False. Empty (the "
            "default): none.",
        default=())
    decided_at: Instant | Blank = field(
        doc="For a state fixed at one moment ('a driver who started the match in the side station'): the moment, "
            "in seconds on the match clock (0: the start), its conditions are tested, once, or, with none, its "
            "judge decides ('declared bypassed before the match': 0; 'the alliance found to score more in the "
            "opening': the opening's end); it then holds, or not, to the end of the match, so a rule using it "
            "still binds after the one in it moves. Blank.NOT_APPLICABLE (the default): tested whenever used.",
        default=Blank.NOT_APPLICABLE)
    when: tuple[Period, ...] = field(
        doc="The only periods in which it can happen or hold, when its own definition names a time ('pressing the "
            "call button in the first 30 s of Main'): an occurrence at another time is not this achievement for "
            "anything that uses it (a threshold counting it, a Store, a condition). Write a WINDOW Period for an "
            "unnamed stretch. Not the periods its points are credited to: that is Award.during. A state that still "
            "counts after its time ('a partner pushed in the closing window', named by a state checked later) is "
            "`ever_in` instead. A match log lists it under one of these (or a period inside one), or under a credit "
            "period of its own Award that shares time with them; `score` refuses any other. Empty (the default): "
            "any time.",
        default=())
    ever_in: tuple[Period, ...] = field(
        doc="For a state that counts once it has held ('a partner pushed by an opponent during the closing window', "
            "'a robot that has tipped over'): the periods in which its conditions are tested; from the first moment "
            "they hold in one of them, the state holds to the end of the match for every row that names it, "
            "whatever happens later (list every phase for 'at any time'). A match log lists it under the period it "
            "began in. Empty (the default): it holds only while its conditions hold.",
        default=())
    ended_by: tuple[InState | InZone | Touches | Measured, ...] = field(
        doc="What ends an occurrence of the state for good, each tested on Tested.ACTOR like `conditions`: while "
            "any holds, it is not in the state, and an occurrence it stops is over, so a later one is new however "
            "soon it begins (no Pause or TIME_BETWEEN Dimension joins across it). 'The count pauses once they are "
            "apart, but ends for good if the holder is itself held': the pause is a Pause or a condition, 'itself "
            "held' is here (InState of ThisState(OPPONENT)). Empty (the default): none.",
        default=())
    one_alliance: bool = field(
        doc="True for an alliance state that only one alliance can hold in a match, because it compares them or "
            "the field picks one ('the alliance that scored more in the opening, or the one the field picks on a "
            "tie'): `score` refuses a log that lists it for both. False (the default): each alliance may hold it.",
        default=False)

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if isinstance(self.decided_at, Instant):
            if self.nature is not Nature.STATE or self.when or self.decided_at.si < 0:
                raise FieldError("Observed.decided_at: a STATE decided once at a moment on the match clock (0 or "
                                 "later), by its conditions or, with none, by its judge, then held to the end; it "
                                 "has no `when` (the rule using it says when it applies)")
        if self.ever_in and (self.nature is not Nature.STATE or self.when or not self.conditions
                             or isinstance(self.decided_at, Instant) or self.ended_by or self.begun_by):
            raise FieldError("Observed.ever_in: a STATE with conditions, held from the first moment it holds in "
                             "these periods to the end of the match; never with `when` ('only then'), `decided_at` "
                             "('at that moment') or an end: a state that begins on one condition and holds until "
                             "another is `begun_by` with `ended_by`")
        if (self.ended_by or self.begun_by) and self.nature is not Nature.STATE or self.begun_by and isinstance(
                self.decided_at, Instant):
            raise FieldError("Observed.ended_by, begun_by: only a STATE has occurrences that begin and end, and one "
                             "decided once at a moment (`decided_at`) does not begin again")
        if self.pauses and not self.begun_by:
            raise FieldError("Observed.pauses: a Pause belongs to a count that begins on one condition and then runs "
                             "(Observed.begun_by: 'the count begins at a pin, by contact'); a state with no begun_by "
                             "pauses while its conditions do not hold")

    @property
    def defining(self) -> tuple:
        """Every condition that defines it (begun_by, conditions with AnyOf opened, pauses, ended_by)."""
        return leaves(self.begun_by + self.conditions + tuple(c for p in self.pauses for c in p.on_any + p.resumed_by)
                      + self.ended_by)


STATE_RULES: list = []
"""Checks on an observed Achievement's own definition, function(achievement, test); statecheck.py adds them."""


@record
class OtherThreshold(Checked):
    """Another threshold for the same achievement, used instead of `at_least` where it applies: once other
    achievements are reached ('8 are enough if the early start was reached'), at some kinds of event ('12 at
    championship events'), or both."""
    at_least: Count | Points | Blank = field(doc="The threshold where it applies, of the same kind as the one it "
                                                 "replaces: items for CountAtLeast, match points for PointsAtLeast. "
                                                 "Blank.NOT_STATED when the sources say only that it differs there "
                                                 "('may be higher at championship events'): no number can be given there.")
    if_reached: tuple[Achievement, ...] = field(doc="Achievements that must all be reached for it to apply. Empty: "
                                                    "none needed.")
    events: tuple[EventKind, ...] = field(doc="Kinds of event where it applies (any one). Empty: every event.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if not self.if_reached and not self.events:
            raise FieldError("OtherThreshold: name the achievements that must be reached, the kinds of event, or both")


@record
class CountAtLeast(Checked):
    """The achievement is reached when enough occurrences of other achievements add up."""
    counts: tuple[Achievement | Award, ...] = field(
        doc="What is counted, added together. An Achievement: every occurrence in the match (a threshold or "
            "result: 1 once reached). An Award: only the occurrences it pays for, those of its achievement credited "
            "to its periods ('3 crates in the opening': the opening's award; 'pieces scored while their goal is "
            "open', where which periods it is open in depends on a state: the awards of every case, each with its "
            "periods, so the threshold is written once).")
    at_least: Count = field(doc="How many occurrences are needed where no entry of `instead` applies, in items.")
    instead: tuple[OtherThreshold, ...] = field(doc=INSTEAD_DOC, default=())
    whose: Whose = field(doc="Whose occurrences are counted: the alliance's own, or each alliance's.")
    each: bool = field(
        doc="True when the number applies to each entry of `counts` on its own ('at least 7 crates on each "
            "shelf': one entry per shelf): the achievement occurs once for every entry that reaches it, so a "
            "CountAtLeast counting it counts those entries ('on each of 3 shelves': at_least 3) and an Award pays "
            "per entry. False (the default): the entries are added together.", default=False)

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if len(self.counts) < (2 if self.each else 1):
            raise FieldError("CountAtLeast: name at least one achievement or award to count, two with each=True")
        same_kind(self, Count)


@record
class PointsAtLeast(Checked):
    """The achievement is reached when the points from some awards add up to enough."""
    sums: tuple[Award, ...] = field(doc="Awards whose earned points are added together.")
    at_least: Points = field(doc="How many match points are needed where no entry of `instead` applies.")
    instead: tuple[OtherThreshold, ...] = field(doc=INSTEAD_DOC, default=())

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if not self.sums:
            raise FieldError("PointsAtLeast: name at least one award to add up")
        same_kind(self, Points)
        bad = [a.id for a in self.sums if not isinstance(a.value, Points)]
        if bad:
            raise FieldError(f"PointsAtLeast: these awards give ranking points, not match points: {bad}")


@record
class Achievement(Fact):
    """Something the rules count, check or reward: a thing robots or people do, a state they reach,
    a threshold of counts or points, or a match result. Awards say what it is worth. A state or action that
    earns nothing but that rules limit or test (a pin, control of a piece, a person's starting area, a piece
    still in its starting place) is an Achievement with no Award. Its sources' words define it."""
    actor: Actor = field(doc="Who achieves it or is in the state: each robot, the alliance, one person, or one "
                             "piece (see `explain Actor`).")
    test: Observed | CountAtLeast | PointsAtLeast | Result = field(
        doc="How it is decided: observed in play, reached by counting, reached by points, or the match result.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if not isinstance(self.test, Observed) and self.actor is not Actor.ALLIANCE:
            raise FieldError(f"Achievement {self.id!r}: a threshold or result is achieved by the ALLIANCE")
        if self.actor is Actor.PIECE and not any(
                isinstance(x, Piece) or (isinstance(x, Thing) and x.kind is ThingKind.GROUPING)
                for x in self.test.involves):
            raise FieldError(f"Achievement {self.id!r}: a piece state names the kinds of piece it is about in "
                             f"Observed.involves (a Piece, or a GROUPING of kinds)")
        if self.actor is Actor.ELEMENT and not any(isinstance(x, Thing) and x.kind not in PLAYERS
                                                   for x in self.test.involves):
            raise FieldError(f"Achievement {self.id!r}: an element state names the field element it is a state of "
                             f"in Observed.involves (a Thing, bare)")
        if self.actor is Actor.PART and not any(isinstance(x, Thing) and x.kind in PART_KINDS
                                                for x in self.test.involves):
            raise FieldError(f"Achievement {self.id!r}: a part state names the robot part or team equipment it is a "
                             f"state of in Observed.involves (a ROBOT_PART, TEAM_EQUIPMENT or GROUPING Thing, bare; "
                             f"a side or corner with a state of its own is a ROBOT_PART, not a FEATURE)")
        if isinstance(self.test, Observed):
            thing = lambda x: isinstance(x, Thing)
            piece_side = lambda x: is_kind(x) or (isinstance(x, Thing) and x.kind in (ThingKind.ROBOT, ThingKind.PERSON))
            own = {Actor.PIECE: piece_side, Actor.ELEMENT: thing, Actor.PART: thing}.get(self.actor, lambda x: False)
            bare = [x.id for x in self.test.involves if isinstance(x, Record) and has_owner(x) and not own(x)]
            if bare:
                raise FieldError(f"Achievement {self.id!r}, field involves: {bare} exist once per owner, so say "
                                 f"whose: Copy(of=..., side=Side.OWN, OPPONENT or ANY) ('crates of either "
                                 f"alliance': Copy(crate, ANY)). A kind is named bare only in a piece state (and "
                                 f"the robot, for 'that robot itself'), an element or part only in its own state.")
            for rule in STATE_RULES:  # the checks on its own definition (statecheck.py)
                rule(self, self.test)
            if self.test.one_alliance and self.actor is not Actor.ALLIANCE:
                raise FieldError(f"Achievement {self.id!r}: one_alliance is for an alliance state")

    @property
    def observed(self) -> bool:
        """True when a match log records it directly."""
        return isinstance(self.test, Observed)


@record
class InState(Checked):
    """A condition on a state the rules define, held as an Achievement (scored or not): it holds while the
    tested robot or person is in that state, or while it is not ('an opponent robot held up by a partner on
    its perch', 'a robot that is pinned', 'a driver who started the match in the side station'), or while a field
    element is in a state ('while its gate is open'). A state the rule describes without naming is an Achievement
    of its own, citing the rule that describes it."""
    BARE = {"state": lambda x: x.actor is not Actor.ELEMENT}
    robot: Tested = field(doc="Which robot (or person) is tested.")
    state: Achievement | Copy | ThisState = field(
        doc="The state, an Achievement whose test is Observed: of the tested robot or person itself, or of its "
            "alliance (bare); of a field element, through Copy when it has a copy per alliance (Copy(gate open, "
            "OWN): its alliance's gate), bare when SHARED; of one of its parts or its team's equipment (bare), "
            "holding when any copy is in it (the copy a Limit bounds: a Measured COUNT of the part state per that "
            "holder). An alliance state of the other alliance through Copy ('while the opponent's set is complete': "
            "Copy(set complete, OPPONENT)). A robot state that acts on another robot (its involves names Copy(robot, ...)) through Copy: "
            "a robot of that side is in it, acting on the tested one ('pinned by an opponent': Copy(pinning, "
            "OPPONENT)); in its own definition, ThisState(side). Inside a state between two robots, such a state "
            "named bare is held toward the same other robot ('not apart from the robot it pins'). A piece state "
            "only in another state of the same piece; elsewhere pieces in a state are in Touches.things or a "
            "Limit's subject. Tested at the moment the row naming it is tested.")
    holds: bool = field(doc="True: the condition holds while the robot is in the state. False: while it is not.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if isinstance(self.state, Copy) and self.row.actor not in (Actor.ELEMENT, Actor.ALLIANCE)                 and not acts_on(self.row, self.state.side):
            raise FieldError(f"InState: {self.state.of.id!r} is a state of the tested one itself; name it bare. A "
                             f"Copy names an element state, an alliance state of the other alliance ('while the "
                             f"opponent's set is complete': Copy(it, OPPONENT)), or a robot state whose involves "
                             f"names Copy(robot, that side) ('pinned by an opponent')")
        if self.row is not None and not isinstance(self.row.test, Observed):
            raise FieldError(f"InState: {self.row.id!r} is a threshold or result, not an observed state; 'A and "
                             f"at least N' is a CountAtLeast of both thresholds (`patterns and at least`)")

    @property
    def row(self) -> Achievement | None:
        """The state's own row, whether named bare or through a Copy; None for ThisState."""
        return None if isinstance(self.state, ThisState) else unwrap(self.state)


def acts_on(state: Achievement, side: Side) -> bool:
    """True for a robot state acting on another robot (Copy(robot, ...) in involves) that `side` can be in."""
    return state.actor is Actor.ROBOT and isinstance(state.test, Observed) and any(
        isinstance(x, Copy) and isinstance(x.of, Thing) and x.of.kind is ThingKind.ROBOT
        and (x.side is side or Side.ANY in (x.side, side)) for x in state.test.involves)


@record
class InZone(Checked):
    """A condition on where a robot, a robot part, a person, team equipment or a piece is, relative to zones: in
    a rule's conditions or demands, in a cost's tier, or in a robot's, person's or piece's state (Observed.conditions)."""
    robot: Tested = field(doc="Whose position is tested: the one that must obey (or is in the state), or the other "
                              "robot involved.")
    part: Thing | Piece = field(doc="What is tested: the whole robot, a part such as its bumpers, a person's role, "
                                    "or team equipment (the console); in a piece state's own conditions, the kind of "
                                    "piece it names.")
    test: ZoneTest = field(doc="How it must relate to the zones.")
    zones: tuple[Zone | Copy, ...] = field(doc="The zones, at least one, read together as `test` says (PARTLY_IN: "
                                               "in any of them; ENTIRELY_IN: all inside one of them, so 'in only "
                                               "one slot' over the slots' zones). Whose copies is seen from the "
                                               "tested one: Copy(start zone, OWN); a SHARED zone bare.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if not self.zones:
            raise FieldError("InZone: name at least one zone")


@record
class Touches(Checked):
    """A condition on contact, or on support: a robot, a robot part, a person, team equipment or a piece touches
    one of some things or pieces ('whose bumpers are contacting their perch', 'drivers may not touch crates', 'may
    not contact anything outside the field except the hatch'), or is held up by them (`support`: 'fully supported
    by the robot', 'not supported by a robot of its alliance'). Whose copies is seen from the tested one, item by item (`explain
    Copy`); in a piece state, from the one the row using it is about, and there the robot (or person) named bare
    is that robot (or person) itself ('until it touches anything besides that robot': excludes the robot bare;
    'held by that loader': the loader bare; 'a robot of that alliance': Copy(robot, OWN)); in a part state, the
    robot (or person) bare is the one the part belongs to ('detached from its own robot': not touching the robot
    bare); elsewhere always a Copy."""
    BARE = {name: (lambda x: isinstance(x, Thing) and x.kind in (ThingKind.ROBOT, ThingKind.PERSON))
            for name in ("things", "excludes", "via")}
    robot: Tested = field(doc="Who is tested: the one that must obey (or is in the state), or the other robot "
                              "involved.")
    part: Thing | Piece = field(doc="What touches: the whole robot, a part such as its bumpers, every part but some "
                                    "(a Thing with leaves_out: 'the legs only via its bumpers' is the robot less its "
                                    "bumpers not touching them), a person's role, or team equipment; in a piece "
                                    "state's own conditions, the kind of piece it names; in a part state's, the part.")
    things: tuple[Thing | Piece | Achievement | Copy | ThisState | Tested, ...] = field(
        doc="What is touched: touching any of them is enough ('an opponent robot': Copy(robot, OPPONENT); 'crates "
            "of either alliance': Copy(crate, ANY)); in a state between two robots, Tested.OTHER_ROBOT, the robot "
            "it acts on ('pinning by contact, directly or through a crate'); with robot=OTHER_ROBOT, Tested.ACTOR, "
            "the one that must obey, held up or touched by the other ('may not fully support the weight of a "
            "partner': robot OTHER_ROBOT, things (ACTOR,), support ALL). A piece state (Actor.PIECE) means any piece in that state "
            "('crates still in their starting place'); a robot state, any robot in it ('a partner that is "
            "perched': Copy(perched, OWN)); a field element's state, any copy of that element in it ('a perch "
            "of its alliance that is set high': Copy(perch set high, OWN); one per setting, so points that differ "
            "by setting are one state each); in a state's own definition, ThisState for others in that same "
            "state. Empty: anything at all ('may not contact anything'), less `excludes`.")
    excludes: tuple[Thing | Zone | Piece | Achievement | Copy | ThisState, ...] = field(
        doc="What does not count when touched, with everything part of it or inside it ('anything outside the "
            "field': things empty, excludes the field; 'except the hatch'; 'outside the area they started in': "
            "excludes that area; 'other than a partner that is pinned': Copy(pinned, OWN); in a state's own "
            "only-contacting list, 'another robot that itself qualifies': ThisState). Empty when none.")
    via: tuple[Thing | Piece | Achievement | Copy | ThisState, ...] = field(
        doc="Contact made through these, one or a chain of them, also counts as the part's own ('directly or "
            "through a crate': Copy(crate, ANY); 'robots and anything they hold'; 'through a crate it controls': "
            "that piece state, 'that one of the two robots controls': it and Copy(it, OPPONENT); "
            "'held up by its perch directly or through a chain of other robots': Copy(robot, OWN); 'through a "
            "partner that is perched': Copy(that robot state, OWN)). Empty: direct contact only.")
    within: tuple[Zone | Copy, ...] = field(
        doc="Only contact made inside these zones counts: where the touched thing is touched, not where the tested "
            "one stands ('contact inside the hatch', 'contact inside the outline of the opponent's frame': "
            "Copy(that robot-owned zone, OPPONENT); 'crates still in place on the far half': things the piece "
            "state, within Copy(half, OPPONENT)). Empty: anywhere.")
    touching: bool = field(doc="True: the condition holds while it touches (or, with `support`, is held up by) any "
                               "of them. False: while it touches (is held up by) none of them.")
    support: Support = field(
        doc="Whether a touch is enough (CONTACT, the default) or the things must bear its weight: SOME 'supported "
            "by', 'resting on'; ALL 'fully supported by' (`explain Support`). 'Not supported directly or through "
            "crates by a robot of its alliance': things=(Copy(robot, OWN),), via the crates, SOME, touching False: "
            "a robot only brushing it does not unscore it.", default=Support.CONTACT)

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if self.support is not Support.CONTACT and not self.things:
            raise FieldError("Touches: support names what bears the weight in `things` (at least one)")
        touched = (Actor.PIECE, Actor.ROBOT, Actor.ELEMENT)
        wrong = [t.id for t in map(unwrap, self.things + self.excludes + self.via)
                 if isinstance(t, Achievement) and t.actor not in touched]
        if any(isinstance(t, Tested) and t is not Tested.OTHER_ROBOT
               and not (t is Tested.ACTOR and self.robot is Tested.OTHER_ROBOT) for t in self.things):
            raise FieldError("Touches: of the Tested words, OTHER_ROBOT is touched (in a state between two robots, the "
                             "robot it acts on), and ACTOR only when the other robot is the one tested ('may not fully "
                             "support another robot': robot OTHER_ROBOT, things (ACTOR,), support ALL)")
        if wrong:
            raise FieldError(f"Touches: {wrong} cannot be touched; contact (and contact through something, `via`) "
                             f"names things, pieces, or states of pieces, robots or field elements: touch the "
                             f"person's role or the part itself")


def unwrap(x: object) -> object:
    """The row a Copy names, or the value itself."""
    return x.of if isinstance(x, Copy) else x


@record
class Measured(Checked):
    """A condition on another measured value: it holds while one measure of a subject is within least to most:
    'if pneumatic parts are used', 'flow at 12 V', 'capacity at a 10-hour discharge rate' (the value the rule is
    tested at); tied to the same copy as the amount a Limit bounds, 'a wire on a circuit whose breaker is over
    20 A', 'a controller that drives any kind the table does not note drives only 1'. In a state's own conditions,
    what the one in it has: 'a robot controlling 2 or more crates' (COUNT of the piece state 'controlled by the
    robot', per EACH_ROBOT, least 2); 'two robots of the alliance perched' (COUNT, per EACH_ALLIANCE, least 2)."""
    subject: Thing | Zone | Piece | Achievement = field(doc="What is measured: the rule's own subject or another thing.")
    measure: Measure = field(doc="What is measured. Sets the kind of quantity in least and most.")
    basis: Basis = field(doc="Which value: as measured, as its maker states it (a breaker's rating), or as set.")
    per: tuple[Per | Thing | Zone, ...] = field(
        doc="Whose amount is measured, as in Limit.per: (Per.EACH_ITEM,) for each item of the subject on its own; "
            "a total for a robot; or the amount within each copy of a Thing or Zone. A Thing or Zone that the Limit's "
            "own `per` also names is the SAME copy as the one whose amount is bounded: 'a wire on a circuit whose "
            "breaker is over 20 A' is a Limit per (EACH_ITEM, circuit) with this condition per (circuit,) on the "
            "breaker. Otherwise the condition holds when it holds anywhere on the robot; so always in a Requirement, "
            "which has no `per` (pick out a part by what it serves with structure: `patterns serves`). What is "
            "on a holder is what is part_of it, directly or through parts between; a robot or piece in a state is on "
            "the copy its state's Touches names, directly or via. In a state's own conditions: the one in the state "
            "(EACH_ROBOT for a robot's, EACH_ALLIANCE for an alliance's), and a Thing beside it for 'on the same "
            "copy' ('2 robots held up from one bar': COUNT of that robot state per (EACH_ALLIANCE, bar)). At least one.")
    least: Quantity | Unbounded = field(doc="The smallest value for which the condition holds, or Unbounded.")
    most: Quantity | Unbounded = field(doc="The largest value for which the condition holds, or Unbounded. "
                                           "Equal to least for 'at exactly'.")
    edges: Edges = field(doc="Whether a value exactly at a bound makes the condition hold (ALLOWED) or not (BREAKS).")
    groups: Groups = field(
        doc="In a state's own conditions, a COUNT that says how many times the state holds: WHOLE (the default) "
            "once per holder copy in bounds; SETS once per set of `least` counted items, each item in one set "
            "only; RUNS once per run of `least` neighbouring copies along a line ('3 neighbouring slots holding a "
            "crate make a chain; a crate counts in one chain only; as many chains as can be made'). `explain "
            "Groups`.", default=Groups.WHOLE)

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        check_bounds(self, self.measure, self.least, self.most)
        if not self.per:
            raise FieldError("Measured: name at least one holder in `per`, for example (Per.EACH_ITEM,)")
        if self.measure in NEEDS_REFERENCE:
            raise FieldError(f"Measured: {self.measure.name} needs a reference; test a place with InZone, or a FEATURE")
        if self.groups is not Groups.WHOLE and (self.measure is not Measure.COUNT or not isinstance(self.least, Count)
                                                 or self.least.si < 1 or self.most is not Unbounded.UNBOUNDED):
            raise FieldError(f"Measured: groups {self.groups.name} counts groups of `least` items: measure COUNT, "
                             f"least a Count of 1 or more (the size of one group), most Unbounded")

    def holds(self, value: Quantity) -> bool:
        """Whether the condition holds for this measured value."""
        return within(value, self.least, self.most, self.edges)


@record
class AnyOf(Checked):
    """Conditions of any kinds joined by 'or', inside a list that must all hold (a state's or a rule's conditions):
    it holds when any one case holds ('touching the shelf, or held up by a crate that touches it': a Touches and a
    Touches with support). A case needing several facts at once is a state of its own, written first: InState of it."""
    cases: tuple[InState | InZone | Touches | Measured, ...] = field(
        doc="The alternatives, at least two, each tested as an entry of the list it sits in. Cases that differ "
            "only in what is touched are one Touches listing them; a count in groups is never a case.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if len(self.cases) < 2:
            raise FieldError("AnyOf: list at least two cases; one condition alone is written as itself")


def leaves(conditions: tuple) -> tuple:
    """The conditions of a list, each case of an AnyOf in its place."""
    return tuple(x for c in conditions for x in (c.cases if isinstance(c, AnyOf) else (c,)))


@record
class Pause(Checked):
    """One way a begun state's count pauses, as the sources state it (Observed.pauses): what starts the pause,
    what resumes the count, whose movement must resume it, and what ends the occurrence for good: the pause
    lasting too long, or what started it holding too long. While any Pause is on, the count does not run; an
    occurrence resumes only when every Pause on has been resumed and its conditions hold. 'The count pauses once
    2 m apart until the pinning robot moves back within 2 m; it ends once apart for more than 3 s': on_any
    (InState apart), resumed_by (), mover ACTOR, ends_after_held 3 s. 'Wait 3 s before pinning it again; a re-pin
    within 3 s resumes the count': resumed_by the pin's contact (the begun_by again), ends_after 3 s."""
    on_any: tuple[InState | InZone | Touches | Measured, ...] = field(
        doc="The count pauses once any of these holds, each tested like Observed.conditions ('once the two robots "
            "are 2 m apart': InState(ACTOR, apart, True); 'once either robot has moved 2 m': one InState on "
            "Tested.ACTOR and one on Tested.OTHER_ROBOT). At least one.")
    resumed_by: tuple[InState | InZone | Touches | Measured, ...] = field(
        doc="What must all hold for the count to resume ('pins that robot again': the pin's contact, as in "
            "begun_by). Empty: it resumes once none of `on_any` holds ('until both robots are back within 2 m').")
    mover: Tested | Blank = field(
        doc="Whose own movement must bring the resumption about: Tested.ACTOR ('until the pinning robot moves back "
            "within 2 m': the other robot closing the gap does not resume it), or, in a state between two robots, "
            "Tested.OTHER_ROBOT. Blank.NOT_APPLICABLE: anyone's, or no movement at all.")
    ends_after: Duration | Unbounded = field(
        doc="A pause that lasts longer than this, from its start however `on_any` goes meanwhile, ends the "
            "occurrence for good, in seconds ('must wait 3 s before pinning it again; a re-pin within 3 s resumes "
            "it': 3 s); a later one is new. Unbounded: the pause's length never ends it.")
    ends_after_held: Duration | Unbounded = field(
        doc="The occurrence ends for good once any of `on_any` has held without a break for longer than this, in "
            "seconds ('ends once the robots have separated for more than 3 s': 3 s): the time the words name is "
            "the separation's, so when the other robot closes the gap the clock stops while the pause, waiting "
            "for its mover, stays on. Unbounded (the default): how long on_any holds never ends it.",
        default=Unbounded.UNBOUNDED)

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if not self.on_any:
            raise FieldError("Pause: name at least one condition in `on_any` (what starts the pause)")


@record
class Award(Fact):
    """What one achievement is worth, in which periods and kinds of match. One achievement may have
    several awards, for example a different value in each period."""
    achievement: Achievement = field(doc="What earns it.")
    value: Points | RankingPoints | OtherCredit = field(doc="What one occurrence earns: match points, ranking "
                                                            "points, or a credit of a third kind (`explain "
                                                            "OtherCredit`).")
    during: tuple[Period, ...] = field(
        doc="Periods (phases, or windows the sources give values for) an occurrence must be credited to for this "
            "value. The sources say how occurrences are credited (when they happened, when a sensor saw them, or the "
            "period a state was reached in); the match log lists each under its credit period. A pause or grace "
            "time is not a credit period unless the sources give it its own value: a grace is CountedUntil.until "
            "or CheckedAt.reached_by. When the sources list a value under one period only, every occurrence is "
            "credited to it. Empty for thresholds and results, which belong to the whole match.")
    assessed: CountedUntil | CheckedAt = field(doc="When officials count or check it.")
    levels: tuple[MatchLevel, ...] = field(doc="Kinds of match where this award applies. At least one.")
    each_beyond: Count | Blank = field(
        doc="For a state defined by a count (its Observed.conditions hold exactly one Measured COUNT): the value is "
            "earned once for each counted item beyond this many, in each occurrence ('2 points for every robot past "
            "the first on a bar', the state 'more than 1 robot on one bar': Count(1), so 2 robots earn it once and 3 "
            "twice). "
            "A match log then says how many were counted (Happened.counted). Blank.NOT_APPLICABLE (the default): "
            "once per occurrence.", default=Blank.NOT_APPLICABLE)

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if not self.levels:
            raise FieldError(f"Award {self.id!r}: name at least one match level")
        if self.achievement.actor not in (Actor.ROBOT, Actor.ALLIANCE):
            raise FieldError(f"Award {self.id!r}: a {self.achievement.actor.name} state earns nothing itself; pay the "
                             f"robot or alliance achievement that counts it (`patterns max.`: one per place)")
        test = self.achievement.test
        if isinstance(test, Observed):
            if not self.during:
                raise FieldError(f"Award {self.id!r}: an observed achievement needs credit periods in `during`")
            counted = isinstance(self.assessed, CountedUntil)
            if counted != (test.nature is Nature.EVENT):
                raise FieldError(f"Award {self.id!r}: use CountedUntil for an EVENT and CheckedAt for a STATE")
        elif self.during or not isinstance(self.assessed, CheckedAt):
            raise FieldError(f"Award {self.id!r}: a threshold or result has empty `during` and is CheckedAt")
        if isinstance(self.each_beyond, Count) and counted_by(self.achievement) is None:
            raise FieldError(f"Award {self.id!r}, field each_beyond: pays per item a state counts, so its "
                             f"achievement is a STATE whose Observed.conditions hold exactly one Measured COUNT")


def counted_by(ach: Achievement) -> Measured | None:
    """The one Measured COUNT in a state's own conditions, or None (an Award.each_beyond counts its items)."""
    found = [c for c in getattr(ach.test, "conditions", ()) if isinstance(c, Measured) and c.measure is Measure.COUNT]
    return found[0] if len(found) == 1 and ach.test.nature is Nature.STATE else None
