"""Which sources are entered, which are gaps, which are out of scope, and which are not done yet. The manual is
read in its converted form only (manualtext.py: manual/manual.md)."""

from dataclasses import dataclass

from .base import Source
from .field import EventKind, Period, Piece, Thing, Zone
from .needed import NotStated
from .manualtext import page_text, read_manual, rule_numbers_in, rule_texts  # noqa: F401  (the readers' one place)
from .pieces import Route
from .sizes import Dimension, Location
from .rules import Gap
from .ceilings import Penalty
from .scoring import Achievement
from .season import Season
from .vocab_docs import Coverage, SourceKind

NAMING = (Thing, Zone, Piece, Period, EventKind, Achievement, Penalty, Dimension, Location, Route, NotStated)
"""Rows that name, define or size what rules speak of (a Penalty names a kind of penalty; a Route names a way
pieces move, which a rule allows or forbids; a NotStated row shows that a fact is absent). A numbered rule cited only
by these is NAMED_ONLY: its demand, bound or cost is not written yet."""

STATUS = {
    "ENTERED": "In scope, and fact rows cite it.",
    "GAP": "In scope, but a Gap row says the model cannot express all of it.",
    "OUTSIDE": "Marked out of scope; its coverage word says which kind (the writer's reading log says why).",
    "NOT_ENTERED": "In scope, but no fact row cites it yet.",
    "NAMED_ONLY": "A numbered rule cited only by rows that name or size what rules speak of (Thing, Zone, Piece, "
                  "Period, EventKind, Achievement, Penalty, Dimension, Location, Route, NotStated); what it demands, bounds, scores or "
                  "costs is not entered yet.",
    "NO_SOURCE": "The manual has this rule number, but the season has no Source row for it.",
}


@dataclass(frozen=True)
class Status:
    """Where one source stands."""
    key: str
    status: str
    source_id: str
    detail: str
    numbered: bool = True


def source_status(season: Season, src: Source) -> Status:
    """Where one source stands, worked out from the rows that cite it."""
    citing = season.citing(src)
    gaps = [r for r in citing if isinstance(r, Gap)]
    numbered = src.kind is SourceKind.NUMBERED_RULE
    if src.coverage is not Coverage.COVERED:
        return Status(src.key, "OUTSIDE", src.id, src.coverage.name, numbered)
    if gaps:
        return Status(src.key, "GAP", src.id, "; ".join(g.id for g in gaps), numbered)
    if numbered and citing and all(isinstance(r, NAMING) for r in citing):
        return Status(src.key, "NAMED_ONLY", src.id, f"{len(citing)} naming rows", numbered)
    if citing:
        return Status(src.key, "ENTERED", src.id, f"{len(citing)} rows", numbered)
    return Status(src.key, "NOT_ENTERED", src.id, "", numbered)


def report(season: Season, manual_text: str | None = None) -> list[Status]:
    """The status of every source, plus rule numbers in the manual that have no Source row."""
    out = [source_status(season, s) for s in season.of_type(Source)]
    if manual_text is not None:
        have = {s.key for s in season.of_type(Source) if s.kind is SourceKind.NUMBERED_RULE}
        out += [Status(k, "NO_SOURCE", "", "add a Source row") for k in rule_numbers_in(manual_text) if k not in have]
    return out


def unfinished(statuses: list[Status]) -> list[Status]:
    """Numbered-rule and other statuses that still need work."""
    return [s for s in statuses if s.status in ("NOT_ENTERED", "NAMED_ONLY", "NO_SOURCE")]
