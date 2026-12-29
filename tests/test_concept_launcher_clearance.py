"""Season-neutral tests for conceptual hopper partitioning, launcher self-clearance, and 3D MuJoCo self-collision."""

from __future__ import annotations

import importlib.util
import json
from math import radians
from pathlib import Path
import unittest
from xml.etree.ElementTree import Element, SubElement, tostring

from frc_design_kernel.source.concept import parse_concept
from frc_design_kernel.source.concept_clearance import check_concept_launcher_clearance
from frc_design_kernel.source.concept_lower import lower_concept_to_design
from frc_design_kernel.trials.concept_endgame import EndgamePortSpec
from frc_design_kernel.trials.concept_hopper import (
    HOPPER_WALL_THICKNESS_M,
    WHEEL_BASE_Z_M,
    compute_concept_hopper_bounds,
    hopper_slots,
)
from frc_design_kernel.trials.concept_spec import (
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    concept_to_robot_spec,
)

HAVE_MUJOCO = importlib.util.find_spec("mujoco") is not None
CONCEPT_EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "concept" / "turret-cycler.json"


def _make_turret_spec(
    *,
    fx: float = 0.671,
    fy: float = 0.671,
    stowed_h: float = 0.50,
    release_h: float = 0.46,
    elev_lo_deg: float = 45.0,
    elev_hi_deg: float = 72.0,
    turret_lo_deg: float = -120.0,
    turret_hi_deg: float = 120.0,
    has_turret: bool = True,
    capacity: int = 16,
    climber: bool = False,
) -> ConceptRobotSpec:
    inp = IntakePortSpec("intake", "front", 0.45, 0.15, 0.35, 0.30)
    out = OutputPortSpec(
        "launcher",
        "front",
        "ranged",
        0.30,
        release_height_m=release_h,
        launch_speed_min_mps=5.5,
        launch_speed_max_mps=9.5,
        elev_min_rad=radians(elev_lo_deg),
        elev_max_rad=radians(elev_hi_deg),
        has_turret=has_turret,
        turret_min_rad=radians(turret_lo_deg) if has_turret else 0.0,
        turret_max_rad=radians(turret_hi_deg) if has_turret else 0.0,
    )
    eg = EndgamePortSpec(enabled=climber, reach_height_m=0.74 if climber else 0.0)
    return ConceptRobotSpec(
        id="test-bot",
        name="Test Bot",
        frame_x_m=fx,
        frame_y_m=fy,
        bumper_m=0.08,
        stowed_height_m=stowed_h,
        max_height_m=1.00,
        max_reach_m=0.30,
        mass_kg=48.0,
        top_speed_mps=4.5,
        accel_mps2=4.0,
        rot_rad_s=6.0,
        capacity=capacity,
        transfer_s=0.10,
        inputs=(inp,),
        outputs=(out,),
        endgame=eg,
    )


def _unstepped_full_height_panels(spec: ConceptRobotSpec) -> list[dict]:
    """Build legacy unstepped 4-wall hopper panels rising to stowed_height_m - 0.008 on all sides."""
    b = compute_concept_hopper_bounds(spec)
    x0, y0, z0 = b["fromM"]
    x1, y1, z1 = b["toM"]
    t = HOPPER_WALL_THICKNESS_M
    ht = 0.5 * t
    outer_hx = 0.5 * (x1 - x0) + t
    outer_hy = 0.5 * (y1 - y0) + t
    inner_hx = 0.5 * (x1 - x0)
    hz = 0.5 * (z1 - z0)
    cz = 0.5 * (z0 + z1)
    return [
        {"name": "hopper_floor", "centerM": [0.0, 0.0, z0 - ht], "halfSizeM": [outer_hx, outer_hy, ht]},
        {"name": "hopper_wall_pos_x", "centerM": [x1 + ht, 0.0, cz], "halfSizeM": [ht, outer_hy, hz]},
        {"name": "hopper_wall_neg_x", "centerM": [x0 - ht, 0.0, cz], "halfSizeM": [ht, outer_hy, hz]},
        {"name": "hopper_wall_pos_y", "centerM": [0.0, y1 + ht, cz], "halfSizeM": [inner_hx, ht, hz]},
        {"name": "hopper_wall_neg_y", "centerM": [0.0, y0 - ht, cz], "halfSizeM": [inner_hx, ht, hz]},
    ]


class ConceptLauncherClearanceTests(unittest.TestCase):
    def test_oblique_turret_ball_clipping_unstepped_wall_is_caught_and_stepped_passes(self):
        """Failing control (a): ball clipping unstepped hopper wall at oblique yaw fails; stepped panels pass."""
        spec = _make_turret_spec(
            stowed_h=0.50, release_h=0.46, elev_lo_deg=45.0, turret_lo_deg=-120.0, turret_hi_deg=120.0, capacity=16,
        )
        unstepped = _unstepped_full_height_panels(spec)
        bad = check_concept_launcher_clearance(spec, piece_radius_m=0.075, hopper_panels_m=unstepped)
        self.assertFalse(bad["launchClearanceOk"])
        self.assertFalse(bad["ok"])
        self.assertTrue(bad["blockedYawRangesDeg"])
        self.assertIn("hopper_wall_pos_x", bad["obstructingStructures"])
        self.assertIn("hopper_wall_pos_y", bad["obstructingStructures"])
        self.assertIn("hopper_wall_neg_y", bad["obstructingStructures"])

        good = check_concept_launcher_clearance(spec, piece_radius_m=0.075)
        self.assertTrue(good["launchClearanceOk"], good["failures"])
        self.assertTrue(good["turretRotationClearOk"], good["failures"])
        self.assertTrue(good["unobstructedCapacityOk"], good["failures"])
        self.assertTrue(good["ok"], good["failures"])
        self.assertEqual(good["blockedYawRangesDeg"], [])
        self.assertEqual(good["obstructingStructures"], [])
        self.assertEqual(len(good["hopperPanelsM"]), 5)
        self.assertIsNotNone(good["turretMountM"])
        # Non-firing rear wall stays at full height while firing walls step down.
        tops = good["hopperBoundsM"]["wallTopsM"]
        self.assertLess(tops["pos_x"], tops["neg_x"])
        self.assertLess(tops["pos_y"], tops["neg_x"])
        self.assertLess(tops["neg_y"], tops["neg_x"])

    def test_turret_rotation_collision_with_climber_mast_or_wall_is_caught(self):
        """Failing control (b): turret sweeping into climber mast or intruding wall fails; rear-mounted mast passes."""
        spec = _make_turret_spec(
            stowed_h=0.50, release_h=0.46, elev_lo_deg=50.0, turret_lo_deg=-120.0, turret_hi_deg=120.0,
            capacity=14, climber=True,
        )
        # Control (b1): climber mast placed in front of turret at x=+0.18 m.
        bad_mast = {
            "name": "climber_mast",
            "centerM": [0.18, 0.0, 0.41],
            "halfSizeM": [0.068, 0.140, 0.025],
        }
        res_mast = check_concept_launcher_clearance(spec, piece_radius_m=0.075, climber_mast_m=bad_mast)
        self.assertFalse(res_mast["turretRotationClearOk"])
        self.assertFalse(res_mast["ok"])
        self.assertIn("climber_mast", res_mast["turretObstructingStructures"])
        self.assertLess(res_mast["minTurretClearanceM"], 0.010)

        # Control (b2): hopper wall intruding into turret sweep radius.
        intruding_panels = list(compute_concept_hopper_bounds(spec, 0.075)["hopperPanelsM"])
        intruding_panels[1] = {
            "name": "hopper_wall_pos_x",
            "centerM": [0.17, 0.0, 0.41],
            "halfSizeM": [0.009, 0.30, 0.10],
        }
        res_wall = check_concept_launcher_clearance(spec, piece_radius_m=0.075, hopper_panels_m=intruding_panels)
        self.assertFalse(res_wall["turretRotationClearOk"])
        self.assertIn("hopper_wall_pos_x", res_wall["turretObstructingStructures"])

        # Passing control: default rear-mounted climber mast clears +/-120 deg turret sweep and launch arc.
        good = check_concept_launcher_clearance(spec, piece_radius_m=0.075)
        self.assertTrue(good["turretRotationClearOk"], good["failures"])
        self.assertTrue(good["launchClearanceOk"], good["failures"])
        self.assertGreaterEqual(good["minTurretClearanceM"], 0.010)
        self.assertTrue(good["ok"], good["failures"])

    def test_hopper_capacity_shortfall_after_turret_setback_is_caught(self):
        """Failing control (c): over-claimed capacity fails unobstructedCapacityOk; realistic capacity passes."""
        over = _make_turret_spec(
            stowed_h=0.50, release_h=0.48, elev_lo_deg=45.0, turret_lo_deg=-180.0, turret_hi_deg=180.0, capacity=32,
        )
        res_over = check_concept_launcher_clearance(over, piece_radius_m=0.075)
        self.assertFalse(res_over["unobstructedCapacityOk"])
        self.assertFalse(res_over["ok"])
        self.assertLess(res_over["packedSlotCount"], 32)
        self.assertEqual(res_over["requiredCapacity"], 32)

        ok_spec = _make_turret_spec(
            stowed_h=0.50, release_h=0.48, elev_lo_deg=45.0, turret_lo_deg=-180.0, turret_hi_deg=180.0,
            capacity=res_over["packedSlotCount"],
        )
        res_ok = check_concept_launcher_clearance(ok_spec, piece_radius_m=0.075)
        self.assertTrue(res_ok["unobstructedCapacityOk"], res_ok["failures"])
        self.assertTrue(res_ok["ok"], res_ok["failures"])
        self.assertEqual(len(hopper_slots(ok_spec, 0.075)), res_over["packedSlotCount"])

    def test_lower_concept_inherits_stepped_firing_sector_hopper_walls(self):
        """Lowered Preliminary Design blockout steps firing-sector hopper wall(s) below non-firing walls."""
        raw = json.loads(CONCEPT_EXAMPLE.read_text(encoding="utf-8"))
        raw["body"]["stowedHeight"] = {"value": 0.50, "unit": "m", "label": "assumed", "basis": "compact"}
        raw["outputs"][0]["ranged"]["releaseHeight"] = {"value": 0.45, "unit": "m", "label": "assumed", "basis": "low"}
        raw["outputs"][0]["ranged"]["elevation"] = {"min": 45.0, "max": 70.0, "unit": "deg", "label": "assumed", "basis": "arc"}
        raw["outputs"][0]["ranged"]["turret"] = {"min": -35.0, "max": 35.0, "unit": "deg", "label": "assumed", "basis": "arc"}
        concept = parse_concept(raw)
        design = lower_concept_to_design(concept)
        by_name = {s["name"]: s for s in design["solids"]}
        front_top = by_name["hopper_wall_front"]["shape"]["toMm"][2]
        back_top = by_name["hopper_wall_back"]["shape"]["toMm"][2]
        self.assertLess(front_top, back_top, "front firing-sector wall should step below rear non-firing wall")
        res = check_concept_launcher_clearance(concept, piece_radius_m=0.075)
        self.assertTrue(res["launchClearanceOk"], res["failures"])
        self.assertTrue(res["turretRotationClearOk"], res["failures"])

    @unittest.skipUnless(HAVE_MUJOCO, "mujoco not installed")
    def test_mujoco_self_collision_catches_obstructed_wall_and_clears_stepped_walls(self):
        """3D MuJoCo control: obstructed tall hopper wall triggers selfHitCount>=1; stepped walls achieve 0 self-hits."""
        import mujoco as mj
        from frc_design_kernel.trials.concept_mujoco_ports import WHEEL_RADIUS, ConceptPortDriver
        from frc_design_kernel.trials.concept_mujoco_setup import add_concept_bot_xml

        spec = _make_turret_spec(
            stowed_h=0.62, release_h=0.44, elev_lo_deg=42.0, elev_hi_deg=45.0,
            turret_lo_deg=-90.0, turret_hi_deg=90.0, capacity=8,
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, None, (0.0, 0.0), 0.0)

        def _run_shot(target_xyz: tuple[float, float, float], turret_yaw_rad: float, tall_wall_override: bool):
            xml = Element("mujoco", model="self_hit_ctrl")
            SubElement(xml, "compiler", angle="degree")
            SubElement(xml, "option", timestep="0.004", gravity="0 0 -9.81", integrator="implicitfast")
            world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
            SubElement(world, "geom", name="carpet", type="plane", size="10 10 0.1", contype="7", conaffinity="7")
            sb = SubElement(world, "body", name="piece_p0", pos="0 0 -5")
            SubElement(sb, "freejoint", name="piece_p0_free")
            SubElement(sb, "geom", name="piece_p0_geom", type="sphere", size="0.075", mass="0.22")
            add_concept_bot_xml(world, motors, xml, entry, piece_radius_m=0.075)
            if tall_wall_override:
                # Raise all 4 hopper walls to stowed_h - 0.008 (obstructed legacy geometry).
                for g in world.iter("geom"):
                    if (g.attrib.get("name") or "").startswith("B1_hopper_wall_"):
                        pos = [float(v) for v in g.attrib["pos"].split()]
                        sz = [float(v) for v in g.attrib["size"].split()]
                        z0_loc = pos[2] - sz[2]
                        z1_loc = (spec.stowed_height_m - 0.008) - (WHEEL_RADIUS + 0.0005)
                        sz[2] = 0.5 * (z1_loc - z0_loc)
                        pos[2] = 0.5 * (z0_loc + z1_loc)
                        g.attrib["pos"] = " ".join(f"{v:.6g}" for v in pos)
                        g.attrib["size"] = " ".join(f"{v:.6g}" for v in sz)
            model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
            data = mj.MjData(model)
            mj.mj_forward(model, data)
            bid = model.body("piece_p0").id
            drv = ConceptPortDriver(entry, model, {bid: "p0"}, None, 0.075, 0.22, seed=1)
            drv.held.append(bid)
            drv.held_since[bid] = -5.0
            data.qpos[drv.turret_jnt] = turret_yaw_rad
            data.ctrl[drv.turret_act] = turret_yaw_rad
            mj.mj_forward(model, data)
            tgt = ScoringTargetSpec(
                alliance="BLUE", opening_key="thing.goal blue 1", sensor_key="",
                center_xyz=target_xyz, shoot_xy=(0.0, 0.0), target_id="goal-blue", mode="ranged",
            )
            flags = drv.try_deliver(mj, 1.0, 0.004, model, data, True, True, tgt, spec.output)
            self.assertEqual(len(drv.released_log), 1, flags)
            peak_z = 0.0
            for step in range(90):
                mj.mj_step(model, data)
                drv.check_self_hits(model, data, 1.0 + (step + 1) * 0.004)
                peak_z = max(peak_z, float(data.xpos[bid][2]))
            return drv, peak_z

        # Failing control: oblique 45 deg shot into unstepped tall hopper wall hits own wall.
        bad_drv, _ = _run_shot((2.2, 2.2, 1.80), radians(45.0), tall_wall_override=True)
        self.assertGreaterEqual(bad_drv.self_hit_count, 1, "ball should physically collide with unstepped hopper wall")
        self.assertTrue(bad_drv.released_log[0]["shotObstructedBySelf"])

        # Passing controls: stepped hopper walls achieve 0 self-hits across 0 deg, +45 deg, -45 deg, +90 deg.
        for yaw_deg, tgt_xyz in (
            (0.0, (3.0, 0.0, 1.80)),
            (45.0, (2.2, 2.2, 1.80)),
            (-45.0, (2.2, -2.2, 1.80)),
            (90.0, (0.0, 3.0, 1.80)),
        ):
            good_drv, peak_z = _run_shot(tgt_xyz, radians(yaw_deg), tall_wall_override=False)
            self.assertEqual(good_drv.self_hit_count, 0, f"unexpected self-hit at yaw={yaw_deg}: {good_drv.self_hit_log}")
            self.assertFalse(good_drv.released_log[0]["shotObstructedBySelf"])
            self.assertGreater(peak_z, 1.65, f"shot at yaw={yaw_deg} should clear hopper and reach arc height")

    def test_fixed_front_ranged_launcher_steps_front_wall_below_shooter_body(self):
        """Fixed front-face ranged launcher on a 0.70 m frame clears its firing-face hopper wall."""
        spec = _make_turret_spec(
            fx=0.70, fy=0.70, stowed_h=0.60, release_h=0.50,
            elev_lo_deg=25.0, elev_hi_deg=60.0, has_turret=False, capacity=1, climber=True,
        )
        res = check_concept_launcher_clearance(spec, piece_radius_m=0.0254)
        self.assertTrue(res["turretRotationClearOk"], res["failures"])
        self.assertTrue(res["launchClearanceOk"], res["failures"])
        self.assertTrue(res["unobstructedCapacityOk"], res["failures"])
        self.assertTrue(res["ok"], res["failures"])
        self.assertGreaterEqual(res["minTurretClearanceM"], 0.010)
        tops = res["hopperBoundsM"]["wallTopsM"]
        self.assertLess(tops["pos_x"], tops["neg_x"])

    def test_compact_full_turret_tucks_stowed_climber_mast_below_sweep_plane(self):
        """Compact 0.70 m x 0.60 m 360-deg turret with climber tucks stowed mast below turret ring."""
        spec = _make_turret_spec(
            fx=0.70, fy=0.70, stowed_h=0.60, release_h=0.60,
            elev_lo_deg=28.0, elev_hi_deg=65.0, turret_lo_deg=-180.0, turret_hi_deg=180.0,
            has_turret=True, capacity=1, climber=True,
        )
        res = check_concept_launcher_clearance(spec, piece_radius_m=0.0254)
        self.assertTrue(res["turretRotationClearOk"], res["failures"])
        self.assertTrue(res["launchClearanceOk"], res["failures"])
        self.assertTrue(res["ok"], res["failures"])
        self.assertGreaterEqual(res["minTurretClearanceM"], 0.010)
        mast = res["climberMastM"]
        self.assertIsNotNone(mast)
        self.assertLessEqual(
            mast["mastPosLocalM"][2] + WHEEL_BASE_Z_M + 0.020,
            mast["centerM"][2] + mast["halfSizeM"][2] + 1e-5,
        )
        if HAVE_MUJOCO:
            import mujoco as mj
            from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver
            from frc_design_kernel.trials.concept_mujoco_setup import add_concept_bot_xml

            entry = RobotEntry("B1", "BLUE", 1, spec, None, (0.0, 0.0), 0.0)
            xml = Element("mujoco", model="tucked_mast_rear_shot")
            SubElement(xml, "compiler", angle="degree")
            SubElement(xml, "option", timestep="0.004", gravity="0 0 -9.81", integrator="implicitfast")
            world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
            SubElement(world, "geom", name="carpet", type="plane", size="10 10 0.1", contype="7", conaffinity="7")
            sb = SubElement(world, "body", name="piece_p0", pos="0 0 -5")
            SubElement(sb, "freejoint", name="piece_p0_free")
            SubElement(sb, "geom", name="piece_p0_geom", type="sphere", size="0.0254", mass="0.05")
            add_concept_bot_xml(world, motors, xml, entry, piece_radius_m=0.0254)
            model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
            data = mj.MjData(model)
            mj.mj_forward(model, data)
            bid = model.body("piece_p0").id
            drv = ConceptPortDriver(entry, model, {bid: "p0"}, None, 0.0254, 0.05, seed=1)
            drv.held.append(bid)
            drv.held_since[bid] = -5.0
            data.qpos[drv.turret_jnt] = radians(180.0)
            data.ctrl[drv.turret_act] = radians(180.0)
            mj.mj_forward(model, data)
            tgt = ScoringTargetSpec(
                alliance="BLUE", opening_key="thing.goal blue 1", sensor_key="",
                center_xyz=(-3.0, 0.0, 1.80), shoot_xy=(0.0, 0.0), target_id="goal-blue", mode="ranged",
            )
            flags = drv.try_deliver(mj, 1.0, 0.004, model, data, True, True, tgt, spec.output)
            self.assertEqual(len(drv.released_log), 1, flags)
            for step in range(90):
                mj.mj_step(model, data)
                drv.check_self_hits(model, data, 1.0 + (step + 1) * 0.004)
            self.assertEqual(drv.self_hit_count, 0, f"unexpected self-hit at yaw=180: {drv.self_hit_log}")
            self.assertFalse(drv.released_log[0]["shotObstructedBySelf"])

    def test_heterogeneous_multi_piece_storage_packs_mixed_radii_and_blocks_oversized_pair(self):
        """Dual-piece placer with 1 large orb + 1 small rod fits; 2 large orbs still fail."""
        inp = IntakePortSpec("intake", "front", 0.45, 0.15, 0.35, 0.30)
        out = OutputPortSpec("placer", "front", "place", 0.40, release_height_m=1.20)
        eg = EndgamePortSpec(enabled=True, reach_height_m=0.75)
        spec = ConceptRobotSpec(
            id="dual-placer", name="Dual Placer",
            frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
            stowed_height_m=0.62, max_height_m=2.0, max_reach_m=0.25,
            mass_kg=48.0, top_speed_mps=4.5, accel_mps2=4.0, rot_rad_s=6.0,
            capacity=2, transfer_s=0.10, inputs=(inp,), outputs=(out,), endgame=eg,
        )
        # Passing: 1 large orb (r=0.206 m) + 1 small rod (r=0.057 m) fit in 0.664 m bay.
        mixed = check_concept_launcher_clearance(spec, piece_radius_m=0.206, piece_radii_m=[0.206, 0.057])
        self.assertTrue(mixed["unobstructedCapacityOk"], mixed["failures"])
        self.assertEqual(mixed["packedSlotCount"], 2)
        self.assertTrue(mixed["ok"], mixed["failures"])
        # Failing control: 2 large orbs (r=0.206 m each) cannot fit in 0.664 m bay.
        oversized = check_concept_launcher_clearance(spec, piece_radius_m=0.206, piece_radii_m=[0.206, 0.206])
        self.assertFalse(oversized["unobstructedCapacityOk"])
        self.assertEqual(oversized["packedSlotCount"], 1)
        self.assertFalse(oversized["ok"])

    @unittest.skipUnless(HAVE_MUJOCO, "mujoco not installed")
    def test_mujoco_try_ferry_respects_elevation_and_turret_alignment_with_control(self):
        """Catches try_ferry shooting flat or misaligned tosses into stowed 0.50 m hopper walls."""
        from math import atan2, hypot
        import mujoco as mj
        from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver
        from frc_design_kernel.trials.concept_mujoco_setup import add_concept_bot_xml

        spec = _make_turret_spec(
            stowed_h=0.50, release_h=0.46, elev_lo_deg=55.0, elev_hi_deg=72.0,
            turret_lo_deg=-35.0, turret_hi_deg=35.0, has_turret=True, capacity=16,
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, None, (0.0, 0.0), 0.0)
        xml = Element("mujoco", model="ferry_alignment_test")
        SubElement(xml, "compiler", angle="degree")
        SubElement(xml, "option", timestep="0.004", gravity="0 0 -9.81", integrator="implicitfast")
        world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
        SubElement(world, "geom", name="carpet", type="plane", size="10 10 0.1", contype="7", conaffinity="7")
        sb = SubElement(world, "body", name="piece_f0", pos="0 0 -5")
        SubElement(sb, "freejoint", name="piece_f0_free")
        SubElement(sb, "geom", name="piece_f0_geom", type="sphere", size="0.075", mass="0.215")
        add_concept_bot_xml(world, motors, xml, entry, piece_radius_m=0.075)
        model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        bid = model.body("piece_f0").id
        drv = ConceptPortDriver(entry, model, {bid: "f0"}, None, 0.075, 0.215, seed=1)
        drv.held.append(bid)
        drv.held_since[bid] = -5.0

        # Misaligned sideways target is refused while turret actuator slews toward clamped +35 deg.
        self.assertFalse(drv.try_ferry(mj, 1.0, 0.004, model, data, True, True, (0.0, 2.2), spec.output))
        self.assertEqual(len(drv.held), 1)
        self.assertAlmostEqual(float(data.ctrl[drv.turret_act]), radians(35.0), places=3)

        # Aligned ferry release uses elev_min (55 deg) and achieves zero self-hits.
        aim_xy = (2.2, 0.5)
        aim_rad = atan2(aim_xy[1], aim_xy[0])
        data.qpos[drv.turret_jnt] = aim_rad
        data.ctrl[drv.turret_act] = aim_rad
        mj.mj_forward(model, data)
        self.assertTrue(drv.try_ferry(mj, 1.0, 0.004, model, data, True, True, aim_xy, spec.output))
        self.assertEqual(len(drv.released_log), 1)
        dadr = model.jnt_dofadr[model.body_jntadr[bid]]
        vx, vy, vz = float(data.qvel[dadr]), float(data.qvel[dadr + 1]), float(data.qvel[dadr + 2])
        self.assertGreaterEqual(atan2(vz, max(1e-6, hypot(vx, vy))), radians(54.5))
        for step in range(90):
            mj.mj_step(model, data)
            drv.check_self_hits(model, data, 1.0 + (step + 1) * 0.004)
        self.assertEqual(drv.self_hit_count, 0, f"unexpected ferry self-hit: {drv.self_hit_log}")
        self.assertFalse(drv.released_log[0]["shotObstructedBySelf"])

        # Control: an obstructed flat release inside the hopper walls increments self_hit_count.
        qadr = model.jnt_qposadr[model.body_jntadr[bid]]
        gid = model.body_geomadr[bid]
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 1
        data.qpos[qadr:qadr + 3] = [0.0, 0.0, 0.30]
        data.qvel[dadr:dadr + 6] = [4.0, 0.0, 0.2, 0.0, 0.0, 0.0]
        drv.released_log.append({"t": 2.0, "robot": drv.name, "piece": "f0", "kind": "ferry", "shotObstructedBySelf": False})
        drv._recent_releases[bid] = (2.0, len(drv.released_log) - 1)
        for step in range(40):
            mj.mj_step(model, data)
            drv.check_self_hits(model, data, 2.0 + (step + 1) * 0.004)
        self.assertGreaterEqual(drv.self_hit_count, 1, "obstructed release inside hopper walls must register a self-hit")
        self.assertTrue(drv.released_log[-1]["shotObstructedBySelf"])

    def test_flat_disc_hopper_panels_and_slots_use_resolved_radius_and_half_height(self):
        """Catches flat-disc launchers colliding with walls stepped for spherical defaults or failing low-bay slot packing."""
        from frc_design_kernel.trials.concept_hopper import sampled_yaw_offsets_rad

        spec = _make_turret_spec(
            stowed_h=0.52, release_h=0.55, elev_lo_deg=58.0, elev_hi_deg=58.0,
            turret_lo_deg=0.0, turret_hi_deg=0.0, has_turret=False, capacity=1,
        )
        out = OutputPortSpec(
            spec.output.id, spec.output.face, "ranged", spec.output.seconds_per_piece,
            release_height_m=0.55, launch_speed_min_mps=2.0, launch_speed_max_mps=8.0,
            elev_min_rad=radians(58.0), elev_max_rad=radians(58.0), aim_tol_rad=radians(30.0),
        )
        spec = ConceptRobotSpec(
            id=spec.id, name=spec.name, frame_x_m=spec.frame_x_m, frame_y_m=spec.frame_y_m,
            bumper_m=spec.bumper_m, stowed_height_m=0.52, max_height_m=0.90, max_reach_m=0.20,
            mass_kg=46.0, top_speed_mps=4.2, accel_mps2=4.3, rot_rad_s=8.0,
            capacity=1, transfer_s=0.10, inputs=spec.inputs, outputs=(out,), endgame=spec.endgame,
        )
        yaws = sampled_yaw_offsets_rad(spec, step_deg=5.0)
        self.assertGreater(len(yaws), 5, "fixed ranged yaw sweep must sample intermediate off-axis angles")

        t_spec = _make_turret_spec(
            stowed_h=0.62, release_h=0.55, elev_lo_deg=24.0, elev_hi_deg=68.0,
            turret_lo_deg=-120.0, turret_hi_deg=120.0, has_turret=True, capacity=1,
        )
        b_wide = compute_concept_hopper_bounds(t_spec, piece_radius_m=0.178, piece_half_height_m=0.025)
        b_small = compute_concept_hopper_bounds(t_spec, piece_radius_m=0.075)
        self.assertLess(
            b_wide["wallTopsM"]["neg_x"], b_small["wallTopsM"]["neg_x"],
            "wide flat disc turret sweep must step rear wall lower than the 0.075 m default",
        )
        low_spec = ConceptRobotSpec(
            id="low-disc", name="Low Disc", frame_x_m=0.70, frame_y_m=0.70,
            bumper_m=0.08, stowed_height_m=0.48, max_height_m=0.90, max_reach_m=0.20,
            mass_kg=46.0, top_speed_mps=4.2, accel_mps2=4.3, rot_rad_s=8.0,
            capacity=1, transfer_s=0.10, inputs=spec.inputs, outputs=(out,), endgame=spec.endgame,
        )
        slots_disc = hopper_slots(low_spec, piece_radius_m=0.178, piece_half_height_m=0.025)
        self.assertEqual(len(slots_disc), 1, "flat disc must pack into a low 0.48 m stowed bay")
        # Failing control: treating the 0.178 m disc as a 0.178 m-radius sphere vertically cannot pack in a 0.48 m bay.
        slots_sphere = hopper_slots(low_spec, piece_radius_m=0.178)
        self.assertEqual(len(slots_sphere), 0, "control: spherical 0.178 m vertical extent must not fit in 0.48 m bay")

    @unittest.skipUnless(HAVE_MUJOCO, "mujoco not installed")
    def test_mujoco_flat_disc_launch_clears_hopper_and_ignores_piece_only_chute(self):
        """Catches flat-disc launches hitting own hopper walls and catches hopper walls snagging on piece-only chutes."""
        import mujoco as mj
        from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver
        from frc_design_kernel.trials.concept_mujoco_setup import add_concept_bot_xml
        from frc_design_kernel.trials.concept_spec import ScoringTargetSpec

        out = OutputPortSpec(
            "fixed_disc", "front", "ranged", 0.25,
            release_height_m=0.55, launch_speed_min_mps=2.0, launch_speed_max_mps=9.0,
            elev_min_rad=radians(58.0), elev_max_rad=radians(58.0), aim_tol_rad=radians(30.0),
        )
        base = _make_turret_spec(stowed_h=0.52, release_h=0.55, has_turret=False, capacity=1)
        spec = ConceptRobotSpec(
            id="disc-bot", name="Disc Bot", frame_x_m=0.70, frame_y_m=0.70,
            bumper_m=0.08, stowed_height_m=0.52, max_height_m=0.90, max_reach_m=0.20,
            mass_kg=46.0, top_speed_mps=4.2, accel_mps2=4.3, rot_rad_s=8.0,
            capacity=1, transfer_s=0.10, inputs=base.inputs, outputs=(out,), endgame=base.endgame,
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, None, (0.0, 0.0), 0.0)
        xml = Element("mujoco", model="flat_disc_and_chute_test")
        SubElement(xml, "compiler", angle="degree")
        SubElement(xml, "option", timestep="0.004", gravity="0 0 -9.81", integrator="implicitfast")
        world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
        SubElement(world, "geom", name="carpet", type="plane", size="10 10 0.1", contype="7", conaffinity="7")
        # Piece-only overhanging chute overlapping the robot's 0.512 m hopper wall top at z=0.505 m.
        SubElement(
            world, "geom", name="chute_0_floor", type="box", pos="0.0 0.34 0.505",
            size="0.35 0.15 0.02", contype="0", conaffinity="1",
        )
        sb = SubElement(world, "body", name="piece_d0", pos="0 0 -5")
        SubElement(sb, "freejoint", name="piece_d0_free")
        SubElement(sb, "geom", name="piece_d0_geom", type="cylinder", size="0.178 0.025", mass="0.235")
        sb_c = SubElement(world, "body", name="piece_d1", pos="0.0 0.34 0.56")
        SubElement(sb_c, "freejoint", name="piece_d1_free")
        SubElement(sb_c, "geom", name="piece_d1_geom", type="cylinder", size="0.178 0.025", mass="0.235")
        add_concept_bot_xml(world, motors, xml, entry, piece_radius_m=0.178, piece_half_height_m=0.025)
        model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
        data = mj.MjData(model)
        mj.mj_forward(model, data)

        # Verify hopper walls do NOT collide with the piece-only chute, while the loose piece DOES rest on it.
        chute_gid = model.geom("chute_0_floor").id
        piece1_gid = model.geom("piece_d1_geom").id
        chute_piece_hit = False
        for _ in range(40):
            mj.mj_step(model, data)
            for ci in range(int(data.ncon)):
                g1, g2 = int(data.contact[ci].geom1), int(data.contact[ci].geom2)
                pair = {g1, g2}
                if chute_gid in pair:
                    other_name = model.geom(g2 if g1 == chute_gid else g1).name or ""
                    self.assertFalse(other_name.startswith("B1_hopper"), f"hopper wall snagged on chute: {other_name}")
                    if piece1_gid in pair:
                        chute_piece_hit = True
        self.assertTrue(chute_piece_hit, "control: piece-only chute must still support loose game pieces")

        # Launch a previously tumbled flat disc off-axis (15 deg): must level on release and achieve zero self-hits.
        bid = model.body("piece_d0").id
        drv = ConceptPortDriver(entry, model, {bid: "d0"}, None, 0.178, 0.235, seed=1, piece_half_height_m=0.025)
        drv.held.append(bid)
        drv.held_since[bid] = -5.0
        qadr = model.jnt_qposadr[model.body_jntadr[bid]]
        data.qpos[qadr + 3:qadr + 7] = [0.7071, 0.7071, 0.0, 0.0]
        tgt = ScoringTargetSpec(
            alliance="BLUE", opening_key="goal", sensor_key="goal", center_xyz=(1.65, 0.44, 2.04),
            shoot_xy=(0.0, 0.0), mode="ranged", opening_radius_m=0.45,
        )
        drv.try_deliver(mj, 1.0, 0.004, model, data, True, True, tgt, spec.output)
        self.assertEqual(len(drv.released_log), 1)
        for step in range(90):
            mj.mj_step(model, data)
            drv.check_self_hits(model, data, 1.0 + (step + 1) * 0.004)
        self.assertEqual(drv.self_hit_count, 0, f"unexpected flat-disc self-hit: {drv.self_hit_log}")


if __name__ == "__main__":
    unittest.main()
