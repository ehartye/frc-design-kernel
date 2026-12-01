"""What the answers need from every season: selectors by part role, measure and stage, and fields that must be
entered. `check` and `release` read this list, and so does the answers code; a season states each fact or says,
in a NotStated row, that its sources state none."""

from dataclasses import field

from .base import Checked, Document, Record, Source, record
from .field import FIELD_SIDE, Game, Piece, Thing, Zone, times_meet
from .rules import Limit
from .scoring import Award, unwrap
from .season import Season
from .typecheck import FieldError
from .vocab import Blank, Measure, Stage, ThingKind
from .vocab_docs import DocKind
from .vocab_select import PartRole


@record
class NotStated(Record):
    """The sources state no fact for a selector the answers need (`explain Need`): no part plays a role, or no
    Limit bounds a measure of a role at a stage. Written with its reason, and the source that shows the absence
    where there is one, so a forgotten fact is told apart from one the manual leaves out. A role not stated makes
    every measure of that role, or measured from it, not stated too."""
    role: PartRole = field(doc="The part role the selector names (`explain PartRole`).")
    measure: Measure | Blank = field(
        doc="The measure of the role that is not stated; Blank.NOT_APPLICABLE when the role itself is not: no part "
            "the sources name plays it.")
    stage: Stage | Blank = field(
        doc="The stage the measure would apply in, as the selector names it (MATCH_START for the starting "
            "configuration, WHOLE_MATCH for play, INSPECTION for the build); Blank.NOT_APPLICABLE with the role "
            "itself.")
    reason: str = field(doc="Why the answer is 'not stated', in plain words: what the sources say instead, or "
                            "where one would look and find nothing ('the rule book gives no outline').")
    sources: tuple[Source, ...] = field(
        doc="The sources that show the absence (the section that lists the robot's sizes without it). Empty (the "
            "default) when no one place shows it.", default=())

    def __post_init__(self) -> None:
        Record.__post_init__(self)
        if isinstance(self.measure, Blank) != isinstance(self.stage, Blank) or Blank.NOT_STATED in (
                self.measure, self.stage) or Blank.NOT_ENTERED in (self.measure, self.stage):
            raise FieldError(f"NotStated {self.id!r}: a role alone (measure and stage Blank.NOT_APPLICABLE), or a "
                             f"measure of the role at a stage")
        if not self.reason.strip():
            raise FieldError(f"NotStated {self.id!r}: give the reason")


@record
class Need(Checked):
    """One fact the answers need from every season, as a selector: a part role, or a measure of a role at a stage
    (and, for a size measured from another part, that part's role). A measure is stated by a Limit of that measure
    whose subject plays the role and whose `when` meets the stage (WHOLE_MATCH meets every period, ALWAYS every
    stage). `check` reports a season that neither states it nor says, in a NotStated row, that its sources do not.
    `explain Need` lists them all."""
    what: str = field(doc="The fact in plain words, as answers and `check` name it.")
    role: PartRole = field(doc="The role of the subject (`explain PartRole`).")
    measure: Measure | Blank = field(doc="The measure; Blank.NOT_APPLICABLE when the role itself is needed.")
    stage: Stage | Blank = field(doc="The stage the Limit's `when` must meet; Blank.NOT_APPLICABLE with the role.")
    reference: PartRole | Blank = field(
        doc="For a size measured from another part, the role that part plays (an extension beyond the perimeter). "
            "Blank.NOT_APPLICABLE (the default) otherwise.", default=Blank.NOT_APPLICABLE)
    parts: bool = field(doc="True when a part of the role's Thing may be the subject (the bumpers' padding for the "
                            "bumpers' heights). False (the default): the Thing itself, or the whole less some "
                            "parts (Thing.leaves_out).", default=False)


NA = Blank.NOT_APPLICABLE
R = PartRole
NEEDS: tuple[Need, ...] = (
    Need(what="the robot", role=R.ROBOT, measure=NA, stage=NA),
    Need(what="the robot's perimeter", role=R.PERIMETER, measure=NA, stage=NA),
    Need(what="the bumpers", role=R.BUMPERS, measure=NA, stage=NA),
    Need(what="the battery", role=R.BATTERY, measure=NA, stage=NA),
    Need(what="starting perimeter", role=R.PERIMETER, measure=Measure.PERIMETER, stage=Stage.MATCH_START),
    Need(what="starting height", role=R.ROBOT, measure=Measure.HEIGHT, stage=Stage.MATCH_START),
    Need(what="height in play", role=R.ROBOT, measure=Measure.HEIGHT, stage=Stage.WHOLE_MATCH),
    Need(what="extension beyond the perimeter at the start", role=R.ROBOT, measure=Measure.EXTENSION,
         stage=Stage.MATCH_START, reference=R.PERIMETER),
    Need(what="extension beyond the perimeter in play", role=R.ROBOT, measure=Measure.EXTENSION,
         stage=Stage.WHOLE_MATCH, reference=R.PERIMETER),
    Need(what="bumper top height in play", role=R.BUMPERS, measure=Measure.TOP_ABOVE, stage=Stage.WHOLE_MATCH,
         parts=True),
    Need(what="bumper bottom height in play", role=R.BUMPERS, measure=Measure.BOTTOM_ABOVE, stage=Stage.WHOLE_MATCH,
         parts=True),
    Need(what="robot mass", role=R.ROBOT, measure=Measure.MASS, stage=Stage.INSPECTION),
)
"""Every selector the answers need. A new one is added here, never by a season."""


def _named(row: Thing) -> bool:
    return row.kind in FIELD_SIDE or row.kind is ThingKind.ROBOT or bool(row.roles)


FIELD_NEEDS: tuple[tuple[type, str, object, str], ...] = (
    (Document, "location", lambda r: r.kind is DocKind.MANUAL, "each MANUAL document"),
    (Document, "sha256", lambda r: r.kind is DocKind.MANUAL, "each MANUAL document"),
    (Game, "evidence_cutoff", lambda r: True, "the Game row"),
    (Award, "credit_event", lambda r: bool(r.during), "each award with credit periods"),
    (Award, "term", lambda r: True, "each award"),
    (Piece, "term", lambda r: True, "each kind of piece"),
    (Zone, "term", lambda r: True, "each zone"),
    (Thing, "term", _named, "each field thing (field, structure, marking, target), the robot, and each Thing with "
                            "a role"),
)
"""Fields the answers read, by row type, field and which rows: each must be entered (any value but
Blank.NOT_ENTERED; Blank.NOT_STATED is the explicit answer that the sources give none)."""


def plays(row: object, role: PartRole, parts: bool = False) -> bool:
    """Whether a row (bare or through a Copy) plays a part role: the robot's kind plays ROBOT, a Thing its listed
    roles, a whole less some parts what its whole plays, and with `parts` a part of a Thing that plays it."""
    row = unwrap(row)
    if not isinstance(row, Thing):
        return False
    if role in row.roles or (role is PartRole.ROBOT and row.kind is ThingKind.ROBOT):
        return True
    if row.leaves_out and any(plays(w, role) for w in row.part_of):
        return True
    return parts and any(plays(w, role, True) for w in row.part_of)


def answering(season: Season, need: Need) -> list:
    """The rows that state a needed fact, in season order: the Things that play the role, or the Limits of the
    measure whose subject plays the role, whose `when` meets the stage and whose reference plays `reference`."""
    if isinstance(need.measure, Blank):
        return [t for t in season.of_type(Thing) if plays(t, need.role)]
    return [x for x in season.of_type(Limit) if x.measure is need.measure and plays(x.subject, need.role, need.parts)
            and times_meet((need.stage,), x.when)
            and (isinstance(need.reference, Blank) or plays(x.reference, need.reference))]


def not_stated(season: Season, need: Need) -> NotStated | None:
    """The NotStated row that answers a needed fact: one for this selector, or for its role or reference role."""
    roles = {need.role} | ({need.reference} if isinstance(need.reference, PartRole) else set())
    for row in season.of_type(NotStated):
        if (row.role, row.measure, row.stage) == (need.role, need.measure, need.stage) or (
                row.role in roles and isinstance(row.measure, Blank)):
            return row
    return None


def selects(row: NotStated) -> list[Need]:
    """The needed facts a NotStated row is written for (its own selector; a role names the role's need)."""
    return [n for n in NEEDS if (n.role, n.measure, n.stage) == (row.role, row.measure, row.stage)]
