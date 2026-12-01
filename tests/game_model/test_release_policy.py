"""The release version policy: a release is read only by the model version it was cut with, a model change is
followed by a re-cut (the next release number), and cutting reads the previous release's raw JSON, never its
rows, when that release is of another version."""

import hashlib
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from game_model import *
from game_model.catalog import MODEL_VERSION
from game_model.release import ReleaseError, changes_since, make_release, read_release

from .helpers import example

V = MODEL_VERSION
DAY = date(2000, 2, 1)


def cut(season, number, folder, version=V, listed=(), **kw):
    args = dict(name="ex", number=number, author="tooling agent", approved_by="requester", issued=DAY,
                listed=list(listed), folder=folder)
    args.update(kw)
    with mock.patch("game_model.release.MODEL_VERSION", version):
        return make_release(season, **args)


def unreadable(path: Path) -> None:
    """Give a release a row no version of the model can decode, keeping its digest true."""
    body = json.loads(path.read_text(encoding="utf-8"))
    body["rows"].append({"type": "NoSuchRow", "id": "nosuch.row"})
    body["sha256"] = hashlib.sha256(json.dumps(body["rows"], sort_keys=True).encode()).hexdigest()
    path.write_text(json.dumps(body), encoding="utf-8")


class ExactVersion(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.dir.name)
        self.s = example()

    def tearDown(self):
        self.dir.cleanup()

    def test_other_versions_are_refused_both_ways(self):
        """Catches a reader that accepts a release of another model version (criterion 10): an older one would
        fail later on a missing field, a newer one would be read with meanings it does not have. Both messages
        name the two versions. Control: the reader at the release's own version reads it."""
        older = cut(self.s, 1, self.folder / "a", version=V - 1)
        with self.assertRaisesRegex(ReleaseError, rf"version {V - 1}\b.*\b{V}\b"):
            read_release(older)
        newer = cut(self.s, 1, self.folder / "b", version=V + 1)
        with self.assertRaisesRegex(ReleaseError, rf"version {V + 1}\b.*\b{V}\b"):
            read_release(newer)
        same = cut(self.s, 1, self.folder / "c")
        self.assertEqual(read_release(same)[0].model_version, V)  # control

    def test_two_releases_of_one_version(self):
        """Catches a cut that cannot follow a release of its own version, and shows that one is read as its own
        version (its rows decoded): a previous release whose rows cannot be decoded is refused."""
        cut(self.s, 1, self.folder)
        second = cut(self.s, 2, self.folder)
        self.assertEqual(read_release(second)[0].number, 2)
        unreadable(self.folder / "ex@2.json")
        with self.assertRaisesRegex(ReleaseError, "NoSuchRow"):
            cut(self.s, 3, self.folder)

    def test_recut_after_a_model_change(self):
        """Catches a model change that strands its releases (Decision 8): release 1 was cut at the version before,
        so the re-cut is release 2, cut without decoding release 1 (its rows cannot be decoded here), says that
        only the model version changed, and carries release 1's approval. Control: `changes` still lists the
        history across both versions."""
        first = cut(self.s, 1, self.folder, version=V - 1, approved_by="owner")
        unreadable(first)
        again = cut(self.s, 2, self.folder, recut=True, approved_by="")
        meta, season = read_release(again)
        self.assertEqual(meta.recut_from, V - 1)
        self.assertEqual(meta.approved_by, "owner")
        self.assertEqual(meta.summary, f"model version {V - 1} to {V}, no rule content changed")
        self.assertEqual(len(season), len(self.s))
        self.assertEqual(changes_since(again, 1), [])

    def test_recut_only_follows_a_model_change(self):
        """Catches a re-cut that hides a content change: it follows a release of another model version and lists
        no changes. Control: a plain release with listed changes after a model change."""
        cut(self.s, 1, self.folder)
        with self.assertRaisesRegex(ReleaseError, "re-cut"):
            cut(self.s, 2, self.folder, recut=True)
        other = self.folder / "other"
        cut(self.s, 1, other, version=V - 1)
        listed = [{"row": "pen.minor", "field": "points_to_opponent", "kind": "CHANGED", "sources": ["src.x108"]}]
        with self.assertRaisesRegex(ReleaseError, "re-cut"):
            cut(self.s, 2, other, recut=True, listed=listed)
        path = cut(self.s, 2, other, listed=listed)  # control: a model change with a listed content change
        self.assertEqual(read_release(path)[0].changes[0].row, "pen.minor")

    def test_change_list_checked_against_raw_ids(self):
        """Catches a change list that is not checked when the previous release is of another version: an ADDED
        row that the previous release already holds is refused, read from its raw JSON."""
        cut(self.s, 1, self.folder, version=V - 1)
        bad = [{"row": "pen.minor", "field": None, "kind": "ADDED", "sources": ["src.x108"]}]
        with self.assertRaisesRegex(ReleaseError, "ADDED"):
            cut(self.s, 2, self.folder, listed=bad)

    def test_withdrawn_id_read_from_raw_json(self):
        """Catches a withdrawn id coming back after a model change: the rule reads every earlier release's raw
        change list, so it holds although release 2 cannot be decoded at this version. Control: the season without
        the withdrawn row is cut."""
        ids = ("cap.perch", "limit.pin-wait")
        gone = Season([r for r in self.s if r.id not in ids])
        cut(self.s, 1, self.folder, version=V - 1)
        listed = [{"row": i, "field": None, "kind": "WITHDRAWN", "sources": ["src.x110"]} for i in ids]
        cut(gone, 2, self.folder, version=V - 1, listed=listed)
        unreadable(self.folder / "ex@2.json")
        back = [{"row": i, "field": None, "kind": "ADDED", "sources": ["src.x110"]} for i in ids]
        with self.assertRaisesRegex(ReleaseError, "never reused"):
            cut(self.s, 3, self.folder, listed=back)
        self.assertTrue(cut(gone, 3, self.folder, recut=True).is_file())  # control


if __name__ == "__main__":
    unittest.main()
