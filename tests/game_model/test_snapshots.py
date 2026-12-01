"""Snapshots (a season's rows as JSON, with a format marker and the model version: not a release, no approval),
the one model-version check that releases and snapshots share, and the release command's re-cut and summary."""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from game_model import *
from game_model import load
from game_model import release as release_module
from game_model import serial, snapshots
from game_model.catalog import MODEL_VERSION
from game_model.cli import Stop, run
from game_model.release import ReleaseError, make_release, read_release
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

    def test_other_version_refused(self):
        """Catches a snapshot read by a model of another version: refused, naming both versions. Control: its own
        version reads."""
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

    def test_one_format_check_for_releases_and_snapshots(self):
        """Catches the data-format rule written twice (it may change, and must change in one place): releases and
        snapshots both call serial.check_data_format, the same function. Control: with that function told to
        accept where each reader calls it, a release of another format reads."""
        self.assertIs(release_module.check_data_format, serial.check_data_format)
        self.assertIs(snapshots.check_data_format, serial.check_data_format)
        path = self.snap()
        rel = make_release(example(), name="ex", number=1, author="a", approved_by="b", issued=date(2000, 2, 1),
                           listed=[], folder=self.folder)
        with mock.patch.object(snapshots, "check_data_format", wraps=serial.check_data_format) as a:
            with mock.patch.object(release_module, "check_data_format", wraps=serial.check_data_format) as b:
                snapshots.read_snapshot(path)
                read_release(rel)
        self.assertEqual([c.args[1] for c in a.call_args_list + b.call_args_list], [V, V])
        body = json.loads(rel.read_text(encoding="utf-8"))
        body["release"]["model_version"] = V + 1
        rel.write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaises(ReleaseError):
            read_release(rel)
        with mock.patch.object(release_module, "check_data_format", return_value=None):
            self.assertEqual(read_release(rel)[0].model_version, V + 1)  # control: the one function decides

    def test_other_format_refused_with_the_remedy(self):
        """Catches data of another model format read, or refused without saying what to do (the owner's choice,
        2026-12-01: refuse and re-cut): a release or snapshot written in another format is refused, naming both
        formats and the remedy, re-cutting it from its season.py; the refusal is about the data, not a gate on
        the library. Control: data of this format loads."""
        snap = self.snap()
        rel = make_release(example(), name="ex", number=1, author="a", approved_by="b", issued=date(2000, 2, 1),
                           listed=[], folder=self.folder)
        for path, key, error, remedy in ((snap, None, snapshots.SnapshotError, "snapshot"),
                                         (rel, "release", ReleaseError, "release --recut")):
            body = json.loads(path.read_text(encoding="utf-8"))
            (body[key] if key else body)["model_version"] = V - 1
            other = self.folder / f"other-{path.name}"
            other.write_text(json.dumps(body), encoding="utf-8")
            with self.assertRaises(error) as caught:
                (snapshots.read_snapshot if key is None else read_release)(other)
            words = str(caught.exception)
            self.assertRegex(words, rf"model format {V - 1}\b.*model format {V}\b")
            self.assertIn("re-cut it from its season.py", words)
            self.assertIn(remedy, words)
            self.assertIn("data", words)
            self.assertNotIn("version gate", words)
        self.assertEqual(len(snapshots.read_snapshot(snap)), len(example()))  # control
        self.assertEqual(read_release(rel)[0].model_version, V)

    def test_a_snapshot_is_not_a_release(self):
        """Catches a snapshot taken for a release (it has no approval) or a release refused by `load`. Control: a
        release still loads, with its identity."""
        path = self.snap()
        with self.assertRaisesRegex(ReleaseError, "not a game_model release"):
            read_release(path)
        self.assertIsNone(load(str(path)).release)
        rel = make_release(example(), name="ex", number=1, author="a", approved_by="b", issued=date(2000, 2, 1),
                           listed=[], folder=self.folder)
        self.assertEqual(load(str(rel)).release.name, "ex@1")

    def test_not_exported_to_season_files(self):
        """Catches snapshot helpers landing in every season file's namespace through `from game_model import *`."""
        import game_model
        for name in ("read_snapshot", "snapshot_text", "check_data_format", "answers", "score_logs"):
            self.assertNotIn(name, game_model.__all__)
        self.assertIn("load", game_model.__all__)  # control


class ReleaseCommand(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def cli_release(self, *extra):
        return run(["release", "example", "--name", "ex", "--author", "tooling agent", "--out", str(self.folder),
                    "--issued", "2000-02-01", *extra])

    def test_recut_from_the_command_line(self):
        """Catches a re-cut that only Python can make (WP1 note 2): `release --recut` cuts the next number after a
        release of another model version, carrying its approval, and `changes` prints each release's summary.
        Control: a plain release with no approver is refused."""
        with mock.patch.object(release_module, "MODEL_VERSION", V - 1):
            self.cli_release("--number", "1", "--approved-by", "owner")
        self.cli_release("--number", "2", "--recut")
        meta = json.loads((self.folder / "ex@2.json").read_text(encoding="utf-8"))["release"]
        self.assertEqual((meta["recut_from"], meta["approved_by"]), (V - 1, "owner"))
        text = run(["changes", str(self.folder / "ex@2.json")])
        self.assertIn(f"ex@2: model version {V - 1} to {V}, no rule content changed", text)
        self.assertIn("ex@1: 0 changes listed", text)
        with self.assertRaisesRegex(Stop, "approver"):
            self.cli_release("--number", "3")


if __name__ == "__main__":
    unittest.main()
