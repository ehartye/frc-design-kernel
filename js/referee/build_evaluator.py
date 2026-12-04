"""Build a standalone wheel of the kernel's own game model evaluator."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def recipe() -> str:
    """Use the kernel's build backend, version, Python requirement, and license."""
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    build, project = config["build-system"], config["project"]
    return f"""[build-system]
requires = {json.dumps(build["requires"])}
build-backend = {json.dumps(build["build-backend"])}

[project]
name = "game-model-evaluator"
version = {json.dumps(project["version"])}
description = "Evaluate a game's rules and referee recorded observations"
requires-python = {json.dumps(project["requires-python"])}
license = {json.dumps(project["license"])}
license-files = ["LICENSE"]

[tool.setuptools]
packages = ["game_model"]
include-package-data = false

[tool.setuptools.package-data]
game_model = ["meanings.json"]
"""


def build_wheel(out: Path) -> None:
    """Stage only the evaluator sources and build a standard wheel with pip."""
    with tempfile.TemporaryDirectory(prefix="game-model-evaluator-") as folder:
        stage = Path(folder)
        model = stage / "game_model"
        model.mkdir()
        source = ROOT / "game_model"
        for path in sorted(source.glob("*.py")):
            shutil.copyfile(path, model / path.name)
        shutil.copyfile(source / "meanings.json", model / "meanings.json")
        shutil.copyfile(ROOT / "LICENSE", stage / "LICENSE")
        (stage / "pyproject.toml").write_text(recipe(), encoding="utf-8")
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--wheel-dir", str(out.resolve()), "."],
                       cwd=stage, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="directory for the evaluator wheel")
    build_wheel(parser.parse_args().out)
