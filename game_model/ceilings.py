"""Rows for the ceilings on what awards earn together, and for the kinds of penalty."""

from dataclasses import field

from .base import Fact, Named, record
from .field import Thing, Zone
from .quantities import Count, OtherCredit, Points, RankingPoints
from .scoring import Award
from .typecheck import FieldError
from .vocab import Blank, CapScope, PenaltyEffect, ThingKind


@record
class Cap(Fact):
    """A ceiling on what some awards earn together. A ceiling on a number of occurrences keeps the most
    valuable ones: over several levels of one state with most 1 per robot, each robot keeps its best level
    (so a deemed higher level replaces a lower one)."""
    over: tuple[Award, ...] = field(doc="Awards added together under the ceiling.")
    per: CapScope = field(doc="Whose total is limited: each robot's or each alliance's, in one match.")
    most: Count | Points | RankingPoints | OtherCredit = field(
        doc="The largest total: a number of occurrences (items), match points, ranking points or other credit. "
            "Reaching it is allowed.")
    each_copy_of: Thing | Zone | Blank = field(
        doc="For a ceiling that holds in each copy of a target on its own ('at most 1 piece in each of an alliance's "
            "3 slots'): that Thing or Zone. The ceiling, a Count, then holds for each copy, for each holder `per` "
            "names; a match log gives the copy number (1 up to the copies its owner has) on every line it reads "
            "(Happened.copy), and `score` keeps the most valuable occurrences in each copy. Blank.NOT_APPLICABLE "
            "(the default): one ceiling over all copies.", default=Blank.NOT_APPLICABLE)

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if not self.over:
            raise FieldError(f"Cap {self.id!r}: name at least one award")
        target = self.each_copy_of
        if isinstance(target, Thing) and target.kind is ThingKind.GROUPING and not isinstance(target.copies, Count):
            raise FieldError(f"Cap {self.id!r}: {target.id} is a grouping without its own numbered copies. "
                             "Use a target with a single set of numbered copies in each_copy_of")
        if not isinstance(self.each_copy_of, Blank) and (not isinstance(self.most, Count) or any(
                not isinstance(a.each_beyond, Blank) for a in self.over)):
            raise FieldError(f"Cap {self.id!r}: a ceiling in each copy is a Count of occurrences, over awards paid once "
                             f"per occurrence (no each_beyond)")
        if not isinstance(self.most, Count):
            wrong = [a.id for a in self.over if type(a.value) is not type(self.most)]
            if wrong:
                raise FieldError(f"Cap {self.id!r}: most is {type(self.most).__name__} but {wrong} give another kind")


@record
class Penalty(Named):
    """A kind of penalty the rules can give, such as a foul, a card or disabling a robot."""
    points_to_opponent: Points = field(doc="Match points the opponent receives each time it is given. 0 when none.")
    effect: PenaltyEffect = field(doc="What else it does.")
