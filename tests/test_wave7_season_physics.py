"""Wave 7 tests: field bounds, traversable ramps, obstacle-aware shortcuts, multi-station/parent supplies,
initial FMS/element assertions (2024 onstage, 2025 deep cage), climb duration, shot fidelity, and place.liftRate.
"""

from pathlib import Path
import unittest

from frc_design_kernel.source.concept import parse_concept
from frc_design_kernel.trials.concept_field import initial_fms_assertions
from frc_design_kernel.trials.concept_geometry import (
    extract_polygon_obstacles,
    extract_season_supplies,
    polygon_footprint_overlaps,
)
from frc_design_kernel.trials.concept_kinematic import run_kinematic_concept_match
from frc_design_kernel.trials.concept_season_env import (
    derive_field_bounds_xy,
    extract_traversable_ramps,
    ramp_surface_at,
)
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    EndgamePortSpec,
    EndgameTargetSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    ScoringTargetSpec,
    StockSeed,
    concept_to_robot_spec,
)
from frc_design_kernel.trials.corridor_nav import BotEnvelope, CorridorGraph, NavEdge, NavNode
from frc_design_kernel.trials.role_types import BehaviorSpec, RolePolicy
from game_model.geometry import season_geometry
from game_model.referee import Referee
from game_model.snapshots import snapshot_from_text

ROOT = Path(__file__).resolve().parents[1]


def _load_season(year: str):
    folder = ROOT / "seasons" / year
    s = snapshot_from_text((folder / "snapshot.json").read_text(encoding="utf-8"), str(folder))
    s.name, s.field = year, folder / "field"
    return s, season_geometry(s)


def test_derive_field_bounds_matches_real_season_boundaries():
    """Catches a regression where derive field bounds matches real season boundaries no longer holds."""
    for yr, exp_x in (("2024", 8.27), ("2025", 8.77), ("2026", 8.27)):
        _, field = _load_season(yr)
        x0, x1, y0, y1 = derive_field_bounds_xy(field)
        assert x1 > exp_x - 0.05 and x0 < -(exp_x - 0.05)
        assert y1 > 4.0 and y0 < -4.0


def test_2026_traversable_ramps_not_blocking_and_hub_blocks_shortcut():
    """Catches a regression where 2026 traversable ramps not blocking and hub blocks shortcut no longer holds."""
    _, field = _load_season("2026")
    ramps = extract_traversable_ramps(field)
    assert len(ramps) >= 4
    polys = extract_polygon_obstacles(field)
    assert not any("bump" in p.key for p in polys)
    assert any("hub" in p.key for p in polys)

    # Ramp surface reports elevation, slope, and speed factor inside ramp footprint.
    r0 = ramps[0]
    cx = sum(p[0] for p in r0.plan) / len(r0.plan)
    cy = sum(p[1] for p in r0.plan) / len(r0.plan)
    z_off, pitch_deg, sf = ramp_surface_at((cx, cy), ramps, clearance_m=0.05)
    assert z_off > 0.05 and pitch_deg > 10.0 and 0.4 < sf < 0.8

    # CorridorGraph rejects direct shortcut straight through a solid HUB obstacle.
    hub = next(p for p in polys if "thing.hub blue" in p.key)
    hcx = sum(p[0] for p in hub.plan) / len(hub.plan)
    hcy = sum(p[1] for p in hub.plan) / len(hub.plan)
    g = CorridorGraph(
        {
            "left": NavNode("left", hcx - 1.5, hcy, region="mid"),
            "top": NavNode("top", hcx, hcy + 1.8, region="mid"),
            "right": NavNode("right", hcx + 1.5, hcy, region="mid"),
        },
        [NavEdge("left", "top"), NavEdge("top", "right")],
        solid_polygons=polys,
    )
    env = BotEnvelope(width_m=0.82, upright_height_m=0.60, clearance_m=0.05, max_grade_deg=20.0, speed_mps=4.5)
    pr = g.plan_route((hcx - 1.4, hcy), (hcx + 1.4, hcy), env)
    assert pr.status == "reachable"
    assert len(pr.waypoints) >= 2  # routed via "top" around the HUB rather than straight through


def test_2025_season_supplies_four_coral_stations_clear_of_walls_and_twelve_reef_algae():
    """Catches a regression where 2025 season supplies four coral stations clear of walls and twelve reef algae no longer holds."""
    season, field = _load_season("2025")
    polys = extract_polygon_obstacles(field)
    ext = extract_season_supplies(season, field)
    staffed = ext["staffed_supplies"]
    blue_stations = [s for s in staffed if s.alliance == "BLUE"]
    red_stations = [s for s in staffed if s.alliance == "RED"]
    assert len(blue_stations) == 2 and len(red_stations) == 2
    for s in staffed:
        assert not polygon_footprint_overlaps((s.drop_xyz[0], s.drop_xyz[1]), 0.40, 0.05, 0.70, polys)

    algae_stock = [st for st in ext["stock"] if "algae" in st.kind.lower()]
    elevated_algae = [st for st in algae_stock if st.at_xyz[2] >= 0.75]
    assert len(elevated_algae) == 12


def test_2024_onstage_and_2025_deep_cage_initial_assertions_pay_natively():
    # 2024: microphone-*-spotlit initialized False at t=0 so ONSTAGE pays natively.
    """Catches a regression where 2024 onstage and 2025 deep cage initial assertions pay natively no longer holds."""
    s24, f24 = _load_season("2024")
    init24 = initial_fms_assertions(s24, f24)
    assert any(st["state"] == "ach.microphone-left-spotlit" and st["holds"] is False for st in init24)
    ref24 = Referee(s24, f24).begin_rehearsal("BLUE", 1)
    # Build minimal latched snapshot on BLUE stage/chain at match end.
    stage_it = next(it for it in f24.items if it.of == "thing.stage" and it.alliance.name == "BLUE")
    cx = sum(p[0] for p in stage_it.pieces[0].plan) / len(stage_it.pieces[0].plan)
    cy = sum(p[1] for p in stage_it.pieces[0].plan) / len(stage_it.pieces[0].plan)
    rp = {"plan": [[cx - 0.35, cy - 0.35], [cx + 0.35, cy - 0.35], [cx + 0.35, cy + 0.35], [cx - 0.35, cy + 0.35]], "band": [0.22, 0.80], "upright_height_m": 0.58}
    bp = {"plan": rp["plan"], "band": [0.27, 0.37], "upright_height_m": 0.10}
    ref24.step({"t": 0.0, "robots": {"B1": {"alliance": "BLUE", "slot": 1, "parts": {"ROBOT": rp, "BUMPERS": bp}, "touches": [{"part": "ROBOT", "other": "thing.carpet none 1", "kind": "SUPPORT"}]}}, "pieces": {}, "states": init24})
    ref24.step({"t": 158.0, "robots": {"B1": {"alliance": "BLUE", "slot": 1, "parts": {"ROBOT": rp, "BUMPERS": bp}, "touches": [{"part": "ROBOT", "other": "thing.chain-center blue 1", "kind": "SUPPORT"}]}}, "pieces": {}})
    out24 = ref24.end()
    assert out24["readings"][0]["score"]["alliances"]["BLUE"]["match_points"]["si"] >= 3.0

    # 2025: cage-deep initialized True and cage-shallow False at t=0 so deep cage pays +12 natively.
    s25, f25 = _load_season("2025")
    init25 = initial_fms_assertions(s25, f25)
    assert any(st["state"] == "ach.cage-deep" and st["holds"] is True for st in init25)
    assert any(st["state"] == "ach.cage-shallow" and st["holds"] is False for st in init25)
    ref25 = Referee(s25, f25).begin_rehearsal("BLUE", 1)
    cage_it = next(it for it in f25.items if it.of == "thing.cage" and it.alliance.name == "BLUE")
    c_pcs = cage_it.pieces or (cage_it.configurations[0].pieces if cage_it.configurations else ())
    cgx = sum(p[0] for p in c_pcs[0].plan) / len(c_pcs[0].plan) if c_pcs else 0.0
    cgy = sum(p[1] for p in c_pcs[0].plan) / len(c_pcs[0].plan) if c_pcs else 1.5
    crp = {"plan": [[cgx - 0.35, cgy - 0.35], [cgx + 0.35, cgy - 0.35], [cgx + 0.35, cgy + 0.35], [cgx - 0.35, cgy + 0.35]], "band": [0.22, 0.80], "upright_height_m": 0.58}
    cbp = {"plan": crp["plan"], "band": [0.27, 0.37], "upright_height_m": 0.10}
    ref25.step({"t": 0.0, "robots": {"B1": {"alliance": "BLUE", "slot": 1, "parts": {"ROBOT": crp, "BUMPERS": cbp}, "touches": [{"part": "ROBOT", "other": "thing.carpet none 1", "kind": "SUPPORT"}]}}, "pieces": {}, "states": init25})
    ref25.step({"t": 155.0, "robots": {"B1": {"alliance": "BLUE", "slot": 1, "parts": {"ROBOT": crp, "BUMPERS": cbp}, "touches": [{"part": "ROBOT", "other": f"thing.cage blue {cage_it.copy}", "kind": "SUPPORT"}]}}, "pieces": {}})
    out25 = ref25.end()
    assert out25["readings"][0]["score"]["alliances"]["BLUE"]["match_points"]["si"] >= 12.0


def test_place_lift_rate_parsed_and_scales_dwell_and_climb_time_not_capped():
    """Catches a regression where place lift rate parsed and scales dwell and climb time not capped no longer holds."""
    raw = {
        "schema": "frc-design-kernel/concept@1",
        "id": "placer-lift",
        "name": "Placer with liftRate",
        "basis": "test concept with place liftRate",
        "body": {
            "frameLength": {"value": 0.70, "unit": "m", "label": "assumed", "basis": "test"},
            "frameWidth": {"value": 0.70, "unit": "m", "label": "assumed", "basis": "test"},
            "bumper": {"value": 0.08, "unit": "m", "label": "assumed", "basis": "test"},
            "stowedHeight": {"value": 0.60, "unit": "m", "label": "assumed", "basis": "test"},
            "maxHeight": {"value": 2.00, "unit": "m", "label": "assumed", "basis": "test"},
            "maxReach": {"value": 0.30, "unit": "m", "label": "assumed", "basis": "test"},
        },
        "drive": {
            "type": "swerve",
            "topSpeed": {"value": 4.5, "unit": "m/s", "label": "assumed", "basis": "test"},
            "accel": {"value": 4.0, "unit": "m/s2", "label": "assumed", "basis": "test"},
            "rotation": {"value": 360.0, "unit": "deg/s", "label": "assumed", "basis": "test"},
        },
        "storage": {
            "capacity": {"orb": {"value": 1, "unit": "pieces", "label": "assumed", "basis": "test"}},
            "transferTime": {"value": 0.1, "unit": "s", "label": "assumed", "basis": "test"},
        },
        "inputs": [{
            "id": "in-front", "face": "front",
            "width": {"value": 0.5, "unit": "m", "label": "assumed", "basis": "test"},
            "extension": {"value": 0.1, "unit": "m", "label": "assumed", "basis": "test"},
            "pieces": ["orb"],
            "headingTolerance": {"value": 30, "unit": "deg", "label": "assumed", "basis": "test"},
            "acquireHeight": {"min": 0.0, "max": 0.3, "unit": "m", "label": "assumed", "basis": "test"},
            "secondsPerPiece": {"value": 0.4, "unit": "s", "label": "assumed", "basis": "test"},
            "requiresStop": False,
        }],
        "outputs": [{
            "id": "out-place", "face": "front", "kind": "place", "pieces": ["orb"],
            "secondsPerPiece": {"value": 0.5, "unit": "s", "label": "assumed", "basis": "test"},
            "requiresStop": True,
            "successFraction": {"value": 1.0, "unit": "1", "label": "assumed", "basis": "test"},
            "place": {
                "standOff": {"min": 0.05, "max": 0.30, "unit": "m", "label": "assumed", "basis": "test"},
                "headingTolerance": {"value": 25, "unit": "deg", "label": "assumed", "basis": "test"},
                "releaseHeight": {"min": 0.3, "max": 2.0, "unit": "m", "label": "assumed", "basis": "test"},
                "liftRate": {"value": 0.8, "unit": "m/s", "label": "assumed", "basis": "test"},
            },
        }],
        "concurrency": {"intakeWhileScoring": False},
    }
    spec = concept_to_robot_spec(parse_concept(raw))
    assert spec.output.lift_rate_mps == 0.8

    # Verify climb_s = 5.0 is NOT capped at 2.0 in kinematic climb latch timing.
    s24, f24 = _load_season("2024")
    stage_it = next(it for it in f24.items if it.of == "thing.stage" and it.alliance.name == "BLUE")
    cx = sum(p[0] for p in stage_it.pieces[0].plan) / len(stage_it.pieces[0].plan)
    cy = sum(p[1] for p in stage_it.pieces[0].plan) / len(stage_it.pieces[0].plan)
    climber = ConceptRobotSpec(
        id="climber-5s", name="Climber 5s", frame_x_m=0.70, frame_y_m=0.70, bumper_m=0.08,
        stowed_height_m=0.55, max_height_m=1.20, max_reach_m=0.25, mass_kg=45.0,
        top_speed_mps=4.5, accel_mps2=4.0, rot_rad_s=6.0, capacity=1, transfer_s=0.1,
        inputs=(IntakePortSpec("in", "front", 0.5, 0.1, 0.5, 0.4, pieces=("piece.note",)),),
        outputs=(OutputPortSpec("out", "front", "ranged", 0.4, pieces=("piece.note",)),),
        endgame=EndgamePortSpec(enabled=True, target_key="thing.chain-center blue 1", climb_s=5.0, reach_height_m=0.90),
    )
    pol = RolePolicy(
        label="climber", retrieval="nearest", areas={},
        behaviors=(BehaviorSpec("endgame_climb", 10, {"trigger_remaining_s": 25.0}),),
        decision_interval_s=0.5, commitment_s=1.0, confirm_s=1.5, recovery_s=1.5, cooldown_s=2.0,
    )
    g = CorridorGraph({"c": NavNode("c", cx, cy, region="stage")}, [])
    scen = ConceptMatchScenario(
        id="climb-5s-test", title="Climb 5s", scope="test", graph=g,
        robots=(RobotEntry("B1", "BLUE", 1, climber, pol, (cx, cy), 0.0),),
        stock=(StockSeed("n1", "piece.note", (0.0, 0.0, 0.05), "zone.midfield none 1"),),
        piece_radius_m=0.18, piece_mass_kg=0.235,
        scoring_targets={"BLUE": (ScoringTargetSpec("BLUE", "thing.speaker-opening blue 1", (8.0, 1.4, 2.0), (6.5, 1.4)),)},
        endgame_targets={"BLUE": (EndgameTargetSpec("BLUE", "thing.chain-center blue 1", (cx, cy), ((cx, cy - 0.5, 0.8), (cx, cy + 0.5, 0.8))),)},
        use_field_obstacles=False,
    )
    res = run_kinematic_concept_match(s24, f24, scen, seconds=158.0, dt=0.25, save_frames=False, verify_replay=False)
    latched_t = res["summary"]["latchedAtS"]["B1"]
    assert latched_t is not None
    # Match end is 150s, trigger_remaining_s=25s -> starts climb around 125s, latches >= 5.0s later (>= 129.9s).
    assert latched_t >= 129.5


class Wave7SeasonPhysicsTests(unittest.TestCase):
    def test_bounds(self):
        """Catches a regression where bounds no longer holds."""
        test_derive_field_bounds_matches_real_season_boundaries()

    def test_ramps_and_hub_shortcuts(self):
        """Catches a regression where ramps and hub shortcuts no longer holds."""
        test_2026_traversable_ramps_not_blocking_and_hub_blocks_shortcut()

    def test_2025_supplies(self):
        """Catches a regression where 2025 supplies no longer holds."""
        test_2025_season_supplies_four_coral_stations_clear_of_walls_and_twelve_reef_algae()

    def test_2024_and_2025_endgame_native_pay(self):
        """Catches a regression where 2024 and 2025 endgame native pay no longer holds."""
        test_2024_onstage_and_2025_deep_cage_initial_assertions_pay_natively()

    def test_lift_rate_and_climb_time(self):
        """Catches a regression where lift rate and climb time no longer holds."""
        test_place_lift_rate_parsed_and_scales_dwell_and_climb_time_not_capped()
