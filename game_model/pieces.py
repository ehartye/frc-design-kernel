"""Rows for where game pieces start a match and the ways they move."""

from dataclasses import field

from .base import Band, Fact, record
from .field import EVENTS_DOC, EventKind, Period, Piece, Thing, Zone
from .quantities import Count, Duration
from .scoring import Achievement, Copy
from .typecheck import FieldError
from .vocab import Actor, Belonging, Blank, Choice, Stage, ThingKind


@record
class Supply(Fact):
    """How many pieces start a match in one place, or in all: a total, or a share drawn from totals.
    A total (pieces 'at' the field, `share_of` empty) says how many exist. A share says how many of them start
    in one place; shares of one total use exactly that total, so what one place takes the others lose
    ('the rest', 'any not preloaded'). A setup fact is a Supply; a rule that charges a cost for breaking it is
    a Limit as well."""
    piece: Piece | Thing = field(doc="The kind of piece, or a GROUPING of kinds when the source lets the teams "
                                     "choose among kinds ('1 of either kind'). The pieces are those of the owner "
                                     "named by `whose`.")
    at: Thing | Zone | Copy = field(doc="Where they start: a zone, a field structure or marking, the robot (preloaded), "
                                        "or the field for a total. Whose copy is seen from the owner named by "
                                        "`whose`: Copy(dock, OPPONENT) for 'staged in the opponent's dock'.")
    whose: Belonging = field(doc="Whose count least and most are: one alliance's, the whole field's, or one robot's.")
    least: Count = field(doc="The fewest that start here, in items.")
    most: Count = field(doc="The most that start here, in items. Equal to least when fixed.")
    chosen: Choice = field(doc="Whether the number is fixed or chosen by the teams within least to most.")
    share_of: tuple[Supply, ...] = field(doc="The totals these pieces are drawn from: one per kind when `piece` is "
                                             "a group. A share may be drawn from a larger share ('of those, 3 at "
                                             "the wall'). Empty for a total, or a supply drawn from no stated total.")
    events: tuple[EventKind, ...] = field(doc=EVENTS_DOC + " A total that differs by kind of event is a total per "
                                              "value; shares the sources state for one of them are drawn from it.",
                                          default=())

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if self.least > self.most:
            raise FieldError(f"Supply {self.id!r}: least {self.least!r} is more than most {self.most!r}")
        if isinstance(self.piece, Thing) and self.piece.kind is not ThingKind.GROUPING:
            raise FieldError(f"Supply {self.id!r}: piece must be a Piece or a GROUPING Thing of pieces")


@record
class Route(Fact):
    """A way the field or the rules let pieces move from one place to another, such as a return path
    or a place where people hand pieces in. A Requirement may allow only some routes (ONLY_THESE) or forbid one
    (MUST_NOT: 'may not hand pieces to an opponent robot')."""
    pieces: tuple[Piece | Achievement, ...] = field(
        doc="The kinds of piece that can move this way: those of the alliance whose people or robots move them, or "
            "any for a field structure or staff. A piece state (Actor.PIECE) names only pieces in that state "
            "('crates that left the field other than through the hatch are put back by staff').")
    from_place: Thing | Zone | Copy = field(doc="Where the pieces leave. Whose copy is seen from whoever moves them "
                                                "(`moved_by`).")
    to_place: Thing | Zone | Copy = field(doc="Where the pieces arrive. Whose copy is seen from whoever moves them: "
                                              "Copy(robot, OPPONENT) for 'to opponent robots'.")
    through: tuple[Thing | Zone | Copy, ...] = field(
        doc="Openings, structures or zones the pieces pass through on the way, all of them, when the source names "
            "them ('brought in by a loader, through the hatch': the hatch, or Copy(hatch, OWN) when each alliance "
            "has one). Empty when the source names none.")
    moved_by: Thing = field(doc="Who or what moves them: a person's role, the robot, or a field structure.")
    during: tuple[Period | Stage, ...] = field(doc="When this way is open. At least one period or stage.")
    takes: Band | Blank = field(doc="How long the move takes, in seconds. Blank.NOT_STATED when the source gives "
                                    "no time.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if not self.during:
            raise FieldError(f"Route {self.id!r}: name at least one period or stage in `during`")
        wrong = [p.id for p in self.pieces if isinstance(p, Achievement) and p.actor is not Actor.PIECE]
        if wrong:
            raise FieldError(f"Route {self.id!r}: {wrong} are not piece states; `pieces` names kinds of piece or "
                             f"piece states (Actor.PIECE)")
        if isinstance(self.takes, Band) and self.takes.quantity_type() not in (None, Duration):
            raise FieldError(f"Route {self.id!r}: takes must be a Duration band")
