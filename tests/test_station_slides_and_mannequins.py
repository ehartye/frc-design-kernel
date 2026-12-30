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



if __name__ == "__main__":
    unittest.main()
