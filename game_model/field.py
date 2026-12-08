"""Rows for the match, the field, its zones and the game pieces. Where pieces start and move: pieces.py."""

from dataclasses import field
from datetime import date

from .base import Checked, Fact, Named, Source, record
from .quantities import Count, Duration, Instant, Length
from .typecheck import FieldError
from .vocab import Belonging, Blank, Control, Firmness, PeriodKind, Shape, Side, Stage, Tape, ThingKind, Unbounded, ZoneForm
from .vocab_select import EventLevel, PartRole


@record
class Game(Fact):
    """The basic shape of a match. A season has exactly one Game row."""
    alliances: Count = field(doc="How many alliances play in one match.")
    robots_per_alliance: Count = field(doc="How many robots each alliance has on the field in one match.")
    teams_per_alliance: Count = field(doc="The most teams one alliance can have, counting any that sit out a match.")
    match_end: Instant = field(doc="When the last phase ends, in seconds on the match clock (counting any pause).")
    momentary_under: Duration = field(doc="A violation shorter than about this long is 'momentary', in seconds.")
    continuous_over: Duration = field(doc="A violation longer than about this long is 'continuous', in seconds.")
    evidence_cutoff: date | Blank = field(
        doc="The season's evidence cutoff: the last issue date of the documents its rows were read from (the "
            "manual, updates and answers issued up to this day; later ones are not in it). Set by the season's "
            "author, never guessed from a document's other dates. Blank.NOT_STATED when none of those documents "
            "prints an issue date (each document's sha256 then identifies the edition read); Blank.NOT_ENTERED (the "
            "default) until someone enters it.",
        default=Blank.NOT_ENTERED)
    year: int | Blank = field(
        doc="The year the manual's title names for its game (the season's year), as printed, so an answers document "
            "says which season it is from the season's own content. Blank.NOT_ENTERED (the default) until someone "
            "enters it.", default=Blank.NOT_ENTERED)
    name: str | Blank = field(
        doc="The game's name as the manual prints it where it names the game in its text ('In CRATE DASH, 2 "
            "alliances play': CRATE DASH), one line: its capitals as printed, without a trademark or service mark "
            "and without the presenting sponsor ('presented by ...'). Cite the source that prints it. "
            "Blank.NOT_STATED when the sources print no name for the game; Blank.NOT_ENTERED (the default) until "
            "someone enters it.", default=Blank.NOT_ENTERED)

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if isinstance(self.name, str) and (not self.name.strip() or "\n" in self.name or len(self.name) > 100):
            raise FieldError(f"Game {self.id!r} name: the game's name as printed, one line of 1-100 characters, or "
                             f"a Blank")


@record
class Period(Fact):
    """A stretch of the match clock, from start up to (not including) end.
    The match clock counts seconds from the start of the match, including any pause."""
    kind: PeriodKind = field(doc="Phase (phases fill the match without overlap) or window (lies inside phases).")
    start: Instant = field(doc="When it begins, in seconds after the match starts.")
    end: Instant = field(doc="When it ends, in seconds after the match starts. Later than start.")
    control: Control | Blank = field(doc="Who controls the robots. For a window: Blank.NOT_APPLICABLE.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if self.end <= self.start:
            raise FieldError(f"Period {self.id!r}: end {self.end!r} must be later than start {self.start!r}")

    @property
    def length(self) -> Duration:
        """How long the period lasts."""
        return self.end - self.start


@record
class EventKind(Fact):
    """A kind of event that the sources give their own values or rules for: by its level ('district
    championship', 'the championship') or by where it is held ('events held in country Z'). Write one for each
    kind the sources name, and one for a rest they set apart without naming it ('events held elsewhere'),
    citing the source that sets it apart. Rows that hold only at some kinds of event list them in `events`; a
    match log names the kinds of event the match is played at (one for each way the sources sort events)."""
    level: EventLevel | Blank = field(
        doc="Its level in the competition program (`explain EventLevel`), read from the sources' name for it "
            "('District Championship events': DISTRICT_CHAMPIONSHIP); the answers name a kind of event by it, "
            "never by its label. Two kinds of one season never share a level. Blank.NOT_APPLICABLE for a kind the "
            "sources sort by something other than level (events held in one country, or elsewhere): the answers "
            "cannot name it, so `check` asks a level of every kind they name.")


def at_events(row_events: tuple, match_events: tuple) -> bool:
    """Whether a row with these `events` holds at a match played at events of these kinds. Empty row events: at
    every event."""
    if not row_events:
        return True
    wanted = {e.id if isinstance(e, EventKind) else e for e in match_events}
    return any((e.id if isinstance(e, EventKind) else e) in wanted for e in row_events)


EVENTS_DOC = ("Kinds of event where this holds, when the sources state it only for some ('at championship events "
              "the threshold is 12'; 'events held in country Z must use the other link'). Empty: at every event. "
              "Where the sources give a value per kind of event, write one row per value, each listing its kinds, "
              "so that no kind is left with two. A row holds at a match whose event is of any one of these kinds.")


@record
class CountedUntil(Checked):
    """Counted each time it happens. Officials keep counting occurrences credited to the award's periods
    until this moment ('assessment continues for up to 5 seconds after the timer shows 0')."""
    until: Instant = field(doc="When counting stops, in seconds on the match clock. Often a little after a period ends.")


@record
class CheckedAt(Checked):
    """Checked once, at this moment. It earns only if it is true then; points can be lost before.
    When the sources allow an earlier check once every robot has come to rest ('whichever happens first'),
    this is the latest moment: nothing can change while all robots are at rest."""
    at: Instant = field(doc="When it is checked (the latest moment), in seconds on the match clock. When the "
                            "sources give no moment for a state: the end of its award's last credit period. For a "
                            "threshold or result: when the last occurrence it counts can still be credited (the "
                            "latest `until` or `at` of the awards it counts: the match end plus any grace).")
    reached_by: Instant | Blank = field(
        doc="When the state must be reached by to be credited to the award's periods, if earlier than `at`: a "
            "period's end plus the grace the sources give ('pieces scored up to 3 s after the first phase ends "
            "count for it'), while the check itself waits for `at` because later play can undo it. In seconds on "
            "the match clock. Blank.NOT_APPLICABLE when the state is simply checked at `at`.")
    any_moment: bool = field(
        doc="True when the sources say it counts if it held at any moment ('has left its start zone at any point "
            "in the opening'): it earns once it holds at any moment of the award's credit periods up to `at`, and "
            "is not lost when it ends. False (the default): it must hold at `at`.", default=False)

    rest_from: Instant | Blank = field(
        doc="Earliest post-match time when a complete roster rest observation can perform this check. "
            "Without one before at, check at at. Blank.NOT_APPLICABLE for a fixed check.",
        default=Blank.NOT_APPLICABLE)

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if isinstance(self.rest_from, Instant):
            if not 0 <= self.rest_from.si < self.at.si:
                raise FieldError("CheckedAt: rest_from must be nonnegative and before at")
            if self.any_moment:
                raise FieldError("CheckedAt: rest_from requires a check at one instant")
        if isinstance(self.reached_by, Instant) and self.reached_by > self.at:
            raise FieldError(f"CheckedAt: reached_by {self.reached_by!r} is after the check at {self.at!r}")
        if self.any_moment and isinstance(self.reached_by, Instant):
            raise FieldError("CheckedAt: a state that counts at any moment is never undone, so reached_by is "
                             "Blank.NOT_APPLICABLE")


def times_meet(a: tuple[Period | Stage, ...], b: tuple[Period | Stage, ...]) -> bool:
    """Whether two lists of periods and stages share any moment. ALWAYS meets everything;
    WHOLE_MATCH meets every period; periods meet when their clock ranges overlap."""
    def meet(x, y) -> bool:
        if Stage.ALWAYS in (x, y):
            return True
        if isinstance(x, Period) and isinstance(y, Period):
            return x.start < y.end and y.start < x.end
        if isinstance(x, Period) or isinstance(y, Period):
            return Stage.WHOLE_MATCH in (x, y)
        return x is y
    return any(meet(x, y) for x in a for y in b)


@record
class Thing(Named):
    """A physical thing, role or group that rules name: a field structure, a floor marking, a sensing
    target, the robot or one of its parts, team equipment, a person's role, a group, or a feature (a point,
    edge or face that a size is measured from)."""
    kind: ThingKind = field(doc="What sort of thing it is.")
    belongs: Belonging = field(doc="Who has their own copies. Sets what `copies` counts.")
    copies: Count | Blank = field(doc="How many copies exist for each owner named by `belongs`, in items: all of "
                                      "that owner's, even when they sit on several copies of a larger thing (5 "
                                      "slots on each of 2 shared racks: SHARED, 10). Blank.NOT_APPLICABLE for "
                                      "roles, kinds of part and the like.")
    part_of: tuple[Thing | Zone | Piece, ...] = field(
        doc="Larger things, zones or kinds of piece this is part of: for a FEATURE, what it is a point or edge of "
            "(two for a corner where they meet); for a part that may sit on several kinds of holder, each kind (on "
            "any one of them, copy by copy). Never a group: a group lists its `members`. Empty when none.")
    members: tuple[Thing | Zone | Piece, ...] = field(
        doc="For a GROUPING only: the things, zones or kinds of piece in the group, at least one, all written "
            "before it. A group a later rule names ('robots and their consoles', 'the parts in this table') is "
            "written where that rule is, so members never move. Empty (the default) for every other kind.",
        default=())
    leaves_out: tuple[Thing, ...] = field(
        doc="Parts of its whole that this thing does not include, nor anything part of them; every other part of "
            "the whole is in it. 'The robot (excluding its bumpers)': part_of the robot, leaves out the bumpers, so "
            "a frame or an arm touching is this thing touching and the bumpers touching is not. A thing picked out "
            "by where it is (a Dimension EXTENSION places it: 'parts outside the frame, except its bumpers') leaves "
            "them out of that place too. Each is part_of this thing's whole, directly or through parts between. "
            "Empty (the default): it leaves nothing out.", default=())
    roles: tuple[PartRole, ...] = field(
        doc="The parts it plays on the robot, the same words in every season (`explain PartRole`), so a question "
            "names the part, never a row id: the frame's outline plays PERIMETER, the bumpers BUMPERS. Only for a "
            "ROBOT_PART, TEAM_EQUIPMENT, FEATURE or GROUPING; one Thing per role in a season; ROBOT is never listed "
            "(the Thing of kind ROBOT plays it). Empty (the default): it plays none.", default=())
    ordered_by: tuple[Source, ...] = field(
        doc="For a GROUPING only: the sources whose words list its members in the order `members` holds them ('the "
            "bottom, middle and top rows'), so a reader of the manual alone can number them; each is one of its "
            "`sources`. The answers give a member's place only then. Empty (the default): the manual does not order "
            "them (copies it never tells apart in a list), and no member has a place.", default=())

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        check_wholes(self)
        check_roles(self)
        check_ordered(self)
        if (self.kind is ThingKind.GROUPING) != bool(self.members):
            raise FieldError(f"Thing {self.id!r}: a GROUPING lists at least one member in `members`, and only a "
                             f"GROUPING has members (a part names its whole in part_of). For 'anything except X' "
                             f"use `excludes` on the Touches or Requirement; for 'the whole except its part X' a "
                             f"part of the whole with leaves_out=(X,)")
        check_leaves_out(self)
        on_robot = [w.id for w in self.part_of if isinstance(w, Thing) and w.kind in ROBOT_SIDE]
        if on_robot and self.kind in FIELD_SIDE:
            raise FieldError(f"Thing {self.id!r}: a {self.kind.name} is a field thing, but it is part of {on_robot}; "
                             f"a marking, target or structure on a robot or its equipment (a number on its bumpers) "
                             f"is a ROBOT_PART or TEAM_EQUIPMENT, so the robot's rules and `robot` reach it")


ROBOT_SIDE = (ThingKind.ROBOT, ThingKind.ROBOT_PART, ThingKind.TEAM_EQUIPMENT)
FIELD_SIDE = (ThingKind.FIELD, ThingKind.FIXED_STRUCTURE, ThingKind.MOVING_STRUCTURE, ThingKind.MARKING,
              ThingKind.SENSING_TARGET)
"""Kinds of thing on a team's side and on the field's side: a field-side thing is never part of a team-side one."""


def under(row: object, whole_ids: set[str]) -> bool:
    """Whether the row is part of one of these wholes, directly or through parts between."""
    stack, seen = list(getattr(row, "part_of", ())), set()
    while stack:
        w = stack.pop()
        if w.id in whole_ids:
            return True
        if w.id not in seen:
            seen.add(w.id)
            stack.extend(getattr(w, "part_of", ()))
    return False


ROLE_KINDS = (ThingKind.ROBOT_PART, ThingKind.TEAM_EQUIPMENT, ThingKind.FEATURE, ThingKind.GROUPING)
"""Kinds of Thing that may play a part role (Thing.roles)."""


def check_roles(row: Thing) -> None:
    """Roles name a robot's parts or team equipment, once each; the whole robot is its kind."""
    if not row.roles:
        return
    if PartRole.ROBOT in row.roles:
        raise FieldError(f"Thing {row.id!r}, field roles: ROBOT is never listed; the Thing of kind ROBOT plays it, "
                         f"and a part that is the whole less some parts (leaves_out) plays it through its whole")
    if row.kind not in ROLE_KINDS:
        raise FieldError(f"Thing {row.id!r}, field roles: a {row.kind.name} plays no part role; roles are for a "
                         f"{', '.join(k.name for k in ROLE_KINDS)}")
    if len(set(row.roles)) != len(row.roles):
        raise FieldError(f"Thing {row.id!r}, field roles: each role once")


def check_ordered(row: Thing) -> None:
    """Only a group has an order of its members, and the sources that give it are among its own."""
    if not row.ordered_by:
        return
    if row.kind is not ThingKind.GROUPING:
        raise FieldError(f"Thing {row.id!r}, field ordered_by: a {row.kind.name} has no members to order; only a "
                         f"GROUPING's members are listed in an order")
    stray = [s.id for s in row.ordered_by if s not in row.sources]
    if stray:
        raise FieldError(f"Thing {row.id!r}, field ordered_by: {stray} are not among its sources; cite the words "
                         f"that list its members in order in `sources` too")


def check_leaves_out(row: Thing) -> None:
    """A thing that leaves parts out is part of a whole, and each part it leaves out is part of that whole."""
    if not row.leaves_out:
        return
    if row.kind is ThingKind.GROUPING or not row.part_of:
        raise FieldError(f"Thing {row.id!r}, field leaves_out: only a part of a whole leaves parts out (name the "
                         f"whole in part_of); a group lists its members instead")
    wrong = [x.id for x in row.leaves_out if not isinstance(x, Thing) or x.id == row.id
             or not under(x, {w.id for w in row.part_of})]
    if wrong:
        raise FieldError(f"Thing {row.id!r}, field leaves_out: {wrong} are not parts of its whole "
                         f"({', '.join(w.id for w in row.part_of)}); each part left out is part_of that whole")


def check_wholes(row: Thing | Zone) -> None:
    """part_of names wholes, never a group: membership is the group's `members`."""
    groups = [w.id for w in row.part_of if isinstance(w, Thing) and w.kind is ThingKind.GROUPING]
    if groups:
        raise FieldError(f"{type(row).__name__} {row.id!r}, field part_of: {groups} are groups; a group lists its "
                         f"members instead (`members`, written after them), and part_of names only wholes")


@record
class Zone(Named):
    """A space or virtual boundary that rules refer to, such as a starting area or a plane robots may
    not reach past. Rules test whether a robot is in it."""
    form: ZoneForm = field(doc="A volume (being in it matters) or a plane (reaching past it matters).")
    belongs: Belonging = field(doc="Who has their own copies. Sets what `copies` counts.")
    copies: Count | Blank = field(doc="How many copies exist for each owner named by `belongs`, in items.")
    top: Length | Unbounded | Blank = field(doc="How high the zone reaches above the field carpet, in metres; for a "
                                                "zone that belongs to each robot, above the flat floor the robot "
                                                "rests on. Unbounded for 'infinitely tall'. Other heights (a bottom, "
                                                "a top measured from elsewhere) are Dimensions of the zone with "
                                                "their reference.")
    tape: Tape | Blank = field(doc="Whether the tape marking its edge is part of the zone.")
    part_of: tuple[Thing | Zone, ...] = field(doc="Larger things or zones this is a part of, never a group (a group "
                                                  "lists its members). Empty when none.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        check_wholes(self)


@record
class Piece(Named):
    """A kind of game piece: an object robots and people move to score."""
    shape: Shape = field(doc="Rough shape. Dimension rows give the sizes.")
    firmness: Firmness = field(doc="How it holds its shape. Soft or inflated pieces vary in size.")
    belongs: Belonging = field(doc="EACH_ALLIANCE when each alliance has its own pieces (for example by color); "
                                   "SHARED when any alliance may use any piece, even if half go to each alliance "
                                   "at setup (that split is a Supply's `whose`). Several kinds counted together "
                                   "under one word: a GROUPING Thing listing them in `members`.")


PLAYERS = (ThingKind.ROBOT, ThingKind.ROBOT_PART, ThingKind.PERSON, ThingKind.TEAM_EQUIPMENT)
"""Things whose states are robot, person or part states, never element states."""
PART_KINDS = (ThingKind.ROBOT_PART, ThingKind.TEAM_EQUIPMENT, ThingKind.GROUPING)
"""Things a part state (Actor.PART) may be a state of: a robot part, team equipment, or a group of them."""

INSTEAD_DOC = ("Other thresholds, each applying once its achievements are reached and at its kinds of event. Of "
               "those that apply, the LAST in the list is used, so write the general ones first: 10; 8 if the early "
               "start; 12 at championships; 10 at championships if the early start. None applies: `at_least`. Empty "
               "(the default) when the threshold never changes.")


@record
class ThisState(Checked):
    """Others in the state being defined, named inside its own definition (a row cannot name itself): 'may also
    touch another robot that itself qualifies' is ThisState in the only-contacting list (Touches.excludes) of
    that robot state; 'resting on pieces that are themselves scored' in a piece state's Touches.things. With
    union-and-cases states, the union holds it once and means 'in the union'. In InState, for a robot state that
    acts on other robots: others in it act on the one in it ('a pin ends if the pinner is itself pinned':
    InState(ACTOR, ThisState(OPPONENT), True) in Observed.ended_by). Only in an observed state's own definition
    (Touches things, excludes, via; InState); never in a rule."""
    side: Side = field(doc="Whose others, seen from the one in the state: OWN ('a partner that itself "
                           "qualifies'), OPPONENT, or ANY ('another robot that itself qualifies', no side named; "
                           "always for a state of SHARED pieces). Never SAME_COPY.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if self.side is Side.SAME_COPY:
            raise FieldError("ThisState: side is OWN, OPPONENT or ANY")


def is_kind(row: object) -> bool:
    """A kind of piece, or a GROUPING Thing of kinds."""
    return isinstance(row, Piece) or (isinstance(row, Thing) and row.kind is ThingKind.GROUPING)


def kinds_of(state: object) -> set[str]:
    """Ids of the kinds of piece an observed state names in involves, with the members of a GROUPING of kinds."""
    out: set[str] = set()
    for x in state.test.involves:
        if is_kind(x):
            out |= {x.id, *(m.id for m in getattr(x, "members", ()))}
    return out


def same_kind(test: object, kind: type) -> None:
    """Other thresholds are of the kind the threshold itself is."""
    wrong = [o.at_least for o in test.instead if not isinstance(o.at_least, (kind, Blank))]
    if wrong:
        raise FieldError(f"{type(test).__name__}: other thresholds must be {kind.__name__}, not {wrong!r}")
