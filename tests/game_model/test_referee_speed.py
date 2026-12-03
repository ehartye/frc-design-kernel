"""The referee's speed work keeps its answers: ready outlines answer as the plain plan tests do, and a piece state's
answer is shared across robots within a tick only when it read neither 'that robot' nor a held state."""

import argparse
import math
import random
import unittest

from game_model import plane
from tests.game_model import referee_bench as bench


def _quad(rng: random.Random, cx: float, cy: float) -> tuple:
    """A convex outline: four corners on a circle around (cx, cy), in random turning order."""
    angles = sorted(rng.uniform(0, 6.283) for _ in range(4))
    r = rng.uniform(0.2, 1.5)
    corners = tuple((round(cx + r * math.cos(a), 3), round(cy + r * math.sin(a), 3)) for a in angles)
    return corners if rng.random() < 0.5 else tuple(reversed(corners))


class ReadyOutlines(unittest.TestCase):
    def test_ready_outline_tests_answer_as_the_plain_tests(self):
        """Catches a box test or a skipped turn that changes an answer: on 400 random pairs of convex outlines, some
        apart, some touching, some overlapping, overlaps, covered and contains answer the same ready or plain.
        Control: a ready outline with a wrong box (moved off its corners) disagrees on some pair."""
        rng, pairs = random.Random(7), []
        for _ in range(400):
            a = _quad(rng, rng.uniform(-2, 2), rng.uniform(-2, 2))
            b = _quad(rng, rng.uniform(-2, 2), rng.uniform(-2, 2))
            pairs.append((a, b))
        for a, b in pairs:
            ra, rb = plane.ready(a), plane.ready(b)
            self.assertEqual(plane.overlaps_ready(ra, rb), plane.overlaps(a, b))
            self.assertEqual(plane.covered_ready(ra, [rb]), plane.covered(a, [b]))
            self.assertEqual(plane.contains_ready(rb, a[0]), plane.contains(b, a[0]))
        self.assertGreater(sum(plane.overlaps(a, b) for a, b in pairs), 50)
        wrong = [(plane.ready(a)._replace(box=(9.0, 10.0, 9.0, 10.0)), plane.ready(b)) for a, b in pairs]
        self.assertNotEqual([plane.overlaps_ready(a, b) for a, b in wrong],
                            [plane.overlaps(a, b) for a, b in pairs])  # control


class SharedPieceStates(unittest.TestCase):
    def test_an_answer_that_read_that_robot_is_kept_for_that_robot_only(self):
        """Catches a piece state's answer shared across robots though it read 'that robot': an orb borne by B1 is
        borne by that robot for B1 and not for B2, asked in that order in one tick, and no answer for every robot
        is kept. Control: an orb nothing touches answers the same for both, kept once for every robot."""
        from tests.game_model import referee_bench_season as season
        ref, plan = bench.referee_for(argparse.Namespace(season=None, field=None, dispute=False, seconds=0.0))
        first = bench.match_stream(plan)[0]
        first["pieces"]["p0"].update(holder="B1", borne_by="B1", touches=[])
        self.assertEqual((first["pieces"]["p50"]["holder"], first["pieces"]["p50"].get("touches", [])), (None, []))
        match = ref.begin()
        match.step(first)
        facts = match.cores[0][1].facts
        facts.new_tick()
        borne, view = season.ORB_BORNE, facts.world.robots["B1"].alliance
        answers = [facts.piece_state(borne, "p0", view, r).holds for r in ("B1", "B2")]
        self.assertEqual(answers, [True, False])
        self.assertNotIn((borne.id, "p0", id(view)), facts.memo)
        alone = [facts.piece_state(borne, "p50", view, r).holds for r in ("B1", "B2")]
        self.assertEqual(alone, [False, False])
        self.assertIn((borne.id, "p50", id(view)), facts.memo)  # control


if __name__ == "__main__":
    unittest.main()
