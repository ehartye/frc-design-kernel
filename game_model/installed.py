"""Installed season packs discovered by `game_model`: each season's snapshot and field geometry (field/)
located under `FRC_SEASON_PACKS`, `<sys.prefix>/share/game_model/seasons`, or an optional installed
`game_model_seasons` package. `--season NAME` reads one; `python -m game_model seasons` lists them."""

import importlib.resources
import json
import os
import sys
from importlib.resources.abc import Traversable
from pathlib import Path

from .season import Season
from .snapshots import snapshot_from_text

SEASON_DATA = "game_model_seasons"
"""Optional installed data package holding NAME/snapshot.json."""
PACKS_ENV = "FRC_SEASON_PACKS"
"""Environment variable holding os.pathsep-separated season-pack directories."""
SHARE_REL = ("share", "game_model", "seasons")
"""Per-environment directory where installed season packs live under sys.prefix."""


class NotInstalled(LookupError):
    """No installed season has this name."""


def _pack_season_name(root: Traversable | Path) -> str | None:
    snap = root.joinpath("snapshot.json")
    meta = root.joinpath("pack.json")
    if not (snap.is_file() and meta.is_file()):
        return None
    try:
        doc = json.loads(meta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    name = doc.get("season") if isinstance(doc, dict) else None
    return name if isinstance(name, str) and name.strip() else None


def roots() -> list[Traversable | Path]:
    """Every active season-pack root directory in lookup priority order."""
    found: list[Traversable | Path] = []
    raw_env = os.environ.get(PACKS_ENV, "")
    for entry in raw_env.split(os.pathsep):
        if entry.strip():
            p = Path(entry.strip())
            if p.is_dir():
                found.append(p)
    share = Path(sys.prefix).joinpath(*SHARE_REL)
    if share.is_dir():
        found.append(share)
    try:
        found.append(importlib.resources.files(SEASON_DATA))
    except ModuleNotFoundError:
        pass
    return found


def data_root() -> Traversable | Path:
    """The first active season-pack root directory."""
    found = roots()
    if found:
        return found[0]
    raise NotInstalled(
        f"no season data is installed with this copy of game_model; install a season pack or set {PACKS_ENV}"
    )


def _season_folder(root: Traversable | Path, name: str) -> Traversable | Path | None:
    direct = root.joinpath(name)
    if direct.is_dir() and direct.joinpath("snapshot.json").is_file():
        return direct
    if _pack_season_name(root) == name:
        return root
    return None


def names() -> list[str]:
    """The installed seasons: each folder holding a snapshot across all active pack roots."""
    found: set[str] = set()
    for root in roots():
        single = _pack_season_name(root)
        if single:
            found.add(single)
        for child in root.iterdir():
            if child.is_dir() and child.joinpath("snapshot.json").is_file():
                found.add(child.name)
    return sorted(found)


def load_installed(name: str) -> Season:
    """An installed season's rows, read from its snapshot (refused when written in another model format). The
    season's `name` is set to it, and its `field` to its installed field folder."""
    active = roots()
    if not active:
        raise NotInstalled(
            f"no season data is installed with this copy of game_model; install a season pack or set {PACKS_ENV}"
        )
    for root in active:
        folder = _season_folder(root, name)
        if folder is not None:
            snap = folder.joinpath("snapshot.json")
            season = snapshot_from_text(snap.read_text(encoding="utf-8"), f"installed season {name}")
            season.name = name
            season.field = folder.joinpath("field")
            return season
    raise NotInstalled(f"no season {name} is installed; installed: {', '.join(names()) or 'none'}")
