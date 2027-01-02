"""Unit tests and failing controls for sparse piece clearing, start-wall contact, and piece-control scope."""

from __future__ import annotations

from math import pi
from pathlib import Path
from types import SimpleNamespace
import unittest

from frc_design_kernel.trials.concept_kinematic import _build_snapshot
from frc_design_kernel.trials.concept_mujoco_snapshot import build_3d_snapshot
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    StockSeed,
)
from frc_design_kernel.trials.start_wall import (
    discover_start_wall_contacts,
    polygon_distance_2d,
    robot_start_wall_touches,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph
from frc_design_kernel.trials.role_types import RolePolicy
from game_model.base import Document, Source
from game_model.field import Piece, Thing
from game_model.geometry_types import GeometryItem, GeometryKind, ItemSource, PlanPiece
from game_model.quantities import Count
from game_model.referee import Referee
from game_model.referee_world import World
from game_model.rules import Requirement
from game_model.scoring import Copy, Touches
from game_model.snapshots import read_snapshot
from game_model.vocab import Alliance, Belonging, Blank, Firmness, Must, Shape, Side, Stage, Support, Tested, ThingKind
from game_model.vocab_docs import Coverage, DocKind, SourceKind

SEASONS = Path(__file__).resolve().parents[1] / "seasons"
NA = Blank.NOT_APPLICABLE


def _fake_source() -> Source:
    doc = Document(id="doc.syn", label="Synthetic", kind=DocKind.MANUAL, version="1", issued=NA, location="https://example.invalid/m")
    return Source(id="src.syn", label="rule S", key="S", kind=SourceKind.SECTION, document=doc, page=1, quote="Synthetic rule.", coverage=Coverage.COVERED)


def _make_robot(rid: str, alliance: str, slot: int, start_xy: tuple[float, float], yaw: float = 0.0) -> RobotEntry:
    spec = ConceptRobotSpec(
        id=f"spec-{rid}",
        name=rid,
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=0.50,
        max_height_m=1.00,
        max_reach_m=0.30,
        mass_kg=50.0,
        top_speed_mps=4.0,
        accel_mps2=4.0,
        rot_rad_s=6.0,
        capacity=1,
        transfer_s=0.2,
        inputs=(IntakePortSpec(id="in-0", face="front", width_m=0.5, extension_m=0.1, heading_tol_rad=0.4, seconds_per_piece=0.4),),
        outputs=(OutputPortSpec(id="out-0", face="front", kind="place", seconds_per_piece=0.4),),
    )
    policy = RolePolicy(
        label="test", retrieval="nearest", areas=(), behaviors=(),
        decision_interval_s=0.2, commitment_s=0.5, confirm_s=0.2, recovery_s=0.5, cooldown_s=0.5,
    )
    return RobotEntry(id=rid, alliance=alliance, slot=slot, spec=spec, policy=policy, start_xy=start_xy, start_yaw_rad=yaw)


def _make_piece_row(pid: str) -> Piece:
    return Piece(id=pid, label="BLOCK", sources=(_fake_source(),), term="BLOCK", belongs=Belonging.SHARED, shape=Shape.CUBE, firmness=Firmness.RIGID)


def _make_scenario(sid: str, robots: tuple[RobotEntry, ...], stock: tuple[StockSeed, ...]) -> ConceptMatchScenario:
    return ConceptMatchScenario(
        id=sid, title=sid, scope="unit", piece_radius_m=0.10, piece_mass_kg=0.20,
        graph=CorridorGraph(points={}, edges=()), scoring_targets={}, robots=robots, stock=stock,
    )


def _fake_3d_data(robot_xy: tuple[float, float], yaw: float, stock_xyz: dict[int, tuple[float, float, float]]):
    import math

    class _Mat:
        def __init__(self, angle: float):
            c, s = math.cos(angle), math.sin(angle)
            self._rows = ((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))

        def reshape(self, _r: int, _c: int):
            return self

        def __getitem__(self, idx: tuple[int, int]):
            return self._rows[idx[0]][idx[1]]

    xpos = {1: [robot_xy[0], robot_xy[1], 0.0508]}
    xpos.update({bid: list(xyz) for bid, xyz in stock_xyz.items()})
    xmat = {1: _Mat(yaw)}
    qpos = [0.0] * 8
    return SimpleNamespace(xpos=xpos, xmat=xmat, qpos=qpos)


def _make_3d_ctx(robot: RobotEntry, stock: list[StockSeed], *, start_wall_targets=None):
    drv = SimpleNamespace(
        root=1,
        intake_ports=((0, 0, 0),),
        has_climber=False,
        mast_z=0.0,
        lift_jnt=0,
        held=[],
        latched_s=None,
        latched_key=None,
        snapped=False,
        blocker_ext_m=0.0,
    )
    return {
        "drivers": {robot.id: drv},
        "all_stock": stock,
        "inactive_idx": set(),
        "placements": SimpleNamespace(piece_support={}),
        "crossing_piece_overrides": {},
        "arrival_piece_overrides": {},
        "park_platforms": None,
        "start_wall_targets": start_wall_targets or {},
    }


def _make_synthetic_wall_season_and_field(*, include_wall_shape: bool = True):
    s_src = _fake_source()
    t_robot = Thing(
        id="thing.robot", label="ROBOT", sources=(s_src,), term="ROBOT",
        kind=ThingKind.ROBOT, belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=(),
    )
    t_carpet = Thing(
        id="thing.carpet", label="CARPET", sources=(s_src,), term="CARPET",
        kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.SHARED, copies=Count(1), part_of=(),
    )
    t_wall = Thing(
        id="thing.end-wall", label="END WALL", sources=(s_src,), term="END WALL",
        kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(),
    )
    t_plat = Thing(
        id="thing.start-platform", label="PLATFORM", sources=(s_src,), term="PLATFORM",
        kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(),
    )
    req = SimpleNamespace(
        id="req.start-wall",
        must=Must.MUST,
        when=(Stage.MATCH_START,),
        demands=(
            Touches(robot=Tested.ACTOR, part=t_robot, things=(t_carpet,), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT),
            Touches(robot=Tested.ACTOR, part=t_robot, things=(Copy(of=t_plat, side=Side.OWN),), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT),
            Touches(robot=Tested.ACTOR, part=t_robot, things=(Copy(of=t_wall, side=Side.OWN),), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT),
        ),
    )

    class _FakeSeason:
        rows = {
            "thing.robot": t_robot,
            "thing.carpet": t_carpet,
            "thing.end-wall": t_wall,
            "thing.start-platform": t_plat,
        }

        def of_type(self, cls):
            if cls is Requirement:
                return (req,)
            return ()

    src = ItemSource()
    items = [
        GeometryItem(
            of="thing.carpet", alliance=NA, copy=1, kind=GeometryKind.SHAPE, source=src,
            pieces=(PlanPiece(plan=((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0)), band=(-0.01, 0.0)),),
        ),
        GeometryItem(
            of="thing.start-platform", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=src,
            pieces=(PlanPiece(plan=((6.0, -1.0), (8.0, -1.0), (8.0, 1.0), (6.0, 1.0)), band=(0.0, 0.05)),),
        ),
        GeometryItem(
            of="thing.start-platform", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=src,
            pieces=(PlanPiece(plan=((-8.0, -1.0), (-6.0, -1.0), (-6.0, 1.0), (-8.0, 1.0)), band=(0.0, 0.05)),),
        ),
    ]
    if include_wall_shape:
        items.extend([
            GeometryItem(
                of="thing.end-wall", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, source=src,
                pieces=(PlanPiece(plan=((8.0, -3.2), (8.4, -3.2), (8.4, 3.2), (8.0, 3.2)), band=(0.0, 2.0)),),
            ),
            GeometryItem(
                of="thing.end-wall", alliance=Alliance.RED, copy=1, kind=GeometryKind.SHAPE, source=src,
                pieces=(PlanPiece(plan=((-8.4, -3.2), (-8.0, -3.2), (-8.0, 3.2), (-8.4, 3.2)), band=(0.0, 2.0)),),
            ),
        ])
    field = SimpleNamespace(
        boundary=((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0)),
        items=tuple(items),
        pieces=(),
    )
    return _FakeSeason(), field


class TestMujocoSparsePieceClearing(unittest.TestCase):
    def test_inactive_unplaced_piece_emits_none_and_clears_world(self):
        """Catches stale piece holder remaining forever in World.pieces after a banked piece becomes inactive."""
        r = _make_robot("blue-1", "BLUE", 1, (1.0, 0.0))
        stock = [StockSeed("p1", "piece.block", (1.0, 0.0, 0.2), "zone.field none 1")]
        scenario = _make_scenario("sparse-test", (r,), tuple(stock))
        ctx = _make_3d_ctx(r, stock)
        ctx["drivers"][r.id].held = [10]
        stock_bodies = {10: "p1"}
        stock_bids = [10]

        world = World(rows={"piece.block": _make_piece_row("piece.block")}, robots_in_match=1)
        data0 = _fake_3d_data((1.0, 0.0), 0.0, {10: (1.0, 0.0, 0.25)})
        snap0 = build_3d_snapshot(scenario, data0, ctx, stock_bodies, stock_bids, 0.0, [], [], None)
        self.assertIn("p1", snap0["pieces"])
        self.assertEqual(snap0["pieces"]["p1"]["holder"], "blue-1")
        world.apply(snap0)
        self.assertEqual(world.pieces["p1"].holder, "blue-1")

        # Banked/consumed piece leaves the field (inactive, not in placements.piece_support).
        ctx["drivers"][r.id].held = []
        ctx["inactive_idx"].add(0)
        data1 = _fake_3d_data((1.5, 0.0), 0.0, {10: (0.0, 0.0, -5.0)})
        snap1 = build_3d_snapshot(scenario, data1, ctx, stock_bodies, stock_bids, 0.1, [], [], None)
        self.assertIn("p1", snap1["pieces"])
        self.assertIsNone(snap1["pieces"]["p1"])
        world.apply(snap1)
        self.assertNotIn("p1", world.pieces)

    def test_control_omitting_none_retains_stale_holder(self):
        """Control: proves World.apply keeps the stale holder when a sparse snapshot omits a removed piece."""
        world = World(rows={"piece.block": _make_piece_row("piece.block")}, robots_in_match=1)
        bp = {"plan": [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], "band": [0.0, 0.5]}
        world.apply({
            "t": 0.0,
            "robots": {"blue-1": {"alliance": "BLUE", "slot": 1, "parts": {"ROBOT": bp, "BUMPERS": bp}, "touches": []}},
            "pieces": {"p1": {"kind": "piece.block", "at": [0.5, 0.5, 0.2], "holder": "blue-1", "borne_by": "blue-1", "touches": []}},
        })
        world.apply({"t": 0.1, "robots": {}, "pieces": {}})
        self.assertIn("p1", world.pieces)
        self.assertEqual(world.pieces["p1"].holder, "blue-1")

    def test_sparse_diff_omits_unchanged_and_forces_override(self):
        """Catches redundant full-piece broadcasts and dropped crossing/arrival overrides in build_3d_snapshot."""
        r = _make_robot("blue-1", "BLUE", 1, (0.0, 0.0))
        stock = [
            StockSeed("p1", "piece.block", (0.0, 0.0, 0.2), "zone.field none 1"),
            StockSeed("p2", "piece.block", (2.0, 0.0, 0.2), "zone.field none 1"),
        ]
        scenario = _make_scenario("diff-test", (r,), tuple(stock))
        ctx = _make_3d_ctx(r, stock)
        stock_bodies, stock_bids = {10: "p1", 11: "p2"}, [10, 11]
        data = _fake_3d_data((0.0, 0.0), 0.0, {10: (0.0, 0.0, 0.2), 11: (2.0, 0.0, 0.2)})

        snap0 = build_3d_snapshot(scenario, data, ctx, stock_bodies, stock_bids, 0.0, [], [], None)
        self.assertEqual(set(snap0["pieces"]), {"p1", "p2"})

        snap1 = build_3d_snapshot(scenario, data, ctx, stock_bodies, stock_bids, 0.1, [], [], None)
        self.assertEqual(snap1["pieces"], {})

        ctx["crossing_piece_overrides"]["p2"] = (2.0, 0.0, 0.2)
        snap2 = build_3d_snapshot(scenario, data, ctx, stock_bodies, stock_bids, 0.2, [], [], None)
        self.assertIn("p2", snap2["pieces"])


class TestStartWallContact(unittest.TestCase):
    def test_discovery_excludes_carpet_and_platform_and_supports_fallback_x(self):
        """Catches start-wall discovery pulling floor/support surfaces or failing without wall polygons."""
        season, field = _make_synthetic_wall_season_and_field(include_wall_shape=True)
        found = discover_start_wall_contacts(season, field)
        self.assertEqual([t.key for t in found["BLUE"]], ["thing.end-wall blue 1"])
        self.assertEqual([t.key for t in found["RED"]], ["thing.end-wall red 1"])
        self.assertTrue(found["BLUE"][0].polygons)

        season_fb, field_fb = _make_synthetic_wall_season_and_field(include_wall_shape=False)
        found_fb = discover_start_wall_contacts(season_fb, field_fb)
        self.assertEqual(found_fb["BLUE"][0].fallback_x, 8.0)
        self.assertEqual(found_fb["RED"][0].fallback_x, -8.0)

    def test_opening_snapshot_emits_contact_in_both_sims_with_controls(self):
        """Catches missing MATCH_START wall CONTACT touches on t=0.0, stale contacts on t>0, or false positives far away."""
        season, field = _make_synthetic_wall_season_and_field(include_wall_shape=True)
        targets = discover_start_wall_contacts(season, field)
        near_bot = _make_robot("blue-1", "BLUE", 1, (7.50, 1.50), yaw=pi)  # hx=0.43 -> corner at 7.93 (0.07m from wall x=8.0)
        far_bot = _make_robot("blue-2", "BLUE", 2, (7.00, 1.50), yaw=pi)   # corner at 7.43 (0.57m from wall x=8.0)
        scenario = _make_scenario("wall-test", (near_bot, far_bot), ())

        # MuJoCo snapshot path.
        ctx = _make_3d_ctx(near_bot, [], start_wall_targets=targets)
        data = _fake_3d_data(near_bot.start_xy, near_bot.start_yaw_rad, {})
        single = _make_scenario("wall-single", (near_bot,), ())
        snap0 = build_3d_snapshot(single, data, ctx, {}, [], 0.0, [], [], None)
        self.assertIn({"part": "ROBOT", "other": "thing.end-wall blue 1", "kind": "CONTACT"}, snap0["robots"]["blue-1"]["touches"])
        # Control: t > 0.0 must not emit the opening wall contact.
        snap1 = build_3d_snapshot(single, data, ctx, {}, [], 0.1, [], [], None)
        self.assertEqual(snap1["robots"]["blue-1"]["touches"], [])

        # Kinematic snapshot path (near vs far).
        st = {
            "pos": {near_bot.id: near_bot.start_xy, far_bot.id: far_bot.start_xy},
            "yaw": {near_bot.id: near_bot.start_yaw_rad, far_bot.id: far_bot.start_yaw_rad},
            "held": {near_bot.id: [], far_bot.id: []},
            "intake_ext": {near_bot.id: 0.0, far_bot.id: 0.0},
            "lift_ext": {near_bot.id: 0.0, far_bot.id: 0.0},
            "z_off": {near_bot.id: 0.0, far_bot.id: 0.0},
            "latched": {near_bot.id: None, far_bot.id: None},
            "latched_key": {near_bot.id: None, far_bot.id: None},
            "climb_stage_key": {near_bot.id: None, far_bot.id: None},
            "park_platforms": None,
            "floor_key": None,
            "start_wall_targets": targets,
            "all_stock": [],
            "stock_pos": [],
            "inactive_stock": set(),
            "cleared_pieces": set(),
            "placements": SimpleNamespace(piece_support={}),
            "last_snap_pieces": {},
            "last_snap_t": -1.0,
        }
        ksnap0 = _build_snapshot(scenario, st, 0.0, [], [], {}, True)
        self.assertIn({"part": "ROBOT", "other": "thing.end-wall blue 1", "kind": "CONTACT"}, ksnap0["robots"]["blue-1"]["touches"])
        self.assertEqual(ksnap0["robots"]["blue-2"]["touches"], [])  # control: beyond 0.20 m
        ksnap1 = _build_snapshot(scenario, st, 0.1, [], [], {}, False)
        self.assertEqual(ksnap1["robots"]["blue-1"]["touches"], [])  # control: t > 0.0

    def test_polygon_distance_and_fallback_x_control(self):
        """Control: checks polygon distance returns 0 on overlap and rejects out-of-range fallback wall poses."""
        a = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
        b = ((0.5, 0.5), (1.5, 0.5), (1.5, 1.5), (0.5, 1.5))
        c = ((1.3, 0.0), (2.3, 0.0), (2.3, 1.0), (1.3, 1.0))
        self.assertEqual(polygon_distance_2d(a, b), 0.0)
        self.assertAlmostEqual(polygon_distance_2d(a, c), 0.3, places=6)

        season_fb, field_fb = _make_synthetic_wall_season_and_field(include_wall_shape=False)
        targets_fb = discover_start_wall_contacts(season_fb, field_fb)
        self.assertTrue(robot_start_wall_touches(targets_fb, "BLUE", (7.45, 0.0), 0.0, 0.40, 0.40))
        self.assertEqual(robot_start_wall_touches(targets_fb, "BLUE", (7.20, 0.0), 0.0, 0.40, 0.40), [])


class TestControlledPieceScope(unittest.TestCase):
    def test_piece_control_limit_ignores_floor_pieces_and_catches_double_hold(self):
        """Catches possession-limit rules omitting robot contact and counting untouched floor pieces as fouls."""
        checked = 0
        for snap_path in sorted(SEASONS.glob("*/snapshot.json")):
            season = read_snapshot(snap_path)
            ach = season.rows.get("ach.controlled-game-piece")
            lim = season.rows.get("limit.g4")
            if ach is None or lim is None:
                continue
            checked += 1
            cond_things = {
                getattr(t, "id", None)
                for cond in ach.test.conditions
                if isinstance(cond, Touches) and cond.touching
                for t in cond.things
            }
            self.assertIn("thing.robot", cond_things, snap_path.parent.name)

            # End-to-end Referee check with 4 untouched pieces vs 2 held pieces on one robot.
            from game_model.field import Piece
            from game_model.geometry import season_geometry
            field = season_geometry(season)
            pk = sorted(p.id for p in season.of_type(Piece))[0]

            def _run(n_held: int) -> int:
                ref = Referee(season, field).begin("QUALIFICATION", ())
                robots = {}
                for al, sx in (("BLUE", -6.0), ("RED", 6.0)):
                    for slot in (1, 2, 3):
                        y = (slot - 2) * 1.2
                        bp = {"plan": [[sx - 0.4, y - 0.4], [sx + 0.4, y - 0.4], [sx + 0.4, y + 0.4], [sx - 0.4, y + 0.4]], "band": [0.0, 0.5]}
                        robots[f"{al.lower()}-{slot}"] = {"alliance": al, "slot": slot, "parts": {"ROBOT": bp, "BUMPERS": bp}, "touches": []}
                pieces = {}
                for i in range(4):
                    item = {"kind": pk, "at": [i * 0.6, 0.0, 0.2], "touches": []}
                    if i < n_held:
                        item["holder"] = "blue-1"
                        item["borne_by"] = "blue-1"
                    pieces[f"gp{i}"] = item
                r0 = ref.step({"t": 0.0, "robots": robots, "pieces": pieces})
                r1 = ref.step({"t": 1.0, "robots": {}, "pieces": {}})
                ref.end()
                return sum(1 for rd in (r0["readings"] + r1["readings"]) for v in rd.get("violations", ()) if v.get("rule") == "limit.g4")

            self.assertEqual(_run(0), 0, f"{snap_path.parent.name}: untouched floor pieces triggered limit.g4")
            self.assertEqual(_run(1), 0, f"{snap_path.parent.name}: single held piece triggered limit.g4")
            self.assertGreaterEqual(_run(2), 1, f"{snap_path.parent.name}: double-held pieces did not trigger limit.g4")
        self.assertGreaterEqual(checked, 1)


if __name__ == "__main__":
    unittest.main()
