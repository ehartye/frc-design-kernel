"""Season-neutral regression tests for staging sub-zones, hollow top openings, rolling physics, and 2-axle ramps.

Every test names the specific failure mode it catches and includes a failing control.
"""

from __future__ import annotations

from datetime import date
from fractions import Fraction
import json
from math import hypot, radians
from pathlib import Path
import random
import tempfile
from types import SimpleNamespace
import unittest
from xml.etree.ElementTree import fromstring

from game_model import (
    Band,
    Belonging,
    Blank,
    Choice,
    Count,
    Coverage,
    Dimension,
    DocKind,
    Document,
    Exactness,
    Firmness,
    Length,
    Measure,
    Piece,
    Shape,
    Source,
    SourceKind,
    Supply,
    Tape,
    Thing,
    ThingKind,
    Unbounded,
    Zone,
    ZoneForm,
)
from game_model.geometry import read_geometry
from game_model.geometry_types import GeometryKind

from frc_design_kernel.trials.concept_collision import ramp_pose_3d
from frc_design_kernel.trials.concept_geometry import extract_season_supplies
from frc_design_kernel.trials.concept_kinematic_ports import _advance_flights
from frc_design_kernel.trials.concept_mujoco import build_concept_match_xml
from frc_design_kernel.trials.concept_mujoco_ports import OpeningPassageWatcher
from frc_design_kernel.trials.concept_season_env import TraversableRamp
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    IntakePortSpec,
    OutputPortSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavNode
from frc_design_kernel.trials.mujoco_run import engine as mujoco_engine

from .game_model import referee_yard as yard


def _mujoco_available() -> bool:
    try:
        mujoco_engine()
        return True
    except Exception:
        return False


def _quat_rotate_vec(q: tuple[float, float, float, float], v: tuple[float, float, float]) -> tuple[float, float, float]:
    w, x, y, z = q
    vx, vy, vz = v
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return (
        vx + w * tx + (y * tz - z * ty),
        vy + w * ty + (z * tx - x * tz),
        vz + w * tz + (x * ty - y * tx),
    )


def _synthetic_staging_season(include_subzone: bool = True, divider_m: float = 0.0508):
    doc = Document(
        id="doc.test", label="synthetic", kind=DocKind.MANUAL, version="1",
        issued=date(2000, 1, 1), location="synthetic", sha256="0" * 64,
    )
    src = Source(
        id="src.staging", label="staging rule", key="S1", kind=SourceKind.NUMBERED_RULE,
        document=doc, page=1, quote="orbs staged in center box", coverage=Coverage.COVERED,
    )
    field_thing = Thing(
        id="thing.field", label="field", sources=(src,), kind=ThingKind.FIELD,
        belongs=Belonging.SHARED, copies=Count(1), part_of=(),
    )
    zone_mid = Zone(
        id="zone.midfield", label="midfield", sources=(src,), form=ZoneForm.VOLUME,
        belongs=Belonging.SHARED, copies=Count(1), top=Unbounded.UNBOUNDED,
        tape=Tape.INCLUDED, part_of=(field_thing,),
    )
    orb = Piece(
        id="piece.orb", label="orb", sources=(src,), shape=Shape.BALL,
        firmness=Firmness.RIGID, belongs=Belonging.SHARED,
    )
    divider = Thing(
        id="thing.midfield-divider", label="divider", sources=(src,),
        kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.SHARED,
        copies=Count(1), part_of=(field_thing,),
    )
    sup = Supply(
        id="supply.midfield", label="midfield supply", sources=(src,),
        piece=orb, at=zone_mid, whose=Belonging.SHARED,
        least=Count(80), most=Count(80), chosen=Choice.DEFAULT,
        share_of=(), events=(),
    )
    dim_diam = Dimension(
        id="dim.orb-diam", label="orb diameter", sources=(src,),
        of=orb, measure=Measure.DIAMETER,
        value=Band(nominal=Length(Fraction(15, 100)), least=Blank.NOT_STATED, most=Blank.NOT_STATED, exactness=Exactness.EXACT),
        reference=Blank.NOT_APPLICABLE,
    )
    dims = [dim_diam]
    if divider_m > 0.0:
        dims.append(Dimension(
            id="dim.divider-w", label="divider width", sources=(src,),
            of=divider, measure=Measure.WIDTH,
            value=Band(nominal=Length(Fraction(divider_m).limit_denominator(10000)), least=Blank.NOT_STATED, most=Blank.NOT_STATED, exactness=Exactness.EXACT),
            reference=Blank.NOT_APPLICABLE,
        ))
    rows = {
        Thing: [field_thing, divider],
        Zone: [zone_mid],
        Piece: [orb],
        Supply: [sup],
        Dimension: dims,
    }

    class _FakeSeason:
        def of_type(self, cls):
            return list(rows.get(cls, ()))

    items = [
        SimpleNamespace(
            of="zone.midfield", kind=GeometryKind.SHAPE, alliance=Blank.NOT_APPLICABLE, copy=1,
            source=SimpleNamespace(cited=("src.staging",)),
            pieces=(SimpleNamespace(plan=((-3.0, -3.5), (3.0, -3.5), (3.0, 3.5), (-3.0, 3.5)), band=(0.0, 0.0)),),
        ),
    ]
    if include_subzone:
        items.append(SimpleNamespace(
            of="zone.midfield-orb-staging", kind=GeometryKind.SHAPE, alliance=Blank.NOT_APPLICABLE, copy=1,
            source=SimpleNamespace(cited=("src.staging",)),
            pieces=(SimpleNamespace(plan=((-0.80, -1.80), (0.80, -1.80), (0.80, 1.80), (-0.80, 1.80)), band=(0.0, 0.0)),),
        ))
    field = SimpleNamespace(
        boundary=((-6.0, -4.0), (6.0, -4.0), (6.0, 4.0), (-6.0, 4.0)),
        items=tuple(items),
    )
    return _FakeSeason(), field


def _hollow_goal_field():
    root = Path(tempfile.mkdtemp(prefix="concept-hollow-"))
    auth = yard.authored()
    # Add a solid goal structure enclosing a horizontal top opening at z=1.35.
    auth["items"].append({
        "of": "thing.goal-box", "alliance": "blue", "copy": 1, "kind": "shape",
        "source": {"cited": ["src.book"]},
        "pieces": [
            {"plan": [[3.0, -0.5], [4.0, -0.5], [4.0, 0.5], [3.0, 0.5]], "band": [0.0, 0.90]},
            {"plan": [[3.0, -0.5], [4.0, -0.5], [4.0, 0.5], [3.0, 0.5]], "band": [0.90, 1.35]},
        ],
    })
    auth["items"].append({
        "of": "thing.goal-mouth", "alliance": "blue", "copy": 1, "kind": "opening",
        "source": {"cited": ["src.book"]},
        "outline": [[3.1, -0.4, 1.35], [3.9, -0.4, 1.35], [3.9, 0.4, 1.35], [3.1, 0.4, 1.35]],
        "through": [0.0, 0.0, -1.0],
    })
    (root / "authored.json").write_text(json.dumps(auth), encoding="utf-8")
    (root / "extracted.json").write_text(json.dumps(yard.EXTRACTED), encoding="utf-8")
    return read_geometry(root)


class TestStagingSubzoneAndDivider(unittest.TestCase):
    def test_staging_subzone_precedence_divider_gap_and_non_overlap(self):
        """Catches neutral-zone supply packing ignoring a staging sub-zone or overlapping across a center divider."""
        season, field = _synthetic_staging_season(include_subzone=True, divider_m=0.0508)
        res = extract_season_supplies(season, field)
        stock = res["stock"]
        self.assertEqual(len(stock), 80)
        xs = [s.at_xyz[0] for s in stock]
        ys = [s.at_xyz[1] for s in stock]
        self.assertGreaterEqual(min(xs), -0.80)
        self.assertLessEqual(max(xs), 0.80)
        self.assertGreaterEqual(min(ys), -1.80)
        self.assertLessEqual(max(ys), 1.80)
        # Center divider gap across x = 0: inner centers at least 0.5 * divider + radius away from 0.
        min_abs_x = min(abs(x) for x in xs)
        self.assertGreaterEqual(min_abs_x, 0.0254 + 0.075 - 0.002)
        # Zero pairwise sphere overlap (diameter = 0.15 m).
        min_dist = min(
            hypot(stock[i].at_xyz[0] - stock[j].at_xyz[0], stock[i].at_xyz[1] - stock[j].at_xyz[1])
            for i in range(len(stock)) for j in range(i + 1, len(stock))
            if abs(stock[i].at_xyz[2] - stock[j].at_xyz[2]) < 0.05
        )
        self.assertGreaterEqual(min_dist, 0.15 - 1e-4)

    def test_control_without_subzone_spreads_into_parent_zone(self):
        """Control: without a staging sub-zone, parent zone spreads pieces outside the staging box."""
        season, field = _synthetic_staging_season(include_subzone=False, divider_m=0.0508)
        res = extract_season_supplies(season, field)
        xs = [s.at_xyz[0] for s in res["stock"]]
        ys = [s.at_xyz[1] for s in res["stock"]]
        self.assertTrue(max(abs(x) for x in xs) > 1.2 or max(abs(y) for y in ys) > 2.2)


class TestTwoAxleRampPose(unittest.TestCase):
    def test_overlapping_ramp_max_envelope_and_two_axle_pitch(self):
        """Catches early-return on overlapping ramp pieces and single-point center-only ramp tilt."""
        outer = TraversableRamp("thing.ramp none 1", ((-0.60, -1.0), (0.60, -1.0), (0.60, 1.0), (-0.60, 1.0)), 0.14)
        inner = TraversableRamp("thing.ramp none 1", ((-0.30, -1.0), (0.30, -1.0), (0.30, 1.0), (-0.30, 1.0)), 0.18)
        ramps = (outer, inner)
        # Approach from -x: center at -0.75 is off the ramp, but front axle at -0.47 is on outer ramp -> lifts & pitches nose-up (+Z).
        z_climb, q_climb = ramp_pose_3d((-0.75, 0.0), 0.0, ramps, clearance_m=0.05, wheelbase_m=0.56, track_m=0.56)
        self.assertGreater(z_climb, 0.01)
        fwd_climb = _quat_rotate_vec(q_climb, (1.0, 0.0, 0.0))
        self.assertGreater(fwd_climb[2], 0.02, "Front axle on ramp must pitch robot nose-up (+Z)")
        # Crest at x = 0.0: takes max height of overlapping inner ridge (0.18 m), level pitch.
        z_crest, q_crest = ramp_pose_3d((0.0, 0.0), 0.0, ramps, clearance_m=0.05, wheelbase_m=0.56, track_m=0.56)
        self.assertGreaterEqual(z_crest, 0.175)
        fwd_crest = _quat_rotate_vec(q_crest, (1.0, 0.0, 0.0))
        self.assertAlmostEqual(fwd_crest[2], 0.0, places=4)
        # Descent at x = +0.50: rear axle higher than front axle -> pitches nose-down (-Z).
        z_desc, q_desc = ramp_pose_3d((0.50, 0.0), 0.0, ramps, clearance_m=0.05, wheelbase_m=0.56, track_m=0.56)
        self.assertGreater(z_desc, 0.01)
        fwd_desc = _quat_rotate_vec(q_desc, (1.0, 0.0, 0.0))
        self.assertLess(fwd_desc[2], -0.02, "Descending ramp must pitch robot nose-down (-Z)")

    def test_control_insufficient_clearance_stays_flat(self):
        """Control: a robot below ramp min_clearance_m gets zero lift and flat orientation."""
        ramp = TraversableRamp("thing.ramp none 1", ((-0.60, -1.0), (0.60, -1.0), (0.60, 1.0), (-0.60, 1.0)), 0.16, min_clearance_m=0.05)
        z_off, q = ramp_pose_3d((0.0, 0.0), 0.0, (ramp,), clearance_m=0.02, wheelbase_m=0.56, track_m=0.56)
        self.assertEqual(z_off, 0.0)
        self.assertAlmostEqual(_quat_rotate_vec(q, (1.0, 0.0, 0.0))[2], 0.0, places=6)


class TestHollowOpeningAndRollingRecirculation(unittest.TestCase):
    @unittest.skipUnless(_mujoco_available(), "MuJoCo runtime not installed")
    def test_hollow_top_opening_pass_through_and_floor_rolling_recirculation(self):
        """Catches solid top-cap blocking shots into top openings and missing rolling floor recirculation."""
        mj = mujoco_engine()
        field = _hollow_goal_field()
        stock = (StockSeed("orb-1", "piece.orb", (3.5, 0.0, 2.0), "zone.yard blue 1"),)
        scenario = ConceptMatchScenario(
            id="hollow-test", title="Hollow Goal Test", scope="solo",
            robots=(), scoring_targets={}, stock=stock,
            graph=CorridorGraph(points={"a": NavNode("a", 0.0, 0.0, "field")}, edges=()),
            piece_radius_m=0.075, piece_mass_kg=0.22,
        )
        xml_str = build_concept_match_xml(field, scenario, step_dt=0.004)
        root = fromstring(xml_str)
        geom_names = [g.attrib.get("name", "") for g in root.findall(".//geom")]
        self.assertTrue(any("_rim_" in n for n in geom_names), "Top-opening structure must emit hollow rim walls")
        carpet = root.find(".//geom[@name='carpet']")
        self.assertEqual(carpet.attrib.get("friction"), "0.85 0.010 0.014")
        piece_geom = root.find(".//geom[@name='piece_orb-1_geom']")
        self.assertEqual(piece_geom.attrib.get("friction"), "0.80 0.010 0.014")
        freejoint = root.find(".//freejoint[@name='piece_orb-1_free']")
        self.assertNotIn("damping", freejoint.attrib)

        model = mj.MjModel.from_xml_string(xml_str)
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        bid = model.body("piece_orb-1").id
        watcher = OpeningPassageWatcher(
            field, "thing.goal-mouth blue 1", "", 0.075,
            after_score="return", return_x_m=2.6, return_y_band_m=(-1.0, 1.0), alliance="BLUE", seed=7,
        )
        watcher.register(bid, "orb-1", "bot-1", data.xpos[bid])
        ctx = {"bid_to_idx": {bid: 0}, "inactive_idx": set(), "supply_queues": {}}

        scored_at = None
        eject_speed = None
        eject_z = None
        events = []
        dt = 0.004
        for step in range(700):
            t = round((step + 1) * dt, 6)
            mj.mj_step(model, data)
            ev = watcher.step(t, data, model=model, ctx=ctx)
            if ev:
                events.extend(ev)
                if scored_at is None:
                    scored_at = t
            if scored_at is not None and eject_speed is None and t >= scored_at + 0.37:
                dadr = model.jnt_dofadr[model.body_jntadr[bid]]
                eject_speed = hypot(float(data.qvel[dadr]), float(data.qvel[dadr + 1]))
                eject_z = float(data.xpos[bid][2])
        self.assertIsNotNone(scored_at, "Ball dropped into hollow top opening must pass through and record event")
        self.assertEqual(events[0]["key"], "thing.goal-mouth blue 1")
        self.assertIsNotNone(eject_speed)
        self.assertLess(eject_z, 0.20, "Recirculated ball must exit at floor level")
        self.assertGreater(eject_speed, 1.0, "Recirculated ball must roll outward with speed > 1.0 m/s")
        # After rolling for ~2 s, carpet rolling friction must decelerate the ball cleanly.
        dadr = model.jnt_dofadr[model.body_jntadr[bid]]
        final_speed = hypot(float(data.qvel[dadr]), float(data.qvel[dadr + 1]))
        self.assertLess(final_speed, eject_speed * 0.85, "Carpet rolling friction must decelerate rolling ball")


class TestKinematicSmoothRollout(unittest.TestCase):
    def test_kinematic_return_creates_smooth_rollout_instead_of_teleport(self):
        """Catches kinematic returned pieces teleporting in 1 frame instead of rolling smoothly on the floor."""
        st = {
            "all_stock": [StockSeed("orb-1", "piece.orb", (3.5, 0.0, 1.35), "zone.yard blue 1")],
            "stock_pos": [[3.5, 0.0, 1.35]],
            "piece_specs": {},
            "default_radius": 0.075,
            "scores": {"BLUE": 0.0, "RED": 0.0},
            "last_snap_t": 0.0,
            "in_flight": {0},
            "inactive_stock": set(),
            "cleared_pieces": set(),
            "supply_queues": {},
            "rng": random.Random(3),
            "flights": [{
                "kind": "shot", "idx": 0, "robot": "bot-1", "alliance": "BLUE",
                "opening_key": "thing.goal-mouth blue 1", "sensor_key": "",
                "return_x": 2.4, "return_y_band": (-0.9, 0.9), "after_score": "return",
                "muzzle": (1.5, 0.0, 0.5), "vel": (3.0, 0.0, 4.0),
                "t0": 0.0, "t_entry": 0.5, "t_beam": 0.65, "hit": True, "entered": False, "entry_at": None,
            }],
        }
        ev = _advance_flights(st, 0.5)
        self.assertEqual(len(ev), 1)
        self.assertEqual(len(st["flights"]), 1)
        self.assertEqual(st["flights"][0]["kind"], "rollout")
        self.assertIn(0, st["in_flight"])
        p0 = list(st["stock_pos"][0])
        _advance_flights(st, 0.75)
        p1 = list(st["stock_pos"][0])
        _advance_flights(st, 1.05)
        p2 = list(st["stock_pos"][0])
        _advance_flights(st, 1.40)
        p3 = list(st["stock_pos"][0])
        self.assertNotIn(0, st["in_flight"])
        self.assertAlmostEqual(p1[2], 0.075, places=4)
        self.assertGreater(hypot(p1[0] - p0[0], p1[1] - p0[1]), 0.05)
        self.assertGreater(hypot(p2[0] - p1[0], p2[1] - p1[1]), 0.05)
        self.assertGreater(hypot(p3[0] - p2[0], p3[1] - p2[1]), 0.01)

    def test_control_leave_after_score_does_not_rollout(self):
        """Control: after_score='leave' immediately retires the piece with no rollout flight."""
        st = {
            "all_stock": [StockSeed("orb-1", "piece.orb", (3.5, 0.0, 1.35), "zone.yard blue 1")],
            "stock_pos": [[3.5, 0.0, 1.35]],
            "piece_specs": {},
            "default_radius": 0.075,
            "scores": {"BLUE": 0.0, "RED": 0.0},
            "last_snap_t": 0.0,
            "in_flight": {0},
            "inactive_stock": set(),
            "cleared_pieces": set(),
            "supply_queues": {},
            "rng": random.Random(3),
            "flights": [{
                "kind": "shot", "idx": 0, "robot": "bot-1", "alliance": "BLUE",
                "opening_key": "thing.goal-mouth blue 1", "sensor_key": "",
                "return_x": 2.4, "return_y_band": (-0.9, 0.9), "after_score": "leave",
                "muzzle": (1.5, 0.0, 0.5), "vel": (3.0, 0.0, 4.0),
                "t0": 0.0, "t_entry": 0.5, "t_beam": 0.65, "hit": True, "entered": False, "entry_at": None,
            }],
        }
        _advance_flights(st, 0.5)
        self.assertEqual(st["flights"], [])
        self.assertIn(0, st["inactive_stock"])
        self.assertNotIn(0, st["in_flight"])


if __name__ == "__main__":
    unittest.main()
