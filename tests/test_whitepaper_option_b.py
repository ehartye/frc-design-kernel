"""Unit tests and failing controls for Option B Wave 1 kernel features.

Covers holonomic moving-shot lead aiming, bi-directional output faces, between-modules belly
packaging, bumper-containment stepped hoppers, shared opening discovery, excluded-rung ladder
chaining, autonomous endgame preservation, and speed-scaled forbidden-zone braking.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from math import atan2, hypot, pi
import random
from types import SimpleNamespace
import unittest

from frc_design_kernel.errors import DesignError
from frc_design_kernel.source.concept import parse_concept
from frc_design_kernel.source.concept_geometry_spec import concept_to_hopper_spec
from frc_design_kernel.source.concept_hopper import (
    compute_concept_hopper_bounds,
    hopper_slots,
    turret_mount_spec,
)
from frc_design_kernel.source.concept_lower import lower_concept_to_design
from frc_design_kernel.source.concept_packaging import solid_bounds_mm
from frc_design_kernel.trials.ai_targets import desired_port_yaw
from frc_design_kernel.trials.concept_endgame import discover_endgame_targets
from frc_design_kernel.trials.concept_lead_aim import lead_aim_azimuth, moving_shot_aligned, try_release_ranged_shot
from frc_design_kernel.trials.concept_season_env import compute_muzzle_xyz
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    concept_to_robot_spec,
    face_angle,
    heading_error,
    solve_ballistic_lead,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavNode
from frc_design_kernel.trials.driver_profile import PRESET_DRIVERS, DriverRuntime, filter_observation_for_driver
from frc_design_kernel.trials.phase_zones import clamp_velocity_for_forbidden_zones
from frc_design_kernel.trials.role_types import EndgameOpportunity, RoleDecision, RolePolicy, WorldObservation
from frc_design_kernel.trials.spatial_oracle import check_ballistic_clearance, discover_scoring_targets_from_field
from game_model.base import Coverage, DocKind, Document, Source, SourceKind
from game_model.field import CheckedAt, Period, Thing
from game_model.geometry_types import GeometryKind
from game_model.quantities import Count, Instant, Points
from game_model.scoring import Achievement, Award, Copy, Observed, PiecePassage, Touches
from game_model.vocab import Actor, Alliance, Belonging, Blank, Control, Judge, MatchLevel, Nature, PeriodKind, Side, Tested, ThingKind


def _q(value, unit="m", label="assumed", basis="synthetic test fixture"):
    return {"value": value, "unit": unit, "label": label, "basis": basis}


def _base_concept_dict(**overrides) -> dict:
    raw = {
        "schema": "frc-design-kernel/concept@1",
        "id": "alpha-bot",
        "name": "Alpha Bot",
        "basis": "Synthetic test concept.",
        "body": {
            "frameLength": _q(0.68, "m"),
            "frameWidth": _q(0.68, "m"),
            "bumper": _q(0.085, "m"),
            "stowedHeight": _q(0.55, "m"),
            "maxHeight": _q(1.20, "m"),
            "maxReach": _q(0.30, "m"),
            "groundClearance": _q(0.0508, "m"),
        },
        "drive": {
            "type": "swerve",
            "topSpeed": _q(4.5, "m/s"),
            "accel": _q(4.5, "m/s2"),
            "rotation": _q(360.0, "deg/s"),
        },
        "inputs": [{
            "id": "in_main",
            "face": "front",
            "width": _q(0.45, "m"),
            "extension": _q(0.0, "m"),
            "pieces": ["orb"],
            "headingTolerance": _q(35.0, "deg"),
            "acquireHeight": {"min": 0.0, "max": 0.25, "unit": "m", "label": "assumed", "basis": "synthetic"},
            "secondsPerPiece": _q(0.35, "s"),
            "requiresStop": False,
        }],
        "storage": {
            "capacity": {"orb": _q(10, "pieces")},
            "transferTime": _q(0.10, "s"),
        },
        "outputs": [{
            "id": "out_main",
            "face": "front",
            "kind": "ranged",
            "pieces": ["orb"],
            "secondsPerPiece": _q(0.30, "s"),
            "requiresStop": False,
            "successFraction": _q(0.95, "1"),
            "ranged": {
                "releaseHeight": _q(0.40, "m"),
                "launchSpeed": {"min": 4.0, "max": 12.0, "unit": "m/s", "label": "assumed", "basis": "synthetic"},
                "elevation": {"min": 35.0, "max": 68.0, "unit": "deg", "label": "assumed", "basis": "synthetic"},
                "aimTolerance": _q(4.0, "deg"),
                "firesWhileMoving": {
                    "maxRobotSpeed": _q(3.0, "m/s"),
                    "successFraction": _q(0.88, "1"),
                },
            },
        }],
    }
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(raw.get(k), dict):
            raw[k] = {**raw[k], **v}
        else:
            raw[k] = v
    return raw


def _check_overlaps_and_floats(design: dict, tol_mm: float = 0.5) -> tuple[list[tuple[str, str]], list[str]]:
    solids = design["solids"]
    boxes = {}
    for s in solids:
        b = solid_bounds_mm(s)
        if b is not None:
            boxes[s["name"]] = b
    overlaps = []
    names = sorted(boxes)
    for i, a in enumerate(names):
        ax0, ay0, az0, ax1, ay1, az1 = boxes[a]
        for b in names[i + 1:]:
            bx0, by0, bz0, bx1, by1, bz1 = boxes[b]
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            oz = min(az1, bz1) - max(az0, bz0)
            if ox > tol_mm and oy > tol_mm and oz > tol_mm:
                overlaps.append((a, b))
    adj: dict[str, set[str]] = {s["name"]: set() for s in solids}
    for c in design.get("contacts", ()):
        u, v = c["pair"]
        adj.setdefault(u, set()).add(v)
        adj.setdefault(v, set()).add(u)
    grounded = {s["name"] for s in solids if s["name"] in boxes and boxes[s["name"]][2] <= 0.5}
    seen = set(grounded)
    q = deque(grounded)
    while q:
        cur = q.popleft()
        for nxt in adj.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    floating = sorted(n for n in adj if n not in seen)
    return overlaps, floating


def _make_ranged_entry(drive_type: str = "swerve", faces: tuple[str, ...] = ("front",), aim_tol_rad: float = 0.08) -> RobotEntry:
    out = OutputPortSpec(
        "out_main", faces[0], "ranged", 0.25, requires_stop=False, success_fraction=1.0,
        release_height_m=0.45, launch_speed_min_mps=4.0, launch_speed_max_mps=12.0,
        elev_min_rad=0.60, elev_max_rad=1.20, aim_tol_rad=aim_tol_rad,
        has_turret=False, fires_while_moving=True, moving_max_speed_mps=3.5, moving_success_fraction=1.0,
        faces=faces,
    )
    spec = ConceptRobotSpec(
        "alpha", "Alpha", 0.68, 0.68, 0.085, 0.50, 1.10, 0.25, 45.0, 4.5, 4.5, 6.2,
        6, 0.05, (IntakePortSpec("in_main", "front", 0.45, 0.0, 0.5, 0.25),), (out,), drive_type=drive_type,
    )
    return RobotEntry("r1", "BLUE", 1, spec, RolePolicy("test", (), (), (), 0.2, 0.5, 0.1, 0.5, 0.5), (0.0, 0.0), 0.0)


def _dummy_dec(action: str = "deliver") -> RoleDecision:
    return RoleDecision(module="score", action=action, outcome="ok", reason="test", wake_s=0.0, intake_deployed=False, goal_id="t1")


class LeadAimTests(unittest.TestCase):
    def test_holonomic_lead_aim_compensates_velocity_and_falls_back_when_slow(self):
        """Catches missing velocity compensation on moving non-turret holonomic shots or non-holonomic leakage."""
        tgt = ScoringTargetSpec("BLUE", "thing.goal-opening none 1", (4.0, 0.0, 1.8), (2.0, 0.0), mode="ranged")
        swerve = _make_ranged_entry("swerve")
        diff = _make_ranged_entry("differential")
        static_bearing = atan2(tgt.center_xyz[1], tgt.center_xyz[0])

        yaw_moving = desired_port_yaw(swerve, (0.0, 0.0), 0.0, _dummy_dec(), {}, tgt, swerve.spec.output, vel_xy=(0.0, 2.0))
        self.assertLess(yaw_moving, static_bearing - 0.10)

        # Slow motion (< 0.15 m/s) falls back to static bearing.
        yaw_slow = desired_port_yaw(swerve, (0.0, 0.0), 0.0, _dummy_dec(), {}, tgt, swerve.spec.output, vel_xy=(0.0, 0.10))
        self.assertAlmostEqual(yaw_slow, static_bearing, places=5)

        # Control: non-holonomic differential drive must NOT emit velocity-compensated lead chassis yaw.
        yaw_diff = desired_port_yaw(diff, (0.0, 0.0), 0.0, _dummy_dec(), {}, tgt, diff.spec.output, vel_xy=(0.0, 2.0))
        self.assertAlmostEqual(yaw_diff, static_bearing, places=5)

    def test_moving_shot_enforces_chassis_yaw_tolerance(self):
        """Catches moving non-turret shots releasing while misaligned from the velocity-compensated lead azimuth."""
        tgt = ScoringTargetSpec("BLUE", "thing.goal-opening none 1", (4.0, 0.0, 1.8), (2.0, 0.0), mode="ranged")
        swerve = _make_ranged_entry("swerve", aim_tol_rad=0.05)
        vel = (0.0, 2.0)
        lead_az, _ = lead_aim_azimuth((0.0, 0.0), 0.0, vel, swerve.spec, tgt, swerve.spec.output)
        sol = solve_ballistic_lead((0.2, 0.0, 0.45), tgt.center_xyz, swerve.spec.output, vel)
        self.assertIsNotNone(sol)
        aligned_ok, _, _ = moving_shot_aligned(lead_az, swerve.spec.output, vel, sol[0])
        self.assertTrue(aligned_ok)

        # Control: yaw rotated 0.25 rad off lead azimuth must be refused.
        misaligned_ok, _, _ = moving_shot_aligned(lead_az + 0.25, swerve.spec.output, vel, sol[0])
        self.assertFalse(misaligned_ok)

        graph = CorridorGraph({"a": NavNode("a", 0.0, 0.0)}, [])
        scen = ConceptMatchScenario("s", "S", "test", (swerve,), (SimpleNamespace(piece_id="p1", kind="orb"),), 0.08, 0.2, graph, {"BLUE": tgt}, accuracy_scale=1.0)
        def _state(yaw_val):
            return {
                "pos": {"r1": (0.0, 0.0)}, "yaw": {"r1": yaw_val}, "vel": {"r1": vel},
                "held": {"r1": [0]}, "held_since": {0: -1.0}, "in_flight": set(), "inactive_stock": set(),
                "deliver_dwell": {"r1": 1.0}, "replan": {"r1": False}, "flights": [],
                "released": {"r1": []}, "opening_passages": {}, "missed_shots": {},
                "rng": random.Random(1), "polygons": (), "all_stock": [SimpleNamespace(piece_id="p1", kind="orb")],
            }
        st_bad = _state(lead_az + 0.30)
        self.assertFalse(try_release_ranged_shot(swerve, scen, st_bad, tgt, swerve.spec.output, 0, 1.0, 0.25, {"no_solution": False}))
        self.assertEqual(st_bad["held"]["r1"], [0])

        st_good = _state(lead_az)
        self.assertTrue(try_release_ranged_shot(swerve, scen, st_good, tgt, swerve.spec.output, 0, 1.0, 0.25, {"no_solution": False}))
        self.assertEqual(st_good["held"]["r1"], [])


class MultiFaceOutputTests(unittest.TestCase):
    def test_bidirectional_faces_validation_and_minimum_rotation(self):
        """Catches invalid faces schema acceptance or rotating 180 deg instead of choosing the closer face."""
        raw = _base_concept_dict()
        del raw["outputs"][0]["face"]
        raw["outputs"][0]["faces"] = ["front", "back"]
        c = parse_concept(raw)
        self.assertEqual(len(c.si["outputs"]), 1)
        self.assertEqual(c.si["outputs"][0]["face"], "front")
        self.assertEqual(c.si["outputs"][0]["faces"], ["front", "back"])
        spec = concept_to_robot_spec(c)
        self.assertEqual(spec.output.faces, ("front", "back"))

        # Controls: duplicate, mismatched face, or missing both must fail with DesignError.
        for mutate in (
            lambda d: d["outputs"][0].update({"faces": ["front", "front"]}),
            lambda d: d["outputs"][0].update({"face": "back", "faces": ["front", "back"]}),
            lambda d: (d["outputs"][0].pop("face", None), d["outputs"][0].pop("faces", None)),
        ):
            bad = _base_concept_dict()
            mutate(bad)
            with self.assertRaises(DesignError):
                parse_concept(bad)

        entry = _make_ranged_entry("swerve", faces=("front", "back"))
        rear_tgt = ScoringTargetSpec("BLUE", "thing.goal-opening none 1", (-4.0, 0.0, 1.8), (-2.0, 0.0), mode="ranged")
        yaw_cmd = desired_port_yaw(entry, (0.0, 0.0), 0.0, _dummy_dec("stage_for_window"), {}, rear_tgt, entry.spec.output)
        self.assertLessEqual(abs(heading_error(yaw_cmd, 0.0)), pi / 2.0 + 1e-6)
        muzzle = compute_muzzle_xyz((0.0, 0.0), 0.0, entry.spec, entry.spec.output, rear_tgt.center_xyz[:2])
        self.assertLess(muzzle[0], 0.0)
        clr = check_ballistic_clearance(muzzle, rear_tgt.center_xyz, entry.spec.output, robot_yaw_rad=0.0, check_yaw=True)
        self.assertTrue(clr.feasible)

    def test_bidirectional_lower_design_has_single_carriage_zero_overlaps_and_floats(self):
        """Catches duplicate floating output carriages or solid overlaps when lowering bi-directional outputs."""
        raw = _base_concept_dict()
        del raw["outputs"][0]["face"]
        raw["outputs"][0]["faces"] = ["front", "back"]
        design = lower_concept_to_design(parse_concept(raw))
        out_solids = [s["name"] for s in design["solids"] if s["group"] == "output"]
        self.assertEqual(len(out_solids), 1)
        overlaps, floating = _check_overlaps_and_floats(design)
        self.assertEqual(overlaps, [])
        self.assertEqual(floating, [])


class NonBoxPackagingTests(unittest.TestCase):
    def test_between_modules_packaging_lowers_cleanly_and_refuses_invalid(self):
        """Catches between-modules failing to lower pivot/belly channel, hitting corner keep-outs, or allowing invalid drives."""
        raw = _base_concept_dict(body={
            "frameLength": _q(0.62, "m"),
            "frameWidth": _q(0.62, "m"),
            "bumper": _q(0.085, "m"),
            "stowedHeight": _q(0.30, "m"),
            "maxHeight": _q(0.90, "m"),
            "maxReach": _q(0.25, "m"),
            "groundClearance": _q(0.0508, "m"),
            "bellyPackaging": "between-modules",
        })
        raw["outputs"][0]["ranged"]["releaseHeight"] = _q(0.18, "m")
        c = parse_concept(raw)
        h_spec = concept_to_hopper_spec(c)
        bounds = compute_concept_hopper_bounds(h_spec, piece_radius_m=0.065)
        self.assertAlmostEqual(bounds["fromM"][2], 0.0508 + 0.018, places=4)
        self.assertEqual(len(bounds["cornerKeepOuts"]), 4)
        mount = turret_mount_spec(h_spec)
        self.assertLess(mount["pivotM"][2], 0.25)
        slots = hopper_slots(h_spec, piece_radius_m=0.065)
        self.assertGreater(len(slots), 0)
        for sx, sy, sz in slots:
            for ko in bounds["cornerKeepOuts"]:
                b0, b1 = ko["fromM"], ko["toM"]
                dx = max(b0[0] - sx, 0.0, sx - b1[0])
                dy = max(b0[1] - sy, 0.0, sy - b1[1])
                dz = max(b0[2] - sz, 0.0, sz - b1[2])
                self.assertGreaterEqual(hypot(hypot(dx, dy), dz), 0.065 - 1e-4)

        design = lower_concept_to_design(c)
        overlaps, floating = _check_overlaps_and_floats(design)
        self.assertEqual(overlaps, [])
        self.assertEqual(floating, [])

        # Controls: non-swerve and frame < 0.50 m must raise DesignError.
        bad_drive = _base_concept_dict(body={**raw["body"]}, drive={**raw["drive"], "type": "differential"})
        with self.assertRaises(DesignError):
            parse_concept(bad_drive)
        bad_size = _base_concept_dict(body={**raw["body"], "frameLength": _q(0.48, "m")})
        with self.assertRaises(DesignError):
            parse_concept(bad_size)

    def test_bumper_containment_boosts_capacity_with_zero_bumper_overlaps(self):
        """Catches bumperContainment failing to expand upper tray capacity or overlapping bumper solids."""
        common_body = {
            "frameLength": _q(0.68, "m"),
            "frameWidth": _q(0.68, "m"),
            "bumper": _q(0.089, "m"),
            "stowedHeight": _q(0.55, "m"),
            "maxHeight": _q(1.10, "m"),
            "maxReach": _q(0.25, "m"),
            "groundClearance": _q(0.0508, "m"),
            "frameProfile": {"kind": "rear-chamfer", "shortSideFractions": [0.1, 0.1]},
        }
        in_narrow = [{**_base_concept_dict()["inputs"][0], "width": _q(0.38, "m")}]
        raw_std = _base_concept_dict(body=common_body, inputs=in_narrow, storage={"capacity": {"orb": _q(60, "pieces")}, "transferTime": _q(0.1, "s"), "bumperContainment": False})
        raw_bc = _base_concept_dict(body=common_body, inputs=in_narrow, storage={"capacity": {"orb": _q(60, "pieces")}, "transferTime": _q(0.1, "s"), "bumperContainment": True})
        c_std, c_bc = parse_concept(raw_std), parse_concept(raw_bc)
        b_std = compute_concept_hopper_bounds(concept_to_hopper_spec(c_std), piece_radius_m=0.065)
        b_bc = compute_concept_hopper_bounds(concept_to_hopper_spec(c_bc), piece_radius_m=0.065)
        self.assertIsNone(b_std["upperTrayBounds"])
        self.assertIsNotNone(b_bc["upperTrayBounds"])
        slots_std = hopper_slots(concept_to_hopper_spec(c_std), piece_radius_m=0.065)
        slots_bc = hopper_slots(concept_to_hopper_spec(c_bc), piece_radius_m=0.065)
        self.assertGreater(len(slots_bc), len(slots_std))

        design_bc = lower_concept_to_design(c_bc)
        self.assertTrue(any(s["name"].startswith("hopper_tray_") for s in design_bc["solids"]))
        overlaps, floating = _check_overlaps_and_floats(design_bc)
        self.assertEqual(overlaps, [])
        self.assertEqual(floating, [])
        # Control: disabled bumperContainment emits no upper tray solids.
        design_std = lower_concept_to_design(c_std)
        self.assertFalse(any(s["name"].startswith("hopper_tray_") for s in design_std["solids"]))


@dataclass
class _FakeItem:
    of: str
    kind: GeometryKind
    alliance: object
    copy: int = 1
    outline: tuple = ()
    through: tuple = (0.0, 0.0, -1.0)
    pieces: tuple = ()


class _FakeField:
    def __init__(self, items, boundary=((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))):
        self.items = tuple(items)
        self.boundary = boundary

    def item(self, of, alliance, copy):
        return next((i for i in self.items if i.of == of and i.alliance == alliance and i.copy == copy), None)


class _FakeSeason:
    def __init__(self, awards, rows=None):
        self._awards = tuple(awards)
        self.rows = dict(rows or {})

    def of_type(self, cls):
        return self._awards if cls is Award else ()


class DiscoveryAndWave3Tests(unittest.TestCase):
    def test_shared_opening_discovery_emits_both_alliances_and_hydrates(self):
        """Catches neutral shared openings being dropped instead of emitting targets for both alliances."""
        shared_open = _FakeItem(
            "thing.tower-opening", GeometryKind.OPENING, Blank.NOT_APPLICABLE, 1,
            outline=((-0.6, -0.6, 2.5), (0.6, -0.6, 2.5), (0.6, 0.6, 2.5), (-0.6, 0.6, 2.5)),
            through=(0.0, 0.0, -1.0),
        )
        blue_only = _FakeItem(
            "thing.side-opening", GeometryKind.OPENING, Alliance.BLUE, 1,
            outline=((-5.0, -0.4, 1.5), (-5.0, 0.4, 1.5), (-4.6, 0.4, 1.5), (-4.6, -0.4, 1.5)),
            through=(1.0, 0.0, 0.0),
        )
        tgts = discover_scoring_targets_from_field(None, _FakeField((shared_open, blue_only)))
        shared_als = sorted(t.alliance for t in tgts if t.opening_key.startswith("thing.tower-opening"))
        self.assertEqual(shared_als, ["BLUE", "RED"])
        self.assertTrue(all(t.opening_normal == (0.0, 0.0, -1.0) for t in tgts if t.opening_key.startswith("thing.tower-opening")))
        # Control: alliance-specific opening emits only its owning alliance.
        side_als = [t.alliance for t in tgts if t.opening_key.startswith("thing.side-opening")]
        self.assertEqual(side_als, ["BLUE"])

    def test_excluded_rung_discovery_binds_true_rung_and_diagonal_step_reach(self):
        """Catches progressive climb awards ignoring excluded lower rungs or omitting diagonal step reach."""
        na = Blank.NOT_APPLICABLE
        doc = Document(id="doc.synthetic", label="Synthetic", kind=DocKind.MANUAL, version="1", issued=na, location=na, sha256=na)
        src = (Source(id="src.r1", label="R1", key="R1", kind=SourceKind.NUMBERED_RULE, document=doc, page=na, quote="synthetic", coverage=Coverage.COVERED),)
        def _mk_th(tid, lbl):
            return Thing(id=tid, label=lbl, sources=src, kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=())
        t_a = _mk_th("thing.bar-alpha", "Bar Alpha")
        t_b = _mk_th("thing.bar-beta", "Bar Beta")
        t_c = _mk_th("thing.bar-gamma", "Bar Gamma")
        r_bot = Thing(id="thing.robot-body", label="Robot Body", sources=src, kind=ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=())
        chk = CheckedAt(at=Instant(0, "s"), reached_by=na, any_moment=False, rest_from=na)
        per = Period(id="period.tele", label="Tele", sources=src, kind=PeriodKind.PHASE, start=Instant(0, "s"), end=Instant(135, "s"), control=Control.DRIVER_OPERATED)
        own = lambda th: Copy(of=th, side=Side.OWN)
        def _mk_aw(aid, pts, excl):
            conds = (Touches(robot=Tested.ACTOR, part=r_bot, things=(own(t_a), own(t_b), own(t_c)), excludes=(), via=(), within=(), touching=True),)
            if excl:
                conds = conds + (Touches(robot=Tested.ACTOR, part=r_bot, things=tuple(own(x) for x in excl), excludes=(), via=(), within=(), touching=False),)
            obs = Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, conditions=conds)
            ach = Achievement(id=f"ach.{aid}", label=aid, sources=src, actor=Actor.ROBOT, test=obs)
            return Award(id=aid, label=aid, sources=src, achievement=ach, value=Points(pts), during=(per,), assessed=chk, levels=(MatchLevel.QUALIFICATION,))
        season = _FakeSeason((
            _mk_aw("award.bar-a", 4, ()),
            _mk_aw("award.bar-b", 6, (t_a,)),
            _mk_aw("award.bar-c", 10, (t_a, t_b)),
        ))
        def _bar(tid, x, z):
            pc = SimpleNamespace(plan=((x - 0.02, -0.5), (x + 0.02, -0.5), (x + 0.02, 0.5), (x - 0.02, 0.5)), band=(z - 0.02, z + 0.02))
            return _FakeItem(tid, GeometryKind.SHAPE, Alliance.BLUE, 1, pieces=(pc,))
        fg = _FakeField((_bar("thing.bar-alpha", 4.0, 1.20), _bar("thing.bar-beta", 5.0, 1.50), _bar("thing.bar-gamma", 5.6, 1.90)))
        res = discover_endgame_targets(season, fg)["BLUE"]
        by_tid = {e.key.split()[0]: e for e in res}
        self.assertEqual(by_tid["thing.bar-alpha"].points_by_period["TELEOP"], 4.0)
        self.assertEqual(by_tid["thing.bar-beta"].points_by_period["TELEOP"], 6.0)
        self.assertEqual(by_tid["thing.bar-gamma"].points_by_period["TELEOP"], 10.0)
        self.assertEqual(by_tid["thing.bar-gamma"].level_rank, 3)
        self.assertAlmostEqual(by_tid["thing.bar-beta"].step_reach_m, hypot(1.0, 0.30), places=3)
        self.assertAlmostEqual(by_tid["thing.bar-gamma"].step_reach_m, max(hypot(1.0, 0.30), hypot(0.6, 0.40)), places=3)

    def test_driver_profile_preserves_endgame_during_autonomous(self):
        """Catches late-endgame delay wiping valid autonomous climb targets."""
        vet = PRESET_DRIVERS["veteran"]
        eg = EndgameOpportunity("eg1", None, True, False, 3.0)
        obs_auto = WorldObservation(
            now_s=0.5, distance_m=0.0, phase="AUTONOMOUS", enabled=True, safe=True,
            remaining_s=15.5, held=0, capacity=4, jammed=False, stock=(),
            score_target=None, ferry_target=None, defend_target=None,
            endgame_target=eg, releases=0, field_stock_count=0, score_margin=0.0,
        )
        out_auto, _ = filter_observation_for_driver(obs_auto, vet, DriverRuntime())
        self.assertIsNotNone(out_auto.endgame_target)
        # Control: during DRIVER_OPERATED with remaining_s=15.5, veteran delays endgame target.
        obs_tele = WorldObservation(
            now_s=120.0, distance_m=0.0, phase="DRIVER_OPERATED", enabled=True, safe=True,
            remaining_s=15.5, held=0, capacity=4, jammed=False, stock=(),
            score_target=None, ferry_target=None, defend_target=None,
            endgame_target=eg, releases=0, field_stock_count=0, score_margin=0.0,
        )
        out_tele, _ = filter_observation_for_driver(obs_tele, vet, DriverRuntime())
        self.assertIsNone(out_tele.endgame_target)

    def test_phase_zones_kinematic_braking_scales_with_speed(self):
        """Catches fixed braking margin failing to slow high-speed robots before crossing forbidden zones."""
        plan = ((-4.0, -3.0), (0.0, -3.0), (0.0, 3.0), (-4.0, 3.0))
        rules = (("ENTIRELY_IN", "BUMPERS", ((plan, (-4.0, 0.0, -3.0, 3.0), None),)),)
        # At speed 4.5 m/s, stopping margin is 4.5^2/(2*3.5) + 0.18 = 3.07 m -> clamps at d=2.0 m.
        vx_fast, _ = clamp_velocity_for_forbidden_zones((2.0, 0.0), (-4.5, 0.0), rules, 0.45, margin_m=0.25, accel_mps2=3.5)
        self.assertGreaterEqual(vx_fast, -1e-6)
        # Control: at slow speed 0.5 m/s, margin is 0.25 m -> passes through unclamped at d=2.0 m.
        vx_slow, _ = clamp_velocity_for_forbidden_zones((2.0, 0.0), (-0.5, 0.0), rules, 0.45, margin_m=0.25, accel_mps2=3.5)
        self.assertAlmostEqual(vx_slow, -0.5, places=6)


if __name__ == "__main__":
    unittest.main()
