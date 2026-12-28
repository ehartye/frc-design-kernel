"""Season-neutral tests for design@1 cargo.launchPorts launch-cone self-clearance and lowering."""

from __future__ import annotations

import copy
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import frc_design_kernel as kernel
from frc_design_kernel.errors import DesignError
from frc_design_kernel.measure import cargo as measure_cargo_mod, piece_geometry
from frc_design_kernel.source.concept import load_concept
from frc_design_kernel.source.concept_lower import lower_concept_to_design

ROOT = Path(__file__).resolve().parent.parent
CONCEPT_EXAMPLE = ROOT / "examples" / "concept" / "turret-cycler.json"


def _load_and_build(design_dict: dict):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "design.json"
        path.write_text(json.dumps(design_dict), encoding="utf-8")
        return kernel.build(kernel.load(path))


def _turret_shroud_design(
    *,
    front_wall_top_z: float,
    side_wall_top_z: float,
    ignore_solids: list[str] | None = None,
    ignore_groups: list[str] | None = None,
    launch_speed_mps=5.0,
) -> dict:
    """Synthetic rear-turret orb launcher firing forward across +/-35 deg yaw and 55..72 deg elevation."""
    port = {
        "name": "primary_launcher",
        "pivotMm": [-230.0, 0.0, 460.0],
        "muzzleForwardMm": 36.0,
        "baseYawDeg": 0.0,
        "yawRangeDeg": [-35.0, 35.0],
        "elevationRangeDeg": [55.0, 72.0],
        "minClearanceMm": 0.0,
        "ignoreGroups": ["turret", "hood"] if ignore_groups is None else ignore_groups,
    }
    if ignore_solids is not None:
        port["ignoreSolids"] = ignore_solids
    if launch_speed_mps is not None:
        port["launchSpeedMps"] = launch_speed_mps
    return {
        "schema": "frc-design-kernel/design@1",
        "name": "turret_launch_rig",
        "units": {"length": "mm", "mass": "kg"},
        "groups": {
            "chassis": {"role": "structure", "massKg": 18.0},
            "drive": {"role": "drive", "massKg": 10.0},
            "turret": {"role": "mechanism", "massKg": 2.0},
            "hood": {"role": "mechanism", "massKg": 1.0},
            "orb_payload": {"role": "payload", "massKg": 0.215, "carriedBy": "chassis"},
        },
        "solids": [
            {"name": "frame_deck", "group": "chassis", "shape": {"kind": "box", "fromMm": [-340, -340, 60], "toMm": [340, 340, 110]}},
            {"name": "drive_pod", "group": "drive", "shape": {"kind": "box", "fromMm": [-280, -280, 0], "toMm": [280, 280, 60]}},
            {"name": "hopper_floor", "group": "chassis", "shape": {"kind": "box", "fromMm": [-110, -260, 150], "toMm": [260, 260, 160]}},
            {"name": "shroud_front", "group": "chassis", "shape": {"kind": "box", "fromMm": [-163, -260, 110], "toMm": [-151, 260, front_wall_top_z]}},
            {"name": "shroud_left", "group": "chassis", "shape": {"kind": "box", "fromMm": [-320, 180, 110], "toMm": [-163, 192, side_wall_top_z]}},
            {"name": "shroud_right", "group": "chassis", "shape": {"kind": "box", "fromMm": [-320, -192, 110], "toMm": [-163, -180, side_wall_top_z]}},
            {"name": "bay_front", "group": "chassis", "shape": {"kind": "box", "fromMm": [260, -260, 110], "toMm": [272, 260, 480]}},
            {"name": "bay_left", "group": "chassis", "shape": {"kind": "box", "fromMm": [-151, 260, 110], "toMm": [272, 272, 480]}},
            {"name": "bay_right", "group": "chassis", "shape": {"kind": "box", "fromMm": [-151, -272, 110], "toMm": [272, -260, 480]}},
            {"name": "turret_ring", "group": "turret", "shape": {"kind": "cylinder", "fromMm": [-230, 0, 390], "toMm": [-230, 0, 450], "radiusMm": 90}},
            {"name": "shooter_hood", "group": "hood", "shape": {"kind": "box", "fromMm": [-250, -70, 450], "toMm": [-194, 70, 505]}},
            {"name": "orb_sample", "group": "orb_payload", "shape": {"kind": "sphere", "centerMm": [80, 0, 235.1], "radiusMm": 75.057}},
        ],
        "contacts": [
            {"pair": ["drive_pod", "frame_deck"]},
            {"pair": ["hopper_floor", "frame_deck"]},
            {"pair": ["shroud_front", "frame_deck"]},
            {"pair": ["shroud_left", "frame_deck"]},
            {"pair": ["shroud_right", "frame_deck"]},
            {"pair": ["bay_front", "frame_deck"]},
            {"pair": ["bay_left", "frame_deck"]},
            {"pair": ["bay_right", "frame_deck"]},
            {"pair": ["turret_ring", "frame_deck"]},
            {"pair": ["shooter_hood", "turret_ring"]},
            {"pair": ["orb_sample", "hopper_floor"]},
        ],
        "poses": {"stowed": {}},
        "cargo": {
            "group": "orb_payload",
            "capacity": 1,
            "pieceShape": "sphere",
            "pieceNarrowMm": 150.114,
            "pieceVolumeMm3": 1771300.0,
            "pieceMassKg": 0.215,
            "bays": [{"name": "storage_bay", "fromMm": [-100, -260, 160], "toMm": [260, 260, 480]}],
            "packingFactor": 0.55,
            "passages": [{"name": "bay_entry", "waypointsMm": [[80, 0, 235.1], [20, 0, 235.1]]}],
            "launchPorts": [port],
        },
    }


class LaunchConeClearanceTests(unittest.TestCase):
    def test_unstepped_shroud_wall_fails_launch_clearance(self):
        """Failing control 1: unstepped structure shroud wall (Z=492 mm) clips sphere sweep by > 60 mm."""
        design = _turret_shroud_design(front_wall_top_z=492.0, side_wall_top_z=492.0, launch_speed_mps=[5.0, 10.5])
        res = measure_cargo_mod.measure_cargo(_load_and_build(design))
        self.assertTrue(res["ignoreAuditOk"], res["invalidIgnoredSolids"])
        self.assertFalse(res["launchClearanceOk"])
        self.assertIsNotNone(res["minLaunchClearanceMm"])
        self.assertLess(res["minLaunchClearanceMm"], -60.0)
        self.assertEqual(res["launchPorts"][0]["worstSolid"], "shroud_front")
        self.assertFalse(res["launchPorts"][0]["ok"])
        self.assertTrue(res["launchClearanceFailures"])
        self.assertFalse(res["ok"])

    def test_unauthorized_structure_ignores_fail_audit(self):
        """Failing control 2: listing structure solid or group in launchPort ignores fails ignoreAuditOk."""
        bad_solid = _turret_shroud_design(
            front_wall_top_z=492.0, side_wall_top_z=492.0, ignore_solids=["shroud_front"],
        )
        res_solid = measure_cargo_mod.measure_cargo(_load_and_build(bad_solid))
        self.assertFalse(res_solid["ignoreAuditOk"])
        self.assertFalse(res_solid["ok"])
        self.assertTrue(any(r.get("solid") == "shroud_front" and r["role"] == "structure" for r in res_solid["invalidIgnoredSolids"]))

        bad_group = _turret_shroud_design(
            front_wall_top_z=492.0, side_wall_top_z=492.0, ignore_groups=["turret", "hood", "chassis"],
        )
        res_group = measure_cargo_mod.measure_cargo(_load_and_build(bad_group))
        self.assertFalse(res_group["ignoreAuditOk"])
        self.assertFalse(res_group["ok"])
        self.assertTrue(any(r.get("group") == "chassis" and r["role"] == "structure" for r in res_group["invalidIgnoredSolids"]))

        bad_unknown = _turret_shroud_design(
            front_wall_top_z=378.0, side_wall_top_z=456.0, ignore_groups=["nonexistent_group"],
        )
        res_unknown = measure_cargo_mod.measure_cargo(_load_and_build(bad_unknown))
        self.assertFalse(res_unknown["ignoreAuditOk"])
        self.assertFalse(res_unknown["ok"])
        self.assertTrue(any(r.get("group") == "nonexistent_group" and r["role"] == "unknown" for r in res_unknown["invalidIgnoredSolids"]))

    def test_stepped_shroud_wall_passes_with_margin(self):
        """Passing successor control: stepped front wall (Z=378 mm) and sides (Z=456 mm) clear by > 10 mm."""
        design = _turret_shroud_design(front_wall_top_z=378.0, side_wall_top_z=456.0, launch_speed_mps=[5.0, 10.5])
        res = measure_cargo_mod.measure_cargo(_load_and_build(design))
        self.assertTrue(res["ignoreAuditOk"], res["invalidIgnoredSolids"])
        self.assertTrue(res["launchClearanceOk"], res["launchClearanceFailures"])
        self.assertGreater(res["minLaunchClearanceMm"], 10.0)
        self.assertEqual(res["launchClearanceFailures"], [])
        self.assertTrue(res["ok"], res["failures"])

    def test_non_sphere_box_launch_clearance_detects_hit(self):
        """Non-sphere pieces update past shallow grazes and report deep negative penetration."""
        design = _turret_shroud_design(front_wall_top_z=520.0, side_wall_top_z=450.0, launch_speed_mps=None)
        design["cargo"]["pieceShape"] = "box"
        design["cargo"]["pieceNarrowMm"] = 80.0
        design["cargo"]["pieceDimensionsMm"] = [120.0, 120.0, 80.0]
        design["cargo"]["pieceVolumeMm3"] = 1152000.0
        design["cargo"]["launchPorts"][0]["yawRangeDeg"] = [-5.0, 5.0]
        design["cargo"]["launchPorts"][0]["elevationRangeDeg"] = [55.0, 60.0]
        res = measure_cargo_mod.measure_cargo(_load_and_build(design))
        self.assertFalse(res["launchClearanceOk"])
        self.assertLess(res["minLaunchClearanceMm"], -10.0)
        self.assertEqual(res["launchPorts"][0]["worstSolid"], "shroud_front")
        self.assertFalse(res["ok"])

    def test_schema_validation_and_absent_launch_ports_defaults(self):
        """Invalid elevation/yaw/duplicate names are rejected; absent launchPorts returns safe defaults."""
        base = _turret_shroud_design(front_wall_top_z=378.0, side_wall_top_z=456.0)
        no_ports = copy.deepcopy(base)
        del no_ports["cargo"]["launchPorts"]
        res = measure_cargo_mod.measure_cargo(_load_and_build(no_ports))
        self.assertTrue(res["launchClearanceOk"])
        self.assertIsNone(res["minLaunchClearanceMm"])
        self.assertEqual(res["launchPorts"], [])
        self.assertEqual(res["launchClearanceFailures"], [])

        bad_elev = copy.deepcopy(base)
        bad_elev["cargo"]["launchPorts"][0]["elevationRangeDeg"] = [10.0, 95.0]
        with self.assertRaises(DesignError):
            _load_and_build(bad_elev)

    def test_lower_ranged_turreted_concept_emits_launch_ports_and_passes(self):
        """Lowering a ranged turreted concept emits cargo.launchPorts and passes schema + measure_cargo."""
        concept = load_concept(CONCEPT_EXAMPLE)
        tile_m = piece_geometry.PieceMetrics(
            term="tile",
            shape="BOX",
            narrow_mm=60.0,
            dimensions_mm=(120.0, 120.0, 60.0),
            solid_volume_m3=0.000864,
            theoretical_packing_fraction=1.0,
            mass_kg=0.22,
            mass_range_kg=(0.20, 0.24),
        )
        design_dict = lower_concept_to_design(concept, piece_metrics={"tile": tile_m})
        ports = design_dict["cargo"].get("launchPorts")
        self.assertTrue(ports)
        self.assertEqual(ports[0]["name"], "shooter")
        self.assertEqual(ports[0]["baseYawDeg"], 0.0)
        self.assertEqual(ports[0]["yawRangeDeg"], [-90.0, 90.0])
        self.assertEqual(ports[0]["elevationRangeDeg"], [20.0, 60.0])
        self.assertEqual(ports[0]["launchSpeedMps"], 5.5)
        self.assertEqual(ports[0]["ignoreGroups"], ["output"])
        self.assertEqual(ports[0]["pivotMm"][2], 560.0)

        res = measure_cargo_mod.measure_cargo(_load_and_build(design_dict))
        self.assertTrue(res["ignoreAuditOk"], res["invalidIgnoredSolids"])
        self.assertTrue(res["launchClearanceOk"], res["launchClearanceFailures"])
        self.assertIsNotNone(res["minLaunchClearanceMm"])
        self.assertTrue(res["ok"], res["failures"])

    def test_pure_stdlib_import_with_ocp_blocked(self):
        """Package root and cargo_launch module import cleanly with OCP blocked."""
        code = (
            "import sys; sys.modules['OCP'] = None; "
            "import frc_design_kernel; "
            "import frc_design_kernel.measure.cargo_launch; "
            "from frc_design_kernel.source.concept_lower import lower_concept_to_design; "
            "print('ok')"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False, cwd=str(ROOT))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "ok")


if __name__ == "__main__":
    unittest.main()
