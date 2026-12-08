"""Reproducible byte-for-byte wheel builds of the public game-model-evaluator package."""

import hashlib
import importlib.util
import os
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "js" / "referee" / "build_evaluator.py"


def _load_builder(script_path: Path):
    spec = importlib.util.spec_from_file_location("eval_builder_under_test", script_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class EvaluatorReproducibleBuildTests(unittest.TestCase):
    def test_two_isolated_checkouts_with_different_mtimes_produce_identical_wheel_bytes(self):
        """Catches non-deterministic timestamps, entry order, or metadata in the evaluator wheel."""
        with tempfile.TemporaryDirectory(prefix="eval-repro-") as tmp:
            base = Path(tmp)
            wheels: list[Path] = []
            for idx, mtime in enumerate((1700000000, 1750000000)):
                copy_root = base / f"checkout-{idx}"
                shutil.copytree(ROOT / "game_model", copy_root / "game_model",
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                shutil.copyfile(ROOT / "pyproject.toml", copy_root / "pyproject.toml")
                shutil.copyfile(ROOT / "LICENSE", copy_root / "LICENSE")
                (copy_root / "js" / "referee").mkdir(parents=True)
                shutil.copyfile(SCRIPT, copy_root / "js" / "referee" / "build_evaluator.py")
                for f in copy_root.rglob("*"):
                    if f.is_file():
                        os.utime(f, (mtime, mtime))
                out_dir = base / f"out-{idx}"
                mod = _load_builder(copy_root / "js" / "referee" / "build_evaluator.py")
                mod.build_wheel(out_dir)
                built = list(out_dir.glob("*.whl"))
                self.assertEqual(len(built), 1)
                wheels.append(built[0])

            b0, b1 = wheels[0].read_bytes(), wheels[1].read_bytes()
            self.assertEqual(
                hashlib.sha256(b0).hexdigest(),
                hashlib.sha256(b1).hexdigest(),
                "Two isolated evaluator builds produced different wheel bytes",
            )
            with zipfile.ZipFile(wheels[0], "r") as zf:
                names = zf.namelist()
                self.assertTrue(any(n.endswith("LICENSE") for n in names), "Bundled LICENSE missing")
                self.assertTrue(any(n.endswith("RECORD") for n in names), "Wheel RECORD missing")
                self.assertTrue(any(n == "game_model/meanings.json" for n in names))
