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


if __name__ == "__main__":
    unittest.main()
