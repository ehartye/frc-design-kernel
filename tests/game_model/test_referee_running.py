"""Running counts and kept answers (referee_running) give the referee's full re-decide, byte for byte: every
committed season stream, and the invented benchmark match reported by events and at 20 Hz, through both modes. The
whole invented match is `python tests/game_model/referee_bench.py oracle`; the suite runs slices of it."""

import argparse
import json
import unittest
from pathlib import Path

from game_model.geometry import read_geometry
from game_model.referee_answers import V
from game_model.referee import Referee
from game_model.snapshots import read_snapshot
from tests.game_model import referee_bench as bench

ROOT = Path(__file__).resolve().parents[2]


def replies(ref: Referee, matches: list, hook=None) -> list[str]:
    """Every step reply and end result of the matches, as JSON text; `hook(match, n)` runs before step n."""
    out = []
    for m in matches:
        match = ref.begin(m.get("level", "QUALIFICATION"), tuple(m.get("events", ())))
        for n, snap in enumerate(m["snapshots"]):
            if hook:
                hook(match, n)
            out.append(json.dumps(match.step(snap), ensure_ascii=False))
        out.append(json.dumps(match.end(), ensure_ascii=False))
    return out


def _touched(world, snap: dict) -> str:
    """Every body a snapshot names, or that a body it gives touched or bore before it, as text."""
    before = [world.robots.get(k) for k in snap.get("robots", {})] + [
        world.pieces.get(k) for k in snap.get("pieces", {})]
    named = [e.other for b in before if b is not None for e in b.touches]
    named += [b.borne_by for b in before if b is not None and getattr(b, "borne_by", None)]
    return json.dumps(snap) + json.dumps(named)


def both(season, geometry, matches: list) -> tuple[list, list]:
    return (replies(Referee(season, geometry, running=True), matches),
            replies(Referee(season, geometry, running=False), matches))


def invented(seconds: float) -> tuple:
    a = argparse.Namespace(season=None, field=None, dispute=False, seconds=seconds)
    ref, plan = bench.referee_for(a)
    return ref, plan


class RunningEqualsFull(unittest.TestCase):
    def test_every_committed_stream_is_refereed_the_same_running_or_in_full(self):
        """Catches a running count that misses a change a snapshot declares (a touch, a holder, a piece leaving):
        each committed season stream gives the same bytes, every reply and result, with running counts and with
        the full re-decide. Control: the streams are there to compare."""
        streams = sorted((ROOT / "seasons").glob("*/referee/*.jsonl"))
        self.assertGreater(len(streams), 0)  # control
        for path in streams:
            folder = path.parent.parent
            season = read_snapshot(folder / "snapshot.json")
            geometry = read_geometry(folder / "field") if (folder / "field").is_dir() else None
            matches = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
            running, full = both(season, geometry, matches)
            self.assertEqual(running, full, path.relative_to(ROOT).as_posix())

    def test_the_invented_match_by_events_and_at_20_hz_is_the_same_running_or_in_full(self):
        """Catches the same in the invented benchmark match: its first 10 s reported by events (orbs held, borne,
        herded and resting on shelves, counted per robot and per shelf), and its first 3 s at 20 Hz, give the same
        bytes running or in full. Controls: one running count corrupted (a robot's held orbs raised by two), one
        kept state answer corrupted (a robot's pen conditions all made to hold), and the count per shelf blind to
        the pieces resting on a shelf (its index of them emptied), are each caught."""
        ref, plan = invented(10.0)
        events = [{"snapshots": bench.event_stream(plan, ref)}]
        running, full = both(ref.season, ref.geometry, events)
        self.assertEqual(running, full)
        ref3, plan3 = invented(3.0)
        dense = [{"snapshots": bench.match_stream(plan3)}]
        self.assertEqual(*both(ref3.season, ref3.geometry, dense))

        def corrupt(match, n: int) -> None:
            if n == len(events[0]["snapshots"]) // 2:
                facts = match.cores[0][1].facts
                key = next(k for k in facts.tallies if k[0] == "ach.orb-held" and k[2] == "B1")
                facts.tallies[key].true += 2
        bad = replies(Referee(ref.season, ref.geometry, running=True), events, corrupt)
        self.assertNotEqual(bad, full)  # control

        def corrupt_kept(match, n: int) -> None:
            if n == len(events[0]["snapshots"]) // 2:
                kept, snap = match.cores[0][1].facts.kept, events[0]["snapshots"][n]
                key = next(k for k, v in kept.items() if k[0] == "state" and "pen" in k[1]
                           and k[2] not in _touched(match.world, snap) and any(x.holds is False for x in v.values()))
                kept[key] = {name: V(True) for name in kept[key]}
        bad = replies(Referee(ref.season, ref.geometry, running=True), events, corrupt_kept)
        self.assertNotEqual(bad, full)  # control

        def blind(match, n: int) -> None:
            if n == 0:
                match.cores[0][1].facts._on_copy = lambda holder: []
        bad = replies(Referee(ref.season, ref.geometry, running=True), events, blind)
        self.assertNotEqual(bad, full)  # control


if __name__ == "__main__":
    unittest.main()
