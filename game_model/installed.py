"""The kernel's own season data, installed with the package: each season's snapshot and its field geometry (field/)
in the data package SEASON_DATA, mapped from the repository's seasons/ folder (pyproject.toml). `--season NAME`
reads one; `python -m game_model seasons` lists them."""

import importlib.resources
from importlib.resources.abc import Traversable

from .season import Season
from .snapshots import snapshot_from_text

SEASON_DATA = "game_model_seasons"
"""The installed data package that holds seasons/NAME/snapshot.json."""


class NotInstalled(LookupError):
    """No installed season has this name."""


def data_root() -> Traversable:
    """The installed season data folder."""
    try:
        return importlib.resources.files(SEASON_DATA)
    except ModuleNotFoundError:
        raise NotInstalled(f"no season data is installed with this copy of game_model (package {SEASON_DATA}); "
                           f"install the kernel with `pip install .`") from None


def names() -> list[str]:
    """The installed seasons: each folder of the data package that holds a snapshot."""
    return sorted(x.name for x in data_root().iterdir() if x.is_dir() and x.joinpath("snapshot.json").is_file())


def load_installed(name: str) -> Season:
    """An installed season's rows, read from its snapshot (refused when written in another model format). The
    season's `name` is set to it, and its `field` to its installed field folder."""
    snap = data_root().joinpath(name, "snapshot.json")
    if not snap.is_file():
        raise NotInstalled(f"no season {name} is installed; installed: {', '.join(names()) or 'none'}")
    season = snapshot_from_text(snap.read_text(encoding="utf-8"), f"installed season {name}")
    season.name = name
    season.field = data_root().joinpath(name, "field")
    return season
