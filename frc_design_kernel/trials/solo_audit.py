"""Season-neutral solo-study expectation estimator and 7-invariant audit evaluator."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import hypot
from typing import Any

from .concept_human_routes_qc import HP_FAIL_CODES, audit_human_players_qc
from .concept_season_env import extract_traversable_ramps, ramp_surface_at
from .corridor_cache import dist_pt_seg
from .solo_audit_scoring import (
    allocate_scored_points,
    compatible_scoring_targets,
    effective_pool_and_supplies,
    resolve_phase_windows,
    target_piece_points,
)
from .role_types import match_policy_area

_CLIMB_TOKENS = ("climb", "endgame", "hang", "park", "latch")
_RAMP_TOKENS = ("ramp", "bump", "ridge")
_FLAT_TOKENS = ("underpass", "flat", "trench", "tunnel")


def _primary_lane_and_travel(
    scenario, entry, score_xy: tuple[float, float], stock_pool: Sequence = (), feed_sups: Sequence = (),
) -> tuple[str, float]:
    """Compute fastest corridor tag and round-trip travel time between ``score_xy`` and primary stock."""
    env = entry.spec.to_envelope()
    src_stock = stock_pool if stock_pool else scenario.stock
    pts = [(s.at_xyz[0], s.at_xyz[1]) for s in src_stock]
    if not pts:
        sups = feed_sups or [sup for sup in scenario.staffed_supplies if sup.alliance == entry.alliance]
        pts = [(sup.drop_xyz[0], sup.drop_xyz[1]) for sup in sups if sup.alliance == entry.alliance]
    if not pts:
        return "local", 3.0
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    margin = float(getattr(scenario, "clearance_margin_m", 0.02))
    r_out = scenario.graph.plan_route(score_xy, (cx, cy), env, margin_m=margin)
    r_in = scenario.graph.plan_route((cx, cy), score_xy, env, margin_m=margin)
    tags = [t for t in (*getattr(r_out, "edge_tags", ()), *getattr(r_in, "edge_tags", ())) if t]
    lane = max(set(tags), key=tags.count) if tags else "direct"
    one_way = r_out.travel_s if r_out.status == "reachable" else hypot(cx - score_xy[0], cy - score_xy[1]) / max(1.0, env.speed_mps)
    return lane, max(1.6, float(one_way) + float(r_in.travel_s if r_in.status == "reachable" else one_way))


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


def estimate_expected_solo_score(scenario, bot_id: str = "B1", *, seconds: float = 166.0, season=None, field=None) -> dict[str, Any]:
    """Compute first-principles analytical expected solo score range and physical floors before simulation."""
    del field
    entry = next((r for r in scenario.robots if r.id == bot_id), scenario.robots[0])
    spec, pol, al = entry.spec, entry.policy, entry.alliance
    targets = compatible_scoring_targets(entry, scenario)
    tgt = max(targets, key=lambda t: float(getattr(t, "priority", 1.0))) if targets else None
    out, inp = spec.output, spec.intake
    eff_in_s = scenario.rate_limits.effective_intake_s(inp.seconds_per_piece)[0] if scenario.rate_limits else inp.seconds_per_piece
    eff_out_s = scenario.rate_limits.effective_fire_s(out.seconds_per_piece)[0] if scenario.rate_limits else out.seconds_per_piece
    if tgt is not None and out.kind == "place" and getattr(out, "lift_rate_mps", None):
        eff_out_s = eff_out_s + max(0.0, float(tgt.center_xyz[2]) - spec.stowed_height_m) / float(out.lift_rate_mps)
    eff_acc = min(1.0, (0.5 * (float(out.success_fraction) + float(out.moving_success_fraction)) if out.fires_while_moving else float(out.success_fraction)) * float(getattr(scenario, "accuracy_scale", 1.0)))

    pool = effective_pool_and_supplies(scenario, entry, al)
    preload_n, elig_stock, feed_sups, direct_sups = pool["preload_n"], pool["eligible_stock"], pool["feed_sups"], pool["direct_sups"]
    primary_lane, rt_travel_s = _primary_lane_and_travel(scenario, entry, tgt.shoot_xy if tgt is not None else entry.start_xy, elig_stock, feed_sups)
    auto_s, open_tele_s, closed_tele_s = resolve_phase_windows(season, seconds)
    auto_climb_pts, tele_climb_pts, auto_climb_s, tele_climb_s = _estimate_endgame_budget(scenario, entry)

    recirculates = any(t.resolved_after_score == "return" for t in targets)
    finite_pool = int(pool["finite_pool"])
    acq_s = eff_in_s + 0.38 + (0.30 if len(elig_stock) <= 30 else 0.0)
    shuttle_overhead = (1.2 if out.fires_while_moving else 2.0) if spec.capacity <= 3 else (2.2 if out.fires_while_moving else 3.6)
    eff_fire_s, eff_rt_s = eff_out_s + 0.05, 1.35 * rt_travel_s + shuttle_overhead

    rem_auto_s = max(0.0, max(0.0, auto_s - auto_climb_s - 2.0) - (preload_n * eff_fire_s + 1.2))
    auto_sup_avail = sum(int(s.count) for s in feed_sups if not getattr(s, "blocked_in_auto", False))
    auto_pool = len(elig_stock) + auto_sup_avail
    if spec.capacity <= 3:
        auto_extra_cap = (rem_auto_s / max(1.0, eff_rt_s + spec.capacity * (acq_s + eff_fire_s))) * spec.capacity if rem_auto_s > eff_rt_s else 0.0
        auto_shots = preload_n + min(int(round(auto_extra_cap)), max(0, auto_pool))
    else:
        auto_extra_cap = max(0.0, (rem_auto_s - eff_rt_s) / max(0.35, acq_s + eff_fire_s)) if rem_auto_s > eff_rt_s else 0.0
        auto_shots = preload_n + min(spec.capacity, int(round(auto_extra_cap)), max(0, auto_pool))

    avail_open_s = max(0.0, open_tele_s - tele_climb_s)
    sc_beh = next((b for b in pol.behaviors if b.module == "score_target"), None)
    if spec.capacity <= 3:
        batch = min(spec.capacity, max(1, int(sc_beh.params.get("min_batch", spec.capacity)) if sc_beh else spec.capacity))
    else:
        batch = min(spec.capacity, max(6, min(int(sc_beh.params.get("min_batch", spec.capacity)) if sc_beh else spec.capacity, int(spec.capacity * 0.85))))
    banks_closed = any(b.module == "bank_stock" for b in pol.behaviors) and bool(scenario.alliance_banking_targets(al))
    if banks_closed:
        avail_open_s = max(0.0, avail_open_s * 0.68 - 2.0 * eff_rt_s)
    pre_batches = min(0.0 if banks_closed else (0.5 if any(b.module == "ferry_stock" for b in pol.behaviors) else 1.0), closed_tele_s / max(6.0, batch * acq_s + eff_rt_s)) if closed_tele_s > 4.0 else 0.0
    pre_pieces = min(pre_batches * batch, avail_open_s / max(0.15, eff_fire_s) * 0.65)
    open_cycles = max(0.0, avail_open_s - pre_pieces * eff_fire_s) / max(2.2 if spec.capacity <= 3 else 3.5, eff_rt_s + batch * (acq_s + eff_fire_s))
    raw_tele = pre_pieces + open_cycles * batch
    if not recirculates:
        raw_tele = min(raw_tele, max(0.0, finite_pool - auto_shots))

    auto_piece_pts, tele_piece_pts, _, primary_pts = allocate_scored_points(targets, auto_shots, raw_tele, eff_acc, season, spec)
    human_direct_pts = round(
        sum(min(int(s.count), int((auto_s + open_tele_s) / max(0.8, float(s.interval_s)))) * float(s.throw_success) * primary_pts for s in direct_sups),
        1,
    )
    climb_pts = round(auto_climb_pts + tele_climb_pts, 1)
    total_pts = round(auto_piece_pts + tele_piece_pts + human_direct_pts + climb_pts, 1)
    band = max(14.0, round(0.30 * total_pts, 1))
    return {
        "botId": entry.id, "expectedTotalPts": total_pts,
        "expectedRangePts": [max(0.0, round(total_pts - band, 1)), round(total_pts + band, 1)],
        "expectedAutoPiecePts": auto_piece_pts, "expectedTeleopPiecePts": tele_piece_pts,
        "expectedHumanDirectPts": human_direct_pts, "expectedClimbPts": climb_pts,
        "expectedCycles": round(1.0 + open_cycles, 2), "primaryCorridorTag": primary_lane,
        "roundTripTravelS": round(rt_travel_s, 2), "minPhysicalAcquireSPerPiece": round(eff_in_s, 4),
        "effectiveFireSPerPiece": round(eff_out_s, 4),
    }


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


def _check_lane_fidelity(scenario, frames: Sequence, bot_id: str, primary_lane: str, field) -> tuple[bool, str]:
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

    total_cross = flat_cross + ramp_cross
    ok = not (primary_is_flat and has_both and ((total_cross >= 2 and ramp_cross / total_cross > 0.50) or max_ramp_stall_s >= 4.0))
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
    finite_pool = int(pool["finite_pool"])
    if (not recirculates) and finite_pool > 0 and max(captured + int(pool["preload_n"]), shots, placed + banked) >= max(0, finite_pool - 2):
        return True
    if tgts and all(getattr(t, "max_pieces", None) is not None for t in tgts):
        total_tgt_cap = sum(int(t.max_pieces) for t in tgts)
        if total_tgt_cap > 0 and max(shots, placed) >= max(0, total_tgt_cap - 1):
            return True
    return False


def evaluate_solo_expectation(
    scenario, trace: Mapping[str, Any], bot_id: str = "B1", *, seconds: float = 166.0,
    season=None, field=None, run_id: str | None = None, study_id: str | None = None,
    context_id: str | None = None, candidate_id: str | None = None,
) -> dict[str, Any]:
    """Evaluate a solo trace against analytical expectations and all 7 season-neutral invariants."""
    entry = next((r for r in scenario.robots if r.id == bot_id), scenario.robots[0])
    alliance = str(entry.alliance).upper()
    est = estimate_expected_solo_score(scenario, bot_id, seconds=seconds, season=season, field=field)
    summary = trace.get("summary") or {}
    frames, ai_frames = trace.get("frames") or (), trace.get("aiFrames") or ()
    duration_s = float(trace.get("durationS", seconds))
    auto_s = resolve_phase_windows(season, seconds)[0]

    actual_total = round(float(summary.get("blueMatchPoints" if alliance == "BLUE" else "redMatchPoints", 0.0)), 1)
    expected_total, expected_range = float(est["expectedTotalPts"]), [float(est["expectedRangePts"][0]), float(est["expectedRangePts"][1])]
    delta_pts = round(actual_total - expected_total, 1)
    captured, shots = int((summary.get("capturedCounts") or {}).get(bot_id, 0)), int((summary.get("shotCounts") or {}).get(bot_id, 0))
    placed, banked = int((summary.get("placedCounts") or {}).get(bot_id, 0)), int((summary.get("bankedCounts") or {}).get(bot_id, 0))
    auto_pts, teleop_pts, climb_pts, human_pts = _extract_score_breakdown(scenario, summary, bot_id, alliance, actual_total, auto_s, season=season, spec=entry.spec)

    serial_ok = _check_serial_intake(entry, summary, ai_frames, captured, float(est["minPhysicalAcquireSPerPiece"]))
    qc = summary.get("matchQc") or {}
    osc = (qc.get("pathOscillation") or {}).get(bot_id) or {}
    sharp_rev, uncomm_rev = int(osc.get("sharpReversals", 0)), int(osc.get("uncommandedReversals", 0))
    qc_fails = [f for f in (qc.get("failures") or ()) if isinstance(f, Mapping) and f.get("robot") in (bot_id, None)]
    path_ok = (osc.get("oscillationDetected") is not True) and not any(
        f.get("code") in ("robot_path_oscillation", "robot_loop_without_progress") for f in qc_fails
    )
    primary_lane = str(est.get("primaryCorridorTag") or "direct")
    lane_ok, lane_summary = _check_lane_fidelity(scenario, frames, bot_id, primary_lane, field)
    climb_ok = _check_climb_docking(scenario, entry, summary, frames, float(est.get("expectedClimbPts", 0.0)), duration_s)
    route_ok = _check_route_exercised(scenario, entry, summary, captured, banked, duration_s)

    mannequins = trace.get("mannequins") if trace.get("mannequins") is not None else trace.get("humanMannequins")
    hp_fails, hp_meta = audit_human_players_qc(scenario, mannequins, frames)
    if mannequins is None and isinstance(qc.get("humanPlayers"), Mapping):
        hp_fails = list(hp_fails) + [f for f in (qc.get("failures") or ()) if isinstance(f, Mapping) and f.get("code") in HP_FAIL_CODES]
        hp_meta = dict(qc["humanPlayers"])
    human_ok, min_inward_dot, mannequin_alliances = len(hp_fails) == 0, round(float(hp_meta.get("minInwardFacingDot", 1.0)), 3), list(hp_meta.get("mannequinAlliances") or ())

    other_six = serial_ok and path_ok and lane_ok and climb_ok and route_ok and human_ok
    explained_ok = _check_expected_explained(
        scenario, entry, alliance, expected_total, expected_range, actual_total, delta_pts, captured, shots, placed, banked, other_six,
    )
    checks = (
        ("serial_intake_violation", serial_ok), ("path_smoothness_violation", path_ok),
        ("lane_fidelity_violation", lane_ok), ("climb_docking_violation", climb_ok),
        ("route_exercised_violation", route_ok), ("human_players_violation", human_ok),
        ("expected_vs_actual_unexplained", explained_ok),
    )
    failure_codes = [code for code, passed in checks if not passed]
    all_passed = not failure_codes
    explanation = (
        f"PASS: actual {actual_total:.1f} pts vs expected {expected_total:.1f} [{expected_range[0]:.1f}, {expected_range[1]:.1f}] ({lane_summary})."
        if all_passed
        else f"FAIL ({', '.join(failure_codes)}): actual {actual_total:.1f} pts vs expected {expected_total:.1f} [{expected_range[0]:.1f}, {expected_range[1]:.1f}] ({lane_summary})."
    )
    return {
        "runId": run_id, "studyId": study_id, "contextId": context_id,
        "candidateId": candidate_id or getattr(entry.spec, "concept_id", None) or bot_id, "botId": bot_id,
        "expectedTotalPts": expected_total, "expectedRangePts": expected_range,
        "actualTotalPts": actual_total, "deltaPts": delta_pts,
        "autoPts": auto_pts, "teleopPts": teleop_pts, "climbPts": climb_pts, "humanPts": human_pts,
        "captured": captured, "shots": shots, "placed": placed, "banked": banked,
        "primaryLane": primary_lane, "laneSummary": lane_summary,
        "sharpReversals": sharp_rev, "uncommandedReversals": uncomm_rev,
        "minInwardFacingDot": min_inward_dot, "mannequinAlliances": mannequin_alliances,
        "serialIntakeOk": serial_ok, "pathSmoothnessOk": path_ok, "laneFidelityOk": lane_ok,
        "climbDockingOk": climb_ok, "routeExercisedOk": route_ok, "humanPlayersOk": human_ok,
        "expectedVsActualExplainedOk": explained_ok, "allChecksPassed": all_passed,
        "failureCodes": failure_codes, "explanation": explanation,
    }
