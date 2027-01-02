"""MJCF XML generation and 3D context setup helpers for ``concept_mujoco``."""

from __future__ import annotations

from dataclasses import replace
from math import degrees
import random
from xml.etree.ElementTree import Element, SubElement, tostring

from .balance_ownership import BalanceOwnershipTracker
from .concept_drive import append_drivetrain_xml, exclude_drivetrain_contacts
from .concept_endgame import apply_endgame_rung_collision_masks, discover_park_platforms, resolve_start_platform_for_pose
from .concept_field import FmsStoreTracker, PlacementLedger, cached_area_classifier, cached_static_field_geometry, resolve_piece_specs
from .concept_geometry import add_field_and_stock_xml
from .concept_hopper import DEFAULT_PIECE_RADIUS_M, climber_mast_box_m, compute_concept_hopper_bounds, hopper_panel_specs
from .concept_mujoco_ports import WHEEL_RADIUS, ConceptPortDriver, OpeningPassageWatcher
from .concept_mujoco_watcher import init_3d_human_context
from .concept_season_env import hydrate_scoring_target_openings, resolve_prematch_endgame_setup
from .concept_spec import GRAVITY, ConceptMatchScenario, RobotEntry, TimeBuckets, face_normal
from .concept_stations import extract_human_mannequins
from .driver_profile import DriverRuntime
from .role_types import RoleState
from .traffic import StuckState


def _vec(values) -> str:
    return " ".join(f"{float(v):.6g}" for v in values)


def _entry_has_shot_blocker(entry: RobotEntry) -> bool:
    pol = getattr(entry, "policy", None)
    behaviors = getattr(pol, "behaviors", ()) or ()
    return any(b.module == "shot_blocker" for b in behaviors) and entry.spec.max_height_m > entry.spec.stowed_height_m + 0.05


def _append_ports_and_drive(unit, motors, entry: RobotEntry, top_local: float, clr_local: float = 0.035) -> None:
    name, spec = entry.id, entry.spec
    fx, fy = spec.frame_x_m, spec.frame_y_m
    for idx, inp in enumerate(spec.inputs):
        nx, ny = face_normal(inp.face)
        in_w = min(inp.width_m, fy - 0.04 if abs(nx) > 0.5 else fx - 0.04)
        suf = "" if idx == 0 else f"_{idx}"
        is_under = getattr(inp, "mount", "over-bumper") == "under-bumper"
        max_ext = 0.0 if is_under else max(0.01, inp.extension_m)
        in_z = max(0.03, clr_local) if is_under else 0.12
        in_col = "0" if is_under else "3"
        ib = SubElement(unit, "body", name=f"{name}_intake{suf}", pos=_vec((nx * (fx / 2.0 - 0.0395), ny * (fy / 2.0 - 0.0395), in_z)))
        SubElement(ib, "joint", name=f"{name}_intake_ext{suf}", type="slide", axis=_vec((nx, ny, 0.0)),
                   limited="true", range=_vec((0.0, max(0.01, max_ext))), damping="22", armature="0.02")
        SubElement(ib, "geom", name=f"{name}_intake_box{suf}", type="capsule", euler=("90 0 0" if abs(nx) > 0.5 else "0 90 0"),
                   pos="0 0 0.005", size=_vec((0.042, max(0.03, in_w / 2.0 - 0.042))), mass="0.55", contype=in_col, conaffinity=in_col)
        SubElement(motors, "position", name=f"{name}_intake_act{suf}", joint=f"{name}_intake_ext{suf}",
                   kp="500", kv="28", ctrllimited="true", ctrlrange=_vec((0.0, max(0.01, max_ext))), forcelimited="true", forcerange="-220 220")
    onx, ony = face_normal(spec.output.face)
    shoot_z = min(top_local - 0.035, max(0.24, spec.output.release_height_m - WHEEL_RADIUS - 0.05))
    if spec.output.has_turret:
        tb = SubElement(unit, "body", name=f"{name}_turret", pos=_vec((0.0, 0.0, shoot_z)))
        SubElement(tb, "joint", name=f"{name}_turret_yaw", type="hinge", axis="0 0 1", limited="true",
                   range=_vec((degrees(spec.output.turret_min_rad), degrees(spec.output.turret_max_rad))), damping="1.4", armature="0.02")
        SubElement(tb, "geom", name=f"{name}_shooter", type="box", pos=_vec((onx * 0.08, ony * 0.08, 0.0)), size="0.11 0.10 0.052", mass="0.65", contype="0", conaffinity="0")
        SubElement(motors, "position", name=f"{name}_turret_act", joint=f"{name}_turret_yaw", kp="85", kv="4.5",
                   ctrllimited="true", ctrlrange=_vec((spec.output.turret_min_rad, spec.output.turret_max_rad)), forcelimited="true", forcerange="-45 45")
    else:
        SubElement(unit, "geom", name=f"{name}_shooter", type="box",
                   pos=_vec((onx * (fx / 2.0 - 0.09), ony * (fy / 2.0 - 0.09), shoot_z)), size="0.08 0.11 0.055", mass="0.45", contype="0", conaffinity="0")
    if spec.endgame.enabled:
        mast_info = climber_mast_box_m(spec)
        mx, my, mast_z = mast_info["mastPosLocalM"]
        reach_max = round(float(mast_info["reachTravelM"]) + 0.04, 4)
        max_lift_up = max(0.0, min(spec.max_height_m, spec.endgame.reach_height_m) - min(spec.stowed_height_m, mast_z + WHEEL_RADIUS + 0.020))
        lift_rng = _vec((-0.45, round(max_lift_up, 4)))
        mast = SubElement(unit, "body", name=f"{name}_mast", pos=_vec((mx, my, mast_z)))
        SubElement(mast, "joint", name=f"{name}_lift", type="slide", axis="0 0 1", range=lift_rng, damping="80", armature="0.10", limited="true")
        SubElement(mast, "inertial", pos="0 0 0", mass="1.8", diaginertia="0.012 0.015 0.018")
        hook = SubElement(mast, "body", name=f"{name}_hook", pos="0 0 0")
        SubElement(hook, "joint", name=f"{name}_reach", type="slide", axis="1 0 0", range=_vec((0.0, reach_max)), damping="28", armature="0.035", limited="true")
        SubElement(hook, "geom", type="box", name=f"{name}_hookpad", pos="0.010 0 0.012", size="0.068 0.14 0.008", mass="0.30", contype="0", conaffinity="0")
        SubElement(hook, "geom", type="box", name=f"{name}_hooklip", pos="0.069 0 -0.010", size="0.009 0.14 0.020", mass="0.12", contype="0", conaffinity="0")
        SubElement(motors, "position", name=f"{name}_lift_act", joint=f"{name}_lift", kp="18000", kv="160", ctrllimited="true", ctrlrange=lift_rng, forcelimited="true", forcerange="-4200 4200")
        SubElement(motors, "position", name=f"{name}_reach_act", joint=f"{name}_reach", kp="9000", kv="90", ctrllimited="true", ctrlrange=_vec((0.0, reach_max)), forcelimited="true", forcerange="-2400 2400")
    if _entry_has_shot_blocker(entry):
        b_travel = round(max(0.05, spec.max_height_m - spec.stowed_height_m), 4)
        bm_z = max(0.12, top_local - 0.12)
        b_body = SubElement(unit, "body", name=f"{name}_blocker_mast", pos=_vec((0.0, 0.0, bm_z)))
        SubElement(b_body, "joint", name=f"{name}_blocker_lift", type="slide", axis="0 0 1",
                   range=_vec((0.0, b_travel)), damping="45", armature="0.02", limited="true")
        SubElement(b_body, "geom", name=f"{name}_blocker_plate", type="box", pos="0 0 0",
                   size=_vec((0.03, max(0.18, 0.42 * fy), 0.12)), mass="0.45", contype="0", conaffinity="0")
        SubElement(motors, "position", name=f"{name}_blocker_act", joint=f"{name}_blocker_lift",
                   kp="6000", kv="120", ctrllimited="true", ctrlrange=_vec((0.0, b_travel)), forcelimited="true", forcerange="-1800 1800")
    append_drivetrain_xml(unit, motors, entry, WHEEL_RADIUS)


def _piece_half_height(pdim) -> float:
    if pdim.shape in ("ring", "cylinder", "cone", "cube"):
        return max(0.015, 0.5 * float(pdim.height_m))
    return max(0.01, float(pdim.radius_m))


def _robot_piece_kinds(entry: RobotEntry) -> set[str]:
    kinds: set[str] = set()
    for port in (*entry.spec.inputs, *entry.spec.outputs):
        for k in getattr(port, "piece_kinds", ()) or ():
            if k:
                kinds.add(str(k).lower())
    return kinds


def _resolved_piece_extents(
    p_specs: dict, default_radius_m: float, *, piece_kinds=None, all_stock=None,
) -> tuple[float, float]:
    """Resolve horizontal radius and vertical half-height (m) from ``p_specs`` for the handled piece kinds."""
    if not p_specs:
        r = max(0.01, float(default_radius_m))
        return r, r
    matched = []
    if piece_kinds:
        wanted = {str(k).lower() for k in piece_kinds if k}
        matched = [
            pd for pid, pd in p_specs.items()
            if pid.lower() in wanted or pid.lower().split(".")[-1] in wanted
        ]
    if not matched and all_stock:
        stock_kinds = {str(s.kind) for s in all_stock if getattr(s, "kind", None)}
        matched = [p_specs[k] for k in stock_kinds if k in p_specs]
    if not matched:
        matched = list(p_specs.values())
    r_m = max(float(pd.radius_m) for pd in matched)
    hz_m = max(_piece_half_height(pd) for pd in matched)
    return r_m, hz_m


def add_concept_bot_xml(
    world, motors, xml, entry: RobotEntry, *,
    piece_radius_m: float = DEFAULT_PIECE_RADIUS_M,
    piece_half_height_m: float | None = None,
    start_z_m: float = 0.0,
) -> None:
    """Append 3D chassis, bumpers, hopper, ports, climber, drivetrain modules and contact exclusions."""
    name, spec = entry.id, entry.spec
    fx, fy, bm = spec.frame_x_m, spec.frame_y_m, spec.bumper_m
    unit = SubElement(world, "body", name=name, pos=_vec((entry.start_xy[0], entry.start_xy[1], WHEEL_RADIUS + 0.0005 + float(start_z_m))), euler=_vec((0.0, 0.0, degrees(entry.start_yaw_rad))))
    SubElement(unit, "freejoint", name=f"{name}_free")
    clr_local = max(0.008, min(0.10, getattr(spec, "ground_clearance_m", 0.085) - WHEEL_RADIUS))
    chas_z = max(0.120, clr_local + 0.058)
    SubElement(unit, "geom", name=f"{name}_chassis", type="box", pos=_vec((0.0, 0.0, chas_z)), size=_vec((fx / 2.0, fy / 2.0, 0.058)), mass=f"{max(12.0, spec.mass_kg - 10.5):.3f}", contype="2", conaffinity="2")
    rb = min(0.045, max(0.025, bm / 2.0))
    span_y, span_x = max(0.04, fy / 2.0 + bm - rb), max(0.04, fx / 2.0 + bm - rb)
    for idx, sign in enumerate((-1.0, 1.0)):
        SubElement(unit, "geom", name=f"{name}_bumper{idx}_0", type="box", pos=_vec((sign * (fx / 2.0 + bm / 2.0), 0.0, clr_local + 0.025)), size=_vec((bm / 2.0, span_y, 0.025)), mass="0.325", contype="3", conaffinity="3")
        SubElement(unit, "geom", name=f"{name}_side{idx}_0", type="box", pos=_vec((0.0, sign * (fy / 2.0 + bm / 2.0), clr_local + 0.025)), size=_vec((span_x, bm / 2.0, 0.025)), mass="0.325", contype="3", conaffinity="3")
        bz = clr_local + 0.100 - rb
        SubElement(unit, "geom", name=f"{name}_bumper{idx}_1", type="capsule", euler="90 0 0", pos=_vec((sign * (fx / 2.0 + bm - rb), 0.0, bz)), size=_vec((rb, span_y)), mass="0.325", contype="3", conaffinity="3")
        SubElement(unit, "geom", name=f"{name}_side{idx}_1", type="capsule", euler="0 90 0", pos=_vec((0.0, sign * (fy / 2.0 + bm - rb), bz)), size=_vec((rb, span_x)), mass="0.325", contype="3", conaffinity="3")
    top_local = max(0.24, spec.stowed_height_m - WHEEL_RADIUS - 0.0005)
    for suf, p_pos, p_size in hopper_panel_specs(
        spec, z_offset_m=-(WHEEL_RADIUS + 0.0005), piece_radius_m=piece_radius_m, piece_half_height_m=piece_half_height_m,
    ):
        SubElement(unit, "geom", name=f"{name}_{suf}", type="box", pos=_vec(p_pos), size=_vec(p_size), mass="0.20", contype="0", conaffinity="1")
    _append_ports_and_drive(unit, motors, entry, top_local, clr_local)
    contact_el = xml.find("contact")
    if contact_el is None:
        contact_el = SubElement(xml, "contact")
    exclude_drivetrain_contacts(contact_el, entry)
    if spec.output.has_turret:
        SubElement(contact_el, "exclude", body1=name, body2=f"{name}_turret")
    if _entry_has_shot_blocker(entry):
        SubElement(contact_el, "exclude", body1=name, body2=f"{name}_blocker_mast")
    if spec.endgame.enabled:
        SubElement(contact_el, "exclude", body1=name, body2=f"{name}_mast")
        SubElement(contact_el, "exclude", body1=name, body2=f"{name}_hook")
        eq_el = xml.find("equality")
        if eq_el is None:
            eq_el = SubElement(xml, "equality")
        SubElement(eq_el, "connect", name=f"{name}_rung_snap", body1=f"{name}_hook", anchor="0.025 0 0.0", active="false", solref="0.018 1.2", solimp="0.97 0.995 0.002")
        SubElement(eq_el, "weld", name=f"{name}_rung_hold", body1="world", body2=name, active="false", solref="0.004 1.0", solimp="0.99 0.999 0.0001")


def build_concept_match_xml(field, scenario: ConceptMatchScenario, step_dt: float = 0.004, season=None, all_stock=None) -> str:
    """Build a complete 3D MuJoCo MJCF model from ``game_model`` field items and ``scenario``."""
    xml = Element("mujoco", model=scenario.id)
    SubElement(xml, "compiler", angle="degree")
    SubElement(xml, "option", timestep=f"{step_dt:.6g}", gravity=f"0 0 -{GRAVITY}", integrator="implicitfast")
    world, motors = SubElement(xml, "worldbody"), SubElement(xml, "actuator")
    p_specs = resolve_piece_specs(season, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.piece_specs) if season is not None else {}
    add_field_and_stock_xml(xml, world, field, scenario, p_specs, all_stock=all_stock)
    park_platforms = discover_park_platforms(season, field) if (season is not None and field is not None) else None
    for entry in scenario.robots:
        eff_r, eff_hz = _resolved_piece_extents(
            p_specs, scenario.piece_radius_m, piece_kinds=_robot_piece_kinds(entry), all_stock=all_stock or scenario.stock,
        )
        sp_hit = resolve_start_platform_for_pose(park_platforms, entry.alliance, entry.start_xy)
        add_concept_bot_xml(world, motors, xml, entry, piece_radius_m=eff_r, piece_half_height_m=eff_hz, start_z_m=(sp_hit[1] if sp_hit is not None else 0.0))
    return tostring(xml, encoding="unicode")


def extract_viewer_meshes(model, data) -> list[dict]:
    """Extract static and dynamic primitive geoms from a compiled MuJoCo model."""
    return [
        {"name": model.geom(g).name or f"geom_{g}", "body": model.body(int(model.geom_bodyid[g])).name or "world",
         "type": int(model.geom_type[g]), "size": [round(float(v), 4) for v in model.geom_size[g]],
         "pos": [round(float(v), 4) for v in data.geom_xpos[g]]}
        for g in range(model.ngeom) if int(model.geom_type[g]) != 0
    ]


def prepare_3d_scenario(season, field, scenario: ConceptMatchScenario) -> tuple[ConceptMatchScenario, dict]:
    """Hydrate scenario bounds, target openings, area classifier, and immutable static field cache."""
    static_geo = cached_static_field_geometry(
        season, field, bounds_xy=scenario.bounds_xy, use_field_obstacles=scenario.use_field_obstacles,
    )
    if field is not None and scenario.bounds_xy == (-8.0, 8.0, -3.8, 3.8):
        scenario = replace(scenario, bounds_xy=static_geo["bounds_xy"])
    if field is not None:
        scenario = hydrate_scoring_target_openings(field, scenario, season=season)
        scenario = resolve_prematch_endgame_setup(scenario, season, field)
    if scenario.area_classifier is None and field is not None:
        known_areas = (
            {a for r in scenario.robots for a in r.policy.areas}
            | {s.area for s in scenario.stock if s.area and "staging" not in s.area.split(" ", 1)[0].lower()}
            | {sup.area for sup in scenario.staffed_supplies if sup.area}
        )
        classifier = cached_area_classifier(field, candidate_areas=known_areas or None)
        if classifier is not None:
            scenario = replace(scenario, area_classifier=classifier)
    return scenario, static_geo


def init_3d_context(
    season, field, scenario: ConceptMatchScenario, model, all_stock, inactive_idx, supply_queues, *, static_geo: dict | None = None,
) -> tuple[dict, dict, list[int], dict[str, OpeningPassageWatcher]]:
    """Initialize MuJoCo drivers, watchers, placements, and per-match runtime state."""
    geo = static_geo or cached_static_field_geometry(
        season, field, bounds_xy=scenario.bounds_xy, use_field_obstacles=scenario.use_field_obstacles,
    )
    polygons = geo["polygons"]
    if polygons and not scenario.graph.solid_polygons:
        scenario.graph.solid_polygons = polygons
    obstacles = scenario.static_obstacles or geo["obstacles"]
    placements = PlacementLedger(season, field, scenario=scenario)
    for al in ("BLUE", "RED"):
        for tgt in scenario.alliance_scoring_targets(al):
            if tgt.mode == "place":
                placements.validate_support(tgt.support_key)
    launch_guards = geo["launch_guards"]
    stock_bids = [model.body(f"piece_{s.piece_id}").id for s in all_stock]
    stock_bodies = {bid: s.piece_id for bid, s in zip(stock_bids, all_stock)}
    stock_seeds = {bid: s for bid, s in zip(stock_bids, all_stock)}
    by_pid = {s.piece_id: bid for s, bid in zip(all_stock, stock_bids)}
    bid_to_idx = {bid: i for i, bid in enumerate(stock_bids)}
    for i in inactive_idx:
        gid = model.body_geomadr[stock_bids[i]]
        model.geom_contype[gid] = model.geom_conaffinity[gid] = 0
    p_specs = resolve_piece_specs(season, scenario.piece_radius_m, scenario.piece_mass_kg, scenario.piece_specs) if season is not None else {}
    boundary_xy = geo["boundary_xy"]
    watchers: dict[str, OpeningPassageWatcher] = {}
    for al in ("BLUE", "RED"):
        for tgt in scenario.alliance_scoring_targets(al):
            if tgt.opening_key and tgt.opening_key not in watchers:
                tgt_r, _ = _resolved_piece_extents(p_specs, scenario.piece_radius_m, piece_kinds=tgt.piece_kinds, all_stock=all_stock)
                watchers[tgt.opening_key] = OpeningPassageWatcher(
                    field, tgt.opening_key, tgt.sensor_key, tgt_r,
                    after_score=tgt.resolved_after_score, return_x_m=tgt.return_x_m,
                    return_y_band_m=tgt.return_y_band_m, alliance=al, seed=scenario.field_seed,
                    polygons=polygons, boundary=boundary_xy,
                )
    drivers = {}
    for e in scenario.robots:
        eff_r, eff_hz = _resolved_piece_extents(p_specs, scenario.piece_radius_m, piece_kinds=_robot_piece_kinds(e), all_stock=all_stock)
        drivers[e.id] = ConceptPortDriver(
            e, model, stock_bodies, watchers, eff_r, scenario.piece_mass_kg, scenario.field_seed,
            scenario.alliance_endgame_targets(e.alliance)[0].ends_xyz if scenario.alliance_endgame_targets(e.alliance) else None,
            stock_seeds=stock_seeds, placements=placements, launch_guards=launch_guards, polygons=polygons,
            rate_limits=scenario.rate_limits, piece_half_height_m=eff_hz,
        )
    for drv in drivers.values():
        drv.apply_preloads(model, by_pid, inactive_idx, bid_to_idx)
    ctx = {
        "drivers": drivers, "envelopes": {e.id: e.spec.to_envelope(held_count=len(drivers[e.id].held)) for e in scenario.robots},
        "ai_states": {e.id: RoleState() for e in scenario.robots}, "ai_decs": {e.id: None for e in scenario.robots},
        "driver_rt": {e.id: DriverRuntime() for e in scenario.robots}, "pin_timers": {}, "signals": {"BLUE": {}, "RED": {}},
        "paths": {e.id: [] for e in scenario.robots}, "stucks": {e.id: StuckState() for e in scenario.robots},
        "odo": {e.id: 0.0 for e in scenario.robots}, "prev_pos": {e.id: e.start_xy for e in scenario.robots},
        "replan": {e.id: False for e in scenario.robots}, "coords": {e.id: {} for e in scenario.robots},
        "prepared_obs": geo["prepared_obs"], "qc_samples": [], "last_qc_t": -1.0,
        "meta": {}, "scores": {"BLUE": 0.0, "RED": 0.0}, "peak_pitch": {e.id: 0.0 for e in scenario.robots},
        "cur_pitch": {e.id: 0.0 for e in scenario.robots}, "sustained_pitch_s": {e.id: 0.0 for e in scenario.robots},
        "peak_height": {e.id: e.spec.stowed_height_m for e in scenario.robots}, "peak_ext": {e.id: 0.0 for e in scenario.robots},
        "tracker": TimeBuckets([e.id for e in scenario.robots]), "all_stock": all_stock, "inactive_idx": inactive_idx,
        "rack_poses": {i: s.at_xyz for i, s in enumerate(all_stock) if i in inactive_idx and s.at_xyz[2] > 0.0},
        "supply_map": {s.supply_id: s for s in scenario.staffed_supplies},
        "human_carries": [], "human_walks": [], "tray_clears": [], "tray_history": {}, "worker_returns": {},
        "mannequins": extract_human_mannequins(season, field, scenario.robots) if field is not None else [],
        "supply_queues": supply_queues, "supply_next": {s.supply_id: 0.0 for s in scenario.staffed_supplies},
        "bid_to_idx": bid_to_idx, "obstacles": obstacles, "placements": placements, "launch_guards": launch_guards,
        "forbidden_zones": geo["forbidden_zones"], "ballistic_cache": {},
        "start_wall_targets": geo.get("start_wall_targets", {}),
        "last_snap_pieces": {}, "first_snap_sent": False, "piece_visibility_dirty": False,
        "fms_tracker": FmsStoreTracker(season, scenario.match_level, excluded_store_ids=(bt := BalanceOwnershipTracker(season, field)).managed_store_ids),
        "balance_tracker": bt, "park_platforms": discover_park_platforms(season, field),
        "rng": random.Random(scenario.field_seed),
    }
    init_3d_human_context(season, field, scenario, ctx)
    apply_endgame_rung_collision_masks(model, field, scenario)
    return ctx, stock_bodies, stock_bids, watchers
