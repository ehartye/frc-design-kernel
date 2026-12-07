"""The referee's input and outputs, typed so that `explain` gives each field's meaning. A match engine reports what
physically happened, tick by tick, as snapshots (JSON objects of this form); the referee (referee.py) decides the
rules from them. A snapshot names no rule or award, and an achievement only to assert a state with no typed condition;
it uses no word from a season: things are named by the season's row ids, alliance and copy (the field geometry's
keys), robots and pieces by the engine's own ids.

COMPUTED facts come from the engine's kinematics. They include time, a robot's alliance and slot, each part's
footprint, height band and upright height, and a piece's kind, place and holder.
ASSERTED facts include touches and support, the body bearing a piece, field events, settings of field things and
states with no typed condition. The outputs say which credits rest on asserted facts."""

from dataclasses import field

from .base import Checked, record
from .vocab import Alliance, Blank, Handling, Word


class ContactKind(Word):
    """What a touch in a snapshot asserts (Touch.kind)."""
    CONTACT = "The two bodies touch; neither is said to bear the other's weight."
    SUPPORT = ("The two bodies touch, and the other body bears some or all of this body's weight (it rests on it, "
               "or hangs from it). A body that bears all of another's weight is the only body that other lists "
               "with SUPPORT (the carpet is a body too: thing id, none, 1).")


class Transition(Word):
    """How a state changed for one holder at one moment (the referee's state timeline)."""
    BEGIN = "An occurrence of the state began: from this moment it holds."
    PAUSE = "A begun occurrence paused: it does not hold, and its count stops, until it resumes or ends."
    RESUME = "A paused occurrence resumed: it holds again, and its count runs."
    END = "The occurrence ended: it no longer holds; a later one is a new occurrence."


class CrossingDirection(Word):
    """Which way a piece crossed a field place, in the place's declared frame."""
    FORWARD = "Through the place in its scoring direction."
    REVERSE = "Through the place opposite its scoring direction."


@record
class PartPlace(Checked):
    """Where one part of a robot is (computed): its plan footprint and its height band. JSON: {"plan": [[x, y],
    ...], "band": [bottom, top]}."""
    plan: tuple[tuple[float, ...], ...] = field(
        doc="Its footprint seen from above: one convex outline, corners [x, y] in metres in the field frame (`explain "
            "Location`), in turning order. Empty (left out): not reported; a test of its place is then listed "
            "as undecided.", default=())
    band: tuple[float, ...] = field(
        doc="[bottom, top]: the heights it fills above the carpet, in metres. Empty (left out): not reported; a test "
            "that needs its height is then listed as undecided.", default=())
    upright_height_m: float | None = field(
        doc="Height in metres along the robot's upright axis, from the lowest to highest point of this part. "
            "Keep the current robot configuration and measure it as if the robot were resting normally on a flat "
            "floor. Give a finite nonnegative number. Leave it out or give null when the measurement is unknown. "
            "A HEIGHT limit without this observation is undecided.", default=None)


@record
class Touch(Checked):
    """One touch a body reports (asserted), listed under the body it is about: under the robot or piece whose part
    touches, or that is held up. JSON: {"other": ..., "kind": "CONTACT", "part": "BUMPERS", "other_part": "",
    "at": [x, y, z]}."""
    other: str = field(doc="The body touched: a robot's or piece's id, or a field thing's key in the geometry's "
                           "words, '<row id> <blue|red|none> <copy>' ('thing.ledge blue 1'; the carpet too).")
    kind: ContactKind = field(doc="CONTACT, or SUPPORT when the other body bears some of this body's weight.")
    part: str = field(doc="The part of this body that touches, by part role (`explain PartRole`: ROBOT for the robot "
                          "as a whole, BUMPERS...). Empty (the default): not said; a test of which part touches is "
                          "then listed as undecided.", default="")
    other_part: str = field(doc="The part of the other body touched, by part role, when it is a robot. Empty (the "
                                "default): not said.", default="")
    at: tuple[float, ...] = field(doc="Where the touch is, [x, y, z] in metres. Empty (the default): not said; a "
                                      "test of where contact is made (Touches.within) is then listed as undecided.",
                                  default=())


@record
class RobotFacts(Checked):
    """One robot in a snapshot. JSON: {"alliance": "BLUE", "slot": 1, "parts": {"ROBOT": PartPlace, ...},
    "touches": [Touch, ...]}. A sparse snapshot that lists a robot gives all of these again."""
    alliance: Alliance = field(doc="Its alliance (computed: fixed for the match).")
    slot: int = field(doc="Its number in its alliance, 1 up to the Game's robots per alliance: the robot number a "
                          "match log gives (computed: fixed for the match).")
    parts: tuple[PartPlace, ...] = field(
        doc="Per part role (`explain PartRole`), where that part is: a JSON object from the role's word to a PartPlace "
            "('ROBOT': the whole robot; 'BUMPERS'). A part the season's rules name by a role the snapshot leaves out "
            "is not reported. Computed.")
    touches: tuple[Touch, ...] = field(
        doc="Every body it touches or rests on, the carpet included (asserted): a robot that lists none touches "
            "nothing at all, so an engine that leaves out the carpet reports a robot off the floor. Empty: nothing.",
        default=())


@record
class PersonFacts(Checked):
    """A registered person in the match, by the producer's stable id."""
    role: str = field(doc="The native Thing of kind PERSON played by this participant.")
    alliance: Alliance | Blank = field(doc="Their alliance or null for a shared role.")
    team_slot: int | Blank = field(doc="The roster slot of their team for a per-team role, or null.",
                                 default=Blank.NOT_APPLICABLE)


@record
class PersonHandling(Checked):
    """A person's observed custody of a particular piece."""
    person: str = field(doc="A registered person id in the match.")
    mode: Handling = field(doc="The observed kind of handling.")


@record
class PieceFacts(Checked):
    """One game piece in a snapshot. JSON: {"kind": "piece.x", "alliance": null, "at": [x, y, z], "holder": "B1",
    "borne_by": "B1", "touches": [...]}; null in place of the object takes the piece off the field."""
    kind: str = field(doc="Id of the season's Piece row it is a piece of (computed).")
    alliance: Alliance | Blank = field(doc="Its alliance, for a kind each alliance has its own of; null "
                                           "(Blank.NOT_APPLICABLE) for a SHARED kind (computed).")
    at: tuple[float, ...] = field(doc="Where its centre is, [x, y, z] in metres in the field frame (computed); a "
                                      "piece is tested as a point.")
    holder: str | Blank = field(doc="The id of the robot holding it in its mechanism, by the engine's kinematics "
                                    "(computed), or null: none.", default=Blank.NOT_APPLICABLE)
    person_custody: PersonHandling | Blank = field(doc="A registered person has this piece in observed custody, or null.",
                                                   default=Blank.NOT_APPLICABLE)
    borne_by: str | Blank = field(doc="The body bearing its weight (asserted): a robot's or piece's id or a field "
                                      "thing's key; the same as a SUPPORT touch of that body. null: not said.",
                                  default=Blank.NOT_APPLICABLE)
    touches: tuple[Touch, ...] = field(doc="Every body it touches or rests on, the carpet included (asserted). Empty: "
                                           "nothing.", default=())


@record
class PassageEntry(Checked):
    """The earlier observed crossing that belongs to the same piece's detector crossing."""
    key: str = field(doc="The earlier crossing's exact field key, in FieldEvent.key's form.")
    at: float = field(doc="The earlier crossing's match-clock time, exactly as reported.")


@record
class FieldEvent(Checked):
    """Something that happened at a field thing at a moment (asserted): a piece passing through an opening, a button
    pressed. JSON: {"key": "thing.goal-mouth blue 1", "piece": "o7", "robot": "B2", "at": 18.25}."""
    key: str = field(doc="The field thing or zone it happened at, by its geometry key ('<row id> <blue|red|none> "
                         "<copy>'): an opening, a sensor, a button.")
    piece: str | Blank = field(doc="The id of the piece that passed, or null.", default=Blank.NOT_APPLICABLE)
    robot: str | Blank = field(doc="The id of the robot that made it happen (released the piece, pressed the "
                                   "button), or null: not said.", default=Blank.NOT_APPLICABLE)
    person: str | Blank = field(doc="Id of the registered person who caused the event, or null.",
                                    default=Blank.NOT_APPLICABLE)
    at: float = field(doc="When it happened, in seconds on the match clock; left out: the snapshot's time. It "
                          "decides the period it is credited to.")
    direction: CrossingDirection | Blank = field(
        doc="FORWARD or REVERSE for a piece passage. Omit when direction is unreported.", default=Blank.NOT_APPLICABLE)
    entry: PassageEntry | Blank = field(
        doc="The entry that the detector crossing reports this same piece came through. Omit for an entry crossing "
            "or when no upstream observation is available.", default=Blank.NOT_APPLICABLE)


@record
class DeliveryCrossing(Checked):
    """ + '"""' + """Link a delivery to a previously observed field event of the same piece.""" + '"""' + """
    key: str = field(doc="The observed crossing's field key.")
    at: float = field(doc="The crossing's observed time, in seconds on the match clock.")


@record
class PieceDelivery(Checked):
    """ + '"""' + """An observed piece delivery, reported when the piece reaches its destination.""" + '"""' + """
    piece: str = field(doc="The piece's stable id.")
    person: str = field(doc="The registered participant who released the piece.")
    released_at: float = field(doc="When the participant released the piece, in seconds on the match clock.")
    released_from: tuple[float, ...] = field(doc="The piece centre at release, in metres in the field frame.")
    crossings: tuple[DeliveryCrossing, ...] = field(doc="Chronological field crossings of the same piece.")


@record
class DeliveryVerdict(Checked):
    """ + '"""' + """A native allow-list decision for a delivery.""" + '"""' + """
    rule: str = field(doc="The native requirement evaluated.")
    person: str = field(doc="The registered participant responsible for the delivery.")
    piece: str = field(doc="The piece's stable id.")
    at: float = field(doc="The time of the final linked crossing, in seconds on the match clock.")
    status: str = field(doc="ALLOWED, VIOLATION or UNRESOLVED.")
    route: str | Blank = field(doc="The matched native route id, or null.")
    reasons: tuple[str, ...] = field(doc="Failed or missing facts. Empty for a permitted delivery.")


@record
class StateFact(Checked):
    """A state the engine asserts (asserted) for whoever the season says decides it: the field system (the alliance
    the field declares to have led a phase) or the officials (a call: a level, a hang, pieces counted in a place); the
    engine stands in for them. The state is an observed STATE of a robot, an alliance, a field element or a piece,
    with no typed condition, judged by the FIELD_SYSTEM or OFFICIALS; a state with a typed condition, or one inspectors
    judge, is refused. JSON: {"state": "ach.x", "holder": "BLUE", "holds": true, "count": 1, "at": 23.0}. Held until
    asserted again, in the season's own time: a state decided at a moment (Observed.decided_at) takes effect at that
    moment, however early it is asserted, and is decided once (asserting the other value later is refused); a state
    with `when` holds only in those periods. A credit resting on it is marked asserted, and, for the officials',
    as an officials' call."""
    state: str = field(doc="Id of the observed STATE Achievement: judged by the FIELD_SYSTEM or OFFICIALS, with no "
                           "typed condition.")
    holder: str = field(doc="Who or what is in it: an alliance (BLUE, RED) for an alliance state, a robot's id for "
                            "a robot state, a field thing's key for a field element's state, a piece's id for a piece "
                            "state.")
    holds: bool = field(doc="True: it holds from `at` (from its decided_at, if later; within its `when`); false: it "
                            "does not (an occurrence ends at `at`).", default=True)
    count: int = field(doc="How many times it holds at once, in items, for a state the officials count ('3 pieces in "
                           "the net': 3); the match log gives it as the count. 1 (the default) otherwise.", default=1)
    at: float = field(doc="When it was decided, in seconds on the match clock: at or before the snapshot's time; "
                          "left out, the snapshot's time.")


@record
class Snapshot(Checked):
    """What the engine reports at one tick (`explain ContactKind` for the tiers). JSON: {"t": 12.5, "robots": {id:
    RobotFacts}, "pieces": {id: PieceFacts or null}, "events": [FieldEvent], "settings": {key: name}}. The first of a
    match gives every robot and piece; each later one may give only the bodies whose reported values changed (a
    sparse snapshot), and the referee holds the rest as they were. A snapshot holds from its time to the next's."""
    t: float = field(doc="Its time, in seconds on the match clock (computed); each later than the one before.")
    robots: tuple[RobotFacts, ...] = field(doc="Robots by the engine's id: a JSON object from id to RobotFacts.",
                                           default=())
    people: tuple[PersonFacts, ...] = field(
        doc="Optional opening roster as an object from ids to PersonFacts. An explicit empty roster says no people. "
            "Only the opening snapshot gives it.", default=())
    pieces: tuple[PieceFacts, ...] = field(doc="Pieces by the engine's id: a JSON object from id to PieceFacts, or "
                                               "to null for a piece taken off the field.", default=())
    events: tuple[FieldEvent, ...] = field(doc="The field events since the snapshot before (asserted). Never held.",
                                           default=())
    deliveries: tuple[PieceDelivery, ...] = field(doc="Completed deliveries, each with a fresh piece position at this tick.",
                                                     default=())
    settings: tuple[str, ...] = field(
        doc="The setting of each moving field thing the engine controls, by its geometry key (asserted): a JSON object "
            "from key to the name of one of its geometry configurations ('open'). Held until changed.", default=())
    tie_breaks: tuple[Alliance, ...] = field(
        doc="Field-system tie-break results by credit-lead state id, a JSON object from id to BLUE or RED. "
            "Report a result by the state's decision time. The referee uses it only if the native counts tie.",
        default=())
    resting_robots: tuple[str, ...] = field(
        doc="Unique roster ids observed to be at rest at this tick. A season's early rest check requires every "
            "robot. The observation is never held to the next tick.", default=())
    states: tuple[StateFact, ...] = field(doc="States the engine asserts at this tick (asserted), each held until "
                                              "asserted again.", default=())


@record
class StateChange(Checked):
    """One line of the state timeline, and of a step's changes: a state began, paused, resumed or ended for one
    holder. The engine applies it from its next tick."""
    state: str = field(doc="Id of the observed STATE Achievement.")
    holder: str = field(doc="Who or what is in it: a robot's id, an alliance (BLUE, RED) or a field thing's key.")
    change: Transition = field(doc="BEGIN, PAUSE, RESUME or END.")
    at: float = field(doc="When, in seconds on the match clock (a timed end at its own moment, between ticks).")


@record
class Credit(Checked):
    """Occurrences the referee credited, as the match log lists them, and whether they rest on asserted facts."""
    achievement: str = field(doc="Id of the Achievement.")
    alliance: Alliance = field(doc="The alliance credited.")
    robot: str | Blank = field(doc="The robot's id for a robot achievement; null for an alliance's.")
    period: str = field(doc="Id of the Period it is credited to (its Award's credit event decides).")
    count: int = field(doc="How many occurrences, in items.")
    asserted: bool = field(doc="True when deciding them read an asserted fact (a touch, a support, a field event, a "
                               "setting); False when they rest on computed facts only.")
    officials_call: bool = field(doc="True when they rest on an officials' call the engine asserted for the officials "
                                     "(`explain StateFact`): 'asserted, officials' call'. False otherwise, a field "
                                     "system's assertion included.")
    checks: tuple[int | str, ...] = field(doc="Fixed assessment times that gave these credits, in seconds. A whole "
                                             "second is an integer and a fraction is 'n/d'. Omitted when none.",
                                         default=())


@record
class Violation(Checked):
    """A rule broken, as the referee computed it from the snapshots, with what it costs."""
    rule: str = field(doc="Id of the Limit or Requirement broken.")
    robot: str = field(doc="The id of the robot that broke it.")
    alliance: Alliance = field(doc="Its alliance.")
    begin: float = field(doc="When it began, in seconds on the match clock.")
    end: float | Blank = field(doc="When it ended; null while it goes on (in a step's output).")
    period: str = field(doc="The Period (or Stage word) it began in, which picks the cost's tiers.")
    value: float | Blank = field(doc="The measured amount that broke a Limit, in the measure's base unit; null for a "
                                     "Requirement.")
    asserted: bool = field(doc="True when deciding it read an asserted fact.")
    cost: dict = field(doc="What it costs, as the `cost` command works it with no trigger the officials judge and its "
                           "length in seconds: {\"tiers\": [numbers], \"opponent_points\": an amount or null when a gap or "
                           "dispute touches the rule, \"lines\": [words]}. Its Sanctions are in the match log.")
    excusable: tuple[str, ...] = field(doc="The allowances under which officials may excuse it (Allowance words); "
                                           "empty when none.", default=())


@record
class PersonViolation(Violation):
    """ + '"""' + """A rule violated by a registered person.""" + '"""' + """
    robot: Blank = field(doc="Null for a violation by a person.")
    person: str = field(doc="Id of the person who broke the rule.")


@record
class Undecided(Checked):
    """A typed test the referee could not decide from the snapshots, and the fact that was missing. It gives no
    credit and no violation."""
    test: str = field(doc="Id of the Achievement, Limit or Requirement whose test could not be decided.")
    holder: str = field(doc="Who it was tested on: a robot's id, an alliance, a piece's id or a field thing's key.")
    fact: str = field(doc="Which of its facts, as `timeline` names them ('conditions.1', 'begun_by.2', 'demands.1', "
                          "'measure'), or 'definition' when its definition holds no typed condition.")
    missing: str = field(doc="The fact the snapshots did not carry, in words ('the height band of part ROBOT').")
    first: float = field(doc="The first moment it could not be decided, in seconds on the match clock.")
    last: float = field(doc="The last such moment.")
    ticks: int = field(doc="At how many snapshots it could not be decided.")


@record
class EventSeen(Checked):
    """A field event the engine reported, and what the referee credited for it (nothing: an event it paid 0)."""
    at: float = field(doc="When it happened, in seconds on the match clock.")
    key: str = field(doc="Where, as FieldEvent.key.")
    piece: str | Blank = field(doc="The piece's id, or null.")
    robot: str | Blank = field(doc="The robot's id, or null.")
    person: str | Blank = field(doc="The observed registered person responsible for the event, if given.",
                                    default=Blank.NOT_APPLICABLE)
    credited: tuple[str, ...] = field(doc="Ids of the Achievements it was credited as; empty when none.")
    direction: CrossingDirection | Blank = field(doc="The reported crossing direction, when given.",
                                                  default=Blank.NOT_APPLICABLE)
    entry: PassageEntry | Blank = field(doc="The entry link the observer gave, when given.", default=Blank.NOT_APPLICABLE)


REFEREE_TYPES: tuple[type, ...] = (Snapshot, RobotFacts, PersonFacts, PartPlace, PieceFacts, PersonHandling, Touch, PassageEntry, FieldEvent, StateFact,
                                   StateChange, Credit, Violation, PersonViolation, Undecided, EventSeen,
                                   PieceDelivery, DeliveryCrossing, DeliveryVerdict)
"""The referee's input (a snapshot and its parts) and outputs, for `explain`."""
