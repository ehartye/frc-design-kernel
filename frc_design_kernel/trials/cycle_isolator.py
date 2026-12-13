"""Season-neutral solo-cycle stage decomposition and fault isolator.

Evaluates a solo robot scenario or completed match trace across the 7 canonical
cycle stages (acquire, transit_out, window_wait, aim_solve, deliver,
transit_back, endgame) and isolates physical/AI root causes before 6-bot trials.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from math import acos, degrees, hypot

from .solo_audit import estimate_expected_solo_score, evaluate_solo_expectation

STAGES: tuple[str, ...] = (
    "acquire",
    "transit_out",
    "window_wait",
    "aim_solve",
    "deliver",
    "transit_back",
    "endgame",
)


def _new_stage_buckets() -> dict[str, dict]:
    return {
        name: {
            "stage": name,
            "status": "ok",
            "count": 0,
            "timeS": 0.0,
            "failureCodes": [],
            "rootHints": [],
            "sampleTimestampsS": [],
        }
        for name in STAGES
    }


def _add_ts(bucket: dict, t: float) -> None:
    stamps = bucket["sampleTimestampsS"]
    rt = round(float(t), 2)
    if len(stamps) < 24 and (not stamps or abs(stamps[-1] - rt) >= 0.25):
        stamps.append(rt)


def _flag_stage(bucket: dict, code: str, hint: str, *, status: str = "failed", t: float | None = None) -> None:
    if status == "failed" or (status == "degraded" and bucket["status"] == "ok"):
        bucket["status"] = status
    if code and code not in bucket["failureCodes"]:
        bucket["failureCodes"].append(code)
    if hint and hint not in bucket["rootHints"]:
        bucket["rootHints"].append(hint)
    if t is not None:
        _add_ts(bucket, t)


def _stage_for_action(action: str, latched: bool) -> str | None:
    if latched or action in ("drive_to_endgame", "climb"):
        return "endgame"
    return {
        "collect": "acquire",
        "drive_to_stock": "transit_out",
        "drive_to_point": "transit_out",
        "stage_for_window": "window_wait",
        "deliver": "deliver",
        "ferry_release": "deliver",
        "drive_to_score": "transit_back",
        "drive_to_ferry": "transit_back",
    }.get(action)


def _field_bounds_from_trace(trace: Mapping) -> tuple[float, float, float, float] | None:
    boundary = trace.get("fieldBoundary") or ()
    if len(boundary) < 3:
        return None
    xs = [float(p[0]) for p in boundary]
    ys = [float(p[1]) for p in boundary]
    return (min(xs), max(xs), min(ys), max(ys))


def _count_floor_pieces(fr: Mapping | None, af: Mapping, field_bounds: tuple[float, float, float, float] | None) -> int | None:
    if isinstance(af, Mapping):
        for key in ("remainingPieces", "activeStock"):
            if key in af and af[key] is not None:
                return max(0, int(af[key]))
    if not isinstance(fr, Mapping) or "centersM" not in fr:
        return None
    centers = fr.get("centersM") or ()
    r_poses = fr.get("robotPoses") or {}
    held_robots = [
        tuple(r_poses[rid][:2])
        for rid, rb in (af.get("robots") or {}).items()
        if isinstance(rb, Mapping) and int(rb.get("heldCount", 0)) > 0 and rid in r_poses
    ]
    count = 0
    for c in centers:
        if len(c) < 3:
            continue
        cx, cy, cz = float(c[0]), float(c[1]), float(c[2])
        if not (-0.05 <= cz <= 0.45):
            continue
        if field_bounds is not None:
            bx0, bx1, by0, by1 = field_bounds
            if not (bx0 <= cx <= bx1 and by0 <= cy <= by1):
                continue
        if cz >= 0.18 and any(hypot(cx - rx, cy - ry) <= 0.50 for rx, ry in held_robots):
            continue
        count += 1
    return count


def _pose_tilt_deg(pose: Sequence | None) -> float | None:
    if not isinstance(pose, Sequence) or len(pose) < 7:
        return None
    qx, qy = float(pose[4]), float(pose[5])
    r22 = max(-1.0, min(1.0, 1.0 - 2.0 * (qx * qx + qy * qy)))
    return degrees(acos(r22))


def _scan_ai_and_motion(
    trace: Mapping,
    bot_id: str,
    stages: dict[str, dict],
) -> dict:
    ai_frames = trace.get("aiFrames") or ()
    frames = trace.get("frames") or ()
    frame_by_t = {round(float(fr.get("t", 0.0)), 3): fr for fr in frames if isinstance(fr, Mapping)}
    pos_by_t = {
        t_k: tuple(fr["robotPoses"][bot_id][:2])
        for t_k, fr in frame_by_t.items()
        if bot_id in (fr.get("robotPoses") or {})
    }
    field_bounds = _field_bounds_from_trace(trace)
    summary = trace.get("summary") or {}
    tb = (summary.get("timeBuckets") or {}).get(bot_id) or {}
    duration_s = float(trace.get("durationS", 0.0))
    captured_bot = int((summary.get("capturedCounts") or {}).get(bot_id, 0))
    captured_total = sum(int(v) for v in (summary.get("capturedCounts") or {}).values())
    route_lim = int(tb.get("routeLimitBlocks", 0))
    stock_total = len(trace.get("stockKinds") or ())
    prev_stage = None
    no_elig_s = no_elig_with_stock_s = max_window_wait_s = cur_window_wait_s = 0.0
    ceil_held = 0
    has_pose_quats = False
    transit_peak_pitch = transit_sust_pitch_s = endgame_peak_pitch = endgame_sust_pitch_s = 0.0
    stock_pts: list[tuple[float, tuple[float, float], int]] = []
    aim_stamps: list[float] = []
    no_elig_stamps: list[float] = []
    wait_stamps: list[float] = []

    for idx, af in enumerate(ai_frames):
        t = float(af.get("t", 0.0))
        dt = (float(ai_frames[idx + 1].get("t", t)) - t) if idx + 1 < len(ai_frames) else float(trace.get("stepS", 0.1))
        dt = max(0.0, min(1.0, dt))
        rb = (af.get("robots") or {}).get(bot_id)
        if not isinstance(rb, Mapping):
            continue
        act, reason, fault = str(rb.get("action", "stop")), str(rb.get("reason", "")), rb.get("fault")
        held, latched = int(rb.get("heldCount", 0)), bool(rb.get("latched", False))
        st_name = _stage_for_action(act, latched)
        if st_name is not None:
            if st_name != prev_stage:
                stages[st_name]["count"] += 1
                _add_ts(stages[st_name], t)
            if st_name == "deliver" and prev_stage != "deliver":
                stages["aim_solve"]["count"] += 1
                _add_ts(stages["aim_solve"], t)
        if fault == "ceiling-escape" and held > 0:
            ceil_held += 1
        fr = frame_by_t.get(round(t, 3))
        tilt = _pose_tilt_deg((fr.get("robotPoses") or {}).get(bot_id)) if isinstance(fr, Mapping) else None
        if tilt is not None:
            has_pose_quats = True
            if st_name == "endgame":
                endgame_peak_pitch = max(endgame_peak_pitch, tilt)
                if tilt > 30.0:
                    endgame_sust_pitch_s += dt
            else:
                transit_peak_pitch = max(transit_peak_pitch, tilt)
                if tilt > 30.0:
                    transit_sust_pitch_s += dt
        if act == "stop" and reason == "no_eligible_behavior" and held == 0:
            no_elig_s += dt
            in_end_tail = captured_bot > 0 and route_lim == 0 and duration_s > 0.0 and t >= duration_s - 8.5
            if not in_end_tail:
                avail = _count_floor_pieces(fr, af, field_bounds)
                has_stock = (not (stock_total > 0 and captured_total >= stock_total)) if avail is None else (avail > 0)
                if has_stock:
                    no_elig_with_stock_s += dt
                    no_elig_stamps.append(t)
        if act == "stage_for_window":
            cur_window_wait_s += dt
            max_window_wait_s = max(max_window_wait_s, cur_window_wait_s)
            wait_stamps.append(t)
        else:
            cur_window_wait_s = 0.0
        if act in ("drive_to_score", "deliver") and held > 0:
            aim_stamps.append(t)
        if act in ("drive_to_stock", "collect") and (pxy := pos_by_t.get(round(t, 3))) is not None:
            stock_pts.append((t, pxy, held))
        prev_stage = st_name

    return {
        "no_elig_s": no_elig_s, "no_elig_with_stock_s": no_elig_with_stock_s, "no_elig_stamps": no_elig_stamps,
        "max_window_wait_s": max_window_wait_s, "wait_stamps": wait_stamps, "ceil_held": ceil_held,
        "aim_stamps": aim_stamps, "stock_loop": _detect_stock_loop(stock_pts), "has_pose_quats": has_pose_quats,
        "transit_peak_pitch": transit_peak_pitch, "transit_sust_pitch_s": transit_sust_pitch_s,
        "endgame_peak_pitch": endgame_peak_pitch, "endgame_sust_pitch_s": endgame_sust_pitch_s,
    }


def _detect_stock_loop(pts: Sequence[tuple[float, tuple[float, float], int]]) -> tuple[float, float] | None:
    n = len(pts)
    for i in range(n):
        t0, _, h0 = pts[i]
        path_m = 0.0
        min_x = max_x = pts[i][1][0]
        min_y = max_y = pts[i][1][1]
        j = i + 1
        while j < n and pts[j][0] - t0 < 12.0:
            if pts[j][0] - pts[j - 1][0] > 1.5 or pts[j][2] > h0:
                break
            px, py = pts[j][1]
            prev_x, prev_y = pts[j - 1][1]
            path_m += hypot(px - prev_x, py - prev_y)
            min_x, max_x = min(min_x, px), max(max_x, px)
            min_y, max_y = min(min_y, py), max(max_y, py)
            j += 1
        if j - 1 > i and pts[j - 1][0] - t0 >= 10.0 and pts[j - 1][2] <= h0:
            span_m = hypot(max_x - min_x, max_y - min_y)
            if path_m >= 6.5 and span_m <= 1.65 and path_m / max(0.25, span_m) >= 4.5:
                return (pts[i][0], pts[j - 1][0])
    return None


def _apply_stage_times(stages: dict[str, dict], tb: Mapping) -> None:
    stages["acquire"]["timeS"] = round(float(tb.get("acquireS", 0.0)), 2)
    stages["transit_out"]["timeS"] = round(float(tb.get("travelEmptyS", 0.0)), 2)
    stages["window_wait"]["timeS"] = round(float(tb.get("windowWaitS", 0.0)), 2)
    stages["deliver"]["timeS"] = round(float(tb.get("deliverS", 0.0)), 2)
    stages["transit_back"]["timeS"] = round(float(tb.get("travelLoadedS", 0.0)), 2)
    stages["endgame"]["timeS"] = round(float(tb.get("endgameS", 0.0)), 2)


def _diagnose_stages(trace: Mapping, bot_id: str, stages: dict[str, dict], scan: dict) -> None:
    summary = trace.get("summary") or {}
    duration_s = float(trace.get("durationS", 0.0))
    tb = (summary.get("timeBuckets") or {}).get(bot_id) or {}
    _apply_stage_times(stages, tb)

    captured = int((summary.get("capturedCounts") or {}).get(bot_id, 0))
    shots = int((summary.get("shotCounts") or {}).get(bot_id, 0))
    placed = int((summary.get("placedCounts") or {}).get(bot_id, 0))
    ranged_shots = max(0, shots - placed)
    passages = int((summary.get("openingPassages") or {}).get(bot_id, 0))
    missed = (summary.get("missedShots") or {}).get(bot_id) or {}
    missed_rim = int(missed.get("rimOrWallCollision", 0))
    peak_pitch = float((summary.get("peakPitchDeg") or {}).get(bot_id, 0.0))
    sust_pitch = float((summary.get("sustainedPitchSec") or {}).get(bot_id, 0.0))
    latched_at = (summary.get("latchedAtS") or {}).get(bot_id)
    refusals = (summary.get("refusedCorridors") or {}).get(bot_id) or ()
    qc = summary.get("matchQc") or {}
    qc_fails = [f for f in (qc.get("failures") or ()) if f.get("robot") in (bot_id, None)]

    confirm_to = int(tb.get("confirmTimeouts", 0))
    traffic_esc = int(tb.get("trafficEscapes", 0))
    corridor_blk = int(tb.get("corridorBlocks", 0))
    no_sols = int(tb.get("noSolutions", 0))
    lz_refusals = int(tb.get("launchZoneRefusals", 0))
    obs_ov = int(tb.get("obstacleOverlapFrames", 0))
    ceil_esc = int(tb.get("ceilingEscapes", 0))
    route_lim = int(tb.get("routeLimitBlocks", 0))

    if route_lim > 0 or scan["no_elig_with_stock_s"] >= 2.0 or (duration_s >= 10.0 and captured == 0 and (trace.get("stockKinds") or scan["no_elig_with_stock_s"] > 0)):
        tgt_st = "transit_out" if route_lim > 0 and stages["transit_out"]["timeS"] > 0 else "acquire"
        t_hint = scan["no_elig_stamps"][0] if scan["no_elig_stamps"] else None
        _flag_stage(stages[tgt_st], "no_reachable_stock", "Verify stock_selector.areas max_route_m and corridor connectivity to stock.", t=t_hint)

    qc_loop_stock = any(f.get("code") == "robot_loop_without_progress" and "stage_for_window" not in str(f.get("detail", "")) and "score" not in str(f.get("detail", "")) for f in qc_fails)
    if confirm_to >= 3 or traffic_esc >= 5 or scan["stock_loop"] is not None or qc_loop_stock:
        t_loop = scan["stock_loop"][0] if scan["stock_loop"] is not None else None
        _flag_stage(stages["acquire"], "pickup_oscillation", "Check cluster hysteresis and wall-safe traffic escape near stock/chutes.", t=t_loop)
    elif confirm_to >= 1:
        _flag_stage(stages["acquire"], "", f"Observed {confirm_to} confirm timeout(s) during acquisition.", status="degraded")

    height_refused = any(r.get("reason") in ("height_blocked", "ceiling_zone_blocked") for r in refusals if isinstance(r, Mapping))
    if ceil_esc > 0 or corridor_blk > 0 or (height_refused and (route_lim > 0 or captured == 0 or (captured > 0 and shots == 0))):
        st_h = "transit_back" if (scan["ceil_held"] > 0 or (captured > 0 and shots == 0)) else "transit_out"
        _flag_stage(stages[st_h], "corridor_height_blocked", "Robot stowed/upright height or ceiling zone blocks primary corridor.", t=(stages[st_h]["sampleTimestampsS"][0] if stages[st_h]["sampleTimestampsS"] else None))

    qc_pitch = any(f.get("code") == "excessive_pitch_flip" for f in qc_fails)
    if scan["has_pose_quats"]:
        tp, ts = scan["transit_peak_pitch"], scan["transit_sust_pitch_s"]
        ep, es = scan["endgame_peak_pitch"], scan["endgame_sust_pitch_s"]
        if tp > 35.0 or ts >= 0.75 or (tp > 25.0 and (obs_ov > 0 or traffic_esc >= 2)):
            st_p = "transit_back" if stages["transit_back"]["timeS"] >= stages["transit_out"]["timeS"] and stages["transit_back"]["timeS"] > 0 else "transit_out"
            _flag_stage(stages[st_p], "ramp_pitch_snag", f"High 3D transit chassis pitch ({tp:.1f} deg); enforce ramp_approach_speed_cap and check ground clearance.")
        elif tp > 25.0:
            _flag_stage(stages["transit_out"], "", f"Elevated transit ramp pitch {tp:.1f} deg.", status="degraded")
        if ep > 35.0 or es >= 0.75:
            _flag_stage(stages["endgame"], "endgame_climb_instability", f"Excessive chassis tilt during endgame climb/latch ({ep:.1f} deg, {es:.2f}s > 30 deg).")
    elif peak_pitch > 35.0 or sust_pitch >= 0.75 or qc_pitch or (peak_pitch > 25.0 and (obs_ov > 0 or traffic_esc >= 2)):
        st_p = "endgame" if stages["endgame"]["timeS"] > 0 and latched_at is None else ("transit_back" if stages["transit_back"]["timeS"] >= stages["transit_out"]["timeS"] and stages["transit_back"]["timeS"] > 0 else "transit_out")
        _flag_stage(stages[st_p], "ramp_pitch_snag", f"High 3D chassis pitch ({peak_pitch:.1f} deg); enforce ramp_approach_speed_cap and check ground clearance.")
    elif peak_pitch > 25.0:
        _flag_stage(stages["transit_out"], "", f"Elevated ramp pitch {peak_pitch:.1f} deg.", status="degraded")

    qc_win_stall = any(f.get("code") == "robot_loop_without_progress" and "stage_for_window" in str(f.get("detail", "")) for f in qc_fails)
    win_wait = max(stages["window_wait"]["timeS"], scan["max_window_wait_s"])
    if win_wait >= 6.0 or qc_win_stall:
        _flag_stage(stages["window_wait"], "window_stall_no_fallback", "Closed scoring window caused >=6s stationary wait; enable solo ferry/patrol fallback.", t=(scan["wait_stamps"][0] if scan["wait_stamps"] else None))
    elif win_wait >= 3.5:
        _flag_stage(stages["window_wait"], "", f"Window wait lasted {win_wait:.1f}s.", status="degraded")

    qc_shot_fail = any(f.get("code") in ("unintended_low_shot_accuracy", "high_shot_miss_rate") for f in qc_fails)
    if missed_rim > 0 or no_sols > 0 or qc_shot_fail:
        _flag_stage(stages["aim_solve"], "shot_occluded_by_obstacle", "Shot arc occluded by field structure or rim/backboard; re-solve launch pose via spatial_oracle.", t=(scan["aim_stamps"][0] if scan["aim_stamps"] else None))
    if missed_rim > 0 or (ranged_shots >= 10 and passages < 0.50 * ranged_shots and no_sols == 0 and lz_refusals == 0):
        _flag_stage(stages["deliver"], "shot_clipped_rim_or_side", "Launched piece physically clipped rim/side-wall before crossing OpeningPassageWatcher.", t=(stages["deliver"]["sampleTimestampsS"][0] if stages["deliver"]["sampleTimestampsS"] else None))

    if no_sols >= 2 or lz_refusals >= 2 or (captured > 0 and shots == 0 and placed == 0 and (stages["deliver"]["timeS"] + stages["transit_back"]["timeS"]) >= 4.0):
        _flag_stage(stages["aim_solve"], "pose_yaw_unsolvable", "Shooter pose/heading or launch-zone constraint prevented release.", t=(scan["aim_stamps"][0] if scan["aim_stamps"] else None))

    qc_osc = [f for f in qc_fails if f.get("code") == "robot_path_oscillation"]
    if qc_osc:
        w0 = qc_osc[0].get("windowS")
        t_osc = float(w0[0]) if isinstance(w0, Sequence) and w0 else None
        _flag_stage(
            stages["transit_out"],
            "pathing_oscillation",
            "Frequent back-and-forth reversals detected; resolve corridor cost tie, waypoint handoff, or batch-unload hysteresis.",
            t=t_osc,
        )

    if stages["endgame"]["timeS"] >= 1.0 and latched_at is None and (stages["endgame"]["timeS"] >= 4.0 or obs_ov > 0 or duration_s >= 30.0):
        _flag_stage(stages["endgame"], "endgame_approach_blocked", "Robot entered endgame without latching; inspect endgame dock clearance and bar occupancy.", t=(stages["endgame"]["sampleTimestampsS"][0] if stages["endgame"]["sampleTimestampsS"] else None))


def _run_scenario_for_isolation(scenario_or_trace, *, mode: str, seconds: float, seed: int, season, field) -> Mapping:
    if isinstance(scenario_or_trace, tuple) and len(scenario_or_trace) == 3:
        season, field, scenario = scenario_or_trace
    else:
        scenario = scenario_or_trace
    if season is None:
        raise ValueError("season is required when passing a ConceptMatchScenario to isolate_solo_cycle_faults")
    if getattr(scenario, "field_seed", seed) != seed:
        scenario = replace(scenario, field_seed=seed)
    if mode == "physics3d":
        from .concept_mujoco import run_mujoco_concept_match

        return run_mujoco_concept_match(season, field, scenario, seconds=seconds, save_frames=True)
    if mode == "kinematic":
        from .concept_kinematic import run_kinematic_concept_match

        return run_kinematic_concept_match(season, field, scenario, seconds=seconds, save_frames=True)
    raise ValueError(f"unsupported simulation mode: {mode!r}")


def isolate_solo_cycle_faults(
    scenario_or_trace,
    bot_id: str = "B1",
    *,
    mode: str = "physics3d",
    seconds: float = 166.0,
    seed: int = 1,
    season=None,
    field=None,
    scenario=None,
) -> dict:
    """Decompose a solo-bot scenario or completed trace into per-stage metrics and fault attributions."""
    orig_scenario = scenario
    if not isinstance(scenario_or_trace, Mapping):
        if isinstance(scenario_or_trace, tuple) and len(scenario_or_trace) == 3:
            season, field, orig_scenario = scenario_or_trace
        elif orig_scenario is None:
            orig_scenario = scenario_or_trace
    trace = (
        scenario_or_trace
        if isinstance(scenario_or_trace, Mapping)
        else _run_scenario_for_isolation(scenario_or_trace, mode=mode, seconds=seconds, seed=seed, season=season, field=field)
    )
    stages = _new_stage_buckets()
    scan = _scan_ai_and_motion(trace, bot_id, stages)
    _diagnose_stages(trace, bot_id, stages, scan)
    stage_list = [stages[s] for s in STAGES]
    all_codes: list[str] = []
    all_hints: list[str] = []
    for st in stage_list:
        for c in st["failureCodes"]:
            if c not in all_codes:
                all_codes.append(c)
        for h in st["rootHints"]:
            if h not in all_hints:
                all_hints.append(h)
    summary = trace.get("summary") or {}
    qc = summary.get("matchQc") or {}
    qc_passed = qc.get("passed")
    osc_info = (qc.get("pathOscillation") or {}).get(bot_id) or {}
    failed_any = any(st["status"] == "failed" for st in stage_list)
    report = {
        "botId": bot_id,
        "mode": str(summary.get("mode", mode)),
        "durationS": float(trace.get("durationS", seconds)),
        "passed": (not failed_any) and (qc_passed is not False),
        "stages": stage_list,
        "failureCodes": all_codes,
        "rootHints": all_hints,
        "pathOscillation": osc_info,
        "summary": {
            "blueMatchPoints": summary.get("blueMatchPoints", 0),
            "redMatchPoints": summary.get("redMatchPoints", 0),
            "captured": (summary.get("capturedCounts") or {}).get(bot_id, 0),
            "shots": (summary.get("shotCounts") or {}).get(bot_id, 0),
            "openingPassages": (summary.get("openingPassages") or {}).get(bot_id, 0),
            "missedShots": (summary.get("missedShots") or {}).get(bot_id, {}),
            "peakPitchDeg": (summary.get("peakPitchDeg") or {}).get(bot_id, 0.0),
            "matchQcPassed": qc_passed,
        },
    }
    if orig_scenario is not None:
        report["expectedSolo"] = estimate_expected_solo_score(orig_scenario, bot_id, seconds=seconds, season=season, field=field)
        report["soloAudit"] = evaluate_solo_expectation(orig_scenario, trace, bot_id, seconds=seconds, season=season, field=field)
    return report
