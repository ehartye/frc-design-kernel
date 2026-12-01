"""Write rows to JSON and read them back as the same typed rows.

In JSON an amount is {"q": kind, "si": number in the base unit, "num": n, "den": d, "base": unit,
"shown": unit the manual used}. "si" is a plain JSON number for arithmetic in any language;
num/den give the exact value (si = num / den), which is what this package reads back."""

from dataclasses import fields
from datetime import date
from fractions import Fraction

from .catalog import ROW_TYPES, VALUE_TYPES, WORD_TYPES
from .base import Checked, Record
from .quantities import QUANTITY_TYPES, Quantity
from .season import Season, SeasonError
from .vocab import Word

_ROWS = {t.__name__: t for t in ROW_TYPES}
_VALUES = {t.__name__: t for t in VALUE_TYPES}
_WORDS = {t.__name__: t for t in WORD_TYPES}
_QUANTITIES = {t.__name__: t for t in QUANTITY_TYPES}


def check_data_format(where: object, written_in: object, reader: int, kind: str, remedy: str) -> str | None:
    """The one check of a season's data format (releases and snapshots both call it): a release or snapshot records
    the model format it was written in (MODEL_VERSION when written), and data of any other format is not read. It
    checks the data, never gates what the library does. Returns the refusal, naming both formats and the remedy
    (re-cut the data from its season.py with this library; there is no migration), or None to read it."""
    if written_in == reader:
        return None
    return (f"{where}: {kind} data written in game_model model format {written_in} (model version {written_in}); "
            f"this library reads data of model format {reader} only. That is a check of the data, not of the "
            f"library: re-cut it from its season.py with this library ({remedy})")


def register_value_types(*types: type) -> None:
    """Let `decode` rebuild these value types too (used for release records)."""
    _VALUES.update({t.__name__: t for t in types})


def encode(value: object) -> object:
    """A JSON-ready form of a field value. Rows inside become {"ref": id}."""
    if isinstance(value, Record):
        return {"ref": value.id}
    if isinstance(value, Quantity):
        return {"q": type(value).__name__, "si": float(value.si), "num": value.si.numerator,
                "den": value.si.denominator, "base": value.base, "shown": value.shown}
    if isinstance(value, Word):
        return {"word": type(value).__name__, "name": value.name}
    if isinstance(value, Checked):
        return {"value": type(value).__name__, **{f.name: encode(getattr(value, f.name)) for f in fields(value)}}
    if isinstance(value, tuple):
        return [encode(v) for v in value]
    if isinstance(value, date):
        return {"date": value.isoformat()}
    if type(value) in (int, str, bool):
        return value
    raise TypeError(f"cannot write {type(value).__name__} {value!r}")


def encode_row(row: Record) -> dict:
    """A row as a JSON object with its type name."""
    return {"type": type(row).__name__, **{f.name: encode(getattr(row, f.name)) for f in fields(row)}}


def season_to_json(season: Season) -> list[dict]:
    """All rows, in season order."""
    return [encode_row(r) for r in season]


def season_from_json(raw_rows: list[dict]) -> Season:
    """Rebuild typed rows. Refuses unknown types, broken references and rows that fail their checks."""
    raw = {}
    for r in raw_rows:
        if r.get("type") not in _ROWS:
            raise SeasonError(f"row {r.get('id')!r} has type {r.get('type')!r}, which this version of "
                              f"game_model does not know. Use a newer game_model.")
        if r["id"] in raw:
            raise SeasonError(f"two rows use id {r['id']!r}")
        raw[r["id"]] = r
    built: dict[str, Record] = {}
    building: set[str] = set()

    def build(row_id: str, wanted_by: str) -> Record:
        if row_id in built:
            return built[row_id]
        if row_id not in raw:
            raise SeasonError(f"broken reference: {wanted_by} points at {row_id!r}, which is not in the release")
        if row_id in building:
            raise SeasonError(f"rows point at each other in a loop through {row_id!r}")
        building.add(row_id)
        r = raw[row_id]
        cls = _ROWS[r["type"]]
        kwargs = {f.name: decode(r.get(f.name), f"{row_id}.{f.name}", build) for f in fields(cls)}
        built[row_id] = cls(**kwargs)
        building.discard(row_id)
        return built[row_id]

    for row_id in raw:
        build(row_id, "(release)")
    return Season([built[i] for i in raw])


def decode(value: object, where: str, build) -> object:
    """Turn a JSON value back into a field value."""
    if isinstance(value, list):
        return tuple(decode(v, where, build) for v in value)
    if not isinstance(value, dict):
        if value is None:
            raise SeasonError(f"{where}: missing value")
        return value
    if "ref" in value:
        return build(value["ref"], where)
    if "q" in value:
        cls = _QUANTITIES.get(value["q"])
        if cls is None:
            raise SeasonError(f"{where}: unknown quantity {value['q']!r}")
        num, den = value.get("num"), value.get("den")
        if type(num) is not int or type(den) is not int or den <= 0:
            raise SeasonError(f"{where}: an amount needs whole numbers num and den (den above 0), got {value!r}")
        return cls.from_si(Fraction(num, den), value["shown"])
    if "word" in value:
        cls = _WORDS.get(value["word"])
        if cls is None or value["name"] not in cls.__members__:
            raise SeasonError(f"{where}: unknown word {value['word']}.{value['name']}")
        return cls[value["name"]]
    if "value" in value:
        cls = _VALUES.get(value["value"])
        if cls is None:
            raise SeasonError(f"{where}: unknown value type {value['value']!r}")
        return cls(**{f.name: decode(value.get(f.name), f"{where}.{f.name}", build) for f in fields(cls)})
    if "date" in value:
        return date.fromisoformat(value["date"])
    raise SeasonError(f"{where}: cannot read {value!r}")
