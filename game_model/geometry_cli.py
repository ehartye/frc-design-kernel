"""The `geometry` command: `python -m game_model geometry SEASON [--json] [--field FOLDER]` checks a season's field
geometry against the season (geometry_checks.py) and answers it (answer_geometry.py). It ends with status 0 when
every check passes, 3 when a check finds a problem (the report is printed), and 2 with NO_GEOMETRY when the season
has no field files yet; a malformed record stops it (status 1), naming the file and the place."""

import json
from pathlib import Path

from .answer_geometry import geometry_answer, misfit
from .answer_values import naming
from .catalog import MODEL_VERSION
from .geometry import NO_GEOMETRY, read_geometry, season_geometry
from .geometry_checks import check_geometry, season_identity
from .needed import reading
from .season import Season

HELP = ("check a season's field geometry (its field folder: extracted.json and authored.json) against the season: "
        "keys, coverage, stated Locations, identity, skipped parts, sizes and orientation; and answer it. Status 0 "
        "when every check passes, 3 when one finds a problem, 2 when the season has no field files yet")


def add_geometry(sub: object, file_help: str) -> None:
    """The command's arguments, on the command line's subparsers."""
    s = sub.add_parser("geometry", help=HELP)
    s.add_argument("file", help=file_help), s.add_argument("--json", action="store_true", help="the report as JSON")
    s.add_argument("--field", help="the folder holding extracted.json and authored.json, in place of the season's "
                                   "own (the field folder beside its file, or the installed one)")


def geometry_report(season: Season, folder: str | None = None) -> dict | None:
    """The report on a season's field geometry (the season's own, or the one in `folder`): whether it passed, each
    check's findings, every problem, and the geometry as the answers give it (null when an item names no row of the
    season it could be). None
    when there are no field files."""
    geometry = read_geometry(Path(folder)) if folder else season_geometry(season)
    if geometry is None:
        return None
    result = check_geometry(season, geometry)
    answer = None
    if misfit(season, geometry) is None:
        with reading(season), naming(season):
            answer = geometry_answer(season, geometry)
    checks = {name: {k: [str(p) for p in v] if k == "problems" else v for k, v in found.items()}
              for name, found in result["checks"].items()}
    return {"format": "game_model geometry", "model_version": MODEL_VERSION, "identity": season_identity(season),
            "passed": result["passed"], "checks": checks, "problems": [str(p) for p in result["problems"]],
            "geometry": answer}


def report_text(report: dict) -> str:
    """The report for people: the verdict, one line per check, then every problem."""
    lines = [f"field geometry: {'passed' if report['passed'] else 'failed'} ({len(report['problems'])} problems)"]
    for name, found in report["checks"].items():
        counts = ", ".join(f"{k} {v}" for k, v in found.items() if isinstance(v, (int, bool)))
        lines.append(f"  {name:<12} {'ok' if not found['problems'] else str(len(found['problems'])) + ' problems'}"
                     + (f" ({counts})" if counts else ""))
    return "\n".join(lines + [f"  {p}" for p in report["problems"]])


def geometry_command(a: object, season: Season) -> tuple[str, int, str]:
    """(output, exit status, why) of the command for a loaded season: status 0, 3 with the count of problems, or 2
    with NO_GEOMETRY and no output."""
    report = geometry_report(season, a.field)
    if report is None:
        return "", 2, NO_GEOMETRY
    text = json.dumps(report, indent=1, ensure_ascii=False) if a.json else report_text(report)
    return text, (0 if report["passed"] else 3), f"{len(report['problems'])} problems in the field geometry"
