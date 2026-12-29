"""Season-neutral tests for closed-window AI fallbacks, stationary QC, 3D ferrying, and off-field mannequins."""

from __future__ import annotations

import unittest

from frc_design_kernel.trials.concept_stations import _discover_human_station_items, _point_in_poly, extract_human_mannequins
from frc_design_kernel.trials.match_qc import evaluate_match_qc
from frc_design_kernel.trials.role_ai import load_role_policy, step_role_ai
from frc_design_kernel.trials.role_types import (
    DefendOpportunity,
    RoleState,
    Route,
    ScoreOpportunity,
    StockOption,
    WorldObservation,
)
from frc_design_kernel.trials.concept_spec import (
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    StockSeed,
)


def _policy(behaviors):
    return load_role_policy(
        {
            "format": 1,
            "behaviors": behaviors,
            "stock_selector": {"module": "nearest", "areas": {"zone.mid none 1": {"priority": 2.0, "max_route_m": 25.0}}},
        },
        native_areas=("zone.mid none 1",),
    )


def _dummy_scenario(policy):
    spec = ConceptRobotSpec(
        id="bot", name="Bot", frame_x_m=0.67, frame_y_m=0.67, bumper_m=0.08,
        stowed_height_m=0.50, max_height_m=0.50, max_reach_m=0.25, mass_kg=45.0,
        top_speed_mps=4.5, accel_mps2=4.5, rot_rad_s=4.5,
        inputs=(IntakePortSpec(id="in", face="front", width_m=0.6, extension_m=0.16, heading_tol_rad=0.7, seconds_per_piece=0.2, requires_stop=False, pieces=("piece.orb",)),),
        outputs=(OutputPortSpec(id="out", face="front", kind="ranged", seconds_per_piece=0.2, requires_stop=False, success_fraction=0.9, release_height_m=0.45, launch_speed_min_mps=5.0, launch_speed_max_mps=10.5, elev_min_rad=0.7, elev_max_rad=1.3, aim_tol_rad=0.1, pieces=("piece.orb",)),),
        capacity=6, transfer_s=0.1,
    )

    class _Scen:
        def __init__(self, robots, stock):
            self.robots = robots
            self.stock = stock

    return _Scen(
        (RobotEntry("B1", "BLUE", 1, spec, policy, (0.0, 0.0), 0.0),),
        (StockSeed("s1", "piece.orb", (2.0, 0.0, 0.08), "zone.mid none 1"),),
    )


class ClosedWindowAndStationaryQcTests(unittest.TestCase):
    def test_mid_volley_window_closure_breaks_out_of_score_target(self):
        """Catches already_delivering trapping a partial-load robot in stage_for_window when a window closes."""
        pol = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 6, "when_closed": "stage"}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])
        closed_score = ScoreOpportunity("goal", Route("reachable", 0.0, 0.0), ready=True, window_open=False, next_window_in_s=20.0, service_s=0.2)
        stock = (StockOption("p1", "zone.mid none 1", Route("reachable", 2.0, 0.5), False),)
        obs = WorldObservation(
            now_s=33.5, distance_m=10.0, phase="DRIVER_OPERATED", enabled=True, safe=True, remaining_s=130.0,
            held=("h1", "h2"), capacity=6, jammed=False, stock=stock, score_target=closed_score,
        )
        # Robot was actively delivering right before the window closed (commit still active).
        st = RoleState(active_module="score_target", commit_until_s=34.0)
        _, dec = step_role_ai(pol, st, obs)
        self.assertEqual(dec.module, "collect_stock")
        self.assertEqual(dec.action, "drive_to_stock")

    def test_full_robot_defers_to_ferry_then_defend_then_stages_before_open(self):
        """Catches full-hopper robots freezing for 20s in stage_for_window instead of ferrying/shadowing."""
        pol = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 4, "when_closed": "defer", "stage_lead_s": 2.5}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
            {"module": "ferry_stock", "priority": 1.8, "params": {"min_batch": 1, "only_when_window_closed": True, "min_next_window_s": 7.5}},
            {"module": "defend_zone", "priority": 1.2, "when": {"phases": ["DRIVER_OPERATED"], "window_open": False}},
        ])
        held = ("h1", "h2", "h3", "h4", "h5", "h6")
        ferry = ScoreOpportunity("ferry:blue", Route("reachable", 2.0, 0.5), ready=False, window_open=True, next_window_in_s=0.0, service_s=0.2)
        defend = DefendOpportunity("R1", Route("reachable", 2.0, 0.5), True, 0.0, 3.0)

        # 18s left -> full robot ferries to home-zone stockpile
        sc_far = ScoreOpportunity("goal", Route("reachable", 2.0, 0.5), ready=False, window_open=False, next_window_in_s=18.0, service_s=0.2)
        obs_far = WorldObservation(40.0, 10.0, "DRIVER_OPERATED", True, True, 120.0, held, 6, False, (), sc_far, ferry, defend)
        _, dec_far = step_role_ai(pol, RoleState(), obs_far)
        self.assertEqual(dec_far.module, "ferry_stock")
        self.assertEqual(dec_far.action, "drive_to_ferry")

        # 5s left (< min_next_window_s=7.5, > travel 0.5 + stage_lead 2.5) -> full robot shadows opponent
        sc_mid = ScoreOpportunity("goal", Route("reachable", 2.0, 0.5), ready=False, window_open=False, next_window_in_s=5.0, service_s=0.2)
        obs_mid = WorldObservation(53.0, 15.0, "DRIVER_OPERATED", True, True, 107.0, held, 6, False, (), sc_mid, ferry, defend)
        _, dec_mid = step_role_ai(pol, RoleState(), obs_mid)
        self.assertEqual(dec_mid.module, "defend_zone")
        self.assertEqual(dec_mid.action, "defend_shadow")

        # 2.5s left (<= travel 0.5 + stage_lead 2.5) -> robot drives to score / stages just in time
        sc_soon = ScoreOpportunity("goal", Route("reachable", 0.0, 0.0), ready=True, window_open=False, next_window_in_s=2.0, service_s=0.2)
        obs_soon = WorldObservation(56.0, 18.0, "DRIVER_OPERATED", True, True, 104.0, held, 6, False, (), sc_soon, ferry, defend)
        _, dec_soon = step_role_ai(pol, RoleState(), obs_soon)
        self.assertEqual(dec_soon.module, "score_target")
        self.assertEqual(dec_soon.action, "stage_for_window")

    def test_match_qc_flags_long_stage_for_window_and_allows_brief_staging(self):
        """Catches match_qc blindly exempting 10-25s stationary stage_for_window waits."""
        pol = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 2, "when_closed": "defer"}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])
        sc = _dummy_scenario(pol)
        summary = {"shotCounts": {"B1": 10}, "placedCounts": {"B1": 0}}

        # Failing control: sitting in stage_for_window for 8.0s fails QC
        bad_samples = [
            {
                "t": round(35.0 + 0.25 * k, 3), "enabled": True, "window_open": {"BLUE": False, "RED": True},
                "pos": {"B1": (5.0, 0.0)}, "actions": {"B1": "stage_for_window"}, "modules": {"B1": "score_target"},
                "latched": {"B1": False}, "held": {"B1": 4}, "active_stock": 20,
            }
            for k in range(36)
        ]
        res_bad = evaluate_match_qc(sc, summary, bad_samples, sc.stock, duration_s=45.0)
        self.assertFalse(res_bad["passed"])
        self.assertTrue(any("stage_for_window" in f["detail"] for f in res_bad["failures"]))

        # Passing case: brief 3.0s stage_for_window followed by movement passes QC
        ok_samples = [
            {
                "t": round(55.0 + 0.25 * k, 3), "enabled": True, "window_open": {"BLUE": k >= 12, "RED": False},
                "pos": {"B1": (5.0 + max(0, k - 12) * 0.25, 0.0)},
                "actions": {"B1": "stage_for_window" if k < 12 else "drive_to_stock"},
                "modules": {"B1": "score_target" if k < 12 else "collect_stock"},
                "latched": {"B1": False}, "held": {"B1": 4}, "active_stock": 20,
            }
            for k in range(36)
        ]
        res_ok = evaluate_match_qc(sc, summary, ok_samples, sc.stock, duration_s=45.0)
        self.assertTrue(res_ok["passed"], res_ok)

    def test_off_field_mannequins_ignore_field_parent_leak_and_interior_ramps(self):
        """Catches part_of=thing.field leaking interior obstacles into human stations."""
        from types import SimpleNamespace
        from game_model.field import Piece, Thing
        from game_model.geometry_types import GeometryKind
        from game_model.pieces import Route
        from game_model.vocab import Alliance, Belonging, ThingKind

        th_field = SimpleNamespace(id="thing.field", kind=ThingKind.FIELD, belongs=Belonging.SHARED, part_of=())
        th_wall = SimpleNamespace(id="thing.end-wall", kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=(th_field,))
        th_ramp = SimpleNamespace(id="thing.interior-ramp", kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=(th_field,))
        th_station = SimpleNamespace(id="thing.feed-station", kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=())
        th_chute = SimpleNamespace(id="thing.feed-chute", kind=ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=(th_station,))
        th_hp = SimpleNamespace(id="thing.hp", kind=ThingKind.PERSON, belongs=Belonging.EACH_TEAM, part_of=())
        piece_orb = Piece.__new__(Piece)
        object.__setattr__(piece_orb, "id", "piece.orb")
        rt_wall = SimpleNamespace(moved_by=th_hp, pieces=(piece_orb,), from_place=SimpleNamespace(id="zone.off"), to_place=th_field, through=(th_wall,))
        rt_chute = SimpleNamespace(moved_by=th_hp, pieces=(piece_orb,), from_place=th_station, to_place=th_field, through=(th_chute,))

        class _Season:
            def of_type(self, cls):
                if cls is Route:
                    return (rt_wall, rt_chute)
                if cls is Thing:
                    return (th_field, th_wall, th_ramp, th_station, th_chute, th_hp)
                if cls is Piece:
                    return (piece_orb,)
                return ()

        def _box_item(of, alliance, copy, x0, x1, y0, y1, z0=0.0, z1=1.0):
            pc = SimpleNamespace(plan=((x0, y0), (x1, y0), (x1, y1), (x0, y1)), band=(z0, z1))
            return SimpleNamespace(kind=GeometryKind.SHAPE, of=of, alliance=alliance, copy=copy, pieces=(pc,))

        boundary = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
        field = SimpleNamespace(
            boundary=boundary,
            items=(
                _box_item("thing.end-wall", Alliance.BLUE, 1, 7.95, 8.05, -4.0, 4.0, 0.0, 2.0),
                _box_item("thing.interior-ramp", Alliance.BLUE, 1, 3.0, 4.2, 0.6, 2.5, 0.0, 0.16),
                _box_item("thing.feed-station", Alliance.BLUE, 1, 8.0, 8.6, 2.6, 3.8, 0.0, 1.5),
            ),
        )
        mans = extract_human_mannequins(_Season(), field)
        hps = [m for m in mans if m["role"] == "human_player"]
        self.assertGreater(len(hps), 0)
        for m in hps:
            self.assertEqual(m["station"], "thing.feed-station blue 1")
            self.assertFalse(_point_in_poly((m["pos"][0], m["pos"][1]), boundary), f"Mannequin inside field: {m}")

    def test_mujoco_try_ferry_releases_held_piece_toward_ferry_xy(self):
        """Catches missing 3D MuJoCo ferry_release leaving ferrying robots frozen with held pieces."""
        try:
            import mujoco as mj
        except ImportError:
            self.skipTest("mujoco not installed")
        from xml.etree.ElementTree import Element, SubElement, tostring
        from frc_design_kernel.trials.concept_mujoco import add_concept_bot_xml
        from frc_design_kernel.trials.concept_mujoco_ports import ConceptPortDriver

        pol = _policy([{"module": "ferry_stock", "priority": 2.0}])
        sc = _dummy_scenario(pol)
        entry = sc.robots[0]
        xml = Element("mujoco", model="ferry_test")
        SubElement(xml, "compiler", angle="degree")
        world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
        SubElement(world, "geom", name="floor", type="plane", size="10 10 0.1", contype="7", conaffinity="7")
        pb = SubElement(world, "body", name="piece_s1", pos="0.0 0.0 0.5")
        SubElement(pb, "freejoint", name="piece_s1_free")
        SubElement(pb, "geom", name="piece_s1_geom", type="sphere", size="0.075", mass="0.215")
        add_concept_bot_xml(world, motors, xml, entry)
        model = mj.MjModel.from_xml_string(tostring(xml, encoding="unicode"))
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        bid = model.body("piece_s1").id
        drv = ConceptPortDriver(entry, model, {bid: "s1"}, {}, 0.075, 0.215, seed=1)
        drv.held.append(bid)
        drv.held_since[bid] = 0.0
        self.assertFalse(drv.try_ferry(mj, 1.0, 0.05, model, data, True, True, (0.0, 2.2), entry.spec.output))
        self.assertEqual(len(drv.held), 1)
        ok = drv.try_ferry(mj, 1.0, 0.05, model, data, True, True, (2.2, 0.0), entry.spec.output)
        self.assertTrue(ok)
        self.assertEqual(len(drv.held), 0)
        self.assertEqual(len(drv.released_log), 1)
        self.assertEqual(drv.released_log[0]["kind"], "ferry")
        dadr = model.jnt_dofadr[model.body_jntadr[bid]]
        self.assertGreater(float(data.qvel[dadr]), 0.5)

    def test_solo_closed_window_uses_ferry_or_patrol_until_stage_lead_without_freezing(self):
        """Catches full solo bots freezing 6.9s+ in stage_for_window when defend_target is None inside min_next_window_s."""
        pol_ferry = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 4, "when_closed": "defer", "stage_lead_s": 2.5}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
            {"module": "ferry_stock", "priority": 1.8, "params": {"min_batch": 1, "only_when_window_closed": True, "min_next_window_s": 7.5}},
            {"module": "defend_zone", "priority": 1.2, "when": {"phases": ["DRIVER_OPERATED"], "window_open": False}},
        ])
        held = ("h1", "h2", "h3", "h4", "h5", "h6")
        ferry = ScoreOpportunity("ferry:blue", Route("reachable", 2.0, 0.5), ready=False, window_open=False, next_window_in_s=0.0, service_s=0.2)

        # Solo (defend_target=None) at 5.0s before window open (< 7.5s, > 0.5 + 2.5): continues ferrying!
        sc_mid = ScoreOpportunity("goal", Route("reachable", 2.0, 0.5), ready=False, window_open=False, next_window_in_s=5.0, service_s=0.2)
        obs_mid = WorldObservation(53.0, 15.0, "DRIVER_OPERATED", True, True, 107.0, held, 6, False, (), sc_mid, ferry, defend_target=None)
        _, dec_mid = step_role_ai(pol_ferry, RoleState(), obs_mid)
        self.assertEqual(dec_mid.module, "ferry_stock")
        self.assertEqual(dec_mid.action, "drive_to_ferry")

        # Control: at 2.0s before window open (<= 0.5 + 2.5), stages just in time
        sc_soon = ScoreOpportunity("goal", Route("reachable", 0.0, 0.0), ready=True, window_open=False, next_window_in_s=2.0, service_s=0.2)
        obs_soon = WorldObservation(56.0, 18.0, "DRIVER_OPERATED", True, True, 104.0, held, 6, False, (), sc_soon, ferry, defend_target=None)
        _, dec_soon = step_role_ai(pol_ferry, RoleState(), obs_soon)
        self.assertEqual(dec_soon.module, "score_target")
        self.assertEqual(dec_soon.action, "stage_for_window")

        # Solo without ferry_target at 5.5s before open patrols near stock instead of freezing at scoring pose
        pol_no_ferry = _policy([
            {"module": "score_target", "priority": 3.0, "params": {"min_batch": 4, "when_closed": "defer", "stage_lead_s": 2.5}},
            {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 6}},
        ])
        sc_ready = ScoreOpportunity("goal", Route("reachable", 0.0, 0.0), ready=True, window_open=False, next_window_in_s=5.5, service_s=0.2)
        stock = (StockOption("m1", "zone.mid none 1", Route("reachable", 3.5, 1.0), False, xy_m=(0.0, 0.0)),)
        obs_patrol = WorldObservation(52.5, 15.0, "DRIVER_OPERATED", True, True, 107.5, held, 6, False, stock, sc_ready, ferry_target=None, defend_target=None, pose_xy=(5.0, 0.0))
        _, dec_patrol = step_role_ai(pol_no_ferry, RoleState(), obs_patrol)
        self.assertEqual(dec_patrol.action, "drive_to_point")
        self.assertEqual(dec_patrol.reason, "closed_window_patrol")


if __name__ == "__main__":
    unittest.main()
