"""Tests for frc-design-kernel/concept@1, concept_lower, 3D envelope measurement and Pages output."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import frc_design_kernel as kernel
from frc_design_kernel import DesignError, load_concept, lower_concept_to_design
from frc_design_kernel.measure import jobs as measure_jobs
from frc_design_kernel.source.concept import parse_concept
from frc_design_kernel.trials.concept_spec import concept_to_robot_spec

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "concept" / "turret-cycler.json"


class ConceptModelTests(unittest.TestCase):
    def test_mixed_units_normalize_to_exact_si(self):
        """Catches unit conversion drift or lost authored metadata in load_concept."""
        concept = load_concept(EXAMPLE)
        self.assertEqual(concept.id, "turret-cycler")
        self.assertAlmostEqual(concept.si["body"]["frameLength"].value, 28 * 0.0254, places=9)
        self.assertEqual(concept.si["body"]["frameLength"].authored_unit, "in")
        self.assertAlmostEqual(concept.si["inputs"][0]["width"].value, 0.5, places=9)
        self.assertEqual(concept.si["inputs"][0]["width"].authored_unit, "mm")
        self.assertAlmostEqual(concept.si["mass"].low, 95 * 0.45359237, places=6)
        self.assertAlmostEqual(concept.si["mass"].high, 115 * 0.45359237, places=6)
        self.assertAlmostEqual(concept.si["drive"]["topSpeed"].value, 15 * 0.3048, places=9)

    def test_invalid_unit_and_bounds_controls_fail(self):
        """Catches concept validation failing to reject wrong dimensions or inverted bounds."""
        raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))

        wrong_unit = copy.deepcopy(raw)
        wrong_unit["body"]["frameLength"]["unit"] = "kg"
        with self.assertRaises(DesignError):
            parse_concept(wrong_unit)

        inverted = copy.deepcopy(raw)
        inverted["mass"] = {"min": 120, "max": 90, "unit": "lb", "label": "assumed", "basis": "inverted"}
        with self.assertRaises(DesignError):
            parse_concept(inverted)

        short_max = copy.deepcopy(raw)
        short_max["body"]["maxHeight"]["value"] = 20
        with self.assertRaises(DesignError):
            parse_concept(short_max)

        no_slew = copy.deepcopy(raw)
        del no_slew["outputs"][0]["ranged"]["turretSlew"]
        with self.assertRaises(DesignError):
            parse_concept(no_slew)

    def test_concept_to_robot_spec_matches_si(self):
        """Catches mismatch between concept@1 SI values and ConceptRobotSpec."""
        concept = load_concept(EXAMPLE)
        spec = concept_to_robot_spec(concept)
        self.assertEqual(spec.id, "turret-cycler")
        self.assertAlmostEqual(spec.frame_x_m, 28 * 0.0254, places=6)
        self.assertAlmostEqual(spec.bumper_m, 3 * 0.0254, places=6)
        self.assertAlmostEqual(spec.top_speed_mps, 15 * 0.3048, places=6)
        self.assertEqual(spec.capacity, 3)
        self.assertTrue(spec.output.has_turret)
        self.assertTrue(spec.output.fires_while_moving)

    def test_lowered_design_builds_with_zero_floating_and_envelope_control(self):
        """Catches lowered blockouts that float, collide, drift in mass, or miss envelope growth."""
        concept = load_concept(EXAMPLE)
        design_dict = lower_concept_to_design(concept)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "design.json"
            path.write_text(json.dumps(design_dict, indent=2), encoding="utf-8")
            loaded = kernel.load(path)
            assembly = kernel.build(loaded)

            att_job = measure_jobs.normalized(assembly.data, {"kind": "attachment"})
            att = measure_jobs.perform(assembly, att_job)
            self.assertEqual(att["notConnectedToBase"], [])
            self.assertEqual([m for m in att["mounts"] if m["pointToOnMm"] > 1e-3], [])

            clr_job = measure_jobs.normalized(assembly.data, {"kind": "clearance", "pose": "stowed", "minGapMm": 1.0})
            clr = measure_jobs.perform(assembly, clr_job)
            self.assertFalse(any(p["closerThanMinGap"] for p in clr["pairs"]))

            for m_name in ("acquire", "transfer", "deliver", "park", "service_output"):
                m_job = measure_jobs.normalized(assembly.data, {"kind": "clearance", "motion": m_name, "minGapMm": 1.0})
                share = measure_jobs.perform_share(assembly, m_job, (0, 1))
                res = measure_jobs.combined(assembly.data, m_job, None, [share])
                self.assertFalse(any(p["closerThanMinGap"] for p in res["pairs"]), f"motion {m_name} collided: {res['pairs']}")

            w_job = measure_jobs.normalized(assembly.data, {"kind": "withdrawal", "motion": "service_output"})
            w_res = measure_jobs.perform(assembly, w_job)
            self.assertGreater(w_res["smallestBoxGapMm"], 1.0)

            mass_job = measure_jobs.normalized(assembly.data, {"kind": "mass"})
            mass = measure_jobs.perform(assembly, mass_job)
            self.assertAlmostEqual(mass["rangeKg"][0], concept.si["mass"].low, delta=0.2)
            self.assertAlmostEqual(mass["rangeKg"][1], concept.si["mass"].high, delta=0.2)

            env_job = measure_jobs.normalized(assembly.data, {"kind": "envelope"})
            env = measure_jobs.perform(assembly, env_job)
            self.assertAlmostEqual(env["stowedHeightMm"], 24 * 25.4, delta=0.5)
            self.assertAlmostEqual(env["maxHeightMm"], 30 * 25.4, delta=0.5)
            self.assertAlmostEqual(env["frameLengthMm"], 28 * 25.4, delta=0.5)
            self.assertAlmostEqual(env["frameWidthMm"], 28 * 25.4, delta=0.5)
            self.assertAlmostEqual(env["bumperLengthMm"], 34 * 25.4, delta=0.5)
            self.assertLessEqual(env["maxReachMm"], 6 * 25.4 + 0.5)

            # Failing control: grow output_carriage top Z by +100 mm -> envelope reflects exact growth.
            grown = copy.deepcopy(design_dict)
            for solid in grown["solids"]:
                if solid["name"] == "output_carriage":
                    solid["shape"]["toMm"][2] += 100.0
            grown_path = Path(folder) / "grown.json"
            grown_path.write_text(json.dumps(grown, indent=2), encoding="utf-8")
            grown_asm = kernel.build(kernel.load(grown_path))
            grown_env = measure_jobs.perform(grown_asm, measure_jobs.normalized(grown_asm.data, {"kind": "envelope"}))
            self.assertAlmostEqual(grown_env["stowedHeightMm"], env["stowedHeightMm"] + 100.0, delta=0.5)
            self.assertAlmostEqual(grown_env["maxHeightMm"], env["maxHeightMm"] + 100.0, delta=0.5)

    def test_pages_build_includes_robot_concept(self):
        """Catches broken Pages reference rendering for robot-concept.html."""
        pages_dir = str(ROOT / ".github" / "pages")
        sys.path.insert(0, pages_dir)
        try:
            import build as pages_build
            import reference as pages_ref
            with tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "concept"
                pages_build.write_concept(out)
                self.assertTrue((out / "concept.schema.json").is_file())
                self.assertTrue((out / "turret-cycler.json").is_file())
                self.assertTrue((out / "turret-cycler-lowered.json").is_file())
                schema = json.loads((out / "concept.schema.json").read_text(encoding="utf-8"))
                example = json.loads((out / "turret-cycler.json").read_text(encoding="utf-8"))
                rendered = pages_ref.concept_reference(schema, example)
                self.assertIn("frc-design-kernel/concept@1", rendered["fields"])
                self.assertIn("concept-quantity", rendered["definitions"])
                template = (ROOT / ".github" / "pages" / "robot-concept.html").read_text(encoding="utf-8")
                from string import Template
                html = Template(template).substitute(rendered)
                self.assertIn("frc-design-kernel/concept@1", html)
        finally:
            if pages_dir in sys.path:
                sys.path.remove(pages_dir)


if __name__ == "__main__":
    unittest.main()
