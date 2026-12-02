"""A season: all its rows, found from a season file, with lookups for reading tools."""

import importlib.util
import sys
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import fields
from pathlib import Path

from .base import MADE, Checked, Fact, Record, Source


class SeasonError(ValueError):
    """The season's rows cannot be gathered: two rows share an id, or a file cannot be read."""


def references(value: object) -> Iterator[Record]:
    """Every row that `value` points at directly, looking inside values and tuples but not inside other rows."""
    if isinstance(value, tuple):
        for item in value:
            yield from references(item)
    elif isinstance(value, Record):
        yield value
    elif isinstance(value, Checked):
        for f in fields(value):
            yield from references(getattr(value, f.name))


def row_references(row: Record) -> Iterator[tuple[str, Record]]:
    """Each (field name, row) pair that a row points at."""
    for f in fields(row):
        for target in references(getattr(row, f.name)):
            yield f.name, target


class Season:
    """All rows of one season, indexed by id and by type."""

    def __init__(self, rows: list[Record]) -> None:
        self.name: str | None = None
        """The installed season this was read from (`--season NAME`), or None for a season file or snapshot file."""
        self.settled: frozenset[str] = frozenset()
        """Ids of unresolved Disputes this copy is one reading of (game_model.readings): calculations use it."""
        self.unkept: list[Record] = []
        """Rows a season file made but did not keep (load_season_file fills it; `check` notes them)."""
        self.field: object | None = None
        """The folder of the season's field geometry (extracted.json and authored.json, read by geometry.py): an
        installed season's, or `field_folder` of the file it was read from; None when it was built from rows."""
        self.rows: dict[str, Record] = {}
        for row in _gather(rows):
            old = self.rows.get(row.id)
            if old is not None and old is not row:
                raise SeasonError(f"two different rows use id {row.id!r}: a {type(old).__name__} and a {type(row).__name__}")
            self.rows[row.id] = row
        self._types: dict[type, list[Record]] = defaultdict(list)
        for row in self.rows.values():
            self._types[type(row)].append(row)
        self._referrers: dict[str, list[tuple[Record, str]]] = defaultdict(list)
        for row in self.rows.values():
            for name, target in row_references(row):
                self._referrers[target.id].append((row, name))

    def __iter__(self) -> Iterator[Record]:
        return iter(self.rows.values())

    def __len__(self) -> int:
        return len(self.rows)

    def get(self, row_id: str) -> Record:
        """The row with this id. Raises KeyError naming close matches."""
        if row_id in self.rows:
            return self.rows[row_id]
        near = [i for i in self.rows if row_id.split(".")[-1] in i][:5]
        raise KeyError(f"no row {row_id!r}" + (f"; did you mean {', '.join(near)}?" if near else ""))

    def of_type[T](self, cls: type[T]) -> list[T]:
        """All rows of one type, in the order they were written."""
        return list(self._types.get(cls, ()))

    def referrers(self, row_id: str) -> list[tuple[Record, str]]:
        """Rows that point at this row, with the field that points."""
        return list(self._referrers.get(row_id, ()))

    def citing(self, source: Source) -> list[Fact]:
        """Fact rows that name this source."""
        return [r for r, name in self.referrers(source.id) if name == "sources"]


def _gather(start: list[Record]) -> Iterator[Record]:
    """Yield the given rows and every row they point at, each once, in a stable order."""
    seen: set[int] = set()
    stack = list(reversed(start))
    order: list[Record] = []
    while stack:
        row = stack.pop()
        if id(row) in seen:
            continue
        seen.add(id(row))
        order.append(row)
        stack.extend(reversed([t for _, t in row_references(row)]))
    by_kind = sorted(order, key=lambda r: _TYPE_ORDER.get(type(r).__name__, 99))
    yield from by_kind


_TYPE_ORDER: dict[str, int] = {}


def set_type_order(types: tuple[type, ...]) -> None:
    """Rows print grouped by type in this order."""
    _TYPE_ORDER.update({t.__name__: i for i, t in enumerate(types)})


def rows_in_module(namespace: dict[str, object]) -> list[Record]:
    """Rows defined at the top level of a season file, directly or inside lists, tuples and dicts, nested to
    any depth (a dict of tuples of rows)."""
    found: list[Record] = []

    def take(value: object, depth: int) -> None:
        if isinstance(value, Record):
            found.append(value)
        elif depth < 6 and isinstance(value, (list, tuple, dict)):
            for item in value.values() if isinstance(value, dict) else value:
                take(item, depth + 1)
    for name, value in namespace.items():
        if not name.startswith("__"):
            take(value, 0)
    return found


def field_folder(path: str | Path) -> Path:
    """Where the field geometry of a season file or snapshot is (whether or not it is there yet): `field` in the
    season's folder, the one holding its snapshot (YEAR/snapshot.json) and the `season` folder of its source
    (YEAR/season/season.py)."""
    folder = Path(path).resolve().parent
    return (folder.parent if folder.name == "season" else folder) / "field"


def load_season_file(path: str | Path) -> Season:
    """Run a season file (Python that writes rows) and gather its rows."""
    path = Path(path)
    if not path.is_file():
        raise SeasonError(f"no season file at {path}")
    name = f"_season_{abs(hash(str(path.resolve())))}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    MADE.append([])
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
        made = MADE.pop()
    season = Season(rows_in_module(vars(module)))
    kept = {id(r) for r in season}
    unkept = {r.id: r for r in made if id(r) not in kept and r.id not in season.rows}
    season.unkept = list(unkept.values())
    season.field = field_folder(path)
    return season
