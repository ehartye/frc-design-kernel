"""Measure whether a season answers as its anchor does: answers, robot claims, scored logs and refereed streams
compared outcome by outcome (`references/agreement.md`).

    python skills/season-rules-breakdown/references/compare_seasons.py SEASON --anchor DIR [--against SEASON_B] [--json]

SEASON and SEASON_B are a season file (.py), a snapshot (.json), `example`, or the name of an installed season. DIR is
a season folder: its `answers.json` (the expected answers) and its `agreement/` folder (`claims.json`, the designs a
designer claims with the verdicts the manual gives; `logs.json`, match logs; `streams.json`, recorded matches). Anchors
name rows by the manual's terms, by part role, or as the answers name them, never by row id; the tool finds
each name in each season, and a name a season lacks, or holds twice, is a difference. With --against the tool also
compares SEASON's outcomes with SEASON_B's on the same claims and logs.

Exit status: 0 when nothing differs, 1 when something does, 2 when the input cannot be read. Standard library and
game_model only; nothing here names a season.
"""

import argparse
import json
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parent)]
from agreement_streams import stream_diffs, stream_outcomes  # noqa: E402
from game_model.answer_values import naming, ref, roles  # noqa: E402
from game_model.answers import answers  # noqa: E402
from game_model.batch import player, robot_json, score_logs  # noqa: E402
from game_model.cli import INSTALLED, Stop, load  # noqa: E402
from game_model.comply import read_claims  # noqa: E402
from game_model.field import EventKind, Period, Piece, Thing, Zone  # noqa: E402
from game_model.installed import names as installed_names  # noqa: E402
from game_model.measures import MEASURE_QUANTITY  # noqa: E402
from game_model.needed import NEEDS, reading  # noqa: E402
from game_model.rules import Deem, Limit, Requirement  # noqa: E402
from game_model.ceilings import Penalty  # noqa: E402
from game_model.scoring import Achievement, Copy, InState, Observed, Touches, unwrap  # noqa: E402
from game_model.season import Season  # noqa: E402
from game_model.vocab import Actor, Blank, Datum, Per, Side, Stage, Support  # noqa: E402
from game_model.vocab_docs import SourceKind  # noqa: E402
from game_model.vocab_select import PartRole  # noqa: E402

LEFT_OUT = ("trace", "manual")
"""Keys left out of the answers at any depth: citations, which differ between any two authors by design."""
WORDS = set(Per.__members__) | set(Datum.__members__) | set(Stage.__members__) | {"NOT_APPLICABLE"}
"""Claim entries that are the model's own words, the same in every season, and pass through as written."""
CLAIM_PLACES = (Thing, Zone, Piece, Achievement)
"""What a claim's subject, reference, per and excludes may name."""


class AnchorError(ValueError):
    """An anchor folder or a season that cannot be read."""


# ---- names: the manual's terms, part roles and answers references, found in one season ----

class Names:
    """Finds the rows of one season that term-keyed claims and logs name. Every name that is not found exactly once is
    kept in `problems`, as a difference of its own."""

    def __init__(self, season: Season) -> None:
        self.s = season
        self.problems: list[dict] = []
        self._refs: dict[int, str] | None = None

    def problem(self, case: str, what: str, got: str) -> None:
        self.problems.append({"outcome": "names", "case": case, "where": what, "expected": "one row", "got": got})

    def _ref_text(self, row) -> str:
        if self._refs is None:
            with reading(self.s), naming(self.s):
                self._refs = {id(r): canon_text(bare(ref(r))) for r in self.s}
        return self._refs[id(row)]

    def row(self, token, kinds: tuple, case: str, what: str) -> str | None:
        """The id of the one row of these kinds a name gives (with ':SIDE' for a Copy), or None, noted as a problem.
        A name is a part role ('PERIMETER', 'PERIMETER:OWN'), a term ('crate'), or an object: {"term": ...}; a whole
        less some parts, {"whole": NAME, "leaves_out": [NAME, ...]}; or the whole reference the answers write for
        the row; or an unnamed Thing by its defining numbered "rule" and Thing "kind"; each with "side" for a Copy."""
        side = ""
        if isinstance(token, str) and ":" in token and token.split(":")[-1] in Side.__members__:
            token, side = token.rsplit(":", 1)
            side = ":" + side
        if isinstance(token, dict) and "side" in token:
            side, token = ":" + token["side"], {k: v for k, v in token.items() if k != "side"}
        label = f"{what} {token if isinstance(token, str) else json.dumps(token, ensure_ascii=False)}"
        if isinstance(token, str) and token in PartRole.__members__:
            try:
                return player(self.s, PartRole[token]).id + side
            except ValueError as e:
                self.problem(case, label, str(e))
                return None
        if isinstance(token, str) or set(token) == {"term"}:
            term = token if isinstance(token, str) else token["term"]
            found = [r for r in self.s if isinstance(r, kinds) and getattr(r, "term", None) == term]
        elif set(token) == {"rule", "kind"}:
            found = [r for r in self.s.of_type(Thing) if isinstance(r, kinds)
                     and r.term is Blank.NOT_STATED and r.kind.name == token["kind"]
                     and any(s.kind is SourceKind.NUMBERED_RULE and s.key == token["rule"] for s in r.sources)]
        elif set(token) == {"rule", "support", "belongs"}:
            found = self.supports(token, kinds)
        elif set(token) == {"whole", "leaves_out"}:
            whole = self.row(token["whole"], kinds, case, f"{what} whole")
            less = {self.row(x, kinds, case, f"{what} left out") for x in token["leaves_out"]}
            if whole is None or None in less:
                return None
            with reading(self.s):  # the whole in all else plays what the whole plays (a part placed by size, or
                plays_whole = roles(self.s.get(whole))  # with a role of its own, does not)
                found = [r for r in self.s.of_type(Thing) if r.leaves_out and whole in {w.id for w in r.part_of}
                         and {x.id for x in r.leaves_out} == less and roles(r) == plays_whole]
        else:
            want = canon_text(bare(token))
            found = [r for r in self.s if isinstance(r, kinds) and self._ref_text(r) == want]
        if len(found) != 1:
            self.problem(case, label, f"{len(found)} rows" if found else "no row")
            return None
        return found[0].id + side

    def supports(self, token: dict, kinds: tuple) -> list:
        """Resolve an unnamed support through the rule that requires it and its ownership."""
        want = canon_text(bare(token["support"]))
        found = {}
        for rule in self.s.of_type(Requirement):
            if not any(s.kind is SourceKind.NUMBERED_RULE and s.key == token["rule"] for s in rule.sources):
                continue
            for test in rule.demands:
                if isinstance(test, Touches) and test.touching and test.support in (Support.SOME, Support.ALL):
                    for row in map(unwrap, test.things):
                        if isinstance(row, (Thing, Zone)) and isinstance(row, kinds) and row.belongs.name == token["belongs"] \
                                and self._ref_text(row) == want:
                            found[row.id] = row
        return list(found.values())

    def period(self, token, case: str, what: str) -> str | None:
        """The Period that starts and ends at these seconds ({"start": 18, "end": 153})."""
        start, end = Fraction(str(token["start"])), Fraction(str(token["end"]))
        found = [p for p in self.s.of_type(Period) if p.start.si == start and p.end.si == end]
        if len(found) != 1:
            self.problem(case, f"{what} period {start}-{end} s", f"{len(found)} rows" if found else "no row")
            return None
        return found[0].id

    def event(self, token: dict, case: str) -> str | None:
        found = [e for e in self.s.of_type(EventKind) if getattr(e.level, "name", None) == token["level"]]
        if len(found) != 1:
            self.problem(case, f"event of level {token['level']}", f"{len(found)} rows" if found else "no row")
            return None
        return found[0].id

    def deeming_rule(self, key: str, ach_id: str, case: str) -> str | None:
        """The rule row of this numbered rule (a source it cites by that key) whose tiers deem an Award of the
        achievement: the officials' call a deemed log line names."""
        found = []
        for row in self.s.of_type(Limit) + self.s.of_type(Requirement):
            if not any(src.key == key and src.kind is SourceKind.NUMBERED_RULE for src in row.sources):
                continue
            deems = [e.award for t in row.consequences for e in t.effects if isinstance(e, Deem)]
            if any(aw.achievement.id == ach_id for aw in deems):
                found.append(row.id)
        if len(found) == 1:
            return found[0]
        self.problem(case, f"rule {key} deeming {ach_id}", f"{len(found)} rows" if found else "no row")
        return None


# ---- claims and logs, translated into one season's ids ----

def season_claims(names: Names, claims: list[dict], case: str) -> list[dict]:
    """Claims in a season's ids. A claim with a name the season lacks is left out (its problem is noted)."""
    out = []
    for c in claims:
        c = {k: v for k, v in c.items() if k not in ("manual", "note")}
        what = f"claim {c.get('measure')}:"
        ok = True

        def one(token, field: str):
            nonlocal ok
            if isinstance(token, str) and token in WORDS:
                return token
            got = names.row(token, CLAIM_PLACES, case, f"{what} {field}")
            ok = ok and got is not None
            return got
        c["subject"] = one(c["subject"], "subject")
        if "reference" in c:
            c["reference"] = one(c["reference"], "reference")
        for key in ("per", "excludes"):
            if key in c:
                c[key] = [one(x, key) for x in c[key]]
        when = []
        for w in c.get("when", []):
            got = w if isinstance(w, str) else names.period(w, case, what)
            ok = ok and got is not None
            when.append(got)
        c["when"] = when
        if ok:
            out.append(c)
    return out


def season_log(names: Names, log: dict, case: str) -> dict:
    """A term-keyed match log in a season's ids, with the states its achievements need that have no term (no
    term-keyed log can name them) listed beside them. A line naming what the season lacks is left out."""
    s = names.s
    out = {k: v for k, v in log.items() if k not in ("alliances", "events")}
    out["events"] = [e for e in (names.event(x, case) for x in log.get("events", [])) if e]
    sides = []
    for a in log["alliances"]:
        lines = []
        for h in a.get("happened", []):
            h = {k: v for k, v in h.items() if k not in ("manual", "note")}
            ach = names.row(h["achievement"], (Achievement,), case, "achievement")
            period = h.get("period")
            if isinstance(period, dict):
                period = names.period(period, case, f"achievement {h['achievement']}")
                if period is None:
                    continue
            if ach is None:
                continue
            h.update(achievement=ach, period=period)
            if h.get("deemed_by"):
                h["deemed_by"] = names.deeming_rule(h["deemed_by"], ach, case)
                if h["deemed_by"] is None:
                    continue
            lines.append(h)
        pens = []
        for p in a.get("penalties", []):
            pen = names.row(p["penalty"], (Penalty,), case, "penalty")
            if pen is not None:
                pens.append({**{k: v for k, v in p.items() if k not in ("manual", "note")}, "penalty": pen})
        sides.append({"alliance": a["alliance"], "happened": lines, "penalties": pens})
    with_needed_states(s, sides)
    out["alliances"] = sides
    return out


def with_needed_states(s: Season, sides: list[dict]) -> None:
    """Add, beside each line that is not deemed, every state its achievement needs (an InState that must hold) that
    has no term, for the alliance and robot in it, unless the log lists it already; and so on for what those need.
    A state with a term is never added: the log names it, as the manual does."""
    by = {a["alliance"]: a for a in sides}
    other = {"RED": "BLUE", "BLUE": "RED"}
    work = [(a["alliance"], h) for a in sides for h in a["happened"] if not h.get("deemed_by")]
    while work:
        alliance, h = work.pop()
        ach = s.get(h["achievement"])
        for c in getattr(ach.test, "conditions", ()) if isinstance(ach.test, Observed) else ():
            if not isinstance(c, InState) or not c.holds or c.row is None or isinstance(c.row.term, str):
                continue
            state = c.row
            whose = other.get(alliance) if isinstance(c.state, Copy) and c.state.side is Side.OPPONENT else alliance
            if whose not in by:
                continue
            robot = (h.get("robot") or 1) if state.actor is Actor.ROBOT else None
            listed = by[whose]["happened"]
            if any(x["achievement"] == state.id and (robot is None or x.get("robot") in (robot, None)) for x in listed):
                continue
            own_time = getattr(state.test, "when", ()) or getattr(state.test, "ever_in", ())
            line = {"achievement": state.id, "period": own_time[0].id if own_time else h.get("period"),
                    "robot": robot, "count": 1}
            listed.append(line)
            work.append((whose, line))


# ---- outcomes ----

def amount_text(q) -> str | None:
    """An amount from the model's JSON as an exact fraction and its base unit ('-1/10 m'), or None."""
    return None if q is None else f"{Fraction(q['num'], q['den'])} {q['base']}"


def number(x):
    """An exact number as JSON: an integer when whole, else 'n/d'."""
    x = Fraction(x)
    return int(x) if x.denominator == 1 else str(x)


def robot_outcome(season: Season, claims: list[dict]) -> list[dict]:
    """`robot` on these claims (season ids), per reading: for each needed selector (`explain Need`), the verdicts of
    the rules that answer it, as [status, margin], sorted."""
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "claims.json"
        path.write_text(json.dumps(claims), encoding="utf-8")
        found = robot_json(season, read_claims(path))
    out = []
    for r in found["readings"]:
        by: dict[str, list] = {}
        for f in r["findings"]:
            for need in f["answers"]:
                by.setdefault(need, []).append([f["status"], amount_text(f["margin"])])
        out.append({"reading": r["reading"], "needs": {k: sorted(v, key=str) for k, v in by.items()}})
    return out


def expected_verdicts(entry: dict) -> list:
    """An anchor's verdicts for one needed selector, as robot_outcome writes them."""
    need = next((n for n in NEEDS if n.what == entry["need"]), None)
    if need is None:
        raise AnchorError(f"claims: {entry['need']!r} is not a needed selector (`explain Need` lists them)")
    out = []
    for v in entry["verdicts"]:
        margin = v.get("margin")
        if margin is not None:
            q = MEASURE_QUANTITY[need.measure](Fraction(str(margin[0])), margin[1])
            margin = f"{q.si} {q.base}"
        out.append([v["status"], margin])
    return sorted(out, key=str)


def score_outcome(season: Season, log: dict) -> list[dict] | str:
    """`score` on one log (season ids), per reading: each alliance's match points, ranking points and result; the
    rows it cannot score when incomplete; or the log problem as text."""
    result = score_logs(season, [log])[0]
    if "error" in result:
        return result["error"]
    out = []
    for r in result["readings"]:
        if not r["complete"]:
            out.append({"reading": r["reading"], "incomplete": r["incomplete"]})
            continue
        out.append({"reading": r["reading"], "alliances": {
            name: {"match_points": number(Fraction(x["match_points"]["num"], x["match_points"]["den"])),
                   "ranking_points": None if x["ranking_points"] is None else
                   number(Fraction(x["ranking_points"]["num"], x["ranking_points"]["den"])),
                   "result": x["result"]} for name, x in r["alliances"].items()}})
    return out


# ---- the answers, without what differs between authors by design ----

def bare(x, top: bool = False):
    """An answers value with citations left out at any depth and amounts as exact SI fractions (kind, numerator,
    denominator: the unit an author wrote and the rounded float are not compared); at the top, also the identity
    (each season's own file digests) and the field's geometry (`references/agreement.md`)."""
    if isinstance(x, dict):
        if {"q", "num", "den"} <= set(x):
            return {"q": x["q"], "num": x["num"], "den": x["den"]}
        out = {k: bare(v) for k, v in x.items() if k not in LEFT_OUT and not (top and k == "identity")}
        if top and isinstance(out.get("field"), dict):
            out["field"] = {k: v for k, v in out["field"].items() if k != "geometry"}
        return out
    if isinstance(x, list):
        return [bare(v) for v in x]
    return x


def canon_text(x) -> str:
    return json.dumps(x, sort_keys=True, ensure_ascii=False)


def _label(x) -> str:
    """How a list item is named in a difference's path: its selector or term, when it has one."""
    if isinstance(x, dict):
        for key in ("what", "term", "need"):
            if isinstance(x.get(key), str):
                return x[key]
    return ""


def diff(a, b, path: str = "") -> list[tuple[str, object, object]]:
    """(path, a's value, b's value) for each place two answers differ. Lists are compared as collections: equal
    items pair off; the rest pair by name, or one with one; what is left is reported whole (None on the side that
    lacks it)."""
    if isinstance(a, dict) and isinstance(b, dict) and not ({"q", "num"} <= set(a) and {"q", "num"} <= set(b)):
        out = []  # an amount is one value, never three
        for k in dict.fromkeys((*a, *b)):
            where = f"{path}.{k}" if path else k
            if k in a and k in b:
                out += diff(a[k], b[k], where)
            else:
                missing = {"missing": True}
                out.append((where, a.get(k, missing), b.get(k, missing)))
        return out
    if isinstance(a, list) and isinstance(b, list):
        left, right = list(a), list(b)
        for x in list(left):
            t = canon_text(x)
            match = next((i for i, y in enumerate(right) if canon_text(y) == t), None)
            if match is not None:
                left.remove(x)
                right.pop(match)
        out = []
        for x in list(left):
            same = [y for y in right if _label(y) and _label(y) == _label(x)]
            if len(same) == 1 and sum(_label(z) == _label(x) for z in left) == 1:
                out += diff(x, same[0], f"{path}[{_label(x)}]")
                left.remove(x)
                right.remove(same[0])
        if len(left) == 1 and len(right) == 1:
            return out + diff(left[0], right[0], f"{path}[{_label(left[0])}]")
        return (out + [(f"{path}[{_label(x)}]", x, None) for x in left]
                + [(f"{path}[{_label(y)}]", None, y) for y in right])
    return [] if a == b else [(path, a, b)]


# ---- the comparison ----

def read_anchor(folder: Path) -> dict:
    """An anchor folder's expected answers and cases. Each of its four files is optional."""
    def read(path: Path):
        try:
            return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        except (OSError, ValueError) as e:
            raise AnchorError(f"cannot read {path}: {e}") from None
    found = {"answers": read(folder / "answers.json"), "claims": read(folder / "agreement" / "claims.json"),
             "logs": read(folder / "agreement" / "logs.json"), "streams": read(folder / "agreement" / "streams.json")}
    if all(v is None for v in found.values()):
        raise AnchorError(f"{folder}: no answers.json, agreement/claims.json, agreement/logs.json or agreement/streams.json")
    designs = (found["claims"] or {}).get("designs", [])
    logs = (found["logs"] or {}).get("logs", [])
    streams = (found["streams"] or {}).get("streams", [])
    for rows, key in ((designs, "design"), (logs, "case"), (streams, "case")):
        labels = set()
        for row in rows:
            label = row[key]
            if label in labels:
                raise AnchorError(f"{folder}: duplicate {key} {label!r}")
            labels.add(label)
    for stream in streams:
        if set(stream["expected"]) != {"credits", "changes", "violations", "totals"} or not stream["watch"]:
            raise AnchorError(f"{folder}: {stream['case']!r} needs watched states and all four expected decisions")
    return {"answers": found["answers"], "designs": designs, "logs": logs, "streams": streams}


def outcomes(season: Season, anchor: dict) -> dict:
    """Answers, robot verdicts, scored totals, referee decisions and the names the season could not find."""
    names = Names(season)
    try:
        doc = bare(answers(season), top=True)
    except Exception as e:  # a season the answers cannot read is a difference, not a crash
        doc = f"the answers cannot be built: {type(e).__name__}: {e}"
    designs = {d["design"]: robot_outcome(season, season_claims(names, d["claims"], d["design"]))
               for d in anchor["designs"]}
    logs = {g["case"]: score_outcome(season, season_log(names, g["log"], g["case"])) for g in anchor["logs"]}
    streams = stream_outcomes(names, anchor.get("streams", []), number, canon_text)
    return {"answers": doc, "designs": designs, "logs": logs, "streams": streams, "names": names.problems}


def _robot_diffs(case: str, want: dict, got: list[dict]) -> list[dict]:
    out = []
    for r in got:
        tag = f" (reading {r['reading']})" if r["reading"] else ""
        actual = r["needs"]
        for need in dict.fromkeys((*want, *actual)):
            verdicts, have = want.get(need, []), actual.get(need, [])
            if have != verdicts:
                out.append({"outcome": "robot", "case": case, "where": need + tag, "expected": verdicts, "got": have})
    return out


def _score_diffs(case: str, want: dict | list | str, got: list | str) -> list[dict]:
    """Differences between expected totals (one alliance map, or a season's per-reading outcome) and a season's."""
    if isinstance(want, str) and isinstance(got, str):
        return []  # Both failed to score. Their error texts may name the same rule using different row IDs.
    if isinstance(got, str) or isinstance(want, str):
        return [{"outcome": "score", "case": case, "where": "log", "expected": want, "got": got}]
    if isinstance(want, list):  # another season's outcome: reading by reading, in content order
        def plain(r: dict) -> dict:  # the rows that withheld a total are named by id: only whether one was is compared
            return {"alliances": r["alliances"]} if "alliances" in r else {"complete": False}
        want, got = sorted(map(plain, want), key=canon_text), sorted(map(plain, got), key=canon_text)
        if len(want) != len(got):
            return [{"outcome": "score", "case": case, "where": "readings", "expected": want, "got": got}]
        return [d for w, g in zip(want, got) if canon_text(w) != canon_text(g)
                for d in (_score_diffs(case, w["alliances"], [g]) if "alliances" in w and "alliances" in g else
                          [{"outcome": "score", "case": case, "where": "complete", "expected": w, "got": g}])]
    out = []
    for r in got:
        reading_name = r.get("reading")
        tag = f" (reading {reading_name})" if reading_name else ""
        if "incomplete" in r:
            out.append({"outcome": "score", "case": case, "where": "complete" + tag, "expected": True,
                        "got": r["incomplete"]})
            continue
        for alliance, totals in want.items():
            for key, value in totals.items():
                value = number(Fraction(str(value))) if key != "result" and value is not None else value
                have = r["alliances"].get(alliance, {}).get(key)
                if have != value:
                    out.append({"outcome": "score", "case": case, "where": f"{alliance} {key}{tag}",
                                "expected": value, "got": have})
    return out


def against_anchor(anchor: dict, mine: dict) -> list[dict]:
    """A season's outcomes against what the anchor expects."""
    out = list(mine["names"])
    if anchor["answers"] is not None:
        want = bare(anchor["answers"], top=True)
        if isinstance(mine["answers"], str):
            out.append({"outcome": "answers", "case": None, "where": "", "expected": "a document",
                        "got": mine["answers"]})
        else:
            out += [{"outcome": "answers", "case": None, "where": p, "expected": a, "got": b}
                    for p, a, b in diff(want, mine["answers"])]
    for d in anchor["designs"]:
        want = {e["need"]: expected_verdicts(e) for e in d["expected"]}
        out += _robot_diffs(d["design"], want, mine["designs"][d["design"]])
    for g in anchor["logs"]:
        out += _score_diffs(g["case"], g["expected"], mine["logs"][g["case"]])
    for stream in anchor.get("streams", []):
        out += stream_diffs(stream["case"], stream["expected"], mine["streams"][stream["case"]], canon_text)
    return out


def against_season(mine: dict, theirs: dict) -> list[dict]:
    """One season's outcomes against another's, on the same claims and logs."""
    out = [{**p, "expected": "one row"} for p in theirs["names"]]
    out += [{"outcome": "answers", "case": None, "where": p, "expected": a, "got": b}
            for p, a, b in diff(mine["answers"], theirs["answers"])]
    for case, got in theirs["designs"].items():
        want = mine["designs"][case]
        for w, g in zip(sorted(want, key=canon_text), sorted(got, key=canon_text)):
            out += _robot_diffs(case, w["needs"], [g])
        if len(want) != len(got):
            out.append({"outcome": "robot", "case": case, "where": "readings", "expected": len(want), "got": len(got)})
    for case, got in theirs["logs"].items():
        out += _score_diffs(case, mine["logs"][case], got)
    for case, got in theirs.get("streams", {}).items():
        out += stream_diffs(case, mine["streams"][case], got, canon_text)
    return out


def compare(season: Season, anchor: str | Path, against: Season | None = None) -> list[dict]:
    """Every difference between a season's outcomes and its anchor's (compared "anchor"), and, with `against`,
    between its outcomes and another season's on the same cases (compared "against"). Each difference:
    {"compared", "outcome" (answers, robot, score, referee or names), "case", "where",
    "expected", "got"}."""
    anchor = read_anchor(Path(anchor))
    mine = outcomes(season, anchor)
    found = [{"compared": "anchor", **d} for d in against_anchor(anchor, mine)]
    if against is not None:
        found += [{"compared": "against", **d} for d in against_season(mine, outcomes(against, anchor))]
    return found


# ---- the command ----

def open_season(name: str) -> Season:
    """A season file, a snapshot, `example`, or an installed season's name."""
    if name != "example" and not Path(name).exists():
        if name not in installed_names():
            raise AnchorError(f"{name}: no such file, and no installed season of that name")
        name = INSTALLED + name
    try:
        return load(name)
    except Stop as e:
        raise AnchorError(str(e)) from None


def text(found: list[dict], checked: dict) -> str:
    head = (f"checked: answers {'yes' if checked['answers'] else 'no'}, {checked['designs']} designs, "
            f"{checked['logs']} logs, {checked['streams']} streams")
    if not found:
        return head + "\nno differences"
    lines = [head]
    for d in found:
        case = f" / {d['case']}" if d["case"] else ""
        show = lambda v: json.dumps(v, ensure_ascii=False)
        lines.append(f"[{d['compared']}] {d['outcome']}{case}: {d['where']}: expected {show(d['expected'])}, "
                     f"got {show(d['got'])}")
    return "\n".join(lines + [f"{len(found)} differences"])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="compare_seasons.py", description=__doc__.split("\n\n")[0])
    p.add_argument("season", help="a season file (.py), a snapshot (.json), `example`, or an installed season")
    p.add_argument("--anchor", required=True, help="a season folder: answers.json and agreement/")
    p.add_argument("--against", help="a second season, compared with SEASON on the same anchor cases")
    p.add_argument("--json", action="store_true", help="the differences as data")
    a = p.parse_args(argv)
    try:
        season = open_season(a.season)
        other = open_season(a.against) if a.against else None
        found = compare(season, a.anchor, other)
        anchor = read_anchor(Path(a.anchor))
    except (ValueError, KeyError, TypeError) as e:
        print(f"compare_seasons: {e}", file=sys.stderr)
        return 2
    checked = {"answers": anchor["answers"] is not None, "designs": len(anchor["designs"]),
               "logs": len(anchor["logs"]), "streams": len(anchor["streams"])}
    if a.json:
        print(json.dumps({"format": "compare_seasons", "season": a.season, "anchor": a.anchor, "against": a.against,
                          "checked": checked, "differences": found}, indent=1, ensure_ascii=False))
    else:
        print(text(found, checked))
    return 1 if found else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
