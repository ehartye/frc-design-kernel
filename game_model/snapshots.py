"""Snapshots: a season's rows as JSON (`season_to_json`) with a format marker and the model version they were written
with. A snapshot is not a release: it has no number, author or approval, and lets a reader without the manual (CI)
load the season. It is data: it records the model format it was written in, and data of another format is not read
(serial.check_data_format, shared with releases); after a model change it is re-cut from its season file. `python -m game_model snapshot FILE --out PATH`."""

import json
from pathlib import Path

from .catalog import MODEL_VERSION
from .release import read_release
from .season import Season, SeasonError
from .serial import check_data_format, season_from_json, season_to_json

FORMAT = "game_model snapshot"


class SnapshotError(ValueError):
    """A snapshot cannot be read."""


def snapshot_text(season: Season) -> str:
    """The snapshot's exact text: the same rows give the same text on every machine (keys in the rows' own order,
    one space of indent, UTF-8 characters as written, a final newline). Write it as UTF-8 bytes with LF line ends
    (`write_snapshot`)."""
    body = {"format": FORMAT, "model_version": MODEL_VERSION, "rows": season_to_json(season)}
    return json.dumps(body, indent=1, ensure_ascii=False) + "\n"


def write_snapshot(season: Season, path: str | Path) -> Path:
    """Write a snapshot as UTF-8 bytes with LF line ends, making its folder when needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(snapshot_text(season).encode("utf-8"))
    return path


def read_snapshot(path: str | Path) -> Season:
    """A snapshot's rows. Refuses a file that is not a snapshot, and a snapshot of another model format."""
    path = Path(path)
    body = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(body, dict) or body.get("format") != FORMAT:
        raise SnapshotError(f"{path} is not a game_model snapshot")
    refused = check_data_format(path, body.get("model_version"), MODEL_VERSION, "snapshot",
                                "`snapshot SEASON.py --out PATH`")
    if refused:
        raise SnapshotError(refused)
    try:
        return season_from_json(body["rows"])
    except SeasonError as e:
        raise SnapshotError(f"{path}: {e}") from e


def read_json_season(path: str | Path) -> Season:
    """A season from a .json file: a snapshot, or a release (its identity in `.release`), by its format marker."""
    try:
        marker = json.loads(Path(path).read_text(encoding="utf-8")).get("format")
    except AttributeError:
        marker = None
    if marker == FORMAT:
        return read_snapshot(path)
    return read_release(path)[1]
