"""The real seasons under seasons/: each one's committed snapshot answers as its expected answers (answers.json, written
from the manual and reconciled against it), each snapshot is what its season.py writes today, and the installed copy
answers from the snapshot shipped with it. Seasons are found by folder, so no test names one."""

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from game_model import Season, load
from game_model.answers import answers
from game_model.batch import score_logs
from game_model.snapshots import read_snapshot, snapshot_text
from tests.game_model import geometry_yard as yard

ROOT = Path(__file__).resolve().parents[2]
SEASONS = ROOT / "seasons"
HELPERS = ROOT / "skills" / "season-rules-breakdown" / "references"
IGNORED = ("trace", "manual")
"""Keys the comparison drops: `trace` (the command's row ids, labels and sources) and `manual` (the expected answers'
page and line citations). Everything else is compared exactly, but for field.geometry (GEOMETRY)."""
GEOMETRY = ("field", "geometry")
"""The answer the comparison leaves out at the top: the field geometry, which answers.json does not hold (it is
written from the manual; the geometry is checked by `geometry` instead)."""


def comparable(doc: object, top: bool = True) -> object:
    """An answers document without the keys that cite where an answer came from (IGNORED), at every depth, and
    without field.geometry."""
    if isinstance(doc, dict):
        out = {k: comparable(v, False) for k, v in doc.items() if k not in IGNORED}
        if top and isinstance(out.get(GEOMETRY[0]), dict):
            out[GEOMETRY[0]] = {k: v for k, v in out[GEOMETRY[0]].items() if k != GEOMETRY[1]}
        return out
    if isinstance(doc, list):
        return [comparable(v, False) for v in doc]
    return doc


def differences(expected: object, got: object, path: str = "") -> list[str]:
    """Where two answers documents differ (IGNORED keys dropped), as paths; empty when they are equal."""
    expected, got = comparable(expected, not path), comparable(got, not path)
    if isinstance(expected, dict) and isinstance(got, dict):
        return [p for k in sorted(set(expected) | set(got), key=str)
                for p in (differences(expected[k], got[k], f"{path}.{k}") if k in expected and k in got
                          else [f"{path}.{k}"])]
    if isinstance(expected, list) and isinstance(got, list) and len(expected) == len(got):
        return [p for i, (e, g) in enumerate(zip(expected, got)) for p in differences(e, g, f"{path}[{i}]")]
    return [] if expected == got else [path or "."]


def season_folders() -> list[Path]:
    """Every season folder: one that holds a season's source (season/season.py)."""
    return sorted(p.parents[1] for p in SEASONS.glob("*/season/season.py"))


def with_manual() -> list[Path]:
    """The season folders whose converted manual is present (git ignores it, so CI has none)."""
    return [f for f in season_folders() if (f / "manual" / "manual.md").is_file()]


def from_source(folder: Path) -> Season:
    """A season loaded from its season.py, with the method's statement helpers on the path as each season needs."""
    sys.path.insert(0, str(HELPERS))
    try:
        return load(str(folder / "season" / "season.py"))
    finally:
        sys.path.remove(str(HELPERS))


def expected(folder: Path) -> dict:
    return json.loads((folder / "answers.json").read_text(encoding="utf-8"))


class ExpectedAnswers(unittest.TestCase):
    """Criterion 2: each season's committed snapshot answers as its expected answers."""

    def test_every_season_has_a_snapshot_and_expected_answers(self):
        """Catches a season left out of the comparison, so a loop over the seasons could pass with none checked:
        every season folder holds a snapshot and an expected answers file. Control: there is a season folder."""
        folders = season_folders()
        self.assertTrue(folders)  # control: the comparison has seasons to run on
        self.assertEqual([f.name for f in folders if not (f / "snapshot.json").is_file()], [])
        self.assertEqual([f.name for f in folders if not (f / "answers.json").is_file()], [])

    def test_each_snapshot_answers_as_expected(self):
        """Catches a season whose data answers differently from what its manual says (a wrong row, a wrong
        selection in the answers code, or a snapshot not regenerated): the answers from each committed snapshot
        equal its answers.json, `trace` and `manual` dropped. Control: a copy of answers.json with one value
        changed is reported."""
        checked = []
        for folder in season_folders():
            if not (folder / "snapshot.json").is_file():
                continue
            with self.subTest(season=folder.name):
                got = answers(read_snapshot(folder / "snapshot.json"))
                self.assertEqual(differences(expected(folder), got), [])
                checked.append(folder.name)
        self.assertTrue(checked)
        folder = SEASONS / checked[0]
        changed = copy.deepcopy(expected(folder))
        changed["clock"]["match_end"]["num"] += 1
        self.assertEqual(differences(changed, answers(read_snapshot(folder / "snapshot.json"))),
                         [".clock.match_end.num"])  # control

    def test_comparison_drops_only_citations(self):
        """Catches a comparison that ignores more than the citation keys (a looser check would let a wrong answer
        through): `trace` and `manual` are dropped at any depth, nothing else. Control: a changed `shown` and a
        changed not-stated reason are each reported."""
        doc = {"a": {"shown": "in", "manual": [{"page": 1}]}, "b": [{"not_stated": "none", "trace": {"rows": []}}]}
        self.assertEqual(differences(doc, {"a": {"shown": "in"}, "b": [{"not_stated": "none"}]}), [])
        self.assertEqual(differences(doc, {"a": {"shown": "ft"}, "b": [{"not_stated": "none"}]}), [".a.shown"])
        self.assertEqual(differences(doc, {"a": {"shown": "in"}, "b": [{"not_stated": "other"}]}),
                         [".b[0].not_stated"])

    def test_comparison_leaves_out_only_the_field_geometry(self):
        """Catches the expected answers compared with the field geometry (answers.json is written from the manual
        and holds none, so every season with field files would differ), or a comparison that drops more of the
        field family: field.geometry is left out, at the top only. Control: a changed field.things is reported, and
        so is a geometry key anywhere else, even under another "field"."""
        doc = {"field": {"things": [1], "geometry": {"not_stated": "no field geometry for this season yet"}}}
        self.assertEqual(differences(doc, {"field": {"things": [1], "geometry": {"items": []}}}), [])
        self.assertEqual(differences(doc, {"field": {"things": [1]}}), [])
        self.assertEqual(differences(doc, {"field": {"things": [2]}}), [".field.things[0]"])  # control
        self.assertEqual(differences({"a": {"geometry": 1}}, {"a": {"geometry": 2}}), [".a.geometry"])  # control
        self.assertEqual(differences({"a": {"field": {"geometry": 1}}}, {"a": {"field": {"geometry": 2}}}),
                         [".a.field.geometry"])  # control


def case_points(season: Season, case: dict) -> list[dict]:
    """A scoring case's match points per alliance, one dict per reading of an open dispute (or the error)."""
    result = score_logs(season, [case["log"]])[0]
    if "error" in result:
        return [{"error": result["error"]}]
    return [{a: x["match_points"]["si"] if x["match_points"] else None for a, x in r["alliances"].items()}
            for r in result["readings"]]


class ScoringCases(unittest.TestCase):
    """Each season's committed scoring cases (score-cases.json, written from the manual: a log and the match points
    the manual's tables give it) score as written. The cases name the season's rows, so they live with it."""

    def test_each_case_scores_as_the_manual_says(self):
        """Catches a season or scorer that pays a log other than its manual does, such as a ceiling of one piece in
        each copy of a target that a season leaves out (two pieces in one copy paid twice): every case's match points,
        under every reading, equal what the case says. Control: a case whose expected points are changed is
        reported."""
        checked = []
        for folder in season_folders():
            if not (folder / "score-cases.json").is_file():
                continue
            season = read_snapshot(folder / "snapshot.json")
            for case in json.loads((folder / "score-cases.json").read_text(encoding="utf-8"))["cases"]:
                with self.subTest(season=folder.name, case=case["case"]):
                    want = {a: float(n) for a, n in case["match_points"].items()}
                    got = case_points(season, case)
                    self.assertTrue(got)
                    self.assertEqual(got, [want] * len(got))
                    checked.append(case)
        self.assertTrue(checked)
        case, folder = checked[0], next(f for f in season_folders() if (f / "score-cases.json").is_file())
        got = case_points(read_snapshot(folder / "snapshot.json"), case)
        wrong = {a: float(n) + 1 for a, n in case["match_points"].items()}
        self.assertNotEqual(got, [wrong] * len(got))  # control


class SnapshotsStayTrue(unittest.TestCase):
    """Criterion 11: with the manuals present, each committed snapshot is what its season.py writes today."""

    def test_snapshot_is_regenerated_from_its_source(self):
        """Catches a season.py changed without regenerating its snapshot (the installed data would answer from
        old rows): with the manual present, the snapshot written from season.py equals the committed bytes, and
        the snapshot's answers equal the source's (a snapshot lists rows in another order). Skipped where no
        manual is present (CI). Control: the source with one row left out writes other bytes."""
        present = with_manual()
        if not present:
            self.skipTest("no converted manuals here")
        for folder in present:
            with self.subTest(season=folder.name):
                season = from_source(folder)
                self.assertNotEqual(snapshot_text(Season(list(season)[:-1])), snapshot_text(season))  # control
                self.assertTrue((folder / "snapshot.json").is_file())
                committed = (folder / "snapshot.json").read_bytes()
                self.assertEqual(snapshot_text(season).encode("utf-8"), committed)
                self.assertEqual(answers(read_snapshot(folder / "snapshot.json")), answers(season))


class CommittedFieldGeometry(unittest.TestCase):
    """H1-14: each committed season's field geometry passes `geometry` against its committed snapshot."""

    def test_each_season_with_field_files_passes_geometry(self):
        """Catches committed field geometry that no longer fits its season (a row renamed, a snapshot regenerated
        with other identity, a size or a Location changed, a check tightened): every season folder with a field
        folder passes every check from its snapshot, and its problems are listed when it does not. Control: the
        same geometry turned half way round fails the orientation check."""
        from game_model.geometry import GeometryError, half_turn, season_geometry
        from game_model.geometry_checks import check_geometry
        from game_model.geometry_cli import geometry_report
        folders = [f for f in season_folders() if (f / "field").is_dir()]
        if not folders:
            self.skipTest("no season has field files")
        for folder in folders:
            with self.subTest(season=folder.name):
                season = read_snapshot(folder / "snapshot.json")
                try:
                    report = geometry_report(season)
                except GeometryError as e:
                    self.fail(f"the field files cannot be read: {e}")
                self.assertIsNotNone(report, "the field folder holds neither file")
                self.assertEqual(report["problems"], [])
                turned = check_geometry(season, half_turn(season_geometry(season)))  # control
                self.assertTrue(turned["checks"]["orientation"]["problems"])


class InstalledCopy(unittest.TestCase):
    """Criterion 10 with real data: the kernel installed into a temporary folder answers a real season from the
    snapshot shipped with it, from a folder outside the checkout."""

    def test_installed_copy_answers_a_real_season(self):
        """Catches season data that does not reach an installed copy (left out of the package, or read from the
        checkout instead): `pip install` of a copy of the sources into a temporary target, then `answers --season
        NAME --json` run from another folder with only that target on the path, equals what the committed snapshot
        answers in the checkout (whether those answers are right is ExpectedAnswers' question, not this one's), with
        field.geometry left out (the checkout's snapshot finds the same field folder, but whether it is shipped is
        the next question). A season's field files ship with it (`*/field/*.json`): an invented season added to the
        copy, with its field folder, passes `geometry --season` from the installed copy, where a copy of it without
        field files ends with status 2. Control: a season that is not installed is refused, naming the installed
        ones."""
        import tomllib

        names = [f.name for f in season_folders() if (f / "snapshot.json").is_file()]
        self.assertTrue(names)
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        declared_pkgs = set(pyproject["tool"]["setuptools"]["packages"])
        self.assertNotIn("game_model_seasons", declared_pkgs)
        with tempfile.TemporaryDirectory() as d:
            site, elsewhere, packs_src, packs_out, installed_packs = (
                Path(d) / "site", Path(d) / "elsewhere",
                Path(d) / "packs_src", Path(d) / "packs_out", Path(d) / "installed_packs",
            )
            elsewhere.mkdir()
            site.mkdir()
            for top in ("frc_design_kernel", "game_model"):
                self.assertIn(top, declared_pkgs)
                shutil.copytree(ROOT / top, site / top, ignore=shutil.ignore_patterns("__pycache__"))
            bare_env = {**os.environ, "PYTHONPATH": str(site), "PYTHONIOENCODING": "utf-8", "FRC_SEASON_PACKS": ""}

            # Control: core packages alone expose no bundled seasons.
            bare_list = subprocess.run([sys.executable, "-m", "game_model", "seasons"], cwd=elsewhere,
                                       env=bare_env, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(bare_list.returncode, 0, bare_list.stderr)
            self.assertNotIn("game_model_seasons", [p.name for p in site.iterdir()])

            # Build and install decoupled season packs (real + invented yard/yard-bare).
            shutil.copytree(SEASONS, packs_src, ignore=shutil.ignore_patterns("__pycache__", "manual"))
            yard.write_season(packs_src)
            shutil.copytree(packs_src / "yard", packs_src / "yard-bare", ignore=shutil.ignore_patterns("field"))
            built = subprocess.run(
                [sys.executable, "-m", "frc_design_kernel", "season-pack", "build",
                 "--seasons-dir", str(packs_src), "--out", str(packs_out)],
                cwd=elsewhere, env=bare_env, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(built.returncode, 0, built.stderr)
            for archive in sorted(packs_out.glob("*.pack.zip")):
                inst = subprocess.run(
                    [sys.executable, "-m", "frc_design_kernel", "season-pack", "install",
                     str(archive), "--into", str(installed_packs)],
                    cwd=elsewhere, env=bare_env, capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(inst.returncode, 0, inst.stderr)

            env = {**bare_env, "FRC_SEASON_PACKS": str(installed_packs)}
            check_script = (
                "import json, subprocess, sys\n"
                "def cli(*args):\n"
                "    return subprocess.run([sys.executable, '-m', 'game_model', *args], capture_output=True, text=True, encoding='utf-8')\n"
                "listed = cli('seasons')\n"
                "shipped = cli('geometry', '--season', 'yard', '--json')\n"
                "bare = cli('geometry', '--season', 'yard-bare')\n"
                f"done = cli('answers', '--season', {names[0]!r}, '--json')\n"
                "refused = cli('answers', '--season', 'no-such-season', '--json')\n"
                "print(json.dumps({\n"
                "  'listed': listed.stdout.split(), 'listed_rc': listed.returncode,\n"
                "  'shipped_rc': shipped.returncode, 'shipped': json.loads(shipped.stdout),\n"
                "  'bare_rc': bare.returncode, 'bare_err': bare.stderr.strip(),\n"
                "  'done_rc': done.returncode, 'done': json.loads(done.stdout),\n"
                "  'refused_rc': refused.returncode, 'refused_msg': refused.stderr + refused.stdout,\n"
                "}))\n"
            )
            # Run all isolated checks from elsewhere via a single launcher process.
            run_out = subprocess.run([sys.executable, "-c", check_script], cwd=elsewhere, env=env,
                                     capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run_out.returncode, 0, run_out.stderr)
            payload = json.loads(run_out.stdout)
            for expected_name in [*names, "yard", "yard-bare"]:
                self.assertIn(expected_name, payload["listed"])
            self.assertEqual(payload["shipped_rc"], 0)
            self.assertTrue(payload["shipped"]["passed"])
            self.assertEqual((payload["bare_rc"], payload["bare_err"]), (2, "no field geometry for this season yet"))
            self.assertEqual(payload["done_rc"], 0)
            got = payload["done"]
            here = answers(read_snapshot(SEASONS / names[0] / "snapshot.json"))
            self.assertEqual(got["identity"], {**here["identity"], "season": names[0]})
            self.assertEqual(differences({**here, "identity": got["identity"]}, got), [])
            self.assertNotEqual(payload["refused_rc"], 0)  # control
            self.assertIn(names[0], payload["refused_msg"])


if __name__ == "__main__":
    unittest.main()
