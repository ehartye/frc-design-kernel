"""Local SHA-verified STEP CAD hydration into decimated 3D visual meshes and optional `extracted.json`.

Reads a season's `cad.json`, downloads (or reads `--cad-file`) FIRST's `.zip` or `.step` archive into a
local cache (`~/.cache/frc-design-kernel/field-cache/<sha256>/<cad.file>`), verifies `cad.sha256` on the extracted STEP
file before `cadquery-ocp` touches it, and emits `.glb` / `.obj` meshes in the `game_model` field frame.
"""

from __future__ import annotations

import fnmatch
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any, Callable
import urllib.request
from zipfile import ZipFile, is_zipfile

from game_model.installed import load_installed

from ..errors import DesignError
from ..kernel import footprint, mesh
from . import field_geometry, field_map
from .mesh_export import read_glb_asset_extras, write_glb, write_obj

VISUAL_SCHEMA = "frc-design-kernel/field-visual-assets@1"
COLOR_SCHEMA = 1
CACHE_ENV = "FRC_FIELD_CACHE"
NOTICE = "Derived locally from publisher STEP CAD; do not commit raw or tessellated third-party field CAD to public repositories."


def default_cache_dir() -> Path:
    """Local private cache directory for downloaded STEP archives."""
    env_dir = os.environ.get(CACHE_ENV, "").strip()
    return Path(env_dir) if env_dir else Path.home() / ".cache" / "frc-design-kernel" / "field-cache"


def resolve_map_path(map_path: Path | None, season_name: str | None) -> Path:
    """Resolve `cad.json` from an explicit `--map` path or an installed `--season` pack."""
    if map_path is not None:
        p = Path(map_path).resolve()
        if not p.is_file():
            raise DesignError(str(p), "field CAD map does not exist", "Check --map")
        return p
    if not season_name:
        raise DesignError("field-assets", "give --map PATH or --season NAME", "Supply one of --map or --season")
    season = load_installed(season_name)
    field_dir = getattr(season, "field", None)
    if field_dir is None:
        raise DesignError(season_name, "season has no field folder", "Install a season pack containing field/cad.json")
    cad_map = Path(str(field_dir)) / "cad.json"
    if not cad_map.is_file():
        raise DesignError(str(cad_map), "season pack contains no field/cad.json", "Supply --map directly")
    return cad_map


def _default_download(url: str, dst: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "frc-design-kernel/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp, dst.open("wb") as out:
        shutil.copyfileobj(resp, out, length=1 << 20)


def _extract_step_from_zip(zip_path: Path, expected_file: str, tmp_dir: Path) -> Path:
    wanted = expected_file.replace("\\", "/").lstrip("/")
    wanted_base = Path(wanted).name.lower()
    with ZipFile(zip_path, "r") as zf:
        members = [m for m in zf.namelist() if not m.endswith("/")]
        match = next((m for m in members if m.replace("\\", "/").lstrip("/") == wanted), None)
        if match is None:
            match = next((m for m in members if Path(m).name.lower() == wanted_base), None)
        if match is None:
            raise DesignError(str(zip_path), f"archive does not contain STEP member {expected_file!r}", "Check cad.file in cad.json")
        out_step = tmp_dir / Path(wanted).name
        with zf.open(match, "r") as src, out_step.open("wb") as dst:
            shutil.copyfileobj(src, dst, length=1 << 20)
        return out_step


def ensure_cached_step(
    cad_info: dict[str, Any],
    cache_dir: Path,
    cad_file_override: Path | None = None,
    downloader: Callable[[str, Path], None] | None = None,
) -> tuple[Path, bool]:
    """Return `(step_path, cache_hit)` after strictly verifying `cad.sha256` on the STEP file."""
    expected_sha = str(cad_info["sha256"]).lower()
    step_name = Path(str(cad_info["file"])).name
    target_dir = Path(cache_dir).resolve() / expected_sha
    target_step = target_dir / step_name
    if target_step.is_file() and field_geometry.digest(target_step).lower() == expected_sha:
        return target_step, True

    target_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".hydrate-", dir=target_dir) as tmp_raw:
        tmp = Path(tmp_raw)
        if cad_file_override is not None:
            src_override = Path(cad_file_override).resolve()
            if not src_override.is_file():
                raise DesignError(str(src_override), "supplied --cad-file does not exist", "Check --cad-file")
            raw_path = tmp / src_override.name
            shutil.copy2(src_override, raw_path)
        else:
            raw_path = tmp / (Path(str(cad_info["url"]).split("?", 1)[0]).name or step_name)
            (downloader or _default_download)(str(cad_info["url"]), raw_path)

        step_path = _extract_step_from_zip(raw_path, str(cad_info["file"]), tmp) if is_zipfile(raw_path) else raw_path
        actual_sha = field_geometry.digest(step_path).lower()
        if actual_sha != expected_sha:
            raise DesignError(
                "cad.sha256",
                f"STEP digest mismatch: expected {expected_sha}, got {actual_sha}",
                "Verify cad.url / --cad-file matches cad.sha256 in cad.json",
            )
        shutil.copy2(step_path, target_step)
    return target_step, False


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9._-]+", "-", text.lower()).strip("-") or "item"


def _matches_filter(item: dict[str, Any], patterns: list[str] | None) -> bool:
    if not patterns:
        return True
    label = f"{item['of']} {item['alliance']} {item['copy']}"
    return any(fnmatch.fnmatch(label, p) or fnmatch.fnmatch(item["of"], p) for p in patterns)


def _colored_solids_for_config(how: dict[str, Any], parts: dict[str, Any], where: str) -> list[tuple[Any, tuple[float, float, float] | None]]:
    selectors = how["listed"] if "listed" in how else [how["grouped"]]
    chosen_names: list[str] = []
    seen: set[str] = set()
    for idx, sel in enumerate(selectors):
        kept, _ = field_geometry.select(sel, parts, f"{where}.pieces[{idx}]" if "listed" in how else where)
        for name in kept:
            if name not in seen:
                seen.add(name)
                chosen_names.append(name)
    out: list[tuple[Any, tuple[float, float, float] | None]] = []
    for name in chosen_names:
        part = parts[name]
        if hasattr(part, "colored_solids"):
            out.extend(part.colored_solids())
        else:
            out.extend((solid, None) for solid in part.solids())
    return out


def _is_tiny_solid(solid: Any, min_solid_mm: float) -> bool:
    if min_solid_mm <= 0:
        return False
    box = footprint.rough_box([solid])
    return max(box[3] - box[0], box[4] - box[1], box[5] - box[2]) < min_solid_mm


def _tessellate_solids_m(
    solids: list[Any],
    linear_mm: float,
    angular_rad: float,
    min_solid_mm: float = 0.0,
) -> tuple[list[list[float]], list[list[int]]]:
    verts_m: list[list[float]] = []
    tris: list[list[int]] = []
    for solid in solids:
        if _is_tiny_solid(solid, min_solid_mm):
            continue
        tri_data = mesh.triangles(solid, deflection_mm=linear_mm, angle_rad=angular_rad)
        base = len(verts_m)
        verts_m.extend([[round(c / 1000.0, 6) for c in v] for v in tri_data["vertices"]])
        tris.extend([[a + base, b + base, c + base] for a, b, c in tri_data["triangles"]])
    return verts_m, tris


def _tessellate_colored_primitives_m(
    colored_solids: list[tuple[Any, tuple[float, float, float] | None]],
    linear_mm: float,
    angular_rad: float,
    min_solid_mm: float = 0.0,
) -> list[dict[str, Any]]:
    buckets: dict[tuple[float, float, float] | None, list[Any]] = {}
    for solid, color in colored_solids:
        key = (round(float(color[0]), 4), round(float(color[1]), 4), round(float(color[2]), 4)) if color else None
        buckets.setdefault(key, []).append(solid)
    primitives: list[dict[str, Any]] = []
    for color_key, group_solids in buckets.items():
        verts_m, tris = _tessellate_solids_m(group_solids, linear_mm, angular_rad, min_solid_mm=min_solid_mm)
        if not verts_m or not tris:
            continue
        prim: dict[str, Any] = {"vertices_m": verts_m, "triangles": tris}
        if color_key is not None:
            prim["color"] = list(color_key)
        primitives.append(prim)
    return primitives


def _collect_shape_nodes(
    parsed: dict[str, Any],
    parts: dict[str, Any],
    linear_mm: float,
    angular_rad: float,
    *,
    item_patterns: list[str] | None = None,
    min_solid_mm: float = 0.0,
) -> list[tuple[dict[str, Any], str, dict[str, Any]]]:
    collected: list[tuple[dict[str, Any], str, dict[str, Any]]] = []
    for item in parsed["items"]:
        if item["kind"] != "shape" or not _matches_filter(item, item_patterns):
            continue
        for cfg_name, how in item["configurations"].items():
            where = item["where"] + (f" configuration {cfg_name}" if cfg_name else "")
            colored = _colored_solids_for_config(how, parts, where)
            primitives = _tessellate_colored_primitives_m(colored, linear_mm, angular_rad, min_solid_mm=min_solid_mm)
            if not primitives:
                continue
            node_name = f"{item['of']}_{item['alliance']}_{item['copy']}" + (f"_{cfg_name}" if cfg_name else "")
            collected.append((item, cfg_name, {"name": node_name, "primitives": primitives}))
    return collected


def _viewer_cache_matches(
    extras: dict[str, Any] | None,
    expected_sha: str,
    map_sha: str,
    linear_mm: float,
    angular_rad: float,
    min_solid_mm: float,
) -> bool:
    if not isinstance(extras, dict):
        return False
    if extras.get("cadSha256") != expected_sha or extras.get("mapSha256") != map_sha:
        return False
    if extras.get("redistributable") is not False:
        return False
    if int(extras.get("colorSchema", 0) or 0) != COLOR_SCHEMA:
        return False
    try:
        return (
            abs(float(extras.get("linearMm", -1)) - float(linear_mm)) < 1e-6
            and abs(float(extras.get("angularRad", -1)) - float(angular_rad)) < 1e-6
            and abs(float(extras.get("minSolidMm", -1)) - float(min_solid_mm)) < 1e-6
        )
    except (TypeError, ValueError):
        return False


def hydrate_field_assets(
    *,
    map_path: Path | None = None,
    season_name: str | None = None,
    out_dir: Path,
    cache_dir: Path | None = None,
    cad_file: Path | None = None,
    fmt: str = "glb",
    linear_mm: float = 2.5,
    angular_rad: float = 0.35,
    item_patterns: list[str] | None = None,
    extract_geometry_out: Path | None = None,
    combined_only: bool = False,
    downloader: Callable[[str, Path], None] | None = None,
) -> dict[str, Any]:
    """Download/verify the season's STEP CAD locally and emit decimated 3D visual meshes + manifest."""
    if fmt not in ("glb", "obj", "both"):
        raise DesignError("--format", f"unsupported format {fmt!r}", "Choose glb, obj, or both")
    resolved_map = resolve_map_path(map_path, season_name)
    parsed = field_map.read(resolved_map)
    expected_sha = str(parsed["cad"]["sha256"]).lower()
    map_sha = field_geometry.digest(resolved_map).lower()
    step_path, cache_hit = ensure_cached_step(
        parsed["cad"],
        cache_dir or default_cache_dir(),
        cad_file_override=cad_file,
        downloader=downloader,
    )
    parts = field_geometry.read_parts(step_path, parsed["matrix"], include_colors=True)

    out_root = Path(out_dir).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    meshes_dir = out_root / "meshes"
    if not combined_only:
        meshes_dir.mkdir(parents=True, exist_ok=True)

    glb_extras = {
        "redistributable": False,
        "cadSha256": expected_sha,
        "mapSha256": map_sha,
        "colorSchema": COLOR_SCHEMA,
        "linearMm": linear_mm,
        "angularRad": angular_rad,
    }
    all_nodes: list[dict[str, Any]] = []
    item_records: list[dict[str, Any]] = []

    for item, cfg_name, node in _collect_shape_nodes(parsed, parts, linear_mm, angular_rad, item_patterns=item_patterns):
        prims = node["primitives"]
        all_verts = [v for p in prims for v in p["vertices_m"]]
        tri_count = sum(len(p["triangles"]) for p in prims)
        node_name = node["name"]
        all_nodes.append(node)
        files_written: dict[str, str] = {}
        if not combined_only:
            slug = _slug(node_name)
            if fmt in ("glb", "both"):
                write_glb([node], meshes_dir / f"{slug}.glb", extras=glb_extras)
                files_written["glb"] = f"meshes/{slug}.glb"
            if fmt in ("obj", "both"):
                write_obj([node], meshes_dir / f"{slug}.obj", redistributable=False)
                files_written["obj"] = f"meshes/{slug}.obj"
        bounds = [
            [min(v[k] for v in all_verts) for k in range(3)],
            [max(v[k] for v in all_verts) for k in range(3)],
        ]
        item_records.append({
            "of": item["of"],
            "alliance": item["alliance"],
            "copy": item["copy"],
            "configuration": cfg_name,
            "name": node_name,
            "files": files_written,
            "vertexCount": len(all_verts),
            "triangleCount": tri_count,
            "boundsM": bounds,
        })

    combined: dict[str, str] = {}
    if all_nodes and fmt in ("glb", "both"):
        write_glb(all_nodes, out_root / "field-meshes.glb", extras=glb_extras)
        combined["glb"] = "field-meshes.glb"
    if all_nodes and fmt in ("obj", "both"):
        write_obj(all_nodes, out_root / "field-meshes.obj", redistributable=False)
        combined["obj"] = "field-meshes.obj"

    extracted_out_str: str | None = None
    if extract_geometry_out is not None:
        ext_path = Path(extract_geometry_out).resolve()
        ext_path.parent.mkdir(parents=True, exist_ok=True)
        rec = field_geometry.extract(step_path, resolved_map)
        ext_path.write_text(field_geometry.text(rec) + "\n", encoding="utf-8", newline="\n")
        extracted_out_str = str(ext_path)

    manifest = {
        "schema": VISUAL_SCHEMA,
        "redistributable": False,
        "notice": NOTICE,
        "cadSha256": expected_sha,
        "mapSha256": map_sha,
        "cacheHit": cache_hit,
        "format": fmt,
        "linearMm": linear_mm,
        "angularRad": angular_rad,
        "combined": combined,
        "items": item_records,
        "extractedGeometry": extracted_out_str,
    }
    (out_root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest


def ensure_cached_viewer_glb(
    *,
    map_path: Path | None = None,
    season_name: str | None = None,
    cache_dir: Path | None = None,
    cad_file: Path | None = None,
    linear_mm: float = 12.0,
    angular_rad: float = 0.65,
    min_solid_mm: float = 15.0,
    force: bool = False,
    downloader: Callable[[str, Path], None] | None = None,
) -> dict[str, Any]:
    """Ensure a cached, viewer-decimated combined `.glb` exists in the private local field cache."""
    resolved_map = resolve_map_path(map_path, season_name)
    parsed = field_map.read(resolved_map)
    expected_sha = str(parsed["cad"]["sha256"]).lower()
    map_sha = field_geometry.digest(resolved_map).lower()
    cache_root = Path(cache_dir or default_cache_dir()).resolve()
    viewer_glb = cache_root / expected_sha / "viewer-field.glb"

    if not force and viewer_glb.is_file():
        extras = read_glb_asset_extras(viewer_glb)
        if _viewer_cache_matches(extras, expected_sha, map_sha, linear_mm, angular_rad, min_solid_mm):
            return {
                "schema": VISUAL_SCHEMA,
                "redistributable": False,
                "cadSha256": expected_sha,
                "mapSha256": map_sha,
                "glbPath": str(viewer_glb),
                "cacheHit": True,
                "glbCacheHit": True,
                "itemCount": extras.get("itemCount"),
                "linearMm": float(linear_mm),
                "angularRad": float(angular_rad),
                "minSolidMm": float(min_solid_mm),
            }

    step_path, step_hit = ensure_cached_step(
        parsed["cad"],
        cache_root,
        cad_file_override=cad_file,
        downloader=downloader,
    )
    parts = field_geometry.read_parts(step_path, parsed["matrix"], include_colors=True)
    all_nodes = [
        node for _, _, node in _collect_shape_nodes(
            parsed, parts, float(linear_mm), float(angular_rad), min_solid_mm=float(min_solid_mm),
        )
    ]
    glb_extras = {
        "redistributable": False,
        "cadSha256": expected_sha,
        "mapSha256": map_sha,
        "colorSchema": COLOR_SCHEMA,
        "itemCount": len(all_nodes),
        "linearMm": float(linear_mm),
        "angularRad": float(angular_rad),
        "minSolidMm": float(min_solid_mm),
    }
    viewer_glb.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_raw = tempfile.mkstemp(prefix=".viewer-field-", suffix=".glb", dir=viewer_glb.parent)
    os.close(fd)
    tmp_path = Path(tmp_raw)
    try:
        write_glb(all_nodes, tmp_path, extras=glb_extras)
        os.replace(tmp_path, viewer_glb)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return {
        "schema": VISUAL_SCHEMA,
        "redistributable": False,
        "cadSha256": expected_sha,
        "mapSha256": map_sha,
        "glbPath": str(viewer_glb),
        "cacheHit": step_hit,
        "glbCacheHit": False,
        "itemCount": len(all_nodes),
        "linearMm": float(linear_mm),
        "angularRad": float(angular_rad),
        "minSolidMm": float(min_solid_mm),
    }
