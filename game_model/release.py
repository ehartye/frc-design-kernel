"""Releases: frozen, approved issues of a season, each listing what it changed. A release is read only by the model
version it was cut with; after a model change every release is re-cut from its season file as the next number."""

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
    recut_from: int | Blank = field(
        doc="For a re-cut: the model version of the previous release, which this release repeats under its own "
            "model version after a model change, with no rule content changed (it lists no changes and carries the "
            "previous release's approval). Blank.NOT_APPLICABLE (the default) for any other release.",
        default=Blank.NOT_APPLICABLE)

    @property
    def name(self) -> str:
        """How results cite the release: season@number."""
        return f"{self.season}@{self.number}"

    @property
    def summary(self) -> str:
        """What changed, in one line: a re-cut says the model version changed and no rule content did."""
        if isinstance(self.recut_from, int):
            return f"model version {self.recut_from} to {self.model_version}, no rule content changed"
        return f"{len(self.changes)} changes listed"


register_value_types(Change, Release)


class ReleaseError(ValueError):
    """A release cannot be made or read."""


def release_path(folder: str | Path, season: str, number: int) -> Path:
    """Where release `number` of `season` lives in `folder`."""
    return Path(folder) / f"{season}@{number}.json"


def make_release(season: Season, *, name: str, number: int, author: str, approved_by: str, issued: date,
                 listed: list[dict], folder: str | Path, manual_text: str | None = None, recut: bool = False) -> Path:
    """Check everything, then write a new release file. Refuses to overwrite an issued release. A previous release
    of this model version is read as a release; one of another version only as raw JSON (its ids, approval and
    change lists), never decoded. A re-cut (`recut`) follows a model change, lists no changes and carries the
    previous release's approval when no approver is given."""
    problems = [str(p) for p in validate(season)]
    problems += [f"{s.key}: {s.status}" for s in unfinished(report(season, manual_text))]
    out = release_path(folder, name, number)
    if out.exists():
        problems.append(f"{out} already exists; issued releases are never overwritten")
    changes: list[Change] = []
    recut_from: int | Blank = Blank.NOT_APPLICABLE
    if number == 1:
        if listed or recut:
            problems.append("release 1 lists no changes and is no re-cut")
    else:
        prev_path = release_path(folder, name, number - 1)
        prev = raw_release(prev_path)
        version = prev["release"]["model_version"]
        if version == MODEL_VERSION:
            read_release(prev_path)  # its own version: read whole, as any reader would
        if recut:
            if version == MODEL_VERSION or listed:
                problems.append(f"a re-cut follows a model change and lists no changes: release {number - 1} is model "
                                f"version {version}, this is {MODEL_VERSION}" + (", and changes are listed" if listed else ""))
            recut_from = version
            approved_by = approved_by.strip() or prev["release"]["approved_by"]
        _check_reused(folder, name, number, season)
        changes, more = _read_list(prev, season, listed)
        problems += more
    if not approved_by.strip() or not author.strip():
        problems.append("a release needs an author and an approver")
    if problems:
        raise ReleaseError("release refused:\n  " + "\n  ".join(problems))
    meta = Release(season=name, number=number, issued=issued, author=author, approved_by=approved_by,
                   model_version=MODEL_VERSION, changes=tuple(changes), recut_from=recut_from)
    rows = season_to_json(season)
    body = {"format": "game_model release", "release": encode(meta), "rows": rows,
            "sha256": hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(body, indent=1), encoding="utf-8")
    return out


def _read_list(prev: dict, new: Season, listed: list[dict]) -> tuple[list[Change], list[str]]:
    """The author's change list as Change records. Each item is checked on its own against the previous release's
    raw ids (any model version) and the new rows: the row, field and sources it names must exist where the kind
    says. Releases are never compared to find changes."""
    problems, changes = [], []
    prev_rows = {r["id"] for r in prev["rows"]}
    known = {s.id for s in new.of_type(Source)} | {r["id"] for r in prev["rows"] if r.get("type") == "Source"}
    for item in listed:
        try:
            kind, rid, fname = ChangeKind[item["kind"]], item["row"], item.get("field")
        except KeyError as e:
            problems.append(f"change {item}: needs row, kind (ADDED, CHANGED, WITHDRAWN) and field for CHANGED ({e})")
            continue
        srcs = tuple(item.get("sources", ()))
        if not srcs or any(s not in known for s in srcs):
            problems.append(f"change {rid}: name existing Source ids that justify it")
        wrong = {ChangeKind.ADDED: rid not in new.rows or rid in prev_rows,
                 ChangeKind.WITHDRAWN: rid in new.rows or rid not in prev_rows,
                 ChangeKind.CHANGED: rid not in new.rows or rid not in prev_rows}[kind]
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
    """A withdrawn id never comes back: read from every earlier release's raw change list."""
    for n in range(number - 1, 0, -1):
        for c in raw_release(release_path(folder, name, n))["release"]["changes"]:
            if c["kind"]["name"] == ChangeKind.WITHDRAWN.name and c["row"] in season.rows:
                raise ReleaseError(f"id {c['row']!r} was withdrawn in {name}@{n}; ids are never reused")


def raw_release(path: str | Path) -> dict:
    """A release file as JSON, its rows checked against its digest but not decoded: what any model version may
    read of a release of another version (ids, approval, change lists)."""
    path = Path(path)
    if not path.is_file():
        raise ReleaseError(f"no release at {path}")
    body = json.loads(path.read_text(encoding="utf-8"))
    if body.get("format") != "game_model release":
        raise ReleaseError(f"{path} is not a game_model release")
    digest = hashlib.sha256(json.dumps(body["rows"], sort_keys=True).encode()).hexdigest()
    if digest != body.get("sha256"):
        raise ReleaseError(f"{path} was changed after it was released")
    return body


def read_release(path: str | Path) -> tuple[Release, Season]:
    """A release's identity and its rows. Refuses a file whose rows were edited after release, and a release of
    any model version but this one (there is no migration: re-cut it from its season file)."""
    body = raw_release(path)
    version = body["release"].get("model_version")
    if version != MODEL_VERSION:
        raise ReleaseError(f"{path} was cut with game_model model version {version}; this reader is model version "
                           f"{MODEL_VERSION}. A release is read only by the version it was cut with: re-cut it from "
                           f"its season file (the next release number) with the version that will read it")
    meta = decode(body["release"], "release", lambda *_: None)
    try:
        season = season_from_json(body["rows"])
    except SeasonError as e:
        raise ReleaseError(f"{path}: {e}") from e
    season.release = meta
    return meta, season


def changes_since(path: str | Path, since: int) -> list[tuple[str, Change, str, str]]:
    """Every listed change after release `since`, oldest first: (release name, change, value before, value
    after). The values are looked up by id and field in the two releases, read as rows when they are of this model
    version and as raw JSON otherwise; nothing is found by comparing."""
    path = Path(path)
    top = raw_release(path)["release"]
    bodies = [raw_release(release_path(path.parent, top["season"], n)) for n in range(1, top["number"] + 1)]
    seasons: dict[int, Season | None] = {}

    def season_of(i: int) -> Season | None:
        if i not in seasons:
            ours = bodies[i]["release"]["model_version"] == MODEL_VERSION
            seasons[i] = season_from_json(bodies[i]["rows"]) if ours else None
        return seasons[i]
    out = []
    for i, body in enumerate(bodies):
        meta = body["release"]
        if meta["number"] <= since:
            continue
        for raw in meta["changes"]:
            c = decode(raw, "change", lambda *_: None)
            out.append((f"{meta['season']}@{meta['number']}", c, _value(bodies[i - 1], season_of(i - 1), c) if i
                        else "(none)", _value(body, season_of(i), c)))
    return out


def _value(body: dict, season: Season | None, c: Change) -> str:
    if season is None:  # another model version: its raw JSON
        row = next((r for r in body["rows"] if r["id"] == c.row), None)
        value = row if row is None or isinstance(c.field_name, Blank) else row.get(c.field_name)
        text = "(none)" if row is None else json.dumps(value)
        return text if len(text) <= 300 else text[:297] + "..."
    row = season.rows.get(c.row)
    if row is None:
        return "(none)"
    value = row if isinstance(c.field_name, Blank) else getattr(row, c.field_name)
    text = repr(value.id) if hasattr(value, "id") and hasattr(value, "label") else repr(value)
    return text if len(text) <= 300 else text[:297] + "..."
