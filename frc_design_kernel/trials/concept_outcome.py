"""Extended match-outcome summarization for ranking points, award lines, climbs, and human routes."""

from __future__ import annotations

from collections.abc import Mapping


_OUTCOME_RP_ROWS = frozenset({"award.win", "award.tie"})


def _extract_alliance_lines(alliance_score: Mapping | None) -> tuple[float, list[str], list[dict], list[dict], dict[str, float]]:
    if not isinstance(alliance_score, Mapping):
        return 0.0, [], [], [], {}
    mp_lines: list[dict] = []
    rp_lines: list[dict] = []
    award_lines: dict[str, float] = {}
    bonus_rp: list[str] = []
    rp_from_lines = 0.0
    for line in alliance_score.get("lines") or ():
        if not isinstance(line, Mapping):
            continue
        row_id = str(line.get("row") or "")
        amt = line.get("amount")
        q = str(amt.get("q") or "") if isinstance(amt, Mapping) else ""
        si = float(amt.get("si", 0.0)) if isinstance(amt, Mapping) else 0.0
        entry = {
            "row": row_id,
            "term": str(line.get("term") or ""),
            "label": str(line.get("label") or ""),
            "si": round(si, 4),
        }
        if row_id:
            award_lines[row_id] = round(award_lines.get(row_id, 0.0) + si, 4)
        if q == "RankingPoints":
            rp_lines.append(entry)
            rp_from_lines += si
            if si > 0.0 and row_id and row_id not in _OUTCOME_RP_ROWS and row_id not in bonus_rp:
                bonus_rp.append(row_id)
        else:
            mp_lines.append(entry)
    rp_obj = alliance_score.get("ranking_points")
    if isinstance(rp_obj, Mapping) and rp_obj.get("si") is not None:
        total_rp = float(rp_obj["si"])
    else:
        total_rp = rp_from_lines
    return round(total_rp, 4), bonus_rp, mp_lines, rp_lines, award_lines


def _extract_delivery_routes(reading0: Mapping) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {"ALLOWED": {}, "UNRESOLVED": {}, "VIOLATION": {}}
    for v in reading0.get("delivery_verdicts") or ():
        if not isinstance(v, Mapping):
            continue
        status = str(v.get("status") or "UNRESOLVED").upper()
        bucket = out.setdefault(status, {})
        key = str(v.get("route") or v.get("rule") or "unknown")
        bucket[key] = bucket.get(key, 0) + 1
    return out


def _collect_climbs(rids: list[str], st: Mapping) -> dict[str, list[dict]]:
    raw_climbs = st.get("climbs") or {}
    latched_map = st.get("latched") or {}
    latched_keys = st.get("latched_key") or {}
    out: dict[str, list[dict]] = {}
    for rid in rids:
        entries = list(raw_climbs.get(rid) or ())
        if not entries and latched_map.get(rid) is not None:
            entries.append({
                "period": "TELEOP",
                "targetKey": latched_keys.get(rid) or "",
                "levelRank": 1,
                "latchedAtS": round(float(latched_map[rid]), 3),
                "unlatchedAtS": None,
                "awardId": None,
            })
        out[rid] = entries
    return out


def _collect_replay_events(rids: list[str], st: Mapping, climbs: Mapping[str, list[dict]]) -> list[dict]:
    events: list[dict] = []
    for ev in st.get("replay_events") or ():
        if isinstance(ev, Mapping):
            events.append(dict(ev))
    released = st.get("released") or {}
    for rid in rids:
        for rel in released.get(rid) or ():
            if rel.get("kind") == "bank":
                events.append({
                    "kind": "robot_bank",
                    "t": round(float(rel.get("t", 0.0)), 3),
                    "robot": rid,
                    "piece": rel.get("piece"),
                    "routeId": rel.get("route_id", ""),
                    "targetKey": rel.get("target", ""),
                })
    for rid in rids:
        for cl in climbs.get(rid) or ():
            if cl.get("latchedAtS") is not None:
                events.append({
                    "kind": "climb_latch",
                    "t": round(float(cl["latchedAtS"]), 3),
                    "robot": rid,
                    "period": cl.get("period", "TELEOP"),
                    "targetKey": cl.get("targetKey", ""),
                    "levelRank": int(cl.get("levelRank", 1)),
                    "awardId": cl.get("awardId"),
                })
            if cl.get("unlatchedAtS") is not None:
                events.append({
                    "kind": "climb_unlatch",
                    "t": round(float(cl["unlatchedAtS"]), 3),
                    "robot": rid,
                    "period": cl.get("period", "AUTO"),
                    "targetKey": cl.get("targetKey", ""),
                })
    events.sort(key=lambda e: (float(e.get("t", 0.0)), str(e.get("kind", ""))))
    return events


def build_extended_outcome(reading0: Mapping, st: Mapping, rids: list[str]) -> dict:
    """Extract ranking points, award lines, delivery routes, climbs, and replay events from ``reading0`` and ``st``."""
    alliances = (reading0.get("score") or {}).get("alliances") or {}
    blue_rp, blue_bonus, blue_mp_l, blue_rp_l, blue_aw = _extract_alliance_lines(alliances.get("BLUE"))
    red_rp, red_bonus, red_mp_l, red_rp_l, red_aw = _extract_alliance_lines(alliances.get("RED"))
    released = st.get("released") or {}
    raw_banked = st.get("banked") or {}
    banked_counts = {
        rid: int(raw_banked.get(rid, sum(1 for e in (released.get(rid) or ()) if e.get("kind") == "bank")))
        for rid in rids
    }
    climbs = _collect_climbs(rids, st)
    timeline = reading0.get("timeline") or ()
    end_t = max((float(item.get("at", 0.0)) for item in timeline if isinstance(item, Mapping)), default=0.0)
    rp_timeline = [
        {"t": 0.0, "blueRp": 0.0, "redRp": 0.0, "blueBonusRp": [], "redBonusRp": []},
        {
            "t": round(end_t, 3),
            "blueRp": blue_rp,
            "redRp": red_rp,
            "blueBonusRp": list(blue_bonus),
            "redBonusRp": list(red_bonus),
        },
    ]
    return {
        "blueRankingPoints": blue_rp,
        "redRankingPoints": red_rp,
        "bonusRankingPoints": {"BLUE": blue_bonus, "RED": red_bonus},
        "matchPointLines": {"BLUE": blue_mp_l, "RED": red_mp_l},
        "rankingPointLines": {"BLUE": blue_rp_l, "RED": red_rp_l},
        "awardLines": {"BLUE": blue_aw, "RED": red_aw},
        "deliveryRoutes": _extract_delivery_routes(reading0),
        "bankedCounts": banked_counts,
        "climbs": climbs,
        "humanShots": int(st.get("human_shots", 0)),
        "humanScored": int(st.get("human_scored", 0)),
        "rankingPointsTimeline": rp_timeline,
        "replayEvents": _collect_replay_events(rids, st, climbs),
    }


def build_3d_stats(scenario, ctx: Mapping, watchers: Mapping, collect_misses_fn) -> dict:
    """Assemble the stats dictionary passed to ``summarize_match_outcome`` for 3D MuJoCo trials."""
    drivers = ctx["drivers"]
    return {
        "peak_pitch": ctx["peak_pitch"],
        "sustained_pitch_s": ctx["sustained_pitch_s"],
        "peak_height": ctx["peak_height"],
        "peak_ext": ctx["peak_ext"],
        "captured": {e.id: drivers[e.id].captured_log for e in scenario.robots},
        "released": {e.id: drivers[e.id].released_log for e in scenario.robots},
        "opening_passages": {e.id: sum(w.entered_counts.get(e.id, 0) for w in watchers.values()) for e in scenario.robots},
        "missed_shots": collect_misses_fn(watchers),
        "latched": {e.id: drivers[e.id].latched_s for e in scenario.robots},
        "latched_key": {e.id: drivers[e.id].latched_key for e in scenario.robots},
        "climbs": {e.id: list(drivers[e.id].climbs) for e in scenario.robots},
        "banked": dict(ctx.get("banked") or {}),
        "human_shots": int(ctx.get("human_shots", 0)),
        "human_scored": int(ctx.get("human_scored", 0)),
        "replay_events": list(ctx.get("replay_events") or ()),
        "self_hit_count": {e.id: drivers[e.id].self_hit_count for e in scenario.robots},
        "self_hit_log": {e.id: list(drivers[e.id].self_hit_log) for e in scenario.robots},
    }
