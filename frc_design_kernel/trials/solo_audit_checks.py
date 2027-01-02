"""Season-neutral solo-study expectation estimator and 7-invariant audit evaluator."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import hypot
from typing import Any

from .concept_human_routes_qc import HP_FAIL_CODES, audit_human_players_qc
from .concept_season_env import extract_traversable_ramps, ramp_surface_at
from .corridor_cache import dist_pt_seg, seg_blocks_shortcut
from .corridor_nav import segment_crosses_blocked_zone
from .solo_audit_scoring import (
    allocate_scored_points,
    compatible_scoring_targets,
    effective_pool_and_supplies,
    effective_target_capacity,
    estimate_secondary_track,
    partition_primary_and_secondary_tracks,
    resolve_phase_windows,
    target_piece_points,
)
from .role_types import match_policy_area

_CLIMB_TOKENS = ("climb", "endgame", "hang", "park", "latch")
_RAMP_TOKENS = ("ramp", "bump", "ridge")
_FLAT_TOKENS = ("underpass", "flat", "tunnel")



def _extract_score_breakdown(scenario, summary: Mapping, bot_id: str, alliance: str, actual_total: float, auto_s: float, season=None, spec=None) -> tuple[float, float, float, float]:
    eg_targets = scenario.alliance_endgame_targets(alliance)
    eg_ids = {aid for t in eg_targets for aid in (getattr(t, "award_ids", ()) or ()) if aid}
    climbs = (summary.get("climbs") or {}).get(bot_id) or ()
    eg_ids.update(str(cl["awardId"]) for cl in climbs if isinstance(cl, Mapping) and cl.get("awardId"))

    mp_lines = (summary.get("matchPointLines") or {}).get(alliance) or ()
    items = [(str(ln.get("row", "")), str(ln.get("label", "")), float(ln.get("si", 0.0))) for ln in mp_lines if isinstance(ln, Mapping)]
    if not items:
        for row_id, val in ((summary.get("awardLines") or {}).get(alliance) or {}).items():
            low = str(row_id).lower()
            if low not in ("award.win", "award.tie") and "ranking" not in low and not low.endswith(".rp"):
                items.append((str(row_id), "", float(val)))

    climb_pts = sum(v for r, lb, v in items if r in eg_ids or any(tok in f"{r} {lb}".lower() for tok in _CLIMB_TOKENS))
    if climb_pts == 0.0 and climbs and eg_targets:
        by_key = {t.key: t for t in eg_targets}
        climb_pts = sum(float(by_key.get(str(cl.get("targetKey", "")), eg_targets[0]).points_by_period.get(str(cl.get("period", "TELEOP")).upper(), 0.0)) for cl in climbs if isinstance(cl, Mapping))

    human_pts = sum(v for r, lb, v in items if "human" in f"{r} {lb}".lower())
    if human_pts == 0.0 and int(summary.get("humanScored", 0)) > 0:
        tgts = scenario.alliance_scoring_targets(alliance)
        pts_each = target_piece_points(season, tgts[0], spec)[1] if tgts else 1.0
        human_pts = float(summary.get("humanScored", 0)) * pts_each

    if items:
        auto_pts = sum(v for r, lb, v in items if "auto" in f"{r} {lb}".lower())
        teleop_pts = sum(v for r, lb, v in items if "auto" not in f"{r} {lb}".lower())
    else:
        auto_pts, key_a, key_b = 0.0, ("blue" if alliance == "BLUE" else "red"), ("blueMatchPoints" if alliance == "BLUE" else "redMatchPoints")
        for pt in summary.get("scoreTimeline") or ():
            if isinstance(pt, Mapping) and float(pt.get("t", 0.0)) <= auto_s + 0.5:
                auto_pts = float(pt.get(key_b, pt.get(key_a, auto_pts)))
        teleop_pts = max(0.0, actual_total - auto_pts)
    return round(auto_pts, 1), round(teleop_pts, 1), round(climb_pts, 1), round(human_pts, 1)


def _check_serial_intake(entry, summary: Mapping, ai_frames: Sequence, captured: int, min_acq_s: float) -> bool:
    tb = (summary.get("timeBuckets") or {}).get(entry.id) or {}
    eff_acq_s = float(tb.get("acquireS", 0.0)) + (0.0 if entry.spec.intake.requires_stop else float(tb.get("travelEmptyS", 0.0)))
    rate_ok = (captured == 0) or (eff_acq_s <= 0.0) or ((eff_acq_s / captured) >= 0.70 * min_acq_s)
    prev_held, prev_t, base_cap = None, None, max(2, len(getattr(entry.spec, "inputs", ())) + 1)
    for af in ai_frames:
        rb = (af.get("robots") or {}).get(entry.id) if isinstance(af, Mapping) else None
        if not isinstance(rb, Mapping):
            continue
        t_f, held = float(af.get("t", 0.0)), int(rb.get("heldCount", 0))
        if prev_held is not None and t_f > 0.25 and held - prev_held > max(base_cap, int(max(0.05, t_f - (prev_t or 0.0)) / max(0.05, min_acq_s)) + 1):
            return False
        prev_held, prev_t = held, t_f
    return rate_ok


def _interior_seg(ax: float, ay: float, bx: float, by: float) -> tuple[float, float, float, float]:
    return (ax, ay, bx, by) if hypot(bx - ax, by - ay) <= 1.0 else (ax + 0.30 * (bx - ax), ay + 0.30 * (by - ay), ax + 0.70 * (bx - ax), ay + 0.70 * (by - ay))


def _check_lane_fidelity(scenario, frames: Sequence, bot_id: str, primary_lane: str, field, entry=None) -> tuple[bool, str]:
    ramp_segs, flat_segs = [], []
    graph = getattr(scenario, "graph", None)
    pts = getattr(graph, "points", {}) if graph is not None else {}
    for edge in getattr(graph, "edges", ()) if graph is not None else ():
        a, b = pts.get(edge.from_id), pts.get(edge.to_id)
        if a is None or b is None:
            continue
        tag, grade = str(getattr(edge, "tag", "") or "").lower(), float(getattr(edge, "grade_deg", 0.0))
        seg = _interior_seg(float(a.x_m), float(a.y_m), float(b.x_m), float(b.y_m))
        if any(tok in tag for tok in _RAMP_TOKENS) or grade >= 5.0:
            ramp_segs.append(seg)
        elif any(tok in tag for tok in _FLAT_TOKENS) or (tag and tag not in ("direct", "local")):
            flat_segs.append(seg)

    raw_ramps = extract_traversable_ramps(field) if field is not None else ()
    ramps = tuple(r for r in raw_ramps if r.height_m >= 0.08) or raw_ramps
    low_lane = primary_lane.lower()
    primary_is_flat = any(tok in low_lane for tok in _FLAT_TOKENS) or (low_lane not in ("", "direct", "local") and not any(tok in low_lane for tok in _RAMP_TOKENS))
    has_both = bool(flat_segs) and (bool(ramp_segs) or bool(ramps))

    flat_cross, ramp_cross, active_zone, ramp_stall_s, max_ramp_stall_s, prev_t, prev_xy = 0, 0, None, 0.0, 0.0, None, None
    for fr in frames:
        pose = (fr.get("robotPoses") or {}).get(bot_id) if isinstance(fr, Mapping) else None
        if not isinstance(pose, Sequence) or len(pose) < 2:
            continue
        t, px, py = float(fr.get("t", 0.0)), float(pose[0]), float(pose[1])
        d_flat = min((dist_pt_seg(px, py, *s) for s in flat_segs), default=99.0)
        if ramps:
            in_ramp = ramp_surface_at((px, py), ramps, clearance_m=1.0)[1] > 0.0
            d_clear = d_flat
        else:
            d_ramp = min((dist_pt_seg(px, py, *s) for s in ramp_segs), default=99.0)
            in_ramp = d_ramp <= 0.50 and (d_flat > 0.50 or d_ramp < d_flat)
            d_clear = min(d_ramp, d_flat)
        zone = "ramp" if in_ramp else ("flat" if d_flat <= 0.55 else None)
        if zone is not None and zone != active_zone:
            ramp_cross += int(zone == "ramp")
            flat_cross += int(zone == "flat")
            active_zone = zone
        elif zone is None and not in_ramp and d_clear > 0.90:
            active_zone = None
        dt = max(0.0, t - prev_t) if prev_t is not None else 0.0
        if zone == "ramp" and prev_xy is not None and dt > 0.0 and hypot(px - prev_xy[0], py - prev_xy[1]) <= max(0.08, 0.20 * dt):
            ramp_stall_s += dt
            max_ramp_stall_s = max(max_ramp_stall_s, ramp_stall_s)
        elif zone != "ramp":
            ramp_stall_s = 0.0
        prev_t, prev_xy = t, (px, py)

    spec = getattr(entry, "spec", None)
    is_expandable = (
        spec is not None
        and spec.effective_upright_height_m(spec.capacity) > spec.stowed_height_m + 1e-4
    )
    total_cross = flat_cross + ramp_cross
    ok = not (
        primary_is_flat
        and has_both
        and (max_ramp_stall_s >= 4.0 or (not is_expandable and total_cross >= 2 and ramp_cross / total_cross > 0.50))
    )
    if total_cross == 0:
        return ok, primary_lane
    if primary_is_flat and flat_cross >= ramp_cross:
        return ok, f"{primary_lane} {round(100.0 * flat_cross / total_cross)}% ({flat_cross}/{total_cross})"
    return ok, f"ramp {round(100.0 * ramp_cross / total_cross)}% ({ramp_cross}/{total_cross})"


def _check_climb_docking(scenario, entry, summary: Mapping, frames: Sequence, expected_climb_pts: float, duration_s: float) -> bool:
    bot_id, alliance = entry.id, str(entry.alliance).upper()
    climbs = list((summary.get("climbs") or {}).get(bot_id) or ())
    latched_at = (summary.get("latchedAtS") or {}).get(bot_id)
    if not climbs and latched_at is None:
        return not (expected_climb_pts > 0.0 and duration_s >= 45.0 and any(b.module == "endgame_climb" for b in entry.policy.behaviors))
    eg_targets = scenario.alliance_endgame_targets(alliance)
    poses = [(float(fr.get("t", 0.0)), fr["robotPoses"][bot_id]) for fr in frames if isinstance(fr, Mapping) and bot_id in (fr.get("robotPoses") or {})]
    if not eg_targets or not poses:
        return True
    spec = entry.spec
    sx = float(getattr(spec, "length_m", getattr(spec, "bumper_x_m", getattr(spec, "frame_x_m", 0.8))))
    sy = float(getattr(spec, "width_m", getattr(spec, "bumper_y_m", getattr(spec, "frame_y_m", 0.8))))
    dock_tol, by_key = max(sx, sy) * 0.5 + 0.45, {t.key: t for t in eg_targets}
    for cl in (climbs or [{"latchedAtS": latched_at, "targetKey": "", "levelRank": 1}]):
        if not isinstance(cl, Mapping):
            continue
        t_lat, t_un = cl.get("latchedAtS"), cl.get("unlatchedAtS")
        pose = min(poses, key=lambda p: abs(p[0] - float(t_lat)))[1] if t_lat is not None else poses[-1][1]
        px, py = float(pose[0]), float(pose[1])
        ckey = str(cl.get("targetKey", ""))
        tgt = by_key.get(ckey) or next((tg for tg in eg_targets if ckey and ckey in getattr(tg, "ladder_keys", ())), None) or min(eg_targets, key=lambda tg: hypot(px - tg.target_xyz[0], py - tg.target_xyz[1]))
        d_xy = (
            dist_pt_seg(px, py, tgt.ends_xyz[0][0], tgt.ends_xyz[0][1], tgt.ends_xyz[1][0], tgt.ends_xyz[1][1])
            if tgt.ends_xyz
            else min(hypot(px - tgt.target_xyz[0], py - tgt.target_xyz[1]), hypot(px - tgt.approach_xy[0], py - tgt.approach_xy[1]))
        )
        if d_xy > dock_tol:
            return False
        lvl, req_z = int(cl.get("levelRank", getattr(tgt, "level_rank", 1))), float(getattr(tgt, "required_bumper_bottom_m", 0.0))
        if lvl >= 2 and req_z > 0.05:
            win_poses = [
                float(p[1][2]) for p in poses
                if len(p[1]) >= 3
                and (t_lat is None or p[0] >= float(t_lat) - 1.0)
                and (t_un is None or p[0] <= float(t_un) + 0.5)
            ]
            if max(win_poses, default=0.0) < 0.55 * req_z:
                return False
    auto_pts, tele_pts, _, _ = _estimate_endgame_budget(scenario, entry)
    if duration_s >= 45.0 and climbs:
        seen_periods = {str(cl.get("period", "")).upper() for cl in climbs if isinstance(cl, Mapping)}
        if tele_pts > 0.0 and "TELEOP" not in seen_periods and any(cl.get("unlatchedAtS") is not None for cl in climbs if isinstance(cl, Mapping)):
            return False
        if auto_pts > 0.0 and "AUTO" not in seen_periods and "AUTONOMOUS" not in seen_periods:
            return False
    return True


def _check_route_exercised(scenario, entry, summary: Mapping, captured: int, banked: int, duration_s: float) -> bool:
    routes = summary.get("deliveryRoutes") or {}
    viols = routes.get("VIOLATION") or {}
    if (sum(int(v) for v in viols.values()) > 0) if isinstance(viols, Mapping) else bool(viols):
        return False
    if duration_s < 45.0:
        return True
    al = str(entry.alliance).upper()
    al_sups = [s for s in getattr(scenario, "staffed_supplies", ()) if str(getattr(s, "alliance", "")).upper() == al and int(getattr(s, "count", 0)) > 0]
    pol_areas = getattr(entry.policy, "areas", None)
    stock = getattr(scenario, "stock", ())
    stock_in_policy = bool(stock) and (not pol_areas or any(match_policy_area(st.area, pol_areas) is not None for st in stock))
    primary_human = any((not stock_in_policy) or getattr(s, "route_kind", "") in ("over_wall", "over_wall_score", "floor_feed") for s in al_sups)
    bank_only = any(b.module == "bank_stock" for b in entry.policy.behaviors) and bool(scenario.alliance_banking_targets(al)) and not any(b.module == "score_target" for b in entry.policy.behaviors)
    if primary_human or bank_only:
        allowed = routes.get("ALLOWED") or {}
        allowed_n = sum(int(v) for v in allowed.values()) if isinstance(allowed, Mapping) else 0
        return (allowed_n + banked + int(summary.get("humanShots", 0)) + int(summary.get("humanScored", 0)) + captured) > 0
    return True


def _check_expected_explained(
    scenario, entry, alliance: str, expected_total: float, expected_range: list[float],
    actual_total: float, delta_pts: float, captured: int, shots: int, placed: int, banked: int, other_six: bool,
    *, season=None,
) -> bool:
    if expected_range[0] <= actual_total <= expected_range[1]:
        return True
    if not other_six:
        return False
    if abs(delta_pts) <= max(5.0, 0.08 * max(1.0, expected_total)):
        return True
    tgts = compatible_scoring_targets(entry, scenario)
    recirculates = any(t.resolved_after_score == "return" for t in tgts)
    pool = effective_pool_and_supplies(scenario, entry, alliance)
    if actual_total > expected_range[1]:
        total_scored = shots + placed
        return 0 < total_scored <= captured + int(pool["preload_n"])
    finite_pool = int(pool["finite_pool"])
    if (not recirculates) and finite_pool > 0 and max(captured + int(pool["preload_n"]), shots, placed + banked) >= max(0, finite_pool - 2):
        return True
    init_p = tuple(getattr(scenario, "initial_placements", ()) or ())
    eff_caps = [
        effective_target_capacity(t, season, entry.spec, init_p, alliance=alliance)
        for t in tgts
    ]
    if tgts and all(c is not None for c in eff_caps):
        total_tgt_cap = sum(int(c) for c in eff_caps if c is not None)
        if total_tgt_cap > 0 and max(shots, placed) >= max(0, total_tgt_cap - 1):
            return True
    return False



def _estimate_endgame_budget(scenario, entry) -> tuple[float, float, float, float]:
    spec, pol = entry.spec, entry.policy
    eg_spec = next((b for b in pol.behaviors if b.module == "endgame_climb"), None)
    eg_targets = scenario.alliance_endgame_targets(entry.alliance) if (eg_spec is not None and spec.endgame.enabled) else ()
    if not eg_targets:
        return 0.0, 0.0, 0.0, 0.0
    from .concept_endgame import effective_climb_duration_s, target_matches_robot

    auto_pts = tele_pts = auto_s = tele_s = 0.0
    eg_periods = tuple(p.upper() for p in (spec.endgame.climb_periods or ("TELEOP",)))
    if "AUTO" in eg_periods and any(str(b.params.get("period", "TELEOP")).upper() in ("AUTO", "BOTH") for b in pol.behaviors if b.module == "endgame_climb"):
        a_tgts = [t for t in eg_targets if target_matches_robot(t, spec.endgame, "AUTONOMOUS", spec.max_height_m)]
        if a_tgts:
            auto_pts = float(max(a_tgts, key=lambda t: float(t.points_by_period.get("AUTO", 0.0))).points_by_period.get("AUTO", 15.0))
            auto_s = effective_climb_duration_s(spec.endgame, 1) + 2.2
    if "TELEOP" in eg_periods and any(str(b.params.get("period", "TELEOP")).upper() in ("TELEOP", "BOTH") for b in pol.behaviors if b.module == "endgame_climb"):
        t_tgts = [t for t in eg_targets if target_matches_robot(t, spec.endgame, "DRIVER_OPERATED", spec.max_height_m)]
        if t_tgts:
            best_t = max(t_tgts, key=lambda t: float(t.points_by_period.get("TELEOP", 0.0)))
            tele_pts = float(best_t.points_by_period.get("TELEOP", 10.0))
            n_st = max(1, len(best_t.ladder_keys)) if (spec.endgame.multi_stage and best_t.ladder_keys) else 1
            t_beh = next((b for b in pol.behaviors if b.module == "endgame_climb" and str(b.params.get("period", "TELEOP")).upper() in ("TELEOP", "BOTH")), eg_spec)
            tele_s = max(effective_climb_duration_s(spec.endgame, n_st) + 3.0, 0.80 * float(t_beh.params.get("start_remaining_s", 14.0)))
    return auto_pts, tele_pts, auto_s, tele_s

