"""Season-neutral point-value, finite-pool, and multi-target capacity accounting for solo audits."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from game_model.answers import answers
from game_model.field import Piece, Thing
from game_model.vocab import ThingKind

from .concept_spec import normalize_piece_token, piece_matches
from .role_types import match_policy_area


def resolve_phase_windows(season, seconds: float) -> tuple[float, float, float]:
    """Return ``(auto_s, open_teleop_s, closed_teleop_s)`` from native season clock or generic defaults."""
    auto_s, match_s, has_shifts = 20.0, float(seconds), False
    if season is not None and hasattr(season, "of_type"):
        ans = answers(season)
        phases = (ans.get("clock") or {}).get("phases") or ()
        if phases:
            try:
                auto_s = float(next(((p.get("end") or {}).get("si", 20.0) for p in phases if p.get("control") == "AUTONOMOUS"), 20.0))
                match_s = float((phases[-1].get("end") or {}).get("si", seconds))
                has_shifts = len(phases) >= 6
            except (KeyError, IndexError, TypeError, ValueError):
                pass
    teleop_s = max(0.0, min(float(seconds), match_s) - auto_s - (3.0 if has_shifts else 0.0))
    return (auto_s, round(0.62 * teleop_s, 1), round(0.38 * teleop_s, 1)) if (has_shifts and teleop_s > 60.0) else (auto_s, round(teleop_s, 1), 0.0)


def _norm_tok(text: str) -> str:
    return str(text).strip().lower().removeprefix("piece.")


def _piece_term_map(season, ans: Mapping[str, Any]) -> dict[str, str]:
    by_id: dict[str, str] = {}
    for row in (ans.get("supply") or {}).get("pieces") or ():
        pid = ((row.get("trace") or {}).get("rows") or [None])[0]
        term = row.get("term")
        if isinstance(pid, str) and isinstance(term, str) and term.strip():
            by_id[_norm_tok(pid)] = term.strip().lower()
    if hasattr(season, "of_type"):
        for pc in season.of_type(Piece):
            term = getattr(pc, "term", None)
            if isinstance(term, str) and term.strip():
                by_id.setdefault(_norm_tok(pc.id), term.strip().lower())
    return by_id


def _thing_lookup_tokens(season, thing_id: str) -> tuple[set[str], list[str]]:
    """Return ``(ancestor_ids, ordered_terms)`` from ``thing_id`` up its ``part_of`` chain."""
    if not thing_id:
        return set(), []
    ids: set[str] = {thing_id}
    terms: list[str] = []
    rows = getattr(season, "rows", None)
    cur_ids = [thing_id]
    seen = {thing_id}
    while cur_ids and isinstance(rows, Mapping):
        nxt_ids: list[str] = []
        for cid in cur_ids:
            row = rows.get(cid)
            if row is None:
                continue
            raw_term = getattr(row, "term", None)
            if isinstance(raw_term, str) and raw_term.strip():
                t_low = raw_term.strip().lower()
                if t_low not in terms:
                    terms.append(t_low)
            for par in getattr(row, "part_of", ()) or ():
                pid = getattr(par, "id", None)
                if pid is None and hasattr(par, "of"):
                    pid = getattr(par.of, "id", None)
                if isinstance(pid, str) and pid and pid not in seen:
                    seen.add(pid)
                    ids.add(pid)
                    nxt_ids.append(pid)
        cur_ids = nxt_ids
    base = thing_id.split(".", 1)[-1].lower()
    for suf in ("-opening", "-pocket", "-top", "-front-edge", "-mouth", "-slot"):
        if base.endswith(suf):
            stem = base[: -len(suf)].replace("-", " ")
            if stem and stem not in terms:
                terms.append(stem)
    if base.replace("-", " ") not in terms:
        terms.append(base.replace("-", " "))
    return ids, terms


_AWARD_CACHE: dict[int, tuple[object, float, dict[str, str], list[dict[str, Any]]]] = {}


def _award_entries(season) -> tuple[float, dict[str, str], list[dict[str, Any]]]:
    hit = _AWARD_CACHE.get(id(season))
    if hit is not None and hit[0] is season:
        return hit[1], hit[2], hit[3]
    ans = answers(season)
    phases = (ans.get("clock") or {}).get("phases") or ()
    auto_end = float(next((p["end"]["si"] for p in phases if p.get("control") == "AUTONOMOUS"), 20.0))
    match_end = float(phases[-1]["end"]["si"]) if phases else 160.0
    p_terms = _piece_term_map(season, ans)
    entries: list[dict[str, Any]] = []
    for aw in (ans.get("scoring") or {}).get("awards") or ():
        val_obj = aw.get("value") or {}
        if val_obj.get("q") != "Points":
            continue
        pts = float(val_obj.get("si", 0.0))
        if pts <= 0.0:
            continue
        ach = aw.get("achievement") or {}
        if ach.get("kind") not in ("EVENT", "STATE"):
            continue
        aw_pieces = {p["term"].strip().lower() for p in (aw.get("pieces") or ()) if isinstance(p.get("term"), str)}
        passage = aw.get("passage")
        if not aw_pieces and passage is None:
            continue
        passage_ids: set[str] = set()
        if isinstance(passage, Mapping):
            for st in ("entry", "detector", "within"):
                st_obj = passage.get(st)
                if isinstance(st_obj, Mapping):
                    for rid in (st_obj.get("trace") or {}).get("rows") or ():
                        passage_ids.add(str(rid))
        tgt_terms: list[str] = []
        for t in aw.get("targets") or ():
            if isinstance(t.get("term"), str) and t["term"].strip():
                tgt_terms.append(t["term"].strip().lower())
            for p in t.get("part_of") or ():
                if isinstance(p.get("term"), str) and p["term"].strip():
                    tgt_terms.append(p["term"].strip().lower())
        periods = aw.get("periods") or ()
        if not periods:
            in_auto, in_tele = True, True
        else:
            in_auto = any(float((p.get("start") or {}).get("si", 0.0)) < auto_end - 0.1 for p in periods)
            in_tele = any(float((p.get("end") or {}).get("si", match_end)) > auto_end + 1.0 for p in periods)
        states = ach.get("states") or ()
        pos_boost = any(bool((st.get("in_state") or {}).get("holds", False)) for st in states if isinstance(st, Mapping))
        entries.append({
            "pts": pts,
            "pieces": aw_pieces,
            "passage_ids": passage_ids,
            "tgt_terms": tuple(dict.fromkeys(tgt_terms)),
            "in_auto": in_auto,
            "in_tele": in_tele,
            "pos_boost": pos_boost,
            "rows": tuple((aw.get("trace") or {}).get("rows") or ()),
        })
    if len(_AWARD_CACHE) >= 16:
        _AWARD_CACHE.clear()
    _AWARD_CACHE[id(season)] = (season, auto_end, p_terms, entries)
    return auto_end, p_terms, entries


def target_piece_points(season, tgt, spec=None) -> tuple[float, float, str]:
    """Return ``(auto_pts, teleop_pts, source)`` from native ``answers(season)['scoring']`` or priority fallback."""
    fallback = max(1.0, float(getattr(tgt, "priority", 1.0))) if tgt is not None else 1.0
    if season is None or tgt is None or not hasattr(season, "of_type"):
        return fallback, fallback, "fallback"
    try:
        _, p_terms, entries = _award_entries(season)
    except (KeyError, IndexError, TypeError, ValueError):
        return fallback, fallback, "fallback"

    key_ids = [
        k.split()[0]
        for k in (getattr(tgt, "opening_key", ""), getattr(tgt, "support_key", ""), getattr(tgt, "zone_key", ""), getattr(tgt, "target_id", ""))
        if k and ("." in k.split()[0] or "-" in k.split()[0])
    ]
    all_anc_ids: set[str] = set()
    ordered_terms: list[str] = []
    for kid in key_ids:
        a_ids, a_terms = _thing_lookup_tokens(season, kid)
        all_anc_ids.update(a_ids)
        for tm in a_terms:
            if tm not in ordered_terms:
                ordered_terms.append(tm)
    raw_pk = tuple(getattr(tgt, "piece_kinds", ()) or ())
    if not raw_pk and spec is not None:
        for out in getattr(spec, "outputs", ()):
            if out.kind == getattr(tgt, "mode", out.kind) and getattr(out, "pieces", ()):
                raw_pk = tuple(out.pieces)
                break
    wanted_pieces = {p_terms.get(_norm_tok(pk), _norm_tok(pk)) for pk in raw_pk}

    scored: list[tuple[tuple[int, int, int], dict[str, Any]]] = []
    for ent in entries:
        if wanted_pieces and ent["pieces"] and not (wanted_pieces & ent["pieces"]):
            continue
        p_match = 0
        if ent["passage_ids"] and (all_anc_ids & ent["passage_ids"]):
            p_match = 3
        else:
            for idx, tm in enumerate(ordered_terms):
                if tm in ent["tgt_terms"]:
                    p_match = max(p_match, 2 if idx < 2 else 1)
                    break
        if p_match == 0 and key_ids:
            row_blob = " ".join(ent["rows"]).lower()
            for tm in ordered_terms[:2]:
                if len(tm) >= 2 and tm in row_blob:
                    p_match = 1
                    break
        if p_match > 0:
            scored.append(((p_match, 0 if not ent["pos_boost"] else 1, -len(ent["tgt_terms"])), ent))

    if not scored:
        return fallback, fallback, "fallback"
    best_rank = max(r[0][0] for r in scored)
    best_ents = [ent for rank, ent in scored if rank[0] == best_rank]

    def _pick_period(flag: str) -> float:
        cands = [e for e in best_ents if e[flag]]
        if not cands:
            return 0.0
        unboosted = [e for e in cands if not e["pos_boost"]]
        pool = unboosted or cands
        return float(min(e["pts"] for e in pool))

    auto_pts = _pick_period("in_auto")
    tele_pts = _pick_period("in_tele")
    if auto_pts == 0.0 and tele_pts > 0.0 and not any(e["in_auto"] for e in best_ents):
        return 0.0, tele_pts, "answers"
    return (auto_pts or fallback), (tele_pts or auto_pts or fallback), "answers"


def compatible_scoring_targets(entry, scenario) -> tuple:
    """Return alliance scoring targets compatible with at least one robot output port."""
    targets = scenario.alliance_scoring_targets(entry.alliance)
    if not targets:
        return ()
    spec = entry.spec
    compat = []
    for tgt in targets:
        for out in getattr(spec, "outputs", ()):
            if out.kind != tgt.mode:
                continue
            if out.kind == "place" and not (out.place_height_min_m - 0.03 <= tgt.center_xyz[2] <= out.place_height_max_m + 0.03):
                continue
            if tgt.piece_kinds and out.pieces and not any(piece_matches(out.pieces, pk) for pk in tgt.piece_kinds):
                continue
            compat.append(tgt)
            break
    return tuple(compat) if compat else targets


def effective_pool_and_supplies(scenario, entry, alliance: str) -> dict[str, Any]:
    """Compute eligible floor stock, staffed feed/direct supplies, and finite piece pool."""
    pol = entry.policy
    spec = entry.spec
    al_sups = [s for s in getattr(scenario, "staffed_supplies", ()) if str(getattr(s, "alliance", "")).upper() == alliance]
    direct_sups = [s for s in al_sups if getattr(s, "route_kind", "") == "over_wall_score"]
    feed_sups = [s for s in al_sups if getattr(s, "route_kind", "") != "over_wall_score"]
    if hasattr(spec, "matching_input") and hasattr(spec, "can_output_piece"):
        compat_stock = [s for s in scenario.stock if spec.matching_input(s.kind, None) is not None and spec.can_output_piece(s.kind)]
        base_stock = compat_stock if compat_stock else list(scenario.stock)
    else:
        base_stock = list(scenario.stock)
    if getattr(pol, "areas", None):
        opp_tag = " red " if alliance == "BLUE" else " blue "
        elig_stock = [s for s in base_stock if match_policy_area(s.area, pol.areas, opp_tag) is not None]
        elig_feed = [s for s in feed_sups if not s.area or match_policy_area(s.area, pol.areas, opp_tag) is not None]
        if not elig_stock:
            elig_stock = base_stock
    else:
        elig_stock = base_stock
        elig_feed = list(feed_sups)
    preload_n = min(spec.capacity, len(entry.preload_ids))
    finite_pool = preload_n + len(elig_stock) + sum(int(s.count) for s in elig_feed)
    return {
        "preload_n": preload_n,
        "eligible_stock": elig_stock,
        "direct_sups": direct_sups,
        "feed_sups": elig_feed,
        "finite_pool": finite_pool,
    }


def cap_for_piece(spec, piece_kind: str) -> int:
    """Return holding capacity for ``piece_kind`` using ``capacity_by_piece`` when configured."""
    cap_pairs = getattr(spec, "capacity_by_piece", ()) or ()
    if not cap_pairs or not piece_kind:
        return int(getattr(spec, "capacity", 1))
    tok = normalize_piece_token(piece_kind)
    for k, c in cap_pairs:
        if normalize_piece_token(k) == tok:
            return max(1, min(int(getattr(spec, "capacity", 1)), int(c)))
    return int(getattr(spec, "capacity", 1))


def _pick_port_for_target(ports: Sequence, tgt, piece_tokens: set[str], fallback, *, is_output: bool = False):
    for p in ports:
        if is_output and tgt is not None:
            if getattr(p, "kind", None) != getattr(tgt, "mode", None):
                continue
            if p.kind == "place" and not (p.place_height_min_m - 0.03 <= tgt.center_xyz[2] <= p.place_height_max_m + 0.03):
                continue
        if piece_tokens and getattr(p, "pieces", ()):
            if not any(piece_matches(p.pieces, pk) for pk in piece_tokens):
                continue
        return p
    return fallback


def partition_primary_and_secondary_tracks(scenario, entry, targets: Sequence, pool: Mapping[str, Any]) -> dict[str, Any]:
    """Scope targets, stock, supplies, ports, and capacity to the primary piece track vs secondary pieces."""
    spec = entry.spec
    tgt = max(targets, key=lambda t: float(getattr(t, "priority", 1.0))) if targets else None
    elig_stock = list(pool["eligible_stock"])
    feed_sups = list(pool["feed_sups"])
    direct_sups = list(pool["direct_sups"])
    prim_pks = {normalize_piece_token(pk) for pk in (getattr(tgt, "piece_kinds", ()) or ()) if pk} if tgt is not None else set()
    if not prim_pks:
        out = _pick_port_for_target(getattr(spec, "outputs", ()), tgt, set(), spec.output, is_output=True)
        inp = _pick_port_for_target(getattr(spec, "inputs", ()), None, set(), spec.intake, is_output=False)
        return {
            "primary_targets": tuple(targets), "primary_tgt": tgt, "primary_out": out, "primary_inp": inp,
            "primary_cap": int(spec.capacity), "primary_preload_n": int(pool["preload_n"]),
            "primary_stock": elig_stock, "primary_feed": feed_sups, "primary_direct": direct_sups,
            "primary_finite_pool": int(pool["finite_pool"]), "secondary_targets": (), "secondary_stock": [], "secondary_feed": [],
        }
    prim_targets = tuple(t for t in targets if not getattr(t, "piece_kinds", ()) or any(normalize_piece_token(pk) in prim_pks for pk in t.piece_kinds))
    sec_targets = tuple(t for t in targets if t not in prim_targets)
    prim_stock = [s for s in elig_stock if normalize_piece_token(s.kind) in prim_pks]
    sec_stock = [s for s in elig_stock if normalize_piece_token(s.kind) not in prim_pks]
    prim_feed = [s for s in feed_sups if not getattr(s, "kind", "") or normalize_piece_token(s.kind) in prim_pks]
    sec_feed = [s for s in feed_sups if getattr(s, "kind", "") and normalize_piece_token(s.kind) not in prim_pks]
    prim_direct = [s for s in direct_sups if not getattr(s, "kind", "") or normalize_piece_token(s.kind) in prim_pks]
    if not prim_stock and not prim_feed and elig_stock:
        prim_stock = elig_stock
    out = _pick_port_for_target(getattr(spec, "outputs", ()), tgt, prim_pks, spec.output, is_output=True)
    inp = _pick_port_for_target(getattr(spec, "inputs", ()), None, prim_pks, spec.intake, is_output=False)
    caps = [cap_for_piece(spec, pk) for pk in prim_pks]
    prim_cap = min(int(spec.capacity), max(caps)) if caps else int(spec.capacity)
    by_pid = {s.piece_id: s.kind for s in getattr(scenario, "stock", ())}
    pre_match = sum(1 for pid in entry.preload_ids if pid not in by_pid or normalize_piece_token(by_pid[pid]) in prim_pks)
    prim_preload = min(prim_cap, pre_match)
    prim_finite_pool = prim_preload + len(prim_stock) + sum(int(s.count) for s in prim_feed)
    return {
        "primary_targets": prim_targets, "primary_tgt": tgt, "primary_out": out, "primary_inp": inp,
        "primary_cap": prim_cap, "primary_preload_n": prim_preload, "primary_stock": prim_stock,
        "primary_feed": prim_feed, "primary_direct": prim_direct, "primary_finite_pool": prim_finite_pool,
        "secondary_targets": sec_targets, "secondary_stock": sec_stock, "secondary_feed": sec_feed,
    }


def estimate_secondary_track(
    scenario, entry, sec_targets: Sequence, sec_stock: Sequence, avail_open_s: float,
    prim_cap: int, season, lane_travel_fn,
    *, sec_feed: Sequence = (), primary_time_used_s: float | None = None,
) -> tuple[float, float]:
    """Estimate secondary piece-kind score and deducted open-teleop time for multi-piece robots."""
    if not sec_targets or (not sec_stock and not sec_feed) or avail_open_s <= 2.0:
        return 0.0, 0.0
    spec = entry.spec
    sec_tgt = max(sec_targets, key=lambda t: (float(getattr(t, "priority", 1.0)), target_piece_points(season, t, spec)[1]))
    sec_pks = {normalize_piece_token(pk) for pk in (getattr(sec_tgt, "piece_kinds", ()) or ()) if pk}
    tgt_stock = [s for s in sec_stock if not sec_pks or normalize_piece_token(s.kind) in sec_pks] or list(sec_stock)
    tgt_feed = [s for s in sec_feed if not sec_pks or normalize_piece_token(s.kind) in sec_pks] or list(sec_feed)
    sec_out = _pick_port_for_target(getattr(spec, "outputs", ()), sec_tgt, sec_pks, spec.output, is_output=True)
    sec_inp = _pick_port_for_target(getattr(spec, "inputs", ()), None, sec_pks, spec.intake, is_output=False)
    rl = getattr(scenario, "rate_limits", None)
    sec_in_s = rl.effective_intake_s(sec_inp.seconds_per_piece)[0] if rl else float(sec_inp.seconds_per_piece)
    sec_out_s = rl.effective_fire_s(sec_out.seconds_per_piece)[0] if rl else float(sec_out.seconds_per_piece)
    if sec_out.kind == "place" and getattr(sec_out, "lift_rate_mps", None):
        sec_out_s += max(0.0, float(sec_tgt.center_xyz[2]) - float(spec.stowed_height_m)) / float(sec_out.lift_rate_mps)
    sec_acc = min(1.0, (0.5 * (float(sec_out.success_fraction) + float(sec_out.moving_success_fraction)) if sec_out.fires_while_moving else float(sec_out.success_fraction)) * float(getattr(scenario, "accuracy_scale", 1.0)))
    _, sec_rt_s = lane_travel_fn(scenario, entry, sec_tgt.shoot_xy, tgt_stock, tgt_feed, tgt=sec_tgt, out=sec_out)
    travel_term = 0.40 * sec_rt_s if int(spec.capacity) > prim_cap else 1.35 * sec_rt_s + 2.0
    sec_cyc_s = travel_term + sec_in_s + 0.25 + sec_out_s + 0.05
    sec_budget_s = (
        max(0.35 * avail_open_s, avail_open_s - float(primary_time_used_s))
        if primary_time_used_s is not None
        else 0.35 * avail_open_s
    )
    sec_pool = len(tgt_stock) + sum(int(getattr(s, "count", 0)) for s in tgt_feed)
    n_sec = min(sec_pool, int(sec_budget_s / max(1.5, sec_cyc_s)))
    if getattr(sec_tgt, "max_pieces", None) is not None:
        n_sec = min(n_sec, int(sec_tgt.max_pieces))
    if n_sec <= 0:
        return 0.0, 0.0
    _, sec_tpts, _ = target_piece_points(season, sec_tgt, spec)
    return round(n_sec * sec_acc * sec_tpts, 1), min(avail_open_s, n_sec * sec_cyc_s)


def allocate_scored_points(targets: Sequence, auto_shots: float, tele_shots: float, eff_acc: float, season, spec) -> tuple[float, float, int | None, float]:
    """Allocate expected shots across multi-value/finite-capacity targets in priority order."""
    if not targets:
        return round(auto_shots * eff_acc, 1), round(tele_shots * eff_acc, 1), None, 1.0
    rows = []
    for idx, tgt in enumerate(targets):
        a_pts, t_pts, _ = target_piece_points(season, tgt, spec)
        cap = getattr(tgt, "max_pieces", None)
        rows.append(((-float(getattr(tgt, "priority", 1.0)), -t_pts, idx), tgt, a_pts, t_pts, cap))
    rows.sort(key=lambda r: r[0])

    rem_caps: list[float] = [float(r[4]) if r[4] is not None else float("inf") for r in rows]
    total_cap = sum(int(r[4]) for r in rows if r[4] is not None) if all(r[4] is not None for r in rows) else None

    def _consume(n_shots: float, period_idx: int) -> float:
        left = max(0.0, float(n_shots))
        pts = 0.0
        for i, row in enumerate(rows):
            if left <= 1e-9:
                break
            take = min(left, rem_caps[i])
            if take <= 0.0:
                continue
            rem_caps[i] -= take
            left -= take
            pts += take * eff_acc * row[period_idx]
        return pts

    auto_pts = round(_consume(auto_shots, 2), 1)
    tele_pts = round(_consume(tele_shots, 3), 1)
    primary_tele_pts = float(rows[0][3])
    return auto_pts, tele_pts, total_cap, primary_tele_pts
