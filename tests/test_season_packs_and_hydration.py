"""Tests for decoupled season packs (`season-pack`) and local STEP CAD hydration (`field-assets hydrate`)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock
from zipfile import ZipFile

from frc_design_kernel import season_packs as sp
from frc_design_kernel.errors import DesignError
from frc_design_kernel.measure import field_assets, field_geometry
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


if __name__ == "__main__":
    unittest.main()
