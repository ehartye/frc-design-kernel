"""The `referee` command: `python -m game_model referee SEASON MATCHES.jsonl [--json] [--field FOLDER]` referees many
recorded matches in one process, the season, its field geometry and its dispute readings built once. Each line of the
file is one match, {"level": "QUALIFICATION", "events": [EventKind ids], "snapshots": [...]} (`explain Snapshot`).
Every match is printed (with --json, one JSON line each: the result `Match.end` gives, with its line number); a match
that cannot be refereed is an `error` line, and the command then ends with status 3."""

import json
from pathlib import Path

from .geometry import read_geometry
from .referee import Referee
from .season import Season

HELP = ("referee recorded matches: a .jsonl file of one match per line ({level, events, snapshots}), all in one "
        "process with the season, its field geometry and its dispute readings built once; every match is printed, "
        "and the exit status is 3 when any could not be refereed")


def add_referee(sub: object, file_help: str) -> None:
    """The command's arguments, on the command line's subparsers."""
    s = sub.add_parser("referee", help=HELP, description=HELP + ".")
    s.add_argument("file", help=file_help), s.add_argument("matches", help="the matches, one JSON object per line")
    s.add_argument("--json", action="store_true", help="each match's result as one JSON line")
    s.add_argument("--field", help="the folder holding extracted.json and authored.json, in place of the season's own")


def _text(result: dict) -> str:
    if "error" in result:
        return result["error"]
    out = []
    for r in result["readings"]:
        head = f"reading: {r['reading']}\n" if r["reading"] else ""
        paid = r["score"]
        totals = paid["error"] if "error" in paid else "; ".join(
            f"{name} {x['match_points']['si']:g} match points ({x['result']})" for name, x in paid["alliances"].items()) \
            or "INCOMPLETE: " + "; ".join(paid["incomplete"])
        out.append(head + f"{totals}\n  {sum(c['count'] for c in r['credits'])} credited, {len(r['violations'])} "
                          f"violations, {len(r['undecided'])} tests not decided, {len(r['events'])} field events")
    return "\n".join(out)


def referee_command(a: object, season: Season) -> tuple[str, int, str]:
    """(output, exit status, why) for a loaded season: status 0 when every match was refereed, 3 otherwise."""
    lines = [(i, x) for i, x in enumerate(Path(a.matches).read_text(encoding="utf-8").splitlines(), 1) if x.strip()]
    ref = Referee(season, read_geometry(Path(a.field))) if a.field else Referee(season)
    results = ref.run_matches([x for _, x in lines])
    if a.json:
        text = "\n".join(json.dumps({"line": i, **r}, ensure_ascii=False) for (i, _), r in zip(lines, results))
    else:
        text = "\n".join(f"=== match {i}\n{_text(r)}" for (i, _), r in zip(lines, results))
    bad = [i for (i, _), r in zip(lines, results) if "error" in r]
    why = f"{len(bad)} of {len(lines)} matches not refereed: line {', '.join(map(str, bad))}" if bad else ""
    return text, (3 if bad else 0), why
