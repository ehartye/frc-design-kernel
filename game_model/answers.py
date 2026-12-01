"""The answers document: every rules fact a design tool reads, for one season, as one versioned JSON document, so a
caller never reads rows. `python -m game_model answers FILE --json`; `answers(season)` from Python. The form is in
DESIGN.md ("The answers document"); answer_values.py says how a value is written, answer_families.py reads the
envelope, scoring, pieces and field."""

from fractions import Fraction

from .answer_families import MISSING, field, limits, scoring, supply
from .answer_values import ordered, period, trace, value
from .base import Document
from .catalog import MODEL_VERSION
from .quantities import QUANTITY_TYPES
from .field import Game, Period
from .season import Season
from .vocab import PeriodKind

ANSWERS_VERSION = 1
"""The answers document's own version: it changes when the document's form changes, apart from MODEL_VERSION."""
FAMILIES = ("season", "clock", "limits", "scoring", "supply", "field")
QUANTITIES = {t.__name__: t for t in QUANTITY_TYPES}


def season_family(s: Season) -> dict:
    """The documents the season was read from (kind, edition, issue date, location, digest) and its evidence
    cutoff."""
    docs = ordered({"kind": d.kind.name, "edition": d.version.strip() or {"missing": "no edition entered"},
                    "issued": value(d.issued), "location": value(d.location), "sha256": value(d.sha256),
                    "trace": trace(d)} for d in s.of_type(Document))
    games = s.of_type(Game)
    cutoff = value(games[0].evidence_cutoff) if games else {"missing": MISSING}
    return {"documents": docs, "evidence_cutoff": cutoff}


def clock(s: Season) -> dict:
    """Alliances, robots and teams per alliance, the match end; the phases in time order with who controls the
    robots; the windows with the phases they lie in."""
    games = s.of_type(Game)
    head = {k: value(getattr(games[0], k)) if games else {"missing": MISSING}
            for k in ("alliances", "robots_per_alliance", "teams_per_alliance", "match_end")}
    periods = sorted(s.of_type(Period), key=lambda p: (p.start, p.end, p.kind.name))
    phases = [p for p in periods if p.kind is PeriodKind.PHASE]
    windows = [{**period(w), "in_phases": [period(p) for p in phases if p.start < w.end and w.start < p.end],
                "trace": trace(w)} for w in periods if w.kind is PeriodKind.WINDOW]
    return {**head, "phases": [{**period(p), "control": value(p.control), "trace": trace(p)} for p in phases],
            "windows": windows}


def answers(season: Season) -> dict:
    """The answers document for a season (a season file, a snapshot or a release): its format, its own version, the
    model version, the season's identity and one section per family."""
    release = season.release.name if season.release else None
    return {"format": "game_model answers", "answers_version": ANSWERS_VERSION, "model_version": MODEL_VERSION,
            "identity": {"release": release}, "season": season_family(season), "clock": clock(season),
            "limits": limits(season), "scoring": scoring(season), "supply": supply(season), "field": field(season)}


def answers_text(doc: dict) -> str:
    """The document for people: one line per answer, its path and value; traces left out."""
    out: list[str] = []

    def walk(path: str, v: object) -> None:
        if isinstance(v, dict) and not _leaf(v):
            for k, x in v.items():
                if k != "trace":
                    walk(f"{path}.{k}" if path else k, x)
        elif isinstance(v, list) and v and not all(isinstance(x, str) for x in v):
            for i, x in enumerate(v, 1):
                walk(f"{path}[{i}]", x)
        else:
            out.append(f"{path}: {_shown(v)}")
    walk("", doc)
    return "\n".join(out)


def _leaf(v: dict) -> bool:
    return "q" in v or set(v) <= {"not_stated", "missing", "unbounded"}


def _shown(v: object) -> str:
    if isinstance(v, dict) and "q" in v:  # in the unit the manual used, as the model prints an amount
        return repr(QUANTITIES[v["q"]].from_si(Fraction(v["num"], v["den"]), v["shown"]))
    if isinstance(v, dict):
        return "; ".join(f"{k} ({x})" if x is not True else k for k, x in v.items())
    if isinstance(v, list):
        return ", ".join(v) or "(none)"
    return "(none)" if v is None else str(v)

