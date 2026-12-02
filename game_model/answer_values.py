"""How the answers document writes a value: amounts exactly, blanks as explicit entries, rows by the manual's name
(term) and part role, never by id or label. Ids, labels and cited sources go under "trace", which is for people
and tracing; the rest is what someone reading only the manual could write, in an order set by content."""

import json
import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import fields
from datetime import date

from .base import Band, Checked, Named, Record
from .field import EventKind, Period, Thing, Zone
from .needed import plays
from .quantities import Quantity
from .scoring import Copy, ThisState
from .serial import encode
from .vocab import Blank, ThingKind, Unbounded, Word
from .vocab_select import EventLevel, PartRole

BLANKS = {
    Blank.NOT_STATED: ("not_stated", "the sources state none"),
    Blank.NOT_ENTERED: ("missing", "not entered in the season"),
}
"""A blank as an entry: NOT_STATED is the sources' silence; NOT_ENTERED is the season's own gap (`check` reports
the needed ones). NOT_APPLICABLE is null: there is nothing to state."""
UNBOUNDED = {"unbounded": True}
UNTERMED: ContextVar[list | None] = ContextVar("untermed", default=None)
"""While answers.untermed() builds a document: the rows it names without the name it needs, a term not entered or a
kind of event with no level word."""
GROUPED: ContextVar[dict[int, dict]] = ContextVar("grouped", default={})
"""While a document is built (`naming`): each unnamed row's group entry, by the row's identity."""


def groups(season) -> dict[int, dict]:
    """For each row whose term is Blank.NOT_STATED and that a GROUPING with a printed term lists: that group's term,
    which member the row is (its place in the group's `members`, from 1), only when the manual orders them
    (`ordered_by`), and how many members there are. The smallest such group names it (fewest members, then its
    term), so a narrow group of copies wins over a wide one."""
    named = sorted((g for g in season.of_type(Thing) if g.kind is ThingKind.GROUPING and isinstance(g.term, str)),
                   key=lambda g: (len(g.members), g.term))
    out: dict[int, dict] = {}
    for g in named:
        for n, m in enumerate(g.members, 1):
            if getattr(m, "term", None) is Blank.NOT_STATED and id(m) not in out:
                out[id(m)] = ({"term": g.term, "member": n, "of": len(g.members)} if g.ordered_by
                              else {"term": g.term, "of": len(g.members)})
    return out


@contextmanager
def naming(season):
    """While building a season's answers, an unnamed member of a named group is named through it (`named`)."""
    token = GROUPED.set(groups(season))
    try:
        yield
    finally:
        GROUPED.reset(token)


def named(row: object) -> dict:
    """A row's name: {"term"}, and for an unnamed member of a named group also "group" (`groups`)."""
    group = GROUPED.get().get(id(row))
    return {"term": term(row), "group": group} if group else {"term": term(row)}


def blank(b: Blank, reason: str = "") -> dict | None:
    """{"not_stated": reason}, {"missing": reason}, or None for Blank.NOT_APPLICABLE."""
    if b is Blank.NOT_APPLICABLE:
        return None
    key, default = BLANKS[b]
    return {key: reason or default}


def value(v: object) -> object:
    """A field value as the answers write it: an amount, a blank entry, a word's name, a date, a row's name, or a
    plain value; a tuple as a list sorted by content."""
    if isinstance(v, Quantity):
        return encode(v)
    if isinstance(v, Blank):
        return blank(v)
    if isinstance(v, Unbounded):
        return UNBOUNDED
    if isinstance(v, Word):
        return v.name
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Band):
        return band(v)
    if isinstance(v, (Record, Copy, ThisState)):
        return ref(v)
    if isinstance(v, Checked):
        return plain(v)
    if isinstance(v, tuple):
        return ordered(value(x) for x in v)
    return v


def band(b: Band) -> dict:
    return {"nominal": value(b.nominal), "least": value(b.least), "most": value(b.most), "exactness": b.exactness.name}


def term(row: object) -> object:
    """The manual's name for a row: its term, or the blank entry that says it has none."""
    t = getattr(row, "term", Blank.NOT_ENTERED)
    seen = UNTERMED.get()
    if t is Blank.NOT_ENTERED and seen is not None:
        seen.append(row)
    return t if isinstance(t, str) else blank(t, "the manual prints no name for it" if t is Blank.NOT_STATED
                                              else "no term entered")


def roles(row: Thing) -> list[str]:
    """The part roles a Thing plays (ROBOT for the robot and a whole less some parts of it)."""
    return [r.name for r in PartRole if plays(row, r)]


def placed_by_whole(row: object) -> bool:
    """A Thing or Zone a reference names by the wholes it is part of: a FEATURE, or a row the manual does not name
    (term Blank.NOT_STATED) that no named group lists, so its name alone would read as a bare 'no name'."""
    if isinstance(row, Thing) and row.kind is ThingKind.FEATURE:
        return True
    return isinstance(row, (Thing, Zone)) and row.term is Blank.NOT_STATED and id(row) not in GROUPED.get()


def ref(row: object) -> object:
    """A row as other answers name it: a Thing by term and roles (a FEATURE, and an unnamed row no named group
    lists, also by what it is part of and how many there are; a whole less some parts by what it leaves out), a
    period by kind and times, a Copy with its side, a kind of event by its level, anything else (a penalty too) by
    term."""
    if isinstance(row, Copy):
        return {**ref(row.of), "side": row.side.name}
    if isinstance(row, ThisState):
        return {"this_state": row.side.name}
    if isinstance(row, Period):
        return period(row)
    if isinstance(row, Thing):
        out = {**named(row), "roles": roles(row)}
        if placed_by_whole(row):
            out["part_of"] = ordered(ref(w) for w in row.part_of)
            out["copies"] = value(row.copies)
        if row.leaves_out:
            out["leaves_out"] = ordered(ref(x) for x in row.leaves_out)
        return out
    if isinstance(row, EventKind):
        return level(row)
    if isinstance(row, Zone) and placed_by_whole(row):
        return {**named(row), "part_of": ordered(ref(w) for w in row.part_of), "copies": value(row.copies)}
    if isinstance(row, Named):  # a zone, piece, achievement, award or penalty
        return named(row)
    if isinstance(row, Record):  # a row the manual never names (a Dimension a grace follows): by its type
        return {"type": type(row).__name__}
    return value(row)


def level(row: EventKind) -> dict:
    """A kind of event by its level word (`explain EventLevel`); one with none is noted for `check`."""
    if isinstance(row.level, EventLevel):
        return {"level": row.level.name}
    seen = UNTERMED.get()
    if seen is not None:
        seen.append(row)
    return {"level": blank(row.level, "the sources sort this kind by something other than level")}


def period(p: Period) -> dict:
    """A period by what the manual states of it: phase or window, start and end."""
    return {"kind": p.kind.name, "start": encode(p.start), "end": encode(p.end)}


def times(when: tuple) -> list:
    """Periods and stages, periods first in time order."""
    stages = sorted(x.name for x in when if not isinstance(x, Period))
    periods = sorted((x for x in when if isinstance(x, Period)), key=lambda p: (p.start, p.end))
    return [period(p) for p in periods] + stages


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def plain(v: Checked) -> dict:
    """A value inside a row (a condition, a threshold), as {its kind: its fields}, rows named, not by id."""
    return {_snake(type(v).__name__): {f.name: value(getattr(v, f.name)) for f in fields(v)}}


def untraced(x: object) -> object:
    """An answer with every trace left out, at any depth."""
    if isinstance(x, dict):
        return {k: untraced(v) for k, v in x.items() if k != "trace"}
    if isinstance(x, list):
        return [untraced(v) for v in x]
    return x


def canon(x: object) -> str:
    """The content of an answer as one string, its traces left out: what lists are ordered by."""
    return json.dumps(untraced(x), sort_keys=True, ensure_ascii=False)


def ordered(items) -> list:
    """A list in the order of its content, so the author's order of rows never shows."""
    return sorted(items, key=canon)


def trace(*rows: object) -> dict:
    """For people and tracing only (drop it to compare): the rows an answer came from, their labels, and the keys
    of the sources they cite."""
    rows = [r for r in rows if isinstance(r, Record)]
    keys = sorted({s.key for r in rows for s in getattr(r, "sources", ())})
    return {"rows": [r.id for r in rows], "labels": [r.label for r in rows], "sources": keys}
