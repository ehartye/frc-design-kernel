"""Rows for stated sizes and measures, and for positions in the one field frame."""

from dataclasses import field

from .base import Band, Fact, record
from .field import Piece, Thing, Zone
from .quantities import Angle, Length
from .scoring import Achievement, Copy, acts_on, has_owner, unwrap
from .typecheck import FieldError, check_measure
from .measures import NEEDS_REFERENCE
from .vocab import Actor, Alliance, Blank, Datum, Measure, Side, Tested, ThingKind


@record
class Dimension(Fact):
    """One stated size, distance, mass or other measure of a field thing, zone or piece, or a number inside a
    definition: of a state ('level: within 2.5 deg of level'), or of what counts as a part ('protrusions up to
    1/4 in. are not part of the frame outline': a Dimension of that part). A Dimension states a fact; a number a
    robot or person must obey is a Limit."""
    of: Thing | Zone | Piece | Achievement = field(doc="What is measured. For a GROUPING: each member has this "
                                                       "size. Enter what the source states; never derive a value "
                                                       "(a radius from a diameter).")
    measure: Measure = field(doc="What is measured about it. Sets the kind of quantity in `value`.")
    value: Band = field(doc="The stated amount and its spread, in the measure's unit.")
    BARE = {"reference": lambda x: isinstance(x, Thing) and x.kind in (ThingKind.ROBOT, ThingKind.PERSON)}
    reference: Datum | Thing | Zone | Piece | Achievement | Copy | Tested | Dimension | Blank = field(
        doc="What the measure is taken from. Needed for heights above, distances and extensions; for "
            "OCCURRENCES, the state they are counted within (`explain Measure`); for GRACE, the one end of the "
            "state it follows, when the state has two and the words name one ('an extension on the end of the "
            "nominal 10 s', not after the count end): that end's Dimension, the state's DURATION or the "
            "OCCURRENCES Dimension whose reference is the state; Blank.NOT_APPLICABLE for sizes such as width or "
            "mass, and for a grace after every end. Whose copy is seen from the owner of `of`'s "
            "copy: Copy(perch edge, OWN) for the same alliance's, Copy(wall, OPPONENT) for 'the opposing wall' "
            "('attached to the opposing wall': HORIZONTAL_DISTANCE 0 from it). For a state between two robots "
            "(its involves names Copy(robot, side)), Tested.OTHER_ROBOT is the robot it acts on ('2 m apart from "
            "each other'); for a robot's or person's state, that robot or person bare is the one in it, and for a "
            "piece state, that robot ('a toss that lands within 1 m of the robot').")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        check_measure(self, self.measure, self.value.quantity_type())
        ref, of = self.reference, self.of
        if isinstance(ref, Dimension):
            ends = ref.of is of if ref.measure is Measure.DURATION else unwrap(ref.reference) is of
            if self.measure is not Measure.GRACE or ref.measure not in (Measure.DURATION, Measure.OCCURRENCES)                     or not ends:
                raise FieldError(f"Dimension {self.id!r}: a Dimension as reference is the end a GRACE follows: the "
                                 f"same state's DURATION, or the OCCURRENCES Dimension whose reference is that state")
        else:
            check_reference(self, self.measure, self.reference)
        if isinstance(ref, Tested) and not (ref is Tested.OTHER_ROBOT and isinstance(of, Achievement)
                                            and acts_on(of, Side.ANY) and self.measure in NEEDS_REFERENCE):
            raise FieldError(f"Dimension {self.id!r}: a Tested reference is OTHER_ROBOT, the robot a state between "
                             f"two robots acts on (of: a robot state whose involves names Copy(robot, side)), for a "
                             f"distance, height or extension")
        if self.measure is Measure.TIME_BETWEEN and isinstance(of, Achievement) and getattr(of.test, "pauses", ()):
            raise FieldError(f"Dimension {self.id!r}: {of.id!r} has Pauses, and each Pause carries how long it may "
                             f"last (Pause.ends_after); no TIME_BETWEEN Dimension of the state")
        movers = (Actor.PIECE, Actor.ROBOT, Actor.PERSON)
        if isinstance(ref, Thing) and has_owner(ref) and not (isinstance(of, Achievement) and of.actor in movers):
            raise FieldError(f"Dimension {self.id!r}, field reference: {ref.id!r} exists once per owner, so say "
                             f"whose: Copy(of=..., side=...); bare only in a Dimension of a robot's, person's or "
                             f"piece's state ('from the robot': the one in it, or that robot)")


def check_reference(row: Fact, measure: Measure, reference: object) -> None:
    """Measures taken from something must name it; plain sizes must not."""
    if measure in NEEDS_REFERENCE and isinstance(reference, Blank):
        raise FieldError(f"{type(row).__name__} {row.id!r}: measure {measure.name} needs a reference")
    if (measure not in NEEDS_REFERENCE | {Measure.ANGLE, Measure.SPACING, Measure.OCCURRENCES, Measure.RESISTANCE}
            and reference is not Blank.NOT_APPLICABLE):
        raise FieldError(f"{type(row).__name__} {row.id!r}: measure {measure.name} is a size; "
                         f"set reference to Blank.NOT_APPLICABLE")


@record
class Location(Fact):
    """Where the center of one copy of a thing or zone sits, in the one field frame used by every season.
    Field frame: origin at the center of the field carpet, on the carpet. x points toward the
    blue alliance's end of the field. y points to the left of x, seen from above. z points up.
    Heading is measured from +x toward +y. Each alliance's copy is its own row; no mirroring is assumed."""
    of: Thing | Zone = field(doc="Which thing or zone.")
    alliance: Alliance | Blank = field(doc="Whose copy this is. Blank.NOT_APPLICABLE for shared things.")
    copy: int = field(doc="Which copy: the official number when the source numbers copies (for example a "
                          "target's ID, even above the copies one alliance has), else 1, 2, 3 in the order the "
                          "source lists them. A row whose x, y, z and heading are Blank.NOT_STATED still records "
                          "which copy carries which official number.")
    x: Length | Blank = field(doc="Where the copy's center is along x from the field center, in metres.")
    y: Length | Blank = field(doc="Where the copy's center is along y from the field center, in metres.")
    z: Length | Blank = field(doc="Height of the copy's center above the carpet, in metres. "
                                  "Blank.NOT_APPLICABLE for zones.")
    heading: Angle | Blank = field(doc="Which way its front faces, in degrees from +x toward +y. "
                                       "Blank.NOT_APPLICABLE when it has no front.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if self.copy < 1:
            raise FieldError(f"Location {self.id!r}: copy must be 1 or more")
