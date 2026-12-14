"""Season data belongs to the kernel (the owner's decision): each season's snapshot ships inside the installed package and
every command reads it with `--season NAME`; a snapshot is written only from a season `check` passes, and data of
another model format is refused with the remedy to regenerate it. The release machinery is gone."""

import importlib
import json
import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from game_model import NotStated, Season
from game_model import installed
from game_model.catalog import MODEL_VERSION
from game_model.cli import Stop, parser, run
from game_model.snapshots import snapshot_text

from .helpers import example, season_file
from .test_results_json import log_json
from .helpers import main_match

ROOT = Path(__file__).resolve().parents[2]
NAME = "0000"  # an invented season's folder name; real ones live under seasons/


def commands() -> dict:
    return next(a for a in parser()._actions if a.dest == "cmd").choices


class InstalledData(unittest.TestCase):
    """An invented season snapshot written into a temporary package-data location, read as installed data."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.package = f"seasons_under_test_{id(self)}"
        folder = Path(self.dir.name) / self.package
        (folder / NAME).mkdir(parents=True)
        (folder / "__init__.py").write_text('"""Invented season data for a test."""\n', encoding="utf-8")
        (folder / NAME / "snapshot.json").write_bytes(snapshot_text(example()).encode("utf-8"))
        sys.path.insert(0, self.dir.name)
        importlib.invalidate_caches()
        self.patch = mock.patch.object(installed, "SEASON_DATA", self.package)
        self.share_patch = mock.patch.object(installed, "SHARE_REL", ("__nonexistent_share__",))
        self.env_patch = mock.patch.dict(os.environ, {installed.PACKS_ENV: ""}, clear=False)
        self.patch.start()
        self.share_patch.start()
        self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop()
        self.share_patch.stop()
        self.patch.stop()
        sys.path.remove(self.dir.name)
        sys.modules.pop(self.package, None)
        self.dir.cleanup()

    def test_season_names_an_installed_snapshot(self):
        """Catches a command that cannot read the kernel's own season data: `--season NAME` reads the installed
        snapshot, and answers as the same season read from its file, naming the season besides what the season's
        own content identifies it by (its year and manuals). Control: a name that is not installed is refused,
        listing what is."""
        doc = json.loads(run(["answers", "--season", NAME, "--json"]))
        same = json.loads(run(["answers", "example", "--json"]))
        self.assertEqual(doc["identity"], {**same["identity"], "season": NAME})
        self.assertEqual(same["identity"]["season"], None)
        self.assertEqual({k: v for k, v in doc.items() if k != "identity"},
                         {k: v for k, v in same.items() if k != "identity"})
        self.assertEqual(run(["seasons"]).split(), [NAME])
        with self.assertRaisesRegex(Stop, rf"no season 9999 is installed.*{NAME}"):
            run(["check", "--season", "9999"])

    def test_every_season_command_takes_season(self):
        """Catches a command that takes a season FILE but not `--season` (each positional form: one argument after
        it, several words after it, an id after it). Control: a FILE and --season together are refused."""
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "log.json"
            log.write_text(json.dumps(log_json(main_match())), encoding="utf-8")
            self.assertIn("No cross-row problems", run(["check", "--season", NAME]))
            self.assertIn("ach.on-perch", run(["show", "--season", NAME, "ach.on-perch"]))
            self.assertIn("ach.on-perch", run(["find", "--season", NAME, "on", "perch"]))
            self.assertIn("ach.on-perch", run(["list", "--season", NAME, "--type", "Achievement"]))
            self.assertEqual(json.loads(run(["score", "--season", NAME, str(log), "--json"]))["readings"][0]["season"],
                             NAME)
            takes_file = sorted(n for n, p in commands().items() if any(a.dest == "file" for a in p._actions))
            for name in takes_file:
                self.assertIn("--season", commands()[name].format_help(), name)
            with self.assertRaises((Stop, SystemExit)):
                run(["check", "example", "--season", NAME])

    def test_other_format_refused_with_the_remedy(self):
        """Catches season data of another model format read, or refused without the remedy: regenerate it from
        season.py. Control: the installed snapshot of this format reads."""
        path = installed.data_root() / NAME / "snapshot.json"
        body = json.loads(path.read_text(encoding="utf-8"))
        body["model_version"] = MODEL_VERSION - 1
        Path(str(path)).write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaisesRegex(Stop, rf"model format {MODEL_VERSION - 1}\b.*regenerate it from season\.py"):
            run(["check", "--season", NAME])
        Path(str(path)).write_bytes(snapshot_text(example()).encode("utf-8"))
        self.assertIn("No cross-row problems", run(["check", "--season", NAME]))  # control


class SnapshotsAreCheckedData(unittest.TestCase):
    def test_snapshot_refuses_a_season_check_reports(self):
        """Catches a snapshot written from a season `check` reports (it took over the refusal releases made,
        criterion 4): the example less its NotStated perimeter is refused naming [needed]. Control: the example is
        written."""
        gone = Season([r for r in example() if not (isinstance(r, NotStated) and r.id == "notstated.perimeter")])
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(Stop, r"\[needed\]"):
                run(["snapshot", str(season_file(gone, d)), "--out", str(Path(d) / "out.json")])
            self.assertIn("wrote", run(["snapshot", "example", "--out", str(Path(d) / "ok.json")]))  # control


class ReleasesGone(unittest.TestCase):
    def test_release_machinery_is_gone(self):
        """Catches the release machinery left behind after the owner dropped it: no `release` or
        `changes` command, no release reader. Control: `snapshot` is still a command."""
        self.assertNotIn("release", commands())
        self.assertNotIn("changes", commands())
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module("game_model.release")
        self.assertIn("snapshot", commands())

    def test_release_types_are_gone_with_their_meanings(self):
        """Catches the release types (Release, Change, ChangeKind) kept, or their meanings kept without them: the
        owner allowed a meaning's removal together with its type. Control: a live type keeps its meanings."""
        import game_model
        from game_model.explain import ALL_TYPES
        meanings = json.loads((ROOT / "game_model" / "meanings.json").read_text(encoding="utf-8"))
        for name in ("Release", "Change", "ChangeKind"):
            self.assertNotIn(name, ALL_TYPES)
            self.assertFalse(hasattr(game_model, name), name)
            self.assertEqual([k for k in meanings if k == name or k.startswith(name + ".")], [], name)
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module("game_model.release_types")
        self.assertIn("Limit.most", meanings)  # control


class Packaging(unittest.TestCase):
    def test_core_package_excludes_bundled_seasons(self):
        """Catches bundled season data creeping back into the core wheel: pyproject lists every code package
        in frc_design_kernel and game_model, and excludes game_model_seasons (seasons install as decoupled packs)."""
        tool = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]
        self.assertNotIn(installed.SEASON_DATA, tool["packages"])
        self.assertNotIn(installed.SEASON_DATA, tool.get("package-dir", {}))
        self.assertNotIn(installed.SEASON_DATA, tool.get("package-data", {}))
        code = sorted(".".join(p.parent.relative_to(ROOT).parts) for top in ("frc_design_kernel", "game_model")
                      for p in (ROOT / top).rglob("__init__.py"))
        self.assertEqual(sorted(tool["packages"]), code)

    def test_season_packs_env_discovers_decoupled_packs(self):
        """Catches FRC_SEASON_PACKS failing to expose an unpacked season folder without bundling it in site-packages."""
        import os
        with tempfile.TemporaryDirectory() as d:
            pack = Path(d) / "custom-season"
            pack.mkdir()
            (pack / "snapshot.json").write_bytes(snapshot_text(example()).encode("utf-8"))
            with mock.patch.dict(os.environ, {installed.PACKS_ENV: d}):
                self.assertIn("custom-season", installed.names())
                loaded = installed.load_installed("custom-season")
                self.assertEqual(loaded.name, "custom-season")
            with mock.patch.dict(os.environ, {installed.PACKS_ENV: ""}):
                self.assertNotIn("custom-season", installed.names())  # control

    def test_license_is_an_spdx_string(self):
        """Catches the deprecated TOML-table license (a later setuptools stops building it): the project's
        license is an SPDX expression string, and the license file is named. Control: the file exists."""
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        self.assertEqual(project["license"], "MIT")
        self.assertEqual(project["license-files"], ["LICENSE"])
        self.assertTrue((ROOT / "LICENSE").is_file())

    def test_ci_runs_installed_seasons_from_another_folder(self):
        """Catches CI that never reads the installed season data from outside the checkout. Control: the steps
        before it (run from the checkout) do not, so the step is where it is read."""
        ci = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        at = ci.index("Run the installed copy from another folder")
        step = ci[at:]
        self.assertIn("python -m game_model seasons", step)
        self.assertIn("answers --season", step)
        self.assertNotIn("answers --season", ci[:at])  # control


if __name__ == "__main__":
    unittest.main()
