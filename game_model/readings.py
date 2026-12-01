"""Disputes the sources leave unresolved: the season as each reading would have it, so that a calculation is
worked under every reading and every result is reported, marked as disputed. The model settles nothing itself."""

from collections.abc import Callable
from itertools import product

from .rules import Dispute
from .scoring import Achievement, Observed
from .season import Season
from .serial import encode, season_from_json, season_to_json
from .vocab import Blank
from .vocab_docs import Treatment

MOST_COMBINED = 4
"""Up to this many open disputes, every combination of readings is worked; beyond it, each one alone."""


def open_disputes(season: Season) -> list[Dispute]:
    """Unresolved disputes whose overruled reading is typed (Dispute.overruled_value)."""
    return [d for d in season.of_type(Dispute)
            if d.treatment is Treatment.UNRESOLVED and d.overruled_value is not Blank.NOT_STATED]


def readings(season: Season) -> list[tuple[str, Season]]:
    """(name, season) for each reading: the rows as written (each dispute's followed source), then with the
    overruled sources' values. Empty when no dispute is open."""
    disputes = open_disputes(season)
    if not disputes:
        return []
    if len(disputes) <= MOST_COMBINED:
        choices = list(product((False, True), repeat=len(disputes)))
    else:
        choices = [tuple(i == j for j in range(len(disputes))) for i in range(-1, len(disputes))]
    base = season_to_json(season)
    out = []
    for choice in choices:
        rows = [dict(r) for r in base]
        for d, flip in zip(disputes, choice):
            if flip:
                for r in rows:
                    if r["id"] == d.about.id:
                        r[d.field_name] = encode(d.overruled_value)
        variant = season_from_json(rows)
        variant.release, variant.settled = season.release, frozenset(d.id for d in disputes)
        name = "; ".join(f"{d.id} as {(d.overruled if flip else d.followed).key} says" for d, flip in zip(disputes, choice))
        out.append((name, variant))
    return out


def each_reading(season: Season, work: Callable[[Season], str]) -> str:
    """`work`'s text for the season; when disputes are open, its text under every reading, marked DISPUTED (one
    text when every reading gives the same)."""
    variants = readings(season)
    if not variants:
        return work(season)
    disputes = open_disputes(season)
    head = ["DISPUTED (UNRESOLVED, so every reading is worked): " + "; ".join(
        f"{d.id}: {d.about.id}.{d.field_name}, {d.followed.key} or {d.overruled.key}" for d in disputes)]
    logged = [d.about.id for d in disputes if isinstance(d.about, Achievement) and isinstance(d.about.test, Observed)]
    if logged:
        head.append(f"  {', '.join(logged)} is read from the log as listed: list it as the officials decide it "
                    f"under each reading")
    texts = [(name, work(s)) for name, s in variants]
    if len({t for _, t in texts}) == 1:
        return texts[0][1] + "\n(" + ", ".join(d.id for d in disputes) + ": open, but every reading gives this result)"
    return "\n".join(head + [f"--- reading {i} of {len(texts)}: {name} ---\n{text}"
                             for i, (name, text) in enumerate(texts, 1)])
