"""Rows for the ceilings on what awards earn together, and for the kinds of penalty."""

from dataclasses import field

from .base import Fact, record
from .quantities import Count, OtherCredit, Points, RankingPoints
from .scoring import Award
from .typecheck import FieldError
from .vocab import CapScope, PenaltyEffect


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

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if not self.over:
            raise FieldError(f"Cap {self.id!r}: name at least one award")
        if not isinstance(self.most, Count):
            wrong = [a.id for a in self.over if type(a.value) is not type(self.most)]
            if wrong:
                raise FieldError(f"Cap {self.id!r}: most is {type(self.most).__name__} but {wrong} give another kind")


@record
class Penalty(Fact):
    """A kind of penalty the rules can give, such as a foul, a card or disabling a robot."""
    points_to_opponent: Points = field(doc="Match points the opponent receives each time it is given. 0 when none.")
    effect: PenaltyEffect = field(doc="What else it does.")
