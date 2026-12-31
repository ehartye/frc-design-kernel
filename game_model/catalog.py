"""The list of every type in the model, and the model's version."""

from .base import Band, Document, Source
from .custody import InPersonCustody
from .field import EventKind, Game, Period, Piece, Thing, Zone
from .geometry_types import GEOMETRY_TYPES
from .pieces import Route, Supply
from .rules import (AddsUp, AllOf, Bound, Cancel, Causes, CostOnRules, Deem, Dispute, Every, Excuse, Exclusive, Gap, InZone, Limit,
                    Measured,
                    Requirement, Sanction, Tier, Touches, Waive)
from .ceilings import Cap, Penalty
from .needed import NotStated
from .referee_types import REFEREE_TYPES
from .scoring import (Achievement, AnyOf, Award, CheckedAt, Copy, CountAtLeast, CountedUntil, CreditLead, InState, Observed,
                      OtherThreshold, Pause, PiecePassage, PointsAtLeast, ThisState, WeightedCount)
from .season import set_type_order
from .sizes import Dimension, Location
from .stores import Store, Use
from .vocab import Word

MODEL_VERSION = 34
"""Bumped when a season row type, value type or field is added or removed. A meaning never changes; it is removed only together with the type,
field or word it describes, in the same pull request (meanings.json, `meanings`). Versions 2 to 25 each reshaped
the one before while no season had been released on it. Version 26 added part roles, terms, NotStated, the
needed facts, the crediting event, the per-copy ceiling, the document's location and digest, and the
manual's order of a group's members. Version 27 added the season's field geometry (GEOMETRY_TYPES, read from the
season's field folder beside its rows). Version 28 added ordered piece passages and competing awards.
Version 29 added source-defined robot rest windows. Version 30 added alliance states decided by credited events.
Version 31 added native person custody. Version 32 added observed deliveries.
Version 33 added upright robot and part height observations.
Version 34 added weighted and repeating count thresholds and point-deducting penalties.
A season's snapshot is read only in the model format it was written in
(snapshots.check_data_format), and regenerated after a change."""

ROW_TYPES: tuple[type, ...] = (
    Document, Source, Game, Period, EventKind, Thing, Zone, Piece, Supply, Route, Dimension, Location,
    Achievement, Award, Cap, Store, Penalty, AddsUp, Limit, Requirement, Exclusive, CostOnRules, Gap, Dispute,
    NotStated,
)
"""Every kind of season row, in the order a season usually writes them."""
set_type_order(ROW_TYPES)

VALUE_TYPES: tuple[type, ...] = (
    Band, Copy, PiecePassage, CreditLead, Observed, Pause, WeightedCount, CountAtLeast, PointsAtLeast, OtherThreshold, CountedUntil, CheckedAt,
    Use, InZone, Touches, InPersonCustody, ThisState, Measured, InState, AnyOf, Causes, Bound, Excuse, AllOf, Tier, Sanction, Every, Deem, Cancel, Waive,
)
"""Values that live inside rows and have no id of their own."""

WORD_TYPES: tuple[type, ...] = tuple(sorted(Word.__subclasses__(), key=lambda c: c.__name__))
"""Every closed word list (enum)."""

GEOMETRY = GEOMETRY_TYPES
"""The types of a season's field geometry (geometry_types.py): not rows, but the season's field files read."""

REFEREE = REFEREE_TYPES
"""The referee's input (a snapshot of what a match engine reports) and outputs (referee_types.py): not rows."""
