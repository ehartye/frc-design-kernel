"""The command-line tool: `python -m game_model COMMAND ...`. Run `guide` first."""

import argparse
import json
import sys
import traceback
from dataclasses import fields, replace
from datetime import date
from pathlib import Path

from .answers import answers, answers_text
from .applies import applies_text
from .batch import resolve_roles, robot_json, score_logs
from .base import Record, Source
from .comply import STATUSES, all_tiers, check_robot, cost, read_claims, times_named
from .coverage import STATUS, read_manual, report, rule_texts
from .explain import all_meanings, changed_meanings, explain_type, signatures, type_index
from .guide import GUIDE
from .manualtext import find_table, tables
from .patterns import patterns_text
from .quantities import Duration
from .readings import each_reading
from .release import ReleaseError, changes_since, make_release, raw_release, release_path
from .serial import decode
from .rules import Dispute, Gap, Limit, Requirement
from .ceilings import Penalty
from .score import LogError, read_log, score
from .season import Season, load_season_file
from .snapshots import read_json_season, write_snapshot
from .timeline import fact_list, follow, read_timeline
from .validate import CHECKS, NOTES, notes, validate
from .vocab import Blank, Trigger

EXAMPLE = Path(__file__).with_name("example_season.py")


class Stop(Exception):
    """A user error to print without a traceback."""


def load(path: str) -> Season:
    """A season from a season file (.py), a snapshot or release (.json), or the word 'example'."""
    p = EXAMPLE if path == "example" else Path(path)
    try:
        if p.suffix == ".json":
            return read_json_season(p)
        return load_season_file(p)
    except Exception as e:  # any error in a season file is the author's to fix: show where it is
        frames = [f for f in traceback.extract_tb(e.__traceback__) if Path(f.filename) == p.resolve()]
        line = frames[0].lineno if frames else getattr(e, "lineno", None)
        where = f" (at {p.name} line {line}" if line else ""
        if len(frames) > 1 and frames[-1].lineno != line:
            where += f", in a helper at line {frames[-1].lineno}"
        where += ")" if line else ""
        raise Stop(f"cannot load {p}{where}:\n  {type(e).__name__}: {e}") from None


def show_value(v: object) -> str:
    """A field value in short form: rows by id."""
    if isinstance(v, Record):
        return v.id
    if isinstance(v, tuple):
        return "(" + ", ".join(show_value(x) for x in v) + ")"
    if hasattr(v, "__dataclass_fields__"):
        return f"{type(v).__name__}(" + ", ".join(f"{f.name}={show_value(getattr(v, f.name))}" for f in fields(v)) + ")"
    return repr(v)


def show_row(season: Season, row: Record) -> str:
    """One row: type, every field, and warnings from gaps and disputes."""
    lines = [f"{type(row).__name__} {row.id}  (`explain {type(row).__name__}` for meanings)"]
    lines += [f"  {f.name} = {show_value(getattr(row, f.name))}" for f in fields(row)]
    for g in season.of_type(Gap):
        if row in g.touches:
            lines.append(f"  WARNING: touched by {g.id}: {g.missing}")
    for d in season.of_type(Dispute):
        if d.about is row:
            typed = "" if d.overruled_value is Blank.NOT_STATED else "; the overruled reading is typed"
            lines.append(f"  DISPUTE {d.id} on {d.field_name}: {d.treatment.name}{typed}")
    return "\n".join(lines)


def trace_row(season: Season, row: Record) -> str:
    """Where a row comes from and what points at it."""
    lines = [show_row(season, row)]
    for s in getattr(row, "sources", ()):
        lines.append(f"  source {s.key} ({s.kind.name}), page {s.page!r}, {s.document.label} {s.document.version} "
                     f"issued {s.document.issued}: \"{s.quote}\"")
    if isinstance(row, Source):
        lines += [f"  cited by {r.id} ({type(r).__name__})" for r in season.citing(row)]
    lines += [f"  pointed at by {r.id}.{name}" for r, name in season.referrers(row.id) if name != "sources"]
    if season.release:
        lines.append(f"  release {season.release.name}")
        lines += [f"  changed in this release: {c.kind.name} {c.field_name!r}" for c in season.release.changes
                  if c.row == row.id]
    return "\n".join(lines)


def cmd_check(a) -> str:
    season = load(a.file)
    problems = validate(season)
    head = f"{len(season)} rows loaded; every row passed its own checks."
    out = head + ("\nNo cross-row problems." if not problems else "\n" + "\n".join(map(str, problems)))
    found = notes(season)
    if found:
        out += (f"\nNotes ({len(found)}; not problems, but answer each: fix the row, or a # READING: line says why; "
                f"`checks` explains them):\n") + "\n".join(map(str, found))
    return out


def manual_text(path: str | None) -> str | None:
    """The converted manual's text (manual/manual.md), or None when no path was given."""
    try:
        return read_manual(path) if path else None
    except (ValueError, OSError) as e:
        raise Stop(f"--manual / quotes: {e}") from None


def write_out(path: str, text: str) -> str:
    """Write a command's JSON to a file, making its folder when it does not exist."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text + "\n", encoding="utf-8")
    return f"wrote {path} (UTF-8)"


def cmd_quotes(a) -> str:
    text = json.dumps(rule_texts(manual_text(a.manual)), indent=1, ensure_ascii=False)
    if not a.out:
        return text
    return write_out(a.out, text)


def cmd_table(a) -> str:
    md = manual_text(a.manual)
    if not a.name:
        return "\n".join(f"{t['n']:>3}  page {t['page']:<4} {len(t['rows']):>3} rows  {t['caption'][:90]}"
                         for t in tables(md))
    try:
        text = json.dumps(find_table(md, a.name), indent=1, ensure_ascii=False)
    except ValueError as e:
        raise Stop(str(e)) from None
    if not a.out:
        return text
    return write_out(a.out, text)


def cmd_todo(a) -> str:
    season = load(a.file)
    text = manual_text(a.manual)
    statuses = report(season, text)
    out = ["Status meanings: " + "; ".join(f"{k} = {v}" for k, v in STATUS.items())]
    for title, group in (("Numbered rules", [s for s in statuses if s.numbered]),
                         ("Other sources (sections, tables, figures, glossary, notes)", [s for s in statuses if not s.numbered])):
        out.append(f"{title}: " + ", ".join(f"{k} {sum(1 for s in group if s.status == k)}" for k in STATUS))
    show = [s for s in statuses if a.all or s.status != "ENTERED"]
    out += [f"  {s.key:<12} {s.status:<12} {s.source_id} {s.detail}" for s in show]
    if not a.manual:
        out.append("Add --manual manual/manual.md to also list numbered rules that have no Source row.")
    return "\n".join(out)


def cmd_list(a) -> str:
    season = load(a.file)
    rows = [r for r in season if not a.type or type(r).__name__ == a.type]
    return "\n".join(f"{type(r).__name__:<12} {r.id:<40} {r.label}" for r in rows) or "no rows"


def cmd_find(a) -> str:
    season = load(a.file)
    words = [w.lower() for w in a.words]
    hits = []
    for r in season:
        if a.type and type(r).__name__ != a.type:
            continue
        text = " ".join([r.id, r.label, getattr(r, "key", ""), getattr(r, "quote", "")]
                        + [s.key + " " + s.quote for s in getattr(r, "sources", ())]).lower()
        if all(w in text for w in words):
            hits.append(f"{type(r).__name__:<12} {r.id:<40} {r.label}")
    return "\n".join(hits) or "nothing found"


def cmd_score(a) -> str:
    season = load(a.file)
    if Path(a.log).suffix == ".jsonl":  # many logs, one per line: the season and its readings are built once
        lines = [(i, x) for i, x in enumerate(Path(a.log).read_text(encoding="utf-8").splitlines(), 1) if x.strip()]
        results = score_logs(season, [x for _, x in lines])
        if a.json:
            return "\n".join(json.dumps({"line": i, **r}, ensure_ascii=False) for (i, _), r in zip(lines, results))
        return "\n".join(f"=== log {i}\n" + (r["error"] if "error" in r else _score_text(r))
                         for (i, _), r in zip(lines, results))
    try:
        log = read_log(a.log)
        if a.json:
            result = score_logs(season, [log])[0]
            if "error" in result:
                raise Stop(result["error"])
            return json.dumps(result, indent=1, ensure_ascii=False)
        return each_reading(season, lambda s: score(s, log).text())
    except (LogError, KeyError, ValueError) as e:
        raise Stop(f"log problem: {e}") from None


def _score_text(result: dict) -> str:
    """A batch result in short words: each reading's totals per alliance, or why it is incomplete."""
    out = []
    for r in result["readings"]:
        head = f"reading: {r['reading']}\n" if r["reading"] else ""
        if not r["alliances"]:
            out.append(head + "INCOMPLETE: " + "; ".join(r["incomplete"]))
            continue
        out.append(head + "\n".join(f"{name}: {x['match_points']['si']:g} match points, {x['result']}"
                                    + "".join(f"\n  note: {n}" for n in x["notes"])
                                    for name, x in r["alliances"].items()))
    return "\n".join(out)


def cmd_robot(a) -> str:
    season = load(a.file)
    try:
        claims = read_claims(a.claims)
    except (ValueError, KeyError, TypeError, OSError) as e:
        raise Stop(f"claims problem ({type(e).__name__}): {e}. The form is in `explain Claim`.") from None
    try:
        events = tuple(season.get(e) for e in a.event)
    except KeyError as e:
        raise Stop(f"--event: {e}") from None
    try:
        if a.json:
            return json.dumps(robot_json(season, claims, tuple(a.event)), indent=1, ensure_ascii=False)
        claims = resolve_roles(season, claims)
    except ValueError as e:
        raise Stop(f"claims problem: {e}") from None

    def judged(s: Season) -> str:
        found = check_robot(s, claims, tuple(s.get(e.id) for e in events))
        return "\n".join(f"  {f.status:<15} {f.rule:<36} margin {'-' if f.margin is None else repr(f.margin)}  "
                         f"{f.detail}" for f in found)
    return ("Status meanings: " + "; ".join(f"{k} = {v}" for k, v in STATUSES.items()) + "\n"
            + each_reading(season, judged))


def cmd_cost(a) -> str:
    season = load(a.file)
    try:
        row = season.get(a.rule)
    except KeyError as e:
        raise Stop(str(e)) from None
    if not isinstance(row, (Limit, Requirement)):
        raise Stop(f"{a.rule} is a {type(row).__name__}; cost needs a Limit or Requirement")
    try:
        times_named(season, tuple(a.at))
    except KeyError as e:
        raise Stop(f"--at: {e}") from None
    known = {p.id for p in season.of_type(Penalty)}
    if set(a.earlier) - known:
        raise Stop(f"--earlier: {sorted(set(a.earlier) - known)} are not Penalty ids")
    return each_reading(season, lambda s: _cost_text(s, s.get(a.rule), a))



def _alternative(x) -> str:
    """One tier alternative in words: a trigger word, an AllOf as '(A and B)', or a typed fact."""
    if isinstance(x, Trigger):
        return x.name
    if hasattr(x, "parts"):
        return "(" + " and ".join(_alternative(p) for p in x.parts) + ")"
    return show_value(x)

def _cost_text(season: Season, row: Limit | Requirement, a) -> str:
    """What breaking one rule costs, in plain words, with its tiers listed."""
    at = times_named(season, tuple(a.at))
    earlier = {p: a.earlier.count(p) for p in a.earlier}
    c = cost(season, row, {Trigger[t] for t in a.triggers}, a.items, a.over, Duration(a.seconds), set(a.stated), at,
             earlier)
    if c.opponent_points is None:
        return f"{row.id}: " + "\n".join(c.lines)
    tiers = ", ".join(map(str, c.tiers)) or "none"
    listing = [f"  tier {i} ({t.combine.name}): "
               + (f"at {', '.join(w.id if hasattr(w, 'id') else w.name for w in t.when)}; " if t.when else "")
               + f"if any of {', '.join(_alternative(x) for x in t.applies_if) or '(no condition)'}"
               + (f" [{t.stated}]" if t.stated else "") + ("; at the officials' choice" if t.officials_choose else "")
               + ("" if origin == row.id else f"  (under {origin})")
               for i, (origin, t) in enumerate(all_tiers(season, row))]
    return (f"{row.id}: tiers applied: {tiers}; opponent gets {c.opponent_points!r} in total\n"
            + "\n".join("  " + x for x in c.lines)
            + ("\n Tiers of this rule, then of rules that cost it more (CostOnRules); --if names the trigger words "
               "that hold, --holds N the tiers whose stated words or typed conditions you judge to hold, or whose "
               "cost the officials chose to give; --seconds is how long the problem went on uncorrected:\n"
               + "\n".join(listing)
               if listing else ""))


def cmd_timeline(a) -> str:
    season = load(a.file)
    try:
        if not a.case:
            return fact_list(season, a.state)
        return follow(season, replace(read_timeline(a.case), state=a.state))
    except (KeyError, ValueError, TypeError, OSError) as e:
        raise Stop(f"timeline: {e}") from None


def cmd_release(a) -> str:
    season = load(a.file)
    listed = json.loads(Path(a.changes).read_text(encoding="utf-8")) if a.changes else []
    try:
        out = make_release(season, name=a.name, number=a.number, author=a.author, approved_by=a.approved_by,
                           issued=date.fromisoformat(a.issued) if a.issued else date.today(), listed=listed,
                           folder=a.out, manual_text=manual_text(a.manual), recut=a.recut)
    except ReleaseError as e:
        raise Stop(str(e)) from None
    return f"wrote {out}"


MEANINGS = Path(__file__).with_name("meanings.json")


def cmd_meanings(a) -> str:
    """Compare every meaning with the frozen snapshot. --update adds new entries; it never changes old ones."""
    old = json.loads(MEANINGS.read_text(encoding="utf-8")) if MEANINGS.exists() else {}
    changed = changed_meanings(old)
    now = all_meanings()
    new = sorted(set(now) - set(old))
    if changed:
        raise Stop("old meanings changed or removed (never allowed; restore them):\n  " + "\n  ".join(changed))
    if a.update and new:
        old.update({k: now[k] for k in new})
        MEANINGS.write_text(json.dumps(old, indent=1, sort_keys=True), encoding="utf-8")
        return f"added {len(new)} new meanings to {MEANINGS.name}: " + ", ".join(new)
    return f"{len(old)} meanings unchanged; {len(new)} new" + (" (run with --update after approval): "
                                                               + ", ".join(new) if new else ".")


def cmd_changes(a) -> str:
    try:
        top = raw_release(a.release)["release"]
        metas = [decode(raw_release(release_path(Path(a.release).parent, top["season"], n))["release"], "release",
                        lambda *_: None) for n in range(a.since + 1, top["number"] + 1)]
        items = changes_since(a.release, a.since)
    except ReleaseError as e:
        raise Stop(str(e)) from None
    heads = [f"{m.name}: {m.summary}" for m in metas]
    return "\n".join(heads + [f"{rel}: {c.kind.name} {c.row} {c.field_name!r} before {was} after {now} "
                              f"(sources {', '.join(c.sources)})" for rel, c, was, now in items])


def cmd_answers(a) -> str:
    doc = answers(load(a.file))
    return json.dumps(doc, indent=1, ensure_ascii=False) if a.json else answers_text(doc)


def cmd_snapshot(a) -> str:
    return f"wrote {write_snapshot(load(a.file), a.out)} (UTF-8, LF)"


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m game_model", description="Typed records for one game season. Start with `guide`.")
    sub = p.add_subparsers(dest="cmd", required=True)
    simple = {"guide": "what the model is and how to use it", "example": "print the invented example season",
              "checks": "every cross-row check"}
    for name, h in simple.items():
        sub.add_parser(name, help=h)
    sub.add_parser("types", help="every type with its meaning").add_argument(
        "--fields", action="store_true", help="instead: each type's fields (defaults after '=') and each word list")
    sub.add_parser("explain", help="a type, word list, quantity or Type.field").add_argument("name")
    sub.add_parser("patterns", help="manual phrasings and where they go").add_argument("words", nargs="*")
    for name, h in (("check", "run every check"), ("list", "list rows")):
        s = sub.add_parser(name, help=h)
        s.add_argument("file")
        if name == "list":
            s.add_argument("--type")
    s = sub.add_parser("quotes", help="every numbered rule's words and PDF page from the converted manual "
                                      "(manual/manual.md), markup removed, as JSON (for Source quotes)")
    s.add_argument("manual"), s.add_argument("--out", help="write the JSON to this file, in UTF-8")
    s = sub.add_parser("table", help="the manual's HTML tables: with no name, a list (number, page, caption); with a "
                                     "caption or number, that table as JSON: each row's page, cells (entries split "
                                     "at <br>), values with merged cells filled in, and its exact quote")
    s.add_argument("manual"), s.add_argument("name", nargs="?"), s.add_argument("--out", help="write JSON, UTF-8")
    s = sub.add_parser("todo", help="sources not yet entered")
    s.add_argument("file"), s.add_argument("--manual"), s.add_argument("--all", action="store_true")
    for name in ("show", "trace"):
        s = sub.add_parser(name, help=f"{name} one row")
        s.add_argument("file"), s.add_argument("id")
    s = sub.add_parser("applies", help="every rule bearing on a thing, zone or piece, sorted by how")
    s.add_argument("file"), s.add_argument("id")
    s = sub.add_parser("find", help="search rows")
    s.add_argument("file"), s.add_argument("words", nargs="+"), s.add_argument("--type")
    s = sub.add_parser("score", help="score a match log, or many: a .jsonl file holds one log per line, all scored "
                                      "in one process with the season and its dispute readings built once")
    s.add_argument("file"), s.add_argument("log"), s.add_argument("--json", action="store_true",
                                                                  help="as data (JSON Lines for a .jsonl file)")
    s = sub.add_parser("robot", help="check robot claims (a subject, reference or excluded part may name a part "
                                     "role: ROBOT, BUMPERS, PERIMETER...)")
    s.add_argument("file"), s.add_argument("claims"), s.add_argument("--json", action="store_true", help="as data")
    s.add_argument("--event", nargs="*", action="extend", default=[],
                   help="ids of the EventKind rows the robot will play at; rules held only at others do not apply")
    s = sub.add_parser("answers", help="every rules fact a design tool reads, by part role, measure and stage; the "
                                       "form is in DESIGN.md")
    s.add_argument("file"), s.add_argument("--json", action="store_true", help="the versioned JSON document")
    s = sub.add_parser("snapshot", help="write a season's rows as a snapshot (JSON with the model version; not a "
                                        "release: no approval), which `load` and every command read")
    s.add_argument("file"), s.add_argument("--out", required=True)
    s = sub.add_parser("cost", help="what breaking a rule costs")
    s.add_argument("file"), s.add_argument("rule")
    s.add_argument("--if", dest="triggers", nargs="*", action="extend", default=[], choices=[t.name for t in Trigger])
    s.add_argument("--items", type=int, default=0), s.add_argument("--over", type=int, default=0)
    s.add_argument("--seconds", type=int, default=0)
    s.add_argument("--holds", "--stated", dest="stated", type=int, nargs="*", action="extend", default=[],
                   help="tier numbers whose stated words or typed condition you judge to hold")
    s.add_argument("--at", nargs="*", action="extend", default=[],
                   help="period ids or Stage names when the violation happened (for tiers with times)")
    s.add_argument("--earlier", nargs="*", action="extend", default=[],
                   help="a Penalty id per penalty of that kind the holder already received in this match")
    s = sub.add_parser("timeline", help="follow one timed state through a worked case: with no case, the facts a "
                                        "case names; with CASE.json, each occurrence's count and every DURATION "
                                        "Limit on the state broken or not (`explain Timeline`)")
    s.add_argument("file"), s.add_argument("state"), s.add_argument("case", nargs="?")
    s = sub.add_parser("release", help="write an approved release")
    s.add_argument("file")
    for opt in ("--name", "--author", "--out"):
        s.add_argument(opt, required=True)
    s.add_argument("--approved-by", default="", help="who approved the facts (a re-cut carries the previous one's)")
    s.add_argument("--number", type=int, required=True), s.add_argument("--changes"), s.add_argument("--manual")
    s.add_argument("--issued")
    s.add_argument("--recut", action="store_true", help="after a model change: the next number, no changes listed, "
                                                       "the previous release's approval")
    s = sub.add_parser("changes", help="each release's summary, then the changes listed since a release")
    s.add_argument("release"), s.add_argument("--since", type=int, default=0)
    sub.add_parser("meanings", help="check that no old meaning changed (tooling agent)").add_argument(
        "--update", action="store_true", help="add new meanings to the snapshot after approval")
    return p


def run(argv: list[str]) -> str:
    """Run one command and return its text."""
    a = parser().parse_args(argv)
    if a.cmd == "guide":
        return GUIDE
    if a.cmd == "types":
        return signatures() if a.fields else type_index()
    if a.cmd == "explain":
        return explain_type(a.name)
    if a.cmd == "patterns":
        return patterns_text(a.words)
    if a.cmd == "example":
        return f"# {EXAMPLE}\n" + EXAMPLE.read_text(encoding="utf-8")
    if a.cmd == "checks":
        return "\n".join([f"{k:<14} {v}" for k, v in CHECKS.items()] + ["NOTES (printed after the problems; never "
                                                                         "a problem):"]
                         + [f"{k:<14} {v}" for k, v in NOTES.items()])
    if a.cmd in ("show", "trace", "applies"):
        season = load(a.file)
        try:
            if a.cmd == "applies":
                return applies_text(season, a.id)
            row = season.get(a.id)
        except KeyError as e:
            raise Stop(e.args[0]) from None
        return (show_row if a.cmd == "show" else trace_row)(season, row)
    handlers = {"check": cmd_check, "todo": cmd_todo, "list": cmd_list, "find": cmd_find, "score": cmd_score,
                "robot": cmd_robot, "cost": cmd_cost, "release": cmd_release, "changes": cmd_changes,
                "meanings": cmd_meanings, "quotes": cmd_quotes, "table": cmd_table, "timeline": cmd_timeline,
                "answers": cmd_answers, "snapshot": cmd_snapshot}
    return handlers[a.cmd](a)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # UTF-8 everywhere, so `quotes ... > file` is UTF-8 on any console
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        print(run(sys.argv[1:]))
    except Stop as e:
        print(e, file=sys.stderr)
        sys.exit(1)

