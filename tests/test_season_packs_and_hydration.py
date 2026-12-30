"""Tests for decoupled season packs (`season-pack`) and local STEP CAD hydration (`field-assets hydrate`)."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import struct
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from unittest import mock
from zipfile import ZipFile

from frc_design_kernel import cli, season_packs as sp
from frc_design_kernel.errors import DesignError
from frc_design_kernel.measure import field_assets, field_geometry, mesh_export
from game_model import installed
from game_model.catalog import MODEL_VERSION
from tests import field_yard
from tests.game_model import geometry_yard


class SeasonPacksTest(unittest.TestCase):
    def test_build_install_verify_and_tamper_controls(self):
        """Catches broken season-pack build/install/verify, tampered files, and model-version skew."""
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            seasons_src = tmp / "src_seasons"
            packs_out = tmp / "packs"
            install_root = tmp / "installed"
            geometry_yard.write_season(seasons_src)

            index = sp.build_packs_from_dir(seasons_src, packs_out)
            self.assertEqual(index["schema"], sp.INDEX_SCHEMA)
            self.assertEqual(len(index["packs"]), 1)
            entry = index["packs"][0]
            self.assertEqual(entry["season"], "yard")
            archive = packs_out / entry["archive"]
            self.assertTrue(archive.is_file())

            # Install with matching archive SHA-256.
            res = sp.install_pack(archive, into=install_root, expected_sha256=entry["sha256"])
            self.assertEqual(res["season"], "yard")
            verified = sp.verify_installed_packs(into=install_root)
            self.assertEqual(len(verified), 1)
            self.assertTrue(verified[0]["ok"])

            # Load through game_model.installed via FRC_SEASON_PACKS.
            with mock.patch.dict(os.environ, {installed.PACKS_ENV: str(install_root)}):
                self.assertIn("yard", installed.names())
                loaded = installed.load_installed("yard")
                self.assertEqual(loaded.name, "yard")

            # Control 1: wrong archive SHA-256 is refused.
            with self.assertRaises(DesignError):
                sp.install_pack(archive, into=install_root, expected_sha256="0" * 64)

            # Control 2: tampered installed file fails verify.
            snap = install_root / "yard" / "snapshot.json"
            snap.write_text(snap.read_text(encoding="utf-8") + " ", encoding="utf-8")
            with self.assertRaises(DesignError):
                sp.verify_installed_packs(into=install_root)

            # Control 3: wrong modelVersion in pack.json fails verify.
            pack_meta = install_root / "yard" / "pack.json"
            doc = json.loads(pack_meta.read_text(encoding="utf-8"))
            doc["modelVersion"] = MODEL_VERSION - 1
            pack_meta.write_text(json.dumps(doc), encoding="utf-8")
            with self.assertRaises(DesignError):
                sp.verify_pack_source(install_root / "yard")

    def test_installed_pack_snapshot_is_readable(self):
        """Catches restrictive staging directory permissions that leave installed snapshot.json unreadable."""
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            seasons_src = tmp / "src_seasons"
            packs_out = tmp / "packs"
            install_root = tmp / "installed"
            geometry_yard.write_season(seasons_src)
            index = sp.build_packs_from_dir(seasons_src, packs_out)
            entry = index["packs"][0]
            res = sp.install_pack(packs_out / entry["archive"], into=install_root, expected_sha256=entry["sha256"])
            installed_dir = Path(res["directory"])
            text = (installed_dir / "snapshot.json").read_text(encoding="utf-8")
            self.assertTrue(json.loads(text))


class FieldAssetsHydrateTest(unittest.TestCase):
    def test_hydrate_step_and_zip_cache_hit_and_sha_control(self):
        """Catches broken STEP/ZIP hydration, cache misses, bad SHA acceptance, or invalid GLB/OBJ output."""
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            step_path = tmp / "yard.step"
            field_yard.write_yard(step_path)
            sha = field_geometry.digest(step_path)

            zip_path = tmp / "yard-step.zip"
            with ZipFile(zip_path, "w") as zf:
                zf.write(step_path, arcname="nested/yard.step")

            map_path = tmp / "cad.json"
            map_path.write_text(json.dumps(field_yard.yard_map(sha), indent=2), encoding="utf-8")

            cache_dir = tmp / "cache"
            out_dir = tmp / "out"
            extracted_out = tmp / "extracted.json"

            # 1. Hydrate from ZIP via downloader callback; emits .glb, .obj, and extracted.json.
            downloads = []

            def fake_download(url: str, dst: Path) -> None:
                downloads.append(url)
                dst.write_bytes(zip_path.read_bytes())

            manifest = field_assets.hydrate_field_assets(
                map_path=map_path,
                out_dir=out_dir,
                cache_dir=cache_dir,
                fmt="both",
                linear_mm=5.0,
                angular_rad=0.5,
                extract_geometry_out=extracted_out,
                downloader=fake_download,
            )
            self.assertEqual(manifest["schema"], field_assets.VISUAL_SCHEMA)
            self.assertFalse(manifest["redistributable"])
            self.assertFalse(manifest["cacheHit"])
            self.assertEqual(len(downloads), 1)
            self.assertGreater(len(manifest["items"]), 0)
            self.assertTrue(extracted_out.is_file())
            self.assertEqual(json.loads(extracted_out.read_text(encoding="utf-8"))["schema"], field_geometry.SCHEMA)

            # Validate binary glTF 2.0 header and JSON chunk.
            glb_bytes = (out_dir / "field-meshes.glb").read_bytes()
            magic, version, total_len = struct.unpack("<III", glb_bytes[:12])
            self.assertEqual(magic, 0x46546C67)
            self.assertEqual(version, 2)
            self.assertEqual(total_len, len(glb_bytes))
            json_len, json_type = struct.unpack("<II", glb_bytes[12:20])
            self.assertEqual(json_type, 0x4E4F534A)
            gltf = json.loads(glb_bytes[20:20 + json_len].decode("utf-8"))
            self.assertEqual(gltf["asset"]["version"], "2.0")
            self.assertEqual(len(gltf["meshes"]), len(manifest["items"]))

            # Validate OBJ output.
            obj_text = (out_dir / "field-meshes.obj").read_text(encoding="utf-8")
            self.assertIn("\nv ", obj_text)
            self.assertIn("\nf ", obj_text)

            # 2. Second run hits local cache without calling downloader.
            def must_not_download(_url: str, _dst: Path) -> None:
                raise AssertionError("downloader must not be called on a cache hit")

            manifest2 = field_assets.hydrate_field_assets(
                map_path=map_path,
                out_dir=tmp / "out2",
                cache_dir=cache_dir,
                fmt="glb",
                downloader=must_not_download,
            )
            self.assertTrue(manifest2["cacheHit"])

            # 3. Control: wrong SHA-256 in cad.json is refused before meshing.
            bad_map = tmp / "bad-cad.json"
            bad_map.write_text(json.dumps(field_yard.yard_map("0" * 64), indent=2), encoding="utf-8")
            with self.assertRaises(DesignError):
                field_assets.hydrate_field_assets(
                    map_path=bad_map,
                    out_dir=tmp / "out_bad",
                    cache_dir=tmp / "cache_bad",
                    cad_file=step_path,
                )

    def test_mesh_export_extras_reader_and_obj_redistributable_controls(self):
        """Catches missing GLB asset.extras, broken header reader on corrupt files, or missing OBJ non-redistributable tag."""
        sample_nodes = [{
            "name": "box_one",
            "vertices_m": [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
            "triangles": [[0, 1, 2]],
        }]
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            glb_path = tmp / "tagged.glb"
            mesh_export.write_glb(
                sample_nodes,
                glb_path,
                extras={"redistributable": False, "cadSha256": "a" * 64, "linearMm": 12.0},
            )
            extras = mesh_export.read_glb_asset_extras(glb_path)
            self.assertIsNotNone(extras)
            self.assertEqual(extras["axes"], "game_model field frame (Z up, metres)")
            self.assertIs(extras["redistributable"], False)
            self.assertEqual(extras["cadSha256"], "a" * 64)
            self.assertEqual(extras["linearMm"], 12.0)

            # Failing controls for read_glb_asset_extras: missing, truncated, bad magic, bad version, bad chunk type, bad JSON.
            self.assertIsNone(mesh_export.read_glb_asset_extras(tmp / "missing.glb"))
            truncated = tmp / "truncated.glb"
            truncated.write_bytes(b"glTF")
            self.assertIsNone(mesh_export.read_glb_asset_extras(truncated))

            bad_magic = tmp / "bad-magic.glb"
            bad_magic.write_bytes(struct.pack("<IIIII", 0x12345678, 2, 24, 4, mesh_export.CHUNK_JSON) + b"{}  ")
            self.assertIsNone(mesh_export.read_glb_asset_extras(bad_magic))

            bad_ver = tmp / "bad-ver.glb"
            bad_ver.write_bytes(struct.pack("<IIIII", mesh_export.GLB_MAGIC, 1, 24, 4, mesh_export.CHUNK_JSON) + b"{}  ")
            self.assertIsNone(mesh_export.read_glb_asset_extras(bad_ver))

            bad_chunk = tmp / "bad-chunk.glb"
            bad_chunk.write_bytes(struct.pack("<IIIII", mesh_export.GLB_MAGIC, 2, 24, 4, mesh_export.CHUNK_BIN) + b"{}  ")
            self.assertIsNone(mesh_export.read_glb_asset_extras(bad_chunk))

            bad_json = tmp / "bad-json.glb"
            bad_json.write_bytes(struct.pack("<IIIII", mesh_export.GLB_MAGIC, 2, 24, 4, mesh_export.CHUNK_JSON) + b"{bad")
            self.assertIsNone(mesh_export.read_glb_asset_extras(bad_json))

            truncated_bin = tmp / "truncated-bin.glb"
            truncated_bin.write_bytes(glb_path.read_bytes()[:-4])
            self.assertIsNone(mesh_export.read_glb_asset_extras(truncated_bin))

            # OBJ redistributable header vs default failing control.
            obj_default = tmp / "default.obj"
            mesh_export.write_obj(sample_nodes, obj_default)
            self.assertNotIn("# redistributable: false", obj_default.read_text(encoding="utf-8"))

            obj_non_redist = tmp / "non-redist.obj"
            mesh_export.write_obj(sample_nodes, obj_non_redist, redistributable=False)
            self.assertIn("# redistributable: false", obj_non_redist.read_text(encoding="utf-8"))

    def test_hydrate_combined_only_and_non_redistributable_tags(self):
        """Catches per-item files written under combined_only=True or missing non-redistributable tags in GLB/OBJ outputs."""
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            step_path = tmp / "yard.step"
            field_yard.write_yard(step_path)
            sha = field_geometry.digest(step_path)
            map_path = tmp / "cad.json"
            map_path.write_text(json.dumps(field_yard.yard_map(sha), indent=2), encoding="utf-8")
            map_sha = field_geometry.digest(map_path).lower()

            cache_dir = tmp / "cache"
            out_combined = tmp / "out_combined"
            manifest = field_assets.hydrate_field_assets(
                map_path=map_path,
                out_dir=out_combined,
                cache_dir=cache_dir,
                cad_file=step_path,
                fmt="both",
                linear_mm=8.0,
                angular_rad=0.6,
                combined_only=True,
            )
            self.assertGreater(len(manifest["items"]), 0)
            self.assertTrue(all(rec["files"] == {} for rec in manifest["items"]))
            self.assertEqual(manifest["combined"], {"glb": "field-meshes.glb", "obj": "field-meshes.obj"})
            meshes_dir = out_combined / "meshes"
            self.assertEqual(list(meshes_dir.glob("*")) if meshes_dir.exists() else [], [])

            extras = mesh_export.read_glb_asset_extras(out_combined / "field-meshes.glb")
            self.assertIsNotNone(extras)
            self.assertIs(extras["redistributable"], False)
            self.assertEqual(extras["cadSha256"], sha.lower())
            self.assertEqual(extras["mapSha256"], map_sha)
            self.assertAlmostEqual(extras["linearMm"], 8.0)
            self.assertAlmostEqual(extras["angularRad"], 0.6)
            self.assertIn("# redistributable: false", (out_combined / "field-meshes.obj").read_text(encoding="utf-8"))

            # Control: combined_only=False writes per-item meshes/*.glb with non-redistributable extras.
            out_full = tmp / "out_full"
            full_manifest = field_assets.hydrate_field_assets(
                map_path=map_path,
                out_dir=out_full,
                cache_dir=cache_dir,
                cad_file=step_path,
                fmt="glb",
                combined_only=False,
            )
            per_item_glbs = list((out_full / "meshes").glob("*.glb"))
            self.assertGreater(len(per_item_glbs), 0)
            self.assertTrue(all("glb" in rec["files"] for rec in full_manifest["items"]))
            item_extras = mesh_export.read_glb_asset_extras(per_item_glbs[0])
            self.assertIsNotNone(item_extras)
            self.assertIs(item_extras["redistributable"], False)

    def test_ensure_cached_viewer_glb_hit_invalidation_and_tiny_solid_filter(self):
        """Catches broken viewer-field.glb caching, slow cache hits, stale cache on map/param change, or broken min_solid_mm filtering."""
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            step_path = tmp / "yard.step"
            field_yard.write_yard(step_path)
            sha = field_geometry.digest(step_path).lower()
            map_path = tmp / "cad.json"
            map_text = json.dumps(field_yard.yard_map(sha), indent=2)
            map_path.write_text(map_text, encoding="utf-8")
            map_sha = field_geometry.digest(map_path).lower()
            cache_dir = tmp / "cache"

            # 1. First run: cache miss, writes <cache>/<sha>/viewer-field.glb with full extras.
            res1 = field_assets.ensure_cached_viewer_glb(
                map_path=map_path,
                cache_dir=cache_dir,
                cad_file=step_path,
            )
            viewer_glb = Path(res1["glbPath"])
            self.assertEqual(viewer_glb, (cache_dir / sha / "viewer-field.glb").resolve())
            self.assertTrue(viewer_glb.is_file())
            self.assertFalse(res1["glbCacheHit"])
            self.assertIs(res1["redistributable"], False)
            self.assertEqual(res1["cadSha256"], sha)
            self.assertEqual(res1["mapSha256"], map_sha)
            self.assertGreater(res1["itemCount"], 0)
            extras = mesh_export.read_glb_asset_extras(viewer_glb)
            self.assertIsNotNone(extras)
            self.assertIs(extras["redistributable"], False)
            self.assertEqual(extras["cadSha256"], sha)
            self.assertEqual(extras["mapSha256"], map_sha)
            self.assertAlmostEqual(extras["linearMm"], 12.0)
            self.assertAlmostEqual(extras["angularRad"], 0.65)
            self.assertAlmostEqual(extras["minSolidMm"], 15.0)
            mtime1 = viewer_glb.stat().st_mtime_ns

            # 2. Identical second run: fast cache hit (< 0.1 s), does not rewrite file or invoke downloader.
            def must_not_download(_url: str, _dst: Path) -> None:
                raise AssertionError("downloader must not be called on viewer GLB cache hit")

            t0 = time.perf_counter()
            res2 = field_assets.ensure_cached_viewer_glb(
                map_path=map_path,
                cache_dir=cache_dir,
                downloader=must_not_download,
            )
            elapsed = time.perf_counter() - t0
            self.assertTrue(res2["glbCacheHit"])
            self.assertTrue(res2["cacheHit"])
            self.assertIs(res2["redistributable"], False)
            self.assertEqual(res2["itemCount"], res1["itemCount"])
            self.assertEqual(extras["itemCount"], res1["itemCount"])
            self.assertLess(elapsed, 0.1)
            self.assertEqual(viewer_glb.stat().st_mtime_ns, mtime1)

            # 3. Failing control: changing mapSha256 invalidates cache and re-tessellates.
            map_path.write_text(map_text + "\n", encoding="utf-8")
            new_map_sha = field_geometry.digest(map_path).lower()
            self.assertNotEqual(new_map_sha, map_sha)
            res3 = field_assets.ensure_cached_viewer_glb(
                map_path=map_path,
                cache_dir=cache_dir,
                cad_file=step_path,
            )
            self.assertFalse(res3["glbCacheHit"])
            self.assertEqual(res3["mapSha256"], new_map_sha)
            self.assertEqual(mesh_export.read_glb_asset_extras(viewer_glb)["mapSha256"], new_map_sha)

            # 4. Failing control: changing linear_mm invalidates cache and re-tessellates.
            res4 = field_assets.ensure_cached_viewer_glb(
                map_path=map_path,
                cache_dir=cache_dir,
                cad_file=step_path,
                linear_mm=20.0,
            )
            self.assertFalse(res4["glbCacheHit"])
            self.assertAlmostEqual(mesh_export.read_glb_asset_extras(viewer_glb)["linearMm"], 20.0)

            # 5. Failing control: huge min_solid_mm skips all solids, proving tiny-solid filter is active.
            res5 = field_assets.ensure_cached_viewer_glb(
                map_path=map_path,
                cache_dir=cache_dir,
                cad_file=step_path,
                min_solid_mm=1e9,
            )
            self.assertFalse(res5["glbCacheHit"])
            self.assertEqual(res5["itemCount"], 0)

            # 6. Failing control: force=True re-tessellates even when cache matches.
            res6 = field_assets.ensure_cached_viewer_glb(
                map_path=map_path,
                cache_dir=cache_dir,
                cad_file=step_path,
                min_solid_mm=1e9,
                force=True,
            )
            self.assertFalse(res6["glbCacheHit"])

    def test_cli_field_assets_viewer_cache_and_combined_only(self):
        """Catches broken CLI argument wiring for field-assets viewer-cache and hydrate --combined-only."""
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            step_path = tmp / "yard.step"
            field_yard.write_yard(step_path)
            sha = field_geometry.digest(step_path).lower()
            map_path = tmp / "cad.json"
            map_path.write_text(json.dumps(field_yard.yard_map(sha), indent=2), encoding="utf-8")
            cache_dir = tmp / "cache"

            # First viewer-cache CLI run -> miss.
            buf1 = io.StringIO()
            with redirect_stdout(buf1):
                rc1 = cli.main([
                    "field-assets", "viewer-cache",
                    "--map", str(map_path),
                    "--cache-dir", str(cache_dir),
                    "--cad-file", str(step_path),
                    "--json",
                ])
            self.assertEqual(rc1, 0)
            payload1 = json.loads(buf1.getvalue())
            self.assertFalse(payload1["glbCacheHit"])
            self.assertTrue(Path(payload1["glbPath"]).is_file())

            # Second viewer-cache CLI run -> hit.
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cli.main([
                    "field-assets", "viewer-cache",
                    "--map", str(map_path),
                    "--cache-dir", str(cache_dir),
                    "--json",
                ])
            self.assertEqual(rc2, 0)
            payload2 = json.loads(buf2.getvalue())
            self.assertTrue(payload2["glbCacheHit"])

            # hydrate --combined-only CLI run.
            out_dir = tmp / "out_cli"
            buf3 = io.StringIO()
            with redirect_stdout(buf3):
                rc3 = cli.main([
                    "field-assets", "hydrate",
                    "--map", str(map_path),
                    "--out", str(out_dir),
                    "--cache-dir", str(cache_dir),
                    "--cad-file", str(step_path),
                    "--combined-only",
                    "--json",
                ])
            self.assertEqual(rc3, 0)
            payload3 = json.loads(buf3.getvalue())
            self.assertEqual(payload3["combined"], {"glb": "field-meshes.glb"})
            self.assertTrue(all(rec["files"] == {} for rec in payload3["items"]))
            meshes_dir = out_dir / "meshes"
            self.assertEqual(list(meshes_dir.glob("*")) if meshes_dir.exists() else [], [])

    def test_glb_materials_and_color_schema_cache_invalidation(self):
        """Catches dropped glTF baseColorFactor materials, broken uncolored fallback, or stale colorless cache hits."""
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            glb_path = tmp / "colored.glb"
            tri = [[0, 1, 2]]
            verts = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
            nodes = [
                {
                    "name": "thing.surface_none_1",
                    "primitives": [
                        {"vertices_m": verts, "triangles": tri, "color": [0.502, 0.502, 0.502]},
                        {"vertices_m": verts, "triangles": tri, "color": [1.0, 1.0, 1.0]},
                        {"vertices_m": verts, "triangles": tri, "color": None},
                    ],
                },
                {
                    "name": "thing.other_none_1",
                    "primitives": [
                        {"vertices_m": verts, "triangles": tri, "color": [0.502, 0.502, 0.502]},
                    ],
                },
            ]
            mesh_export.write_glb(nodes, glb_path, extras={"colorSchema": field_assets.COLOR_SCHEMA})
            raw = glb_path.read_bytes()
            json_len = struct.unpack("<I", raw[12:16])[0]
            doc = json.loads(raw[20:20 + json_len].decode("utf-8"))
            self.assertEqual(len(doc["materials"]), 2)
            self.assertEqual(doc["materials"][0]["pbrMetallicRoughness"]["baseColorFactor"], [0.502, 0.502, 0.502, 1.0])
            self.assertEqual(doc["materials"][1]["pbrMetallicRoughness"]["baseColorFactor"], [1.0, 1.0, 1.0, 1.0])
            prims0 = doc["meshes"][0]["primitives"]
            self.assertEqual(prims0[0]["material"], 0)
            self.assertEqual(prims0[1]["material"], 1)
            self.assertNotIn("material", prims0[2])
            self.assertEqual(doc["meshes"][1]["primitives"][0]["material"], 0)

            # Failing control: stale cache extras without colorSchema=1 must miss.
            stale = {
                "redistributable": False,
                "cadSha256": "a" * 64,
                "mapSha256": "b" * 64,
                "linearMm": 12.0,
                "angularRad": 0.65,
                "minSolidMm": 15.0,
            }
            self.assertFalse(field_assets._viewer_cache_matches(stale, "a" * 64, "b" * 64, 12.0, 0.65, 15.0))
            fresh = {**stale, "colorSchema": field_assets.COLOR_SCHEMA}
            self.assertTrue(field_assets._viewer_cache_matches(fresh, "a" * 64, "b" * 64, 12.0, 0.65, 15.0))

    def test_default_cache_dir_is_neutral_and_env_overrides(self):
        """Catches a plugin-specific default field-cache path or ignored FRC_FIELD_CACHE override."""
        expected_default = Path.home() / ".cache" / "frc-design-kernel" / "field-cache"
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(field_assets.CACHE_ENV, None)
            default_path = field_assets.default_cache_dir()
            self.assertEqual(default_path, expected_default)
            self.assertNotIn("agent-frc", str(default_path).lower())

            os.environ[field_assets.CACHE_ENV] = "   "
            self.assertEqual(field_assets.default_cache_dir(), expected_default)

        # Control: explicit FRC_FIELD_CACHE overrides the neutral default.
        with tempfile.TemporaryDirectory() as d:
            custom = Path(d) / "custom-cache"
            with mock.patch.dict(os.environ, {field_assets.CACHE_ENV: str(custom)}):
                resolved = field_assets.default_cache_dir()
                self.assertEqual(resolved, custom)
                self.assertNotEqual(resolved, expected_default)

    def test_cli_field_assets_help_shows_neutral_default_cache(self):
        """Catches stale plugin-specific cache paths lingering in field-assets CLI help text."""
        import re
        for cmd in ("hydrate", "viewer-cache"):
            buf = io.StringIO()
            with redirect_stdout(buf), self.assertRaises(SystemExit) as ctx:
                cli.main(["field-assets", cmd, "--help"])
            self.assertEqual(ctx.exception.code, 0)
            compact = re.sub(r"\s+", "", buf.getvalue())
            self.assertIn("~/.cache/frc-design-kernel/field-cache", compact)
            self.assertNotIn("agent-frc", compact.lower())


if __name__ == "__main__":
    unittest.main()
