"""The referee's speed benchmark (Decision 8, criterion 8): one 160 s match with six robots and 100 pieces on the
invented benchmark season (`referee_bench_season`) or on any season file, reported by events (a snapshot only at a
moment the rules can see a change, `referee_events`), or densely at 20 Hz with --dense, for information. Not a test;
the suite runs only a short slice of it (`test_referee_bench`). Run from the repository root:

    python tests/game_model/referee_bench.py time [--runs 7] [--dense] [--seconds 160] [--dispute] [--season FILE]
    python tests/game_model/referee_bench.py profile [--top 30] [...]       where the time goes (cProfile)
    python tests/game_model/referee_bench.py oracle [...]                   the whole match by events and at 20 Hz,
                                                                             running counts against the full
                                                                             re-decide, byte for byte
    python tests/game_model/referee_bench.py write OUT [...]                the season, field, match and CPython's
                                                                             result, for the Node driver
                                                                             (js/referee/bench/speed.mjs)

`time` prints the median and 90th percentile of refereeing the whole match in this process, the season held across
runs. With --season, the match is the same kind of stream made from that season's own rows (its pieces, the places
its scoring events and contact states name) over its own field boundary."""

import argparse
import cProfile
import io
import json
import math
import pstats
import statistics
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from game_model import (Copy, Coverage, Dispute, Game, Piece, Season, Source, SourceKind,  # noqa: E402
                        Thing, ThingKind, Touches, Treatment, Zone)
from game_model.geometry import read_geometry  # noqa: E402
from game_model.referee import Referee  # noqa: E402
from game_model.referee_index import Index  # noqa: E402
from game_model.scoring import unwrap  # noqa: E402
from game_model.snapshots import read_snapshot, write_snapshot  # noqa: E402

HZ, PIECES, ROBOT_SIDE, BUMPER_SIDE = 20, 100, 0.8, 0.9


def bench_season(dispute: bool = False) -> Season:
    """The invented benchmark season; with `dispute`, one open dispute (two readings), as a real season may have."""
    from tests.game_model import referee_bench_season as b
    if not dispute:
        return b.season()
    other = Source(id="src.bench-note", label="a note", key="N1", kind=SourceKind.NUMBERED_RULE, document=b.DOC,
                   page=1, quote="an invented note", coverage=Coverage.COVERED)
    state = b._BY_ID["ach.on-bar-1"]
    touching = replace(state.test, conditions=(replace(state.test.conditions[0], support=b.Support.CONTACT),))
    row = Dispute(id="dispute.bar", label="resting or touching", sources=(b.SRC, other), about=state,
                  field_name="test", followed=b.SRC, overruled=other, overruled_says="touching its bar",
                  treatment=Treatment.UNRESOLVED, overruled_value=touching)
    return Season(list(b.ROWS) + [other, row])


def write_field(folder: Path) -> Path:
    from tests.game_model import referee_bench_season as b
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "authored.json").write_text(json.dumps(b.authored()), encoding="utf-8")
    (folder / "extracted.json").write_text(json.dumps(b.EXTRACTED), encoding="utf-8")
    return folder


# ---- the stream


def _square(cx: float, cy: float, side: float) -> list:
    h = side / 2
    return [[round(cx - h, 3), round(cy - h, 3)], [round(cx + h, 3), round(cy - h, 3)],
            [round(cx + h, 3), round(cy + h, 3)], [round(cx - h, 3), round(cy + h, 3)]]


class Plan:
    """What a stream is made from: the season's robots, match length, piece kinds, the keys of the places its scoring
    events name, the keys robots may touch, the floor and the field's boundary."""

    def __init__(self, season: Season, geometry: object, seconds: float | None = None) -> None:
        game = season.of_type(Game)[0]
        self.per_alliance = int(game.robots_per_alliance.si)
        self.seconds = float(game.match_end.si) if seconds is None else seconds
        self.kinds = [p.id for p in season.of_type(Piece)]
        ix = Index(season, geometry)
        self.event_places = sorted({unwrap(x).id for a in ix.events for x in a.test.involves
                                    if isinstance(unwrap(x), Zone) or (isinstance(unwrap(x), Thing) and unwrap(x).kind
                                                                       not in (ThingKind.ROBOT, ThingKind.PERSON,
                                                                               ThingKind.GROUPING))})
        own = {}
        for s in ix.states:
            for c in s.test.defining:
                if isinstance(c, Touches):
                    for x in c.things:
                        row = unwrap(x)
                        if isinstance(row, Thing) and row.kind not in (ThingKind.ROBOT, ThingKind.PERSON,
                                                                       ThingKind.GROUPING):
                            own[row.id] = isinstance(x, Copy) or row.belongs.name != "SHARED"
        self.touchable = sorted(own.items())
        self.rests = _rests(season, ix)
        self.floor = next((t.id for t in season.of_type(Thing) if t.id.endswith(".floor")
                           or t.id.endswith(".carpet")), None)
        b = getattr(geometry, "boundary", None)
        xs, ys = ([p[0] for p in b], [p[1] for p in b]) if b else ([-8.0, 8.0], [-4.0, 4.0])
        self.box = (min(xs), max(xs), min(ys), max(ys))

    def key(self, row: str, alliance: str, shared: bool) -> str:
        return f"{row} {'none' if shared else alliance.lower()} 1"


def _rests(season: Season, ix: Index) -> list:
    """[(Thing id, shared, copies)] of the field things a count per copy names (`per`): a scored piece is put to
    rest on one of their copies."""
    from game_model import Achievement, Count, Measured, Observed
    named = set()
    for a in season.of_type(Achievement):
        if isinstance(a.test, Observed):
            for c in a.test.defining:
                if isinstance(c, Measured):
                    named |= {q for p in c.per if isinstance(p, Thing) for q in ix.places(p)}
    out = []
    for row_id in sorted(named):
        row = season.get(row_id)
        if isinstance(row, Thing) and row.kind not in (ThingKind.GROUPING, ThingKind.ROBOT, ThingKind.ROBOT_PART,
                                                      ThingKind.PERSON, ThingKind.TEAM_EQUIPMENT):
            out.append((row.id, row.belongs.name == "SHARED", int(row.copies.si) if isinstance(row.copies, Count)
                        else 1))
    return out


def _robots(plan: Plan) -> list:
    return [(f"{a[0]}{s}", a, s) for a in ("BLUE", "RED") for s in range(1, plan.per_alliance + 1)]


def _robot_at(plan: Plan, i: int, alliance: str, t: float) -> tuple:
    """A robot's centre at t: a smooth loop in its own half, crossing the middle now and then."""
    x0, x1, y0, y1 = plan.box
    sign = 1 if alliance == "BLUE" else -1
    half = (x1 - x0) / 2 - 0.8
    cx = (x0 + x1) / 2 + sign * (half * 0.5 + half * 0.55 * math.sin(0.11 * t + 1.7 * i))
    cy = (y0 + y1) / 2 + ((y1 - y0) / 2 - 0.8) * math.sin(0.07 * t + 0.9 * i)
    return round(cx, 3), round(cy, 3)


def _robot_facts(plan: Plan, i: int, name: str, alliance: str, slot: int, t: float) -> dict:
    cx, cy = _robot_at(plan, i, alliance, t)
    tall = (t + 7 * i) % 30 < 2  # an arm raised for 2 s in every 30
    touches = [{"other": plan.key(plan.floor, alliance, True), "kind": "SUPPORT"}] if plan.floor else []
    if plan.touchable and (t + 5 * i) % 20 < 3:
        row, own = plan.touchable[int((t + 5 * i) // 20) % len(plan.touchable)]
        touches.append({"other": plan.key(row, alliance, not own), "kind": "SUPPORT" if i % 2 else "CONTACT",
                        "part": "ROBOT"})
    upright = 1.3 if tall else 0.9
    return {"alliance": alliance, "slot": slot, "touches": touches,
            "parts": {"ROBOT": {"plan": _square(cx, cy, ROBOT_SIDE), "band": [0.0, upright],
                                "upright_height_m": upright},
                      "BUMPERS": {"plan": _square(cx, cy, BUMPER_SIDE), "band": [0.05, 0.2],
                                  "upright_height_m": 0.15}}}


def _home(plan: Plan, k: int) -> list:
    x0, x1, y0, y1 = plan.box
    return [round(x0 + 0.5 + (k % 20) * (x1 - x0 - 1) / 19, 3), round(y0 + 0.5 + (k // 20) * (y1 - y0 - 1) / 4, 3), 0.1]


def worlds(plan: Plan):
    """The match tick by tick at 20 Hz, each tick whole: (t, robots, pieces, events). Each robot takes a piece every
    5 s, carries it 3 s and puts it through a scoring place (a field event), and the piece goes back to its spot;
    four pieces roll at any time, two pushed by a robot. Where the season counts pieces per copy of a field thing, the
    scored piece then rests on one of its copies until a robot takes it again."""
    robots = _robots(plan)
    resting: dict = {}
    base = {f"p{k}": {"kind": plan.kinds[k % len(plan.kinds)], "at": _home(plan, k), "holder": None}
            for k in range(PIECES)} if plan.kinds else {}
    for n in range(int(round(plan.seconds * HZ)) + 1):
        t = round(n / HZ, 6)
        now: dict = {}
        events: list = []
        facts = {}
        for i, (name, alliance, slot) in enumerate(robots):
            facts[name] = _robot_facts(plan, i, name, alliance, slot, t)
            if not base:
                continue
            phase, cycle = (t + 0.6 * i) % 5, int((t + 0.6 * i) // 5)
            piece = f"p{(cycle * len(robots) + i) % PIECES}"
            cx, cy = _robot_at(plan, i, alliance, t)
            if phase < 3:
                resting.pop(piece, None)
                now[piece] = {"kind": base[piece]["kind"], "at": [cx, cy, 0.3], "holder": name, "borne_by": name}
            elif phase < 3 + 1 / HZ - 1e-9:
                now[piece] = dict(base[piece])
                if plan.rests:
                    row, shared, copies = plan.rests[(cycle + i) % len(plan.rests)]
                    side = "none" if shared else alliance.lower()
                    now[piece]["touches"] = [{"other": f"{row} {side} {1 + (cycle * 7 + i) % copies}",
                                              "kind": "SUPPORT"}]
                    resting[piece] = now[piece]
                if plan.event_places:
                    row = plan.event_places[(cycle + i) % len(plan.event_places)]
                    events.append({"key": plan.key(row, alliance, False), "piece": piece, "robot": name})
        for r in range(4 if base else 0):
            k = (int(t // 2) * 4 + r) % PIECES
            home = _home(plan, k)
            pushed = [{"other": robots[r][0], "kind": "CONTACT"}] if r < 2 else []  # two pushed by a robot
            now.setdefault(f"p{k}", {"kind": base[f"p{k}"]["kind"], "holder": None,
                                     "at": [round(home[0] + 0.3 * math.sin(t), 3), home[1], 0.1], "touches": pushed})
        yield t, facts, {**base, **resting, **now}, events


def sparse(ticks) -> list:
    """Snapshots from whole ticks: the first whole, then only the bodies whose values changed since the last one
    sent."""
    held: dict = {"robots": {}, "pieces": {}}
    out = []
    for n, (t, robots, pieces, events) in enumerate(ticks):
        snap: dict = {"t": t, "events": events}
        for group, now in (("robots", robots), ("pieces", pieces)):
            changed = {k: v for k, v in now.items() if held[group].get(k) != v}
            held[group].update(changed)
            if n == 0 or changed:
                snap[group] = changed
        out.append(snap)
    return out


def match_stream(plan: Plan) -> list:
    """The match at 20 Hz, sparse: every robot every tick (each moves), and only the pieces that changed."""
    return sparse(worlds(plan))


def event_stream(plan: Plan, ref: Referee) -> list:
    """The same match reported by events (Decision 8): a snapshot only at a moment the rules can see a change."""
    from tests.game_model.referee_events import Moments
    return sparse(Moments(ref.season, ref.geometry).filter(worlds(plan)))


# ---- timing


def season_files(a: argparse.Namespace, out: Path) -> tuple[Path, Path]:
    """The season snapshot and its field folder, written into `out` (the invented season), or as given."""
    if a.season:
        return Path(a.season), Path(a.field) if a.field else Path(a.season).parent / "field"
    return write_snapshot(bench_season(a.dispute), out / "snapshot.json"), write_field(out / "field")


def referee_for(a: argparse.Namespace, out: Path | None = None) -> tuple[Referee, Plan]:
    """A referee for the season read back from its snapshot (row order as every other caller reads it)."""
    import tempfile
    snapshot, field = season_files(a, Path(tempfile.mkdtemp()) if out is None else out)
    season, geometry = read_snapshot(snapshot), read_geometry(field)
    ref = Referee(season, geometry, running=False) if getattr(a, "oracle", False) else Referee(season, geometry)
    return ref, Plan(season, geometry, a.seconds)


def stream_for(a: argparse.Namespace, ref: Referee, plan: Plan) -> list:
    """The match reported by events (the default), or densely at 20 Hz (--dense)."""
    return match_stream(plan) if a.dense else event_stream(plan, ref)


def one_match(ref: Referee, stream: list) -> dict:
    match = ref.begin("QUALIFICATION")
    for snap in stream:
        match.step(snap)
    return match.end()


def p90(times: list) -> float:
    """The 90th percentile by nearest rank."""
    ordered = sorted(times)
    return ordered[max(0, math.ceil(0.9 * len(ordered)) - 1)]


def timed(a: argparse.Namespace) -> dict:
    t0 = time.perf_counter()
    ref, plan = referee_for(a)
    ref.built()
    season_ms = (time.perf_counter() - t0) * 1e3
    stream = stream_for(a, ref, plan)
    times = []
    for _ in range(a.runs):
        t1 = time.perf_counter()
        one_match(ref, stream)
        times.append((time.perf_counter() - t1) * 1e3)
    return {"python": sys.version.split()[0], "season_ms": round(season_ms, 1), "snapshots": len(stream),
            "readings": len(ref.built()), "runs": a.runs, "median_ms": round(statistics.median(times), 1),
            "p90_ms": round(p90(times), 1), "times_ms": [round(x, 1) for x in times]}


def profiled(a: argparse.Namespace) -> str:
    ref, plan = referee_for(a)
    ref.built()
    stream = stream_for(a, ref, plan)
    prof = cProfile.Profile()
    prof.enable()
    one_match(ref, stream)
    prof.disable()
    out = io.StringIO()
    for key in ("tottime", "cumulative"):
        pstats.Stats(prof, stream=out).strip_dirs().sort_stats(key).print_stats(a.top)
    return out.getvalue()


def written(a: argparse.Namespace) -> dict:
    """The season snapshot, its field, the match (one line) and CPython's result text, into OUT."""
    out = Path(a.out)
    ref, plan = referee_for(a, out)
    if a.season:
        write_snapshot(ref.season, out / "snapshot.json")
        (out / "field").mkdir(parents=True, exist_ok=True)
        for name in ("authored.json", "extracted.json"):
            (out / "field" / name).write_bytes((season_files(a, out)[1] / name).read_bytes())
    stream = stream_for(a, ref, plan)
    (out / "match.jsonl").write_text(json.dumps({"level": "QUALIFICATION", "events": [], "snapshots": stream}) + "\n",
                                     encoding="utf-8")
    (out / "expected.json").write_text(json.dumps(one_match(ref, stream), ensure_ascii=False), encoding="utf-8")
    return {"out": str(out), "snapshots": len(stream), "dense": a.dense}


def oracle(a: argparse.Namespace) -> dict:
    """The whole invented match by events and at 20 Hz, every reply and result, with running counts and with the
    referee's full re-decide (test_referee_running runs slices of this)."""
    from tests.game_model.test_referee_running import replies
    ref, plan = referee_for(a)
    out = {}
    for name, stream in (("events", event_stream(plan, ref)), ("dense", match_stream(plan))):
        found = {}
        for running in (True, False):
            t0 = time.perf_counter()
            found[running] = replies(Referee(ref.season, ref.geometry, running=running), [{"snapshots": stream}])
            out[f"{name}_{'running' if running else 'full'}_ms"] = round((time.perf_counter() - t0) * 1e3, 1)
        out[f"{name}_snapshots"] = len(stream)
        out[f"{name}_same_bytes"] = found[True] == found[False]
    return out


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("command", choices=("time", "profile", "write", "oracle"))
    p.add_argument("out", nargs="?", help="for write: the folder to write into")
    p.add_argument("--runs", type=int, default=7), p.add_argument("--top", type=int, default=30)
    p.add_argument("--seconds", type=float, help="a shorter match (default: the season's whole match)")
    p.add_argument("--dispute", action="store_true", help="the invented season with one open dispute")
    p.add_argument("--dense", action="store_true", help="every tick at 20 Hz, not only the moments the rules see")
    p.add_argument("--oracle", action="store_true", help="the referee's full re-decide at every snapshot (no running "
                                                         "counts)")
    p.add_argument("--season", help="a season snapshot file in place of the invented one")
    p.add_argument("--field", help="its field folder (default: field/ beside the file)")
    a = p.parse_args(argv)
    if a.command == "write" and not a.out:
        p.error("write needs OUT")
    found = {"time": lambda: json.dumps(timed(a)), "profile": lambda: profiled(a),
             "write": lambda: json.dumps(written(a)), "oracle": lambda: json.dumps(oracle(a))}[a.command]()
    print(found)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
