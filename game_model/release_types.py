"""The release types, kept only because meanings.json froze their meanings (meanings only grow): the owner dropped
the release machinery, and nothing reads or writes these types any more. Season data is the
kernel's snapshots (snapshots.py). Removing these types, with their frozen meanings, is the owner's decision."""

from dataclasses import field
from datetime import date

from .base import Checked, record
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
