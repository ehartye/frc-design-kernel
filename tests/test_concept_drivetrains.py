"""Tests for swerve (default), differential/tank, mecanum, and other concept drivetrains."""

import copy
import json
from math import atan2, cos, pi, sin
from pathlib import Path
import tempfile
import unittest
from xml.etree.ElementTree import Element, SubElement, fromstring, tostring

import frc_design_kernel as kernel
from frc_design_kernel import DesignError, lower_concept_to_design
from frc_design_kernel.measure import jobs as measure_jobs
from frc_design_kernel.trials import ready as ready_report
from frc_design_kernel.source.concept import parse_concept
from frc_design_kernel.trials.concept_drive import (
    DIFF_DROP_CENTER_M,
    DIFF_OMEGA_WEIGHT,
    MECANUM_OMEGA_BUDGET,
    differential_drive_3d,
    mecanum_drive_3d,
    plan_differential_command,
    step_drive_kinematic,
)
from frc_design_kernel.trials.concept_mujoco_setup import add_concept_bot_xml
from frc_design_kernel.trials.concept_spec import (
    GRAVITY,
    RobotEntry,
    concept_to_robot_spec,
    heading_error,
)
from tests.test_concept_collisions import _scorer_policy

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "concept" / "turret-cycler.json"


def _has_mujoco() -> bool:
    try:
        import mujoco  # noqa: F401
        return True
    except ImportError:
        return False


def _raw_example() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _spec_for(drive_type: str | None = None, *, strafe_mps: float | None = None,
              top_mps: float = 4.0, accel_mps2: float = 6.0, rot_deg_s: float = 360.0):
    raw = _raw_example()
    if drive_type is None:
        raw["drive"].pop("type", None)
    else:
        raw["drive"]["type"] = drive_type
    raw["drive"]["topSpeed"] = {"value": top_mps, "unit": "m/s", "label": "assumed", "basis": "Test speed."}
    raw["drive"]["accel"] = {"value": accel_mps2, "unit": "m/s2", "label": "assumed", "basis": "Test accel."}
    raw["drive"]["rotation"] = {"value": rot_deg_s, "unit": "deg/s", "label": "assumed", "basis": "Test rot."}
    if strafe_mps is not None:
        raw["drive"]["strafeSpeed"] = {"value": strafe_mps, "unit": "m/s", "label": "assumed", "basis": "Test strafe."}
    return concept_to_robot_spec(parse_concept(raw))


def _flat_arena_xml(entry: RobotEntry, step_dt: float = 0.004) -> str:
    xml = Element("mujoco", model="drivetrain-test")
    SubElement(xml, "compiler", angle="degree")
    SubElement(xml, "option", timestep=f"{step_dt:.6g}", gravity=f"0 0 -{GRAVITY}", integrator="implicitfast")
    world = SubElement(xml, "worldbody")
    motors = SubElement(xml, "actuator")
    SubElement(world, "geom", name="floor", type="plane", size="10 10 0.1", contype="7", conaffinity="7",
               friction="1.0 0.005 0.0001")
    add_concept_bot_xml(world, motors, xml, entry)
    return tostring(xml, encoding="unicode")


def _entry_for(spec, yaw_rad: float = 0.0) -> RobotEntry:
    return RobotEntry(
        id="B1", alliance="BLUE", slot=1, spec=spec,
        policy=_scorer_policy(), start_xy=(0.0, 0.0), start_yaw_rad=yaw_rad,
    )


class ConceptDrivetrainSchemaTests(unittest.TestCase):
    def test_omitted_drive_type_defaults_to_swerve(self):
        """Catches schema or parser rejecting omitted drive.type or losing the swerve default."""
        raw = _raw_example()
        raw["drive"].pop("type", None)
        concept = parse_concept(raw)
        self.assertNotIn("type", concept.raw["drive"])
        self.assertEqual(concept.si["drive"]["type"], "swerve")
        spec = concept_to_robot_spec(concept)
        self.assertEqual(spec.drive_type, "swerve")
        self.assertEqual(spec.canonical_drive_type, "swerve")
        self.assertAlmostEqual(spec.effective_strafe_speed_mps, spec.top_speed_mps, places=9)

    def test_tank_aliases_differential_and_preserves_authored_type(self):
        """Catches loss of authored tank/differential spelling or broken canonical aliasing."""
        for authored in ("tank", "differential"):
            raw = _raw_example()
            raw["drive"]["type"] = authored
            concept = parse_concept(raw)
            self.assertEqual(concept.raw["drive"]["type"], authored)
            self.assertEqual(concept.si["drive"]["type"], authored)
            spec = concept_to_robot_spec(concept)
            self.assertEqual(spec.drive_type, authored)
            self.assertEqual(spec.canonical_drive_type, "differential")
            self.assertEqual(spec.effective_strafe_speed_mps, 0.0)

    def test_strafe_speed_rejected_on_non_mecanum_and_defaulted_on_mecanum(self):
        """Catches strafeSpeed leaking onto swerve/differential/tank or wrong mecanum default."""
        for bad_type in (None, "swerve", "differential", "tank"):
            raw = _raw_example()
            if bad_type is None:
                raw["drive"].pop("type", None)
            else:
                raw["drive"]["type"] = bad_type
            raw["drive"]["strafeSpeed"] = {"value": 3.0, "unit": "m/s", "label": "assumed", "basis": "Invalid."}
            with self.assertRaises(DesignError) as ctx:
                parse_concept(raw)
            self.assertIn("mecanum", str(ctx.exception))

        # Control: mecanum without strafeSpeed defaults to 0.80 * topSpeed.
        mec_default = _spec_for("mecanum", top_mps=5.0)
        self.assertAlmostEqual(mec_default.effective_strafe_speed_mps, 4.0, places=9)

        # Control: mecanum with explicit strafeSpeed preserves authored SI value.
        mec_custom = _spec_for("mecanum", top_mps=5.0, strafe_mps=3.2)
        self.assertAlmostEqual(mec_custom.effective_strafe_speed_mps, 3.2, places=9)

        # Control: other accepts strafeSpeed, yet effective_strafe_speed_mps stays top_speed_mps fallback.
        other_spec = _spec_for("other", top_mps=4.5, strafe_mps=2.5)
        self.assertAlmostEqual(other_spec.strafe_speed_mps, 2.5, places=9)
        self.assertAlmostEqual(other_spec.effective_strafe_speed_mps, 4.5, places=9)

    def test_invalid_drive_type_rejected(self):
        """Catches schema accepting unknown drivetrain names."""
        raw = _raw_example()
        raw["drive"]["type"] = "hovercraft"
        with self.assertRaises(DesignError):
            parse_concept(raw)


class ConceptDrivetrainKinematicTests(unittest.TestCase):
    def test_differential_has_zero_lateral_velocity_and_swerve_control_strafes(self):
        """Catches skid-steer differential robots leaking sideways body velocity."""
        diff = _spec_for("differential", top_mps=4.0, accel_mps2=8.0, rot_deg_s=360.0)
        swerve = _spec_for("swerve", top_mps=4.0, accel_mps2=8.0, rot_deg_s=360.0)
        yaw = 0.3
        # Command pure sideways world velocity relative to current yaw.
        lat_cmd = (-sin(yaw) * 3.0, cos(yaw) * 3.0)
        nvx, nvy, nyaw = step_drive_kinematic(diff, 0.0, 0.0, yaw, lat_cmd, yaw, 0.05, True)
        v_lat_diff = -nvx * sin(nyaw) + nvy * cos(nyaw)
        self.assertAlmostEqual(v_lat_diff, 0.0, places=12)

        # Failing control: swerve commanded with the same pure lateral velocity produces large v_lat.
        svx, svy, syaw = step_drive_kinematic(swerve, 0.0, 0.0, yaw, lat_cmd, yaw, 0.05, True)
        v_lat_swerve = -svx * sin(syaw) + svy * cos(syaw)
        self.assertGreater(abs(v_lat_swerve), 0.3)

    def test_differential_pivot_bidirectional_and_port_align_rules(self):
        """Catches broken >55 deg pivot gate, missing reverse selection, or ignored port alignment."""
        diff = _spec_for("tank", top_mps=4.0, accel_mps2=6.0, rot_deg_s=360.0)

        # Bidirectional reverse: moving opposite current heading picks negative v_fwd without 180 deg turn.
        v_fwd, omega = plan_differential_command(diff, 0.0, (-3.0, 0.0), 0.0)
        self.assertLess(v_fwd, -2.5)
        self.assertAlmostEqual(omega, 0.0, places=9)

        # > 55 deg error pivots in place (v_fwd == 0, omega != 0).
        angle_70 = 70.0 * pi / 180.0
        v_piv, w_piv = plan_differential_command(diff, 0.0, (cos(angle_70) * 3.0, sin(angle_70) * 3.0), angle_70)
        self.assertEqual(v_piv, 0.0)
        self.assertGreater(w_piv, 0.0)

        # Coupling budget <= 1 at 35 deg error while moving.
        angle_35 = 35.0 * pi / 180.0
        v_c, w_c = plan_differential_command(diff, 0.0, (cos(angle_35) * 4.0, sin(angle_35) * 4.0), angle_35)
        budget = abs(v_c) / diff.top_speed_mps + DIFF_OMEGA_WEIGHT * abs(w_c) / diff.rot_rad_s
        self.assertLessEqual(budget, 1.0 + 1e-9)

        # Near port (<= 0.9 m) with explicit tgt_yaw aligns port yaw instead of driving forward blindly.
        v_near, w_near = plan_differential_command(
            diff, 0.0, (2.0, 0.0), pi / 2.0, explicit_yaw=True, dist_to_goal=0.5,
        )
        self.assertEqual(v_near, 0.0)
        self.assertGreater(w_near, 0.0)

        # Far from side-face port (> 0.9 m) drives longitudinally straight toward waypoint.
        v_far, w_far = plan_differential_command(
            diff, 0.0, (2.0, 0.0), pi / 2.0, explicit_yaw=True, dist_to_goal=2.5,
        )
        self.assertGreater(v_far, 1.5)
        self.assertAlmostEqual(w_far, 0.0, places=9)

    def test_mecanum_anisotropic_strafe_accel_and_saturation_budget(self):
        """Catches isotropic mecanum speed leaks, wrong accel scaling, or violated X-budget."""
        mec = _spec_for("mecanum", top_mps=4.0, strafe_mps=2.4, accel_mps2=5.0, rot_deg_s=360.0)
        dt = 0.05

        # Single step pure strafe obeys anisotropic accel ay <= accel * (vy_max / vx_max).
        _, nvy, _ = step_drive_kinematic(mec, 0.0, 0.0, 0.0, (0.0, 4.0), 0.0, dt, True)
        ay_max = 5.0 * (2.4 / 4.0)
        self.assertAlmostEqual(nvy, ay_max * dt, places=9)

        # Sustained pure strafe clamps at effective_strafe_speed_mps (2.4 < 4.0).
        vx, vy, yaw = 0.0, 0.0, 0.0
        for _ in range(40):
            vx, vy, yaw = step_drive_kinematic(mec, vx, vy, yaw, (0.0, 4.0), 0.0, dt, True)
        self.assertAlmostEqual(vy, 2.4, places=6)
        self.assertAlmostEqual(vx, 0.0, places=9)

        # Moving + large yaw error reserves up to 0.5 * rot_rad_s and respects total budget <= 1.
        mvx, mvy, myaw = step_drive_kinematic(mec, 0.0, 0.0, 0.0, (4.0, 2.4), pi, 0.1, True)
        omega_used = abs(heading_error(myaw, 0.0)) / 0.1
        self.assertAlmostEqual(omega_used, 0.5 * mec.rot_rad_s, places=6)

        # Converged moving + rotation keeps total budget <= 1.0.
        vx, vy, yaw = 0.0, 0.0, 0.0
        for _ in range(50):
            vx, vy, yaw = step_drive_kinematic(mec, vx, vy, yaw, (4.0, 2.4), yaw + pi, 0.05, True)
        c, s = cos(yaw), sin(yaw)
        vbx = c * vx + s * vy
        vby = -s * vx + c * vy
        total = abs(vbx) / 4.0 + abs(vby) / 2.4 + MECANUM_OMEGA_BUDGET * 0.5
        self.assertLessEqual(total, 1.0 + 1e-6)

        # Stopped robot gets full rot_rad_s.
        _, _, syaw = step_drive_kinematic(mec, 0.0, 0.0, 0.0, (0.0, 0.0), pi, 0.05, True)
        self.assertAlmostEqual(heading_error(syaw, 0.0) / 0.05, mec.rot_rad_s, places=6)


class ConceptDrivetrainLoweringTests(unittest.TestCase):
    def test_lower_all_drive_types_zero_floating_and_expected_solids(self):
        """Catches floating wheel solids, wrong drive keys, or missing turns across drive types."""
        cases = (
            (None, "swerve_drive", 4, {"module_fl", "module_fr", "module_bl", "module_br"}),
            ("swerve", "swerve_drive", 4, {"module_fl", "module_fr", "module_bl", "module_br"}),
            ("differential", "differential_drive", 6, {"wheel_fl", "wheel_ml", "wheel_bl", "wheel_fr", "wheel_mr", "wheel_br"}),
            ("tank", "differential_drive", 6, {"wheel_fl", "wheel_ml", "wheel_bl", "wheel_fr", "wheel_mr", "wheel_br"}),
            ("mecanum", "mecanum_drive", 4, {"mecanum_fl", "mecanum_fr", "mecanum_bl", "mecanum_br"}),
            ("other", "drivetrain", 4, {"module_fl", "module_fr", "module_bl", "module_br"}),
        )
        for drive_type, expected_key, expected_count, expected_solids in cases:
            with self.subTest(drive_type=drive_type):
                raw = _raw_example()
                if drive_type is None:
                    raw["drive"].pop("type", None)
                else:
                    raw["drive"]["type"] = drive_type
                design_dict = lower_concept_to_design(parse_concept(raw))
                self.assertIn(expected_key, design_dict["drives"])
                self.assertEqual(design_dict["drives"][expected_key]["count"], expected_count)
                turn_solids = {t["solid"] for t in design_dict["drives"][expected_key]["turns"]}
                self.assertEqual(turn_solids, expected_solids)
                solid_names = {s["name"] for s in design_dict["solids"]}
                self.assertTrue(expected_solids.issubset(solid_names))
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / "design.json"
                    path.write_text(json.dumps(design_dict, indent=2), encoding="utf-8")
                    asm = kernel.build(kernel.load(path))
                    att = measure_jobs.perform(asm, measure_jobs.normalized(asm.data, {"kind": "attachment"}))
                    self.assertEqual(att["notConnectedToBase"], [])
                    clr = measure_jobs.perform(asm, measure_jobs.normalized(asm.data, {"kind": "clearance", "pose": "stowed", "minGapMm": 1.0}))
                    self.assertFalse(any(p["closerThanMinGap"] for p in clr["pairs"]), f"{drive_type}: {clr['pairs']}")
                    rep = ready_report.report(asm)
                    self.assertEqual(rep["drivesNotOnASolid"], [])

        # Control: floating wheel solid fails attachment check.
        raw = _raw_example()
        raw["drive"]["type"] = "differential"
        broken = lower_concept_to_design(parse_concept(raw))
        broken["contacts"] = [c for c in broken["contacts"] if "wheel_ml" not in c["pair"]]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.json"
            path.write_text(json.dumps(broken, indent=2), encoding="utf-8")
            asm = kernel.build(kernel.load(path))
            att = measure_jobs.perform(asm, measure_jobs.normalized(asm.data, {"kind": "attachment"}))
            disconnected = {item["solid"] if isinstance(item, dict) else item for item in att["notConnectedToBase"]}
            self.assertIn("wheel_ml", disconnected)


@unittest.skipUnless(_has_mujoco(), "mujoco extra not installed")
class ConceptDrivetrainMujocoTests(unittest.TestCase):
    def test_differential_xml_and_3d_straight_turn_and_non_strafe(self):
        """Catches missing 6-wheel drop-center geometry, stray azimuth joints, or sideways slipping."""
        import mujoco

        spec = _spec_for("differential", top_mps=3.5, accel_mps2=6.0, rot_deg_s=360.0)
        entry = _entry_for(spec)
        xml_str = _flat_arena_xml(entry)
        root = fromstring(xml_str)
        jnames = {j.attrib["name"] for j in root.iter("joint")}
        self.assertFalse(any("azimuth" in j for j in jnames))
        for i in range(6):
            self.assertIn(f"B1{i}spin", jnames)

        model = mujoco.MjModel.from_xml_string(xml_str)
        # Verify 2 mm drop-center on middle axle (i in (1, 4)).
        for i in (0, 2, 3, 5):
            self.assertAlmostEqual(float(model.body(f"B1{i}tire").pos[2]), 0.0, places=6)
        for i in (1, 4):
            self.assertAlmostEqual(float(model.body(f"B1{i}tire").pos[2]), -DIFF_DROP_CENTER_M, places=6)

        # 1) Straight drive along +X.
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
        for _ in range(300):
            differential_drive_3d(model, data, "B1", spec, (2.5, 0.0), 0.0, enabled=True)
            mujoco.mj_step(model, data)
        x_straight, y_straight = float(data.body("B1").xpos[0]), float(data.body("B1").xpos[1])
        self.assertGreater(x_straight, 1.0)
        self.assertLess(abs(y_straight), 0.15)

        # 2) In-place pivot toward +90 deg.
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
        for _ in range(250):
            differential_drive_3d(model, data, "B1", spec, (0.0, 0.0), pi / 2.0, enabled=True)
            mujoco.mj_step(model, data)
        rot = data.body("B1").xmat.reshape(3, 3)
        yaw_turn = atan2(float(rot[1, 0]), float(rot[0, 0]))
        self.assertGreater(yaw_turn, 0.6)

        # 3) Non-strafe control: commanding pure +Y causes robot to turn first, not slide sideways at yaw ~ 0.
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
        for _ in range(80):
            differential_drive_3d(model, data, "B1", spec, (0.0, 2.5), 0.0, enabled=True)
            mujoco.mj_step(model, data)
        self.assertLess(abs(float(data.body("B1").xpos[1])), 0.12)
        rot = data.body("B1").xmat.reshape(3, 3)
        self.assertGreater(abs(atan2(float(rot[1, 0]), float(rot[0, 0]))), 0.15)

    def test_mecanum_xml_and_3d_lateral_strafe_without_yaw(self):
        """Catches broken ball-joint mecanum roller frame causing zero strafe or spurious spinning."""
        import mujoco

        spec = _spec_for("mecanum", top_mps=3.5, strafe_mps=2.8, accel_mps2=6.0, rot_deg_s=360.0)
        entry = _entry_for(spec)
        xml_str = _flat_arena_xml(entry)
        root = fromstring(xml_str)
        for i in range(4):
            j = root.find(f".//joint[@name='B1{i}ball']")
            self.assertIsNotNone(j)
            self.assertEqual(j.attrib["type"], "ball")
            g = root.find(f".//geom[@name='B1{i}tire']")
            self.assertEqual(g.attrib["type"], "sphere")

        model = mujoco.MjModel.from_xml_string(xml_str)
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
        for _ in range(350):
            data.qfrc_applied[:] = 0.0
            mecanum_drive_3d(model, data, "B1", (0.0, 2.2), 0.0, spec=spec, enabled=True)
            mujoco.mj_step(model, data)
        x_end, y_end = float(data.body("B1").xpos[0]), float(data.body("B1").xpos[1])
        rot = data.body("B1").xmat.reshape(3, 3)
        yaw_end = atan2(float(rot[1, 0]), float(rot[0, 0]))
        self.assertGreater(y_end, 0.5)
        self.assertLess(abs(x_end), 0.15)
        self.assertLess(abs(yaw_end), 0.15)

        # Control: disabled mecanum zeroes qfrc_applied on all 4 ball joints.
        mecanum_drive_3d(model, data, "B1", (0.0, 2.2), 0.5, spec=spec, enabled=False)
        for i in range(4):
            dof = int(model.joint(f"B1{i}ball").dofadr[0])
            self.assertTrue(all(abs(float(v)) == 0.0 for v in data.qfrc_applied[dof:dof + 3]))

    def test_swerve_xml_unchanged(self):
        """Catches accidental regression to swerve corner azimuth+spin XML structure."""
        spec = _spec_for("swerve")
        xml_str = _flat_arena_xml(_entry_for(spec))
        root = fromstring(xml_str)
        for i in range(4):
            self.assertIsNotNone(root.find(f".//joint[@name='B1{i}azimuth']"))
            self.assertIsNotNone(root.find(f".//joint[@name='B1{i}spin']"))
            act = root.find(f".//motor[@name='B1{i}torque']")
            self.assertEqual(act.attrib["ctrlrange"], "-8.5 8.5")


if __name__ == "__main__":
    unittest.main()
