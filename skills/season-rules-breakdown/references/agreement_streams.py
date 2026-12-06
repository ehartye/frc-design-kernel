"""Translate term-keyed match captures and compare the referee's decisions."""

import json
from fractions import Fraction

from game_model.field import Period, Piece, Thing, Zone
from game_model.referee import Referee
from game_model.scoring import Achievement, Award
from game_model.vocab_docs import SourceKind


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
    alliance = key.get("alliance") if isinstance(key, dict) else None
    copy = key.get("copy") if isinstance(key, dict) else None
    if not isinstance(alliance, str) or alliance.upper() not in ("BLUE", "RED", "NONE") or type(copy) is not int or copy < 1:
        raise ValueError(f"{case}: {where} needs a field copy with alliance BLUE, RED or NONE and a positive copy number")
    row = names.row(key["name"], PLACES, case, where)
    return None if row is None else f"{row} {alliance.lower()} {copy}"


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


def _field_event(names, event: dict, case: str) -> dict:
    out = {**event, "key": _field_key(names, event["key"], case, "field event")}
    entry = event.get("entry")
    if entry is not None:
        if not isinstance(entry, dict):
            raise ValueError(f"{case}: the field event's entry needs a field copy and a crossing time")
        out["entry"] = {**entry, "key": _field_key(names, entry.get("key"), case, "earlier passage entry")}
    return out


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
        out["events"] = [_field_event(names, event, case) for event in snapshot["events"]]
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


def _violation(season, row: dict, number) -> dict:
    rule = season.get(row["rule"])
    sources = sorted({source.key for source in rule.sources if source.kind is SourceKind.NUMBERED_RULE})
    site = {"type": type(rule).__name__, "sources": [
        {"kind": kind, "key": key} for kind, key in sorted({(s.kind.name, s.key) for s in rule.sources})]}
    return {"rule": sources or site, "robot": row["robot"], "alliance": row["alliance"],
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


def _decisions(names, season, reading: dict, watch: dict, number) -> dict:
    score = reading["score"]
    totals = {side: {"match_points": _quantity(row["match_points"], number),
                     "ranking_points": _quantity(row["ranking_points"], number), "result": row["result"]}
              for side, row in score.get("alliances", {}).items()}
    paid = {award.achievement.id for award in season.of_type(Award)}
    counted, checks = {}, {}
    for row in reading["credits"]:
        ident = row["achievement"]
        if ident in watch and ident in paid:
            key = ident, row["alliance"], row["robot"], row["period"]
            counted[key] = counted.get(key, 0) + row["count"]
            if "checks" in row:
                checks.setdefault(key, set()).update(Fraction(str(at)) for at in row["checks"])
    credits = []
    for key, count in counted.items():
        ident, side, robot, period = key
        row = {"state": watch[ident][0], "alliance": side, "robot": robot, "count": count,
               "period": _period(season, period, number)}
        if key in checks:
            row["checks"] = [number(at) for at in sorted(checks[key])]
        credits.append(row)
    changes = [{**row, "state": watch[row["state"]][0], "holder": _holder(names, row["holder"])}
               for row in reading["timeline"] if row["state"] in watch and row["at"] <= watch[row["state"]][1]]
    changes.extend({"state": watch[ident][0], "holder": event["robot"] or _holder(names, event["key"]),
                    "change": "EVENT", "at": event["at"]} for event in reading["events"] for ident in event["credited"]
                   if ident in watch and event["at"] <= watch[ident][1])
    out = {"totals": totals, "credits": credits, "changes": changes,
           "violations": [_violation(season, row, number) for row in reading["violations"]]}
    if not score.get("complete"):
        out["error"] = score.get("error", "the score is incomplete")
    return out


def stream_outcomes(names, streams: list, number) -> dict:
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
                     [_decisions(names, index.season, reading, watch, number)
                      for (_, index), reading in zip(referee.built(), result["readings"], strict=True)])
    return out


def _exact(value, number):
    return None if value is None else number(Fraction(str(value)))


def _exact_row(row: dict, number) -> dict:
    row = dict(row)
    for key in ("at", "begin", "end"):
        if key in row:
            row[key] = _exact(row[key], number)
    if "checks" in row:
        row["checks"] = [number(at) for at in sorted(Fraction(str(t)) for t in row["checks"])]
    if isinstance(row.get("period"), dict):
        row["period"] = {k: _exact(v, number) for k, v in row["period"].items()}
    return row


def _normalized(decisions: dict, number, canon) -> dict:
    out = dict(decisions)
    for field in ("credits", "changes", "violations"):
        if field in out:
            out[field] = sorted((_exact_row(row, number) for row in out[field]), key=canon)
    if "totals" in out:
        out["totals"] = {side: {k: _exact(v, number) if k in ("match_points", "ranking_points") else v
                                for k, v in totals.items()} for side, totals in out["totals"].items()}
    return out


def stream_diffs(case: str, want, got, number, canon) -> list[dict]:
    """One difference per differing reading, showing only the decisions that changed."""
    if want is None or got is None:  # a missing name already has its own diagnostic
        return []
    actual = [_normalized(reading, number, canon) for reading in got]
    if isinstance(want, dict):
        expected = _normalized(want, number, canon)
        pairs = [(expected, reading) for reading in actual]
    else:
        expected = [_normalized(reading, number, canon) for reading in want]
        if len(expected) != len(actual):
            return [_difference(case, "readings", expected, actual)]
        pairs = zip(sorted(expected, key=canon), sorted(actual, key=canon), strict=True)
    found = []
    for expected, actual in pairs:
        keys = [k for k in dict.fromkeys((*expected, *actual))
                if k not in expected or k not in actual or expected[k] != actual[k]]
        if keys:
            found.append(_difference(case, ", ".join(keys), {k: expected.get(k) for k in keys},
                                     {k: actual.get(k) for k in keys}))
    return found


def _difference(case: str, where: str, want, got) -> dict:
    return {"outcome": "referee", "case": case, "where": where, "expected": want, "got": got}
