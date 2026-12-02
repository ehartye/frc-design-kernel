"""Snapshots, the kernel's season data: a season's rows as JSON with a format marker and the model format they were
written in, fixed bytes, and the one check that refuses data of another format with the remedy to regenerate it."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from game_model import *
from game_model import load
from game_model import snapshots
from game_model.catalog import MODEL_VERSION
from game_model.cli import Stop, run
from game_model.serial import season_to_json

from .helpers import example

V = MODEL_VERSION


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def snap(self, name="snap.json"):
        out = self.folder / name
        run(["snapshot", "example", "--out", str(out)])
        return out

    def test_written_and_read_back(self):
        """Catches a snapshot `load` cannot read (WP1 note 3): it carries its format and model version, and loads
        as the same rows. Control: the rows equal the season file's."""
        path = self.snap()
        body = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual((body["format"], body["model_version"]), ("game_model snapshot", V))
        by_id = lambda s: {r["id"]: r for r in season_to_json(s)}  # noqa: E731  (a Season orders rows as it gathers)
        self.assertEqual(by_id(load(str(path))), by_id(example()))
        self.assertIn("No cross-row problems", run(["check", str(path)]))
        self.assertEqual(json.loads(run(["answers", str(path), "--json"]))["clock"],
                         json.loads(run(["answers", "example", "--json"]))["clock"])

    def test_bytes_are_fixed(self):
        """Catches a snapshot whose bytes depend on the machine (criterion 11 compares bytes): UTF-8, LF line ends,
        one final newline, the same bytes from two writes. Control: a changed row changes the bytes."""
        a, b = self.snap("a.json").read_bytes(), self.snap("b.json").read_bytes()
        self.assertEqual(a, b)
        self.assertNotIn(b"\r\n", a)
        self.assertTrue(a.endswith(b"}\n"))
        changed = snapshots.snapshot_text(Season([r for r in example() if r.id != "pen.card"]))
        self.assertNotEqual(changed.encode("utf-8"), a)

    def test_a_snapshot_of_a_snapshot_is_the_same_bytes(self):
        """Catches a snapshot whose bytes follow the order its input listed rows in, so regenerating from a loaded
        snapshot (or `--season`) gives a large diff for the same rows (F7): the snapshot written from a snapshot,
        and from the example with its rows listed backwards, equal the snapshot written from the season file, byte
        for byte. Control: a changed row still changes the bytes."""
        first = self.snap("first.json")
        again = self.folder / "again.json"
        run(["snapshot", str(first), "--out", str(again)])
        self.assertEqual(again.read_bytes(), first.read_bytes())
        backwards = snapshots.snapshot_text(Season(list(reversed(list(example())))))
        self.assertEqual(backwards.encode("utf-8"), first.read_bytes())
        changed = snapshots.snapshot_text(Season([r for r in example() if r.id != "pen.card"]))
        self.assertNotEqual(changed.encode("utf-8"), first.read_bytes())  # control

    def test_other_version_refused(self):
        """Catches a snapshot read by a model of another format: refused, naming both formats. Control: its own
        format reads."""
        path = self.snap()
        body = json.loads(path.read_text(encoding="utf-8"))
        for other in (V - 1, V + 1):
            body["model_version"] = other
            path.write_text(json.dumps(body), encoding="utf-8")
            with self.assertRaisesRegex(snapshots.SnapshotError, rf"version {other}\b.*\b{V}\b"):
                snapshots.read_snapshot(path)
            with self.assertRaisesRegex(Stop, rf"version {other}\b"):
                run(["check", str(path)])
        body["model_version"] = V
        path.write_text(json.dumps(body), encoding="utf-8")
        self.assertEqual(len(snapshots.read_snapshot(path)), len(example()))  # control

    def test_one_format_check(self):
        """Catches a second format rule (the format check may change, and must change in one place): reading a
        snapshot file and reading installed data both go through snapshot_from_text, which calls
        check_data_format. Control: told to accept, that one function lets data of another format read."""
        path = self.snap()
        body = json.loads(path.read_text(encoding="utf-8"))
        body["model_version"] = V + 1
        path.write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaisesRegex(snapshots.SnapshotError, "regenerate it from season.py"):
            snapshots.read_snapshot(path)
        with mock.patch.object(snapshots, "check_data_format", return_value=None):
            self.assertEqual(len(snapshots.read_snapshot(path)), len(example()))  # control

    def test_a_snapshot_names_no_season(self):
        """Catches a snapshot file read as if it were installed season data: only `--season NAME` names the
        season. Control: a JSON file that is not a snapshot is refused."""
        self.assertIsNone(load(str(self.snap())).name)
        other = self.folder / "other.json"
        other.write_text(json.dumps({"format": "something else", "rows": []}), encoding="utf-8")
        with self.assertRaisesRegex(snapshots.SnapshotError, "not a game_model snapshot"):
            load(str(other))

    def test_not_exported_to_season_files(self):
        """Catches snapshot helpers landing in every season file's namespace through `from game_model import *`."""
        import game_model
        for name in ("read_snapshot", "snapshot_text", "check_data_format", "answers", "score_logs"):
            self.assertNotIn(name, game_model.__all__)
        self.assertIn("load", game_model.__all__)  # control


if __name__ == "__main__":
    unittest.main()
