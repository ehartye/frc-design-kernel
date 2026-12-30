"""What the referee holds of a match: the bodies its snapshots report (`explain Snapshot`), read and checked, each
later snapshot applied over what is held (a sparse snapshot gives only the bodies whose values changed)."""

from dataclasses import dataclass, field, fields
from math import isfinite

from .quantities import Count
from .referee_types import (CrossingDirection, DeliveryCrossing, FieldEvent, PartPlace, PassageEntry, PersonFacts, PersonHandling,
                            PieceDelivery,
                            PieceFacts, RobotFacts, Snapshot, StateFact, Touch)
from .scoring import CreditLead
from .vocab import Alliance, Belonging, Blank, Handling, ThingKind
from .vocab_select import PartRole

NA = Blank.NOT_APPLICABLE
SETTINGS = " settings"
"""In World.changed: some field thing's setting was given (a body id has no spaces, so no body is named this)."""
KEY_ALLIANCE = {"blue": Alliance.BLUE, "red": Alliance.RED, "none": NA}


class RefereeInputError(ValueError):
    """A snapshot that does not fit the format or the season; the message names the place."""


def key_text(of: str, alliance: object, copy: int) -> str:
    """A field thing's key in the geometry's words: 'thing.bin blue 1'."""
    return f"{of} {alliance.name.lower() if isinstance(alliance, Alliance) else 'none'} {copy}"


def parse_key(text: object, where: str, rows: dict) -> tuple:
    """(row id, Alliance or NOT_APPLICABLE, copy) of a key '<row id> <blue|red|none> <copy>' naming a Thing or Zone."""
    parts = text.split(" ") if isinstance(text, str) else []
    if len(parts) != 3 or parts[1] not in KEY_ALLIANCE or not parts[2].isdigit() or int(parts[2]) < 1:
        raise RefereeInputError(f"{where}: {text!r} is not a field thing's key '<row id> <blue|red|none> <copy>'")
    if type(rows.get(parts[0])).__name__ not in ("Thing", "Zone"):
        raise RefereeInputError(f"{where}: {parts[0]!r} is not a Thing or Zone of the season")
    return parts[0], KEY_ALLIANCE[parts[1]], int(parts[2])


@dataclass(slots=True)
class Part:
    plan: tuple | None
    band: tuple | None
    upright_height_m: float | None


@dataclass(slots=True)
class Edge:
    """One side of a touch, seen from `body`: what it touches, whether that bears its weight, and the parts."""
    other: str
    held_up: bool
    part: str
    other_part: str
    at: tuple | None


@dataclass(slots=True)
class Robot:
    alliance: Alliance
    slot: int
    parts: dict
    touches: tuple


@dataclass(slots=True)
class PersonNow:
    role: str
    alliance: object
    team_slot: int | None


@dataclass(slots=True)
class PieceNow:
    kind: str
    alliance: object
    at: tuple
    holder: str | None
    person_custody: PersonHandling | None
    borne_by: str | None
    touches: tuple


@dataclass(slots=True)
class Event:
    key: str
    of: str
    alliance: object
    copy: int
    piece: str | None
    piece_facts: PieceNow | None
    robot: str | None
    person: str | None
    at: float
    direction: CrossingDirection | None
    entry: PassageEntry | None


def _names(record: type) -> set[str]:
    return {f.name for f in fields(record)}


def _keys(value: object, where: str, record: type, required: tuple) -> dict:
    if not isinstance(value, dict):
        raise RefereeInputError(f"{where}: is not a JSON object (`explain {record.__name__}`)")
    unknown = sorted(set(value) - _names(record))
    if unknown:
        raise RefereeInputError(f"{where}.{unknown[0]}: is not a field of {record.__name__} (`explain "
                                f"{record.__name__}`)")
    lacking = [k for k in required if k not in value]
    if lacking:
        raise RefereeInputError(f"{where}.{lacking[0]}: is missing")
    return value


def _number(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RefereeInputError(f"{where}: is {value!r}, not a number")
    return float(value)


def _upright_height(value: object, where: str) -> float | None:
    if value is None:
        return None
    try:
        height = _number(value, where)
    except OverflowError:
        height = float("inf")
    if not isfinite(height) or height < 0:
        raise RefereeInputError(f"{where}: must be a finite nonnegative height in metres")
    return height


def _numbers(value: object, where: str, sizes: tuple) -> tuple | None:
    if value is None or value == []:
        return None
    if not isinstance(value, list) or len(value) not in sizes:
        raise RefereeInputError(f"{where}: is not a list of {' or '.join(map(str, sizes))} numbers")
    return tuple(_number(v, f"{where}[{i}]") for i, v in enumerate(value))


def _plan(value: object, where: str) -> tuple | None:
    if value is None or value == []:
        return None
    if not isinstance(value, list) or len(value) < 3:
        raise RefereeInputError(f"{where}: is not a list of at least 3 corners [x, y]")
    return tuple(_numbers(c, f"{where}[{i}]", (2,)) for i, c in enumerate(value))


def _id(value: object, where: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise RefereeInputError(f"{where}: is not an id (text)")
    return value


def _touches(value: object, where: str) -> tuple:
    if not isinstance(value, list):
        raise RefereeInputError(f"{where}: is not a list of touches")
    out = []
    for i, raw in enumerate(value):
        at = f"{where}[{i}]"
        _keys(raw, at, Touch, ("other", "kind"))
        if raw["kind"] not in ("CONTACT", "SUPPORT"):
            raise RefereeInputError(f"{at}.kind: is {raw['kind']!r}; use CONTACT or SUPPORT")
        parts = [raw.get(k, "") or "" for k in ("part", "other_part")]
        for k, p in zip(("part", "other_part"), parts):
            if p and p not in PartRole.__members__:
                raise RefereeInputError(f"{at}.{k}: {p!r} is not a part role (`explain PartRole`)")
        out.append(Edge(other=_id(raw["other"], f"{at}.other"), held_up=raw["kind"] == "SUPPORT", part=parts[0],
                        other_part=parts[1], at=_numbers(raw.get("at"), f"{at}.at", (3,))))
    return tuple(out)


def _alliance(value: object, where: str) -> Alliance:
    if value not in ("RED", "BLUE"):
        raise RefereeInputError(f"{where}: is {value!r}; use RED or BLUE")
    return Alliance[value]


def read_robot(raw: object, where: str) -> Robot:
    _keys(raw, where, RobotFacts, ("alliance", "slot", "parts"))
    slot = raw["slot"]
    if isinstance(slot, bool) or not isinstance(slot, int) or slot < 1:
        raise RefereeInputError(f"{where}.slot: is {slot!r}, not a robot number 1 or more")
    if not isinstance(raw["parts"], dict):
        raise RefereeInputError(f"{where}.parts: is not a JSON object from part role to its place")
    parts = {}
    for role, place in raw["parts"].items():
        at = f"{where}.parts.{role}"
        if role not in PartRole.__members__:
            raise RefereeInputError(f"{at}: {role!r} is not a part role (`explain PartRole`)")
        _keys(place, at, PartPlace, ())
        parts[role] = Part(plan=_plan(place.get("plan"), f"{at}.plan"),
                           band=_numbers(place.get("band"), f"{at}.band", (2,)),
                           upright_height_m=_upright_height(place.get("upright_height_m"), f"{at}.upright_height_m"))
    return Robot(alliance=_alliance(raw["alliance"], f"{where}.alliance"), slot=slot, parts=parts,
                 touches=_touches(raw.get("touches", []), f"{where}.touches"))


def read_custody(raw: object, where: str, people: dict | None) -> PersonHandling | None:
    if raw is None:
        return None
    _keys(raw, where, PersonHandling, ("person", "mode"))
    person = _id(raw["person"], f"{where}.person")
    if person is None or person not in (people or {}):
        raise RefereeInputError(f"{where}.person: {person!r} is not a registered person")
    mode = raw["mode"]
    if not isinstance(mode, str) or mode not in Handling.__members__:
        raise RefereeInputError(f"{where}.mode: use HELD or IMMEDIATE_TRANSFER")
    return PersonHandling(person=person, mode=Handling[mode])


def read_piece(raw: object, where: str, rows: dict, people: dict | None) -> PieceNow:
    _keys(raw, where, PieceFacts, ("kind", "at"))
    if type(rows.get(raw["kind"])).__name__ != "Piece":
        raise RefereeInputError(f"{where}.kind: {raw['kind']!r} is not a Piece of the season")
    alliance = NA if raw.get("alliance") is None else _alliance(raw["alliance"], f"{where}.alliance")
    at = _numbers(raw["at"], f"{where}.at", (3,))
    if at is None:
        raise RefereeInputError(f"{where}.at: give [x, y, z]")
    holder = _id(raw.get("holder"), f"{where}.holder")
    custody = read_custody(raw.get("person_custody"), f"{where}.person_custody", people)
    if holder is not None and custody is not None:
        raise RefereeInputError(f"{where}: robot and person custody cannot both be reported")
    return PieceNow(kind=raw["kind"], alliance=alliance, at=at, holder=holder, person_custody=custody,
                    borne_by=_id(raw.get("borne_by"), f"{where}.borne_by"),
                    touches=_touches(raw.get("touches", []), f"{where}.touches"))


