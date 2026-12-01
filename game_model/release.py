"""Releases: frozen, approved issues of a season, each listing what it changed."""

import hashlib
import json
from dataclasses import field, fields
from datetime import date
from pathlib import Path

from .catalog import MODEL_VERSION
from .base import Checked, Source, record
from .coverage import report, unfinished
from .season import Season, SeasonError
from .serial import decode, encode, register_value_types, season_from_json, season_to_json
from .validate import validate
from .vocab import Blank
from .vocab_docs import ChangeKind


@record
class Change(Checked):
    """One change a release made, listed by its author. The list is the record of what changed: nothing
    is worked out by comparing releases. The author writes it as JSON for `release --changes`:
    [{"row": "pen.x", "field": "points_to_opponent" (or null for a whole row), "kind": "CHANGED" (or ADDED,
    WITHDRAWN), "sources": ["src.update-3"]}]. The tool checks only that each item names a real row, field
    and source; the old value is in the earlier release, the new one in this release."""
    row: str = field(doc="The id of the row that changed.")
    field_name: str | Blank = field(doc="The field that changed, or Blank.NOT_APPLICABLE for an added or withdrawn row.")
    kind: ChangeKind = field(doc="Added, changed or withdrawn.")
    sources: tuple[str, ...] = field(doc="Ids of the Source rows (such as an update) that justify it. At least one.")


@record
class Release(Checked):
    """The identity of one approved issue of a season."""
    season: str = field(doc="A short neutral name for the season, chosen by the tooling agent.")
    number: int = field(doc="1 for the first release, then 2, 3... Never reused.")
    issued: date = field(doc="The day the release was made.")
    author: str = field(doc="Who made the release.")
    approved_by: str = field(doc="Who approved the facts. Design work uses only approved releases.")
    model_version: int = field(doc="The game_model version the release was written with.")
    changes: tuple[Change, ...] = field(doc="Every change since the previous release. Empty for release 1.")

    @property
    def name(self) -> str:
        """How results cite the release: season@number."""
        return f"{self.season}@{self.number}"


register_value_types(Change, Release)


class ReleaseError(ValueError):
    """A release cannot be made or read."""


def release_path(folder: str | Path, season: str, number: int) -> Path:
    """Where release `number` of `season` lives in `folder`."""
    return Path(folder) / f"{season}@{number}.json"


def make_release(season: Season, *, name: str, number: int, author: str, approved_by: str, issued: date,
                 listed: list[dict], folder: str | Path, manual_text: str | None = None) -> Path:
    """Check everything, then write a new release file. Refuses to overwrite an issued release."""
    problems = [str(p) for p in validate(season)]
    problems += [f"{s.key}: {s.status}" for s in unfinished(report(season, manual_text))]
    if not approved_by.strip() or not author.strip():
        problems.append("a release needs an author and an approver")
    out = release_path(folder, name, number)
    if out.exists():
        problems.append(f"{out} already exists; issued releases are never overwritten")
    changes: list[Change] = []
    if number == 1:
        if listed:
            problems.append("release 1 lists no changes")
    else:
        _, prev = read_release(release_path(folder, name, number - 1))
        _check_reused(folder, name, number, season)
        changes, more = _read_list(prev, season, listed)
        problems += more
    if problems:
        raise ReleaseError("release refused:\n  " + "\n  ".join(problems))
    meta = Release(season=name, number=number, issued=issued, author=author, approved_by=approved_by,
                   model_version=MODEL_VERSION, changes=tuple(changes))
    rows = season_to_json(season)
    body = {"format": "game_model release", "release": encode(meta), "rows": rows,
            "sha256": hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(body, indent=1), encoding="utf-8")
    return out


def _read_list(prev: Season, new: Season, listed: list[dict]) -> tuple[list[Change], list[str]]:
    """The author's change list as Change records. Each item is checked on its own: the row, field and
    sources it names must exist where the kind says. Releases are never compared to find changes."""
    problems, changes = [], []
    known = {s.id for s in new.of_type(Source)} | {s.id for s in prev.of_type(Source)}
    for item in listed:
        try:
            kind, rid, fname = ChangeKind[item["kind"]], item["row"], item.get("field")
        except KeyError as e:
            problems.append(f"change {item}: needs row, kind (ADDED, CHANGED, WITHDRAWN) and field for CHANGED ({e})")
            continue
        srcs = tuple(item.get("sources", ()))
        if not srcs or any(s not in known for s in srcs):
            problems.append(f"change {rid}: name existing Source ids that justify it")
        wrong = {ChangeKind.ADDED: rid not in new.rows or rid in prev.rows,
                 ChangeKind.WITHDRAWN: rid in new.rows or rid not in prev.rows,
                 ChangeKind.CHANGED: rid not in new.rows or rid not in prev.rows}[kind]
        if wrong:
            problems.append(f"change {rid} {kind.name}: an ADDED row is only in the new release, a WITHDRAWN row only "
                            f"in the previous one, a CHANGED row in both")
        elif kind is ChangeKind.CHANGED and fname not in {f.name for f in fields(new.rows[rid])}:
            problems.append(f"change {rid}: {type(new.rows[rid]).__name__} has no field {fname!r}")
        elif kind is not ChangeKind.CHANGED and fname is not None:
            problems.append(f"change {rid}: an {kind.name} row names no field (use null)")
        changes.append(Change(row=rid, field_name=fname or Blank.NOT_APPLICABLE, kind=kind, sources=srcs))
    return changes, problems


def _check_reused(folder: str | Path, name: str, number: int, season: Season) -> None:
    for meta, _ in history(release_path(folder, name, number - 1)):
        for c in meta.changes:
            if c.kind is ChangeKind.WITHDRAWN and c.row in season.rows:
                raise ReleaseError(f"id {c.row!r} was withdrawn in {meta.name}; ids are never reused")


def read_release(path: str | Path) -> tuple[Release, Season]:
    """A release's identity and its rows. Refuses a file whose rows were edited after release."""
    path = Path(path)
    if not path.is_file():
        raise ReleaseError(f"no release at {path}")
    body = json.loads(path.read_text(encoding="utf-8"))
    if body.get("format") != "game_model release":
        raise ReleaseError(f"{path} is not a game_model release")
    digest = hashlib.sha256(json.dumps(body["rows"], sort_keys=True).encode()).hexdigest()
    if digest != body.get("sha256"):
        raise ReleaseError(f"{path} was changed after it was released")
    meta = decode(body["release"], "release", lambda *_: None)
    if meta.model_version > MODEL_VERSION:
        raise ReleaseError(f"{path} needs game_model version {meta.model_version}; this is {MODEL_VERSION}")
    try:
        season = season_from_json(body["rows"])
    except SeasonError as e:
        raise ReleaseError(f"{path}: {e}") from e
    season.release = meta
    return meta, season


def history(path: str | Path) -> list[tuple[Release, Season]]:
    """This release and every earlier one in the same folder, newest first."""
    meta, season = read_release(path)
    out = [(meta, season)]
    folder = Path(path).parent
    for n in range(meta.number - 1, 0, -1):
        out.append(read_release(release_path(folder, meta.season, n)))
    return out


def changes_since(path: str | Path, since: int) -> list[tuple[str, Change, str, str]]:
    """Every listed change after release `since`, oldest first: (release name, change, value before, value
    after). The values are looked up by id and field in the two releases; nothing is found by comparing."""
    out = []
    issues = list(reversed(history(path)))
    for i, (meta, season) in enumerate(issues):
        if meta.number <= since:
            continue
        before = issues[i - 1][1] if i else None
        for c in meta.changes:
            out.append((meta.name, c, _value(before, c), _value(season, c)))
    return out


def _value(season: Season | None, c: Change) -> str:
    row = season.rows.get(c.row) if season else None
    if row is None:
        return "(none)"
    value = row if isinstance(c.field_name, Blank) else getattr(row, c.field_name)
    text = repr(value.id) if hasattr(value, "id") and hasattr(value, "label") else repr(value)
    return text if len(text) <= 300 else text[:297] + "..."

