"""Season-neutral QA/QC diagnostics for generated conceptual matches.

Detects:
  1. Active robots stuck in spatial loops or stalled without capture/delivery progress.
  2. Offensive ``score_target`` robots finishing a full match with zero deliveries.
  3. An entire alliance recording zero deliveries in its scoring area(s).
  4. An entire multi-robot alliance ignoring a major field stock area (while still
     allowing individual specialist robots to omit an area when a teammate covers it).
  5. Unintended low ranged shot accuracy where realized opening passages collapse far
     below a robot's configured ``success_fraction`` (occluded or wall-bricked shots).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import hypot, sqrt

from .concept_human_routes import audit_human_players_qc
from .role_ai import match_policy_area

DEFENSE_MODULES = frozenset({"defend_zone", "corridor_warden", "source_denier", "pin_and_release"})


def _normalize_area_base(area_id: str) -> str:
    base = area_id.split(" ", 1)[0] if area_id else ""
    if "staging" in base.lower() and "-" in base:
        cur = base
        while "-" in cur and "staging" in cur.lower():
            cur = cur.rsplit("-", 1)[0]
        if "." in cur:
            return cur
    return base


def _active_sample(sample: Mapping, rid: str, alliance: str, *, is_offensive: bool = True) -> bool:
    if not sample.get("enabled", False):
        return False
    if sample.get("latched", {}).get(rid, False):
        return False
    mod = sample.get("modules", {}).get(rid, "")
    if not is_offensive and mod in DEFENSE_MODULES:
        return False
    act = sample.get("actions", {}).get(rid, "")
    if act == "stop":
        active_stock = sample.get("active_stock")
        held_map = sample.get("held")
        if active_stock is None or (active_stock <= 0 and (held_map is None or held_map.get(rid, 0) <= 0)):
            return False
    return True


def _check_robot_loops(
    scenario,
    qc_samples: Sequence[Mapping],
    captured_times: Mapping[str, Sequence[float]],
    released_times: Mapping[str, Sequence[float]],
) -> list[dict]:
    failures: list[dict] = []
    if len(qc_samples) < 8:
        return failures
    for e in scenario.robots:
        rid, al = e.id, e.alliance
        mods = {b.module for b in e.policy.behaviors}
        if not (mods & {"collect_stock", "score_target", "ferry_stock", "bank_stock"}):
            continue
        events_t = sorted([*captured_times.get(rid, ()), *released_times.get(rid, ())])
        pts = [
            (float(s["t"]), s["pos"][rid], str(s.get("actions", {}).get(rid, "")))
            for s in qc_samples
            if rid in s.get("pos", {}) and _active_sample(s, rid, al, is_offensive=True)
        ]
        if len(pts) < 6:
            continue
        found = False
        n = len(pts)
        for i in range(n):
            t0 = pts[i][0]
            j = i + 1
            path_m = 0.0
            min_x = max_x = pts[i][1][0]
            min_y = max_y = pts[i][1][1]
            while j < n and pts[j][0] - t0 < 12.0:
                px, py = pts[j][1]
                prev_x, prev_y = pts[j - 1][1]
                if pts[j][0] - pts[j - 1][0] > 1.5:
                    break
                path_m += hypot(px - prev_x, py - prev_y)
                min_x, max_x = min(min_x, px), max(max_x, px)
                min_y, max_y = min(min_y, py), max(max_y, py)
                j += 1
            if j >= n:
                break
            dt_win = pts[j - 1][0] - t0
            if dt_win < 11.0:
                continue
            if any(t0 <= et <= pts[j - 1][0] for et in events_t):
                continue
            span_m = hypot(max_x - min_x, max_y - min_y)
            if path_m >= 6.5 and span_m <= 1.65 and (path_m / max(0.25, span_m)) >= 4.5:
                failures.append({
                    "code": "robot_loop_without_progress",
                    "robot": rid,
                    "alliance": al,
                    "windowS": [round(t0, 1), round(pts[j - 1][0], 1)],
                    "pathM": round(path_m, 2),
                    "spanM": round(span_m, 2),
                    "detail": f"{rid} oscillated {path_m:.1f} m inside a {span_m:.2f} m box for {dt_win:.1f} s without capture/delivery.",
                })
                found = True
                break
        if found:
            continue
        for i in range(n):
            t0 = pts[i][0]
            j = i + 1
            min_x = max_x = pts[i][1][0]
            min_y = max_y = pts[i][1][1]
            act_counts: dict[str, int] = {pts[i][2]: 1}
            while j < n and pts[j][0] - t0 < 7.0:
                if pts[j][0] - pts[j - 1][0] > 1.5:
                    break
                px, py = pts[j][1]
                min_x, max_x = min(min_x, px), max(max_x, px)
                min_y, max_y = min(min_y, py), max(max_y, py)
                act_counts[pts[j][2]] = act_counts.get(pts[j][2], 0) + 1
                j += 1
            dt_win = pts[j - 1][0] - t0
            if dt_win < 6.5:
                continue
            if any(t0 <= et <= pts[j - 1][0] for et in events_t):
                continue
            span_m = hypot(max_x - min_x, max_y - min_y)
            if span_m < 0.40:
                top_act = max(act_counts.items(), key=lambda kv: kv[1])[0] or "stationary"
                failures.append({
                    "code": "robot_loop_without_progress",
                    "robot": rid,
                    "alliance": al,
                    "windowS": [round(t0, 1), round(pts[j - 1][0], 1)],
                    "pathM": 0.0,
                    "spanM": round(span_m, 2),
                    "detail": f"{rid} stalled ({top_act}) within {span_m:.2f} m for {dt_win:.1f} s without capture/delivery.",
                })
                break
    return failures


def _area_accessible(collector, pts: Sequence[tuple[float, float]], scenario) -> bool:
    graph = getattr(scenario, "graph", None)
    if graph is None or not getattr(graph, "points", None):
        return True
    env = collector.spec.to_envelope()
    margin = float(getattr(scenario, "clearance_margin_m", 0.02))
    step = max(1, len(pts) // 8)
    return any(graph.plan_route(collector.start_xy, pt, env, margin_m=margin).status == "reachable" for pt in pts[::step])


def _check_alliance_major_areas(
    scenario,
    qc_samples: Sequence[Mapping],
    stock_seeds: Sequence,
    captured_ids_by_bot: Mapping[str, Sequence[str]],
    *,
    duration_s: float,
) -> tuple[list[dict], dict]:
    failures: list[dict] = []
    coverage: dict[str, dict] = {}
    if not stock_seeds:
        return failures, coverage
    piece_area: dict[str, str] = {}
    area_points: dict[str, list[tuple[float, float]]] = {}
    sups = getattr(scenario, "staffed_supplies", ()) or ()
    sup_prefixes = tuple(f"{sup.supply_id}-" for sup in sups if getattr(sup, "supply_id", ""))
    bounds_xy = getattr(scenario, "bounds_xy", None)
    has_bounds = isinstance(bounds_xy, (tuple, list)) and len(bounds_xy) == 4
    off_field_keys: set[str] = set()
    for sup in sups:
        if getattr(sup, "area", "") and (getattr(sup, "route_kind", "chute") in ("floor_feed", "over_wall", "over_wall_score") or getattr(sup, "buffer_key", "")):
            norm = _normalize_area_base(sup.area)
            side = sup.area.split(" ")[1] if len(sup.area.split(" ")) >= 2 else "none"
            if norm:
                off_field_keys.add(f"{norm} {side} 1")
    for al in ("BLUE", "RED"):
        for bt in (scenario.alliance_banking_targets(al) if hasattr(scenario, "alliance_banking_targets") else ()):
            if getattr(bt, "key", ""):
                norm = _normalize_area_base(bt.key)
                side = bt.key.split(" ")[1] if len(bt.key.split(" ")) >= 2 else "none"
                if norm:
                    off_field_keys.add(f"{norm} {side} 1")
    for seed in stock_seeds:
        if not getattr(seed, "area", ""):
            continue
        if sup_prefixes and any(str(seed.piece_id).startswith(p) for p in sup_prefixes):
            continue
        sx, sy, sz = float(seed.at_xyz[0]), float(seed.at_xyz[1]), float(seed.at_xyz[2])
        if sz < -0.5:
            continue
        if has_bounds and (sx < bounds_xy[0] - 0.05 or sx > bounds_xy[1] + 0.05 or sy < bounds_xy[2] - 0.05 or sy > bounds_xy[3] + 0.05):
            continue
        norm = _normalize_area_base(seed.area)
        if not norm:
            continue
        side = seed.area.split(" ")[1] if len(seed.area.split(" ")) >= 2 else "none"
        key = f"{norm} {side} 1"
        if key in off_field_keys:
            continue
        piece_area[seed.piece_id] = key
        area_points.setdefault(key, []).append((sx, sy))
    from .concept_metrics import resolve_chute_slots_xy

    for sup in getattr(scenario, "staffed_supplies", ()) or ():
        if not getattr(sup, "area", ""):
            continue
        norm = _normalize_area_base(sup.area)
        if not norm:
            continue
        side = sup.area.split(" ")[1] if len(sup.area.split(" ")) >= 2 else "none"
        key = f"{norm} {side} 1"
        if key in area_points:
            area_points[key].append((float(sup.drop_xyz[0]), float(sup.drop_xyz[1])))
            for sx, sy in resolve_chute_slots_xy(sup):
                area_points[key].append((float(sx), float(sy)))

    for al in ("BLUE", "RED"):
        opp_tag = " red " if al == "BLUE" else " blue "
        al_bots = [e for e in scenario.robots if e.alliance == al]
        collectors = [e for e in al_bots if any(b.module == "collect_stock" for b in e.policy.behaviors)]
        if not collectors:
            continue
        is_solo = len(collectors) == 1
        usable_counts = {k: len(pts) for k, pts in area_points.items() if opp_tag not in f" {k} "}
        total_usable = sum(usable_counts.values())
        if total_usable < 5:
            continue
        al_captured = {pid for e in al_bots for pid in captured_ids_by_bot.get(e.id, ())}
        al_positions = [s["pos"][e.id] for s in qc_samples for e in al_bots if e.id in s.get("pos", {})]
        al_cov: dict[str, dict] = {}
        for area_key, count in sorted(usable_counts.items()):
            share = count / total_usable
            if count < 3 or share < 0.20:
                continue
            pol_bots = [e.id for e in collectors if match_policy_area(area_key, e.policy.areas, opp_tag) is not None]
            cap_count = sum(1 for pid in al_captured if piece_area.get(pid) == area_key)
            pts = area_points[area_key]
            visited = cap_count > 0 or any(
                hypot(rx - sx, ry - sy) <= 1.05
                for rx, ry in al_positions[::2]
                for sx, sy in pts[::max(1, len(pts) // 24)]
            )
            al_cov[area_key] = {"pieces": count, "share": round(share, 3), "policyBots": pol_bots, "captured": cap_count, "visited": visited}
            if is_solo:
                if pol_bots and share >= 0.60 and duration_s >= 45.0 and not visited and _area_accessible(collectors[0], pts, scenario):
                    failures.append({
                        "code": "alliance_ignored_major_stock_area",
                        "alliance": al,
                        "area": area_key,
                        "share": round(share, 3),
                        "detail": f"Solo {al} robot recorded 0 captures and 0 visits in accessible major stock area '{area_key}' ({count}/{total_usable} pieces).",
                    })
            elif not pol_bots:
                failures.append({
                    "code": "alliance_policy_ignores_major_area",
                    "alliance": al,
                    "area": area_key,
                    "share": round(share, 3),
                    "detail": f"Entire {al} alliance ignores major stock area '{area_key}' ({count}/{total_usable} pieces) in stock_selector.areas.",
                })
            elif duration_s >= 45.0 and not visited:
                failures.append({
                    "code": "alliance_ignored_major_stock_area",
                    "alliance": al,
                    "area": area_key,
                    "share": round(share, 3),
                    "detail": f"Entire {al} alliance recorded 0 captures and 0 visits in major stock area '{area_key}' ({count}/{total_usable} pieces).",
                })
        coverage[al] = al_cov
    return failures, coverage


def _check_pitch_stability(scenario, summary: Mapping, qc_samples: Sequence[Mapping]) -> list[dict]:
    peak_map = summary.get("peakPitchDeg") or {}
    sust_map = summary.get("sustainedPitchSec") or {}
    failures: list[dict] = []
    for e in scenario.robots:
        peak = float(peak_map.get(e.id, 0.0))
        sust_s = float(sust_map.get(e.id, 0.0))
        if sust_s <= 0.0 and qc_samples:
            streak, max_streak = 0, 0
            for s in qc_samples:
                p_deg = float((s.get("pitchDeg") or {}).get(e.id, 0.0))
                if p_deg > 30.0:
                    streak += 1
                    max_streak = max(max_streak, streak)
                else:
                    streak = 0
            sust_s = max_streak * 0.25
        if peak > 35.0 or sust_s >= 0.75:
            failures.append({
                "code": "excessive_pitch_flip",
                "robot": e.id,
                "alliance": e.alliance,
                "peakPitchDeg": round(peak, 2),
                "sustainedPitchSec": round(sust_s, 2),
                "detail": (
                    f"{e.id} exceeded 3D stability limits (peakPitchDeg={peak:.1f} deg, "
                    f"sustained>30deg={sust_s:.2f}s)."
                ),
            })
    return failures


def _check_shot_accuracy(scenario, summary: Mapping) -> list[dict]:
    passages = summary.get("openingPassages")
    if not isinstance(passages, Mapping):
        return []
    shots = summary.get("shotCounts", {})
    placed = summary.get("placedCounts", {})
    missed_map = summary.get("missedShots", {})
    acc_scale = float(getattr(scenario, "accuracy_scale", 1.0))
    failures: list[dict] = []
    for e in scenario.robots:
        ranged_outs = [o for o in e.spec.outputs if o.kind == "ranged"]
        ranged_shots = max(0, int(shots.get(e.id, 0)) - int(placed.get(e.id, 0)))
        if not ranged_outs or ranged_shots < 20:
            continue
        base_acc = min((o.moving_success_fraction if o.fires_while_moving else o.success_fraction) for o in ranged_outs)
        exp_acc = min(1.0, base_acc * acc_scale * max(0.45, 1.0 - 2.0 * e.driver.aim_jitter_rad))
        entered = int(passages.get(e.id, 0))
        realized = entered / ranged_shots
        if exp_acc >= 0.45 and realized < 0.45 * exp_acc:
            failures.append({
                "code": "unintended_low_shot_accuracy",
                "robot": e.id,
                "alliance": e.alliance,
                "shots": ranged_shots,
                "entered": entered,
                "realizedAccuracy": round(realized, 3),
                "expectedAccuracy": round(exp_acc, 3),
                "detail": (
                    f"{e.id} entered the target opening on only {entered}/{ranged_shots} "
                    f"({100.0 * realized:.0f}%) ranged shots vs {100.0 * exp_acc:.0f}% "
                    "configured accuracy (occluded or bricked into goal wall)."
                ),
            })
        miss_info = missed_map.get(e.id) if isinstance(missed_map, Mapping) else None
        if isinstance(miss_info, Mapping):
            rim_hits = int(miss_info.get("rimOrWallCollision", 0))
            roll_misses = int(miss_info.get("accuracyRollMiss", 0))
            total_misses = int(miss_info.get("total", max(0, ranged_shots - entered)))
            expected_misses = ranged_shots * (1.0 - exp_acc)
            margin = max(3.0, 2.5 * sqrt(max(0.01, ranged_shots * exp_acc * (1.0 - exp_acc))))
            if rim_hits > 0 and (total_misses > expected_misses + margin or rim_hits >= max(3, int(0.08 * ranged_shots))):
                failures.append({
                    "code": "high_shot_miss_rate",
                    "robot": e.id,
                    "alliance": e.alliance,
                    "shots": ranged_shots,
                    "entered": entered,
                    "rimOrWallCollision": rim_hits,
                    "accuracyRollMiss": roll_misses,
                    "realizedAccuracy": round(realized, 3),
                    "expectedAccuracy": round(exp_acc, 3),
                    "detail": (
                        f"{e.id} suffered {rim_hits} rim/wall obstacle misses out of {total_misses} total misses "
                        f"on {ranged_shots} ranged shots ({100.0 * realized:.0f}% vs {100.0 * exp_acc:.0f}% expected)."
                    ),
                })
    return failures


def _check_path_oscillation(
    scenario,
    qc_samples: Sequence[Mapping],
    captured_times: Mapping[str, Sequence[float]],
    released_times: Mapping[str, Sequence[float]],
) -> tuple[list[dict], dict[str, dict]]:
    """Detect frequent velocity reversals and 4 s back-and-forth pathing thrashing."""
    failures: list[dict] = []
    metrics: dict[str, dict] = {}
    if len(qc_samples) < 8:
        return failures, metrics
    trans_acts = frozenset({"deliver", "ferry_release", "bank_release", "climb", "unlatch"})
    for e in scenario.robots:
        rid, al = e.id, e.alliance
        mods = {b.module for b in e.policy.behaviors}
        if not (mods & {"collect_stock", "score_target", "ferry_stock", "bank_stock"}):
            continue
        events_t = sorted([*captured_times.get(rid, ()), *released_times.get(rid, ())])
        pts = [
            (
                float(s["t"]),
                s["pos"][rid],
                str(s.get("actions", {}).get(rid, "")),
                int((s.get("held") or {}).get(rid, 0)),
                str(s.get("modules", {}).get(rid, "")),
            )
            for s in qc_samples
            if rid in s.get("pos", {}) and _active_sample(s, rid, al, is_offensive=False)
        ]
        if len(pts) < 6:
            continue
        segs: list[tuple[float, float, float, float, str, int, str]] = []
        for i in range(1, len(pts)):
            dt = pts[i][0] - pts[i - 1][0]
            if not (0.10 <= dt <= 1.0):
                continue
            vx = (pts[i][1][0] - pts[i - 1][1][0]) / dt
            vy = (pts[i][1][1] - pts[i - 1][1][1]) / dt
            spd = hypot(vx, vy)
            segs.append((pts[i][0], vx, vy, spd, pts[i][2], pts[i][3], pts[i][4]))
        rev_times: list[float] = []
        uncommanded_times: list[float] = []
        for k in range(1, len(segs)):
            t1, vx1, vy1, s1, a1, h1, _ = segs[k - 1]
            t2, vx2, vy2, s2, a2, h2, _ = segs[k]
            if t2 - t1 > 0.85 or s1 < 0.70 or s2 < 0.70:
                continue
            cos_th = (vx1 * vx2 + vy1 * vy2) / (s1 * s2)
            if cos_th < -0.573:
                rev_times.append(t2)
                near_ev = any(abs(et - t2) <= 0.85 for et in events_t)
                if h1 == h2 and not near_ev and a1 not in trans_acts and a2 not in trans_acts:
                    uncommanded_times.append(t2)
        osc_win = None
        worst_path, worst_net = 0.0, 99.0
        for i in range(len(pts)):
            t0 = pts[i][0]
            j = i + 1
            path_m = 0.0
            while j < len(pts) and pts[j][0] - t0 < 4.0:
                if pts[j][0] - pts[j - 1][0] > 1.0:
                    break
                path_m += hypot(pts[j][1][0] - pts[j - 1][1][0], pts[j][1][1] - pts[j - 1][1][1])
                j += 1
            if j - 1 <= i or pts[j - 1][0] - t0 < 3.5:
                continue
            t1 = pts[j - 1][0]
            if any(t0 <= et <= t1 for et in events_t) or any(pts[k][2] in trans_acts for k in range(i, j)):
                continue
            net_m = hypot(pts[j - 1][1][0] - pts[i][1][0], pts[j - 1][1][1] - pts[i][1][1])
            if path_m > worst_path and net_m <= 0.65:
                worst_path, worst_net = path_m, net_m
            w_revs = sum(1 for rt in rev_times if t0 <= rt <= t1)
            if path_m >= 3.8 and net_m <= 0.45 and w_revs >= 2:
                osc_win = (t0, t1, path_m, net_m, w_revs, pts[i][4], pts[i][2])
                break
        metrics[rid] = {
            "sharpReversals": len(rev_times),
            "uncommandedReversals": len(uncommanded_times),
            "oscillationDetected": osc_win is not None or len(uncommanded_times) >= 5,
            "worst4sPathM": round(worst_path, 2),
            "worst4sNetM": round(worst_net, 2) if worst_path > 0.0 else 0.0,
        }
        if osc_win is not None:
            t0, t1, pm, nm, wr, mod, act = osc_win
            failures.append({
                "code": "robot_path_oscillation",
                "robot": rid,
                "alliance": al,
                "windowS": [round(t0, 1), round(t1, 1)],
                "pathM": round(pm, 2),
                "netDisplacementM": round(nm, 2),
                "reversals": wr,
                "detail": (
                    f"{rid} thrashed back-and-forth {pm:.1f} m for {nm:.2f} m net movement "
                    f"({wr} reversals) in [{t0:.1f}s, {t1:.1f}s] ({mod or act})."
                ),
            })
        elif len(uncommanded_times) >= 5:
            failures.append({
                "code": "robot_path_oscillation",
                "robot": rid,
                "alliance": al,
                "reversals": len(uncommanded_times),
                "timestampsS": [round(ts, 1) for ts in uncommanded_times[:10]],
                "detail": f"{rid} executed {len(uncommanded_times)} uncommanded >125 deg moving reversals without capture/delivery.",
            })
    return failures, metrics


def evaluate_match_qc(
    scenario,
    summary: Mapping,
    qc_samples: Sequence[Mapping],
    stock_seeds: Sequence,
    *,
    captured_log: Mapping[str, Sequence[Mapping]] | None = None,
    released_log: Mapping[str, Sequence[Mapping]] | None = None,
    duration_s: float = 0.0,
    mannequins: Sequence[Mapping] | None = None,
    visual_frames: Sequence[Mapping] | None = None,
) -> dict:
    """Evaluate season-neutral QA/QC checks on a completed match and return a structured verdict."""
    cap_log = captured_log or {}
    rel_log = released_log or {}
    cap_times = {rid: [float(ev["t"]) for ev in evs if "t" in ev] for rid, evs in cap_log.items()}
    rel_times = {rid: [float(ev["t"]) for ev in evs if "t" in ev] for rid, evs in rel_log.items()}
    cap_ids = {rid: [str(ev["piece"]) for ev in evs if "piece" in ev] for rid, evs in cap_log.items()}

    failures: list[dict] = []
    warnings: list[dict] = []
    failures.extend(_check_robot_loops(scenario, qc_samples, cap_times, rel_times))
    osc_fails, osc_metrics = _check_path_oscillation(scenario, qc_samples, cap_times, rel_times)
    failures.extend(osc_fails)

    shots = summary.get("shotCounts", {})
    placed = summary.get("placedCounts", {})
    banked_map = summary.get("bankedCounts") or {}
    if duration_s >= 45.0:
        for e in scenario.robots:
            mods = {b.module for b in e.policy.behaviors}
            has_score = "score_target" in mods
            has_bank = "bank_stock" in mods
            deliv = int(shots.get(e.id, 0)) + int(placed.get(e.id, 0))
            banked = int(banked_map.get(e.id, 0))
            if has_score and ((deliv + banked) == 0 if has_bank else deliv == 0):
                failures.append({
                    "code": "robot_zero_scoring_progress",
                    "robot": e.id,
                    "alliance": e.alliance,
                    "detail": f"{e.id} has score_target enabled but finished a {duration_s:.0f}s match with 0 deliveries.",
                })
            elif has_bank and not has_score and getattr(scenario, "banking_targets", None) and banked == 0:
                failures.append({
                    "code": "robot_zero_scoring_progress",
                    "robot": e.id,
                    "alliance": e.alliance,
                    "detail": f"{e.id} has bank_stock enabled but finished a {duration_s:.0f}s match with 0 banked deliveries.",
                })
        for al in ("BLUE", "RED"):
            al_scorers = [e for e in scenario.robots if e.alliance == al and any(b.module == "score_target" for b in e.policy.behaviors)]
            if not al_scorers:
                continue
            al_deliv = sum(int(shots.get(e.id, 0)) + int(placed.get(e.id, 0)) for e in al_scorers)
            al_banked = sum(int(banked_map.get(e.id, 0)) for e in scenario.robots if e.alliance == al)
            all_bank_capable = all(any(b.module == "bank_stock" for b in e.policy.behaviors) for e in al_scorers)
            if al_deliv == 0 and not (all_bank_capable and al_banked > 0):
                failures.append({
                    "code": "alliance_ignored_scoring_area",
                    "alliance": al,
                    "detail": f"Entire {al} alliance recorded 0 deliveries across a {duration_s:.0f}s match.",
                })

    area_fails, area_cov = _check_alliance_major_areas(scenario, qc_samples, stock_seeds, cap_ids, duration_s=duration_s)
    failures.extend(area_fails)
    failures.extend(_check_pitch_stability(scenario, summary, qc_samples))
    failures.extend(_check_shot_accuracy(scenario, summary))
    hp_fails, hp_metrics = audit_human_players_qc(scenario, mannequins, visual_frames)
    failures.extend(hp_fails)
    passed = len(failures) == 0
    return {
        "passed": passed,
        "status": "PASS" if passed else "FAIL",
        "failureCount": len(failures),
        "warningCount": len(warnings),
        "failures": failures,
        "warnings": warnings,
        "areaCoverage": area_cov,
        "pathOscillation": osc_metrics,
        "humanPlayers": hp_metrics,
    }
