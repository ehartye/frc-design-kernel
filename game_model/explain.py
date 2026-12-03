"""Print what every type, field and word means, with units, straight from the code."""

import inspect as _inspect
import types
import typing
from dataclasses import MISSING, fields, is_dataclass

from .catalog import GEOMETRY, REFEREE, ROW_TYPES, VALUE_TYPES, WORD_TYPES
from .base import Record
from .comply import Claim
from .matchlog import AllianceLog, Happened, MatchLog, PenaltyGiven
from .needed import ANSWERS_TERM, FIELD_NEEDS, NEEDS, PIECE_NEEDS, ROW_NEEDS, Need
from .timeline import Step, Timeline
from .quantities import QUANTITY_TYPES, Quantity, show_number
from .typecheck import hints, type_name
from .measures import MEASURE_QUANTITY
from .vocab import Blank, Word

INPUT_TYPES: tuple[type, ...] = (MatchLog, AllianceLog, Happened, PenaltyGiven, Claim, Timeline, Step)
"""What calculators read (logs, claims). These are not season rows."""

MODEL_TYPES: tuple[type, ...] = (Need,)
"""Types of the model's own lists (what the answers need from every season), not of seasons or inputs."""

ALL_TYPES: dict[str, type] = {t.__name__: t for t in (*ROW_TYPES, *VALUE_TYPES, *WORD_TYPES, *QUANTITY_TYPES,
                                                      *INPUT_TYPES, *MODEL_TYPES, *GEOMETRY, *REFEREE)}


def meaning(cls: type) -> str:
    """The type's meaning: its docstring, or a quantity's stated meaning."""
    if isinstance(cls, type) and issubclass(cls, Quantity):
        return cls.meaning
    return _inspect.cleandoc(cls.__doc__ or "")


def first_line(cls: type) -> str:
    """The first sentence of a type's meaning."""
    text = " ".join(meaning(cls).split())
    end = text.find(". ")
    return text if end < 0 else text[: end + 1]


def unit_of(t: object) -> str:
    """The unit a field's value is in, read from its declared type."""
    parts = []
    for part in _flat(t):
        if part is Quantity:
            parts.append("the unit of the row's measure (see `explain Measure`)")
        elif isinstance(part, type) and issubclass(part, Quantity):
            parts.append(f"{part.__name__}: {part.base}")
    return "; ".join(parts) if parts else "no unit"


def _flat(t: object) -> list[object]:
    origin = typing.get_origin(t)
    if origin in (types.UnionType, typing.Union):
        return [x for a in typing.get_args(t) for x in _flat(a)]
    if origin is tuple:
        return _flat(typing.get_args(t)[0])
    return [t]


def field_docs(cls: type) -> list[tuple[str, str, str, str]]:
    """(name, type, unit, meaning) for each field of a record or value type."""
    out = []
    for f in fields(cls):
        t = hints(cls)[f.name]
        out.append((f.name, type_name(t), unit_of(t), " ".join((f.doc or "").split())))
    return out


def explain_type(name: str) -> str:
    """Everything a reader needs to use one type, a field (Type.field) or a word list."""
    if "." in name:
        return explain_field(*name.split(".", 1))
    cls = ALL_TYPES.get(name)
    if cls is None:
        near = [n for n in ALL_TYPES if name.lower() in n.lower()]
        return f"No type {name!r}." + (f" Did you mean: {', '.join(near)}?" if near else " Try `types`.")
    lines = [f"{name}: {meaning(cls)}"]
    if issubclass(cls, Word):
        lines.append("Allowed values:")
        for m in cls:
            extra = ""
            if cls.__name__ == "Measure":
                extra = f"  [takes {MEASURE_QUANTITY[m].__name__}, {MEASURE_QUANTITY[m].base}]"
            lines.append(f"  {name}.{m.name:<24} {m.value}{extra}")
        return "\n".join(lines)
    if issubclass(cls, Quantity):
        lines.append(f"Base unit: {cls.base}. Units you may write: "
                     + ", ".join(f"{u} (= {show_number(v)} {cls.base})" for u, v in cls.units.items()))
        example = "4, 2" if name == "Version" else f"5, {next(iter(cls.units))!r}"
        lines.append(f"Write: {name}({example}). Read: .si (exact, in {cls.base}), .value_in(unit), float(x).")
        return "\n".join(lines)
    kind = ("Row type (has id and label)" if issubclass(cls, Record) else
            "Input type (not a season row)" if cls in INPUT_TYPES else
            "The model's own list (not a season row)" if cls in MODEL_TYPES else
            "Field geometry type (a season's field files, read; not a row)" if cls in GEOMETRY else
            "Referee type (a snapshot's JSON form, or a referee output; not a row)" if cls in REFEREE else
            "Value type (lives inside a row)")
    lines.append(f"{kind}. Fields:")
    for fname, tname, unit, doc in field_docs(cls):
        lines.append(f"  {fname}: {tname}\n      unit: {unit}\n      {doc}")
    lines.append(f"Write: {name}({', '.join(f'{f.name}=...' for f in fields(cls))})")
    if cls is Need:
        lines += needed_list()
    return "\n".join(lines)


def needed_list() -> list[str]:
    """The needed selectors and fields, one line each, as `explain Need` prints them."""
    out = ["What the answers need from every season (`check` reports what is missing; a NotStated row says that a "
           "selector is not stated):"]
    for n in NEEDS:
        sel = n.role.name if isinstance(n.measure, Blank) else f"{n.measure.name} of {n.role.name} at {n.stage.name}"
        ref = "" if isinstance(n.reference, Blank) else f", from {n.reference.name}"
        out.append(f"  {n.what}: {sel}{ref}" + (" (or a part of it)" if n.parts else ""))
    out += [f"  {t.__name__}.{f}: entered for {words}" for t, f, _, words in FIELD_NEEDS]
    out += [f"  {what}" for what, _ in ROW_NEEDS]
    out += [f"  {what}: a {m.name} Dimension of each kind of piece (or a group it is in), or a NotStated row naming "
            f"the piece and {m.name}" for m, what in PIECE_NEEDS]
    out.append(f"  term: {ANSWERS_TERM}")
    return out


def explain_field(type_name_: str, field_name: str) -> str:
    """One field: its type, unit, meaning, and the meaning of each word or type it accepts."""
    cls = ALL_TYPES.get(type_name_)
    if isinstance(cls, type) and issubclass(cls, Word):
        if field_name in cls.__members__:
            return f"{type_name_}.{field_name}: {cls[field_name].value}\n(`explain {type_name_}` lists every word)"
        return f"{type_name_} has no word {field_name!r}. Words: {', '.join(cls.__members__)}"
    if cls is None or not is_dataclass(cls):
        return f"No row or value type {type_name_!r}."
    found = [d for d in field_docs(cls) if d[0] == field_name]
    if not found:
        return f"{type_name_} has no field {field_name!r}. Fields: {', '.join(f.name for f in fields(cls))}"
    fname, tname, unit, doc = found[0]
    lines = [f"{type_name_}.{fname}: {tname}", f"  unit: {unit}", f"  {doc}", "Accepts:"]
    for part in _flat(hints(cls)[field_name]):
        if isinstance(part, type) and part.__name__ in ALL_TYPES:
            lines.append(f"  {part.__name__}: {first_line(part)}")
            if issubclass(part, Word):
                lines.extend(f"      {part.__name__}.{m.name}: {m.value}" for m in part)
        else:
            lines.append(f"  {getattr(part, '__name__', part)}")
    return "\n".join(lines)


def all_meanings() -> dict[str, str]:
    """Every meaning in the model, keyed 'Type', 'Type.field' or 'Word.MEMBER'. A field's entry includes its
    type and unit, so changing a field's type counts as changing its meaning."""
    out = {}
    for name, cls in sorted(ALL_TYPES.items()):
        out[name] = " ".join(meaning(cls).split())
        if issubclass(cls, Word):
            out.update({f"{name}.{m.name}": m.value for m in cls})
        elif issubclass(cls, Quantity):
            out.update({f"{name}.{u}": show_number(v) for u, v in cls.units.items()})
        else:
            out.update({f"{name}.{f}": f"{t} [{unit}] {doc}" for f, t, unit, doc in field_docs(cls)})
    return out


def changed_meanings(old: dict[str, str]) -> list[str]:
    """Entries of the frozen meanings whose type, field or word still exists but whose text is now different. Must
    be empty: a meaning never changes."""
    now = all_meanings()
    return [k for k, v in old.items() if k in now and now[k] != v]


def meaning_problems(old: dict[str, str]) -> list[str]:
    """Everything the meanings rule forbids, against the frozen meanings: a kept meaning whose text changed
    ("changed"), an entry whose type, field or word the model no longer has ("stale": a meaning is removed only
    together with what it describes, in the same pull request), and a name in the model with no entry
    ("missing")."""
    now = all_meanings()
    return ([f"changed: {k}" for k in changed_meanings(old)] + [f"stale: {k}" for k in old if k not in now]
            + [f"missing: {k}" for k in now if k not in old])


def signatures() -> str:
    """Every row, value and input type as one line of its fields (a default after '='), then every word list
    with its words: the whole format at a glance; `explain NAME` gives each meaning."""
    lines = []
    for t in (*ROW_TYPES, *VALUE_TYPES, *INPUT_TYPES, *MODEL_TYPES, *GEOMETRY, *REFEREE):
        parts = [f.name + ("" if f.default is MISSING else f"={_short(f.default)}") for f in fields(t)]
        lines.append(f"{t.__name__}({', '.join(parts)})")
    lines += [f"{w.__name__}: {' '.join(m.name for m in w)}" for w in WORD_TYPES]
    return "\n".join(lines)


def _short(value: object) -> str:
    return f"{type(value).__name__}.{value.name}" if isinstance(value, Word) else repr(value)


def type_index() -> str:
    """Every type with its first sentence, grouped."""
    groups = (("Row types (a season is a list of these)", ROW_TYPES),
              ("Value types (live inside rows)", VALUE_TYPES),
              ("Quantities (exact amounts with units)", QUANTITY_TYPES),
              ("Inputs (not season rows)", INPUT_TYPES),
              ("The model's own lists (`explain Need`)", MODEL_TYPES),
              ("Field geometry (a season's field files, read: `geometry`)", GEOMETRY),
              ("Referee (what a match engine reports, and what the referee decides: `referee`)", REFEREE),
              ("Word lists (closed choices)", WORD_TYPES))
    lines = []
    for title, members in groups:
        lines.append(f"{title}:")
        lines.extend(f"  {t.__name__:<14} {first_line(t)}" for t in members)
    return "\n".join(lines)
