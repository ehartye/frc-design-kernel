"""CPython's side of the wrapper's equivalence test, run from the repository root.

    python js/referee/test/cpython.py invented OUT           write the invented seasons and their matches into OUT
    python js/referee/test/cpython.py steps SEASON FIELD MATCHES.jsonl
                                                             each match through begin/step/end: one JSON line per step
                                                             reply, then the end result (or the match's error line)
    python js/referee/test/cpython.py observations SEASON FIELD
                                                             the observation schedule before the first snapshot
    python js/referee/test/cpython.py time SEASON FIELD MATCHES.jsonl RUNS
                                                             the median milliseconds of each match, stepwise (null: not
                                                             refereed)

SEASON is a snapshot file or --season=NAME (an installed season); FIELD is a field folder, or - for none (an installed
season's own). The invented seasons come from the Python suite's own referee yard, so they have one owner."""

import json
import statistics
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from game_model import Coverage, Dispute, Season, Source, SourceKind, Treatment  # noqa: E402
from game_model.geometry import read_geometry  # noqa: E402
from game_model.installed import load_installed  # noqa: E402
from game_model.referee import Referee  # noqa: E402
from game_model.snapshots import read_snapshot, write_snapshot  # noqa: E402


def _write_season(folder: Path, season: Season) -> None:
    from tests.game_model import referee_yard as yard
    write_snapshot(season, folder / "snapshot.json")
    (folder / "field").mkdir(parents=True, exist_ok=True)
    (folder / "field" / "authored.json").write_text(json.dumps(yard.authored()), encoding="utf-8")
    (folder / "field" / "extracted.json").write_text(json.dumps(yard.EXTRACTED), encoding="utf-8")


def _disputed() -> Season:
    """The yard with the ledge state's definition in dispute (resting on it, or only touching it): two readings."""
    from tests.game_model import referee_yard as yard
    other = Source(id="src.note", label="a note", key="N1", kind=SourceKind.NUMBERED_RULE, document=yard.DOC, page=1,
                   quote="an invented note", coverage=Coverage.COVERED)
    touching = replace(yard.ON_LEDGE.test, conditions=(replace(yard.ON_LEDGE.test.conditions[0],
                                                               support=yard.Support.CONTACT),))
    dispute = Dispute(id="dispute.ledge", label="resting or touching", sources=(yard.SRC, other), about=yard.ON_LEDGE,
                      field_name="test", followed=yard.SRC, overruled=other, overruled_says="touching its ledge",
                      treatment=Treatment.UNRESOLVED, overruled_value=touching)
    return Season(yard.ROWS + [other, dispute])


def _passages(folder: Path) -> None:
    from tests.game_model import test_referee_passage as fixture

    s = Season([*fixture.yard.ROWS, fixture.FIRST, fixture.SECOND, fixture.LEFT])
    _write_season(folder, s)
    entry = fixture.crossing(9)
    detector = fixture.crossing(10.5, fixture.LEFT, entry=entry)
    start = fixture.yard.full(0, pieces={"a": fixture.yard.orb()})
    tail = [fixture.tick(10.5, detector), fixture.tick(60)]
    complete = [start, fixture.tick(9, entry), *tail]
    incomplete = [start, *tail]
    (folder / "matches.jsonl").write_text(
        "\n".join(json.dumps({"snapshots": stream}) for stream in (complete, incomplete)) + "\n", encoding="utf-8")


def invented(out: Path) -> None:
    """Invented seasons, each with snapshot.json, field/ and matches.jsonl."""
    from tests.game_model import referee_yard as yard
    from tests.game_model.test_referee import boost_match, moving_match, sparse, still
    from tests.game_model.test_referee_observations import LATER_TICK, OFF_GRID, observation_season, observation_snapshots
    _write_season(out / "yard", yard.season())
    _write_season(out / "disputed", _disputed())
    _passages(out / "passage")
    tall = [yard.full(k / 2, {"B1": yard.robot("B1", band=(0.0, 1.3) if 15.0 <= k / 2 < 20.0 else (0.0, 0.8))})
            for k in range(0, 61)]
    bad = yard.full(0.0)
    bad["robots"]["B1"]["slott"] = 1
    ledge = {"B1": yard.robot("B1", touches=[{"other": "thing.ledge blue 1", "kind": "SUPPORT"}]),
             "B2": yard.robot("B2", 5.1, -2.9, band=None)}
    matches = [
        {"level": "QUALIFICATION", "events": [], "snapshots": moving_match()},           # zones, carrying, support
        {"level": "QUALIFICATION", "events": [], "snapshots": sparse(moving_match())},   # the same, sparse
        {"level": "PLAYOFF", "events": [],
         "snapshots": boost_match([yard.orb_event(18.0, piece="o1"), yard.orb_event(19.5, piece="o2")])},  # grace
        {"level": "QUALIFICATION", "events": [], "snapshots": tall},                     # a violation and its cost
        {"level": "QUALIFICATION", "events": [], "snapshots": still(ledge)},             # asserted, and undecided
        {"level": "QUALIFICATION", "events": [], "snapshots": [bad]},                    # an error line
    ]
    (out / "yard" / "matches.jsonl").write_text("\n".join(json.dumps(m) for m in matches) + "\n", encoding="utf-8")
    touch = {"B1": yard.robot("B1", touches=[{"other": "thing.ledge blue 1", "kind": "CONTACT"}])}
    (out / "disputed" / "matches.jsonl").write_text(
        json.dumps({"level": "QUALIFICATION", "events": [], "snapshots": still(touch)}) + "\n", encoding="utf-8")
    _write_season(out / "observations", observation_season())
    (out / "observations" / "matches.jsonl").write_text(json.dumps({
        "snapshots": observation_snapshots((0.0, 10.0, 60.0, float(OFF_GRID), LATER_TICK))}) + "\n",
        encoding="utf-8")


def _referee(season: str, field: str) -> Referee:
    s = load_installed(season[len("--season="):]) if season.startswith("--season=") else read_snapshot(season)
    return Referee(s) if field == "-" else Referee(s, read_geometry(Path(field)))


def _matches(path: str) -> list:
    """(line number, match) as the batch command numbers them: blank lines count, and are skipped."""
    return [(i, x) for i, x in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1) if x.strip()]


def _one(ref: Referee, text: str, reply) -> dict:
    m = json.loads(text)
    match = ref.begin(m.get("level", "QUALIFICATION"), tuple(m.get("events", ())))
    for snap in m["snapshots"]:
        reply(match.step(snap))
    return match.end()


def steps(season: str, field: str, path: str) -> None:
    ref = _referee(season, field)
    out = []
    for _, text in _matches(path):
        try:
            out.append(json.dumps(_one(ref, text, lambda r: out.append(json.dumps(r, ensure_ascii=False))),
                                  ensure_ascii=False))
        except Exception as e:  # the batch command's own error line
            out.append(json.dumps({"error": f"match problem ({type(e).__name__}): {e}"}, ensure_ascii=False))
    sys.stdout.write("\n".join(out) + "\n")


def observations(season: str, field: str) -> None:
    print(json.dumps(_referee(season, field).begin().observation_schedule()))


def timed(season: str, field: str, path: str, runs: str) -> None:
    ref = _referee(season, field)
    ref.built()
    medians = []
    for _, text in _matches(path):
        times = []
        for _ in range(int(runs)):
            t0 = time.perf_counter()
            try:
                _one(ref, text, lambda r: None)
            except Exception:  # a match that cannot be refereed is not timed
                break
            times.append((time.perf_counter() - t0) * 1e3)
        medians.append(round(statistics.median(times), 3) if times else None)
    print(json.dumps({"python": sys.version.split()[0], "median_ms": medians}))


if __name__ == "__main__":
    {"invented": lambda out: invented(Path(out)), "steps": steps, "observations": observations,
     "time": timed}[sys.argv[1]](*sys.argv[2:])
