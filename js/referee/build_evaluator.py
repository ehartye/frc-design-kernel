"""Build a standalone wheel of the kernel's own game model evaluator."""

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WHEEL_EPOCH = "1577836800"
ZIP_TIMESTAMP = (2020, 1, 1, 0, 0, 0)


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


def _canonicalize_wheel(wheel_path: Path) -> None:
    """Rewrite a wheel archive with deterministic member order, timestamps, permissions, and RECORD."""
    entries: dict[str, bytes] = {}
    record_name: str | None = None
    with zipfile.ZipFile(wheel_path, "r") as zin:
        for info in zin.infolist():
            if info.is_dir():
                continue
            if info.filename.endswith(".dist-info/RECORD"):
                record_name = info.filename
            else:
                entries[info.filename] = zin.read(info.filename)
    ordered = sorted(entries)
    tmp_path = wheel_path.with_suffix(".whl.tmp")
    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zout:
        record_lines: list[str] = []
        for name in ordered:
            data = entries[name]
            zi = zipfile.ZipInfo(filename=name, date_time=ZIP_TIMESTAMP)
            zi.create_system = 3
            zi.external_attr = 0o100644 << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, data)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
            record_lines.append(f"{name},sha256={digest},{len(data)}\n")
        if record_name is not None:
            record_lines.append(f"{record_name},,\n")
            zi = zipfile.ZipInfo(filename=record_name, date_time=ZIP_TIMESTAMP)
            zi.create_system = 3
            zi.external_attr = 0o100644 << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, "".join(record_lines).encode("utf-8"))
    tmp_path.replace(wheel_path)


def build_wheel(out: Path) -> None:
    """Stage only the evaluator sources and build a standard wheel with pip."""
    out.mkdir(parents=True, exist_ok=True)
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
        env = {**os.environ, "SOURCE_DATE_EPOCH": WHEEL_EPOCH}
        before = set(out.glob("*.whl"))
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--wheel-dir", str(out.resolve()), "."],
                       cwd=stage, env=env, check=True)
        for wheel_path in sorted(set(out.glob("*.whl")) - before) or sorted(out.glob("game_model_evaluator-*.whl")):
            _canonicalize_wheel(wheel_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="directory for the evaluator wheel")
    build_wheel(parser.parse_args().out)
