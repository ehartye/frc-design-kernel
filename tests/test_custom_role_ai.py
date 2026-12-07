"""Tests for specialized defense AI, orthogonal DriverProfile, and narrow-door custom behaviors."""

import json
from math import radians
from pathlib import Path
import tempfile
import unittest

from frc_design_kernel.errors import DesignError
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_mujoco import run_mujoco_concept_match
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
)
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.driver_profile import PRESET_DRIVERS, DriverProfile, load_driver_profile
from frc_design_kernel.trials.mujoco_run import engine as mujoco_engine
from frc_design_kernel.trials.role_ai import (
    CorridorOpportunity,
    PeerObservation,
    RoleState,
    Route,
    WorldObservation,
    load_role_policy,
    step_role_ai,
)
from frc_design_kernel.trials.traffic import AgentState, StuckState, steer_around_traffic
from game_model.geometry import read_geometry

from .game_model import referee_yard as yard


def _mujoco_available() -> bool:
    try:
        mujoco_engine()
        return True
    except Exception:
        return False


def _bot(bot_id: str = "bot", endgame: bool = False) -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id=bot_id,
        name=bot_id,
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=0.55,
        max_height_m=0.90,
        max_reach_m=0.25,
        mass_kg=50.0,
        top_speed_mps=4.2,
        accel_mps2=4.5,
        rot_rad_s=5.0,
        capacity=3,
        transfer_s=0.10,
        inputs=(IntakePortSpec("in", "front", 0.55, 0.16, radians(45.0), 0.25),),
        outputs=(OutputPortSpec("out", "front", "ranged", 0.25, False, 0.99, 0.50, 4.5, 11.0, radians(45.0), radians(72.0)),),
        endgame=EndgamePortSpec(enabled=endgame, target_key="thing.ledge", climb_s=2.0, reach_height_m=0.70),
    )


def _graph() -> CorridorGraph:
    pts = {
        "left": NavNode("left", -2.5, 0.0, "field"),
        "mid": NavNode("mid", 0.0, 0.0, "field"),
        "right": NavNode("right", 2.5, 0.0, "field"),
    }
    return CorridorGraph(
        points=pts,
        edges=(
            NavEdge("left", "mid", max_width_m=1.25, tag="choke_west"),
            NavEdge("mid", "right", max_width_m=1.25, tag="choke_east"),
        ),
    )


def _scorer_policy():
    return load_role_policy(
        {
            "format": 1,
            "label": "scorer",
            "arbiter": {"decision_interval_s": 0.25, "commitment_s": 0.4, "confirm_s": 1.2, "recovery_s": 1.0, "cooldown_s": 1.5},
            "stock_selector": {
                "module": "nearest",
                "areas": {"zone.yard blue 1": {"priority": 2.0, "max_route_m": 12.0}},
            },
            "behaviors": [
                {"module": "score_target", "priority": 3.0, "params": {"min_batch": 1, "when_closed": "stage"}},
                {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 2}},
            ],
        },
        native_areas={"zone.yard blue 1"},
        capabilities={"drive", "intake", "output"},
    )


def _yard_field(folder: Path):
    fdir = folder / "field"
    fdir.mkdir(exist_ok=True)
    auth = yard.authored()
    auth["items"].append({
        "of": "thing.goal-mouth", "alliance": "blue", "copy": 1, "kind": "opening",
        "source": {"cited": ["src.book"]},
        "outline": [[3.1, -0.4, 1.35], [3.9, -0.4, 1.35], [3.9, 0.4, 1.35], [3.1, 0.4, 1.35]],
        "through": [0.0, 0.0, -1.0],
    })
    (fdir / "authored.json").write_text(json.dumps(auth), encoding="utf-8")
    (fdir / "extracted.json").write_text(json.dumps(yard.EXTRACTED), encoding="utf-8")
    return yard.season(), read_geometry(fdir)


class SpecializedDefenseTests(unittest.TestCase):
    def test_corridor_warden_anchors_choke_and_yields_to_moving_partner(self):
        """Catches corridor_warden ignoring bottleneck traffic or blocking its own alliance partner."""
        pol = load_role_policy(
            {
                "format": 1,
                "label": "warden",
                "behaviors": [{"module": "corridor_warden", "priority": 4.0, "params": {"corridor_id": "choke_east"}}],
            },
            native_areas=set(),
            capabilities={"drive"},
        )
        corr = CorridorOpportunity("choke_east", "choke_east", (1.25, 0.0), 1.25, None, Route("reachable", 1.5, 0.4), opponent_traffic=1)
        obs = WorldObservation(
            10.0, 2.0, "TELEOP", True, True, 90.0, (), 1, False, (),
            self_id="B2", alliance="BLUE", pose_xy=(1.0, 0.0), corridors=(corr,),
        )
        st, dec = step_role_ai(pol, RoleState(), obs)
        self.assertEqual(dec.action, "hold_corridor")
        self.assertEqual(dec.fault_tag, "corridor-deny")
        self.assertEqual(dec.target_xy, (1.25, 0.0))

        # Moving teammate approaching the choke triggers a lateral yield
        ally = PeerObservation("B1", "BLUE", True, (0.5, 0.0), (2.5, 0.0), 2, "drive_to_score", Route("reachable", 0.8, 0.2))
        obs_ally = WorldObservation(
            10.5, 2.1, "TELEOP", True, True, 89.5, (), 1, False, (),
            self_id="B2", alliance="BLUE", pose_xy=(1.25, 0.0), peers=(ally,), corridors=(corr,),
        )
        _, dec_yield = step_role_ai(pol, st, obs_ally)
        self.assertEqual(dec_yield.action, "drive_to_point")
        self.assertEqual(dec_yield.reason, "corridor_yield_ally")
        self.assertNotEqual(dec_yield.target_xy[1], 0.0)

    def test_pin_and_release_backs_off_before_pin_limit_and_reengages(self):
        """Catches pin_and_release failing to back off before the referee pin clock or failing to re-engage."""
        pol = load_role_policy(
            {
                "format": 1,
                "label": "pinner",
                "behaviors": [{"module": "pin_and_release", "priority": 4.0, "params": {"pin_margin_frac": 0.75, "reset_s": 1.2}}],
            },
            native_areas=set(),
            capabilities={"drive"},
        )
        opp_fresh = PeerObservation("R1", "RED", False, (1.0, 0.0), (0.0, 0.0), 2, "deliver", Route("reachable", 1.0, 0.3), True, 0.5, 3.0)
        st, dec1 = step_role_ai(pol, RoleState(), WorldObservation(5.0, 0.0, "TELEOP", True, True, 100.0, (), 1, False, (), self_id="B2", alliance="BLUE", pose_xy=(0.2, 0.0), peers=(opp_fresh,)))
        self.assertEqual(dec1.action, "intercept_peer")

        opp_pinned = PeerObservation("R1", "RED", False, (1.0, 0.0), (0.0, 0.0), 2, "deliver", Route("reachable", 0.8, 0.2), True, 2.4, 3.0)
        st, dec2 = step_role_ai(pol, st, WorldObservation(7.0, 1.0, "TELEOP", True, True, 98.0, (), 1, False, (), self_id="B2", alliance="BLUE", pose_xy=(0.2, 0.0), peers=(opp_pinned,)))
        self.assertEqual(dec2.action, "defend_back_off")
        self.assertEqual(dec2.fault_tag, "pin-reset")

        # After reset_s elapses and pin timer clears, defender re-engages
        opp_clear = PeerObservation("R1", "RED", False, (1.0, 0.0), (0.0, 0.0), 2, "deliver", Route("reachable", 1.8, 0.5), True, 0.0, 3.0)
        _, dec3 = step_role_ai(pol, st, WorldObservation(8.5, 2.0, "TELEOP", True, True, 96.5, (), 1, False, (), self_id="B2", alliance="BLUE", pose_xy=(-0.6, 0.0), peers=(opp_clear,)))
        self.assertEqual(dec3.action, "intercept_peer")

    def test_source_denier_guards_zone_and_backs_off_illegal_area(self):
        """Catches source_denier entering an opponent protected zone instead of backing off."""
        pol = load_role_policy(
            {
                "format": 1,
                "label": "denier",
                "behaviors": [{"module": "source_denier", "priority": 4.0, "params": {"guard_xy": [-1.5, 0.0], "engage_radius_m": 2.5}}],
            },
            native_areas=set(),
            capabilities={"drive"},
        )
        opp_illegal = PeerObservation("R1", "RED", False, (-2.0, 0.0), (0.0, 0.0), 0, "collect", Route("reachable", 1.2, 0.3), False, 0.0, 3.0)
        _, dec = step_role_ai(pol, RoleState(), WorldObservation(12.0, 1.0, "TELEOP", True, True, 88.0, (), 1, False, (), self_id="B2", alliance="BLUE", pose_xy=(-1.0, 0.0), peers=(opp_illegal,)))
        self.assertEqual(dec.action, "defend_back_off")
        self.assertEqual(dec.reason, "illegal_defense_zone")


class DriverProfileTests(unittest.TestCase):
    def test_presets_and_custom_overrides_validate_and_reject_invalid_bounds(self):
        """Catches broken driver profile preset loading or silent acceptance of out-of-range probabilities."""
        for name in ("elite", "veteran", "rookie", "erratic"):
            prof = load_driver_profile(name)
            self.assertEqual(prof.id, name)
        custom = load_driver_profile({"format": 1, "base": "rookie", "id": "lane_hog", "corridor_yield": 0.05})
        self.assertEqual(custom.id, "lane_hog")
        self.assertAlmostEqual(custom.corridor_yield, 0.05)
        self.assertAlmostEqual(custom.reaction_delay_s, PRESET_DRIVERS["rookie"].reaction_delay_s)

        # Failing controls
        with self.assertRaises(ValueError):
            load_driver_profile("unknown_preset")
        with self.assertRaises(ValueError):
            load_driver_profile({"format": 1, "hesitation_prob": 1.5})

    def test_erratic_drivers_produce_double_commits_and_hesitations_vs_elite_zero(self):
        """Catches DriverProfile failing to inject realistic double-commits and mode-switch hesitations."""
        with tempfile.TemporaryDirectory() as tmp:
            season, field = _yard_field(Path(tmp))
            stock = tuple(StockSeed(f"o{i}", "piece.orb", (1.6 + 0.15 * i, 0.0, 0.08), "zone.yard blue 1") for i in range(1, 5))
            target_b = ScoringTargetSpec("BLUE", "thing.target-mouth blue 1", (3.5, 0.0, 1.35), (1.5, 0.0), return_x_m=1.7)
            idle_red = load_role_policy(
                {"format": 1, "label": "idle", "behaviors": [{"module": "corridor_warden", "priority": 1.0}]},
                native_areas=set(), capabilities={"drive"},
            )

            def _run(drv: DriverProfile):
                sc = ConceptMatchScenario(
                    id=f"drv-{drv.id}", title="Driver test", scope="test",
                    robots=(
                        RobotEntry("B1", "BLUE", 1, _bot("b1"), _scorer_policy(), (1.0, -0.5), 0.0, driver=drv),
                        RobotEntry("B2", "BLUE", 2, _bot("b2"), _scorer_policy(), (1.0, 0.5), 0.0, driver=drv),
                        RobotEntry("R1", "RED", 1, _bot("r1"), idle_red, (-2.5, -1.5), 0.0),
                        RobotEntry("R2", "RED", 2, _bot("r2"), idle_red, (-2.5, 1.5), 0.0),
                    ),
                    stock=stock, piece_radius_m=0.075, piece_mass_kg=0.22, graph=_graph(),
                    scoring_targets={"BLUE": target_b}, field_seed=7,
                )
                return run_kinematic_concept_match(season, field, sc, seconds=18.0)

            elite_res = _run(PRESET_DRIVERS["elite"])
            erratic_res = _run(PRESET_DRIVERS["erratic"])
            elite_dc = sum(b["doubleCommits"] for k, b in elite_res["summary"]["timeBuckets"].items() if k.startswith("B"))
            elite_hes = sum(b["hesitations"] for k, b in elite_res["summary"]["timeBuckets"].items() if k.startswith("B"))
            erratic_dc = sum(b["doubleCommits"] for k, b in erratic_res["summary"]["timeBuckets"].items() if k.startswith("B"))
            erratic_hes = sum(b["hesitations"] for k, b in erratic_res["summary"]["timeBuckets"].items() if k.startswith("B"))
            self.assertEqual(elite_dc, 0)
            self.assertEqual(elite_hes, 0)
            self.assertGreater(erratic_dc, 0)
            self.assertGreater(erratic_hes, 0)

    def test_low_corridor_yield_refuses_single_file_slowdown(self):
        """Catches traffic steering ignoring AgentState.corridor_yield in narrow corridors."""
        nb = AgentState("B2", 1.24, 0.0, -1.0, 0.0, priority=0)
        polite = AgentState("B1", 0.0, 0.0, 1.0, 0.0, priority=0, corridor_yield=1.0)
        hog = AgentState("B1", 0.0, 0.0, 1.0, 0.0, priority=0, corridor_yield=0.05)
        v_polite, _, _ = steer_around_traffic(polite, (1.0, 0.0), 3.0, [nb], (), (-8, 8, -4, 4), 1.0, StuckState(), in_narrow_corridor=True)
        v_hog, _, _ = steer_around_traffic(hog, (1.0, 0.0), 3.0, [nb], (), (-8, 8, -4, 4), 1.0, StuckState(), in_narrow_corridor=True)
        self.assertGreater(v_hog[0], v_polite[0])


class CustomBehaviorEscapeHatchTests(unittest.TestCase):
    _BANKER_SRC = '''"""Invented custom behavior that banks pieces until the window opens."""
import math

def decide(obs, params, memory):
    memory["ticks"] = int(memory.get("ticks", 0)) + 1
    hold_xy = tuple(params.get("hold_xy", (1.2, 0.3)))
    if len(obs.held) >= int(params.get("min_bank", 1)):
        if obs.score_target is not None and obs.score_target.window_open:
            if obs.score_target.ready:
                return {"action": "deliver", "goal_id": obs.score_target.target_id, "reason": "bank_release", "signal_out": ("banked", False)}
            return {"action": "drive_to_score", "goal_id": obs.score_target.target_id, "reason": "bank_approach"}
        d = math.hypot(obs.pose_xy[0] - hold_xy[0], obs.pose_xy[1] - hold_xy[1])
        if d > 0.35:
            return {"action": "drive_to_point", "goal_id": "bank_line", "target_xy": hold_xy, "reason": "moving_to_bank_line", "signal_out": ("banked", True)}
        return {"action": "stop", "outcome": "waiting", "reason": "holding_banked_stock", "signal_out": ("banked", True)}
    return None
'''

    def _policy_dict(self, rel_file: str = "custom_behaviors/window_banker.py", reason: str | None = None, limits: str | None = None, caps=("drive", "output")):
        return {
            "format": 1,
            "label": "custom-banker",
            "stock_selector": {"module": "nearest", "areas": {"zone.yard blue 1": {"priority": 2.0, "max_route_m": 12.0}}},
            "custom": {
                "window_banker": {
                    "file": rel_file,
                    "capabilities": list(caps),
                    "reason": reason if reason is not None else "Stages collected pieces at a custom line and publishes an alliance signal until the scoring window opens.",
                    "limits": limits if limits is not None else "Assumes a single scoring target and does not evade defenders while holding at the bank coordinate.",
                }
            },
            "behaviors": [
                {"module": "custom:window_banker", "priority": 4.0, "params": {"min_bank": 1, "hold_xy": [1.3, 0.2]}},
                {"module": "collect_stock", "priority": 2.0, "params": {"fill_target": 2}},
            ],
        }

    def test_custom_behavior_runs_deterministically_in_kinematic_and_mujoco_with_provenance(self):
        """Catches custom behavior execution failure, non-determinism, or missing SHA-256 provenance."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cb_dir = root / "custom_behaviors"
            cb_dir.mkdir()
            (cb_dir / "window_banker.py").write_text(self._BANKER_SRC, encoding="utf-8")
            pol = load_role_policy(self._policy_dict(), native_areas={"zone.yard blue 1"}, capabilities={"drive", "intake", "output"}, base_dir=root)
            season, field = _yard_field(root)
            stock = tuple(StockSeed(f"o{i}", "piece.orb", (1.6 + 0.25 * i, 0.0, 0.08), "zone.yard blue 1") for i in range(1, 5))
            target = ScoringTargetSpec("BLUE", "thing.goal-mouth blue 1", (3.5, 0.0, 1.35), (1.5, 0.0), return_x_m=1.7)
            sc = ConceptMatchScenario(
                id="custom-banker", title="Custom banker", scope="solo",
                robots=(RobotEntry("B1", "BLUE", 1, _bot("b1"), pol, (1.2, 0.0), 0.0),),
                stock=stock, piece_radius_m=0.075, piece_mass_kg=0.22, graph=_graph(),
                scoring_targets={"BLUE": target}, field_seed=11,
            )
            r1 = run_kinematic_concept_match(season, field, sc, seconds=10.0)
            r2 = run_kinematic_concept_match(season, field, sc, seconds=10.0)
            self.assertEqual(r1["aiFrames"], r2["aiFrames"])
            prov = r1["summary"]["customBehaviors"]
            self.assertEqual(len(prov), 1)
            self.assertEqual(prov[0]["name"], "window_banker")
            self.assertEqual(len(prov[0]["sha256"]), 64)
            self.assertEqual(prov[0]["usedBy"], ["B1"])
            self.assertTrue(any(f["robots"]["B1"]["module"] == "custom:window_banker" for f in r1["aiFrames"]))

            if _mujoco_available():
                mj_res = run_mujoco_concept_match(season, field, sc, seconds=6.0)
                self.assertEqual(len(mj_res["summary"]["customBehaviors"]), 1)
                self.assertEqual(mj_res["summary"]["customBehaviors"][0]["sha256"], prov[0]["sha256"])

    def test_custom_behavior_failing_controls_reject_unsafe_code_and_missing_metadata(self):
        """Catches AST sandbox bypass, path traversal, short reason/limits, or capability overreach."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cb_dir = root / "custom_behaviors"
            cb_dir.mkdir()

            # 1. Forbidden import (os)
            (cb_dir / "bad_import.py").write_text("import os\ndef decide(obs, params, memory):\n    return None\n", encoding="utf-8")
            with self.assertRaises(DesignError):
                load_role_policy(self._policy_dict("custom_behaviors/bad_import.py"), native_areas={"zone.yard blue 1"}, base_dir=root)

            # 2. Forbidden builtin (open)
            (cb_dir / "bad_builtin.py").write_text("def decide(obs, params, memory):\n    open('x')\n    return None\n", encoding="utf-8")
            with self.assertRaises(DesignError):
                load_role_policy(self._policy_dict("custom_behaviors/bad_builtin.py"), native_areas={"zone.yard blue 1"}, base_dir=root)

            # 3. Path traversal
            with self.assertRaises(DesignError):
                load_role_policy(self._policy_dict("../escape.py"), native_areas={"zone.yard blue 1"}, base_dir=root)

            # 4. Short reason / limits
            (cb_dir / "window_banker.py").write_text(self._BANKER_SRC, encoding="utf-8")
            with self.assertRaises(DesignError):
                load_role_policy(self._policy_dict(reason="too short"), native_areas={"zone.yard blue 1"}, base_dir=root)
            with self.assertRaises(DesignError):
                load_role_policy(self._policy_dict(limits="too short"), native_areas={"zone.yard blue 1"}, base_dir=root)

            # 5. Missing capability on robot
            with self.assertRaises(DesignError):
                load_role_policy(self._policy_dict(caps=("drive", "climber")), native_areas={"zone.yard blue 1"}, capabilities={"drive", "intake", "output"}, base_dir=root)

            # 6. Wall-time guard
            (cb_dir / "slow.py").write_text(
                "def decide(obs, params, memory):\n    s = 0\n    for i in range(4_000_000):\n        s += i\n    return None\n",
                encoding="utf-8",
            )
            slow_pol = load_role_policy(self._policy_dict("custom_behaviors/slow.py"), native_areas={"zone.yard blue 1"}, base_dir=root)
            with self.assertRaises(DesignError):
                step_role_ai(slow_pol, RoleState(), WorldObservation(1.0, 0.0, "TELEOP", True, True, 99.0, (), 2, False, ()))
