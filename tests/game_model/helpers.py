"""Shared fixtures: the invented example game, and small ways to change it."""

from pathlib import Path

from game_model import Blank, Gap, Season, load_season_file
from game_model.serial import encode, season_from_json, season_to_json
from game_model.score import AllianceLog, Happened, MatchLog, PenaltyGiven
from game_model.vocab import Alliance, MatchLevel

EXAMPLE = Path(__file__).resolve().parents[2] / "game_model" / "example_season.py"
_CACHE: dict[str, Season] = {}
NA = Blank.NOT_APPLICABLE


def example() -> Season:
    """The example season, as written (it has one gap)."""
    if "s" not in _CACHE:
        _CACHE["s"] = load_season_file(EXAMPLE)
    return _CACHE["s"]


def season_file(season: Season, folder: str | Path) -> Path:
    """A season file (.py) that gives these rows, for `snapshot`, which takes only a season file: it reads them from
    a snapshot written beside it."""
    from game_model.snapshots import snapshot_text
    rows, source = Path(folder) / "rows.json", Path(folder) / "source.py"
    rows.write_bytes(snapshot_text(season).encode("utf-8"))
    source.write_text(f"from game_model.snapshots import read_snapshot\nROWS = list(read_snapshot({str(rows)!r}))\n",
                      encoding="utf-8")
    return source


def without_gaps() -> Season:
    """The example season with its gap rows removed, so it scores."""
    return Season([r for r in example() if not isinstance(r, Gap)])


def swap(season: Season, row_id: str, **changes) -> Season:
    """A copy of the season with fields of one row changed. Rows that point at it are rebuilt too."""
    rows = season_to_json(season)
    for r in rows:
        if r["id"] == row_id:
            r.update({k: encode(v) for k, v in changes.items()})
    return season_from_json(rows)


def plus(season: Season, *rows) -> Season:
    """A copy of the season with more rows."""
    return Season(list(season) + list(rows))


def happened(ach: str, period: str | None, count: int = 1, robot: int | None = None,
             copy: int | None = None) -> Happened:
    return Happened(achievement=ach, period=NA if period is None else period, robot=NA if robot is None else robot,
                    count=count, **({} if copy is None else {"copy": copy}))


def log(blue: list, red: list, red_penalties: tuple = (), blue_penalties: tuple = (),
        level: MatchLevel = MatchLevel.QUALIFICATION, events: tuple = ("event.other",)) -> MatchLog:
    return MatchLog(level=level, events=events, alliances=(
        AllianceLog(alliance=Alliance.BLUE, happened=tuple(blue), penalties=tuple(blue_penalties)),
        AllianceLog(alliance=Alliance.RED, happened=tuple(red), penalties=tuple(red_penalties))))


def penalty(pen: str, count: int = 1, robot: int | None = None) -> PenaltyGiven:
    return PenaltyGiven(penalty=pen, robot=NA if robot is None else robot, count=count)


def main_match() -> MatchLog:
    """Blue: 5 crates in Opening, 12 in Main, 2 robots leave the start zone, 3 robots perch.
    Red: 1 crate in Main and one minor penalty.
    By hand: Blue 25 + 36 = 61, capped to 60; + 4; perch 3 robots capped to 2 = 12; + 3 from Red's minor = 79.
    Blue ranking: full bin (17 >= 8 after early start) 1 + perch bonus (12 >= 12) 1 + win 2 = 4. Red: 3 points, 0."""
    blue = [happened("ach.crate-in-bin", "period.opening", 5), happened("ach.crate-in-bin", "period.main", 12),
            happened("ach.left-start", "period.opening", robot=1), happened("ach.left-start", "period.opening", robot=2)]
    blue += [happened("ach.on-perch", "period.main", robot=r) for r in (1, 2, 3)]
    red = [happened("ach.crate-in-bin", "period.main", 1)]
    return log(blue, red, red_penalties=(penalty("pen.minor", robot=2),))
