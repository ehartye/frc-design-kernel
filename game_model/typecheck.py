"""Check a value against a field's declared type, at the moment a row is written."""

import types
import typing
from datetime import date
from enum import Enum
from functools import cache

from .quantities import Quantity
from .measures import MEASURE_QUANTITY
from .vocab import Edges


class FieldError(TypeError):
    """A field holds a value of the wrong type."""


@cache
def hints(cls: type) -> dict[str, object]:
    """The resolved type of each field of a record class."""
    return typing.get_type_hints(cls)


def flat(t: object) -> list[object]:
    """The plain types a declared type is made of (unions and tuples opened)."""
    origin = typing.get_origin(t)
    if origin in (types.UnionType, typing.Union):
        return [x for a in typing.get_args(t) for x in flat(a)]
    if origin is tuple:
        return flat(typing.get_args(t)[0])
    return [t]


def type_name(t: object) -> str:
    """A short readable name for a declared type."""
    origin = typing.get_origin(t)
    if origin in (types.UnionType, typing.Union):
        return " | ".join(type_name(a) for a in typing.get_args(t))
    if origin is tuple:
        return f"tuple[{type_name(typing.get_args(t)[0])}, ...]"
    return getattr(t, "__name__", repr(t))


def problem(value: object, t: object) -> str | None:
    """Why `value` does not fit type `t`, or None when it fits."""
    origin = typing.get_origin(t)
    if origin in (types.UnionType, typing.Union):
        if fits(value, t):
            return None
        return f"expected {type_name(t)}, got {_got(value)}"
    if origin is tuple:
        if not isinstance(value, tuple):
            return f"expected a tuple of {type_name(typing.get_args(t)[0])}, got {_got(value)}"
        inner = typing.get_args(t)[0]
        for i, item in enumerate(value):
            p = problem(item, inner)
            if p:
                return f"item {i}: {p}"
        return None
    return None if _plain_fits(value, t) else f"expected {type_name(t)}, got {_got(value)}"


def fits(value: object, t: object) -> bool:
    """Whether `value` fits type `t` (what `problem` decides, without writing the reason: a union tries each
    alternative, and most of them do not fit)."""
    origin = typing.get_origin(t)
    if origin in (types.UnionType, typing.Union):
        return any(fits(value, a) for a in typing.get_args(t))
    if origin is tuple:
        inner = typing.get_args(t)[0]
        return isinstance(value, tuple) and all(fits(v, inner) for v in value)
    return _plain_fits(value, t)


def _plain_fits(value: object, t: object) -> bool:
    if t is int:
        return type(value) is int
    if t in (str, bool, date):
        return type(value) is t
    if t is Quantity:
        return isinstance(value, Quantity)
    if isinstance(t, type) and issubclass(t, (Quantity, Enum)):
        return type(value) is t
    if isinstance(t, type):
        return isinstance(value, t)
    raise TypeError(f"the model has a field type it cannot check: {t!r}")


def _got(value: object) -> str:
    if isinstance(value, Quantity):
        return f"{type(value).__name__} {value!r}"
    if hasattr(value, "id") and hasattr(value, "label"):
        return f"{type(value).__name__} {value.id!r}"
    text = repr(value)
    return f"{type(value).__name__} {text[:60]}"


def check_measure(row: object, measure: object, qtype: type | None) -> None:
    """Refuse a value whose kind of quantity does not fit the measure."""
    want = MEASURE_QUANTITY[measure]
    if qtype is not None and qtype is not want:
        raise FieldError(f"{type(row).__name__} {getattr(row, 'id', '')!r}: measure {measure.name} takes "
                         f"{want.__name__}, not {qtype.__name__}")


def check_bounds(row: object, measure: object, least: object, most: object) -> None:
    """At least one bound; each of the measure's kind; least not above most."""
    where = type(row).__name__ + (f" {row.id!r}" if hasattr(row, "id") else "")
    bounds = [b for b in (least, most) if isinstance(b, Quantity)]
    if not bounds:
        raise FieldError(f"{where}: give least, most, or both")
    for b in bounds:
        check_measure(row, measure, type(b))
    if len(bounds) == 2 and least > most:
        raise FieldError(f"{where}: least {least!r} is more than most {most!r}")


def within(value: Quantity, least: object, most: object, edges: object) -> bool:
    """Whether a value is inside least to most; a value at a bound counts only when edges is ALLOWED."""
    inside = ((not isinstance(least, Quantity) or value >= least) and (not isinstance(most, Quantity) or value <= most))
    on_edge = any(isinstance(b, Quantity) and value == b for b in (least, most))
    return inside and not (on_edge and edges is Edges.BREAKS)


FIELD_RULES: list = []
"""Checks that every record runs after its field types pass, each a function(obj) that raises FieldError.
Modules that define a rule for all records add it here (the whose-copy rule, in scoring.py)."""


def check_fields(obj: object) -> None:
    """Raise FieldError naming the first field whose value has the wrong type, then run FIELD_RULES."""
    for name, t in hints(type(obj)).items():
        p = problem(getattr(obj, name), t)
        if p:
            ident = getattr(obj, "id", None)
            where = f"{type(obj).__name__} {ident!r}" if ident else type(obj).__name__
            raise FieldError(f"{where}, field {name}: {p}")
    for rule in FIELD_RULES:
        rule(obj)
