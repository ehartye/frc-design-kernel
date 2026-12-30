"""Season-neutral tests for piece geometry parsing, conceptual capacity screening, OCP cargo measurement & lowering."""

from __future__ import annotations

import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

import frc_design_kernel as kernel
from frc_design_kernel.measure import cargo as measure_cargo_mod, jobs as measure_jobs, piece_geometry, records, run
from xml.etree.ElementTree import Element, SubElement, tostring
from frc_design_kernel.source.concept import load_concept, parse_concept
from frc_design_kernel.source.concept_lower import lower_concept_to_design
from frc_design_kernel.trials.concept_geometry import build_world_viewer_meshes
from frc_design_kernel.trials.concept_hopper import compute_concept_hopper_bounds
from frc_design_kernel.trials.concept_mujoco_ports import _hopper_slots
from frc_design_kernel.trials.concept_mujoco_setup import add_concept_bot_xml
from frc_design_kernel.trials.concept_spec import RobotEntry, concept_to_robot_spec
from game_model import installed
from game_model.answers import answers
from game_model.cli import INSTALLED, load as load_season

ROOT = Path(__file__).resolve().parent.parent
CONCEPT_EXAMPLE = ROOT / "examples" / "concept" / "turret-cycler.json"


def _si_len(val: float) -> dict:
    return {"nominal": {"q": "Length", "si": val, "base": "m"}, "least": {"not_stated": "none"}, "most": {"not_stated": "none"}}


def _si_mass(nom: float | None, low: float | None = None, high: float | None = None) -> dict:
    return {
        "nominal": {"q": "Mass", "si": nom, "base": "kg"} if nom is not None else {"not_stated": "none"},
        "least": {"q": "Mass", "si": low, "base": "kg"} if low is not None else {"not_stated": "none"},
        "most": {"q": "Mass", "si": high, "base": "kg"} if high is not None else {"not_stated": "none"},
    }


def _orb_metrics() -> piece_geometry.PieceMetrics:
    d_m = 0.150114
    return piece_geometry.PieceMetrics(
        term="orb",
        shape="BALL",
        narrow_mm=d_m * 1000.0,
        dimensions_mm=(d_m * 1000.0, d_m * 1000.0, d_m * 1000.0),
        solid_volume_m3=(4.0 / 3.0) * math.pi * (d_m / 2.0) ** 3,
        theoretical_packing_fraction=math.pi / (3.0 * math.sqrt(2.0)),
        mass_kg=0.215,
        mass_range_kg=(0.203, 0.227),
    )


def _cargo_rig_design(
    *, bridge_z0: float = 475.0, capacity: int = 12, payload_kg: float = 2.58,
    wall_z1: float = 500.0, bay_z1: float = 500.0,
) -> dict:
    return {
        "schema": "frc-design-kernel/design@1",
        "name": "cargo_rig",
        "units": {"length": "mm", "mass": "kg"},
        "groups": {
            "chassis": {"role": "structure", "massKg": 20.0},
            "drive": {"role": "drive", "massKg": 12.0},
            "guide_mech": {"role": "mechanism", "massKg": 1.0},
            "cargo_payload": {"role": "payload", "massKg": payload_kg, "carriedBy": "chassis"},
        },
        "solids": [
            {"name": "frame_deck", "group": "chassis", "shape": {"kind": "box", "fromMm": [-335, -335, 60], "toMm": [335, 335, 110]}},
            {"name": "drive_pod", "group": "drive", "shape": {"kind": "box", "fromMm": [-280, -280, 0], "toMm": [280, 280, 60]}},
            {"name": "hopper_floor", "group": "chassis", "shape": {"kind": "box", "fromMm": [-265, -265, 150], "toMm": [210, 265, 160]}},
            {"name": "hopper_side_l", "group": "chassis", "shape": {"kind": "box", "fromMm": [-265, 265, 110], "toMm": [210, 280, wall_z1]}},
            {"name": "hopper_side_r", "group": "chassis", "shape": {"kind": "box", "fromMm": [-265, -280, 110], "toMm": [210, -265, wall_z1]}},
            {"name": "hopper_front", "group": "chassis", "shape": {"kind": "box", "fromMm": [210, -280, 110], "toMm": [225, 280, wall_z1]}},
            {"name": "hopper_back", "group": "chassis", "shape": {"kind": "box", "fromMm": [-280, -280, 110], "toMm": [-265, 280, wall_z1]}},
            {"name": "overhead_bridge", "group": "chassis", "shape": {"kind": "box", "fromMm": [-195, -265, bridge_z0], "toMm": [25, 265, bridge_z0 + 20]}},
            {"name": "guide_roller", "group": "guide_mech", "shape": {"kind": "box", "fromMm": [40, -100, 220], "toMm": [60, 100, 240]}},
            {"name": "orb_sample", "group": "cargo_payload", "shape": {"kind": "sphere", "centerMm": [130, 0, 235.1], "radiusMm": 75.057}},
        ],
        "contacts": [
            {"pair": ["drive_pod", "frame_deck"]},
            {"pair": ["hopper_floor", "frame_deck"]},
            {"pair": ["hopper_side_l", "frame_deck"]},
            {"pair": ["hopper_side_r", "frame_deck"]},
            {"pair": ["hopper_front", "frame_deck"]},
            {"pair": ["hopper_back", "frame_deck"]},
            {"pair": ["overhead_bridge", "frame_deck"]},
            {"pair": ["guide_roller", "frame_deck"]},
            {"pair": ["orb_sample", "hopper_floor"]},
        ],
        "poses": {"stowed": {}},
        "cargo": {
            "group": "cargo_payload",
            "capacity": capacity,
            "pieceShape": "sphere",
            "pieceNarrowMm": 150.114,
            "pieceVolumeMm3": 1771300.0,
            "pieceMassKg": {"value": 0.215, "assumed": [0.203, 0.227]},
            "bays": [{"name": "hopper", "fromMm": [-265, -265, 160], "toMm": [210, 265, bay_z1]}],
            "packingFactor": 0.55,
            "passages": [
                {
                    "name": "hopper_throat",
                    "waypointsMm": [[130, 0, 235.1], [-180, 0, 235.1]],
                    "ignoreSolids": ["guide_roller"],
                }
            ],
        },
    }


def _load_and_build(design_dict: dict):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "design.json"
        path.write_text(json.dumps(design_dict), encoding="utf-8")
        return kernel.build(kernel.load(path))


class PieceGeometryAndConceptCapacityTests(unittest.TestCase):
    def test_synthetic_cross_shape_piece_parsing_and_missing_mass(self):
        """Catches sub-part inner bore overriding outer diameter, RING bore errors, or missing mass crashes."""
        answers_doc = {
            "supply": {
                "pieces": [
                    {
                        "term": "PIPE_PIECE",
                        "shape": "CYLINDER",
                        "sizes": [
                            {"of": {"term": {"not_stated": "no name"}, "part_of": [{"term": "PIPE_PIECE"}]}, "measure": "DIAMETER", "value": _si_len(0.1016)},
                            {"of": {"term": "PIPE_PIECE"}, "measure": "DIAMETER", "value": _si_len(0.1143)},
                            {"of": {"term": "PIPE_PIECE"}, "measure": "LENGTH", "value": _si_len(0.301625)},
                        ],
                        "mass": [{"of": {"term": "PIPE_PIECE"}, "measure": "MASS", "value": _si_mass(None, 0.499, 0.816)}],
                    },
                    {
                        "term": "SOFT_ORB",
                        "shape": "BALL",
                        "sizes": [{"of": {"term": "SOFT_ORB"}, "measure": "DIAMETER", "value": _si_len(0.41275)}],
                        "mass": {"not_stated": "mass not stated"},
                    },
                    {
                        "term": "FOAM_RING",
                        "shape": "RING",
                        "sizes": [
                            {"of": {"term": {"not_stated": "no name"}, "part_of": [{"term": "FOAM_RING"}]}, "measure": "DIAMETER", "value": _si_len(0.3556)},
                            {"of": {"term": {"not_stated": "no name"}, "part_of": [{"term": "FOAM_RING"}]}, "measure": "DIAMETER", "value": _si_len(0.254)},
                            {"of": {"term": "GAME PIECE"}, "measure": "THICKNESS", "value": _si_len(0.0508)},
                        ],
                        "mass": [{"of": {"term": "FOAM_RING"}, "measure": "MASS", "value": _si_mass(0.2353, 0.2296, 0.2410)}],
                    },
                    {
                        "term": "TILE",
                        "shape": "BOX",
                        "sizes": [
                            {"of": {"term": "TILE"}, "measure": "WIDTH", "value": _si_len(0.10)},
                            {"of": {"term": "TILE"}, "measure": "DEPTH", "value": _si_len(0.15)},
                            {"of": {"term": "TILE"}, "measure": "HEIGHT", "value": _si_len(0.20)},
                        ],
                    },
                ]
            }
        }
        parsed = piece_geometry.pieces_metrics_from_answers(answers_doc)
        pipe = parsed["pipe piece"]
        self.assertAlmostEqual(pipe.narrow_mm, 114.3, places=3)
        self.assertAlmostEqual(pipe.solid_volume_m3, math.pi * (0.1143 / 2.0) ** 2 * 0.301625, places=7)
        self.assertAlmostEqual(pipe.theoretical_packing_fraction, math.pi / 4.0, places=6)
        self.assertAlmostEqual(pipe.mass_kg, 0.6575, places=4)

        orb = parsed["soft orb"]
        self.assertIsNone(orb.mass_kg)
        self.assertIsNone(orb.mass_range_kg)
        self.assertAlmostEqual(orb.narrow_mm, 412.75, places=2)
        self.assertAlmostEqual(orb.theoretical_packing_fraction, math.pi / (3.0 * math.sqrt(2.0)), places=6)

        ring = parsed["foam ring"]
        self.assertAlmostEqual(ring.narrow_mm, 50.8, places=2)
        self.assertAlmostEqual(ring.inner_diameter_mm, 254.0, places=2)
        self.assertAlmostEqual(ring.solid_volume_m3, math.pi * (0.1778 ** 2 - 0.127 ** 2) * 0.0508, places=7)
        self.assertAlmostEqual(ring.mass_kg, 0.2353, places=4)

        tile = parsed["tile"]
        self.assertAlmostEqual(tile.narrow_mm, 100.0, places=2)
        self.assertAlmostEqual(tile.theoretical_packing_fraction, 1.0, places=6)
        self.assertIsNone(tile.mass_kg)

    def test_installed_seasons_supply_pieces_parse_cleanly(self):
        """Catches regressions against real installed or local game_model seasons without hardcoding season terms."""
        targets = [(s_name, f"{INSTALLED}{s_name}") for s_name in sorted(installed.names())]
        if not targets and (ROOT / "seasons").is_dir():
            targets = [
                (d.name, str(d))
                for d in sorted((ROOT / "seasons").iterdir())
                if d.is_dir() and (d / "snapshot.json").is_file()
            ]
        if not targets:
            self.skipTest("no installed or local season packs")
        checked = 0
        for s_name, target in targets:
            ans = answers(load_season(target))
            raw_pieces = (ans.get("supply") or {}).get("pieces") or []
            metrics = piece_geometry.pieces_metrics_from_answers(ans)
            for p in raw_pieces:
                checked += 1
                m = piece_geometry.lookup_piece_metrics(metrics, p["term"])
                self.assertIsNotNone(m, f"{s_name} piece {p['term']} failed to parse")
                self.assertGreater(m.narrow_mm, 0.0)
                self.assertGreater(m.solid_volume_m3, 0.0)
                if isinstance(p.get("mass"), dict) and "not_stated" in p["mass"]:
                    self.assertIsNone(m.mass_kg)
                if p.get("shape") == "RING":
                    self.assertIsNotNone(m.inner_diameter_mm)
                    self.assertLess(m.inner_diameter_mm, m.dimensions_mm[0])
        self.assertGreaterEqual(checked, 1)

    def test_concept_envelope_capacity_check_pass_and_controls(self):
        """Catches oversubscribed conceptual capacities or stowed height below piece narrow dimension."""
        orb = _orb_metrics()
        base_raw = json.loads(CONCEPT_EXAMPLE.read_text(encoding="utf-8"))
        base_raw["inputs"][0]["pieces"] = ["orb"]
        base_raw["outputs"][0]["pieces"] = ["orb"]
        base_raw["storage"]["capacity"] = {"orb": {"value": 17, "unit": "pieces", "label": "assumed", "basis": "fits"}}
        ok_res = measure_cargo_mod.concept_envelope_capacity_check(parse_concept(base_raw), {"orb": orb})
        self.assertTrue(ok_res["feasible"])
        self.assertEqual(ok_res["checks"][0]["status"], "pass")

        # Control 1: 0.671 x 0.671 x 0.500 m, gc=0.063 m, rear-chamfer [0.1, 0.1] claiming 45 orbs -> realisticMax ~ 27 -> FAIL.
        over_raw = copy.deepcopy(base_raw)
        over_raw["body"]["frameLength"] = {"value": 0.671, "unit": "m", "label": "assumed", "basis": "compact"}
        over_raw["body"]["frameWidth"] = {"value": 0.671, "unit": "m", "label": "assumed", "basis": "compact"}
        over_raw["body"]["stowedHeight"] = {"value": 0.500, "unit": "m", "label": "assumed", "basis": "low"}
        over_raw["body"]["groundClearance"] = {"value": 0.063, "unit": "m", "label": "assumed", "basis": "clearance"}
        over_raw["storage"]["capacity"] = {"orb": {"value": 45, "unit": "pieces", "label": "assumed", "basis": "too high"}}
        over_res = measure_cargo_mod.concept_envelope_capacity_check(parse_concept(over_raw), {"orb": orb})
        self.assertFalse(over_res["feasible"])
        self.assertEqual(over_res["checks"][0]["realisticMax"], 27)
        self.assertEqual(over_res["checks"][0]["theoreticalMax"], 81)
        self.assertEqual(over_res["checks"][0]["status"], "fail")

        # Control 2: clear height 129.2 mm < 150.114 mm -> fails even for capacity=1.
        flat_raw = copy.deepcopy(base_raw)
        flat_raw["body"]["stowedHeight"] = {"value": 0.180, "unit": "m", "label": "assumed", "basis": "too short"}
        flat_raw["storage"]["capacity"] = {"orb": {"value": 1, "unit": "pieces", "label": "assumed", "basis": "single"}}
        flat_res = measure_cargo_mod.concept_envelope_capacity_check(parse_concept(flat_raw), {"orb": orb})
        self.assertFalse(flat_res["feasible"])
        self.assertIn("narrow dimension", flat_res["checks"][0]["reason"])


class OcpCargoMeasurementTests(unittest.TestCase):
    def test_valid_cargo_rig_passes_and_records_via_bench(self):
        """Catches false failures on a healthy cargo rig or broken cargo job record serialization."""
        design_dict = _cargo_rig_design(bridge_z0=475.0, capacity=12, payload_kg=2.58)
        with tempfile.TemporaryDirectory() as folder:
            dpath = Path(folder) / "design.json"
            dpath.write_text(json.dumps(design_dict), encoding="utf-8")
            loaded = kernel.load(dpath)
            with run.Bench(loaded, 1) as bench:
                entries = records.record(bench, [{"kind": "cargo"}], folder)
        res = entries[0]["record"]["result"]
        self.assertTrue(res["ok"], res["failures"])
        self.assertTrue(res["capacityOk"])
        self.assertTrue(res["bayContainmentOk"], res["bayContainmentFailures"])
        self.assertTrue(res["passagesOk"])
        self.assertTrue(res["ignoreAuditOk"])
        self.assertFalse(res["bayBlocked"])
        self.assertTrue(res["payloadMassOk"])
        self.assertEqual(res["ignoredSolids"], ["guide_roller"])
        self.assertGreaterEqual(res["minPassageClearanceMm"], 0.0)
        self.assertGreaterEqual(res["packedCapacityEstimate"], 12)
        self.assertGreaterEqual(res["packedGridCount"], 12)
        self.assertAlmostEqual(res["dryInspectionMassKg"]["value"], 33.0, places=3)
        self.assertAlmostEqual(res["loadedOperatingMassKg"]["value"], 35.58, places=3)

    def test_defect_controls_capacity_envelope_bridge_ignore_and_payload_mass(self):
        """Controls proving over-capacity, oversized bay, 115mm overhead bridge, structural ignoreSolids & 1-piece mass fail."""
        from dataclasses import replace

        def _with_data(base_asm, override_dict: dict):
            with tempfile.TemporaryDirectory() as folder:
                p = Path(folder) / "design.json"
                p.write_text(json.dumps(override_dict), encoding="utf-8")
                return replace(base_asm, design=kernel.load(p))

        # Shared OCP build for cases with identical solid geometry (1, 2, 5, 7).
        base_asm = _load_and_build(_cargo_rig_design(bridge_z0=475.0, capacity=12, payload_kg=2.58))

        # 1. Over-capacity (45 > packedCapacityEstimate).
        res_over = measure_cargo_mod.measure_cargo(_with_data(base_asm, _cargo_rig_design(bridge_z0=475.0, capacity=45, payload_kg=9.675)))
        self.assertFalse(res_over["capacityOk"])
        self.assertFalse(res_over["ok"])

        # 2. Declared bay exceeding robot stowed envelope.
        bad_bay_dict = _cargo_rig_design()
        bad_bay_dict["cargo"]["bays"][0] = {"name": "inflated", "fromMm": [-900, -900, 0], "toMm": [900, 900, 1200]}
        res_bay = measure_cargo_mod.measure_cargo(_with_data(base_asm, bad_bay_dict))
        self.assertFalse(res_bay["bayEnvelopeOk"])
        self.assertTrue(res_bay["bayEnvelopeViolations"])
        self.assertFalse(res_bay["ok"])

        # 3. Undersized 115 mm overhead bridge (275 - 160 = 115 mm < 150.114 mm).
        bridge_dict = _cargo_rig_design(bridge_z0=275.0)
        bridge_asm = _load_and_build(bridge_dict)
        res_bridge = measure_cargo_mod.measure_cargo(bridge_asm)
        self.assertFalse(res_bridge["passagesOk"])
        self.assertLess(res_bridge["minPassageClearanceMm"], 0.0)
        self.assertTrue(res_bridge["bayBlocked"])
        self.assertAlmostEqual(res_bridge["bayBlockages"][0]["minClearDzMm"], 115.0, places=1)
        self.assertIn("overhead_bridge", res_bridge["bayBlockages"][0]["blockingSolids"])
        self.assertFalse(res_bridge["ok"])

        # 4. Structural solid in ignoreSolids must hard-fail audit (even if passage otherwise passes).
        bad_ignore = _cargo_rig_design(bridge_z0=275.0)
        bad_ignore["cargo"]["passages"][0]["ignoreSolids"] = ["overhead_bridge"]
        res_ignore = measure_cargo_mod.measure_cargo(_with_data(bridge_asm, bad_ignore))
        self.assertFalse(res_ignore["ignoreAuditOk"])
        self.assertEqual(res_ignore["invalidIgnoredSolids"][0]["solid"], "overhead_bridge")
        self.assertFalse(res_ignore["passagesOk"])
        self.assertFalse(res_ignore["ok"])

        # 5. Single-piece payload mass (0.215 kg instead of 12 * 0.215 = 2.58 kg) must fail payloadMassOk.
        res_mass = measure_cargo_mod.measure_cargo(_with_data(base_asm, _cargo_rig_design(bridge_z0=475.0, capacity=12, payload_kg=0.215)))
        self.assertFalse(res_mass["payloadMassOk"])
        self.assertFalse(res_mass["ok"])

        # 6. Half-height walls (Z=340 mm) on a bay claiming Z=160..482 mm must fail bayContainmentOk.
        half_wall = _cargo_rig_design(bridge_z0=470.0, capacity=12, payload_kg=2.58, wall_z1=340.0, bay_z1=482.0)
        res_wall = measure_cargo_mod.measure_cargo(_load_and_build(half_wall))
        self.assertFalse(res_wall["bayContainmentOk"])
        self.assertTrue(res_wall["bayContainmentFailures"])
        self.assertFalse(res_wall["capacityOk"])
        self.assertFalse(res_wall["ok"])
        self.assertTrue(any("upper wall coverage" in f for f in res_wall["failures"]))

        # 7. Discrete-packing shortfall: tall narrow bay has volumetric estimate >= 6 but fits fewer discrete spheres.
        res_pack = measure_cargo_mod.measure_cargo(_with_data(base_asm, _cargo_rig_design(bridge_z0=475.0, capacity=20, payload_kg=4.30)))
        self.assertGreaterEqual(res_pack["packedCapacityEstimate"], 20)
        self.assertLess(res_pack["packedGridCount"], 20)
        self.assertFalse(res_pack["capacityOk"])
        self.assertFalse(res_pack["ok"])
        self.assertTrue(any("discrete packed count" in f for f in res_pack["failures"]))

    def test_stepped_floor_and_partial_baffle_do_not_false_positive_bay_blockage(self):
        """Control: stepped hopper floor and partial side baffle leave a contiguous path and pass."""
        d = _cargo_rig_design(bridge_z0=475.0, capacity=10, payload_kg=2.15)
        # Replace overhead bridge with a stepped floor lip and a partial side wall on +Y only.
        d["solids"] = [s for s in d["solids"] if s["name"] != "overhead_bridge"]
        d["contacts"] = [c for c in d["contacts"] if "overhead_bridge" not in c["pair"]]
        d["solids"].extend([
            {"name": "stepped_lip", "group": "chassis", "shape": {"kind": "box", "fromMm": [-265, -265, 160], "toMm": [-180, 265, 220]}},
            {"name": "side_baffle", "group": "chassis", "shape": {"kind": "box", "fromMm": [-60, 180, 160], "toMm": [40, 265, 450]}},
        ])
        d["contacts"].extend([
            {"pair": ["stepped_lip", "hopper_floor"]},
            {"pair": ["side_baffle", "hopper_floor"]},
        ])
        d["cargo"]["passages"][0]["waypointsMm"] = [[130, -40, 240], [-90, -40, 240]]
        res = measure_cargo_mod.measure_cargo(_load_and_build(d))
        self.assertFalse(res["bayBlocked"], res["bayBlockages"])
        self.assertTrue(res["ok"], res["failures"])

    def test_non_sphere_cylinder_turn_and_ring_slot_orientation_checks(self):
        """Catches non-sphere cylinders sneaking through tight turns or wide rings sneaking through narrow slots."""
        # L-shaped 150x150 mm chute: straight leg passes a 114x300 mm cylinder, tight 90-deg corner fails!
        cyl_base = {
            "schema": "frc-design-kernel/design@1",
            "name": "cyl_chute",
            "units": {"length": "mm", "mass": "kg"},
            "groups": {"chute": {"role": "structure", "massKg": 10.0}, "pay": {"role": "payload", "massKg": 0.6}},
            "solids": [
                {"name": "wall_neg_y", "group": "chute", "shape": {"kind": "box", "fromMm": [-300, -100, 0], "toMm": [100, -75, 200]}},
                {"name": "wall_pos_x", "group": "chute", "shape": {"kind": "box", "fromMm": [75, -100, 0], "toMm": [100, 300, 200]}},
                {"name": "wall_corner_in", "group": "chute", "shape": {"kind": "box", "fromMm": [-300, 75, 0], "toMm": [-75, 300, 200]}},
                {"name": "floor", "group": "chute", "shape": {"kind": "box", "fromMm": [-300, -100, -10], "toMm": [100, 300, 0]}},
                {"name": "cyl_piece", "group": "pay", "shape": {"kind": "cylinder", "fromMm": [-200, 0, 100], "toMm": [-200, 0, 110], "radiusMm": 5}},
            ],
            "cargo": {
                "group": "pay",
                "capacity": 1,
                "pieceShape": "cylinder",
                "pieceNarrowMm": 114.0,
                "pieceDimensionsMm": {"diameterMm": 114.0, "lengthMm": 300.0},
                "pieceVolumeMm3": 3062000.0,
                "bays": [{"name": "chute_bay", "fromMm": [-280, -75, 0], "toMm": [75, 280, 200]}],
                "passages": [{"name": "straight_leg", "waypointsMm": [[-220, 0, 100], [-100, 0, 100]]}],
            },
        }
        res_straight = measure_cargo_mod.measure_cargo(_load_and_build(cyl_base))
        self.assertTrue(res_straight["passagesOk"], res_straight["passages"])

        cyl_turn = copy.deepcopy(cyl_base)
        cyl_turn["cargo"]["passages"] = [{"name": "tight_turn", "waypointsMm": [[-220, 0, 100], [0, 0, 100], [0, 220, 100]]}]
        res_turn = measure_cargo_mod.measure_cargo(_load_and_build(cyl_turn))
        self.assertFalse(res_turn["passagesOk"])
        self.assertLess(res_turn["minPassageClearanceMm"], 0.0)

        # Ring (OD=355, ID=254, thickness=50): fits in 380mm-wide x 70mm-tall slot, fails 220mm-wide slot.
        ring_base = {
            "schema": "frc-design-kernel/design@1",
            "name": "ring_slot",
            "units": {"length": "mm", "mass": "kg"},
            "groups": {"frame": {"role": "structure", "massKg": 10.0}, "pay": {"role": "payload", "massKg": 0.25}},
            "solids": [
                {"name": "floor", "group": "frame", "shape": {"kind": "box", "fromMm": [-250, -250, 0], "toMm": [250, 250, 10]}},
                {"name": "ceiling", "group": "frame", "shape": {"kind": "box", "fromMm": [-250, -250, 80], "toMm": [250, 250, 90]}},
                {"name": "side_l", "group": "frame", "shape": {"kind": "box", "fromMm": [-250, 190, 10], "toMm": [250, 250, 80]}},
                {"name": "side_r", "group": "frame", "shape": {"kind": "box", "fromMm": [-250, -250, 10], "toMm": [250, -190, 80]}},
                {"name": "ring_p", "group": "pay", "shape": {"kind": "box", "fromMm": [0, 0, 20], "toMm": [10, 10, 30]}},
            ],
            "cargo": {
                "group": "pay",
                "capacity": 1,
                "pieceShape": "ring",
                "pieceNarrowMm": 50.0,
                "pieceDimensionsMm": {"diameterMm": 355.0, "innerDiameterMm": 254.0, "thicknessMm": 50.0},
                "pieceVolumeMm3": 2471500.0,
                "bays": [{"name": "slot", "fromMm": [-220, -190, 10], "toMm": [220, 190, 80]}],
                "passages": [{"name": "slot_feed", "waypointsMm": [[-100, 0, 45], [100, 0, 45]]}],
            },
        }
        res_ring_ok = measure_cargo_mod.measure_cargo(_load_and_build(ring_base))
        self.assertTrue(res_ring_ok["passagesOk"], res_ring_ok["passages"])

        ring_narrow = copy.deepcopy(ring_base)
        ring_narrow["solids"][2]["shape"]["fromMm"] = [-250, 110, 10]
        ring_narrow["solids"][3]["shape"]["toMm"] = [250, -110, 80]
        res_ring_fail = measure_cargo_mod.measure_cargo(_load_and_build(ring_narrow))
        self.assertFalse(res_ring_fail["passagesOk"])
        self.assertLess(res_ring_fail["minPassageClearanceMm"], 0.0)

    def test_lower_concept_with_piece_metrics_scaffolds_valid_cargo(self):
        """Catches broken concept_lower_cargo scaffolding or invalid design@1 cargo output."""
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
        self.assertIn("cargo", design_dict)
        self.assertEqual(design_dict["cargo"]["capacity"], 3)
        self.assertEqual(design_dict["groups"]["payload"]["carriedBy"], "storage")
        solid_names = {s["name"] for s in design_dict["solids"]}
        for panel in ("hopper_floor", "hopper_wall_front", "hopper_wall_back", "hopper_wall_left", "hopper_wall_right"):
            self.assertIn(panel, solid_names)
        payload_solids = [s for s in design_dict["solids"] if s["group"] == "payload"]
        self.assertEqual(len(payload_solids), 3)
        asm = _load_and_build(design_dict)
        res = measure_cargo_mod.measure_cargo(asm)
        self.assertTrue(res["bayContainmentOk"], res["bayContainmentFailures"])
        self.assertGreaterEqual(res["packedGridCount"], 3)
        self.assertTrue(res["ok"], res["failures"])

    def test_conceptual_hopper_bounds_stowed_slots_and_open_top_panels(self):
        """Catches conceptual hopper slots floating above stowed_height_m, overlapping, or missing 5-panel bin."""
        raw = json.loads(CONCEPT_EXAMPLE.read_text(encoding="utf-8"))
        raw["body"]["stowedHeight"] = {"value": 0.50, "unit": "m", "label": "assumed", "basis": "compact"}
        raw["storage"]["capacity"] = {"orb": {"value": 32, "unit": "pieces", "label": "assumed", "basis": "dense"}}
        raw["inputs"][0]["pieces"] = ["orb"]
        raw["outputs"][0]["pieces"] = ["orb"]
        spec = concept_to_robot_spec(parse_concept(raw))
        r = 0.075
        bounds = compute_concept_hopper_bounds(spec)
        self.assertGreaterEqual(bounds["fromM"][2], max(0.12, spec.ground_clearance_m + 0.055) - 1e-6)
        self.assertLessEqual(bounds["toM"][2], spec.stowed_height_m - 0.008 + 1e-6)
        self.assertIsNotNone(bounds["keepOutPocket"])

        slots = _hopper_slots(spec, piece_radius_m=r)
        self.assertGreater(len(slots), 0)
        z_cap = spec.stowed_height_m - r - 0.004
        for sx, sy, sz in slots:
            self.assertGreaterEqual(sx, bounds["fromM"][0] + r - 1e-5)
            self.assertLessEqual(sx, bounds["toM"][0] - r + 1e-5)
            self.assertGreaterEqual(sy, bounds["fromM"][1] + r - 1e-5)
            self.assertLessEqual(sy, bounds["toM"][1] - r + 1e-5)
            self.assertGreaterEqual(sz, bounds["fromM"][2] + r - 1e-5)
            self.assertLessEqual(sz, z_cap + 1e-5)
        for i in range(len(slots)):
            for j in range(i + 1, len(slots)):
                self.assertGreaterEqual(math.dist(slots[i], slots[j]), 2.0 * r + 0.0019)

        entry = RobotEntry(
            id="bot_a", alliance="BLUE", slot=1, spec=spec,
            policy=None, start_xy=(0.0, 0.0), start_yaw_rad=0.0,
        )
        meshes = build_world_viewer_meshes(None, robots=(entry,))
        mesh_names = {m["name"] for m in meshes}
        for suf in ("hopper_floor", "hopper_wall_pos_x", "hopper_wall_neg_x", "hopper_wall_pos_y", "hopper_wall_neg_y"):
            self.assertIn(f"bot_a_{suf}", mesh_names)
        self.assertNotIn("bot_a_hopper", mesh_names)

        xml = Element("mujoco", model="hop_test")
        world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
        add_concept_bot_xml(world, motors, xml, entry)
        xml_str = tostring(xml, encoding="unicode")
        for suf in ("hopper_floor", "hopper_wall_pos_x", "hopper_wall_neg_x", "hopper_wall_pos_y", "hopper_wall_neg_y"):
            self.assertIn(f'name="bot_a_{suf}"', xml_str)


if __name__ == "__main__":
    unittest.main()
