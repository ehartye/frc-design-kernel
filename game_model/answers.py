"""The answers document: every rules fact a design tool reads, for one season, as one versioned JSON document, so a
caller never reads rows. `python -m game_model answers FILE --json`; `answers(season)` from Python. The form is in
DESIGN.md ("The answers document"); answer_values.py says how a value is written, answer_families.py reads the
envelope, scoring, pieces and field."""

from fractions import Fraction

from .answer_families import MISSING, field, limits, scoring, supply
from .answer_values import UNTERMED, blank, naming, ordered, period, trace, value
from .base import Document
from .catalog import MODEL_VERSION
from .quantities import QUANTITY_TYPES
from .field import Game, Period
from .needed import reading
from .rules import Dispute, Gap
from .score import unscorable
from .season import Season
from .vocab import Blank, PeriodKind
from .vocab_docs import DocKind, Treatment

ANSWERS_VERSION = 3
"""The answers document's own version: it changes when the document's form changes, apart from MODEL_VERSION."""
FAMILIES = ("season", "clock", "limits", "scoring", "supply", "field")
QUANTITIES = {t.__name__: t for t in QUANTITY_TYPES}


UNDATED = {
    "issued": "the document prints no issue date; its sha256 identifies the edition",
    "evidence_cutoff": "the documents the rows were read from print no issue date; each document's sha256 identifies "
                       "the edition read",
}
"""Why an issue date or the evidence cutoff is Blank.NOT_STATED: by their meanings, the one reason either can be."""


def _dated(v: object, why: str) -> object:
    return blank(v, UNDATED[why]) if v is Blank.NOT_STATED else value(v)


def season_family(s: Season) -> dict:
    """The game's name as the manual prints it, the documents the season was read from (kind, edition, issue date,
    location, digest) and its evidence cutoff; a date not stated says why (UNDATED)."""
    docs = ordered({"kind": d.kind.name, "edition": d.version.strip() or {"missing": "no edition entered"},
                    "issued": _dated(d.issued, "issued"), "location": value(d.location), "sha256": value(d.sha256),
                    "trace": trace(d)} for d in s.of_type(Document))
    games = s.of_type(Game)
    cutoff = _dated(games[0].evidence_cutoff, "evidence_cutoff") if games else {"missing": MISSING}
    name = value(games[0].name) if games else {"missing": MISSING}
    return {"game_name": name, "documents": docs, "evidence_cutoff": cutoff}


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
    """The answers document for a season (a season file, a snapshot, or an installed season): its format, its own
    version, the model version, the season's identity and one section per family."""
    with reading(season), naming(season):
        doc = {"format": "game_model answers", "answers_version": ANSWERS_VERSION, "model_version": MODEL_VERSION,
               "identity": identity(season), "season": season_family(season), "clock": clock(season),
               "limits": limits(season), "scoring": scoring(season), "supply": supply(season),
               "field": field(season)}
    mark_unsettled(season, doc)
    return doc


def identity(s: Season) -> dict:
    """Which season this is, from its own content: the game's year and each manual's sha256 (sorted), so two
    documents written from files are told apart; `season` is the installed season's name, or null for a file."""
    games = s.of_type(Game)
    return {"season": s.name, "year": value(games[0].year) if games else {"missing": MISSING},
            "manuals": ordered(value(d.sha256) for d in s.of_type(Document) if d.kind is DocKind.MANUAL)}


def untermed(season: Season) -> list:
    """The rows the answers document names whose term is not entered, each once, in the order first named: what
    `check` asks a term for (a printed term, or Blank.NOT_STATED), so that a clean season answers nothing missing."""
    token = UNTERMED.set([])
    try:
        answers(season)
        return list({id(r): r for r in UNTERMED.get()}.values())
    finally:
        UNTERMED.reset(token)


def mark_unsettled(season: Season, doc: object) -> None:
    """Add "unsettled" (GAP, DISPUTE) to each answer whose own rows a Gap touches or an unresolved Dispute is about,
    or rest on such a row as `score` follows them (`unscorable`: a threshold that counts or waits on it, a state an
    observed achievement names), so no caller takes it as settled; the gap's or dispute's id and words go in its
    trace, with the row it rests on."""
    why: dict[str, list[tuple[str, str]]] = {}
    for g in season.of_type(Gap):
        for r in g.touches:
            why.setdefault(r.id, []).append(("GAP", f"{g.id}: {g.missing}"))
    for d in season.of_type(Dispute):
        if d.treatment is Treatment.UNRESOLVED:
            why.setdefault(d.about.id, []).append(("DISPUTE", f"{d.id}: {d.field_name}, {d.overruled_says}"))
    for rid, words in [(r, tuple(w)) for r, w in why.items()]:  # the own rows only, not what this adds
        for built in sorted(unscorable(season, {rid}) - {rid}):
            why.setdefault(built, []).extend((k, f"{w} (rests on {rid})") for k, w in words)
    stack = [doc]
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack.extend(x)
        elif isinstance(x, dict):
            stack.extend(x.values())
            found = [w for r in (x.get("trace") or {}).get("rows", ()) for w in why.get(r, ())]
            if found:
                x["unsettled"] = sorted({k for k, _ in found})
                x["trace"]["unsettled"] = sorted({w for _, w in found})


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

