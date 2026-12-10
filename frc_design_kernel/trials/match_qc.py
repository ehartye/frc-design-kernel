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
from math import hypot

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
        if not (mods & {"collect_stock", "score_target", "ferry_stock"}):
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
    for seed in stock_seeds:
        if not getattr(seed, "area", ""):
            continue
        norm = _normalize_area_base(seed.area)
        if not norm:
            continue
        side = seed.area.split(" ")[1] if len(seed.area.split(" ")) >= 2 else "none"
        key = f"{norm} {side} 1"
        piece_area[seed.piece_id] = key
        area_points.setdefault(key, []).append((float(seed.at_xyz[0]), float(seed.at_xyz[1])))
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
        if len(collectors) < 2:
            continue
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
            if not pol_bots:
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


def _check_shot_accuracy(scenario, summary: Mapping) -> list[dict]:
    passages = summary.get("openingPassages")
    if not isinstance(passages, Mapping):
        return []
    shots = summary.get("shotCounts", {})
    placed = summary.get("placedCounts", {})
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
    return failures


def evaluate_match_qc(
    scenario,
    summary: Mapping,
    qc_samples: Sequence[Mapping],
    stock_seeds: Sequence,
    *,
    captured_log: Mapping[str, Sequence[Mapping]] | None = None,
    released_log: Mapping[str, Sequence[Mapping]] | None = None,
    duration_s: float = 0.0,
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

    shots = summary.get("shotCounts", {})
    placed = summary.get("placedCounts", {})
    if duration_s >= 45.0:
        for e in scenario.robots:
            has_score = any(b.module == "score_target" for b in e.policy.behaviors)
            deliv = int(shots.get(e.id, 0)) + int(placed.get(e.id, 0))
            if has_score and deliv == 0:
                failures.append({
                    "code": "robot_zero_scoring_progress",
                    "robot": e.id,
                    "alliance": e.alliance,
                    "detail": f"{e.id} has score_target enabled but finished a {duration_s:.0f}s match with 0 deliveries.",
                })
        for al in ("BLUE", "RED"):
            al_scorers = [e for e in scenario.robots if e.alliance == al and any(b.module == "score_target" for b in e.policy.behaviors)]
            if not al_scorers:
                continue
            al_deliv = sum(int(shots.get(e.id, 0)) + int(placed.get(e.id, 0)) for e in al_scorers)
            if al_deliv == 0:
                failures.append({
                    "code": "alliance_ignored_scoring_area",
                    "alliance": al,
                    "detail": f"Entire {al} alliance recorded 0 deliveries across a {duration_s:.0f}s match.",
                })

    area_fails, area_cov = _check_alliance_major_areas(scenario, qc_samples, stock_seeds, cap_ids, duration_s=duration_s)
    failures.extend(area_fails)
    failures.extend(_check_shot_accuracy(scenario, summary))
    passed = len(failures) == 0
    return {
        "passed": passed,
        "status": "PASS" if passed else "FAIL",
        "failureCount": len(failures),
        "warningCount": len(warnings),
        "failures": failures,
        "warnings": warnings,
        "areaCoverage": area_cov,
    }
