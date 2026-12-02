"""What the answers need from every season: selectors by part role, measure and stage, and fields that must be
entered. `check` and `snapshot` read this list, and so does the answers code; a season states each fact or says,
in a NotStated row, that its sources state none."""

from contextlib import contextmanager
from functools import wraps
from contextvars import ContextVar
from dataclasses import field

from .base import Checked, Document, Record, Source, record
from .field import FIELD_SIDE, Game, Piece, Thing, Zone, times_meet
from .pieces import Supply
from .rules import Limit, Requirement
from .scoring import Achievement, Award, InZone, unwrap
from .season import Season
from .sizes import Dimension
from .typecheck import FieldError
from .vocab import Belonging, Blank, Measure, Stage, ThingKind
from .vocab_docs import DocKind
from .vocab_select import PartRole


@record
class NotStated(Record):
    """The sources state no fact for a selector the answers need (`explain Need`): no part plays a role, no Limit
    bounds a measure of a role at a stage, or no size gives a measure of a kind of piece (its mass). Written with its
    reason, and the source that shows the absence where there is one, so a forgotten fact is told apart from one the
    manual leaves out. A role not stated makes every measure of that role, or measured from it, not stated too."""
    role: PartRole | Blank = field(
        doc="The part role the selector names (`explain PartRole`); Blank.NOT_APPLICABLE for a measure of a kind of "
            "piece (`piece`).")
    measure: Measure | Blank = field(
        doc="The measure of the role, or of the piece, that is not stated; Blank.NOT_APPLICABLE when the role itself "
            "is not: no part the sources name plays it.")
    stage: Stage | Blank = field(
        doc="The stage the measure would apply in, as the selector names it (MATCH_START for the starting "
            "configuration, WHOLE_MATCH for play, INSPECTION for the build); Blank.NOT_APPLICABLE with the role "
            "itself, and for a measure of a kind of piece (a piece's size has no stage).")
    reason: str = field(doc="Why the answer is 'not stated', in plain words: what the sources say instead, or "
                            "where one would look and find nothing ('the rule book gives no outline').")
    sources: tuple[Source, ...] = field(
        doc="The sources that show the absence (the section that lists the robot's sizes without it). Empty (the "
            "default) when no one place shows it.", default=())
    piece: Piece | Blank = field(
        doc="For a measure of a kind of piece the answers need (`explain Need`: its MASS), that kind of piece, whose "
            "sources give no such size ('the ball's weight varies'); role and stage are then Blank.NOT_APPLICABLE. "
            "Blank.NOT_APPLICABLE (the default) for a part role's selector.", default=Blank.NOT_APPLICABLE)

    def __post_init__(self) -> None:
        Record.__post_init__(self)
        blanks = (Blank.NOT_STATED, Blank.NOT_ENTERED)
        if isinstance(self.piece, Piece):
            if self.role is not Blank.NOT_APPLICABLE or self.stage is not Blank.NOT_APPLICABLE or isinstance(
                    self.measure, Blank):
                raise FieldError(f"NotStated {self.id!r}: a measure of a piece names the piece and the measure, with "
                                 f"role and stage Blank.NOT_APPLICABLE")
        elif not isinstance(self.role, PartRole) or isinstance(self.measure, Blank) != isinstance(
                self.stage, Blank) or self.measure in blanks or self.stage in blanks:
            raise FieldError(f"NotStated {self.id!r}: a role alone (measure and stage Blank.NOT_APPLICABLE), a "
                             f"measure of the role at a stage, or a measure of a piece (`piece`)")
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
PIECE_NEEDS: tuple[tuple[Measure, str], ...] = ((Measure.MASS, "each kind of piece's mass"),)
"""Measures of every kind of piece the answers need (`piece_sizes`): a Dimension of that measure of the piece or of a
group it is in, or a NotStated row naming the piece and the measure. A size of a part of the piece does not state
it: a part's weight is not the piece's."""


def _named(row: Thing, s: Season) -> bool:
    return row.kind in FIELD_SIDE or row.kind is ThingKind.ROBOT or bool(row.roles)


def _paid(row: Achievement, s: Season) -> bool:
    return any(a.achievement is row for a in s.of_type(Award))


FIELD_NEEDS: tuple[tuple[type, str, object, str], ...] = (
    (Document, "location", lambda r, s: r.kind is DocKind.MANUAL, "each MANUAL document"),
    (Document, "sha256", lambda r, s: r.kind is DocKind.MANUAL, "each MANUAL document"),
    (Game, "evidence_cutoff", lambda r, s: True, "the Game row"),
    (Game, "year", lambda r, s: True, "the Game row"),
    (Game, "name", lambda r, s: True, "the Game row"),
    (Award, "credit_event", lambda r, s: bool(r.during), "each award with credit periods"),
    (Award, "term", lambda r, s: True, "each award"),
    (Achievement, "term", _paid, "each achievement an award pays"),
    (Piece, "term", lambda r, s: True, "each kind of piece"),
    (Zone, "term", lambda r, s: True, "each zone"),
    (Thing, "term", _named, "each field thing (field, structure, marking, target), the robot, and each Thing with "
                            "a role"),
)
"""Fields the answers read, by row type, field and which rows (a test of the row and its season): each must be
entered (any value but Blank.NOT_ENTERED; Blank.NOT_STATED is the explicit answer that the sources give none)."""
ANSWERS_TERM = ("every other row the answers name needs a term too: a state a threshold counts or waits on, a place a "
                "condition names, a feature a size is of, a role's Thing; Blank.NOT_STATED when the manual prints "
                "none")
"""The term need beyond FIELD_NEEDS: whatever the answers document names (forms.needed finds it by building it)."""


def _of_piece(of: object, piece: Piece) -> bool:
    """A row is the piece, a part of it (a FEATURE part_of it), or a group it is a member of."""
    of = unwrap(of)
    return of is piece or piece in getattr(of, "part_of", ()) or piece in getattr(of, "members", ())


def piece_sizes(season: Season, piece: Piece, measure: Measure) -> list[Dimension]:
    """The Dimensions of this measure that size a kind of piece: of the piece, or of a group it is a member of."""
    def whole(of: object) -> bool:
        of = unwrap(of)
        return of is piece or (isinstance(of, Thing) and of.kind is ThingKind.GROUPING and piece in of.members)
    return [d for d in season.of_type(Dimension) if d.measure is measure and whole(d.of)]


def piece_not_stated(season: Season, piece: Piece, measure: Measure) -> NotStated | None:
    """The NotStated row that says the sources give no such measure of this kind of piece."""
    return next((r for r in season.of_type(NotStated) if r.piece is piece and r.measure is measure), None)


def _field_size(measure: Measure):
    def lacking(s: Season) -> list[str]:
        sized = any(d.measure is measure and isinstance(unwrap(d.of), Thing) and unwrap(d.of).kind is ThingKind.FIELD
                    for d in s.of_type(Dimension))
        return [] if sized else ["(season)"]
    return lacking


def _manuals(s: Season) -> list[Document]:
    return [d for d in s.of_type(Document) if d.kind is DocKind.MANUAL]


def places_robot(r: Requirement) -> bool:
    """A rule on the robot at the match start that places it in a zone of the field: an InZone demand naming a zone
    that is not one each robot carries with it (a band around its own outline places it nowhere on the field)."""
    return Stage.MATCH_START in r.when and plays(r.actor, PartRole.ROBOT) and any(
        isinstance(d, InZone) and any(unwrap(z).belongs is not Belonging.EACH_ROBOT for z in d.zones)
        for d in r.demands)


def _starts(s: Season) -> list[str]:
    with reading(s):  # places_robot asks `plays` (read_whole, below)
        return [] if any(places_robot(r) for r in s.of_type(Requirement)) else ["(season)"]


ROW_NEEDS: tuple[tuple[str, object], ...] = (
    ("a manual: a Document of kind MANUAL", lambda s: [] if _manuals(s) else ["(season)"]),
    ("the manual's edition: Document.version as printed ('not printed' when it prints none), never empty",
     lambda s: [d.id for d in _manuals(s) if not d.version.strip()]),
    ("the field's depth: a DEPTH Dimension of the FIELD Thing (its band Blank.NOT_STATED when the sources give "
     "none)", _field_size(Measure.DEPTH)),
    ("the field's width: a WIDTH Dimension of the FIELD Thing", _field_size(Measure.WIDTH)),
    ("each kind of piece's size: a Dimension of it, of a part of it, or of a group it is in",
     lambda s: [p.id for p in s.of_type(Piece) if not any(_of_piece(d.of, p) for d in s.of_type(Dimension))]),
    ("each kind of piece's total: a Supply of it (or of a group it is in) drawn from no other (share_of empty)",
     lambda s: [p.id for p in s.of_type(Piece)
                if not any(not x.share_of and _of_piece(x.piece, p) for x in s.of_type(Supply))]),
    ("where a robot starts: a Requirement on the robot at Stage.MATCH_START whose demands place it in a zone of "
     "the field (InZone; not a zone each robot carries, such as a band around its own outline)", _starts),
)
"""Rows the answers read that no part role selects: (what, a test of the season giving what lacks them: row ids,
or '(season)'). `check` reports each that lacks any."""


def lacking(season: Season) -> list[tuple[str, str]]:
    """(where, message) for each needed field left not entered and each needed row missing, as `check` reports
    them under `needed`."""
    out = []
    for row_type, name, which, words in FIELD_NEEDS:
        missing = [r.id for r in season.of_type(row_type) if which(r, season) and getattr(r, name) is Blank.NOT_ENTERED]
        if missing:
            out.append((f"{row_type.__name__}.{name}", f"{len(missing)} not entered ({words}): "
                        + ", ".join(missing[:8]) + (" ..." if len(missing) > 8 else "")))
    for what, test in ROW_NEEDS:
        missing = test(season)
        if missing:
            out.append(("(season)", f"{what}: missing" + ("" if missing == ["(season)"] else
                                                          " for " + ", ".join(missing[:8]))))
    for measure, what in PIECE_NEEDS:
        missing = [p.id for p in season.of_type(Piece)
                   if not piece_sizes(season, p, measure) and piece_not_stated(season, p, measure) is None]
        if missing:
            out.append(("(season)", f"{what}: a {measure.name} Dimension of the piece or of a group it is in, or a "
                                    f"NotStated row (piece, measure) with the reason the sources give none: missing "
                                    f"for " + ", ".join(missing[:8])))
    return out


PLACED: ContextVar[frozenset[str]] = ContextVar("PLACED", default=frozenset())
"""Ids of the Things the season being read picks out by where they are (`placed`), set by `reading`."""


def placed(season: Season) -> frozenset[str]:
    """The Things an EXTENSION Dimension places ('its parts outside its frame, except its bumpers'): parts picked out
    by where they are, which leave parts out of that place but are not the whole less them (`explain
    Thing.leaves_out`), and the rest of the whole beside such parts alone (what lies inside the frame)."""
    first = {unwrap(d.of).id for d in season.of_type(Dimension)
             if d.measure is Measure.EXTENSION and isinstance(unwrap(d.of), Thing)}
    rest = {t.id for t in season.of_type(Thing) if t.leaves_out and all(x.id in first for x in t.leaves_out)}
    return frozenset(first | rest)


@contextmanager
def reading(season: Season):
    """While reading a season, `plays` knows which of its Things are picked out by place."""
    token = PLACED.set(placed(season))
    try:
        yield
    finally:
        PLACED.reset(token)


def read_whole(work):
    """`work(season, ...)` run inside `reading(season)`: every reader of a season whose answer rests on `plays` (the
    answers, `check`'s needed and one-form checks) is one, so `plays` never answers by the context it is called in."""
    @wraps(work)
    def within(season: Season, *args, **kwargs):
        with reading(season):
            return work(season, *args, **kwargs)
    return within


def plays(row: object, role: PartRole, parts: bool = False) -> bool:
    """Whether a row (bare or through a Copy) plays a part role: the robot's kind plays ROBOT, a Thing its listed
    roles, a whole less some parts what its whole plays (unless it lists a role of its own: a perimeter that leaves
    out minor protrusions is the perimeter, not the robot; or the season being read picks it out by where it is,
    `reading`), and with `parts` a part of a Thing that plays it."""
    row = unwrap(row)
    if not isinstance(row, Thing):
        return False
    if role in row.roles or (role is PartRole.ROBOT and row.kind is ThingKind.ROBOT):
        return True
    if (row.leaves_out and not row.roles and row.id not in PLACED.get()
            and any(plays(w, role) for w in row.part_of)):
        return True
    return parts and any(plays(w, role, True) for w in row.part_of)


def answering(season: Season, need: Need) -> list:
    """The rows that state a needed fact, in season order: the Things that play the role, or the Limits of the
    measure whose subject plays the role, whose `when` meets the stage and whose reference plays `reference`."""
    with reading(season):
        if isinstance(need.measure, Blank):
            return [t for t in season.of_type(Thing) if plays(t, need.role)]
        return [x for x in season.of_type(Limit) if x.measure is need.measure
                and plays(x.subject, need.role, need.parts) and times_meet((need.stage,), x.when)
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
