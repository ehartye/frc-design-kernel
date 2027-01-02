"""Tests for season simulation compatibility auditing across 8 domains and CLI flags.

Every test docstring names the failure it catches and includes a control proving the check can fail.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
import unittest

from game_model.field import Piece, Thing
from game_model.geometry import read_geometry
from game_model.pieces import Supply
from game_model.season import load_season_file
from game_model.snapshots import read_snapshot
from game_model.vocab import Belonging, Choice, ThingKind

from frc_design_kernel.cli import main as cli_main
from frc_design_kernel.trials.season_compatibility import (
    SCHEMA,
    check_season_simulation_compatibility,
    run_cli,
)

ROOT = Path(__file__).resolve().parent.parent
SEASONS_DIR = ROOT / "seasons"
EXPECTED_DOMAINS = (
    "pieceGeometry",
    "suppliesAndPreloads",
    "scoringAndRankingPoints",
    "matchStartPoses",
    "endgameAndAutoAwards",
    "phaseAndStoreWindows",
    "soloAuditSanity",
    "kinematicSmoke",
)


class SeasonCompatibilityTests(unittest.TestCase):
    def test_example_season_audits_cleanly_with_all_eight_domains(self) -> None:
        """Catches schema drift or crashes when auditing the synthetic example season."""
        example = load_season_file(ROOT / "game_model" / "example_season.py")
        rep = check_season_simulation_compatibility(example, field=None, run_smoke=False, season_name="example")
        self.assertEqual(rep["schema"], SCHEMA)
        self.assertEqual(tuple(rep["domains"].keys()), EXPECTED_DOMAINS)
        self.assertIn(rep["status"], ("pass", "warn"))
        self.assertTrue(rep["compatible"])
        self.assertEqual(rep["domains"]["pieceGeometry"]["status"], "pass")
        self.assertEqual(rep["domains"]["kinematicSmoke"]["status"], "skip")

    def test_all_committed_seasons_audit_without_errors_and_core_seasons_pass(self) -> None:
        """Catches unhandled exceptions or regressions across every committed season snapshot."""
        snap_paths = sorted(SEASONS_DIR.glob("*/snapshot.json"))
        self.assertGreaterEqual(len(snap_paths), 10)
        for sp in snap_paths:
            yr = sp.parent.name
            s = read_snapshot(sp)
            fdir = sp.parent / "field"
            f = read_geometry(fdir) if (fdir / "extracted.json").is_file() or (fdir / "authored.json").is_file() else None
            rep = check_season_simulation_compatibility(s, f, run_smoke=(yr == "2019"), season_name=yr)
            self.assertEqual(rep["schema"], SCHEMA, yr)
            self.assertEqual(tuple(rep["domains"].keys()), EXPECTED_DOMAINS, yr)
            self.assertIn(rep["status"], ("pass", "warn", "fail"), yr)
            if yr in ("2014", "2015", "2018", "2019", "2026"):
                self.assertEqual(rep["status"], "pass", f"{yr}: {rep['blockingIssues']} {rep['warnings']}")
                self.assertTrue(rep["compatible"], yr)
                self.assertTrue(rep["strictReady"], yr)
            elif yr == "2022":
                # Optional least=0 TEAMS_CHOOSE remainder stays visible as a warning (compatible=True).
                self.assertTrue(rep["compatible"], f"2022: {rep['blockingIssues']}")
                self.assertEqual(rep["status"], "warn")
                self.assertTrue(any(w["code"] == "optional_supply_remainder" for w in rep["warnings"]))
            else:
                self.assertTrue(rep["compatible"], f"{yr}: {rep['blockingIssues']}")

    def test_negative_control_missing_dimensions_and_unmapped_supply_fail(self) -> None:
        """Catches false-pass compatibility reports when a season has invalid pieces or unmapped supplies."""
        from game_model.quantities import Count
        from game_model.season import Season

        base = load_season_file(ROOT / "game_model" / "example_season.py")
        from dataclasses import replace as dc_replace
        bad_piece = next(iter(base.of_type(Piece)))
        template_sup = next(iter(base.of_type(Supply)))
        phantom_thing = Thing(
            id="thing.phantom-holder", label="phantom", sources=bad_piece.sources,
            term="phantom", kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.SHARED,
            copies=Count(1), part_of=(),
        )
        bad_sup = dc_replace(
            template_sup,
            id="sup.phantom-unmapped", label="unmapped",
            piece=bad_piece, at=phantom_thing, whose=Belonging.EACH_ALLIANCE,
            chosen=Choice.FIXED, least=Count(2), most=Count(2),
        )
        bad_season = Season(list(base.rows.values()) + [phantom_thing, bad_sup])
        empty_field = SimpleNamespace(items=(), boundary=((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0)))
        rep = check_season_simulation_compatibility(bad_season, empty_field, run_smoke=False, season_name="bad")
        self.assertFalse(rep["compatible"])
        self.assertEqual(rep["status"], "fail")
        codes = {b["code"] for b in rep["blockingIssues"]}
        self.assertIn("unmapped_supply", codes)

        # Piece-less control fails pieceGeometry.
        empty_season = Season([])
        rep_empty = check_season_simulation_compatibility(empty_season, None, run_smoke=False, season_name="empty")
        self.assertFalse(rep_empty["compatible"])
        self.assertEqual(rep_empty["domains"]["pieceGeometry"]["status"], "fail")

    def test_cli_json_flags_and_exit_codes(self) -> None:
        """Catches broken CLI wiring, JSON schema serialization errors, or wrong exit codes."""
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = run_cli([str(SEASONS_DIR / "2019" / "snapshot.json"), "--no-smoke", "--json", "--strict"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["schema"], SCHEMA)
        self.assertTrue(payload["compatible"])
        self.assertTrue(payload["strictReady"])

        # Top-level cli.py subcommand parity check.
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = cli_main(["season-compat", str(SEASONS_DIR / "2019" / "snapshot.json"), "--no-smoke", "--json"])
        self.assertEqual(rc2, 0)
        self.assertEqual(json.loads(buf2.getvalue())["season"], "2019")

        # Strict mode control: warning-only season (2025) exits 0 normally and 1 under --strict.
        buf_norm = io.StringIO()
        with redirect_stdout(buf_norm):
            rc_norm = run_cli([str(SEASONS_DIR / "2025" / "snapshot.json"), "--no-smoke"])
        self.assertEqual(rc_norm, 0)
        buf_strict = io.StringIO()
        with redirect_stdout(buf_strict):
            rc_strict = run_cli([str(SEASONS_DIR / "2025" / "snapshot.json"), "--no-smoke", "--strict"])
        self.assertEqual(rc_strict, 1)

        # Missing snapshot returns exit code 2.
        rc_missing = run_cli([str(SEASONS_DIR / "does-not-exist" / "snapshot.json")])
        self.assertEqual(rc_missing, 2)

    def test_installed_season_resolves_field_outside_checkout_cwd(self) -> None:
        """Catches _load_season_and_field ignoring season.field when invoked outside the repo checkout."""
        import os
        import tempfile

        old_cwd = os.getcwd()
        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                with redirect_stdout(buf):
                    rc = run_cli(["2019", "--no-smoke", "--json", "--strict"])
            finally:
                os.chdir(old_cwd)
        self.assertEqual(rc, 0, buf.getvalue())
        payload = json.loads(buf.getvalue())
        self.assertTrue(payload["compatible"])
        self.assertTrue(payload["strictReady"])
        self.assertEqual(payload["warnings"], [])
        self.assertGreater(payload["domains"]["scoringAndRankingPoints"]["details"]["targetsBlue"], 0)


if __name__ == "__main__":
    unittest.main()
