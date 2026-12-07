from dataclasses import field

from .base import Checked, record
from .field import Thing
from .typecheck import FieldError
from .vocab import Handling, ThingKind


@record
class InPersonCustody(Checked):
    """Test whether a piece is in the named kind of custody with a person of the specified role."""
    role: Thing = field(doc="The native person role. For an alliance view, use its own participants.")
    mode: Handling = field(doc="The handling observation the piece state needs.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if self.role.kind is not ThingKind.PERSON:
            raise FieldError("InPersonCustody.role: requires a person role")
