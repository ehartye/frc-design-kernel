"""Typed records for the rules of one robotics-competition game season.

Season files start with `from game_model import *`. Run `python -m game_model guide` to learn the model.
"""

import sys
from dataclasses import replace
from datetime import date
from fractions import Fraction

from .base import Band, Document, Fact, Record, Source
from .custody import InPersonCustody
from .catalog import MODEL_VERSION, ROW_TYPES, VALUE_TYPES, WORD_TYPES
from .field import EventKind, Game, Period, Piece, Thing, Zone
from .pieces import Route, Supply
from .quantities import (QUANTITY_TYPES, Angle, Capacitance, Charge, Count, Current, DataRate, Density, Duration, Energy,
                         Flow, Frequency, IdNumber, Instant, Length, Mass, Money, OtherCredit, Points, Power, Pressure, Quantity,
                         RankingPoints, Resistance, Version, Voltage, WireGauge)
from .snapshots import read_snapshot
from .rules import (AddsUp, AllOf, Bound, Cancel, Causes, CostOnRules, Deem, Dispute, Every, Exclusive, Excuse, Gap, InState,
                    InZone, Limit, Measured, Requirement, Sanction, Tier, Touches, Waive, rule_rows)
from .ceilings import Cap, Penalty
from .needed import NotStated
from .scoring import (Achievement, AnyOf, Award, CheckedAt, Copy, CountAtLeast, CountedUntil, CreditLead, Observed, OtherThreshold,
                      Pause, PiecePassage, PointsAtLeast, ThisState, WeightedCount)
from . import statecheck  # noqa: F401  (adds the checks on a state's own definition)
from .season import Season, load_season_file
from .sizes import Dimension, Location
from .stores import Store, Use
from .vocab import *  # noqa: F403  (every word list)
from .vocab_docs import *  # noqa: F403
from .vocab_select import *  # noqa: F403


def load(path: str) -> Season:
    """Open a season file (.py) or a snapshot (.json). An installed season: installed.load_installed(NAME)."""
    if str(path).endswith(".json"):
        return read_snapshot(path)
    return load_season_file(path)


__all__ = sorted(n for n, v in dict(globals()).items() if not n.startswith("_") and not isinstance(v, type(sys))
                 and n not in ("sys", "read_snapshot"))
"""What `from game_model import *` gives a season file: every type, word list and quantity, plus
date and Fraction for writing dates and exact numbers, and replace for a row or value with one field changed (a
Dispute's other reading). Submodules are not exported."""
