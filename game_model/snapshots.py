"""Snapshots: the kernel's season data. A season's rows as JSON (`season_to_json`) with a format marker and the model
format (MODEL_VERSION) they were written in, written only from a season `check` passes, and shipped inside the
installed package (installed.py, `--season NAME`). Data of another model format is not read: that is a check of the
data, never a gate on the library, and the remedy is to regenerate the snapshot from its season.py
(`python -m game_model snapshot SEASON.py --out PATH`); a model change regenerates the committed snapshots."""

import json
from pathlib import Path

from .catalog import MODEL_VERSION
from .season import Season, SeasonError, field_folder
from .serial import season_from_json, season_to_json

FORMAT = "game_model snapshot"
REMEDY = "regenerate it from season.py with this library (`python -m game_model snapshot SEASON.py --out PATH`)"


class SnapshotError(ValueError):
    """A snapshot cannot be read."""


def check_data_format(where: object, written_in: object, reader: int) -> str | None:
    """The one check of season data's format: a snapshot records the model format it was written in, and data of
    any other format is not read. It checks the data, never gates what the library does. Returns the refusal,
    naming both formats and the remedy (there is no migration), or None to read it."""
    if written_in == reader:
        return None
    return (f"{where}: season data written in game_model model format {written_in} (model version {written_in}); "
            f"this library reads data of model format {reader} only. That is a check of the data, not of the "
            f"library: {REMEDY}")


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


def snapshot_from_text(text: str, where: object) -> Season:
    """A snapshot's rows from its text. Refuses text that is not a snapshot, and data of another model format."""
    body = json.loads(text)
    if not isinstance(body, dict) or body.get("format") != FORMAT:
        raise SnapshotError(f"{where} is not a game_model snapshot")
    refused = check_data_format(where, body.get("model_version"), MODEL_VERSION)
    if refused:
        raise SnapshotError(refused)
    try:
        return season_from_json(body["rows"])
    except SeasonError as e:
        raise SnapshotError(f"{where}: {e}") from e


def read_snapshot(path: str | Path) -> Season:
    """A snapshot file's rows (`snapshot_from_text`), with the field folder beside it (`season.field_folder`)."""
    season = snapshot_from_text(Path(path).read_text(encoding="utf-8"), path)
    season.field = field_folder(path)
    return season
