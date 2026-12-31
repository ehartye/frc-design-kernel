"""Unit tests and failing controls for expandable storage, under-bumper intakes, and shot blocking.

Uses purely synthetic invented names and dimensions (season-neutral).
"""

from __future__ import annotations

from math import radians
import unittest

from frc_design_kernel.errors import DesignError
from frc_design_kernel.source.concept import parse_concept
from frc_design_kernel.source.concept_clearance import check_concept_launcher_clearance
from frc_design_kernel.source.concept_lower import lower_concept_to_design
from frc_design_kernel.trials.concept_kinematic_ports import _robot_snapshot_parts
from frc_design_kernel.trials.concept_occlusion import (
    contact_perturbation_rad,
    solve_unobstructed_ballistic_lead,
)
from frc_design_kernel.trials.concept_spec import OutputPortSpec, concept_to_robot_spec
from frc_design_kernel.trials.corridor_nav import CeilingZone, segment_crosses_blocked_zone
from frc_design_kernel.trials.role_ai import (
    MODULE_CAPABILITIES,
    PeerObservation,
    RoleState,
    Route,
    WorldObservation,
    load_role_policy,
    step_role_ai,
)


def _qty(val: float, unit: str = "m", basis: str = "synthetic test fixture") -> dict:
    return {"value": val, "unit": unit, "label": "assumed", "basis": basis}


def _qty_range(lo: float, hi: float, unit: str = "m", basis: str = "synthetic test fixture") -> dict:
    return {"min": lo, "max": hi, "unit": unit, "label": "assumed", "basis": basis}


def _make_concept_raw(
    *,
    capacity: int = 8,
    stowed_h: float = 0.50,
    max_h: float = 0.90,
    max_reach: float = 0.25,
    expanded_h: float | None = None,
    expanded_r: float | None = None,
    intake_ext: float = 0.0,
    intake_mount: str | None = None,
    bumper: float = 0.08,
    elev_range: tuple[float, float] = (50.0, 60.0),
    turret_range: tuple[float, float] | None = None,
) -> dict:
    inp: dict = {
        "id": "front_intake",
        "face": "front",
        "width": _qty(0.50),
        "extension": _qty(intake_ext),
        "pieces": ["widget"],
        "headingTolerance": _qty(25.0, "deg"),
        "acquireHeight": _qty_range(0.0, 0.20),
        "secondsPerPiece": _qty(0.35, "s"),
        "requiresStop": False,
    }
    if intake_mount is not None:
        inp["mount"] = intake_mount
    storage: dict = {
        "capacity": {"widget": _qty(capacity, "pieces")},
        "transferTime": _qty(0.15, "s"),
    }
    if expanded_h is not None:
        storage["expandedHeight"] = _qty(expanded_h)
    if expanded_r is not None:
        storage["expandedReach"] = _qty(expanded_r)
    ranged: dict = {
        "releaseHeight": _qty(0.45),
        "launchSpeed": _qty_range(4.0, 12.0, "m/s"),
        "elevation": _qty_range(elev_range[0], elev_range[1], "deg"),
        "aimTolerance": _qty(8.0, "deg"),
    }
    if turret_range is not None:
        ranged["turret"] = _qty_range(turret_range[0], turret_range[1], "deg")
        ranged["turretSlew"] = _qty(360.0, "deg/s")
    return {
        "schema": "frc-design-kernel/concept@1",
        "id": "synth_bot",
        "name": "Synthetic Test Bot",
        "basis": "Unit test concept fixture",
        "body": {
            "frameLength": _qty(0.70),
            "frameWidth": _qty(0.70),
            "bumper": _qty(bumper),
            "stowedHeight": _qty(stowed_h),
            "maxHeight": _qty(max_h),
            "maxReach": _qty(max_reach),
            "groundClearance": _qty(0.0508),
        },
        "mass": _qty(45.0, "kg"),
        "drive": {
            "topSpeed": _qty(4.5, "m/s"),
            "accel": _qty(4.0, "m/s2"),
            "rotation": _qty(360.0, "deg/s"),
        },
        "inputs": [inp],
        "storage": storage,
        "outputs": [{
            "id": "launcher",
            "face": "front",
            "kind": "ranged",
            "pieces": ["widget"],
            "secondsPerPiece": _qty(0.30, "s"),
            "requiresStop": False,
            "successFraction": _qty(0.92, "1"),
            "ranged": ranged,
        }],
    }


def _box_overlaps(design: dict, tol_mm: float = 0.5) -> list[tuple[str, str, tuple[float, float, float]]]:
    """Return any pairwise axis-aligned box solid overlaps exceeding ``tol_mm`` on all three axes."""
    boxes = [
        (s["name"], s["shape"]["fromMm"], s["shape"]["toMm"])
        for s in design["solids"]
        if s.get("shape", {}).get("kind") == "box"
    ]
    hits: list[tuple[str, str, tuple[float, float, float]]] = []
    for i in range(len(boxes)):
        n1, f1, t1 = boxes[i]
        for j in range(i + 1, len(boxes)):
            n2, f2, t2 = boxes[j]
            ox = min(t1[0], t2[0]) - max(f1[0], f2[0])
            oy = min(t1[1], t2[1]) - max(f1[1], f2[1])
            oz = min(t1[2], t2[2]) - max(f1[2], f2[2])
            if ox > tol_mm and oy > tol_mm and oz > tol_mm:
                hits.append((n1, n2, (round(ox, 2), round(oy, 2), round(oz, 2))))
    return hits


def _floating_solids(design: dict) -> list[str]:
    """Return any solid names not connected to floor-anchored drive/frame solids via contacts."""
    all_names = {s["name"] for s in design["solids"]}
    adj: dict[str, set[str]] = {n: set() for n in all_names}
    for c in design.get("contacts", ()):
        a, b = c["pair"]
        if a in adj and b in adj:
            adj[a].add(b)
            adj[b].add(a)
    seen = {"frame_base"} if "frame_base" in all_names else set()
    stack = list(seen)
    while stack:
        cur = stack.pop()
        for nxt in adj.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return sorted(all_names - seen)


class ExpandableStorageAndUnderBumperTests(unittest.TestCase):
    def test_expandable_hopper_packs_more_and_lowers_connected(self):
        """Catches expandable storage failing to pack beyond stowed capacity or leaving floating collar solids."""
        raw_stowed = _make_concept_raw(capacity=60, stowed_h=0.45, max_h=0.90, max_reach=0.25)
        stowed_res = check_concept_launcher_clearance(parse_concept(raw_stowed), piece_radius_m=0.075)
        stowed_cap = stowed_res["stowedSlotCount"]

        raw_exp = _make_concept_raw(
            capacity=60, stowed_h=0.45, max_h=0.90, max_reach=0.25,
            expanded_h=0.80, expanded_r=0.18,
        )
        c_exp = parse_concept(raw_exp)
        exp_res = check_concept_launcher_clearance(c_exp, piece_radius_m=0.075)
        self.assertTrue(exp_res["isExpandable"])
        self.assertEqual(exp_res["stowedSlotCount"], stowed_cap)
        self.assertGreater(exp_res["packedSlotCount"], stowed_cap)

        # Lower with exact expandable capacity and synthetic spherical piece metrics.
        c_fit = parse_concept(_make_concept_raw(
            capacity=exp_res["packedSlotCount"], stowed_h=0.45, max_h=0.90, max_reach=0.25,
            expanded_h=0.80, expanded_r=0.18,
        ))
        metrics = {
            "term": "widget",
            "shape": "BALL",
            "narrowMm": 150.0,
            "dimensionsMm": [150.0, 150.0, 150.0],
            "solidVolumeM3": 0.001767,
            "massKg": 0.25,
        }
        design = lower_concept_to_design(c_fit, piece_metrics=metrics)
        self.assertEqual(_floating_solids(design), [])
        self.assertEqual(_box_overlaps(design), [])
        self.assertTrue(any(s["name"].startswith("hopper_exp_") for s in design["solids"]))
        self.assertGreaterEqual(design["cargo"]["bays"][0]["toMm"][2], 790.0)

        # Control: claimed capacity above expanded packed slots fails clearance check.
        raw_over = _make_concept_raw(
            capacity=exp_res["packedSlotCount"] + 20, stowed_h=0.45, max_h=0.90, max_reach=0.25,
            expanded_h=0.80, expanded_r=0.18,
        )
        over_res = check_concept_launcher_clearance(parse_concept(raw_over), piece_radius_m=0.075)
        self.assertFalse(over_res["unobstructedCapacityOk"])
        self.assertFalse(over_res["ok"])

        # Control: expandedHeight > maxHeight rejected on parse.
        with self.assertRaises(DesignError):
            parse_concept(_make_concept_raw(stowed_h=0.45, max_h=0.70, expanded_h=0.85))
        # Control: expandedReach > maxReach rejected on parse.
        with self.assertRaises(DesignError):
            parse_concept(_make_concept_raw(stowed_h=0.45, max_h=0.90, max_reach=0.15, expanded_r=0.22))

    def test_dynamic_envelope_routes_around_low_ceiling_when_overfilled(self):
        """Catches expandable robot envelopes ignoring held_count and allowing overfilled bots under low ceilings."""
        c_probe = parse_concept(_make_concept_raw(
            capacity=80, stowed_h=0.45, max_h=0.90, max_reach=0.25,
            expanded_h=0.78, expanded_r=0.12,
        ))
        probe_res = check_concept_launcher_clearance(c_probe, piece_radius_m=0.075)
        self.assertGreater(probe_res["packedSlotCount"], probe_res["stowedSlotCount"])
        c = parse_concept(_make_concept_raw(
            capacity=probe_res["packedSlotCount"], stowed_h=0.45, max_h=0.90, max_reach=0.25,
            expanded_h=0.78, expanded_r=0.12,
        ))
        spec = concept_to_robot_spec(c)
        self.assertLess(spec.stowed_capacity, spec.capacity)
        low_zone = CeilingZone("low_gate", 0.0, 1.0, -2.0, 2.0, max_height_m=0.55)

        stowed_env = spec.to_envelope(held_count=spec.stowed_capacity)
        over_env = spec.to_envelope(held_count=spec.stowed_capacity + 1)
        self.assertAlmostEqual(stowed_env.upright_height_m, 0.45, places=4)
        self.assertAlmostEqual(over_env.upright_height_m, 0.78, places=4)
        self.assertFalse(segment_crosses_blocked_zone((-1.0, 0.0), (2.0, 0.0), (low_zone,), stowed_env)[0])
        self.assertTrue(segment_crosses_blocked_zone((-1.0, 0.0), (2.0, 0.0), (low_zone,), over_env)[0])

        # Control: snapshot part height grows dynamically when overfilled.
        rp_stowed, _ = _robot_snapshot_parts((0.0, 0.0), 0.0, 0.0, spec, 0.0, 0.0, held_count=spec.stowed_capacity)
        rp_over, _ = _robot_snapshot_parts((0.0, 0.0), 0.0, 0.0, spec, 0.0, 0.0, held_count=spec.stowed_capacity + 1)
        self.assertLess(rp_stowed["upright_height_m"], 0.55)
        self.assertGreater(rp_over["upright_height_m"], 0.70)

    def test_under_bumper_intake_compiles_lowers_and_rejects_excess_extension(self):
        """Catches under-bumper intake protrusion, invalid defaults, or missing extension-vs-bumper validation."""
        raw_default_under = _make_concept_raw(intake_ext=0.0, bumper=0.08)
        c_under = parse_concept(raw_default_under)
        self.assertEqual(c_under.si["inputs"][0]["mount"], "under-bumper")

        raw_default_over = _make_concept_raw(intake_ext=0.12, bumper=0.08)
        c_over = parse_concept(raw_default_over)
        self.assertEqual(c_over.si["inputs"][0]["mount"], "over-bumper")

        design = lower_concept_to_design(c_under)
        self.assertEqual(_floating_solids(design), [])
        self.assertEqual(_box_overlaps(design), [])
        roller = next(s for s in design["solids"] if s["name"] == "intake_roller")
        max_x_allowed = 0.5 * 700.0 + 80.0
        self.assertLessEqual(roller["shape"]["toMm"][0], max_x_allowed + 1e-6)
        self.assertLessEqual(roller["shape"]["toMm"][2], 50.8 + 127.0 + 1e-6)

        spec = concept_to_robot_spec(c_under)
        rp, _ = _robot_snapshot_parts((0.0, 0.0), 0.0, 0.0, spec, 0.15, 0.0)
        hx = spec.frame_x_m / 2.0 + spec.bumper_m
        self.assertLessEqual(max(pt[0] for pt in rp["plan"]), hx + 1e-6)

        # Control: explicit under-bumper with extension > bumper thickness must be refused.
        with self.assertRaises(DesignError):
            parse_concept(_make_concept_raw(intake_ext=0.12, intake_mount="under-bumper", bumper=0.08))


class ShotBlockerAndOcclusionTests(unittest.TestCase):
    def _blocker_policy(self, **params):
        return load_role_policy(
            {
                "format": 1,
                "label": "blocker",
                "behaviors": [{"module": "shot_blocker", "priority": 5.0, "params": params}],
            },
            native_areas=("zone_a",),
            capabilities=("drive",),
        )

    def test_shot_blocker_intercepts_and_respects_legal_zone_and_pin_clock(self):
        """Catches shot_blocker failing to emit block_shot on firing ray or failing illegal-zone/pin-reset controls."""
        self.assertEqual(MODULE_CAPABILITIES["shot_blocker"], frozenset({"drive"}))
        pol = self._blocker_policy(goal_xy=[-6.0, 0.0], standoff_m=1.45)
        peer_loaded = PeerObservation(
            "opp_1", "RED", False, (0.0, 0.0), (0.0, 0.0), 2, "deliver",
            Route("reachable", 2.0, 0.5), in_legal_defend_zone=True, pin_elapsed_s=0.0, pin_limit_s=3.0,
        )
        obs = WorldObservation(
            now_s=10.0, distance_m=0.0, phase="TELEOP", enabled=True, safe=True, remaining_s=90.0,
            held=(), capacity=1, jammed=False, stock=(), self_id="def_1", alliance="BLUE",
            pose_xy=(-2.0, 0.0), peers=(peer_loaded,),
        )
        _, dec = step_role_ai(pol, RoleState(), obs)
        self.assertEqual(dec.action, "block_shot")
        self.assertEqual(dec.fault_tag, "shot-block")
        self.assertAlmostEqual(dec.target_xy[0], -1.45, places=2)
        self.assertAlmostEqual(dec.target_xy[1], 0.0, places=2)

        # Control: illegal defense zone forces defend_back_off.
        peer_illegal = PeerObservation(
            "opp_1", "RED", False, (-5.5, 0.0), (0.0, 0.0), 2, "deliver",
            Route("reachable", 2.0, 0.5), in_legal_defend_zone=False, pin_elapsed_s=0.0, pin_limit_s=3.0,
        )
        obs_ill = WorldObservation(
            now_s=10.5, distance_m=0.0, phase="TELEOP", enabled=True, safe=True, remaining_s=89.5,
            held=(), capacity=1, jammed=False, stock=(), self_id="def_1", alliance="BLUE",
            pose_xy=(-3.0, 0.0), peers=(peer_illegal,),
        )
        _, dec_ill = step_role_ai(pol, RoleState(), obs_ill)
        self.assertEqual(dec_ill.action, "defend_back_off")
        self.assertEqual(dec_ill.reason, "illegal_defense_zone")

        # Control: pin timer reaching margin forces pin-reset backoff.
        peer_pin = PeerObservation(
            "opp_1", "RED", False, (0.0, 0.0), (0.0, 0.0), 2, "deliver",
            Route("reachable", 2.0, 0.5), in_legal_defend_zone=True, pin_elapsed_s=2.5, pin_limit_s=3.0,
        )
        obs_pin = WorldObservation(
            now_s=11.0, distance_m=0.0, phase="TELEOP", enabled=True, safe=True, remaining_s=89.0,
            held=(), capacity=1, jammed=False, stock=(), self_id="def_1", alliance="BLUE",
            pose_xy=(-1.4, 0.0), peers=(peer_pin,),
        )
        _, dec_pin = step_role_ai(pol, RoleState(), obs_pin)
        self.assertEqual(dec_pin.action, "defend_back_off")
        self.assertEqual(dec_pin.fault_tag, "pin-reset")

    def test_ballistic_occlusion_blocks_low_arc_and_allows_high_arc_bypass(self):
        """Catches ranged shots ghosting through defenders or adjustable high-arc shooters failing to lob over."""
        muzzle = (0.0, 0.0, 0.50)
        target = (4.5, 0.0, 1.50)
        # Tall defender placed 1.2 m in front of shooter.
        tall_blocker = [("blk", (1.2, 0.0), 0.0, 0.42, 0.42, 1.25)]
        short_defender = [("def", (1.2, 0.0), 0.0, 0.42, 0.42, 0.85)]

        low_fixed = OutputPortSpec(
            "fixed", "front", "ranged", 0.3,
            release_height_m=0.50, launch_speed_min_mps=4.0, launch_speed_max_mps=14.0,
            elev_min_rad=radians(28.0), elev_max_rad=radians(32.0),
        )
        res_blocked = solve_unobstructed_ballistic_lead(muzzle, target, low_fixed, tall_blocker)
        self.assertIsNotNone(res_blocked)
        self.assertIsNotNone(res_blocked[2])
        self.assertEqual(res_blocked[2]["blocker_id"], "blk")

        # High-arc adjustable shooter clears short defender.
        adj_shooter = OutputPortSpec(
            "adj", "front", "ranged", 0.3,
            release_height_m=0.50, launch_speed_min_mps=4.0, launch_speed_max_mps=14.0,
            elev_min_rad=radians(28.0), elev_max_rad=radians(68.0),
            has_turret=True, turret_min_rad=-1.5, turret_max_rad=1.5,
        )
        res_clear = solve_unobstructed_ballistic_lead(muzzle, target, adj_shooter, short_defender)
        self.assertIsNotNone(res_clear)
        self.assertIsNone(res_clear[2])

        # Control: close bumper contact perturbation is 0.35x attenuated with turret span.
        close_opp = [("opp", (0.85, 0.0), 0.0, 0.42, 0.42, 0.60)]
        jit_fixed = contact_perturbation_rad((0.0, 0.0), 0.45, close_opp, low_fixed)
        jit_turret = contact_perturbation_rad((0.0, 0.0), 0.45, close_opp, adj_shooter)
        self.assertGreater(jit_fixed, 0.0)
        self.assertAlmostEqual(jit_turret, jit_fixed * 0.35, places=6)

    def test_mujoco_blocker_plate_top_respects_max_height(self):
        """Catches raised MuJoCo shot_blocker plate top exceeding spec.max_height_m."""
        from types import SimpleNamespace
        from xml.etree.ElementTree import Element, SubElement
        from frc_design_kernel.trials.concept_mujoco_ports import WHEEL_RADIUS
        from frc_design_kernel.trials.concept_mujoco_setup import add_concept_bot_xml

        c = parse_concept(_make_concept_raw(stowed_h=0.50, max_h=1.10))
        spec = concept_to_robot_spec(c)
        pol = self._blocker_policy(goal_xy=[-6.0, 0.0])
        entry = SimpleNamespace(id="blk", alliance="BLUE", slot=1, spec=spec, policy=pol, start_xy=(0.0, 0.0), start_yaw_rad=0.0)
        xml = Element("mujoco")
        world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
        add_concept_bot_xml(world, motors, xml, entry, piece_radius_m=0.075)
        bm = xml.find(".//body[@name='blk_blocker_mast']")
        self.assertIsNotNone(bm)
        jnt = bm.find("joint[@name='blk_blocker_lift']")
        plate = bm.find("geom[@name='blk_blocker_plate']")
        bm_z = float(bm.attrib["pos"].split()[2])
        half_h = float(plate.attrib["size"].split()[2])
        travel = float(jnt.attrib["range"].split()[1])
        top_at_max = WHEEL_RADIUS + 0.0005 + bm_z + travel + half_h
        self.assertLessEqual(top_at_max, spec.max_height_m + 1e-4)


if __name__ == "__main__":
    unittest.main()
