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
    estimate_secondary_track,
    partition_primary_and_secondary_tracks,
    resolve_phase_windows,
    target_piece_points,
)
from .role_types import match_policy_area

_CLIMB_TOKENS = ("climb", "endgame", "hang", "park", "latch")
_RAMP_TOKENS = ("ramp", "bump", "ridge")
_FLAT_TOKENS = ("underpass", "flat", "tunnel")


from .solo_audit_checks import (
    _estimate_endgame_budget,
    _check_climb_docking, _check_expected_explained, _check_lane_fidelity,
    _check_route_exercised, _check_serial_intake, _extract_score_breakdown, _interior_seg,
)

def _release_xy_for_pickup(tgt, out, pickup_xy: tuple[float, float], alliance: str) -> tuple[float, float]:
    """Return the effective shot release point toward ``tgt`` (on-the-move boundary when ``fires_while_moving``)."""
    if tgt is None:
        return pickup_xy
    if getattr(out, "kind", "") != "ranged" or not getattr(out, "fires_while_moving", False):
        return tuple(tgt.shoot_xy)
    tx, ty = float(tgt.center_xyz[0]), float(tgt.center_xyz[1])
    px, py = float(pickup_xy[0]), float(pickup_xy[1])
    v_max = max(2.0, float(getattr(out, "launch_speed_max_mps", 9.0)))
    sx, sy = float(tgt.shoot_xy[0]), float(tgt.shoot_xy[1])
    d_shoot = hypot(sx - tx, sy - ty)
    r_cap = 0.80 * (v_max * v_max) / 9.80665
    r_fire = max(d_shoot, min(r_cap, max(d_shoot + 1.35, 1.65 * d_shoot), 4.2))
    d = hypot(px - tx, py - ty)
    if d <= 1e-6:
        rx, ry = float(tgt.shoot_xy[0]), float(tgt.shoot_xy[1])
    else:
        frac = min(d, r_fire) / d
        rx, ry = tx + (px - tx) * frac, ty + (py - ty) * frac
    min_x = getattr(tgt, "shoot_zone_min_x_m", None)
    if min_x is not None:
        lim_x = float(min_x)
        if str(alliance).upper() == "BLUE":
            rx = max(rx, lim_x + 0.15)
        else:
            rx = min(rx, -lim_x - 0.15)
    return (rx, ry)


def _segment_travel_s(graph, a_xy: tuple[float, float], b_xy: tuple[float, float], env, margin_m: float) -> tuple[Any, float]:
    r = graph.plan_route(a_xy, b_xy, env, margin_m=margin_m)
    direct_d = hypot(b_xy[0] - a_xy[0], b_xy[1] - a_xy[1])
    spd = max(1.0, float(env.speed_mps))
    if r.status != "reachable":
        return r, direct_d / spd
    travel_s = float(r.travel_s)
    if direct_d <= 3.2 and float(r.distance_m) > 1.8 * max(0.5, direct_d):
        zones = getattr(graph, "ceiling_zones", ()) or ()
        polys = getattr(graph, "solid_polygons", ()) or ()
        blocked_z = bool(zones and segment_crosses_blocked_zone(a_xy, b_xy, zones, env, margin_m=margin_m)[0])
        blocked_p = bool(polys and seg_blocks_shortcut(a_xy, b_xy, polys, max(0.02, env.clearance_m), env.upright_height_m + margin_m, 0.5 * env.width_m + margin_m))
        if not blocked_z and not blocked_p:
            travel_s = min(travel_s, 1.12 * direct_d / spd)
    return r, travel_s


def _primary_lane_and_travel(
    scenario, entry, score_xy: tuple[float, float], stock_pool: Sequence = (), feed_sups: Sequence = (), *, tgt=None, out=None,
) -> tuple[str, float]:
    """Compute fastest corridor tag and round-trip travel time between release point and primary stock."""
    env_out = entry.spec.to_envelope(0)
    env_in = entry.spec.to_envelope(entry.spec.capacity)
    src_stock = list(stock_pool) if stock_pool else ([] if feed_sups else list(scenario.stock))
    from_sups = False
    pts = [(float(s.at_xyz[0]), float(s.at_xyz[1])) for s in src_stock]
    if not pts:
        sups = list(feed_sups) if feed_sups else [sup for sup in scenario.staffed_supplies if sup.alliance == entry.alliance]
        pts = [(float(sup.drop_xyz[0]), float(sup.drop_xyz[1])) for sup in sups if sup.alliance == entry.alliance]
        from_sups = bool(pts)
    if not pts:
        return "local", 3.0
    margin = float(getattr(scenario, "clearance_margin_m", 0.02))
    if from_sups and len(pts) > 1:
        def _sup_eval(pxy: tuple[float, float]):
            ro, to = _segment_travel_s(scenario.graph, score_xy, pxy, env_out, margin)
            ri, ti = _segment_travel_s(scenario.graph, pxy, score_xy, env_in, margin)
            reach = 0 if (ro.status == "reachable" and ri.status == "reachable") else 1
            return (reach, to + ti, pxy, ro, to, ri, ti)
        _, _, (cx, cy), r_out_lane, one_out, r_in_lane, one_in = min((_sup_eval(p) for p in pts), key=lambda row: (row[0], row[1]))
    else:
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        r_out_lane, one_out = _segment_travel_s(scenario.graph, score_xy, (cx, cy), env_out, margin)
        r_in_lane, one_in = _segment_travel_s(scenario.graph, (cx, cy), score_xy, env_in, margin)
    tags = [t for t in (*getattr(r_out_lane, "edge_tags", ()), *getattr(r_in_lane, "edge_tags", ())) if t]
    lane = max(set(tags), key=tags.count) if tags else "direct"
    rel_xy = (
        _release_xy_for_pickup(tgt, out, (cx, cy), entry.alliance)
        if (tgt is not None and out is not None and entry.spec.capacity <= 3)
        else score_xy
    )
    if hypot(rel_xy[0] - score_xy[0], rel_xy[1] - score_xy[1]) > 0.25:
        _, one_out = _segment_travel_s(scenario.graph, rel_xy, (cx, cy), env_out, margin)
        _, one_in = _segment_travel_s(scenario.graph, (cx, cy), rel_xy, env_in, margin)
    return lane, max(1.2 if (out is not None and getattr(out, "fires_while_moving", False)) else 1.6, one_out + one_in)


def _auto_round_trip_s(scenario, entry, tgt, out, elig_stock: Sequence, fallback_rt_s: float) -> float:
    """Estimate round-trip travel for nearest auto pieces (plus on-the-move release cadence when enabled)."""
    if not elig_stock or tgt is None or out is None:
        return fallback_rt_s
    sx0, sy0 = float(entry.start_xy[0]), float(entry.start_xy[1])
    k = max(3, min(len(elig_stock), max(4, int(entry.spec.capacity) * 2)))
    near = sorted(elig_stock, key=lambda s: hypot(s.at_xyz[0] - sx0, s.at_xyz[1] - sy0))[:k]
    env = entry.spec.to_envelope()
    spd = max(1.0, float(env.speed_mps))
    margin = float(getattr(scenario, "clearance_margin_m", 0.02))
    near_xy = [(float(s.at_xyz[0]), float(s.at_xyz[1])) for s in near]
    if len(near_xy) >= 2:
        dists = [hypot(near_xy[i + 1][0] - near_xy[i][0], near_xy[i + 1][1] - near_xy[i][1]) for i in range(len(near_xy) - 1)]
        step_s = max(0.35, min(1.8, (sum(dists) / len(dists)) / spd))
    else:
        step_s = 0.8
    rts = []
    for pxy in near_xy:
        rel_xy = _release_xy_for_pickup(tgt, out, pxy, entry.alliance) if entry.spec.capacity <= 3 else tuple(tgt.shoot_xy)
        if entry.spec.capacity <= 3 and getattr(out, "fires_while_moving", False) and getattr(out, "kind", "") == "ranged" and hypot(rel_xy[0] - pxy[0], rel_xy[1] - pxy[1]) <= 0.35:
            rts.append(step_s)
        else:
            _, t_a = _segment_travel_s(scenario.graph, rel_xy, pxy, env, margin)
            _, t_b = _segment_travel_s(scenario.graph, pxy, rel_xy, env, margin)
            rts.append(max(0.6, t_a + t_b))
    return sum(rts) / len(rts) if rts else fallback_rt_s




def _teleop_open_pieces_and_cycles(
    scenario, entry, tgt, out, avail_open_s: float, pre_pieces: float, batch: int,
    acq_s: float, eff_fire_s: float, eff_rt_s: float, rt_mult: float, shuttle_overhead: float,
    elig_stock: Sequence, feed_sups: Sequence, auto_shots: float, preload_n: int, recirculates: bool,
    prim_cap: int | None = None,
) -> tuple[float, float]:
    rem_s = max(0.0, avail_open_s - pre_pieces * eff_fire_s)
    eff_cap = entry.spec.capacity if prim_cap is None else prim_cap
    cyc_floor = 2.2 if eff_cap <= 3 else 3.5
    cyc_field = max(cyc_floor, eff_rt_s + batch * (acq_s + eff_fire_s))
    if (recirculates and len(elig_stock) > 20) or not elig_stock or not feed_sups:
        cycles = rem_s / cyc_field
        return pre_pieces + cycles * batch, cycles
    rem_field = max(0.0, float(preload_n + len(elig_stock)) - float(auto_shots))
    if rem_field <= 0.0:
        t_field, field_cycles, field_pieces = 0.0, 0.0, 0.0
    else:
        max_field_cycles = rem_field / max(1, batch)
        t_field = min(rem_s, max_field_cycles * cyc_field)
        field_cycles = t_field / cyc_field
        field_pieces = min(rem_field, field_cycles * batch)
    rem_sup_s = max(0.0, rem_s - t_field)
    if rem_sup_s <= 0.0:
        return pre_pieces + field_pieces, field_cycles
    score_xy = tgt.shoot_xy if tgt is not None else entry.start_xy
    _, sup_rt_s = _primary_lane_and_travel(scenario, entry, score_xy, (), feed_sups, tgt=tgt, out=out)
    avg_interval = sum(float(getattr(s, "interval_s", 1.5)) for s in feed_sups) / max(1, len(feed_sups))
    eff_sup_rt_s = rt_mult * sup_rt_s + shuttle_overhead
    if any(int(getattr(s, "max_uncollected", 0)) >= 1 for s in feed_sups):
        base_sup_cyc = eff_sup_rt_s + batch * (acq_s + eff_fire_s)
        sup_wait_s = max(0.0, avg_interval - base_sup_cyc)
        cyc_sup = max(cyc_floor, base_sup_cyc + sup_wait_s)
    else:
        sup_acq_s = acq_s + min(1.5, 0.45 * max(0.0, avg_interval))
        cyc_sup = max(cyc_floor, eff_sup_rt_s + batch * (sup_acq_s + eff_fire_s))
    sup_cycles = rem_sup_s / cyc_sup
    return pre_pieces + field_pieces + sup_cycles * batch, field_cycles + sup_cycles


def estimate_expected_solo_score(scenario, bot_id: str = "B1", *, seconds: float = 166.0, season=None, field=None) -> dict[str, Any]:
    """Compute first-principles analytical expected solo score range and physical floors before simulation."""
    del field
    entry = next((r for r in scenario.robots if r.id == bot_id), scenario.robots[0])
    spec, pol, al = entry.spec, entry.policy, entry.alliance
    all_targets = compatible_scoring_targets(entry, scenario)
    pool = effective_pool_and_supplies(scenario, entry, al)
    trk = partition_primary_and_secondary_tracks(scenario, entry, all_targets, pool)
    targets = trk["primary_targets"]
    tgt, out, inp = trk["primary_tgt"], trk["primary_out"], trk["primary_inp"]
    prim_cap, preload_n = int(trk["primary_cap"]), int(trk["primary_preload_n"])
    elig_stock, feed_sups, direct_sups = trk["primary_stock"], trk["primary_feed"], trk["primary_direct"]
    finite_pool = int(trk["primary_finite_pool"])

    eff_in_s = scenario.rate_limits.effective_intake_s(inp.seconds_per_piece)[0] if scenario.rate_limits else inp.seconds_per_piece
    eff_out_s = scenario.rate_limits.effective_fire_s(out.seconds_per_piece)[0] if scenario.rate_limits else out.seconds_per_piece
    if tgt is not None and out.kind == "place" and getattr(out, "lift_rate_mps", None):
        eff_out_s = eff_out_s + max(0.0, float(tgt.center_xyz[2]) - spec.stowed_height_m) / float(out.lift_rate_mps)
    eff_acc = min(1.0, (0.5 * (float(out.success_fraction) + float(out.moving_success_fraction)) if out.fires_while_moving else float(out.success_fraction)) * float(getattr(scenario, "accuracy_scale", 1.0)))

    primary_lane, rt_travel_s = _primary_lane_and_travel(
        scenario, entry, tgt.shoot_xy if tgt is not None else entry.start_xy, elig_stock, feed_sups, tgt=tgt, out=out,
    )
    auto_s, open_tele_s, closed_tele_s = resolve_phase_windows(season, seconds)
    auto_climb_pts, tele_climb_pts, auto_climb_s, tele_climb_s = _estimate_endgame_budget(scenario, entry)

    col_beh = next((b for b in pol.behaviors if b.module == "collect_stock"), None)
    recirculates = any(t.resolved_after_score == "return" for t in targets)
    moving_fire = bool(out.fires_while_moving and out.kind == "ranged")
    pile_gap_s = (0.06 if moving_fire else 0.18) if (prim_cap >= 10 and len(elig_stock) > 20) else (0.38 + (0.30 if len(elig_stock) <= 30 else 0.0))
    acq_s = eff_in_s + pile_gap_s
    is_nonhol = str(getattr(spec, "drive_type", "")).lower() in ("differential", "tank")
    single_moving_fire = bool(moving_fire and prim_cap <= 3)
    shuttle_overhead = ((1.0 if single_moving_fire else 2.0) if prim_cap <= 3 else (2.2 if moving_fire else 3.6)) + (1.35 if is_nonhol else 0.0)
    rt_mult = (1.22 if single_moving_fire else 1.35) * (1.18 if is_nonhol else 1.0)
    fire_stall_s = eff_out_s * (0.45 if (moving_fire and not out.requires_stop and (prim_cap <= 3 or out.has_turret)) else 1.0)
    eff_fire_s, eff_rt_s = fire_stall_s + 0.05, rt_mult * rt_travel_s + shuttle_overhead
    auto_rt_s = _auto_round_trip_s(scenario, entry, tgt, out, elig_stock, rt_travel_s)
    eff_auto_rt_s = rt_mult * auto_rt_s + shuttle_overhead

    rem_auto_s = max(0.0, max(0.0, auto_s - auto_climb_s - 1.0) - preload_n * (eff_out_s + 0.05))
    auto_sup_avail = sum(int(s.count) for s in feed_sups if not getattr(s, "blocked_in_auto", False))
    auto_pool = len(elig_stock) + auto_sup_avail
    if prim_cap <= 3:
        auto_extra_cap = (rem_auto_s / max(1.0, eff_auto_rt_s + prim_cap * (acq_s + eff_fire_s))) * prim_cap if rem_auto_s > eff_auto_rt_s else 0.0
        auto_shots = preload_n + min(int(round(auto_extra_cap)), max(0, auto_pool))
    else:
        auto_extra_cap = max(0.0, (rem_auto_s - eff_auto_rt_s) / max(0.35, acq_s + eff_fire_s)) if rem_auto_s > eff_auto_rt_s else 0.0
        auto_shots = preload_n + min(prim_cap, int(round(auto_extra_cap)), max(0, auto_pool))

    avail_open_s = max(0.0, open_tele_s - tele_climb_s)
    sc_beh = next((b for b in pol.behaviors if b.module == "score_target"), None)
    if prim_cap <= 3:
        batch = min(prim_cap, max(1, int(sc_beh.params.get("min_batch", prim_cap)) if sc_beh else prim_cap))
    elif col_beh is not None and len(elig_stock) > 20:
        fill_t = min(prim_cap, int(col_beh.params.get("fill_target", prim_cap)))
        min_b = int(sc_beh.params.get("min_batch", 6)) if sc_beh else 6
        batch = min(prim_cap, max(6, min_b, int(round(fill_t * 0.68))))
    else:
        batch = min(prim_cap, max(6, min(int(sc_beh.params.get("min_batch", prim_cap)) if sc_beh else prim_cap, int(prim_cap * 0.85))))
    prim_time_used_s: float | None = None
    if (not recirculates) and finite_pool > 0:
        rem_prim_tele = max(0.0, float(finite_pool) - float(auto_shots))
        prim_cyc_est = max(2.2 if prim_cap <= 3 else 3.5, eff_rt_s + batch * (acq_s + eff_fire_s))
        est_prim_t = (rem_prim_tele / max(1, batch)) * prim_cyc_est
        if est_prim_t < avail_open_s:
            prim_time_used_s = est_prim_t
    sec_pts_total, sec_time_s = estimate_secondary_track(
        scenario, entry, trk["secondary_targets"], trk["secondary_stock"], avail_open_s,
        prim_cap, season, _primary_lane_and_travel,
        sec_feed=trk.get("secondary_feed", ()), primary_time_used_s=prim_time_used_s,
    )
    avail_open_s = max(0.0, avail_open_s - sec_time_s)
    banks_closed = any(b.module == "bank_stock" for b in pol.behaviors) and bool(scenario.alliance_banking_targets(al))
    if banks_closed:
        closed_only_bank = all(bool(b.params.get("only_when_window_closed", True)) for b in pol.behaviors if b.module == "bank_stock")
        avail_open_s = max(0.0, avail_open_s * 0.85 - eff_rt_s) if closed_only_bank else max(0.0, avail_open_s * 0.68 - 2.0 * eff_rt_s)
    has_ferry = any(b.module == "ferry_stock" for b in pol.behaviors)
    ferry_cap = 1.5 if (has_ferry and len(scenario.robots) == 1) else (0.5 if has_ferry else 1.0)
    pre_batches = min(0.0 if banks_closed else ferry_cap, closed_tele_s / max(6.0, batch * acq_s + eff_rt_s)) if closed_tele_s > 4.0 else 0.0
    pre_pieces = min(pre_batches * batch, avail_open_s / max(0.15, eff_fire_s) * 0.65)
    raw_tele, open_cycles = _teleop_open_pieces_and_cycles(
        scenario, entry, tgt, out, avail_open_s, pre_pieces, batch,
        acq_s, eff_fire_s, eff_rt_s, rt_mult, shuttle_overhead,
        elig_stock, feed_sups, auto_shots, preload_n, recirculates, prim_cap=prim_cap,
    )
    if not recirculates:
        raw_tele = min(raw_tele, max(0.0, finite_pool - auto_shots))

    auto_piece_pts, tele_piece_pts, _, primary_pts = allocate_scored_points(
        targets, auto_shots, raw_tele, eff_acc, season, spec,
        initial_placements=getattr(scenario, "initial_placements", ()), alliance=al,
    )
    tele_piece_pts = round(tele_piece_pts + sec_pts_total, 1)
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
    lane_ok, lane_summary = _check_lane_fidelity(scenario, frames, bot_id, primary_lane, field, entry=entry)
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
        season=season,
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
