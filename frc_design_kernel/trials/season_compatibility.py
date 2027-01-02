"""Season-neutral simulation engine capability and compatibility audit.

Checks a loaded ``game_model`` season (and optional field geometry) across 8 capability domains
against ``kinematic``, ``physics3d``, ``PlacementLedger``, and ``solo_audit`` without referencing
any specific season, game piece, structure, or team.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
import json
from math import hypot, isfinite
from pathlib import Path
import sys
from typing import Any

from game_model.answers import answers
from game_model.field import Game, Piece, Thing, Zone
from game_model.geometry import read_geometry
from game_model.installed import load_installed
from game_model.pieces import Supply
from game_model.quantities import Points, RankingPoints
from game_model.rules import InZone, Limit, Requirement
from game_model.scoring import Achievement, AnyOf, Award, CountAtLeast, InState, Measured, Observed, PointsAtLeast, unwrap
from game_model.snapshots import read_snapshot
from game_model.vocab import Actor, Alliance, Belonging, Measure, Stage, ThingKind

from .concept_collision import obb_overlaps_obstacles, prepare_polygon_obstacles
from .concept_endgame import EndgamePortSpec, discover_endgame_targets, discover_park_platforms
from .concept_endgame_dock import elevated_start_exit_xy
from .concept_field import FmsStoreTracker, PlacementLedger, extract_static_obstacles, resolve_piece_specs
from .concept_geometry import extract_polygon_obstacles, extract_season_supplies
from .concept_kinematic import run_kinematic_concept_match
from .concept_preloads import (
    _expand_piece_ids,
    _playable_robot_piece_ids,
    compute_thing_piece_capacities,
    discover_negative_piece_states,
    extract_robot_preload_options,
)
from .concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
)
from .corridor_compiler import compile_field_graph
from .placement_rules import _walk_scoring_refs, discover_placement_rule_graph, is_opening_period_award
from .role_types import AreaPolicy, BehaviorSpec, RolePolicy
from .solo_audit import estimate_expected_solo_score
from .solo_audit_scoring import resolve_phase_windows
from .spatial_oracle import discover_scoring_targets_from_field

SCHEMA = "frc-design-kernel/season-compatibility@1"
_RESULT_RP_IDS = frozenset({"award.win", "award.tie", "ach.win", "ach.tie"})


def _domain_result(status: str, findings: list[dict[str, str]], details: dict[str, Any]) -> dict[str, Any]:
    return {"status": status, "findings": findings, "details": details}


def _find_match_start_limits(season: Any) -> list[tuple[str, list[str]]]:
    playable = _playable_robot_piece_ids(season)
    out: list[tuple[str, list[str]]] = []
    for lim in season.of_type(Limit):
        when = tuple(getattr(lim, "when", ()) or ())
        if Stage.MATCH_START not in when or getattr(lim, "measure", None) is not Measure.COUNT:
            continue
        si = getattr(getattr(lim, "most", None), "si", None)
        if not (isinstance(si, (int, float)) or hasattr(si, "numerator")) or float(si) <= 0:
            continue
        pids = [p for p in _expand_piece_ids(unwrap(getattr(lim, "subject", None))) if not playable or p in playable]
        if pids:
            out.append((lim.id, pids))
    return out


def _check_piece_geometry(season: Any) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    playable = sorted(_playable_robot_piece_ids(season))
    specs = resolve_piece_specs(season)
    if not playable:
        findings.append({"code": "no_playable_pieces", "severity": "fail", "message": "Season declares no playable pieces."})
        return _domain_result("fail", findings, {"playablePieces": [], "resolvedCount": 0})
    bad: list[str] = []
    summary: dict[str, dict[str, Any]] = {}
    for pid in playable:
        dim = specs.get(pid)
        if dim is None or not (isfinite(dim.radius_m) and dim.radius_m > 0 and isfinite(dim.mass_kg) and dim.mass_kg > 0 and isfinite(dim.height_m) and dim.height_m > 0):
            bad.append(pid)
            findings.append({"code": "invalid_piece_geometry", "severity": "fail", "message": f"Piece '{pid}' lacks valid positive physical dimensions."})
        else:
            summary[pid] = {"radiusM": round(dim.radius_m, 4), "massKg": round(dim.mass_kg, 4), "heightM": round(dim.height_m, 4), "shape": dim.shape}
    return _domain_result("fail" if bad else "pass", findings, {"playablePieces": playable, "resolved": summary})


def _supply_is_mapped(sup: Supply, sup_res: dict[str, Any], playable: set[str], default_parents: set[str]) -> str | None:
    at = unwrap(sup.at)
    base = sup.id.split(".", 1)[-1]
    pids = [p for p in _expand_piece_ids(sup.piece) if not playable or p in playable]
    if not pids:
        return "non_playable"
    if getattr(at, "kind", None) is ThingKind.ROBOT or sup.whose is Belonging.EACH_ROBOT:
        opt_ids = {pid for pid, _ in sup_res.get("preload_options", ())}
        return "preload_options" if set(pids) <= opt_ids else None
    if isinstance(sup.piece, Thing) and sup.piece.kind is ThingKind.GROUPING and at.id in default_parents:
        return "covered_by_default_children"
    if any(base in s.piece_id for s in sup_res.get("stock", ())):
        return "stock"
    if any(base in s.supply_id for s in sup_res.get("staffed_supplies", ())):
        return "staffed_supplies"
    if any(ip.piece_kind in pids for ip in sup_res.get("initial_placements", ())):
        return "initial_placements"
    return None


def _check_supplies_and_preloads(season: Any, field: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    findings: list[dict[str, str]] = []
    playable = _playable_robot_piece_ids(season)
    sup_res = extract_season_supplies(season, field) if field is not None else {
        "stock": (), "staffed_supplies": (), "preload": None,
        "preload_options": extract_robot_preload_options(season)[0],
        "preload_cap": extract_robot_preload_options(season)[1],
        "initial_placements": (), "stock_warnings": (),
    }
    preload_opts = sup_res["preload_options"]
    preload_cap = sup_res["preload_cap"]
    opt_ids = {pid for pid, _ in preload_opts}
    for lim_id, lim_pids in _find_match_start_limits(season):
        missing = [pid for pid in lim_pids if pid not in opt_ids]
        if missing:
            findings.append({"code": "preload_option_missing", "severity": "fail", "message": f"MATCH_START limit '{lim_id}' exposes unmapped preload pieces: {missing}."})
    neg_states = discover_negative_piece_states(season)
    unmapped: list[str] = []
    mapped: dict[str, str] = {}
    if field is None:
        findings.append({"code": "no_field_geometry", "severity": "warn", "message": "Field geometry absent; Supply placement mapping skipped."})
    else:
        from game_model.vocab import Choice

        default_parents = {
            p.id for s in season.of_type(Supply) if s.chosen is Choice.DEFAULT
            for p in getattr(unwrap(s.at), "part_of", ())
        }
        for sup in season.of_type(Supply):
            at = unwrap(sup.at)
            if getattr(at, "kind", None) is ThingKind.FIELD:
                continue
            how = _supply_is_mapped(sup, sup_res, playable, default_parents)
            if how is None:
                least_si = getattr(getattr(sup, "least", None), "si", None)
                is_optional_remainder = least_si is not None and float(least_si) == 0.0 and getattr(sup, "chosen", None) is Choice.TEAMS_CHOOSE
                if is_optional_remainder:
                    mapped[sup.id] = "optional_remainder"
                    findings.append({"code": "optional_supply_remainder", "severity": "warn", "message": f"Optional/remainder Supply '{sup.id}' (least=0, TEAMS_CHOOSE) has no direct field staging match."})
                else:
                    unmapped.append(sup.id)
                    findings.append({"code": "unmapped_supply", "severity": "fail", "message": f"Non-field Supply '{sup.id}' did not map to stock, staffed_supplies, preload_options, or initial_placements."})
            else:
                mapped[sup.id] = how
        prep = prepare_polygon_obstacles(extract_polygon_obstacles(field))
        for st_sup in sup_res.get("staffed_supplies", ()):
            dx, dy, _ = st_sup.drop_xyz
            if prep and obb_overlaps_obstacles((dx, dy), 0.0, 0.08, 0.08, 0.08, 0.50, prep, tol_m=0.005):
                findings.append({"code": "staffed_drop_obstructed", "severity": "warn", "message": f"Staffed supply '{st_sup.supply_id}' drop {st_sup.drop_xyz} sits near a solid obstacle."})
    sev = "fail" if any(f["severity"] == "fail" for f in findings) else ("warn" if findings else "pass")
    details = {
        "preloadOptions": [list(x) for x in preload_opts],
        "preloadCap": preload_cap,
        "stockCount": len(sup_res.get("stock", ())),
        "staffedSupplyCount": len(sup_res.get("staffed_supplies", ())),
        "initialPlacementCount": len(sup_res.get("initial_placements", ())),
        "mappedSupplies": mapped,
        "unmappedSupplies": unmapped,
        "negativePieceStates": neg_states,
    }
    return _domain_result(sev, findings, details), sup_res


def _rp_has_credit_path(aw: Award, graph: Any, targets_by_al: dict[str, list], eg_map: dict[str, list], park_map: dict[str, list]) -> bool:
    ach = unwrap(aw.achievement)
    if ach.id in graph.completion_states or any(v[0] == ach.id for v in graph.completion_states.values()):
        return True
    test = getattr(ach, "test", None)
    blob = f"{aw.id} {ach.id}".lower()
    if any(k in blob for k in ("dock", "climb", "park", "hang", "endgame")) and (eg_map.get("BLUE") or park_map.get("BLUE")):
        return True
    if isinstance(test, (CountAtLeast, PointsAtLeast)):
        return bool(targets_by_al.get("BLUE") or targets_by_al.get("RED") or eg_map.get("BLUE") or park_map.get("BLUE"))
    if isinstance(test, Observed):
        for cond in getattr(test, "conditions", ()) or ():
            if isinstance(cond, (CountAtLeast, PointsAtLeast, Measured)):
                return bool(targets_by_al.get("BLUE") or targets_by_al.get("RED") or eg_map.get("BLUE") or park_map.get("BLUE"))
            if isinstance(cond, InState):
                st = unwrap(cond.state)
                if isinstance(st, Achievement) and any(v[0] == st.id for v in graph.completion_states.values()):
                    return True
    t_ids, p_ids, z_ids = set(), set(), set()
    _walk_scoring_refs(ach, t_ids, p_ids, z_ids, set(), include_robot_check=False)
    if p_ids and (targets_by_al.get("BLUE") or targets_by_al.get("RED")):
        return True
    if t_ids and (eg_map.get("BLUE") or park_map.get("BLUE")):
        return True
    return False


def _check_scoring_and_rp(season: Any, field: Any) -> tuple[dict[str, Any], dict[str, list], dict[str, list], dict[str, list]]:
    findings: list[dict[str, str]] = []
    if field is None:
        return _domain_result("warn", [{"code": "no_field_geometry", "severity": "warn", "message": "Field geometry absent; target discovery skipped."}], {}), {"BLUE": [], "RED": []}, {}, {}
    playable = _playable_robot_piece_ids(season)
    all_tgts = discover_scoring_targets_from_field(season, field)
    targets_by_al: dict[str, list] = {"BLUE": [], "RED": []}
    for tgt in all_tgts:
        targets_by_al.setdefault(tgt.alliance.upper(), []).append(tgt)
    bay_caps = compute_thing_piece_capacities(season)
    rule_graph = discover_placement_rule_graph(season, field)
    eg_map = discover_endgame_targets(season, field)
    park_map = discover_park_platforms(season, field)
    unmapped_awards: list[str] = []
    unmapped_rp: list[str] = []
    for aw in season.of_type(Award):
        ach = unwrap(aw.achievement)
        if getattr(ach, "actor", None) is not Actor.ALLIANCE:
            continue
        if isinstance(aw.value, Points):
            t_ids, p_ids, z_ids = set(), set(), set()
            has_r = _walk_scoring_refs(ach, t_ids, p_ids, z_ids, set(), include_robot_check=True)
            play_p = p_ids & playable
            if not has_r and play_p and float(aw.value.si) > 0:
                for al in ("BLUE", "RED"):
                    ok = any(not tg.piece_kinds or bool(set(tg.piece_kinds) & play_p) for tg in targets_by_al.get(al, ()))
                    if not ok:
                        unmapped_awards.append(f"{aw.id}:{al}")
                        findings.append({"code": "unmapped_piece_award", "severity": "fail", "message": f"Piece Award '{aw.id}' has no discovered target for {al}."})
        elif isinstance(aw.value, RankingPoints):
            if aw.id in _RESULT_RP_IDS or ach.id in _RESULT_RP_IDS:
                continue
            if not _rp_has_credit_path(aw, rule_graph, targets_by_al, eg_map, park_map):
                unmapped_rp.append(aw.id)
                findings.append({"code": "unmapped_rp_award", "severity": "warn", "message": f"Ranking Point Award '{aw.id}' has no verified simulation credit path."})
    sev = "fail" if any(f["severity"] == "fail" for f in findings) else ("warn" if findings else "pass")
    details = {
        "targetsBlue": len(targets_by_al["BLUE"]),
        "targetsRed": len(targets_by_al["RED"]),
        "bayCapacities": {f"{tid}|{pk}": cap for (tid, pk), cap in sorted(bay_caps.items())},
        "completionStates": sorted(rule_graph.completion_states.keys()),
        "unmappedPieceAwards": unmapped_awards,
        "unmappedRpAwards": unmapped_rp,
    }
    return _domain_result(sev, findings, details), targets_by_al, eg_map, park_map


def _robots_per_alliance(season: Any) -> int:
    games = list(season.of_type(Game))
    if games:
        n = getattr(games[0], "robots_per_alliance", None)
        si = getattr(n, "si", None)
        if si is not None and int(si) > 0:
            return int(si)
    return 3


def _candidate_start_poses(field: Any, park_map: dict[str, list], alliance: str, count: int) -> tuple[list[tuple[float, float]], bool]:
    al = alliance.upper()
    elevated = False
    poses: list[tuple[float, float]] = []
    for pl in park_map.get(al, ()):
        cx, cy = float(pl["center_xy"][0]), float(pl["center_xy"][1])
        z_top = float(pl.get("z_top", 0.0))
        if z_top >= 0.10:
            elevated = True
        poses.append((cx, cy))
        if len(poses) >= count:
            return poses[:count], elevated
    bxs = [float(p[0]) for p in getattr(field, "boundary", ())] or [-8.0, 8.0]
    base_x = (max(bxs) - 1.2) if al == "BLUE" else (min(bxs) + 1.2)
    step = 0.0
    while len(poses) < count:
        for y in (0.0, 1.3, -1.3, 2.3, -2.3):
            poses.append((round(base_x + step, 3), y))
            if len(poses) >= count:
                return poses[:count], elevated
        step += (-0.9 if al == "BLUE" else 0.9)
    return poses[:count], elevated


def _check_match_start_poses(season: Any, field: Any, park_map: dict[str, list]) -> tuple[dict[str, Any], dict[str, list[tuple[float, float]]]]:
    findings: list[dict[str, str]] = []
    n_robots = _robots_per_alliance(season)
    ms_reqs = [
        r.id for r in season.of_type(Requirement)
        if Stage.MATCH_START in (getattr(r, "when", ()) or ()) and getattr(unwrap(r.actor), "kind", None) is ThingKind.ROBOT
    ]
    if field is None:
        return _domain_result("warn", [{"code": "no_field_geometry", "severity": "warn", "message": "Field geometry absent; start pose check skipped."}], {"robotsPerAlliance": n_robots, "matchStartRequirements": ms_reqs}), {}
    prep = prepare_polygon_obstacles(extract_polygon_obstacles(field))
    chosen: dict[str, list[tuple[float, float]]] = {"BLUE": [], "RED": []}
    elevated_exits: dict[str, bool] = {}
    for al in ("BLUE", "RED"):
        cands, is_elev = _candidate_start_poses(field, park_map, al, n_robots + 4)
        for xy in cands:
            if not obb_overlaps_obstacles(xy, 0.0, 0.42, 0.42, 0.08, 0.95, prep, tol_m=0.01):
                chosen[al].append(xy)
                if len(chosen[al]) >= n_robots:
                    break
        if len(chosen[al]) < n_robots:
            # Elevated platforms intentionally appear as obstacles at z > 0.08; accept park centers if exit is clear.
            for pl in park_map.get(al, ()):
                xy = (float(pl["center_xy"][0]), float(pl["center_xy"][1]))
                if xy not in chosen[al]:
                    chosen[al].append(xy)
                if len(chosen[al]) >= n_robots:
                    break
        if len(chosen[al]) < n_robots:
            findings.append({"code": "insufficient_start_poses", "severity": "warn", "message": f"Only {len(chosen[al])}/{n_robots} clear start poses found for {al}."})
        elev_plats = [pl for pl in park_map.get(al, ()) if float(pl.get("z_top", 0.0)) >= 0.10]
        if elev_plats:
            all_clear = True
            for pl in elev_plats:
                pxy = (float(pl["center_xy"][0]), float(pl["center_xy"][1]))
                if elevated_start_exit_xy(park_map, al, pxy, pxy) is None:
                    all_clear = False
                    findings.append({"code": "elevated_exit_blocked", "severity": "fail", "message": f"Elevated start platform '{pl['key']}' for {al} has no contiguous stepped-apron exit pose."})
            elevated_exits[al] = all_clear
    sev = "fail" if any(f["severity"] == "fail" for f in findings) else ("warn" if findings else "pass")
    return _domain_result(sev, findings, {"robotsPerAlliance": n_robots, "matchStartRequirements": ms_reqs, "selectedPoses": {k: [list(p) for p in v] for k, v in chosen.items()}, "elevatedExitClear": elevated_exits}), chosen


def _check_endgame_and_auto_awards(season: Any, field: Any, eg_map: dict[str, list], park_map: dict[str, list]) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    robot_awards = [
        aw for aw in season.of_type(Award)
        if getattr(unwrap(aw.achievement), "actor", None) is Actor.ROBOT and isinstance(aw.value, Points) and float(aw.value.si) > 0
    ]
    unmapped: list[str] = []
    if field is not None:
        mapped_eg_ids = {aid for al in ("BLUE", "RED") for eg in eg_map.get(al, ()) for aid in getattr(eg, "award_ids", ())}
        mapped_pk_ids = {str(pl.get("award_id", "")) for al in ("BLUE", "RED") for pl in park_map.get(al, ())}
        for aw in robot_awards:
            if aw.id in mapped_eg_ids or aw.id in mapped_pk_ids or is_opening_period_award(aw):
                continue
            unmapped.append(aw.id)
            findings.append({"code": "unmapped_robot_award", "severity": "warn", "message": f"ROBOT Award '{aw.id}' did not map to a discovered endgame/park target or opening bonus."})
        for al in ("BLUE", "RED"):
            ranks = [eg.level_rank for eg in eg_map.get(al, ())]
            if ranks and ranks != sorted(ranks):
                findings.append({"code": "unsorted_level_ranks", "severity": "fail", "message": f"Endgame target level_rank sequence is not ascending for {al}: {ranks}."})
    sev = "fail" if any(f["severity"] == "fail" for f in findings) else ("warn" if findings else "pass")
    return _domain_result(sev, findings, {"robotAwardCount": len(robot_awards), "endgameTargetsBlue": len(eg_map.get("BLUE", ())), "parkPlatformsBlue": len(park_map.get("BLUE", ())), "unmappedRobotAwards": unmapped})


def _check_phase_and_stores(season: Any) -> tuple[dict[str, Any], float]:
    findings: list[dict[str, str]] = []
    phases = (answers(season).get("clock") or {}).get("phases") or ()
    match_end = float(phases[-1]["end"]["si"]) if phases else 150.0
    auto_s, open_tele_s, closed_tele_s = resolve_phase_windows(season, match_end)
    if not (isfinite(auto_s) and auto_s >= 0 and isfinite(open_tele_s) and open_tele_s >= 0 and isfinite(closed_tele_s) and closed_tele_s >= 0):
        findings.append({"code": "invalid_phase_windows", "severity": "fail", "message": f"Invalid phase windows: {(auto_s, open_tele_s, closed_tele_s)}."})
    store_count = 0
    try:
        tracker = FmsStoreTracker(season, "QUALIFICATION")
        store_count = len(getattr(tracker, "stores", ()))
    except Exception as exc:
        findings.append({"code": "store_tracker_error", "severity": "fail", "message": f"FmsStoreTracker failed to initialize: {exc}."})
    sev = "fail" if any(f["severity"] == "fail" for f in findings) else "pass"
    return _domain_result(sev, findings, {"matchEndS": match_end, "autoS": auto_s, "openTeleS": open_tele_s, "closedTeleS": closed_tele_s, "storeCount": store_count}), match_end


def _make_ref_spec(drive_type: str, playable: list[str], targets: Sequence, eg_tgts: Sequence) -> ConceptRobotSpec:
    pks = tuple(playable)
    modes = {t.mode for t in targets}
    out_ports: list[OutputPortSpec] = []
    if "place" in modes or not modes:
        zs = [float(t.center_xyz[2]) for t in targets if t.mode == "place"] or [0.8]
        out_ports.append(OutputPortSpec(
            "out-place", "front", "place", 0.45, success_fraction=0.95,
            place_height_min_m=max(0.05, min(zs) - 0.15), place_height_max_m=max(zs) + 0.15,
            pieces=pks,
        ))
    if "ranged" in modes:
        out_ports.append(OutputPortSpec(
            "out-shot", "front", "ranged", 0.35, success_fraction=0.88,
            launch_speed_min_mps=4.5, launch_speed_max_mps=12.0, elev_min_rad=0.45, elev_max_rad=1.25,
            pieces=pks,
        ))
    in_port = IntakePortSpec("in", "front", 0.60, 0.12, 0.80, 0.30, acquire_max_m=0.85, pieces=pks)
    eg_port = EndgamePortSpec(enabled=bool(eg_tgts), climb_s=2.0, reach_height_m=1.2, climb_periods=("TELEOP",))
    return ConceptRobotSpec(
        f"ref-{drive_type}", f"ref-{drive_type}", 0.72, 0.72, 0.08, 0.045, 2.2, 0.35, 50.0,
        4.0, 4.5, 5.0, 1, 0.1, (in_port,), tuple(out_ports), drive_type=drive_type, endgame=eg_port,
    )


def _build_ref_scenario(season: Any, field: Any, drive_type: str, sup_res: dict[str, Any], targets_by_al: dict[str, list], eg_map: dict[str, list], start_poses: dict[str, list[tuple[float, float]]]) -> ConceptMatchScenario:
    playable = sorted(_playable_robot_piece_ids(season))
    spec = _make_ref_spec(drive_type, playable, targets_by_al.get("BLUE", ()), eg_map.get("BLUE", ()))
    pol = RolePolicy(
        "ref", "nearest", {},
        (BehaviorSpec("collect_stock", 0.5, {}), BehaviorSpec("score_target", 1.0, {})),
        decision_interval_s=0.25, commitment_s=1.0, confirm_s=0.5, recovery_s=1.0, cooldown_s=1.5,
    )
    start_xy = (start_poses.get("BLUE") or [(-6.0, 0.0)])[0]
    stock = tuple(sup_res.get("stock", ()))
    preloads = (stock[0].piece_id,) if stock else ()
    entry = RobotEntry("B1", "BLUE", 1, spec, pol, start_xy, 0.0, preload_ids=preloads)
    graph = compile_field_graph(field)
    p_specs = resolve_piece_specs(season)
    p0 = next(iter(p_specs.values()), None)
    return ConceptMatchScenario(
        f"compat-{drive_type}", f"Compatibility {drive_type}", "solo", (entry,), stock,
        piece_radius_m=(p0.radius_m if p0 else 0.08), piece_mass_kg=(p0.mass_kg if p0 else 0.22),
        graph=graph, scoring_targets=targets_by_al, endgame_targets=eg_map,
        staffed_supplies=tuple(sup_res.get("staffed_supplies", ())),
        initial_placements=tuple(sup_res.get("initial_placements", ())),
    )


def _check_solo_audit_and_smoke(
    season: Any, field: Any, sup_res: dict[str, Any], targets_by_al: dict[str, list],
    eg_map: dict[str, list], start_poses: dict[str, list[tuple[float, float]]], match_end: float, *, run_smoke: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if field is None or not targets_by_al.get("BLUE"):
        warn = [{"code": "skipped_no_targets", "severity": "warn", "message": "Field geometry or scoring targets absent."}]
        return _domain_result("warn", warn, {}), _domain_result("skip", [], {"reason": "no_field_or_targets"})
    audit_findings: list[dict[str, str]] = []
    ests: dict[str, Any] = {}
    swerve_scen = None
    for dtype in ("swerve", "differential"):
        scen = _build_ref_scenario(season, field, dtype, sup_res, targets_by_al, eg_map, start_poses)
        if dtype == "swerve":
            swerve_scen = scen
        est = estimate_expected_solo_score(scen, "B1", seconds=match_end, season=season, field=field)
        tot = float(est["expectedTotalPts"])
        lo, hi = float(est["expectedRangePts"][0]), float(est["expectedRangePts"][1])
        ests[dtype] = {"expectedTotalPts": tot, "expectedRangePts": [lo, hi], "expectedCycles": est["expectedCycles"]}
        if not (isfinite(tot) and tot > 0.0 and isfinite(lo) and isfinite(hi) and lo <= tot <= hi):
            audit_findings.append({"code": "invalid_solo_expectation", "severity": "fail", "message": f"{dtype} solo_audit produced non-positive or unbounded expectation: {est}."})
    audit_res = _domain_result("fail" if audit_findings else "pass", audit_findings, ests)
    if not run_smoke:
        return audit_res, _domain_result("skip", [], {"reason": "disabled_by_flag"})
    smoke_findings: list[dict[str, str]] = []
    try:
        trace = run_kinematic_concept_match(season, field, swerve_scen, seconds=min(8.0, match_end), dt=0.10, save_frames=False)
        t0_viols = [v for v in trace.get("liveViolations", ()) if float(v.get("t", 1.0)) <= 1e-6]
        if t0_viols:
            smoke_findings.append({"code": "match_start_violation", "severity": "fail", "message": f"MATCH_START violations detected at t=0: {t0_viols[:3]}."})
        smoke_details = {"durationS": trace["durationS"], "matchStartViolations": len(t0_viols), "totalViolations": len(trace.get("liveViolations", ()))}
    except Exception as exc:
        smoke_findings.append({"code": "smoke_run_error", "severity": "fail", "message": f"Kinematic smoke rehearsal raised {type(exc).__name__}: {exc}."})
        smoke_details = {}
    return audit_res, _domain_result("fail" if smoke_findings else "pass", smoke_findings, smoke_details)


def check_season_simulation_compatibility(season: Any, field: Any = None, *, run_smoke: bool = True, season_name: str = "") -> dict[str, Any]:
    """Audit a ``game_model`` season across 8 simulation capability domains."""
    piece_res = _check_piece_geometry(season)
    supply_res, sup_data = _check_supplies_and_preloads(season, field)
    score_res, targets_by_al, eg_map, park_map = _check_scoring_and_rp(season, field)
    start_res, start_poses = _check_match_start_poses(season, field, park_map)
    endgame_res = _check_endgame_and_auto_awards(season, field, eg_map, park_map)
    phase_res, match_end = _check_phase_and_stores(season)
    audit_res, smoke_res = _check_solo_audit_and_smoke(
        season, field, sup_data, targets_by_al, eg_map, start_poses, match_end, run_smoke=run_smoke,
    )
    domains = {
        "pieceGeometry": piece_res,
        "suppliesAndPreloads": supply_res,
        "scoringAndRankingPoints": score_res,
        "matchStartPoses": start_res,
        "endgameAndAutoAwards": endgame_res,
        "phaseAndStoreWindows": phase_res,
        "soloAuditSanity": audit_res,
        "kinematicSmoke": smoke_res,
    }
    counts = {"pass": 0, "warn": 0, "fail": 0, "skip": 0}
    blocking: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    for d_name, d_val in domains.items():
        counts[d_val["status"]] = counts.get(d_val["status"], 0) + 1
        for f in d_val["findings"]:
            entry = {"domain": d_name, "code": f["code"], "message": f["message"]}
            if f["severity"] == "fail":
                blocking.append(entry)
            elif f["severity"] == "warn":
                warnings.append(entry)
    status = "fail" if counts["fail"] > 0 else ("warn" if counts["warn"] > 0 else "pass")
    label = season_name or str((answers(season).get("season") or {}).get("game_name") or "season")
    return {
        "schema": SCHEMA,
        "season": label,
        "status": status,
        "compatible": status != "fail",
        "strictReady": status == "pass",
        "counts": counts,
        "blockingIssues": blocking,
        "warnings": warnings,
        "domains": domains,
    }


def _has_field_files(fdir: Any) -> bool:
    if fdir is None or not hasattr(fdir, "is_dir") or not fdir.is_dir():
        return False
    return any(fdir.joinpath(name).is_file() for name in ("extracted.json", "authored.json"))


def _load_season_and_field(target: str, field_dir: str | None) -> tuple[Any, Any, str]:
    p = Path(target)
    if p.is_file():
        season = read_snapshot(p)
        fdir: Any = Path(field_dir) if field_dir else (p.parent / "field")
        label = p.parent.name if p.name == "snapshot.json" else p.stem
    elif p.is_dir() and (p / "snapshot.json").is_file():
        season = read_snapshot(p / "snapshot.json")
        fdir = Path(field_dir) if field_dir else (p / "field")
        label = p.name
    else:
        season = load_installed(target)
        installed_field = getattr(season, "field", None)
        if field_dir:
            fdir = Path(field_dir)
        elif _has_field_files(installed_field):
            fdir = installed_field
        else:
            fdir = Path("seasons") / target / "field"
        label = target
    field = read_geometry(fdir) if _has_field_files(fdir) else None
    return season, field, label


def run_cli(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frc_design_kernel.trials.season_compatibility", description="Audit season compatibility across simulation capabilities.")
    parser.add_argument("season", help="Installed season name, season directory, or snapshot.json path")
    parser.add_argument("--field-dir", metavar="DIR", help="Override field geometry directory")
    parser.add_argument("--no-smoke", action="store_true", help="Skip kinematic micro-rehearsal smoke check")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print JSON report")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on warnings as well as failures")
    args = parser.parse_args(argv)
    try:
        season, field, label = _load_season_and_field(args.season, args.field_dir)
    except Exception as exc:
        print(f"Error loading season '{args.season}': {exc}", file=sys.stderr)
        return 2
    report = check_season_simulation_compatibility(season, field, run_smoke=not args.no_smoke, season_name=label)
    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['season']}: {report['status'].upper()} (compatible={report['compatible']}, counts={report['counts']})")
        for item in report["blockingIssues"]:
            print(f"  FAIL [{item['domain']}] {item['code']}: {item['message']}")
        for item in report["warnings"]:
            print(f"  WARN [{item['domain']}] {item['code']}: {item['message']}")
    if not report["compatible"]:
        return 1
    if args.strict and not report["strictReady"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run_cli())
