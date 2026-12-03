"""Translate term-keyed match captures and compare the referee's decisions."""

import json
from fractions import Fraction

from game_model.field import CheckedAt, Period, Piece, Thing, Zone
from game_model.referee import Referee
from game_model.scoring import Achievement, Award
from game_model.vocab_docs import SourceKind
from game_model.vocab_select import CreditEvent


PLACES = (Thing, Zone)


def stream_cases(data, path) -> list:
    """Require the stream file to contain named cases and complete expected decision documents."""
    if not isinstance(data, dict) or not isinstance(data.get("streams"), list) or not data["streams"]:
        raise ValueError(f"{path}: expected an object with a non-empty streams list")
    for i, stream in enumerate(data["streams"], 1):
        where = f"{path}: stream {i}"
        if not isinstance(stream, dict) or not isinstance(stream.get("case"), str) or not stream["case"].strip():
            raise ValueError(f"{where}: expected a case name")
        watch, match, expected = stream.get("watch"), stream.get("match"), stream.get("expected")
        if not isinstance(watch, list) or not watch:
            raise ValueError(f"{where}: expected a non-empty watch list")
        if not isinstance(match, dict) or not isinstance(match.get("snapshots"), list) or not match["snapshots"]:
            raise ValueError(f"{where}: expected match.snapshots to be a non-empty list")
        if not isinstance(expected, dict) or not isinstance(expected.get("totals"), dict) or any(
                not isinstance(expected.get(key), list) for key in ("credits", "changes", "violations")):
            raise ValueError(f"{where}: expected totals, credits, changes and violations")
        for j, shot in enumerate(match["snapshots"], 1):
            if not isinstance(shot, dict) or any(k in shot and not isinstance(shot[k], dict) for k in ("robots", "pieces")):
                raise ValueError(f"{where}, snapshot {j}: expected an object with robots and pieces by id")
    return data["streams"]


def _field_key(names, key: dict, case: str, where: str) -> str | None:
    row = names.row(key["name"], PLACES, case, where)
    return None if row is None else f"{row} {key['alliance'].lower()} {key['copy']}"


def _body(names, key, case: str, where: str):
    return _field_key(names, key, case, where) if isinstance(key, dict) else key


def _body_facts(names, facts: dict, case: str, where: str, piece: bool) -> dict:
    facts = dict(facts)
    if "touches" in facts:
        facts["touches"] = [{**edge, "other": _body(names, edge["other"], case, f"{where} touch")}
                            for edge in facts["touches"]]
    if piece:
        facts["kind"] = names.row(facts["kind"], (Piece,), case, f"{where} kind")
        if "borne_by" in facts:
            facts["borne_by"] = _body(names, facts["borne_by"], case, f"{where} bearer")
    return facts


def _snapshot(names, snapshot: dict, case: str) -> dict:
    out = dict(snapshot)
    for kind in ("robots", "pieces"):
        if kind in snapshot:
            out[kind] = {ident: _body_facts(names, facts, case, f"{kind} {ident}", kind == "pieces")
                         if facts is not None else None for ident, facts in snapshot[kind].items()}
    if "states" in snapshot:
        out["states"] = [{**state, "state": names.row(state["state"], (Achievement,), case, "asserted state"),
                          "holder": _body(names, state["holder"], case, "asserted holder")}
                         for state in snapshot["states"]]
    if "events" in snapshot:
        out["events"] = [{**event, "key": _field_key(names, event["key"], case, "field event")}
                         for event in snapshot["events"]]
    if "settings" in snapshot:
        out["settings"] = {_field_key(names, setting["key"], case, "field setting"): setting["name"]
                           for setting in snapshot["settings"]}
    return out


def _period(season, key, number):
    period = season.rows.get(key)
    if isinstance(period, Period):
        return {"start": number(period.start.si), "end": number(period.end.si)}
    return key


def _holder(names, key: str):
    parts = key.rsplit(" ", 2)
    if len(parts) == 1:
        return key
    ident, side, copy = parts
    row = names.s.get(ident)
    label = row.term if isinstance(row.term, str) else json.loads(names._ref_text(row))
    return {"name": label, "alliance": side.upper(), "copy": int(copy)}


def _violation(names, season, row: dict, number) -> dict:
    rule = season.get(row["rule"])
    sources = sorted({source.key for source in rule.sources if source.kind is SourceKind.NUMBERED_RULE})
    return {"rule": sources or json.loads(names._ref_text(rule)), "robot": row["robot"], "alliance": row["alliance"],
            "begin": row["begin"], "end": row["end"], "period": _period(season, row["period"], number)}


def _quantity(value, number):
    return None if value is None else number(Fraction(value["num"], value["den"]))


def _watched_states(names, entries: list, case: str) -> dict:
    out = {}
    for entry in entries:
        term, through = (entry["state"], entry["through"]) if isinstance(entry, dict) else (entry, float("inf"))
        ident = names.row(term, (Achievement,), case, "observed state")
        out[ident] = term, through
    return out


def _checks(awards: list[Award], ident: str, period: str, level: str, number) -> dict:
    times = {award.assessed.at.si for award in awards if award.achievement.id == ident and
             award.credit_event is CreditEvent.CHECKED and isinstance(award.assessed, CheckedAt) and
             any(p.id == period for p in award.during) and any(v.name == level for v in award.levels)}
    return {"checks": [number(at) for at in sorted(times)]} if times else {}


def _decisions(names, season, level: str, reading: dict, watch: dict, number, canon) -> dict:
    score = reading["score"]
    totals = {side: {"match_points": _quantity(row["match_points"], number),
                     "ranking_points": _quantity(row["ranking_points"], number), "result": row["result"]}
              for side, row in score.get("alliances", {}).items()}
    awards = season.of_type(Award)
    paid = {award.achievement.id for award in awards}
    counted = {}
    for row in reading["credits"]:
        ident = row["achievement"]
        if ident in watch and ident in paid:
            key = ident, row["alliance"], row["robot"], row["period"]
            counted[key] = counted.get(key, 0) + row["count"]
    credits = [{"state": watch[ident][0], "alliance": side, "robot": robot, "count": count,
                "period": _period(season, period, number), **_checks(awards, ident, period, level, number)}
               for (ident, side, robot, period), count in counted.items()]
    changes = [{**row, "state": watch[row["state"]][0], "holder": _holder(names, row["holder"])}
               for row in reading["timeline"] if row["state"] in watch and row["at"] <= watch[row["state"]][1]]
    changes.extend({"state": watch[ident][0], "holder": event["robot"] or _holder(names, event["key"]),
                    "change": "EVENT", "at": event["at"]} for event in reading["events"] for ident in event["credited"]
                   if ident in watch and event["at"] <= watch[ident][1])
    out = {"totals": totals, "credits": sorted(credits, key=canon), "changes": sorted(changes, key=canon),
           "violations": sorted((_violation(names, season, row, number) for row in reading["violations"]), key=canon)}
    if not score.get("complete"):
        out["error"] = score.get("error", "the score is incomplete")
    return out


def stream_outcomes(names, streams: list, number, canon) -> dict:
    """One term-keyed outcome per reading, with the names resolved once per match."""
    if not streams:
        return {}
    referee = Referee(names.s)
    out = {}
    for stream in streams:
        case, source = stream["case"], stream["match"]
        before = len(names.problems)
        watch = _watched_states(names, stream["watch"], case)
        match = {**source, "events": [names.event(event, case) for event in source.get("events", [])],
                 "snapshots": [_snapshot(names, snapshot, case) for snapshot in source["snapshots"]]}
        if len(names.problems) > before:
            out[case] = None
            continue
        result = referee.run_matches([match])[0]
        out[case] = ([{"error": result["error"]}] if "error" in result else
                     [_decisions(names, index.season, result["level"], reading, watch, number, canon)
                      for (_, index), reading in zip(referee.built(), result["readings"], strict=True)])
    return out


def stream_diffs(case: str, want, got, canon) -> list[dict]:
    """One difference per differing reading, showing only the decisions that changed."""
    if want is None or got is None:  # a missing name already has its own diagnostic
        return []
    if isinstance(want, dict):
        expected = {k: sorted(v, key=canon) if isinstance(v, list) else v for k, v in want.items()}
        pairs = [(expected, actual) for actual in got]
    else:
        if len(want) != len(got):
            return [_difference(case, "readings", want, got)]
        pairs = zip(sorted(want, key=canon), sorted(got, key=canon), strict=True)
    found = []
    for expected, actual in pairs:
        keys = [k for k in dict.fromkeys((*expected, *actual)) if expected.get(k) != actual.get(k)]
        if keys:
            found.append(_difference(case, ", ".join(keys), {k: expected.get(k) for k in keys},
                                     {k: actual.get(k) for k in keys}))
    return found


def _difference(case: str, where: str, want, got) -> dict:
    return {"outcome": "referee", "case": case, "where": where, "expected": want, "got": got}
