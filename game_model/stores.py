"""Rows for items an alliance or robot collects during a match and later spends."""

from dataclasses import field

from .base import Checked, Fact, record
from .quantities import Count
from .scoring import Achievement, Observed
from .typecheck import FieldError
from .vocab import Actor, Unbounded


@record
class Use(Checked):
    """What one occurrence of an achievement takes from a Store: it can happen only while the store holds at least
    `count` items, and happening takes them out ('starting a surge needs 2 stored crates and uses them')."""
    achievement: Achievement = field(doc="The achievement that uses items: each occurrence of an event, or each time "
                                         "a state begins, takes `count`.")
    count: Count = field(doc="How many items one occurrence needs and takes out, in items. At least 1.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if self.count.si < 1 or not isinstance(self.achievement.test, Observed):
            raise FieldError(f"Use: {self.achievement.id!r} must be observed and use at least 1 item")


@record
class Store(Fact):
    """A count that an alliance (or a robot) builds up during the match and later spends: items it collects
    toward an action ('crates in the vault count toward a surge; a surge uses 2'). Occurrences of `fills` put items
    in, up to `most` at once; each occurrence of an achievement in `used_by` takes its count out, and can happen
    only while the store holds that many. It is empty when the match starts. `score` refuses a log that uses more
    than it fills. Written after the achievements it names."""
    holder: Actor = field(doc="Whose store: ALLIANCE (each alliance has its own) or ROBOT (each robot has its own).")
    fills: tuple[Achievement, ...] = field(
        doc="Observed achievements of a ROBOT or the ALLIANCE (never a piece or element state) each of whose "
            "occurrences puts one item in, while it holds fewer than `most`; one that "
            "arrives when it is full is not kept. Occurrences that do not count toward it (those made while a state "
            "holds, 'crates scored during a surge do not count toward the next') are an achievement of their own, "
            "with that state in Observed.conditions, and are not listed. At least one.")
    most: Count | Unbounded = field(doc="The most items it holds at once ('at most 2 at a time'), in items, or "
                                        "Unbounded.")
    used_by: tuple[Use, ...] = field(doc="Achievements that take items out, and how many each takes ('a surge uses "
                                         "2; the assist button uses 1'). At least one.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        where = f"Store {self.id!r}"
        if self.holder not in (Actor.ALLIANCE, Actor.ROBOT):
            raise FieldError(f"{where}: the holder is ALLIANCE or ROBOT")
        if not self.fills or not self.used_by:
            raise FieldError(f"{where}: name at least one achievement in `fills` and one Use in `used_by`")
        allowed = (Actor.ROBOT,) if self.holder is Actor.ROBOT else (Actor.ROBOT, Actor.ALLIANCE)
        wrong = [a.id for a in (*self.fills, *(u.achievement for u in self.used_by))
                 if a.actor not in allowed or not isinstance(a.test, Observed)]
        if wrong:
            raise FieldError(f"{where}: {wrong} must be observed achievements of a {' or '.join(x.name for x in allowed)}"
                             f" (a robot's occurrences count toward its alliance's store)")
