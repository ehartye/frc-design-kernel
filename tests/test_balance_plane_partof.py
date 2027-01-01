"""Tests for vertical-plane half-space zones, transitive part_of endgame/park discovery,
balance-plate ownership & multi-column stores, corridor nudging, and elevated-place QC.

Each test states the failure it catches in its docstring and includes a control proving
the check can fail.
"""

from __future__ import annotations

from pathlib import Path
import unittest

from game_model.geometry import read_geometry
from game_model.referee import Referee
from game_model.snapshots import read_snapshot

from frc_design_kernel.trials.balance_ownership import BalanceOwnershipTracker
from frc_design_kernel.trials.concept_endgame import (
    EndgamePortSpec,
    discover_endgame_targets,
    discover_park_platforms,
    park_platform_touch_for_pose,
)
from frc_design_kernel.trials.corridor_compiler import compile_field_graph, validate_corridor_graph
from frc_design_kernel.trials.corridor_nav import BotEnvelope
from frc_design_kernel.trials.match_qc_motion import check_robot_loops
from frc_design_kernel.trials.role_types import AreaPolicy, BehaviorSpec, RolePolicy
from frc_design_kernel.trials.spatial_oracle import discover_scoring_targets_from_field

ROOT = Path(__file__).resolve().parent.parent
S_2018 = ROOT / "seasons" / "2018"


def _bot_snap(alliance: str, slot: int, x0: float, x1: float, other: str, z0: float = 0.0) -> dict:
    return {
        "alliance": alliance,
        "slot": slot,
        "touches": [{"other": other, "kind": "SUPPORT", "part": "ROBOT"}],
        "parts": {
            "ROBOT": {"plan": [[x0, -0.3], [x1, -0.3], [x1, 0.3], [x0, 0.3]], "band": [z0, z0 + 1.25], "upright_height_m": 1.25},
            "BUMPERS": {"plan": [[x0, -0.3], [x1, -0.3], [x1, 0.3], [x0, 0.3]], "band": [z0 + 0.056, z0 + 0.156], "upright_height_m": 0.10},
        },
    }


def _init_false_states() -> list[dict]:
    return [
        {"state": f"ach.{kind}-{lvl}", "holder": al, "holds": False}
        for kind in ("boost", "force")
        for lvl in (1, 2, 3)
        for al in ("BLUE", "RED")
    ]


class PlaneZoneAndPartOfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.season = read_snapshot(S_2018 / "snapshot.json")
        cls.field = read_geometry(S_2018 / "field")

    def test_plane_zone_credits_crossing_and_rejects_control(self) -> None:
        """Catches ZoneForm.PLANE zones failing to synthesize half-space polygons from OPENING items
        (so crossing a vertical line in autonomous never credits points). Control: a robot staying
        behind the plane receives zero points."""
        snaps_cross = [
            {"t": 0, "robots": {"B1": _bot_snap("BLUE", 1, 5.60, 6.26, "thing.carpet none 1")}, "states": _init_false_states()},
            {"t": 5, "robots": {"B1": _bot_snap("BLUE", 1, 5.00, 5.66, "thing.carpet none 1")}},
            {"t": 150, "robots": {"B1": _bot_snap("BLUE", 1, 5.00, 5.66, "thing.carpet none 1")}},
        ]
        rd_cross = Referee(self.season, self.field, running=False).run_rehearsal(snaps_cross, "BLUE", 1, "QUALIFICATION")["readings"][0]
        self.assertEqual(rd_cross["score"]["alliances"]["BLUE"]["match_points"]["si"], 5.0)

        snaps_stay = [
            {"t": 0, "robots": {"B1": _bot_snap("BLUE", 1, 5.60, 6.26, "thing.carpet none 1")}, "states": _init_false_states()},
            {"t": 15, "robots": {"B1": _bot_snap("BLUE", 1, 5.60, 6.26, "thing.carpet none 1")}},
            {"t": 150, "robots": {"B1": _bot_snap("BLUE", 1, 5.60, 6.26, "thing.carpet none 1")}},
        ]
        rd_stay = Referee(self.season, self.field, running=False).run_rehearsal(snaps_stay, "BLUE", 1, "QUALIFICATION")["readings"][0]
        self.assertEqual(rd_stay["score"]["alliances"]["BLUE"]["match_points"]["si"], 0.0)

    def test_transitive_partof_climb_and_park_scoring(self) -> None:
        """Catches Referee and endgame discovery failing to match EACH_ALLIANCE part_of descendants
        under a SHARED parent structure for climb (30 pts) and park (5 pts). Control: touching the
        opponent's elevated descendant credits zero points to BLUE."""
        eg = discover_endgame_targets(self.season, self.field)
        self.assertEqual([t.key for t in eg["BLUE"]], ["thing.rung blue 1"])
        self.assertIn("award.climbing", eg["BLUE"][0].award_ids)
        self.assertEqual(eg["BLUE"][0].points_by_period["TELEOP"], 30.0)

        pk = discover_park_platforms(self.season, self.field)
        self.assertEqual(pk["BLUE"][0]["key"], "thing.platform blue 1")
        self.assertEqual(park_platform_touch_for_pose(pk, "BLUE", (0.90, 0.0), 0.0), "thing.platform blue 1")
        self.assertIsNone(park_platform_touch_for_pose(pk, "BLUE", (5.0, 0.0), 0.0))  # control: off platform

        rd_climb = Referee(self.season, self.field, running=False).run_rehearsal([
            {"t": 0, "robots": {"B1": _bot_snap("BLUE", 1, 5.6, 6.3, "thing.carpet none 1")}, "states": _init_false_states()},
            {"t": 148, "robots": {"B1": _bot_snap("BLUE", 1, 0.55, 1.25, "thing.rung blue 1", 0.55)}},
            {"t": 150, "robots": {"B1": _bot_snap("BLUE", 1, 0.55, 1.25, "thing.rung blue 1", 0.55)}},
        ], "BLUE", 1, "QUALIFICATION")["readings"][0]
        self.assertEqual(rd_climb["score"]["alliances"]["BLUE"]["match_points"]["si"], 30.0)

        rd_park = Referee(self.season, self.field, running=False).run_rehearsal([
            {"t": 0, "robots": {"B1": _bot_snap("BLUE", 1, 5.6, 6.3, "thing.carpet none 1")}, "states": _init_false_states()},
            {"t": 148, "robots": {"B1": _bot_snap("BLUE", 1, 0.55, 1.25, "thing.platform blue 1", 0.0)}},
            {"t": 150, "robots": {"B1": _bot_snap("BLUE", 1, 0.55, 1.25, "thing.platform blue 1", 0.0)}},
        ], "BLUE", 1, "QUALIFICATION")["readings"][0]
        self.assertEqual(rd_park["score"]["alliances"]["BLUE"]["match_points"]["si"], 5.0)

        rd_opp = Referee(self.season, self.field, running=False).run_rehearsal([
            {"t": 0, "robots": {"B1": _bot_snap("BLUE", 1, 5.6, 6.3, "thing.carpet none 1")}, "states": _init_false_states()},
            {"t": 148, "robots": {"B1": _bot_snap("BLUE", 1, 0.55, 1.25, "thing.rung red 1", 0.55)}},
            {"t": 150, "robots": {"B1": _bot_snap("BLUE", 1, 0.55, 1.25, "thing.rung red 1", 0.55)}},
        ], "BLUE", 1, "QUALIFICATION")["readings"][0]
        self.assertEqual(rd_opp["score"]["alliances"]["BLUE"]["match_points"]["si"], 0.0)


class BalanceOwnershipAndTargetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.season = read_snapshot(S_2018 / "snapshot.json")
        cls.field = read_geometry(S_2018 / "field")

    def test_disambiguated_events_and_balance_tracker(self) -> None:
        """Catches colliding ownership or multi-column bank events firing multiple awards from one
        field event, or BalanceOwnershipTracker failing to emit est/sec/decided_at/store transitions.
        Control: a tied plate count produces no ownership event."""
        bt = BalanceOwnershipTracker(self.season, self.field)
        self.assertEqual(set(bt.structures), {"thing.switch", "thing.scale"})
        self.assertEqual(len(bt.bank_stores), 3)
        self.assertEqual(bt.plate_to_parent["thing.scale-plate none 1"], ("thing.scale none 1", "BLUE"))
        self.assertEqual(bt.plate_to_parent["thing.scale-plate none 2"], ("thing.scale none 1", "RED"))

        # Tied plates emit nothing (control).
        bt.record_piece_placed("thing.scale-plate none 1", "BLUE", "c1", "B1", 2.0, "AUTONOMOUS")
        bt.record_piece_placed("thing.scale-plate none 2", "RED", "c2", "R1", 2.1, "AUTONOMOUS")
        evs, _ = bt.step(3.0, "AUTONOMOUS", {"BLUE": "B1", "RED": "R1"})
        self.assertEqual(evs, [])

        # Breaking the tie emits one est event, then one sec event after 1.0 s.
        bt.record_piece_placed("thing.scale-plate none 1", "BLUE", "c3", "B1", 4.0, "AUTONOMOUS")
        evs_est, _ = bt.step(4.5, "AUTONOMOUS", {"BLUE": "B1", "RED": "R1"})
        self.assertEqual([e["key"] for e in evs_est], ["thing.scale-est none 1"])
        self.assertEqual(evs_est[0]["robot"], "B1")
        evs_sec, _ = bt.step(5.5, "AUTONOMOUS", {"BLUE": "B1", "RED": "R1"})
        self.assertEqual([e["key"] for e in evs_sec], ["thing.scale-sec none 1"])

        # Own switch emits decided_at state at t=15.0 and Referee credits each channel separately.
        bt.record_piece_placed("thing.switch-plate blue 1", "BLUE", "c4", "B1", 10.0, "AUTONOMOUS")
        evs_sw, sts_sw = bt.step(15.0, "DRIVER_OPERATED", {"BLUE": "B1"})
        self.assertTrue(any(st["state"] == "ach.switch-owned-auto-end" and st["holds"] for st in sts_sw))
        self.assertTrue(any(e["key"] == "thing.switch-est blue 1" for e in evs_sw))

        # Verify zero event collision inside Referee.
        rd = Referee(self.season, self.field, running=False).run_rehearsal([
            {"t": 0, "robots": {"B1": _bot_snap("BLUE", 1, 5.6, 6.3, "thing.carpet none 1")}, "states": bt.initial_state_assertions()},
            {"t": 5, "robots": {"B1": _bot_snap("BLUE", 1, 5.6, 6.3, "thing.carpet none 1")}, "events": [{"key": "thing.switch-est blue 1", "at": 5.0}]},
            {"t": 6, "robots": {"B1": _bot_snap("BLUE", 1, 5.6, 6.3, "thing.carpet none 1")}, "events": [{"key": "thing.switch-sec blue 1", "at": 6.0}, {"key": "thing.scale-est none 1", "at": 6.0, "robot": "B1"}]},
            {"t": 20, "robots": {"B1": _bot_snap("BLUE", 1, 5.6, 6.3, "thing.carpet none 1")}, "events": [{"key": "thing.vault-levitate blue 1", "at": 20.0, "piece": "p1"}], "pieces": {"p1": {"kind": "piece.power-cube", "at": [6.0, 0.0, 0.2]}}},
            {"t": 150, "robots": {"B1": _bot_snap("BLUE", 1, 5.6, 6.3, "thing.carpet none 1")}},
        ], "BLUE", 1, "QUALIFICATION")["readings"][0]
        self.assertEqual([e["credited"] for e in rd["events"]], [
            ["ach.switch-ownership-est"],
            ["ach.switch-ownership-sec"],
            ["ach.scale-ownership-est"],
            ["ach.vault-levitate-cube"],
        ])

    def test_target_discovery_and_corridor_connectivity(self) -> None:
        """Catches off-field target discovery, wrong shared plate alliance keys, or disconnected
        east/west corridor graphs. Control: no discovered target lies >0.6 m outside field bounds."""
        gr = compile_field_graph(self.field)
        rep = validate_corridor_graph(gr, BotEnvelope(width_m=0.84, upright_height_m=1.40, clearance_m=0.05, max_grade_deg=25.0, speed_mps=4.0))
        self.assertTrue(rep.valid, rep)
        self.assertEqual(rep.disconnected_nodes, ())
        self.assertTrue(any(abs(n.x_m) < 0.5 for n in gr.points.values()))

        tgts = discover_scoring_targets_from_field(self.season, self.field, graph=gr)
        keys = {(t.alliance, t.support_key) for t in tgts}
        self.assertIn(("BLUE", "thing.scale-plate none 1"), keys)
        self.assertIn(("RED", "thing.scale-plate none 2"), keys)
        self.assertIn(("BLUE", "thing.switch-plate blue 1"), keys)
        self.assertIn(("BLUE", "thing.exchange blue 1"), keys)
        self.assertFalse(any("vault" in t.support_key for t in tgts))  # control: off-field skipped
        self.assertTrue(all(abs(t.center_xyz[0]) <= 8.83 for t in tgts))

    def test_elevated_place_slew_exempt_while_stuck_still_fails(self) -> None:
        """Catches match QC falsely flagging an active elevated place lift slew as a stall, while
        proving a genuinely stuck robot with no lift motion still fails robot_loop_without_progress."""
        class _FakeEntry:
            id = "B1"
            alliance = "BLUE"
            policy = RolePolicy(
                label="p", retrieval="nearest", areas={"zone.field none 1": AreaPolicy(True, 20.0, 20.0)},
                behaviors=(BehaviorSpec("score_target", 50, {}),),
                decision_interval_s=0.3, commitment_s=1.0, confirm_s=0.2, recovery_s=0.5, cooldown_s=1.0,
            )

        class _FakeScenario:
            robots = (_FakeEntry(),)

        slewing = [
            {"t": round(k * 0.25, 2), "enabled": True, "pos": {"B1": (1.0, 2.5)},
             "actions": {"B1": "deliver"}, "modules": {"B1": "score_target"},
             "latched": {"B1": False}, "held": {"B1": 1}, "liftExtM": {"B1": round(0.03 * k, 3)}, "active_stock": 5}
            for k in range(32)
        ]
        self.assertEqual(check_robot_loops(_FakeScenario(), slewing, {}, {}), [])

        stuck = [dict(s, liftExtM={"B1": 0.0}) for s in slewing]  # control: zero lift motion
        fails = check_robot_loops(_FakeScenario(), stuck, {}, {})
        self.assertEqual(len(fails), 1)
        self.assertEqual(fails[0]["code"], "robot_loop_without_progress")


if __name__ == "__main__":
    unittest.main()
