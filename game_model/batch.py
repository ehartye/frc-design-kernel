"""Results as data. `score` and `robot` as JSON documents (one result per reading of an open dispute), many match
logs scored in one process with the season and its readings built once (`score_logs`), and robot claims that name a
part role instead of a season's row id."""

import json
from dataclasses import replace

from .answer_values import term
from .catalog import MODEL_VERSION
from .comply import STATUSES, Claim, Finding, check_robot
from .field import Thing
from .matchlog import LogError, MatchLog, log_from_json
from .needed import NEEDS, answering, not_stated
from .readings import open_disputes, readings
from .score import AllianceScore, MatchScore, score
from .season import Season
from .serial import encode
from .vocab import ThingKind
from .vocab_select import PartRole


def variants(season: Season) -> list[tuple[str | None, Season]]:
    """(reading name, season) for each reading of the open disputes, built once; (None, the season) when none is
    open."""
    return readings(season) or [(None, season)]


def _amount(q: object) -> object:
    return None if q is None else encode(q)


def _alliance(season: Season, a: AllianceScore) -> dict:
    def line(rid: str, label: str, amount: object) -> dict:
        row = season.rows.get(rid)
        return {"row": rid, "term": term(row) if hasattr(row, "term") else None, "label": label,
                "amount": encode(amount)}
    return {"match_points": encode(a.match_points), "ranking_points": _amount(a.ranking_points),
            "team_ranking_points": {str(n): encode(v) for n, v in a.team_ranking_points.items()},
            "other_credit": _amount(a.other_credit), "result": a.result.name,
            "lines": [line(*x) for x in a.lines], "reached": list(a.reached), "notes": list(a.notes)}


def match_json(season: Season, m: MatchScore) -> dict:
    """One scored match as data: complete or not (and the rows that cannot be scored), totals not told, and each
    alliance's totals, lines, thresholds reached and notes."""
    return {"season": m.season, "level": m.level.name, "complete": not m.incomplete,
            "incomplete": list(m.incomplete), "untold": list(m.untold),
            "alliances": {a.name: _alliance(season, r) for a, r in m.alliances.items()}}


def _scored(built: list[tuple[str | None, Season]], disputed: list[str], log: MatchLog | dict | str) -> dict:
    try:
        if isinstance(log, str):
            log = json.loads(log)
        if not isinstance(log, MatchLog):  # a parsed log, or a JSON value that is not one (log_from_json says so)
            log = log_from_json(log)
        results = [{"reading": name, **match_json(s, score(s, log))} for name, s in built]
    except (LogError, KeyError, ValueError, TypeError) as e:
        return {"error": f"log problem ({type(e).__name__}): {e}"}
    return {"format": "game_model score", "model_version": MODEL_VERSION, "disputed": disputed, "readings": results}


def score_logs(season: Season, logs) -> list[dict]:
    """Score many match logs against one season in one process: the season and the readings of its open disputes
    are built once, then each log is scored under every reading. Each log is a MatchLog, its JSON form (a dict) or
    one line of JSON text; each result is the document `score --json` gives for that log, or {"error": ...} for a
    log that cannot be read or scored."""
    built = variants(season)
    disputed = [d.id for d in open_disputes(season)]
    return [_scored(built, disputed, log) for log in logs]


def answered_by(season: Season) -> dict[str, list[str]]:
    """For each Limit that answers a needed selector, the selectors it answers (`explain Need`)."""
    out: dict[str, list[str]] = {}
    for n in NEEDS:
        for row in answering(season, n):
            out.setdefault(row.id, []).append(n.what)
    return out


def _finding(f: Finding, answers: dict[str, list[str]]) -> dict:
    return {"rule": f.rule, "label": f.label, "status": f.status, "margin": _amount(f.margin), "detail": f.detail,
            "answers": answers.get(f.rule, [])}


def robot_json(season: Season, claims: list[Claim], events: tuple[str, ...] = ()) -> dict:
    """`robot` as data: every robot rule's status and margin under each reading, with the needed facts each rule
    answers."""
    disputed = [d.id for d in open_disputes(season)]
    out = []
    for name, s in variants(season):
        kinds = tuple(s.get(e) for e in events)
        found = check_robot(s, resolve_roles(s, claims), kinds)
        answers = answered_by(s)
        out.append({"reading": name, "findings": [_finding(f, answers) for f in found]})
    return {"format": "game_model robot", "model_version": MODEL_VERSION, "statuses": STATUSES,
            "disputed": disputed, "readings": out}


def player(season: Season, role: PartRole) -> Thing:
    """The Thing that plays a part role in this season (the robot's kind plays ROBOT). Raises ValueError, with the
    season's NotStated reason when it has one, when none does."""
    found = [t for t in season.of_type(Thing) if role in t.roles or (role is PartRole.ROBOT
                                                                       and t.kind is ThingKind.ROBOT)]
    if len(found) == 1:
        return found[0]
    if found:
        raise ValueError(f"{role.name} is played by {len(found)} Things; `check` one-form reports it")
    need = next(n for n in NEEDS if n.role is role) if any(n.role is role for n in NEEDS) else None
    said = not_stated(season, need) if need else None
    why = f": not stated ({said.reason})" if said else "; no NotStated row says why"
    raise ValueError(f"no Thing plays {role.name} in this season{why}")


def _resolved(season: Season, token: str) -> str:
    name, sep, side = token.partition(":")
    if name in PartRole.__members__:
        return player(season, PartRole[name]).id + sep + side
    return token


def resolve_roles(season: Season, claims: list[Claim]) -> list[Claim]:
    """Claims with each part role named in subject, reference, per or excludes ("BUMPERS", "PERIMETER:OWN") replaced
    by the id of the Thing that plays it here, so one claims file serves every season."""
    return [replace(c, subject=_resolved(season, c.subject), reference=_resolved(season, c.reference),
                    per=tuple(_resolved(season, p) for p in c.per),
                    excludes=tuple(_resolved(season, x) for x in c.excludes)) for c in claims]

