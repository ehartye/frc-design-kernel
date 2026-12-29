"""Build, verify, and install decoupled season packs (`frc-design-kernel/season-pack@1`).

Each pack is a deterministic `.pack.zip` archive holding one season's `snapshot.json`, optional
`field/{cad,extracted,authored}.json`, and a SHA-256 `pack.json` manifest pinned to `MODEL_VERSION`
and `ANSWERS_VERSION`. Installed packs live under `<sys.prefix>/share/game_model/seasons/<name>/`
(or any directory listed in `FRC_SEASON_PACKS`).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sys
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from game_model.answers import ANSWERS_VERSION, answers
from game_model.catalog import MODEL_VERSION
from game_model.geometry_cli import geometry_report
from game_model.installed import SHARE_REL
from game_model.snapshots import read_snapshot

from .errors import DesignError

PACK_SCHEMA = "frc-design-kernel/season-pack@1"
INDEX_SCHEMA = "frc-design-kernel/season-pack-index@1"
PACK_FILES = ("snapshot.json", "field/cad.json", "field/extracted.json", "field/authored.json")
ZIP_TIMESTAMP = (2026, 1, 1, 0, 0, 0)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_rel(rel: str) -> Path:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or rel.startswith("/"):
        raise DesignError(rel, "escapes the season pack directory", "Use relative pack paths only")
    return p


def default_install_dir(prefix: Path | None = None) -> Path:
    """Default per-environment season-pack install root under sys.prefix."""
    return (prefix or Path(sys.prefix)).joinpath(*SHARE_REL)


def build_pack(season_dir: Path, out_dir: Path, season_name: str | None = None) -> dict[str, Any]:
    """Validate one season folder and write a deterministic `.pack.zip` archive into `out_dir`."""
    season_dir = Path(season_dir).resolve()
    snap_path = season_dir / "snapshot.json"
    if not snap_path.is_file():
        raise DesignError(str(season_dir), "contains no snapshot.json", "Point to a season folder holding snapshot.json")
    name = season_name or season_dir.name
    season = read_snapshot(snap_path)
    ans = answers(season)
    field_dir = season_dir / "field"
    if (field_dir / "extracted.json").is_file() or (field_dir / "authored.json").is_file():
        rep = geometry_report(season, str(field_dir))
        if rep is None or not rep["passed"]:
            probs = "; ".join(rep["problems"][:5]) if rep else "missing field geometry"
            raise DesignError(str(field_dir), f"field geometry checks failed: {probs}", "Fix field files before packing")

    payload: dict[str, bytes] = {}
    file_hashes: dict[str, str] = {}
    for rel in PACK_FILES:
        src = season_dir / rel
        if src.is_file():
            raw = src.read_bytes()
            payload[rel] = raw
            file_hashes[rel] = _sha256_bytes(raw)

    pack_doc: dict[str, Any] = {
        "schema": PACK_SCHEMA,
        "season": name,
        "gameName": ans.get("season", {}).get("game_name", name),
        "documents": ans.get("season", {}).get("documents", []),
        "modelVersion": MODEL_VERSION,
        "answersVersion": ANSWERS_VERSION,
        "files": file_hashes,
    }
    pack_bytes = (json.dumps(pack_doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    archive_name = f"{name}-model{MODEL_VERSION}.pack.zip"
    archive_path = out_dir / archive_name
    with ZipFile(archive_path, "w", compression=ZIP_DEFLATED, compresslevel=9) as zf:
        for arc_name, raw in [("pack.json", pack_bytes), *sorted(payload.items())]:
            info = ZipInfo(arc_name, date_time=ZIP_TIMESTAMP)
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, raw)

    return {
        "season": name,
        "gameName": pack_doc["gameName"],
        "documents": pack_doc["documents"],
        "modelVersion": MODEL_VERSION,
        "answersVersion": ANSWERS_VERSION,
        "archive": archive_name,
        "sha256": _sha256_file(archive_path),
        "sizeBytes": archive_path.stat().st_size,
        "files": file_hashes,
    }


def build_packs_from_dir(seasons_dir: Path, out_dir: Path, selected: list[str] | None = None) -> dict[str, Any]:
    """Build selected (or all) season packs under `seasons_dir` and write `index.json`."""
    seasons_dir = Path(seasons_dir).resolve()
    if selected:
        folders = [seasons_dir / s for s in selected]
    else:
        folders = sorted(p.parent for p in seasons_dir.glob("*/snapshot.json"))
    if not folders:
        raise DesignError(str(seasons_dir), "contains no season folders with snapshot.json", "Check --seasons-dir")
    entries = [build_pack(folder, out_dir) for folder in folders]
    index = {
        "schema": INDEX_SCHEMA,
        "modelVersion": MODEL_VERSION,
        "answersVersion": ANSWERS_VERSION,
        "packs": entries,
    }
    out_dir = Path(out_dir).resolve()
    (out_dir / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return index


def _read_pack_zip(source: Path, expected_sha256: str | None) -> tuple[dict[str, Any], dict[str, bytes]]:
    if expected_sha256 is not None:
        actual = _sha256_file(source).lower()
        if actual != expected_sha256.lower():
            raise DesignError(str(source), f"pack SHA-256 mismatch: expected {expected_sha256}, got {actual}", "Re-fetch or verify the season pack")
    with ZipFile(source, "r") as zf:
        if "pack.json" not in zf.namelist():
            raise DesignError(str(source), "archive has no pack.json", "Build the archive with `season-pack build`")
        pack_doc = json.loads(zf.read("pack.json").decode("utf-8"))
        files = {name: zf.read(name) for name in zf.namelist() if not name.endswith("/") and name != "pack.json"}
    return pack_doc, files


def _read_pack_dir(source: Path) -> tuple[dict[str, Any], dict[str, bytes]]:
    pack_path = source / "pack.json"
    if pack_path.is_file():
        pack_doc = json.loads(pack_path.read_text(encoding="utf-8"))
        files: dict[str, bytes] = {}
        for rel in pack_doc.get("files", {}):
            _safe_rel(rel)
            target = source / rel
            if not target.is_file():
                raise DesignError(str(source), f"missing listed pack file {rel}", "Restore or rebuild the season pack")
            files[rel] = target.read_bytes()
        return pack_doc, files
    snap_path = source / "snapshot.json"
    if not snap_path.is_file():
        raise DesignError(str(source), "contains neither pack.json nor snapshot.json", "Give a .pack.zip or season directory")
    season = read_snapshot(snap_path)
    ans = answers(season)
    files = {}
    hashes = {}
    for rel in PACK_FILES:
        src = source / rel
        if src.is_file():
            raw = src.read_bytes()
            files[rel] = raw
            hashes[rel] = _sha256_bytes(raw)
    pack_doc = {
        "schema": PACK_SCHEMA,
        "season": source.name,
        "gameName": ans.get("season", {}).get("game_name", source.name),
        "documents": ans.get("season", {}).get("documents", []),
        "modelVersion": MODEL_VERSION,
        "answersVersion": ANSWERS_VERSION,
        "files": hashes,
    }
    return pack_doc, files


def verify_pack_source(source: Path, expected_sha256: str | None = None) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Verify a `.pack.zip` or unpacked season-pack directory against digests and native contract versions."""
    source = Path(source).resolve()
    if source.is_file():
        pack_doc, files = _read_pack_zip(source, expected_sha256)
    elif source.is_dir():
        pack_doc, files = _read_pack_dir(source)
    else:
        raise DesignError(str(source), "season pack source does not exist", "Check the pack path")

    if pack_doc.get("schema") != PACK_SCHEMA:
        raise DesignError(str(source), f"unsupported pack schema {pack_doc.get('schema')!r}", f"Expected {PACK_SCHEMA}")
    if pack_doc.get("modelVersion") != MODEL_VERSION or pack_doc.get("answersVersion") != ANSWERS_VERSION:
        raise DesignError(
            str(source),
            f"pack contract (model={pack_doc.get('modelVersion')}, answers={pack_doc.get('answersVersion')}) "
            f"does not match this kernel (model={MODEL_VERSION}, answers={ANSWERS_VERSION})",
            "Install a season pack built for this kernel version",
        )
    declared = pack_doc.get("files")
    if not isinstance(declared, dict) or "snapshot.json" not in declared:
        raise DesignError(str(source), "pack.json files map must include snapshot.json", "Rebuild the season pack")
    for rel, expected in declared.items():
        _safe_rel(rel)
        if rel not in files:
            raise DesignError(str(source), f"missing pack member {rel}", "Rebuild the season pack")
        actual = _sha256_bytes(files[rel])
        if actual != str(expected).lower():
            raise DesignError(str(source), f"digest mismatch for {rel}: expected {expected}, got {actual}", "Re-fetch or rebuild the season pack")
    return pack_doc, files


def install_pack(source: Path, into: Path | None = None, expected_sha256: str | None = None) -> dict[str, Any]:
    """Verify and atomically install a season pack into `<into>/<season>/`."""
    pack_doc, files = verify_pack_source(source, expected_sha256)
    season_name = str(pack_doc["season"])
    _safe_rel(season_name)
    root = Path(into).resolve() if into else default_install_dir()
    root.mkdir(parents=True, exist_ok=True)
    target = root / season_name
    stage = root / f".pack-{season_name}-{os.getpid()}-{secrets.token_hex(4)}"
    stage.mkdir(parents=True, exist_ok=False)
    try:
        (stage / "pack.json").write_text(json.dumps(pack_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        for rel, raw in files.items():
            dst = stage / _safe_rel(rel)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(raw)
        if target.exists():
            shutil.rmtree(target)
        stage.rename(target)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return {
        "season": season_name,
        "directory": str(target),
        "modelVersion": pack_doc["modelVersion"],
        "answersVersion": pack_doc["answersVersion"],
        "files": pack_doc["files"],
    }


def verify_installed_packs(into: Path | None = None, selected: list[str] | None = None) -> list[dict[str, Any]]:
    """Verify every installed season pack under `into` (or selected season names)."""
    root = Path(into).resolve() if into else default_install_dir()
    if not root.is_dir():
        return []
    targets = [root / s for s in selected] if selected else sorted(p.parent for p in root.glob("*/snapshot.json"))
    results = []
    for folder in targets:
        pack_doc, _ = verify_pack_source(folder)
        results.append({
            "season": pack_doc["season"],
            "directory": str(folder),
            "modelVersion": pack_doc["modelVersion"],
            "answersVersion": pack_doc["answersVersion"],
            "ok": True,
        })
    return results
