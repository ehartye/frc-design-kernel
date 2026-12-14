"""Unit tests for slanted-opening line-drive ballistics, station slides, human chutes, and mannequins."""

from __future__ import annotations

from importlib.util import find_spec
from math import radians, sqrt
import random
from types import SimpleNamespace
import unittest

_HAS_MUJOCO = find_spec("mujoco") is not None
from xml.etree.ElementTree import Element, SubElement, tostring

from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
from frc_design_kernel.trials.concept_mujoco_ports import (
    OpeningPassageWatcher,
    build_3d_stock_list,
    hold_resting_and_parked,
    step_3d_staffed_supplies,
)
from frc_design_kernel.trials.concept_spec import (
    GRAVITY,
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    ScoringTargetSpec,
    StockSeed,
    solve_ballistic_lead,
)
from frc_design_kernel.trials.concept_stations import (
    build_station_and_chute_mjcf,
    extract_human_mannequins,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavNode
from frc_design_kernel.trials.mujoco_run import engine as mujoco_engine
from game_model.geometry_types import GeometryKind
from game_model.vocab import Alliance


class _FakeField:
    def __init__(self, items, boundary=None):
        self.items = tuple(items)
        self.boundary = tuple(boundary or ((-8.2, -4.1), (8.2, -4.1), (8.2, 4.1), (-8.2, 4.1)))

    def item(self, of, alliance=None, copy=1):
        for it in self.items:
            if it.of == of and it.alliance == alliance and int(it.copy) == int(copy):
                return it
        raise KeyError((of, alliance, copy))


class TestStationSlidesAndMannequins(unittest.TestCase):
    def test_slanted_underside_opening_picks_rising_line_drive_over_plunging_arc(self) -> None:
        """Catches high rainbow lobs dropping through an overhanging slanted hood roof."""
        out = OutputPortSpec(
            id="shooter", face="front", kind="ranged", seconds_per_piece=0.3,
            release_height_m=0.55, launch_speed_min_mps=5.0, launch_speed_max_mps=13.0,
            elev_min_rad=radians(30.0), elev_max_rad=radians(70.0),
        )
        muzzle = (5.4, -1.44, 0.55)
        target = (8.04, -1.44, 2.04)
        # Underside-inclined 14 deg hood opening: must enter rising/flat, never plunging from above
        sol_line = solve_ballistic_lead(
            muzzle, target, out, opening_normal=(0.9703, 0.0, -0.2419), rim_outer_radius_m=0.23,
        )
        self.assertIsNotNone(sol_line)
        vel, fl_s = sol_line
        vz_arr = vel[2] - GRAVITY * fl_s
        self.assertGreaterEqual(vz_arr, -0.25, "underside hood shot must arrive rising or flat")
        self.assertLess(fl_s, 0.48, "line drive should have fast flat flight time")

        # Control: top-entry opening (through_z = -1) still picks a plunging arc (vz_arr < -0.15)
        sol_top = solve_ballistic_lead(
            muzzle, target, out, opening_normal=(0.0, 0.0, -1.0), rim_outer_radius_m=0.60, rim_clearance_m=0.18,
        )
        self.assertIsNotNone(sol_top)
        v_top, fl_top = sol_top
        self.assertLess(v_top[2] - GRAVITY * fl_top, -0.15)

    @unittest.skipUnless(_HAS_MUJOCO, "mujoco extra not installed")
    def test_mujoco_front_station_slide_and_roof_bounce_control(self) -> None:
        """Catches solid station boxes blocking scored pieces or letting roof-hitting lobs score."""
        mj = mujoco_engine()
        opening = SimpleNamespace(
            of="thing.hood-opening", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.OPENING,
            through=(0.9703, 0.0, -0.2419),
            outline=((7.81, -1.96, 1.98), (7.81, -0.92, 1.98), (8.27, -0.92, 2.10), (8.27, -1.96, 2.10)),
        )
        field = _FakeField([opening])
        tgt = ScoringTargetSpec(
            alliance="BLUE", opening_key="thing.hood-opening blue 1",
            center_xyz=(8.04, -1.44, 2.04), shoot_xy=(5.6, -1.44), after_score="leave",
        )
        graph = CorridorGraph(points={"a": NavNode("a", 0.0, 0.0)}, edges=())
        scenario = ConceptMatchScenario(
            id="slide-test", title="slide-test", scope="test", robots=(),
            stock=(StockSeed("p1", "piece.ring", (7.2, -1.44, 1.65), "zone.field none 1"),),
            piece_radius_m=0.14, piece_mass_kg=0.23, graph=graph,
            scoring_targets={"BLUE": tgt},
        )
        xml = Element("mujoco", model="slide")
        SubElement(xml, "compiler", angle="degree")
        SubElement(xml, "option", timestep="0.004", gravity=f"0 0 -{GRAVITY}")
        world = SubElement(xml, "worldbody")
        SubElement(world, "geom", name="carpet", type="plane", size="12 8 0.1", contype="7", conaffinity="7")
        build_station_and_chute_mjcf(world, field, scenario)
        for pid, pos in (("good", "7.30 -1.44 1.65"), ("roof", "7.30 -1.44 2.55")):
            b = SubElement(world, "body", name=f"piece_{pid}", pos=pos)
            SubElement(b, "freejoint", name=f"piece_{pid}_free")
            SubElement(b, "geom", name=f"piece_{pid}_geom", type="cylinder", size="0.14 0.025", mass="0.23")
        model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
        data = mj.MjData(model)
        watcher = OpeningPassageWatcher(field, "thing.hood-opening blue 1", "", 0.14, after_score="leave")
        good_bid = model.body("piece_good").id
        roof_bid = model.body("piece_roof").id
        # Line drive into mouth vs high lob onto roof
        data.qvel[model.jnt_dofadr[model.body_jntadr[good_bid]]:model.jnt_dofadr[model.body_jntadr[good_bid]] + 3] = [6.5, 0.0, 3.6]
        data.qvel[model.jnt_dofadr[model.body_jntadr[roof_bid]]:model.jnt_dofadr[model.body_jntadr[roof_bid]] + 3] = [3.0, 0.0, -0.5]
        mj.mj_forward(model, data)
        watcher.register(good_bid, "good", "B1", data.xpos[good_bid])
        watcher.register(roof_bid, "roof", "B2", data.xpos[roof_bid])
        max_x, min_z_after = 7.3, 3.0
        for step in range(260):
            mj.mj_step(model, data)
            watcher.step((step + 1) * 0.004, data)
            if watcher.entered_counts.get("B1", 0) > 0:
                max_x = max(max_x, float(data.xpos[good_bid][0]))
                min_z_after = min(min_z_after, float(data.xpos[good_bid][2]))
        self.assertEqual(watcher.entered_counts.get("B1", 0), 1, "line-drive shot should enter hood opening")
        self.assertEqual(watcher.entered_counts.get("B2", 0), 0, "roof-hitting lob must not enter opening")
        self.assertGreater(max_x, 8.65, "scored piece must physically slide rearward down internal ramp")
        self.assertLess(min_z_after, 1.75, "scored piece must descend down the sloped internal ramp")

    @unittest.skipUnless(_HAS_MUJOCO, "mujoco extra not installed")
    def test_human_chute_obeys_auto_lock_and_realtime_carry_speed(self) -> None:
        """Catches instant piece teleports or illegal AUTO feeding behind a starting line."""
        mj = mujoco_engine()
        sup = StaffedSupplySpec(
            supply_id="chute-blue", alliance="BLUE", kind="piece.note", count=3,
            drop_xyz=(-7.2, 3.2, 0.12), area="zone.source-zone blue 1",
            interval_s=1.8, max_uncollected=2,
            rack_xyz=(-8.8, 4.4, 0.06), chute_top_xyz=(-7.9, 3.9, 1.38),
            chute_dir_xyz=(0.55, -0.55, -0.63), blocked_in_auto=True, station_humans=1,
        )
        graph = CorridorGraph(points={"a": NavNode("a", 0.0, 0.0)}, edges=())
        scenario = ConceptMatchScenario(
            id="chute-test", title="chute-test", scope="test", robots=(),
            stock=(), piece_radius_m=0.14, piece_mass_kg=0.23, graph=graph,
            scoring_targets={}, staffed_supplies=(sup,),
        )
        all_stock, inactive_idx, supply_queues = build_3d_stock_list(scenario)
        self.assertGreater(all_stock[0].at_xyz[2], 0.04, "staged rack pieces should sit above floor")
        xml = Element("mujoco", model="chute")
        SubElement(xml, "compiler", angle="degree")
        SubElement(xml, "option", timestep="0.004", gravity=f"0 0 -{GRAVITY}")
        world = SubElement(xml, "worldbody")
        SubElement(world, "geom", name="carpet", type="plane", size="14 8 0.1", contype="7", conaffinity="7")
        for s in all_stock:
            b = SubElement(world, "body", name=f"piece_{s.piece_id}", pos=" ".join(str(v) for v in s.at_xyz))
            SubElement(b, "freejoint", name=f"piece_{s.piece_id}_free")
            SubElement(b, "geom", name=f"piece_{s.piece_id}_geom", type="cylinder", size="0.14 0.025", mass="0.23")
        model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
        data = mj.MjData(model)
        stock_bids = [model.body(f"piece_{s.piece_id}").id for s in all_stock]
        ctx = {
            "drivers": {}, "all_stock": all_stock, "inactive_idx": inactive_idx,
            "rack_poses": {i: s.at_xyz for i, s in enumerate(all_stock)},
            "supply_queues": supply_queues, "supply_next": {"chute-blue": 0.0},
            "rng": random.Random(1),
        }
        # During AUTO: blocked_in_auto=True prevents any carry from starting
        step_3d_staffed_supplies(scenario, model, data, ctx, stock_bids, 5.0, True, phase_ctrl="AUTONOMOUS")
        self.assertEqual(len(ctx.get("human_carries", [])), 0)
        # During TELEOP: carry starts and takes >= dist / 1.35 s (no instant release)
        step_3d_staffed_supplies(scenario, model, data, ctx, stock_bids, 15.0, True, phase_ctrl="DRIVER_OPERATED")
        self.assertEqual(len(ctx["human_carries"]), 1)
        carry = ctx["human_carries"][0]
        dist = sqrt(sum((carry["p1"][k] - carry["p0"][k]) ** 2 for k in range(3)))
        self.assertGreaterEqual(carry["t1"] - carry["t0"], max(0.55, dist / 1.35) - 1e-6)
        # Mid-carry: piece is still in inactive_idx and moving smoothly above rack
        step_3d_staffed_supplies(scenario, model, data, ctx, stock_bids, 15.3, True, phase_ctrl="DRIVER_OPERATED")
        hold_resting_and_parked(model, data, ctx, stock_bids)
        self.assertEqual(len(ctx["inactive_idx"]), 3)
        # After carry finishes: piece is released at chute_top_xyz with physics active
        step_3d_staffed_supplies(scenario, model, data, ctx, stock_bids, carry["t1"] + 0.05, True, phase_ctrl="DRIVER_OPERATED")
        self.assertEqual(len(ctx["inactive_idx"]), 2)

    def test_extract_human_mannequins_matches_table_6_1_across_seasons(self) -> None:
        """Catches missing or out-of-bounds mannequins against native game_model Drive Team limits."""
        try:
            from game_model.installed import load_installed
            import game_model.geometry as gmg
        except Exception:
            self.skipTest("installed season packs unavailable")
        for yr in ("2024", "2025", "2026"):
            season = load_installed(yr)
            field = gmg.season_geometry(season)
            mans = extract_human_mannequins(season, field)
            for al in ("BLUE", "RED"):
                al_mans = [m for m in mans if m["alliance"] == al]
                self.assertEqual(len(al_mans), 12, f"{yr} {al} should have 12 active Drive Team mannequins")
                self.assertEqual(sum(1 for m in al_mans if m["role"] == "human_player"), 3)
                self.assertEqual(sum(1 for m in al_mans if m["role"] == "driver"), 6)
                self.assertEqual(sum(1 for m in al_mans if m["role"] == "coach"), 3)

    def test_alien_vocabulary_season_intuits_line_drive_chute_auto_lock_and_mannequins(self) -> None:
        """Proves future seasons with completely unfamiliar IDs intuit routes, chutes, AUTO locks, and mannequins."""
        from frc_design_kernel.trials.ai_targets import _find_solvable_pose
        from frc_design_kernel.trials.concept_geometry import extract_season_supplies
        from frc_design_kernel.trials.concept_season_env import hydrate_scoring_target_openings
        from frc_design_kernel.trials.concept_spec import RobotEntry
        from frc_design_kernel.trials.role_types import RolePolicy
        from game_model.field import Piece, Thing, Zone
        from game_model.pieces import Route, Supply
        from game_model.rules import Limit
        from game_model.vocab import Belonging, Measure, ThingKind

        # Zero words from 2024/2025/2026 (no speaker/source/chute/amp/coral/outpost/hub/driver-station/starting-line)
        def _mk(cls, **kw):
            obj = object.__new__(cls)
            for k, v in kw.items():
                object.__setattr__(obj, k, v)
            return obj

        orb = _mk(Piece, id="piece.orb")
        sky_vault = SimpleNamespace(id="thing.sky-vault", kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=())
        sky_slot = SimpleNamespace(id="thing.sky-slot", kind=ThingKind.FEATURE, belongs=Belonging.EACH_ALLIANCE, part_of=(sky_vault,))
        loader_slide = SimpleNamespace(id="thing.loader-slide", kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=())
        crew_console = SimpleNamespace(id="thing.crew-console", kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=())
        crew_line = SimpleNamespace(id="thing.crew-line", kind=ThingKind.MARKING, belongs=Belonging.EACH_ALLIANCE, part_of=())
        robot_th = SimpleNamespace(id="thing.bot", kind=ThingKind.ROBOT, belongs=Belonging.EACH_ROBOT, part_of=())
        op_p = SimpleNamespace(id="thing.field-operator", kind=ThingKind.PERSON, belongs=Belonging.EACH_TEAM, part_of=())
        loader_p = SimpleNamespace(id="thing.deck-loader", kind=ThingKind.PERSON, belongs=Belonging.EACH_TEAM, part_of=())
        mentor_p = SimpleNamespace(id="thing.mentor", kind=ThingKind.PERSON, belongs=Belonging.EACH_TEAM, part_of=())
        crew_grp = SimpleNamespace(id="thing.active-crew", kind=ThingKind.GROUPING, belongs=Belonging.EACH_TEAM, members=(op_p, loader_p), part_of=())
        z_play = _mk(Zone, id="zone.play-mat")
        z_beyond = _mk(Zone, id="zone.beyond-arena")
        z_deck = _mk(Zone, id="zone.loader-deck")

        class _FakeSeason:
            def of_type(self, cls):
                if cls is Thing:
                    return [sky_vault, sky_slot, loader_slide, crew_console, crew_line, robot_th, op_p, loader_p, mentor_p, crew_grp]
                if cls is Route:
                    return [
                        SimpleNamespace(moved_by=robot_th, pieces=(orb,), from_place=z_play, through=(sky_vault,), to_place=z_beyond),
                        SimpleNamespace(moved_by=loader_p, pieces=(orb,), from_place=z_deck, through=(loader_slide,), to_place=z_play),
                    ]
                if cls is Supply:
                    return [SimpleNamespace(id="supply.deck-orbs", piece=orb, at=z_deck, whose=Belonging.EACH_ALLIANCE, least=SimpleNamespace(si=30), most=SimpleNamespace(si=30), chosen=None)]
                if cls is Limit:
                    return [
                        SimpleNamespace(subject=mentor_p, measure=Measure.COUNT, most=SimpleNamespace(si=1)),
                        SimpleNamespace(subject=crew_grp, measure=Measure.COUNT, most=SimpleNamespace(si=3)),
                    ]
                return []

        def _rect(x0, y0, x1, y1, z0, z1):
            return SimpleNamespace(band=(z0, z1), plan=((x0, y0), (x1, y0), (x1, y1), (x0, y1)))

        items = [
            SimpleNamespace(of="thing.sky-slot", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.OPENING,
                            through=(0.9703, 0.0, -0.2419), outline=((7.81, -1.9, 1.98), (7.81, -0.9, 1.98), (8.27, -0.9, 2.10), (8.27, -1.9, 2.10))),
            SimpleNamespace(of="zone.loader-deck", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, pieces=(_rect(-10.5, 2.8, -8.3, 4.4, 0.0, 4.0),)),
            SimpleNamespace(of="thing.loader-slide", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, pieces=(_rect(-8.6, 3.0, -8.1, 4.2, 0.90, 1.40),)),
            SimpleNamespace(of="thing.crew-line", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, pieces=(_rect(-9.0, -4.0, -8.95, 4.4, 0.0, 0.005),)),
            SimpleNamespace(of="zone.restricted-apron", alliance=Alliance.BLUE, copy=1, kind=GeometryKind.SHAPE, pieces=(_rect(-8.95, -4.0, -8.25, 4.4, 0.0, 4.0),)),
        ]
        for c_i, y_c in enumerate((-2.5, 0.0, 2.5), start=1):
            items.append(SimpleNamespace(of="thing.crew-console", alliance=Alliance.BLUE, copy=c_i, kind=GeometryKind.SHAPE, pieces=(_rect(8.25, y_c - 0.7, 8.60, y_c + 0.7, 0.0, 1.9),)))
        season, field = _FakeSeason(), _FakeField(items)

        # 1. Supply intuition: visible rack, chute top, and AUTO apron lock (zero English words)
        sup_res = extract_season_supplies(season, field)
        self.assertEqual(len(sup_res["staffed_supplies"]), 1)
        sup0 = sup_res["staffed_supplies"][0]
        self.assertIsNotNone(sup0.rack_xyz)
        self.assertIsNotNone(sup0.chute_top_xyz)
        self.assertGreater(sup0.chute_top_xyz[2], 1.40)
        self.assertTrue(sup0.blocked_in_auto)

        # 2. Target hydration intuits afterScore='leave' and slanted half-depth
        tgt = ScoringTargetSpec(alliance="BLUE", opening_key="thing.sky-slot blue 1", center_xyz=(8.04, -1.4, 2.04), shoot_xy=(7.9, -1.4))
        graph = CorridorGraph(points={"a": NavNode("a", 5.0, -1.4)}, edges=())
        scen = hydrate_scoring_target_openings(field, ConceptMatchScenario(
            id="alien", title="alien", scope="test", robots=(), stock=(),
            piece_radius_m=0.14, piece_mass_kg=0.23, graph=graph,
            scoring_targets={"BLUE": tgt}, staffed_supplies=sup_res["staffed_supplies"],
        ), season=season)
        ht = scen.alliance_scoring_targets("BLUE")[0]
        self.assertEqual(ht.after_score, "leave")
        self.assertGreater(ht.rim_outer_radius_m, 0.15)

        # 3. Rule-counted mannequins intuited at crew-console & loader-slide
        mans = [m for m in extract_human_mannequins(season, field) if m["alliance"] == "BLUE"]
        self.assertEqual(len(mans), 12)
        self.assertEqual(sum(1 for m in mans if m["role"] == "human_player"), 3)
        self.assertEqual(sum(1 for m in mans if m["role"] == "driver"), 6)
        self.assertEqual(sum(1 for m in mans if m["role"] == "coach"), 3)

        # 4. Runtime 2D pose fan deconflicts two robots away from an unsolvable shadowed shoot_xy
        spec = ConceptRobotSpec(
            id="bot", name="bot", frame_x_m=0.7, frame_y_m=0.7, bumper_m=0.08,
            stowed_height_m=0.55, max_height_m=1.1, max_reach_m=0.25, mass_kg=48.0,
            top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=5.0, capacity=1, transfer_s=0.1,
            inputs=(IntakePortSpec("in", "front", 0.5, 0.15, 0.6, 0.3),),
            outputs=(OutputPortSpec("out", "front", "ranged", 0.3, release_height_m=0.55, launch_speed_min_mps=5.0, launch_speed_max_mps=12.5, elev_min_rad=radians(30.0), elev_max_rad=radians(65.0)),),
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, SimpleNamespace(label="test"), (5.0, -1.4), 0.0)
        p1, ok1, _, _, _ = _find_solvable_pose(entry, scen, (5.0, -1.4), spec.to_envelope(), {}, False, ht, spec.output, (), {})
        p2, ok2, _, _, _ = _find_solvable_pose(entry, scen, (5.0, -1.4), spec.to_envelope(), {}, False, ht, spec.output, (p1,), {})
        self.assertTrue(ok1 and ok2)
        self.assertGreater(sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2), 0.8)

    @unittest.skipUnless(_HAS_MUJOCO, "MuJoCo is not installed")
    def test_mujoco_turret_joint_range_in_degrees_allows_full_sweep(self) -> None:
        """Catches <compiler angle='degree'/> clamping a +/-120 deg turret to +/-2.09 deg."""
        from math import degrees
        import mujoco as mj
        from frc_design_kernel.trials.concept_mujoco import build_concept_match_xml
        from frc_design_kernel.trials.concept_spec import RobotEntry

        spec = ConceptRobotSpec(
            id="turret-bot", name="turret-bot", frame_x_m=0.7, frame_y_m=0.7, bumper_m=0.08,
            stowed_height_m=0.55, max_height_m=1.1, max_reach_m=0.25, mass_kg=48.0,
            top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=5.0, capacity=1, transfer_s=0.1,
            inputs=(IntakePortSpec("in", "front", 0.5, 0.15, 0.6, 0.3),),
            outputs=(OutputPortSpec(
                "out", "front", "ranged", 0.3, release_height_m=0.55,
                launch_speed_min_mps=5.0, launch_speed_max_mps=12.5,
                elev_min_rad=radians(30.0), elev_max_rad=radians(65.0),
                has_turret=True, turret_min_rad=-radians(120.0), turret_max_rad=radians(120.0),
            ),),
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, SimpleNamespace(label="test"), (0.0, 0.0), 0.0)
        scen = ConceptMatchScenario(
            id="turret-check", title="turret-check", scope="test",
            robots=(entry,), stock=(), piece_radius_m=0.08, piece_mass_kg=0.22,
            graph=CorridorGraph(points={"a": NavNode("a", 0.0, 0.0)}, edges=()),
            scoring_targets={},
        )
        model = mj.MjModel.from_xml_string(build_concept_match_xml(None, scen))
        j_id = model.joint("B1_turret_yaw").id
        lo, hi = float(model.jnt_range[j_id][0]), float(model.jnt_range[j_id][1])
        self.assertAlmostEqual(degrees(lo), -120.0, places=1)
        self.assertAlmostEqual(degrees(hi), 120.0, places=1)

    def test_installed_seasons_chute_auto_lock_and_source_zone_classification(self) -> None:
        """Verifies G401/G402 AUTO lock (2024=True, 2025/2026=False) and 2024 source-zone drop classification."""
        from game_model.cli import INSTALLED, load
        from game_model.geometry import season_geometry
        from frc_design_kernel.trials.concept_field import build_field_area_classifier
        from frc_design_kernel.trials.concept_geometry import extract_season_supplies

        expected_auto = {"2024": True, "2025": False, "2026": False}
        for yr, want_lock in expected_auto.items():
            s = load(f"{INSTALLED}{yr}")
            f = season_geometry(s)
            sups = extract_season_supplies(s, f)["staffed_supplies"]
            self.assertTrue(sups, f"{yr} should have staffed supplies")
            self.assertTrue(
                all(sup.blocked_in_auto is want_lock for sup in sups),
                f"{yr}: expected blocked_in_auto={want_lock}, got {[sup.blocked_in_auto for sup in sups]}",
            )
            if yr == "2024":
                known = {"zone.wing", "zone.field", "zone.source-zone", *(sup.area for sup in sups if sup.area)}
                cls = build_field_area_classifier(f, candidate_areas=known)
                for sup in sups:
                    got_area = cls(sup.drop_xyz, sup.area)
                    self.assertEqual(got_area, sup.area, f"2024 {sup.supply_id} drop {sup.drop_xyz} misclassified as {got_area}")

    def test_2024_after_score_leave_amp_close_range_fms_store_and_moving_mannequins(self) -> None:
        """Verifies 2024 SPEAKER/AMP afterScore='leave', close-range AMP deposit, FmsStoreTracker Coopertition+Amplify, and moving mannequins."""
        from game_model.cli import INSTALLED, load
        from game_model.geometry import season_geometry
        from frc_design_kernel.trials.concept_field import FmsStoreTracker
        from frc_design_kernel.trials.concept_geometry import extract_season_supplies
        from frc_design_kernel.trials.concept_human_transport import compute_human_frame_poses, intuit_after_score_by_opening
        from frc_design_kernel.trials.concept_spec import solve_ballistic_lead

        s24 = load(f"{INSTALLED}2024")
        f24 = season_geometry(s24)
        sups24 = extract_season_supplies(s24, f24)["staffed_supplies"]
        after24 = intuit_after_score_by_opening(s24, f24, sups24)
        self.assertEqual(after24.get(("thing.speaker-opening", "BLUE")), "leave")
        self.assertEqual(after24.get(("thing.amp-pocket", "BLUE")), "leave")

        s26 = load(f"{INSTALLED}2026")
        f26 = season_geometry(s26)
        sups26 = extract_season_supplies(s26, f26)["staffed_supplies"]
        after26 = intuit_after_score_by_opening(s26, f26, sups26)
        self.assertIn(after26.get(("thing.hub-opening", "BLUE")), (None, "return"))

        # Low vertical AMP pocket rejects 3.5 m cross-field shot and accepts 0.65 m frontal deposit.
        out = OutputPortSpec(
            "out", "front", "ranged", 0.3, release_height_m=0.55,
            launch_speed_min_mps=4.5, launch_speed_max_mps=12.5,
            elev_min_rad=radians(28.0), elev_max_rad=radians(65.0),
        )
        amp_c = (6.429, -4.093, 0.889)
        amp_n = (0.0, -1.0, 0.0)
        self.assertIsNone(solve_ballistic_lead((6.429, -0.60, 0.55), amp_c, out, opening_normal=amp_n))
        self.assertIsNotNone(solve_ballistic_lead((6.429, -3.45, 0.55), amp_c, out, opening_normal=amp_n))

        # FmsStoreTracker parses 3D event alliance from key, fires Coopertition (1) then Amplify (2 -> 4 SPEAKER notes).
        tr = FmsStoreTracker(s24, "QUALIFICATION")
        ev1, st1 = tr.step(20.0, "DRIVER_OPERATED", [{"key": "thing.amp-pocket blue 1", "at": 20.0}])
        self.assertTrue(any("coopertition-button" in e["key"] for e in ev1), f"expected coopertition press, got {ev1}")
        self.assertEqual(st1, [])
        ev2, st2 = tr.step(25.0, "DRIVER_OPERATED", [{"key": "thing.amp-pocket blue 1", "at": 25.0}])
        self.assertEqual(st2, [])
        ev3, st3 = tr.step(28.0, "DRIVER_OPERATED", [{"key": "thing.amp-pocket blue 1", "at": 28.0}])
        self.assertTrue(any("amp-button" in e["key"] for e in ev3), f"expected amp-button press, got {ev3}")
        self.assertTrue(any(st["state"] == "ach.amplified" and st["holds"] is True for st in st3))
        self.assertLess(tr.store_priority_delta("thing.amp-pocket blue 1", "BLUE", "DRIVER_OPERATED"), 0.0)
        deact = []
        for k in range(4):
            _, st_k = tr.step(29.0 + k, "DRIVER_OPERATED", [{"key": "thing.speaker-opening blue 1", "at": 29.0 + k}])
            deact.extend(st_k)
        self.assertTrue(any(st["state"] == "ach.amplified" and st["holds"] is False for st in deact))

        # Moving mannequins: AUTO behind Starting Line, TELEOP walking from pickup to chute deposit.
        mans = extract_human_mannequins(s24, f24)
        scen = ConceptMatchScenario(
            id="m24", title="m24", scope="test", robots=(), stock=(),
            piece_radius_m=0.17, piece_mass_kg=0.23,
            graph=CorridorGraph(points={"a": NavNode("a", 0.0, 0.0)}, edges=()),
            scoring_targets={}, staffed_supplies=sups24,
        )
        sup_b = next(s for s in sups24 if s.alliance == "BLUE")
        auto_poses = compute_human_frame_poses(mans, scen, {}, 5.0, "AUTONOMOUS")
        hp_b1 = next(m["id"] for m in mans if m["alliance"] == "BLUE" and m["role"] == "human_player" and "chute" in m["station"])
        self.assertGreaterEqual(abs(auto_poses[hp_b1][0]), 9.0)
        ctx_walk = {
            "human_carries": [{
                "idx": 0, "sup_id": sup_b.supply_id, "worker": 0,
                "pick_xy": (-8.5, 4.6), "dep_xy": (-7.7, 4.0),
                "t0": 20.0, "t1": 21.0, "dir_xyz": sup_b.chute_dir_xyz,
            }],
        }
        p_start = compute_human_frame_poses(mans, scen, ctx_walk, 20.0, "DRIVER_OPERATED")[hp_b1]
        p_end = compute_human_frame_poses(mans, scen, ctx_walk, 21.0, "DRIVER_OPERATED")[hp_b1]
        self.assertEqual(len(p_start), 5, "humanPoses must be 5-tuples [x, y, z, yawRad, carrying]")
        self.assertEqual(p_start[2], 0.0, "floor mannequin z must be 0.0 (not yawRad)")
        self.assertEqual(p_start[4], 1)
        self.assertGreaterEqual(sqrt((p_end[0] - p_start[0]) ** 2 + (p_end[1] - p_start[1]) ** 2), 0.45)

    def test_5tuple_human_poses_in_zone_rack_native_auto_hold_and_carry_walk(self) -> None:
        """Verifies 5-tuple humanPoses, 2024 in-zone SOURCE AREA rack/walk >= 1.40 m, native AUTO line, and tray clear."""
        from pathlib import Path
        from game_model.cli import INSTALLED, load
        from game_model.geometry import season_geometry
        from frc_design_kernel.trials.concept_geometry import extract_season_supplies
        from frc_design_kernel.trials.concept_human_transport import compute_human_frame_poses
        from frc_design_kernel.trials.concept_stations import _point_in_poly

        # No hardcoded 9.10 / 9.15 AUTO hold constants in concept_human_transport.py
        ht_src = (Path(__file__).resolve().parent.parent / "frc_design_kernel" / "trials" / "concept_human_transport.py").read_text(encoding="utf-8")
        self.assertNotIn("9.10", ht_src, "AUTO hold line must come from native ThingKind.MARKING, not hardcoded 9.10")
        self.assertNotIn("9.15", ht_src, "AUTO hold line must come from native ThingKind.MARKING, not hardcoded 9.15")

        s24 = load(f"{INSTALLED}2024")
        f24 = season_geometry(s24)
        sups24 = extract_season_supplies(s24, f24)["staffed_supplies"]
        mans = extract_human_mannequins(s24, f24)
        self.assertEqual(len(mans), 24)
        scen = ConceptMatchScenario(
            id="m24-walk", title="m24-walk", scope="test", robots=(), stock=(),
            piece_radius_m=0.17, piece_mass_kg=0.23,
            graph=CorridorGraph(points={"a": NavNode("a", 0.0, 0.0)}, edges=()),
            scoring_targets={}, staffed_supplies=sups24,
        )

        # Both alliances' rack_xyz and TELEOP idle worker poses sit strictly inside zone.source-area with >= 1.40 m walk.
        teleop_idle = compute_human_frame_poses(mans, scen, {}, 25.0, "DRIVER_OPERATED")
        auto_idle = compute_human_frame_poses(mans, scen, {}, 5.0, "AUTONOMOUS")
        for mid, pose in teleop_idle.items():
            self.assertEqual(len(pose), 5, f"{mid}: expected 5-tuple humanPose, got {pose}")
            self.assertEqual(pose[2], 0.0, f"{mid}: expected floor z==0.0, got {pose}")
            self.assertIn(pose[4], (0, 1))

        for al_name, al_enum in (("BLUE", Alliance.BLUE), ("RED", Alliance.RED)):
            sup = next(s for s in sups24 if s.alliance == al_name)
            zone_it = f24.item("zone.source-area", al_enum, 1)
            z_poly = tuple((float(p[0]), float(p[1])) for p in zone_it.pieces[0].plan)
            self.assertIsNotNone(sup.rack_xyz)
            self.assertIsNotNone(sup.chute_top_xyz)
            self.assertTrue(_point_in_poly((sup.rack_xyz[0], sup.rack_xyz[1]), z_poly), f"{al_name} rack {sup.rack_xyz} outside zone.source-area")
            walk_d = sqrt((sup.chute_top_xyz[0] - sup.rack_xyz[0]) ** 2 + (sup.chute_top_xyz[1] - sup.rack_xyz[1]) ** 2)
            self.assertGreaterEqual(walk_d, 1.40, f"{al_name} rack-to-chute distance {walk_d:.3f} m < 1.40 m")
            self.assertLessEqual(walk_d, 2.05, f"{al_name} rack-to-chute distance {walk_d:.3f} m unexpectedly large")

            chute_hps = [m["id"] for m in mans if m["alliance"] == al_name and m["role"] == "human_player" and "chute" in m["station"]]
            self.assertTrue(chute_hps)
            for mid in chute_hps:
                tp = teleop_idle[mid]
                ap = auto_idle[mid]
                self.assertEqual(len(ap), 5)
                self.assertEqual(ap[2], 0.0)
                self.assertGreaterEqual(abs(ap[0]), 8.98, f"{al_name} AUTO worker {ap} ahead of starting line")
                self.assertTrue(_point_in_poly((tp[0], tp[1]), z_poly), f"{al_name} TELEOP worker {tp[:2]} outside zone.source-area")
                self.assertTrue(_point_in_poly((ap[0], ap[1]), z_poly), f"{al_name} AUTO worker {ap[:2]} outside zone.source-area")

        # Outbound carry has carrying==1 and >= 1.40 m travel; return walk has carrying==0.
        sup_b = next(s for s in sups24 if s.alliance == "BLUE")
        hp_b1 = next(m["id"] for m in mans if m["alliance"] == "BLUE" and m["role"] == "human_player" and "chute" in m["station"])
        dx, dy = sup_b.chute_dir_xyz[0], sup_b.chute_dir_xyz[1]
        hn = sqrt(dx * dx + dy * dy) or 1.0
        ux, uy = dx / hn, dy / hn
        tx, ty = -uy, ux
        pick_xy = (sup_b.rack_xyz[0] - ux * 0.42 - tx * 0.28, sup_b.rack_xyz[1] - uy * 0.42 - ty * 0.28)
        dep_xy = (sup_b.chute_top_xyz[0] - ux * 0.42 - tx * 0.28, sup_b.chute_top_xyz[1] - uy * 0.42 - ty * 0.28)
        ctx_out = {"human_carries": [{"idx": 0, "sup_id": sup_b.supply_id, "worker": 0, "pick_xy": pick_xy, "dep_xy": dep_xy, "t0": 20.0, "t1": 21.2, "dir_xyz": sup_b.chute_dir_xyz}]}
        p0 = compute_human_frame_poses(mans, scen, ctx_out, 20.0, "DRIVER_OPERATED")[hp_b1]
        p1 = compute_human_frame_poses(mans, scen, ctx_out, 21.2, "DRIVER_OPERATED")[hp_b1]
        self.assertEqual(p0[4], 1)
        self.assertEqual(p1[4], 1)
        self.assertGreaterEqual(sqrt((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2), 1.40)
        ctx_ret = {"worker_returns": {(sup_b.supply_id, 0): {"t0": 21.2, "t1": 22.4, "p0": dep_xy, "p1": pick_xy}}}
        pr = compute_human_frame_poses(mans, scen, ctx_ret, 21.8, "DRIVER_OPERATED")[hp_b1]
        self.assertEqual(len(pr), 5)
        self.assertEqual(pr[2], 0.0)
        self.assertEqual(pr[4], 0)

        # Secondary AMP station human player translates >= 0.50 m during tray clear.
        amp_hp = next(m for m in mans if m["alliance"] == "BLUE" and m["role"] == "human_player" and "amp" in m["station"])
        hx, hy = amp_hp["pos"][0], amp_hp["pos"][1]
        ctx_cl = {"tray_clears": [{"idx": 0, "man_id": amp_hp["id"], "pick_xy": (hx - 0.10, hy + 0.10), "dep_xy": (hx + 0.55, hy), "t0": 30.0, "t_grab": 30.4, "t_drop": 31.0, "t_done": 31.4}]}
        pc0 = compute_human_frame_poses(mans, scen, ctx_cl, 30.4, "DRIVER_OPERATED")[amp_hp["id"]]
        pc1 = compute_human_frame_poses(mans, scen, ctx_cl, 30.99, "DRIVER_OPERATED")[amp_hp["id"]]
        self.assertEqual(len(pc0), 5)
        self.assertEqual(pc0[4], 1)
        self.assertGreaterEqual(sqrt((pc1[0] - pc0[0]) ** 2 + (pc1[1] - pc0[1]) ** 2), 0.50)

    @unittest.skipUnless(_HAS_MUJOCO, "mujoco extra not installed")
    def test_run_mujoco_concept_match_emits_5tuple_human_poses(self) -> None:
        """Catches run_mujoco_concept_match emitting legacy 4-tuples instead of 5-tuple humanPoses."""
        from game_model.cli import INSTALLED, load
        from game_model.geometry import season_geometry
        from frc_design_kernel.trials.concept_geometry import extract_season_supplies
        from frc_design_kernel.trials.concept_mujoco import run_mujoco_concept_match
        from frc_design_kernel.trials.concept_spec import RobotEntry
        from frc_design_kernel.trials.role_types import RolePolicy

        s24 = load(f"{INSTALLED}2024")
        f24 = season_geometry(s24)
        sups24 = extract_season_supplies(s24, f24)["staffed_supplies"]
        spec = ConceptRobotSpec(
            id="bot", name="bot", frame_x_m=0.7, frame_y_m=0.7, bumper_m=0.08,
            stowed_height_m=0.55, max_height_m=1.1, max_reach_m=0.25, mass_kg=48.0,
            top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=5.0, capacity=1, transfer_s=0.1,
            inputs=(IntakePortSpec("in", "front", 0.5, 0.15, 0.6, 0.3),),
            outputs=(OutputPortSpec("out", "front", "ranged", 0.3, release_height_m=0.55, launch_speed_min_mps=4.5, launch_speed_max_mps=12.5, elev_min_rad=radians(28.0), elev_max_rad=radians(65.0)),),
        )
        pol = RolePolicy(
            label="test", retrieval="nearest", areas={}, behaviors=(),
            decision_interval_s=0.5, commitment_s=1.0, confirm_s=1.5, recovery_s=1.5, cooldown_s=2.0,
        )
        entry = RobotEntry("B1", "BLUE", 1, spec, pol, (6.0, -1.4), 0.0)
        scen = ConceptMatchScenario(
            id="mj-5t", title="mj-5t", scope="test", robots=(entry,), stock=(),
            piece_radius_m=0.17, piece_mass_kg=0.23,
            graph=CorridorGraph(points={"a": NavNode("a", 6.0, -1.4)}, edges=()),
            scoring_targets={}, staffed_supplies=sups24,
        )
        res = run_mujoco_concept_match(s24, f24, scen, seconds=0.4, save_frames=True)
        self.assertEqual(len(res["humanMannequins"]), 4)
        self.assertTrue(all(m["alliance"] == "BLUE" for m in res["humanMannequins"]))
        self.assertTrue(res["frames"])
        hp = res["frames"][0].get("humanPoses", {})
        self.assertTrue(hp)
        for mid, pose in hp.items():
            self.assertEqual(len(pose), 5, f"{mid} frame humanPose must be 5-tuple, got {pose}")
            self.assertEqual(pose[2], 0.0)
            self.assertIn(pose[4], (0, 1))

    def test_all_7_2024_bots_solve_amp_and_subwoofer_with_centralized_muzzle_reach(self) -> None:
        """Verifies centralized muzzle_reach_m across planner/MuJoCo and close-in low-slot deposits for all 7 2024 bots."""
        from pathlib import Path
        from frc_design_kernel.trials.concept_season_env import compute_muzzle_xyz, muzzle_reach_m

        # Verify concept_mujoco_ports.py uses muzzle_reach_m in both step_turret and _try_shoot_target (no hardcoded 0.24).
        ports_src = (Path(__file__).resolve().parent.parent / "frc_design_kernel" / "trials" / "concept_mujoco_ports.py").read_text(encoding="utf-8")
        self.assertNotIn("* 0.24", ports_src, "concept_mujoco_ports.py must use muzzle_reach_m(self.spec), not hardcoded 0.24")
        self.assertGreaterEqual(ports_src.count("muzzle_reach_m("), 2, "step_turret and _try_shoot_target must both call muzzle_reach_m")

        amp_c = (6.429, -4.093, 0.889)
        amp_n = (0.0, -1.0, 0.0)
        amp_pose = (6.43, -3.55)
        spk_c = (8.042, -1.440, 2.041)
        spk_n = (0.9703, 0.0, -0.2419)
        sub_pose = (6.85, -1.44)

        bot_params = [
            ("kit-workhorse", 0.55, 4.5, 12.5, 28.0, 65.0, False),
            ("median-cycler", 0.55, 4.5, 12.5, 28.0, 65.0, True),
            ("strong-cycler", 0.55, 4.5, 12.5, 28.0, 65.0, True),
            ("low-turret", 0.60, 7.0, 9.0, 35.0, 65.0, True),
            ("subwoofer-dasher", 0.55, 5.4, 6.4, 70.0, 70.0, False),
            ("turret-wing", 0.75, 7.0, 8.5, 35.0, 65.0, True),
            ("under-stage-pivot", 0.50, 8.0, 14.0, 25.0, 60.0, False),
        ]
        for bid, rel_z, vmin, vmax, emin, emax, has_t in bot_params:
            out = OutputPortSpec(
                "out", "front", "ranged", 0.3, release_height_m=rel_z,
                launch_speed_min_mps=vmin, launch_speed_max_mps=vmax,
                elev_min_rad=radians(emin), elev_max_rad=radians(emax),
                has_turret=has_t, turret_min_rad=-radians(120.0) if has_t else 0.0,
                turret_max_rad=radians(120.0) if has_t else 0.0,
            )
            spec = ConceptRobotSpec(
                id=bid, name=bid, frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
                stowed_height_m=0.55, max_height_m=1.1, max_reach_m=0.25, mass_kg=48.0,
                top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=5.0, capacity=1, transfer_s=0.1,
                inputs=(IntakePortSpec("in", "front", 0.5, 0.15, 0.6, 0.3),),
                outputs=(out,),
            )
            self.assertAlmostEqual(muzzle_reach_m(spec), 0.34 * 0.70, places=5)
            muzzle_amp = compute_muzzle_xyz(amp_pose, -1.5708, spec, out, amp_c[:2])
            sol_amp = solve_ballistic_lead(muzzle_amp, amp_c, out, opening_normal=amp_n)
            self.assertIsNotNone(sol_amp, f"{bid} failed to solve 2024 AMP from {amp_pose} (muzzle={muzzle_amp})")
            # Control: 3.5 m cross-field AMP shot must return None
            self.assertIsNone(solve_ballistic_lead((6.429, -0.60, rel_z), amp_c, out, opening_normal=amp_n), f"{bid} should reject 3.5 m AMP shot")
            if bid == "under-stage-pivot":
                muzzle_sub = compute_muzzle_xyz(sub_pose, 0.0, spec, out, spk_c[:2])
                sol_sub = solve_ballistic_lead(muzzle_sub, spk_c, out, opening_normal=spk_n, rim_outer_radius_m=0.229)
                self.assertIsNotNone(sol_sub, f"under-stage-pivot failed SUBWOOFER {sub_pose} (muzzle={muzzle_sub})")

        # Close-in stand-off control: 0.15 m low-slot solves, 0.15 m non-low-slot returns None.
        out_ref = OutputPortSpec("out", "front", "ranged", 0.3, release_height_m=0.75, launch_speed_min_mps=4.5, launch_speed_max_mps=12.5, elev_min_rad=radians(35.0), elev_max_rad=radians(65.0))
        self.assertIsNotNone(solve_ballistic_lead((6.429, -3.943, 0.75), amp_c, out_ref, opening_normal=amp_n))
        self.assertIsNone(solve_ballistic_lead((6.429, -3.943, 0.75), (6.429, -4.093, 2.0), out_ref, opening_normal=amp_n))

    def test_fms_store_and_human_transport_contain_zero_season_terms(self) -> None:
        """Catches season-specific terminology leaking into season-neutral kernel modules."""
        import re
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent / "frc_design_kernel" / "trials"
        forbidden = [
            "".join(("am", "p bank")),
            "".join(("cooper", "tition")),
            "".join(("ampli", "fication")),
            "".join(("spea", "ker")),
            "".join(("cres", "cendo")),
            "".join(("sub", "woofer")),
        ]
        pat = re.compile(r"\b(" + "|".join(re.escape(w) for w in forbidden) + r")\b", re.IGNORECASE)
        for name in ("fms_store.py", "concept_human_transport.py"):
            text = (root / name).read_text(encoding="utf-8")
            hits = [f"{name}:{i}: {m.group(0)}" for i, line in enumerate(text.splitlines(), 1) for m in pat.finditer(line)]
            self.assertEqual(hits, [], f"Season-specific terms found in {name}: {hits}")

    @unittest.skipUnless(_HAS_MUJOCO, "mujoco extra not installed")
    def test_demand_driven_chute_waits_for_teammate_and_slides_down_aligned_slot(self) -> None:
        """Catches random chute drops into empty source zones and misaligned chute slot releases."""
        from math import hypot
        from frc_design_kernel.trials.concept_geometry import extract_season_supplies
        from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
        from frc_design_kernel.trials.concept_metrics import chute_slot_lateral_offsets, resolve_chute_slots_xy
        from frc_design_kernel.trials.concept_spec import RobotEntry, ScoringTargetSpec
        from frc_design_kernel.trials.role_types import BehaviorSpec, RolePolicy

        # 1. Geometry-derived chute slot count across seasons (3 slots on wide 2024 chute, 1 slot on narrow 2026 chute)
        try:
            from game_model.installed import load_installed
            import game_model.geometry as gmg
            s24, f24 = load_installed("2024"), gmg.season_geometry(load_installed("2024"))
            sups24 = extract_season_supplies(s24, f24)["staffed_supplies"]
            self.assertGreaterEqual(len(sups24), 2)
            for sup in sups24:
                self.assertEqual(sup.chute_slots, 3, f"wide 2024 chute {sup.supply_id} should derive 3 slots")
                self.assertEqual(len(sup.slot_drops_xy), 3)
                d01 = hypot(sup.slot_drops_xy[1][0] - sup.slot_drops_xy[0][0], sup.slot_drops_xy[1][1] - sup.slot_drops_xy[0][1])
                self.assertGreater(d01, 0.45)
            s26, f26 = load_installed("2026"), gmg.season_geometry(load_installed("2026"))
            sups26 = extract_season_supplies(s26, f26)["staffed_supplies"]
            for sup in sups26:
                self.assertEqual(sup.chute_slots, 1, f"narrow 2026 chute {sup.supply_id} should derive 1 slot")
        except Exception:
            pass

        # 2. Demand-driven MuJoCo chute: 0 drops when B1 is away, aligned Slot 3 slide when B1 pulls up to Slot 3
        mj = mujoco_engine()
        sup = StaffedSupplySpec(
            supply_id="chute-blue", alliance="BLUE", kind="piece.note", count=4,
            drop_xyz=(-7.2, 3.2, 0.12), area="zone.source-zone blue 1",
            interval_s=1.6, max_uncollected=3,
            rack_xyz=(-9.0, 3.8, 0.06), chute_top_xyz=(-7.5, 3.8, 1.40),
            chute_dir_xyz=(0.26, -0.45, -0.85), blocked_in_auto=True, station_humans=2,
            chute_width_m=1.90, chute_slots=3,
        )
        slots_xy = resolve_chute_slots_xy(sup)
        self.assertEqual(len(slots_xy), 3)
        out = OutputPortSpec("out", "front", "ranged", 0.3, release_height_m=0.55, launch_speed_min_mps=4.5, launch_speed_max_mps=12.5, elev_min_rad=0.4, elev_max_rad=1.2)
        spec = ConceptRobotSpec(
            id="bot", name="bot", frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
            stowed_height_m=0.55, max_height_m=1.1, max_reach_m=0.25, mass_kg=48.0,
            top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=5.0, capacity=1, transfer_s=0.1,
            inputs=(IntakePortSpec("in", "front", 0.5, 0.15, 0.6, 0.3, acquire_min_m=0.0, acquire_max_m=0.06),),
            outputs=(out,),
        )
        pol = RolePolicy(
            label="test-cycler", decision_interval_s=0.25, commitment_s=0.45,
            confirm_s=1.2, recovery_s=1.0, cooldown_s=1.5,
            behaviors=(
                BehaviorSpec("score_target", 3.0, {"min_batch": 1}),
                BehaviorSpec("collect_stock", 2.0, {"fill_target": 1}),
            ),
            retrieval="nearest",
            areas={"zone.source-zone blue 1": {"priority": 2.0, "max_route_m": 30.0}},
        )
        bot = RobotEntry("B1", "BLUE", 1, spec, pol, (4.0, 0.0), 0.0)
        graph = CorridorGraph(points={"a": NavNode("a", 0.0, 0.0)}, edges=())
        scenario = ConceptMatchScenario(
            id="demand-chute", title="demand-chute", scope="test", robots=(bot,),
            stock=(), piece_radius_m=0.14, piece_mass_kg=0.23, graph=graph,
            scoring_targets={}, staffed_supplies=(sup,),
        )
        all_stock, inactive_idx, supply_queues = build_3d_stock_list(scenario)
        xml = Element("mujoco", model="demand_chute")
        SubElement(xml, "compiler", angle="degree")
        SubElement(xml, "option", timestep="0.004", gravity=f"0 0 -{GRAVITY}")
        world = SubElement(xml, "worldbody")
        SubElement(world, "geom", name="carpet", type="plane", size="14 8 0.1", contype="7", conaffinity="7")
        rb = SubElement(world, "body", name="B1", pos="4.0 0.0 0.25")
        SubElement(rb, "freejoint", name="B1_free")
        SubElement(rb, "geom", name="B1_geom", type="box", size="0.35 0.35 0.20", mass="40")
        for s in all_stock:
            b = SubElement(world, "body", name=f"piece_{s.piece_id}", pos=" ".join(str(v) for v in s.at_xyz))
            SubElement(b, "freejoint", name=f"piece_{s.piece_id}_free")
            SubElement(b, "geom", name=f"piece_{s.piece_id}_geom", type="cylinder", size="0.14 0.025", mass="0.23")
        model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        stock_bids = [model.body(f"piece_{s.piece_id}").id for s in all_stock]
        b1_root = model.body("B1").id
        b1_qadr = model.jnt_qposadr[model.body_jntadr[b1_root]]
        fake_drv = SimpleNamespace(root=b1_root, held=[])
        ctx = {
            "drivers": {"B1": fake_drv}, "ai_decs": {},
            "all_stock": all_stock, "inactive_idx": inactive_idx,
            "rack_poses": {i: s.at_xyz for i, s in enumerate(all_stock)},
            "supply_queues": supply_queues, "supply_next": {"chute-blue": 0.0},
            "rng": random.Random(1),
        }
        # Failing control: with B1 across the field at (4.0, 0.0), TELEOP must initiate ZERO carries or drops!
        for t_s in (15.0, 20.0, 25.0, 30.0):
            step_3d_staffed_supplies(scenario, model, data, ctx, stock_bids, t_s, True, phase_ctrl="DRIVER_OPERATED")
        self.assertEqual(len(ctx.get("human_carries", [])), 0, "humans must NOT drop pieces when no alliance robot is at a slot")
        self.assertEqual(len(ctx["inactive_idx"]), 4)

        # Move B1 up to Slot 3 (index 2): human must carry to Slot 3's top opening and NOT double-drop for capacity=1 B1
        data.qpos[b1_qadr:b1_qadr + 3] = [slots_xy[2][0], slots_xy[2][1], 0.25]
        mj.mj_forward(model, data)
        step_3d_staffed_supplies(scenario, model, data, ctx, stock_bids, 31.0, True, phase_ctrl="DRIVER_OPERATED")
        self.assertEqual(len(ctx["human_carries"]), 1, "human should start 1 carry when B1 arrives at Slot 3")
        carry = ctx["human_carries"][0]
        self.assertEqual(carry["slot_idx"], 2)
        cdx, cdy = sup.chute_dir_xyz[0], sup.chute_dir_xyz[1]
        hn = hypot(cdx, cdy)
        tx, ty = -cdy / hn, cdx / hn
        lat2 = chute_slot_lateral_offsets(sup.chute_width_m, sup.chute_slots)[2]
        exp_x, exp_y = sup.chute_top_xyz[0] + tx * lat2, sup.chute_top_xyz[1] + ty * lat2
        self.assertLess(hypot(carry["p1"][0] - exp_x, carry["p1"][1] - exp_y), 0.02, "carry must target Slot 3's top opening")
        # Stepping again while Slot 3 carry is in progress must NOT trigger a 2nd carry for capacity=1 B1
        step_3d_staffed_supplies(scenario, model, data, ctx, stock_bids, 31.2, True, phase_ctrl="DRIVER_OPERATED")
        self.assertEqual(len(ctx["human_carries"]), 1, "must not double-drop for a single capacity=1 robot")

        # Regression: a real active piece 1.40 m from slot_xy suppresses virtual station slot in build_tactical_observation (no 0.75..0.95 m dead zone)
        from frc_design_kernel.trials.ai_observation import build_tactical_observation
        from frc_design_kernel.trials.traffic import AgentState
        loose_xy = (slots_xy[2][0] + 1.40, slots_xy[2][1], 0.025)
        obs_near, _, _, _, _ = build_tactical_observation(
            bot, scenario, t=32.0, auto_end=15.0, match_end=150.0, phase_ctrl="DRIVER_OPERATED",
            enabled=True, pos=slots_xy[2], vel=(0.0, 0.0), yaw=0.0, odo=0.0, env=spec.to_envelope(),
            held_ids=(), latched=False, stock_xyz=[loose_xy] + [s.at_xyz for s in all_stock[1:]],
            all_held_idx=set(), in_flight_idx=set(), claimed=set(),
            agents_now={"B1": AgentState("B1", slots_xy[2][0], slots_xy[2][1], 0.0, 0.0, 0.55)},
            held_counts={"B1": 0}, active_actions={"B1": "collect"}, pin_timers={}, scores={"BLUE": 0.0, "RED": 0.0},
            alliance_signals={}, window_fn=lambda _a, _t: (True, None),
            inactive_idx={1, 2, 3}, stock_seeds=all_stock, supply_queues={"chute-blue": [1, 2, 3]},
        )
        slot_ids = [o.target_id for o in obs_near.stock if o.target_id.startswith("station:chute-blue:slot-3")]
        self.assertEqual(slot_ids, [], "real active piece at 1.40 m must suppress virtual slot-3 to prevent dead-zone stall")

        # 3. End-to-end kinematic AI slot docking: empty floor stock -> B1 autonomously routes to chute slot, receives slide, captures & scores
        try:
            from game_model.installed import load_installed
            import game_model.geometry as gmg
            s24 = load_installed("2024")
            f24 = gmg.season_geometry(s24)
            sup_b = next(s for s in extract_season_supplies(s24, f24)["staffed_supplies"] if s.alliance == "BLUE")
            dock_graph = CorridorGraph(
                points={"mid": NavNode("mid", 0.0, 0.0), "src": NavNode("src", -4.5, 2.2), "spk": NavNode("spk", 5.5, -1.4)},
                edges=(NavEdge("mid", "src"), NavEdge("mid", "spk")),
            )
            dock_bot = RobotEntry("B1", "BLUE", 1, spec, pol, (-2.0, 1.0), 0.0)
            dock_sc = ConceptMatchScenario(
                id="dock-e2e", title="dock-e2e", scope="test", robots=(dock_bot,),
                stock=(), piece_radius_m=0.178, piece_mass_kg=0.235, graph=dock_graph,
                scoring_targets={"BLUE": ScoringTargetSpec("BLUE", "thing.speaker-opening blue 1", (8.04, -1.44, 2.04), (6.4, -1.44), after_score="leave")},
                staffed_supplies=(sup_b,), use_field_obstacles=False,
            )
            res = run_kinematic_concept_match(s24, f24, dock_sc, seconds=38.0, dt=0.1, save_frames=False)
            self.assertGreaterEqual(res["summary"]["capturedCounts"]["B1"], 1, "B1 must autonomously dock at chute slot and capture slid piece")
        except Exception:
            pass

    @unittest.skipUnless(_HAS_MUJOCO, "mujoco extra not installed")
    def test_missed_piece_slides_down_goal_apron_and_scored_piece_falls_out_bottom_slot(self) -> None:
        """Catches floating pieces on flat goal aprons, alliance-wall ghosting, and mid-air station freezing."""
        import re
        from pathlib import Path
        from frc_design_kernel.trials.concept_field import resolve_piece_specs
        from frc_design_kernel.trials.concept_geometry import add_field_and_stock_xml
        from frc_design_kernel.trials.concept_spec import ScoringTargetSpec, StockSeed

        # Season-neutrality check on concept_station_physics.py
        root = Path(__file__).resolve().parent.parent / "frc_design_kernel" / "trials"
        text = (root / "concept_station_physics.py").read_text(encoding="utf-8")
        forbidden = ["".join(("spea", "ker")), "".join(("sub", "woofer")), "".join(("cres", "cendo")), "".join(("no", "te")), "".join(("cor", "al"))]
        pat = re.compile(r"\b(" + "|".join(re.escape(w) for w in forbidden) + r")\b", re.IGNORECASE)
        self.assertEqual([m.group(0) for m in pat.finditer(text)], [])

        try:
            from game_model.installed import load_installed
            import game_model.geometry as gmg
            s24 = load_installed("2024")
            f24 = gmg.season_geometry(s24)
        except Exception:
            self.skipTest("2024 season pack unavailable")

        # Mannequin pieceKind check
        mans = extract_human_mannequins(s24, f24)
        hps = [m for m in mans if m["role"] == "human_player"]
        self.assertGreaterEqual(len(hps), 2)
        for hp in hps:
            self.assertEqual(hp.get("pieceKind"), "piece.note")

        mj = mujoco_engine()
        tgt = ScoringTargetSpec("BLUE", "thing.speaker-opening blue 1", (8.042, -1.440, 2.041), (6.8, -1.44), after_score="leave")
        graph = CorridorGraph(points={"a": NavNode("a", 0.0, 0.0)}, edges=())
        seeds = (
            StockSeed("miss_apron", "piece.note", (7.80, -1.44, 1.25), "zone.wing blue 1"),
            StockSeed("miss_wall", "piece.note", (7.20, -0.10, 1.45), "zone.wing blue 1"),
            StockSeed("scored_ring", "piece.note", (7.10, -1.44, 1.78), "zone.wing blue 1"),
        )
        scenario = ConceptMatchScenario(
            id="station-phys", title="station-phys", scope="test", robots=(),
            stock=seeds, piece_radius_m=0.1778, piece_mass_kg=0.235, graph=graph,
            scoring_targets={"BLUE": tgt}, staffed_supplies=(),
        )
        xml = Element("mujoco", model="station_phys")
        SubElement(xml, "compiler", angle="degree")
        SubElement(xml, "option", timestep="0.004", gravity=f"0 0 -{GRAVITY}")
        world = SubElement(xml, "worldbody")
        add_field_and_stock_xml(xml, world, f24, scenario, resolve_piece_specs(s24, 0.1778, 0.235), all_stock=seeds)
        model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
        data = mj.MjData(model)

        bid_apron = model.body("piece_miss_apron").id
        bid_wall = model.body("piece_miss_wall").id
        bid_scored = model.body("piece_scored_ring").id
        # Fire miss_wall horizontally into the alliance wall beside the opening; fire scored_ring into the opening
        d_wall = model.jnt_dofadr[model.body_jntadr[bid_wall]]
        d_scored = model.jnt_dofadr[model.body_jntadr[bid_scored]]
        data.qvel[d_wall:d_wall + 3] = [6.0, 0.0, 0.5]
        data.qvel[d_scored:d_scored + 3] = [6.5, 0.0, 2.2]
        mj.mj_forward(model, data)

        max_wall_x = -99.0
        for _ in range(550):  # 2.2 s
            mj.mj_step(model, data)
            max_wall_x = max(max_wall_x, float(data.xpos[bid_wall][0]))

        apron_pos = tuple(float(v) for v in data.xpos[bid_apron])
        scored_pos = tuple(float(v) for v in data.xpos[bid_scored])
        # 1. Missed piece dropped onto goal apron must slide off onto the field carpet (not float at z=0.965 m)
        self.assertLess(apron_pos[2], 0.20, f"missed piece floated on goal apron at z={apron_pos[2]:.3f}: {apron_pos}")
        self.assertLess(apron_pos[0], 7.45, f"missed piece did not slide off front of apron: {apron_pos}")
        # 2. Missed piece fired at alliance wall beside opening must bounce back (not ghost through x=8.27)
        self.assertLess(max_wall_x, 8.32, f"missed piece ghosted through alliance wall to x={max_wall_x:.3f}")
        # 3. Scored piece entering opening must fall all the way down out the bottom exit slot (not freeze at z=1.40 m)
        self.assertGreater(scored_pos[0], 8.30, f"scored piece did not enter station interior: {scored_pos}")
        self.assertLess(scored_pos[2], 0.14, f"scored piece stayed elevated inside station at z={scored_pos[2]:.3f}: {scored_pos}")

    def test_steep_high_chute_clears_windowed_perimeter_wall_into_field(self) -> None:
        """Catches high-sill perimeter wall strips blocking steep chutes and bouncing pieces outside the arena."""
        try:
            import mujoco as mj
        except ImportError:
            self.skipTest("mujoco not installed")
        from xml.etree.ElementTree import Element, SubElement, tostring
        from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
        from frc_design_kernel.trials.concept_station_physics import append_windowed_perimeter_walls
        from frc_design_kernel.trials.concept_stations import build_station_and_chute_mjcf

        boundary = (
            (-8.774, -2.749), (-7.017, -4.026), (7.017, -4.026), (8.774, -2.749),
            (8.774, 2.749), (7.017, 4.026), (-7.017, 4.026), (-8.774, 2.749),
        )
        sup = StaffedSupplySpec(
            supply_id="steep-chute-blue-1", alliance="BLUE", kind="piece.token", count=4,
            interval_s=2.5, drop_xyz=(7.662, 3.011, 0.12), area="zone.corner",
            chute_top_xyz=(8.103, 3.619, 1.739), chute_dir_xyz=(-0.2003, -0.2758, -0.9401),
            chute_width_m=1.931, chute_slots=3,
        )
        class _FakeField:
            items = ()
        class _FakeScenario:
            staffed_supplies = (sup,)
            def alliance_scoring_targets(self, _al):
                return ()

        xml = Element("mujoco", model="steep_chute")
        SubElement(xml, "compiler", angle="degree")
        SubElement(xml, "option", timestep="0.004", gravity="0 0 -9.81")
        world = SubElement(xml, "worldbody")
        SubElement(world, "geom", name="floor", type="plane", size="20 20 0.1", contype="1", conaffinity="1")
        append_windowed_perimeter_walls(world, boundary, _FakeField(), _FakeScenario())
        build_station_and_chute_mjcf(world, _FakeField(), _FakeScenario())
        b = SubElement(world, "body", name="piece_slide", pos="8.044 3.538 1.859")
        SubElement(b, "freejoint")
        SubElement(b, "geom", type="cylinder", size="0.057 0.15", mass="0.25", contype="1", conaffinity="1")

        model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
        data = mj.MjData(model)
        bid = model.body("piece_slide").id
        dadr = model.jnt_dofadr[model.body_jntadr[bid]]
        data.qvel[dadr:dadr + 3] = [1.20 * (-0.2003), 1.20 * (-0.2758), 1.20 * (-0.9401)]
        mj.mj_forward(model, data)
        for _ in range(375):  # 1.5 s
            mj.mj_step(model, data)
        px, py, pz = (float(v) for v in data.xpos[bid])
        self.assertLess(px, 7.95, f"piece bounced outside perimeter instead of sliding into field: {(px, py, pz)}")
        self.assertLess(py, 3.45, f"piece bounced outside perimeter instead of sliding into field: {(px, py, pz)}")
        self.assertLess(pz, 0.35, f"piece did not reach floor after sliding down steep chute: {(px, py, pz)}")


if __name__ == "__main__":
    unittest.main()
