"""Motion-QC loop, pitch-stability, and 4 s oscillation diagnostics for conceptual matches."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import hypot

DEFENSE_MODULES = frozenset({"defend_zone", "corridor_warden", "source_denier", "pin_and_release", "shot_blocker"})
EXEMPT_WAIT_ACTIONS = frozenset({"stop", "idle", "wait", "stage_for_window"})
EXEMPT_WAIT_REASONS = frozenset({
    "scoring_window_closed",
    "window_closed_hold",
    "all_bays_saturated",
    "bays_saturated",
    "no_compatible_target",
    "stock_exhausted",
    "no_reachable_stock",
    "waiting_for_endgame",
    "idle_endgame_wait",
    "endgame_latched",
    "waiting_active_window",
    "waiting_patrol",
    "no_eligible_behavior",
})


def active_sample(sample: Mapping, rid: str, alliance: str, *, is_offensive: bool = True) -> bool:
    """Return True when ``rid`` is actively controlled and unlatched at ``sample``."""
    del alliance
    if not sample.get("enabled", False):
        return False
    if sample.get("latched", {}).get(rid, False):
        return False
    mod = sample.get("modules", {}).get(rid, "")
    if not is_offensive and mod in DEFENSE_MODULES:
        return False
    act = sample.get("actions", {}).get(rid, "")
    if act in EXEMPT_WAIT_ACTIONS:
        reason = str((sample.get("reasons") or {}).get(rid, "") or "")
        if reason in EXEMPT_WAIT_REASONS:
            return False
        if act == "stop":
            active_stock = sample.get("active_stock")
            held_map = sample.get("held")
            if active_stock is None or (active_stock <= 0 and (held_map is None or held_map.get(rid, 0) <= 0)):
                return False
    return True


def check_robot_loops(
    scenario,
    qc_samples: Sequence[Mapping],
    captured_times: Mapping[str, Sequence[float]],
    released_times: Mapping[str, Sequence[float]],
) -> list[dict]:
    """Detect active robots trapped in 12 s bounding-box loops or 6.5 s stalls without progress."""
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
            (float(s["t"]), s["pos"][rid], str(s.get("actions", {}).get(rid, "")), str(s.get("modules", {}).get(rid, "")), float((s.get("liftExtM") or {}).get(rid, 0.0)))
            for s in qc_samples
            if rid in s.get("pos", {}) and active_sample(s, rid, al, is_offensive=True)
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
            if dt_win < 11.0 or any(t0 <= et <= pts[j - 1][0] for et in events_t):
                continue
            span_m = hypot(max_x - min_x, max_y - min_y)
            if path_m >= 6.5 and span_m <= 1.65 and (path_m / max(0.25, span_m)) >= 4.5:
                cx, cy = 0.5 * (min_x + max_x), 0.5 * (min_y + max_y)
                failures.append({
                    "code": "robot_loop_without_progress",
                    "robot": rid,
                    "alliance": al,
                    "windowS": [round(t0, 1), round(pts[j - 1][0], 1)],
                    "locationXy": [round(cx, 2), round(cy, 2)],
                    "module": pts[i][3],
                    "action": pts[i][2],
                    "pathM": round(path_m, 2),
                    "spanM": round(span_m, 2),
                    "detail": (
                        f"{rid} oscillated {path_m:.1f} m inside a {span_m:.2f} m box at ({cx:.2f}, {cy:.2f}) "
                        f"for {dt_win:.1f} s ({pts[i][3] or pts[i][2]}) without capture/delivery."
                    ),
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
            min_lift = max_lift = pts[i][4]
            act_counts: dict[str, int] = {pts[i][2]: 1}
            while j < n and pts[j][0] - t0 < 7.0:
                if pts[j][0] - pts[j - 1][0] > 1.5:
                    break
                px, py = pts[j][1]
                min_x, max_x = min(min_x, px), max(max_x, px)
                min_y, max_y = min(min_y, py), max(max_y, py)
                min_lift, max_lift = min(min_lift, pts[j][4]), max(max_lift, pts[j][4])
                act_counts[pts[j][2]] = act_counts.get(pts[j][2], 0) + 1
                j += 1
            dt_win = pts[j - 1][0] - t0
            if dt_win < 6.5 or any(t0 <= et <= pts[j - 1][0] for et in events_t):
                continue
            span_m = hypot(max_x - min_x, max_y - min_y)
            if span_m < 0.40:
                cx, cy = 0.5 * (min_x + max_x), 0.5 * (min_y + max_y)
                top_act = max(act_counts.items(), key=lambda kv: kv[1])[0] or "stationary"
                if top_act == "deliver" and (max_lift - min_lift) >= 0.25:
                    continue
                failures.append({
                    "code": "robot_loop_without_progress",
                    "robot": rid,
                    "alliance": al,
                    "windowS": [round(t0, 1), round(pts[j - 1][0], 1)],
                    "locationXy": [round(cx, 2), round(cy, 2)],
                    "module": pts[i][3],
                    "action": top_act,
                    "pathM": 0.0,
                    "spanM": round(span_m, 2),
                    "detail": (
                        f"{rid} stalled ({top_act}) at ({cx:.2f}, {cy:.2f}) within {span_m:.2f} m "
                        f"for {dt_win:.1f} s without capture/delivery."
                    ),
                })
                break
    return failures


def check_pitch_stability(scenario, summary: Mapping, qc_samples: Sequence[Mapping]) -> list[dict]:
    """Flag robots exceeding 35 deg peak pitch or >= 0.75 s sustained > 30 deg tilt."""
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


_TRANS_ACTS = frozenset({"deliver", "ferry_release", "bank_release", "climb", "unlatch"})


def _analyze_robot_oscillation(pts: list[tuple], events_t: Sequence[float]) -> tuple[list[float], list[tuple], tuple | None, float, float]:
    segs: list[tuple[float, float, float, float, str, int, str, tuple[float, float]]] = []
    for i in range(1, len(pts)):
        dt = pts[i][0] - pts[i - 1][0]
        if not (0.10 <= dt <= 1.0):
            continue
        vx = (pts[i][1][0] - pts[i - 1][1][0]) / dt
        vy = (pts[i][1][1] - pts[i - 1][1][1]) / dt
        segs.append((pts[i][0], vx, vy, hypot(vx, vy), pts[i][2], pts[i][3], pts[i][4], pts[i][1]))
    rev_times: list[float] = []
    uncommanded: list[tuple[float, tuple[float, float], str, str]] = []
    for k in range(1, len(segs)):
        t1, vx1, vy1, s1, a1, h1, _, _ = segs[k - 1]
        t2, vx2, vy2, s2, a2, h2, m2, xy2 = segs[k]
        if t2 - t1 > 0.85 or s1 < 0.45 or s2 < 0.45:
            continue
        if (vx1 * vx2 + vy1 * vy2) / (s1 * s2) < -0.573:
            rev_times.append(t2)
            near_ev = any(abs(et - t2) <= 0.85 for et in events_t)
            if h1 == h2 and not near_ev and a1 not in _TRANS_ACTS and a2 not in _TRANS_ACTS:
                uncommanded.append((t2, xy2, m2, a2))
    osc_win = None
    worst_path, worst_net = 0.0, 99.0
    for i in range(len(pts)):
        t0 = pts[i][0]
        j = i + 1
        path_m = 0.0
        while j < len(pts) and pts[j][0] - t0 <= 4.5:
            if pts[j][0] - pts[j - 1][0] > 1.0:
                break
            path_m += hypot(pts[j][1][0] - pts[j - 1][1][0], pts[j][1][1] - pts[j - 1][1][1])
            j += 1
        if j - 1 <= i or pts[j - 1][0] - t0 < 3.5:
            continue
        t1 = pts[j - 1][0]
        if any(t0 <= et <= t1 for et in events_t) or any(pts[k][2] in _TRANS_ACTS for k in range(i, j)):
            continue
        net_m = hypot(pts[j - 1][1][0] - pts[i][1][0], pts[j - 1][1][1] - pts[i][1][1])
        if path_m > worst_path and net_m <= 0.65:
            worst_path, worst_net = path_m, net_m
        w_rev_times = [rt for rt in rev_times if t0 <= rt <= t1]
        if (path_m >= 3.8 and net_m <= 0.45 and len(w_rev_times) >= 2) or (
            path_m >= 2.4 and net_m <= 0.32 and len(w_rev_times) >= 3
        ):
            xs = [pts[k][1][0] for k in range(i, j)]
            ys = [pts[k][1][1] for k in range(i, j)]
            osc_win = (t0, t1, path_m, net_m, len(w_rev_times), pts[i][4], pts[i][2], (sum(xs) / len(xs), sum(ys) / len(ys)), w_rev_times)
            break
    return rev_times, uncommanded, osc_win, worst_path, worst_net


def _find_clustered_reversals(
    uncommanded: Sequence[tuple],
    window_s: float = 20.0,
    max_span_m: float = 2.5,
    min_count: int = 4,
) -> list[tuple]:
    """Return the first rolling cluster of ``>= min_count`` reversals inside ``window_s`` and ``max_span_m``."""
    n = len(uncommanded)
    if n < min_count:
        return []
    for i in range(n):
        t0 = uncommanded[i][0]
        win: list[tuple] = []
        for j in range(i, n):
            if uncommanded[j][0] - t0 > window_s:
                break
            win.append(uncommanded[j])
        if len(win) < min_count:
            continue
        for a in range(len(win)):
            ax, ay = win[a][1]
            grp = [
                u for u in win
                if abs(u[1][0] - ax) <= max_span_m and abs(u[1][1] - ay) <= max_span_m
            ]
            if len(grp) >= min_count:
                xs = [u[1][0] for u in grp]
                ys = [u[1][1] for u in grp]
                if max(xs) - min(xs) <= max_span_m and max(ys) - min(ys) <= max_span_m:
                    return grp
    return []


def check_path_oscillation(
    scenario,
    qc_samples: Sequence[Mapping],
    captured_times: Mapping[str, Sequence[float]],
    released_times: Mapping[str, Sequence[float]],
) -> tuple[list[dict], dict[str, dict]]:
    """Detect frequent velocity reversals and 4.5 s back-and-forth pathing thrashing with location/state/timestamp diagnostics."""
    failures: list[dict] = []
    metrics: dict[str, dict] = {}
    if len(qc_samples) < 8:
        return failures, metrics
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
            if rid in s.get("pos", {}) and active_sample(s, rid, al, is_offensive=False)
        ]
        if len(pts) < 6:
            continue
        rev_times, uncommanded, osc_win, worst_path, worst_net = _analyze_robot_oscillation(pts, events_t)
        clustered = _find_clustered_reversals(uncommanded)
        metrics[rid] = {
            "sharpReversals": len(rev_times),
            "uncommandedReversals": len(uncommanded),
            "oscillationDetected": osc_win is not None or bool(clustered),
            "worst4sPathM": round(worst_path, 2),
            "worst4sNetM": round(worst_net, 2) if worst_path > 0.0 else 0.0,
        }
        if osc_win is not None:
            t0, t1, pm, nm, wr, mod, act, loc_xy, w_rts = osc_win
            failures.append({
                "code": "robot_path_oscillation",
                "robot": rid,
                "alliance": al,
                "windowS": [round(t0, 1), round(t1, 1)],
                "locationXy": [round(loc_xy[0], 2), round(loc_xy[1], 2)],
                "module": mod,
                "action": act,
                "timestampsS": [round(ts, 2) for ts in w_rts[:10]],
                "pathM": round(pm, 2),
                "netDisplacementM": round(nm, 2),
                "reversals": wr,
                "detail": (
                    f"{rid} thrashed back-and-forth {pm:.1f} m for {nm:.2f} m net movement "
                    f"({wr} reversals) at ({loc_xy[0]:.2f}, {loc_xy[1]:.2f}) in [{t0:.1f}s, {t1:.1f}s] ({mod or act})."
                ),
            })
        elif clustered:
            cx = sum(u[1][0] for u in clustered) / len(clustered)
            cy = sum(u[1][1] for u in clustered) / len(clustered)
            ts_list = [round(u[0], 2) for u in clustered[:10]]
            state_lbl = clustered[0][2] or clustered[0][3] or "unknown"
            failures.append({
                "code": "robot_path_oscillation",
                "robot": rid,
                "alliance": al,
                "locationXy": [round(cx, 2), round(cy, 2)],
                "module": clustered[0][2],
                "action": clustered[0][3],
                "reversals": len(clustered),
                "timestampsS": ts_list,
                "detail": (
                    f"{rid} executed {len(clustered)} clustered uncommanded >125 deg moving reversals near "
                    f"({cx:.2f}, {cy:.2f}) ({state_lbl}) at t={ts_list} without capture/delivery."
                ),
            })
    return failures, metrics


def compute_retrieval_sweep_metrics(
    scenario,
    qc_samples: Sequence[Mapping],
    captured_times: Mapping[str, Sequence[float]] | None = None,
) -> dict[str, dict]:
    """Summarize per-robot retrieval exits and mean hopper fill fraction at exit (informational)."""
    del captured_times
    out: dict[str, dict] = {}
    for e in scenario.robots:
        rid = e.id
        cap = max(1, int(e.spec.capacity))
        prev_in_collect = False
        fills: list[float] = []
        for s in qc_samples:
            if not s.get("enabled", False):
                prev_in_collect = False
                continue
            act = str((s.get("actions") or {}).get(rid, ""))
            in_collect = act in ("drive_to_stock", "collect")
            if prev_in_collect and not in_collect and act not in ("", "stop"):
                held = int((s.get("held") or {}).get(rid, 0))
                fills.append(min(1.0, max(0.0, held / cap)))
            prev_in_collect = in_collect
        out[rid] = {
            "collectExits": len(fills),
            "meanFillAtExit": round(sum(fills) / len(fills), 3) if fills else 0.0,
        }
    return out
