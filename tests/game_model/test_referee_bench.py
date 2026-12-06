"""The referee's speed benchmark (criterion 8) times a match that exercises the referee, reported by events as
Decision 8 says. The long run is a command (`python tests/game_model/referee_bench.py time`, and `npm run speed` in
js/referee); the suite runs a 3 s slice."""

import argparse
import json
import unittest

from tests.game_model import referee_bench as bench
from tests.game_model import referee_yard as yard
from tests.game_model.referee_events import Moments

SECONDS = 3.0


def _slice(seconds: float = SECONDS):
    return bench.referee_for(argparse.Namespace(season=None, field=None, dispute=False, seconds=seconds))


def _seen(result: dict) -> str:
    """What a match's result says that does not hang on how often it was reported: the log, score, credits, field
    events, and the violations other than a match-start one (it ends at the next snapshot, wherever that is)."""
    r = result["readings"][0]
    late = [v for v in r["violations"] if v["period"] != "MATCH_START"]
    return json.dumps([r["log"], r["score"], r["credits"], r["events"], late], sort_keys=True)


class BenchmarkMatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ref, cls.plan = _slice()
        cls.stream = bench.match_stream(cls.plan)
        cls.dense = bench.one_match(cls.ref, cls.stream)

    def test_the_benchmark_match_is_shaped_like_decision_8_and_exercises_the_referee(self):
        """Catches a benchmark that times an idle or refused match, or one smaller than Decision 8's: six robots and
        100 pieces in a full first snapshot, 20 Hz dense with later snapshots sparse, and the referee credits field
        events, records violations after the start and changes states on it. Control: the same first snapshot,
        without its events, held still (only the time moves) credits no event and breaks nothing after the start."""
        ref, stream = self.ref, self.stream
        self.assertEqual((len(stream[0]["robots"]), len(stream[0]["pieces"])), (6, bench.PIECES))
        self.assertEqual(len(stream), int(SECONDS * bench.HZ) + 1)
        self.assertLess(max(len(s.get("pieces", {})) for s in stream[1:]), 20)
        result = self.dense["readings"][0]
        self.assertGreater(sum(1 for e in result["events"] if e["credited"]), 0)
        self.assertGreater(sum(1 for v in result["violations"] if v["begin"] > 0), 0)
        self.assertGreater(len(result["timeline"]), 0)
        still = [{**stream[0], "events": []}] + [{"t": s["t"]} for s in stream[1:]]
        control = bench.one_match(ref, still)["readings"][0]
        late = [v for v in control["violations"] if v["begin"] > 0]
        self.assertEqual((control["events"], late), ([], []))  # control

    def test_reported_by_events_the_match_pays_as_at_20_hz(self):
        """Catches a reporting rule that drops a moment the rules see: the slice reported by events (a snapshot at
        each field event, zone-edge crossing, touch, holder or band change, and fixed moment) has fewer snapshots
        and the same log, score, credits, field events and violations as at 20 Hz. Control: reporting only at field
        events (and the first and last tick) puts a violation's start or end at the wrong moment."""
        ref, plan = self.ref, self.plan
        events = bench.event_stream(plan, ref)
        self.assertLess(len(events), len(self.stream) / 2)
        self.assertEqual(_seen(bench.one_match(ref, events)), _seen(self.dense))
        ticks = list(bench.worlds(plan))
        thin = bench.sparse([w for n, w in enumerate(ticks) if w[3] or n in (0, len(ticks) - 1)])
        self.assertNotEqual(_seen(bench.one_match(ref, thin)), _seen(self.dense))  # control

    def test_reports_upright_changes_with_an_unchanged_world_band(self):
        """Catch a sparse stream that hides a height violation or missing evidence while the world band stays fixed."""
        heights = (0.8, 1.3, 1.4, None, None, 1.0, 0.9)
        ticks = [(11 + i, {"B1": yard.robot("B1", upright_height_m=height)}, {}, [])
                 for i, height in enumerate(heights)]
        emitted = [(t, robots["B1"]["parts"]["ROBOT"].get("upright_height_m"))
                   for t, robots, _, _ in Moments(yard.season(), yard.geometry()).filter(ticks) if robots]
        self.assertEqual(emitted, [(11, 0.8), (12, 1.3), (14, None), (16, 1.0)])


if __name__ == "__main__":
    unittest.main()
